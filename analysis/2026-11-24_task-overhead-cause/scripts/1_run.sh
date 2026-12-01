#!/usr/bin/env bash
# =============================================================================
# 1_run.sh — τ の正体：OpenBLAS の作業領域の確保と解放を、数えて・測って・差し替える（2026-11-24）
#
#   全実行に obshim.so を LD_PRELOAD する。obshim は plasmatest の omp_get_wtime（計時の開始と終わり）の
#   時刻とページフォルトの数を記録するので、perf・strace・ページフォルトを計時区間にぴったり合わせて切れる。
#
#   種類（KINDS）       obshim のモード   何が取れるか
#     stamp              stamp             素の時間（変える前）。区間の中のページフォルト・context switch
#     pass               pass              alloc／free の回数・1回あたりの時間（rdtsc）・作業領域の番号・呼び出し元
#     tls                tls               素の時間（変えた後：スレッドごとの作業領域を使い回す）
#     perf               stamp             perf の内訳（変える前）＋ alloc／free の命令ごとの試料
#     perftls            tls               perf の内訳（変えた後）
#     strace             stamp             区間の中のシステムコールの回数（変える前）。遅いので別に流す
#     stracetls          tls               同（変えた後）
#   1点ごとに新しいプロセス。plasmatest は --test=n。ib = nb/IB_DIV（11-18 と同じ nb/4）。
#
#   使い方（plasma-bench の直下で。ブランチ feat/tau-campaign）:
#     EPYC 7543:  MACHINE=epyc7543 bash $S/1_run.sh                       （tmux の中で。約 40〜60 分）
#                 MACHINE=epyc7543 KINDS="strace stracetls" NB_LIST="32 192" THREADS="32 8" EXTRA="" ROUNDS=1 bash $S/1_run.sh
#     AOBA:       qsub $S/job_aoba.sh（中で MACHINE=aoba bash $S/1_run.sh を呼ぶ）
#
#   変数（既定は MACHINE ごと。下を見る）:
#     KINDS THREADS SIZES NB_LIST EXTRA ROUNDS IB_DIV TIMEOUT MAX_OTHER_CPU FORCE
#     SIZES の既定は 4096（AOBA は 1024 2048 4096）。EPYC 7543 の小さい size は別に流す:
#       MACHINE=epyc7543 SIZES="1024 2048" EXTRA="" ROUNDS=5 bash $S/1_run.sh
#     IB_TABLE=<ファイル> で、size・nb ごとの ib を表から取る（過去のベンチマークの最適な ib。best_ib_*.txt）:
#       MACHINE=epyc7543 IB_TABLE=$S/best_ib_epyc7543_p32.txt SIZES="1024 2048 4096" THREADS="32" EXTRA="" ROUNDS=3 bash $S/1_run.sh
#     IB_SWEEP=1 で ib を振る（ベンチマークと同じ IB_MIN〜nb/2、IB_STEP 刻み。既定 8・4）。best-of-ib をモデルと比べるため（11-24 追加）:
#       MACHINE=epyc7543 IB_SWEEP=1 KINDS="stamp tls" SIZES="1024 2048 4096" THREADS="32" EXTRA="" ROUNDS=3 bash $S/1_run.sh
#     EXTRA は追加の条件 "size:nb:p" をスペース区切り（EPYC 7543 は 11-18 と比べる 8192 の2点）
#   結果: results/benchmark/<config>_tau-cause_<時刻>/
# =============================================================================
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MACHINE=${MACHINE:?MACHINE=epyc7543 か MACHINE=aoba を付ける}
export MACHINE
PB="${PLASMA_BENCH:-$PWD}"
# shellcheck source=/dev/null
source "${PB}/scripts/hpc/lib/common.sh"

case "${MACHINE}" in
    epyc7543) D_THREADS="32 16 8";          D_EXTRA="8192:32:32 8192:192:32" ;;
    aoba)     D_THREADS="64 48 32 16 8";    D_EXTRA=""; D_SIZES="1024 2048 4096" ;;   # モデルが最も外れるのは 7702 の 1024
    *)        D_THREADS="${MACHINE_P}";     D_EXTRA="" ;;
esac
KINDS=${KINDS:-"stamp pass tls perf perftls"}
THREADS=${THREADS:-${D_THREADS}}
SIZES=${SIZES:-${D_SIZES:-"4096"}}
NB_LIST=${NB_LIST:-"32 64 96 128 192"}
EXTRA=${EXTRA-${D_EXTRA}}
ROUNDS=${ROUNDS:-3}
IB_DIV=${IB_DIV:-4}
IB_SWEEP=${IB_SWEEP:-0}
IB_TABLE=${IB_TABLE:-}
if [ -n "${IB_TABLE}" ] && [ ! -f "${IB_TABLE}" ]; then echo "[ERROR] IB_TABLE が無い: ${IB_TABLE}"; exit 1; fi
IB_MIN=${IB_MIN:-8}
IB_STEP=${IB_STEP:-4}
TIMEOUT=${TIMEOUT:-600}
MAX_OTHER_CPU=${MAX_OTHER_CPU:-100}
FORCE=${FORCE:-0}
read -r -a KIND_LIST <<< "${KINDS}"
read -r -a THREAD_LIST <<< "${THREADS}"

