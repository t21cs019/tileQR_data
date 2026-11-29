#!/usr/bin/env bash
# b_check_runtime.sh — その計算機の plasmatest が、どの OpenMP のランタイムと BLAS に結び付くかを記録する（読むだけ。何も書き換えない）
#
#   使い方（計測したときと同じシェル＝同じ LD_LIBRARY_PATH で）:
#     bash b_check_runtime.sh                      # plasmatest は ~/Library/plasma/bin/plasmatest
#     PLASMA_TEST=/別の/plasmatest bash b_check_runtime.sh
#   出力: ~/runtime_check_<ホスト名>_<時刻>.txt（これを devbox-lab に持ち帰る）
#   かかる時間: 数秒（size 256 の QR を 2 スレッドで 1 回だけ流す）
set -u
P="${PLASMA_TEST:-$HOME/Library/plasma/bin/plasmatest}"
OUT="$HOME/runtime_check_$(hostname -s)_$(date +%Y%m%d_%H%M%S).txt"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

{
echo "# runtime check  host=$(hostname)  date=$(date -Iseconds)  user=$(id -un)"
echo "# plasmatest=$P"
echo "# LD_LIBRARY_PATH=${LD_LIBRARY_PATH:-}"
echo "# LD_PRELOAD=${LD_PRELOAD:-}"
[ -x "$P" ] || { echo "[ERROR] plasmatest が無い・実行できない: $P"; exit 1; }

echo; echo "## 1. CPU"
lscpu | grep -E '^(Model name|モデル名|Socket|ソケット数|Core|コアあたり|Thread)' || true

echo; echo "## 2. ldd（NEEDED の解決先）"
ldd "$P"

echo; echo "## 3. RPATH / RUNPATH / NEEDED"
readelf -d "$P" 2>/dev/null | grep -E 'RPATH|RUNPATH|NEEDED' || echo "(readelf なし)"

echo; echo "## 4. ライブラリの実体と日付（秒まで）"
for lib in "$P" $(ldd "$P" | awk '/=> \// {print $3}' | grep -E 'plasma|openblas|blas|lapack|mkl|gomp|iomp'); do
    r="$(readlink -f "$lib")"
    ls -l --time-style=full-iso "$r"
    md5sum "$r" 2>/dev/null
done

echo; echo "## 5. パッケージ（libgomp の版など。分かる範囲）"
for lib in $(ldd "$P" | awk '/=> \// {print $3}' | grep -E 'gomp|iomp'); do
    r="$(readlink -f "$lib")"
    (dpkg -S "$r" 2>/dev/null || rpm -qf "$r" 2>/dev/null || echo "$r: パッケージ外") | head -3
done
gcc --version 2>/dev/null | head -1

echo; echo "## 6. openblas_get_config"
OB="$(ldd "$P" | awk '/libopenblas/ {print $3; exit}')"
if [ -n "$OB" ]; then
    python3 - "$OB" <<'PY' 2>&1 || echo "(python3 で読めなかった)"
import ctypes, sys
l = ctypes.CDLL(sys.argv[1]); l.openblas_get_config.restype = ctypes.c_char_p
print(sys.argv[1], "->", l.openblas_get_config().decode())
PY
else
    echo "(libopenblas は ldd に無い)"
fi

echo; echo "## 7. LD_DEBUG=bindings（実際に結び付いた先。size 256・2 スレッド・1 回）"
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 LD_DEBUG=bindings LD_DEBUG_OUTPUT="$TMP/ld" \
    timeout 60 "$P" dgeqrf --dim=256x256 --nb=64 --ib=16 --test=n > "$TMP/run.txt" 2>&1
echo "exit=$?"
tail -3 "$TMP/run.txt"
cat "$TMP"/ld.* 2>/dev/null > "$TMP/all"
echo "### OpenMP の名前（GOMP_* / omp_* / __kmpc_*）: 呼び出し元 → 結び付き先 の数"
grep -E "symbol \`(GOMP_|omp_|__kmpc_)" "$TMP/all" \
  | sed -nE 's/.*binding file ([^ ]+) \[[0-9]+\] to ([^ ]+) \[[0-9]+\].*/\1 -> \2/p' \
  | sed -E 's#[^ ]*/##g' | sort | uniq -c
echo "### BLAS の名前（cblas_dgemm / dgemm_ / cblas_dtrmm）"
grep -E "symbol \`(cblas_dgemm|dgemm_|cblas_dtrmm)'" "$TMP/all" \
  | sed -nE 's/.*binding file ([^ ]+) \[[0-9]+\] to ([^ ]+) \[[0-9]+\]: normal symbol `([^'"'"']+).*/\3: \1 -> \2/p' \
  | sed -E 's#/[^ ]*/##g' | sort | uniq -c
} > "$OUT" 2>&1

echo "書いた: $OUT"
grep -A30 '^### OpenMP' "$OUT"
