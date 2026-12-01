# REPORT — 2026-12-01_kernel-bench（EPYC 7543）

作業：EPYC 7543 上の Claude Code。指示書は `scripts/hpc/epyc7543/campaigns/2026-12-01_kernel-bench/TASK.md`。
結果の解釈はしていない（devbox-lab 側で行う）。

## 0. 流したときの版

| 手順 | plasma-bench の commit |
|---|---|
| 3.1 0_check・3.2 1_move_legacy・3.3 1回目 | 107a1f9 |
| 3.3 2回目・3.4・3.5・3.6 | 93804ee |
| このあと pull | 816a8c2（本番の途中では pull していない） |

## 1. 手順ごとの結果

### 3.1 0_check（`results/kernel-bench_check_20261201_002322`）

すべて期待どおり。

- other_users_cpu_pct=2
- legacy-iomp: 無い
- plasmatest md5 `7c9eec351fac895269ec44c5fb6a25b6`
- `~/Library/openblas`：`OpenBLAS 0.3.28 NO_AFFINITY USE_OPENMP ZEN MAX_THREADS=32`、libgomp にリンク、libiomp5 なし
- 道具：gcc・g++・gfortran 11.4.0、cmake 3.22.1、git 2.34.1、Python 3.10.12
- numactl はログで「無い」と出るが、`/usr/bin/numactl` にあり動く。`--version` オプションが無いので、確かめ方がそう表示しているだけ
- `~/Download/build_plasma/plasma` が無かったので、PLASMA は GitHub から clone した
- build_plasma_gomp: 無い。空きは 550 GB

### 3.2 1_move_legacy

`[ok] legacy_env:` が4行と `[完了]` が出た。`~/Library/legacy-iomp/README.txt` ができた。

```
[ok] legacy_env: plasmatest /home/kubota/Library/legacy-iomp/plasma/bin/plasmatest md5 7c9eec351fac895269ec44c5fb6a25b6
[ok] legacy_env: libplasma /usr/local/lib/libplasma.so.1.0 md5 c017ee30ece425e95743ca55054d5478
[ok] legacy_env: libplasma_core_blas /usr/local/lib/libplasma_core_blas.so.1.0 md5 ebe6627248a815856eebe7f170070040
[ok] legacy_env: libopenblas /usr/local/lib/libopenblas.so.0 md5 2ae44dc67ce2160906dcdecae227ab59
```

気になったこと：移したあと、過去の NoFlush（`legacy-iomp/Tune_SSRFB/NoFlush`、md5 a71fe1a0…）が読む
libplasma_core_blas が変わった。移す前は `~/Library/plasma/lib` の下、移したあとは `/usr/local/lib` の下（MKL・libiomp5 も読む）。
過去の NoFlush を使うときは注意が必要。

### 3.3 2_build_gomp

- **1回目（107a1f9）：cmake の設定の段階で失敗**（`results/kernel-bench_build_20261201_002339.log`）
  - 出たエラー：`FindBLAS.cmake:277: Unknown CMake command "pkg_check_modules"`
  - 原因：PLASMA の `CMakeLists.txt:39` が `set(BLA_PREFER_PKGCONFIG ON)` にしているのに、スクリプトが `-DCMAKE_DISABLE_FIND_PACKAGE_PkgConfig=ON` を渡していた
  - 失敗したときの作業ディレクトリは `~/Download/build_plasma_gomp.failed1` に移した（消していない）
  - `~/Library/plasma` はできていなかった（インストールの前で止まった）
- **直したもの：93804ee**（devbox-lab 側）
  - PkgConfig を無効にするフラグを外し、`PKG_CONFIG_LIBDIR=~/Library/openblas/lib/pkgconfig` を付けた
  - cmake が選んだ BLAS・LAPACK が `~/Library/openblas` の外なら止まる確認を足した
- **2回目（93804ee）：`[完了]`**（`results/kernel-bench_build_20261201_003512.log`）
  - cmake が選んだ BLAS・LAPACK の6行は、すべて `~/Library/openblas` の下だった
    （BLAS・LAPACK・CBLAS・LAPACKE の LIBRARIES、CBLAS・LAPACKE の INCLUDE_DIRS）

`~/Library/plasma/README.txt`：

```
PLASMA 548e0bd（2026-05-11）を GCC（libgomp）で作った。2026-12-01 00:35:21
OpenBLAS: /home/kubota/Library/openblas（OpenBLAS 0.3.28 NO_AFFINITY USE_OPENMP ZEN MAX_THREADS=32）
RPATH: /home/kubota/Library/plasma/lib;/home/kubota/Library/openblas/lib（--disable-new-dtags）
作業ディレクトリ: /home/kubota/Download/build_plasma_gomp。作り方: plasma-bench scripts/hpc/epyc7543/campaigns/2026-12-01_kernel-bench/2_build_gomp.sh
過去の iomp のものは /home/kubota/Library/legacy-iomp/
```

### 3.4 3_verify（`results/kernel-bench_verify_20261201_003531`）

最後は `[完了] NG なし`。