hpc_setup
SO="${HERE}/shim/obshim.so"
if [ ! -f "${SO}" ] || [ "${HERE}/shim/obshim.c" -nt "${SO}" ]; then
    gcc -O2 -Wall -fPIC -shared -o "${SO}" "${HERE}/shim/obshim.c" -ldl -lpthread
fi
other_cpu() { ps -eo user:20,pcpu | awk -v me="$(id -un)" 'NR>1 && $1!=me {s+=$2} END{printf "%.0f", s+0}'; }
if [ "${MACHINE}" = epyc7543 ]; then
    oc=$(other_cpu)
    if [ "${oc}" -gt "${MAX_OTHER_CPU}" ] && [ "${FORCE}" != 1 ]; then
        echo "[ERROR] 他のユーザーの CPU 使用率の合計が ${oc}%（上限 ${MAX_OTHER_CPU}%）。共用機なので中止。FORCE=1 で無視できる"
        ps -eo user:20,pcpu,etime,args --sort=-pcpu | head -6
        exit 1
    fi
fi
# perf・strace が無ければ、その種類を外して続ける（AOBA の計算ノードで無い場合）
KL=()
for k in "${KIND_LIST[@]}"; do
    case "${k}" in
        stamp|pass|tls) KL+=("${k}") ;;
        perf|perftls)   if command -v perf > /dev/null; then KL+=("${k}"); else echo "[warn] perf が無いので ${k} を外す"; fi ;;
        strace|stracetls) if command -v strace > /dev/null; then KL+=("${k}"); else echo "[warn] strace が無いので ${k} を外す"; fi ;;
        *) echo "[ERROR] unknown kind: ${k}"; exit 1 ;;
    esac
done
KIND_LIST=("${KL[@]}")

# perf_event_paranoid が 2 以上（一般ユーザーはカーネルの試料を取れない）なら、ユーザー空間だけで取る
PERF_EV=cpu-clock
[ "$(cat /proc/sys/kernel/perf_event_paranoid 2>/dev/null || echo 2)" -ge 2 ] && PERF_EV=cpu-clock:u

# p がソケットを超える（AOBA の 128）ときは全ノードを使う
select_nodes() {
    local p=$1
    if [ "${p}" -gt "${MACHINE_P}" ]; then
        NODES=$(numactl -H | awk '/^available:/ {print "0-" $2 - 1}')
        SOCKET=all
        CORES_PER_NODE=$(lscpu -p=CPU,CORE,SOCKET,NODE | awk -F, '!/^#/ && $4 == 0 {print $2}' | sort -u | wc -l)
    else
        hpc_select_nodes "${p}"
    fi
}

# 条件 "size nb p ib"。IB_SWEEP=1 なら nb ごとに ib を IB_MIN〜nb/2 で振る
# $1=size $2=nb
ibs_of() {
    if [ "${IB_SWEEP}" = 1 ]; then seq "${IB_MIN}" "${IB_STEP}" $(( $2 / 2 ))
    elif [ -n "${IB_TABLE}" ]; then
        local v; v=$(awk -v s="$1" -v n="$2" '!/^#/ && $1 == s && $2 == n {print $3; exit}' "${IB_TABLE}")
        [ -n "${v}" ] || { echo "[ERROR] ${IB_TABLE} に size ${1} nb ${2} が無い" >&2; exit 1; }
        echo "${v}"
    else echo $(( $2 / IB_DIV )); fi
}
CONDS=()
for p in "${THREAD_LIST[@]}"; do
    for s in ${SIZES}; do for nb in ${NB_LIST}; do for ib in $(ibs_of "${s}" "${nb}"); do CONDS+=("${s} ${nb} ${p} ${ib}"); done; done; done
done
for e in ${EXTRA}; do IFS=: read -r s nb p <<< "${e}"; for ib in $(ibs_of "${s}" "${nb}"); do CONDS+=("${s} ${nb} ${p} ${ib}"); done; done

OUTDIR="results/benchmark/${CONFIG}_tau-cause_$(date +%Y%m%d_%H%M%S)"
mkdir -p "${OUTDIR}/raw" "${OUTDIR}/shim" "${OUTDIR}/perf" "${OUTDIR}/strace"
CSV="${OUTDIR}/runs.csv"
echo "round,kind,mode,threads,size,nb,ib,Time_sec,GFlops,freq,other_cpu_before,load1_before,exit,elapsed_sec" > "${CSV}"

