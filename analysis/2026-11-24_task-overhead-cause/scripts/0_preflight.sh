#!/usr/bin/env bash
# =============================================================================
# 0_preflight.sh — 計測の前の確認（EPYC 7543・AOBA 共通。計測はしない、1〜2分）
#
#   1. 他のジョブ（EPYC 7543 は共用機）
#   2. perf・strace が使えるか（perf -k CLOCK_MONOTONIC を含む）
#   3. OpenBLAS の版・ビルドの設定（openblas_get_config）、NEEDED、blas_memory_alloc が PLT 経由か
#   4. OpenMP のランタイムがどれに結び付くか（LD_DEBUG=bindings。週次まとめの「次にやること」の行）
#   5. obshim.so をビルドし、plasmatest で n_alloc が数えられるか（＝差し替えが効くか）
#
#   使い方（plasma-bench の直下で。ブランチ feat/tau-campaign）:
#       S=<このディレクトリ>          # scripts/ を持っていった場所
#       MACHINE=epyc7543 bash $S/0_preflight.sh 2>&1 | tee preflight_$(date +%Y%m%d_%H%M%S).txt
#       MACHINE=aoba     bash $S/0_preflight.sh 2>&1 | tee ...     # AOBA はログインノードで 1〜3、計算ノード（qsub）で全部
#   出力をそのまま devbox-lab のチャットに渡す。
# =============================================================================
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PB="${PLASMA_BENCH:-$PWD}"
MACHINE=${MACHINE:?MACHINE=epyc7543 か MACHINE=aoba を付ける}
export MACHINE
echo "# preflight $(date '+%F %T') host=$(hostname) user=$(id -un) kernel=$(uname -r) MACHINE=${MACHINE}"

echo; echo "## 1. 他のジョブ"
uptime
ps -eo user:20,pcpu,etime,args --sort=-pcpu | head -6
echo "other_users_cpu_pct=$(ps -eo user:20,pcpu | awk -v me="$(id -un)" 'NR>1 && $1!=me {s+=$2} END{printf "%.0f", s}')"

echo; echo "## 2. perf・strace"
for c in perf strace gcc python3 numactl objdump readelf nm; do printf '%-8s ' "$c"; command -v "$c" || echo "なし"; done
perf --version 2>&1 | head -1; strace -V 2>&1 | head -1
echo "perf_event_paranoid=$(cat /proc/sys/kernel/perf_event_paranoid 2>/dev/null) kptr_restrict=$(cat /proc/sys/kernel/kptr_restrict 2>/dev/null)"
echo "THP=$(cat /sys/kernel/mm/transparent_hugepage/enabled 2>/dev/null)"
if command -v perf > /dev/null; then
    tmp=$(mktemp -d)
    PEV=cpu-clock; [ "$(cat /proc/sys/kernel/perf_event_paranoid 2>/dev/null || echo 2)" -ge 2 ] && PEV=cpu-clock:u
    echo "perf の事象: ${PEV}"
    perf record -k CLOCK_MONOTONIC -e "${PEV}" -F 999 -o "${tmp}/p.data" -- sh -c 'i=0; while [ $i -lt 200000 ]; do i=$((i+1)); done' > "${tmp}/rec.txt" 2>&1
    echo "perf record -k CLOCK_MONOTONIC exit=$?"; grep -v WARNING "${tmp}/rec.txt" | tail -2
    perf script -i "${tmp}/p.data" -F comm,tid,time,ip,sym,symoff,dso 2>/dev/null | head -2
    echo "monotonic now: $(awk '{print $1}' /proc/uptime)（perf の time 列がこれに近い桁なら CLOCK_MONOTONIC）"
    rm -rf "${tmp}"
fi