- md5：plasmatest 94778139…、kernel_bench 26cce294…、NoFlush 45afbfdd…
- 3つとも：libiomp5・MKL なし、libplasma は `~/Library/plasma/lib`、libopenblas は `~/Library/openblas/lib`、RPATH がある
- LD_DEBUG=bindings：libiomp5 へ 0 個、plasma・openblas から libgomp へ 12 個
- 正しさ（p = 32、size 1024）：`pass 4.12e-18 ... All tests passed`
- 参考の時間（size 4096）：スクリプトの不具合で時間が出ていない（下の 3 を見る）
- kernel_bench（core 1、nb 64、ib 16、20 回。CSV の列は kernel,nb,ib,size,n_it,mode,trans,init,mean,median,min,max）：

```
dgeqrt,64,16,4096,20,B,T,qr,4.150650002e-05,3.997099884e-05,3.960100003e-05,4.761099990e-05
dtsqrt,64,16,4096,20,B,T,qr,5.146625008e-05,4.700650061e-05,4.692099901e-05,1.349929989e-04
dormqr,64,16,4096,20,B,T,qr,3.177930048e-05,3.174599988e-05,3.159100015e-05,3.259100049e-05
dtsmqr,64,16,4096,20,B,T,qr,4.763410016e-05,4.718600030e-05,4.709100176e-05,5.583199891e-05
```

### 3.5 見積もり（`results/kernel-bench_20261201_003541`、STEP=32 REPS=e CHECK=0）

各カーネル 72 点。終わりまでの秒数は dgeqrt 17、dtsqrt 24、dormqr 19、dtsmqr 30。**T = 90 秒**。other_cpu は 2%。

- TASK.md（107a1f9）の式 T × 8 × 5 だと 1.0 時間になる。しかし点の数は 72 → 4084 で約 57 倍なので、この式は合っていない
- 見積もりのデータから計算し直すと 6.7〜7.1 時間（＋確かめ）。8 時間は下回るので、ユーザーに確かめてから流した
- 式は 816a8c2 で直された（× 8 → × 57）

### 3.6 本番（このディレクトリ）

- 始まり 00:54:06、確かめの終わり 06:23:33、**実際は 5 時間 29 分**
- 1回分：dgeqrt 約 730 秒、dtsqrt 約 1128 秒、dormqr 約 770 秒、dtsmqr 約 1275 秒（r1〜r5 の差は ±2 秒以内）
- 確かめ：06:19:14〜06:23:33（4 分 19 秒）
- 途中で止まったことはない

### 3.7 終わったあとの確認

| # | 確かめること | 期待 | 結果 |
|---|---|---|---|
| 1 | summary_<kernel>_r<1〜5>.csv の行数 | 20 個とも 4084 | 20 個とも 4084 |
| 2 | raw_<kernel>_r<1〜5>.csv.gz の行数 | 20 個とも 204200 | 20 個とも 204200 |
| 3 | mean・median が空か 0 の行 | 0 | 0 |
| 4 | run.log の other_cpu= | どれも 100 以下 | 2% が 18 回、1% が 2 回（超えた回はない） |
| 5 | check_*.csv の行数 | 4 つとも 208 | 4 つとも 208（check_dtsmqr_B_N_random_raw は 10400 ＝ 208 × 50） |
| 6 | clock.txt | 値が並んでいる | 330 行。最初の 1 行は 2800.000、そのあとは 3658〜3725 MHz（解釈しない） |
| 7 | other_users_cpu_pct_end | 100 以下 | 1 |

timer.txt：`wtick=1.000e-09`、`timer_overhead_median` は 3.000e-08（数行だけ 3.001e-08）。

## 2. 直したスクリプト

EPYC 側では直していない。どれも devbox-lab 側で直された。

- 93804ee：2_build_gomp.sh の PkgConfig の扱い（3.3 を見る）
- 816a8c2：TASK.md の見積もりの式（× 8 → × 57）と、3_verify の「参考の時間」が出ない不具合
  （`tail -1` が時間の行ではなく `% All tests passed` を取っていた）。
  816a8c2 は本番が終わってから pull したので、今回の 3_verify・本番は 93804ee のスクリプトで流した

## 3. 気になったこと（記録だけ）

- **RPATH の最後に `/usr/local/lib` が入っている。** plasmatest と libplasma・libplasma_core_blas の RPATH が
  `~/Library/plasma/lib:~/Library/openblas/lib:/usr/local/lib` になっている（`CMAKE_INSTALL_RPATH_USE_LINK_PATH=ON` によるものと思われる）。
  ldd と LD_DEBUG=bindings では、すべて `~/Library` の下から読み、libiomp5 への結び付きは 0 だった。
  今回はこのまま。次に作り直すときに外す（ユーザーの判断）
- 過去の NoFlush は、移したあと `/usr/local/lib` の libplasma_core_blas を読む（3.2 を見る）
- 0_check の numactl の「無い」は、確かめ方による表示（3.1 を見る）
- `~/Download/build_plasma_gomp.failed1` が残っている（3.3 の 1回目の作業ディレクトリ）

## 4. 持ち帰るもの（devbox-lab の `~/Download/epyc/` へ）

- `results/kernel-bench_check_20261201_002322/`
- `results/kernel-bench_build_20261201_002339.log`（1回目、失敗）
- `results/kernel-bench_build_20261201_003512.log`（2回目）
- `results/kernel-bench_verify_20261201_003531/`
- `results/kernel-bench_20261201_003541/`（見積もり）
- `results/kernel-bench_20261201_005406/`（本番、37 MB、この REPORT.md を含む）