MAX_P=$(printf '%s\n' "${THREAD_LIST[@]}" | sort -n | tail -n 1)
select_nodes "${MAX_P}"
hpc_meta > "${OUTDIR}/meta.txt"
LIB=$(readlink -f "$(ldd "${PLASMA_TEST}" | awk '/libopenblas/ {print $3}')")
{
    echo
    echo "# === 計測条件 ==="
    echo "MACHINE=${MACHINE} KINDS=${KIND_LIST[*]} THREADS=${THREADS} SIZES=${SIZES} NB_LIST=${NB_LIST} EXTRA=${EXTRA} ROUNDS=${ROUNDS} IB_DIV=${IB_DIV} IB_SWEEP=${IB_SWEEP} IB_MIN=${IB_MIN} IB_STEP=${IB_STEP} IB_TABLE=${IB_TABLE}"
    [ -n "${IB_TABLE}" ] && { echo "# IB_TABLE の中身"; cat "${IB_TABLE}"; }
    echo "perf: $(perf --version 2>&1 | head -1)   strace: $(strace -V 2>&1 | head -1)"
    echo "perf_event_paranoid=$(cat /proc/sys/kernel/perf_event_paranoid 2>/dev/null) kptr_restrict=$(cat /proc/sys/kernel/kptr_restrict 2>/dev/null) PERF_EV=${PERF_EV}"
    echo "THP=$(cat /sys/kernel/mm/transparent_hugepage/enabled 2>/dev/null)"
    echo "libopenblas: ${LIB}"; md5sum "${LIB}"
    python3 -c "import ctypes,sys; l=ctypes.CDLL(sys.argv[1]); l.openblas_get_config.restype=ctypes.c_char_p; print('openblas_get_config:', l.openblas_get_config().decode())" "${LIB}"
    readelf -d "${LIB}" | grep NEEDED
    echo "obshim md5: $(md5sum "${SO}" | cut -d' ' -f1)"
} >> "${OUTDIR}/meta.txt"
# alloc／free の機械語（perf の命令の位置 sym+off と突き合わせる）
nm -D -S "${LIB}" | awk '$4 ~ /^blas_memory_(alloc|free)$/ {print $1, $2, $4}' | while read -r addr size name; do
    s=$((16#${addr})); e=$((s + 16#${size}))
    echo "### ${name} 0x${addr} size 0x${size}"
    objdump -d --no-show-raw-insn --start-address=${s} --stop-address=${e} "${LIB}" | awk 'NR > 6'
done > "${OUTDIR}/objdump_blas_memory.txt" 2>&1 || true
# libgomp の記号と機械語（12-01 に追加。perf の [unknown] を GOMP_task からの位置で区分けするため。d_flow_libgomp.py と同じ方法）
GOMP=$(ldd "${PLASMA_TEST}" | awk '/libgomp/ {print $3; exit}')
if [ -n "${GOMP}" ]; then
    GOMP=$(readlink -f "${GOMP}")
    { echo "libgomp: ${GOMP}"; md5sum "${GOMP}"; } > "${OUTDIR}/libgomp_info.txt"
    nm -D -S "${GOMP}" > "${OUTDIR}/libgomp_nm.txt" 2>&1 || true
    objdump -d --no-show-raw-insn "${GOMP}" 2>/dev/null | gzip > "${OUTDIR}/libgomp_objdump.txt.gz" || true
fi
for P in "${THREAD_LIST[@]}"; do
    select_nodes "${P}"
    hpc_set_cond close bind
    hpc_check_cores "${P}"
    hpc_check_affinity "${P}" close "${OUTDIR}/affinity_p${P}.txt"
done
echo "output: ${OUTDIR}"
hpc_snapshot "開始" | tee -a "${OUTDIR}/meta.txt"

mode_of() { case "$1" in stamp|perf|strace) echo stamp ;; pass) echo pass ;; tls|perftls|stracetls) echo tls ;; esac; }

