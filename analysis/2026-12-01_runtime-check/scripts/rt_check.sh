#!/bin/bash
# 計測機で、plasmatest・OpenBLAS・PLASMA がどの OpenMP ランタイムと BLAS に結び付くかを調べる。
# 結果は ~/runtime_check_<host>_<日付>.txt。devbox-lab の ~/Download に置いてもらい、
# analysis/2026-12-01_runtime-check/data/ に写して machines.yaml の runtime: に反映する。
# 使い方: bash rt_check.sh          … 自宅機など（ホーム全体と /usr/local /opt を探す）
#         bash rt_check.sh narrow   … AOBA など共有の機械（~/Library と ~/Download だけ探す）
out=~/runtime_check_$(hostname)_$(date +%Y%m%d).txt
exec > >(tee "$out") 2>&1
echo "== host"; hostname; date -Is; uname -r; grep PRETTY /etc/os-release
echo "== compilers"; gcc --version | head -1; gfortran --version | head -1; which icx icc ifx ifort 2>/dev/null
echo "== LD_LIBRARY_PATH"; echo "$LD_LIBRARY_PATH"
pat=( \( -name plasmatest -o -name 'libopenblas*.so*' -o -name 'libplasma*.so*' \) -type f )
if [ "$1" = narrow ]; then
  roots=(~/Library ~/Download); sys=()
else
  roots=(~); sys=(/usr/local /opt /usr/lib/x86_64-linux-gnu)
fi
echo "== search (${roots[*]} ${sys[*]})"
{ timeout 60 find "${roots[@]}" -xdev -maxdepth 6 "${pat[@]}" 2>/dev/null
  [ ${#sys[@]} -gt 0 ] && timeout 30 find "${sys[@]}" -xdev -maxdepth 4 "${pat[@]}" 2>/dev/null
} | grep -vE '/\.cache/|site-packages|/\.venv/' | sort -u > /tmp/rt_cands_$$.txt
cat /tmp/rt_cands_$$.txt
echo "== plasmatest"
grep '/plasmatest$' /tmp/rt_cands_$$.txt | while read -r b; do
  echo "--- $b"; ls -l --time-style=full-iso "$b"
  ldd "$b" | grep -Ei 'plasma|openblas|blas|lapack|mkl|gomp|iomp|not found'
  echo "[bindings]"
  LD_BIND_NOW=1 LD_DEBUG=bindings timeout 20 "$b" </dev/null 2>&1 >/dev/null \
    | grep -E "symbol \`(GOMP_[a-z_]+|omp_get_num_threads|__kmpc_fork_call|cblas_dgemm|dgemm_)'" \
    | sed -E 's/\[[0-9]+\]//g' | sort -u | head -30
done
echo "== libopenblas"
grep '/libopenblas[^/]*\.so' /tmp/rt_cands_$$.txt | while read -r l; do
  echo "--- $l"; ls -l --time-style=full-iso "$l"; readelf -d "$l" | grep NEEDED
  python3 -c "import ctypes,sys;x=ctypes.CDLL(sys.argv[1]);x.openblas_get_config.restype=ctypes.c_char_p;print(x.openblas_get_config().decode())" "$l" 2>&1 | tail -1
done
echo "== libplasma"
grep '/libplasma[^/]*\.so' /tmp/rt_cands_$$.txt | while read -r l; do
  echo "--- $l"; ls -l --time-style=full-iso "$l"; readelf -d "$l" | grep NEEDED
done
rm -f /tmp/rt_cands_$$.txt
echo "saved: $out"