echo; echo "## 3. OpenBLAS"
# shellcheck source=/dev/null
source "${PB}/scripts/hpc/lib/common.sh"
hpc_setup
LIB=$(ldd "${PLASMA_TEST}" | awk '/libopenblas/ {print $3}')
REAL=$(readlink -f "${LIB}")
echo "PLASMA_TEST=${PLASMA_TEST}"
ldd "${PLASMA_TEST}" | grep -E 'plasma|openblas|mkl|gomp|iomp'
echo "libopenblas: ${LIB} -> ${REAL}"; md5sum "${REAL}"
python3 - "${LIB}" <<'EOF'
import ctypes, sys
l = ctypes.CDLL(sys.argv[1])
l.openblas_get_config.restype = ctypes.c_char_p
print("openblas_get_config:", l.openblas_get_config().decode())
for f in ("openblas_get_parallel", "openblas_get_num_threads", "openblas_get_num_procs"):
    try:
        print(f, getattr(l, f)())
    except AttributeError:
        print(f, "なし")
EOF
echo "NEEDED:"; readelf -d "${REAL}" | grep NEEDED
echo "blas_memory_alloc の公開と PLT："
nm -D -S "${REAL}" | grep -E ' blas_memory_(alloc|free)$'
echo "JUMP_SLOT: $(objdump -R "${REAL}" | grep -cE 'JUMP_SLOT +blas_memory_(alloc|free)')（2 なら PLT 経由＝LD_PRELOAD で差し替えられる）"
echo "PLT からの呼び出し箇所: $(objdump -d --no-show-raw-insn "${REAL}" | grep -cE 'call.*<blas_memory_alloc@plt>')"
# ビルドに USE_TLS が入っていると関数の中身が違う（get_memory_table を使う）
nm "${REAL}" 2>/dev/null | grep -c get_memory_table | sed 's/^/get_memory_table の symbol（.symtab があれば）: /'

echo; echo "## 4. OpenMP のランタイムの結び付き（LD_DEBUG=bindings）"
hpc_select_nodes 8
hpc_set_cond close bind
OMP_NUM_THREADS=8 LD_DEBUG=bindings LD_DEBUG_OUTPUT=/tmp/ldd_bind_$$ \
    numactl "${NUMACTL_ARGS[@]}" "${PLASMA_TEST}" dgeqrf --dim=256x256 --nb=64 --ib=16 --test=n > /dev/null 2>&1
cat /tmp/ldd_bind_$$.* 2>/dev/null | grep -E "symbol \`(GOMP_parallel|GOMP_task|omp_get_wtime|__kmpc_fork_call|blas_memory_alloc)'" \
    | sed -E 's/^ *[0-9]+: *//' | sort | uniq | head -12
rm -f /tmp/ldd_bind_$$.*

echo; echo "## 5. obshim のビルドと試し（p = 8、size 1024、nb 32）"
gcc -O2 -Wall -fPIC -shared -o "${HERE}/shim/obshim.so" "${HERE}/shim/obshim.c" -ldl -lpthread && echo "build ok: ${HERE}/shim/obshim.so"
for m in pass tls; do
    o=$(mktemp)
    OMP_NUM_THREADS=8 numactl "${NUMACTL_ARGS[@]}" env LD_PRELOAD="${HERE}/shim/obshim.so" OBSHIM_MODE=${m} OBSHIM_OUT="${o}" \
        "${PLASMA_TEST}" dgeqrf --dim=1024x1024 --nb=32 --ib=8 --test=n | awk '$3 ~ /^[0-9]+\.[0-9]+$/ && $4 ~ /^[0-9]+\.[0-9]+$/ {print "Time=" $3 " Gflop/s=" $4; exit}'
    python3 - "${o}" "${m}" <<'EOF'
import json, sys
for l in open(sys.argv[1]):
    d = json.loads(l)
    if d["type"] == "meta":
        print(sys.argv[2], "meta:", {k: d[k] for k in ("tsc_hz", "threads_seen", "stamps", "distinct_buffers", "real_alloc_found")})
    elif d["type"] == "phase" and d["phase"] == 1:
        print(sys.argv[2], f"phase1: n_alloc={d['n_alloc']} cyc/alloc={d['cyc_alloc'] / max(d['n_alloc'], 1):.0f} cyc/free={d['cyc_free'] / max(d['n_free'], 1):.0f}")
    elif d["type"] == "caller":
        print(sys.argv[2], "caller:", d["sym"], d["n"])
EOF
    rm -f "${o}"
done
echo "（pass の n_alloc が 0 なら、この libopenblas では差し替えが効かない。司令塔に戻る）"
echo; echo "# preflight 終わり"