# 1 実行。$1=kind $2=round $3=size $4=nb $5=p $6=ib
run_one() {
    local kind=$1 round=$2 size=$3 nb=$4 P=$5 ib=$6 mode
    mode=$(mode_of "${kind}")
    local tag="${kind}_p${P}_s${size}_nb${nb}_r${round}"
    [ "${IB_SWEEP}" = 1 ] && tag="${kind}_p${P}_s${size}_nb${nb}_ib${ib}_r${round}"
    local raw="${OUTDIR}/raw/${tag}.txt" sj="${OUTDIR}/shim/${tag}.jsonl" freq="" ex=0 t0=${SECONDS}
    local oc1 ld1
    oc1=$(other_cpu); ld1=$(cut -d' ' -f1 /proc/loadavg)
    select_nodes "${P}"
    hpc_set_cond close bind
    export OMP_NUM_THREADS="${P}"
    local -a cmd=(numactl "${NUMACTL_ARGS[@]}" env LD_PRELOAD="${SO}" OBSHIM_MODE="${mode}" OBSHIM_OUT="${sj}"
                  "${PLASMA_TEST}" dgeqrf --dim="${size}x${size}" --nb="${nb}" --ib="${ib}" --test=n)
    case "${kind}" in
        stamp|pass|tls)
            timeout "${TIMEOUT}" "${cmd[@]}" > "${raw}" 2>&1 || ex=$? ;;
        perf|perftls)
            # 試料の間隔：短い実行（size ≤ 2048）は細かく（11-18 も size ≤ 1024 は 9999）
            if   [ "${size}" -le 2048 ]; then freq=9999
            elif [ "${nb}" -le 64 ]; then freq=999; else freq=1999; fi
            [ "${P}" -ge 64 ] && freq=$(( freq / 2 ))
            local pd="${OUTDIR}/perf/${tag}.data"
            timeout "${TIMEOUT}" perf record -k CLOCK_MONOTONIC -e "${PERF_EV}" -F "${freq}" -o "${pd}" -- "${cmd[@]}" \
                > "${raw}" 2> "${OUTDIR}/perf/${tag}.rec.txt" || ex=$? ;;
        strace|stracetls)
            timeout "${TIMEOUT}" strace -f -ttt -o "${OUTDIR}/strace/${tag}.trace" \
                -e trace=mmap,munmap,mprotect,madvise,brk,mremap,futex,sched_yield,clone,clone3 \
                "${cmd[@]}" > "${raw}" 2>&1 || ex=$? ;;
    esac
    local t gf
    read -r t gf < <(awk '$3 ~ /^[0-9]+\.[0-9]+$/ && $4 ~ /^[0-9]+\.[0-9]+$/ {print $3, $4; exit}' "${raw}" || true)
    case "${kind}" in
        perf|perftls)
            perf script -i "${pd}" --show-task-events -F comm,tid,time,ip,sym,symoff,dso 2> "${OUTDIR}/perf/${tag}.script.err" \
                | tee >( [ "${round}" = 1 ] && gzip -c > "${OUTDIR}/perf/${tag}.script.gz" || cat > /dev/null ) \
                | python3 "${HERE}/reduce_perf.py" --shim "${sj}" --threads "${P}" --time "${t:-0}" --freq "${freq}" \
                      --out "${OUTDIR}/perf/${tag}" || echo "[warn] reduce 失敗: ${tag}" | tee -a "${OUTDIR}/run.log"
            rm -f "${pd}" ;;
        strace|stracetls)
            python3 "${HERE}/reduce_strace.py" "${OUTDIR}/strace/${tag}.trace" --shim "${sj}" --time "${t:-0}" \
                --out "${OUTDIR}/strace/${tag}.csv" || echo "[warn] reduce 失敗: ${tag}" | tee -a "${OUTDIR}/run.log"
            rm -f "${OUTDIR}/strace/${tag}.trace" ;;
    esac
    [ "${ex}" -ne 0 ] && echo "[warn] 終了コード ${ex}: ${tag}" | tee -a "${OUTDIR}/run.log"
    echo "${round},${kind},${mode},${P},${size},${nb},${ib},${t:-},${gf:-},${freq},${oc1},${ld1},${ex},$(( SECONDS - t0 ))" >> "${CSV}"
    printf "r%d %-9s p%-3d size %5d nb %3d  %8s s  %8s GFlops  other_cpu %s%%  (%d sec)\n" \
        "${round}" "${kind}" "${P}" "${size}" "${nb}" "${t:--}" "${gf:--}" "${oc1}" "${SECONDS}"
}

echo "===== start（条件 ${#CONDS[@]} × 種類 ${#KIND_LIST[@]} × ${ROUNDS} 回）====="
SECONDS=0
nk=${#KIND_LIST[@]}
for round in $(seq 1 "${ROUNDS}"); do
    for c in "${CONDS[@]}"; do
        read -r size nb P ib <<< "${c}"
        for i in $(seq 0 $(( nk - 1 ))); do
            run_one "${KIND_LIST[$(( (i + round) % nk ))]}" "${round}" "${size}" "${nb}" "${P}" "${ib}"
        done
    done
    echo "--- round ${round} 終わり: $(uptime) / other_cpu=$(other_cpu)% ---" | tee -a "${OUTDIR}/run.log"
done
echo "===== end (${SECONDS} sec) ====="
hpc_snapshot "終了" | tee -a "${OUTDIR}/meta.txt"
echo "結果: ${OUTDIR}（これを devbox-lab の ~/Download/<epyc|aoba>/ に持ち帰る。perf.data と strace の生の出力は消してある）"
