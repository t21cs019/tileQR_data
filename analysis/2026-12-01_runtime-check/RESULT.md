# OpenMP のランタイムと BLAS の各機での確認（2026-12-01）

[[2026-11-25_omp-runtime-followup_brief]] で「不明」だった構成のうち xeon-e3・calc・ryzen・dogwood を、同じ日の夕方に「推定」だった AOBA（ログインノード front1）と i3-8100 を、各機で `ldd`・`LD_BIND_NOW=1 LD_DEBUG=bindings`・`readelf -d`・`openblas_get_config()`・ファイルの日付（`ls --time-style=full-iso`）で調べた。出力は `data/runtime_check_*.txt`（2026-11-30〜12-01 に取得）。計測はしていない。

## 1. 結論

1. **4機種とも、計測に使った plasmatest は libgomp だけを使う。OpenBLAS 自体も libgomp をリンクしていて（`NEEDED`）、libiomp5 は混ざっていない。** PLASMA の `GOMP_task`・`GOMP_taskwait`・`GOMP_parallel` などと、OpenBLAS の中の `GOMP_parallel`・`omp_get_num_threads` は、すべて libgomp に結び付く。`cblas_dgemm` は自分でビルドした OpenBLAS（`~/Library/openblas`）に結び付く
2. **ビルドの日付と計測の日付を比べると、確認できた範囲は次のとおり。** 11-25 の方針（計測したときの記録が無いものは「推定」）に従うので、扱いはすべて推定（inferred）か不明（unknown）
   - **xeon-e3**：全部が推定。ビルドは 2026-09-05 19:45 UTC で、その3分後から計測している
   - **calc_s1**：全部が推定。**calc_s2**：09-13 の分（size 8192）だけが推定。05-11〜06-29 の分（size 1024・2048・4096）は、今のバイナリ（2026-08-03 ビルド）より前に取ったので不明のまま
   - **dogwood**：全部が推定。ビルドは 2026-08-03 07:58 JST で、その5分後に ssrfb を計測している
   - **ryzen7-5800x**：size 1024 と、size 2048・4096 の nb 404〜512 は推定。size 2048・4096 の nb 32〜400（学部時代のデータ）は、ビルド（2025-10-29）より前に取ったので不明。**この2つは同じ CSV に連結されている**
3. **ryzen と dogwood の OpenBLAS は 0.3.30.dev で、0.3.28 ではない。** 11-25 の表は setup スクリプト（OpenBLAS 0.3.28）から 0.3.28 と推定していた。しかし `tileQR_bench/setup/install_openblas.sh` は、`~/Library/openblas/lib/libopenblas.so` が既にあればビルドを飛ばす（20〜23 行）。そのため、前からある OpenBLAS がそのまま使われていた。**ほかの自宅機など 12 構成の「0.3.28」も同じ理由で外れている可能性がある**。ただし、OpenMP のランタイムの推定（libgomp）は揺らがない（0.3.30.dev も `USE_OPENMP` で libgomp）
4. **dogwood には MKL＋libiomp5 の古い PLASMA が2つ残っている**（`/opt/plasma`、2024-04-17、root 所有／`~/Library/a/plasma`、2024-11-15）。計測スクリプト（`tileQR_bench/setup/config.sh` 27 行の `PLASMA_TEST=~/Library/plasma/bin/plasmatest`）はこれらを呼ばない。どちらも今は `libmkl_intel_lp64.so.2 => not found` なので動かない
5. **AOBA と i3-8100（夕方に追加）も libgomp。** AOBA は、PLASMA が 2026-09-05 01:36 JST、OpenBLAS 0.3.28 が 06-07 22:12 JST のビルド。aoba-b_s1 と aoba-b_s2 の 09 月の分は推定。**aoba-b_s2 の 06-07 の 5 件（size 4096）は、PLASMA を 09-05 に作り直す前の計測なので、OpenMP のランタイムは不明に下げた**（OpenBLAS は同じもの）。i3-8100 は 2026-06-23 のビルドで、計測（09-13〜14）より前なので推定。§5
6. **AOBA のログインノードでは、`~/Library/plasma/bin/plasmatest` がシステムの `/usr/lib64/libopenblas.so.0` を読む。** ログインシェルの `LD_LIBRARY_PATH` が、存在しない `~/Library/openblas/lib64` を指しているため。**計測のジョブは `plasma-workspace/setup/config.sh` で `~/Library/openblas/lib` に向け直すので、過去のデータには影響しない**（09-05 のジョブ出力と 11-01 以降の meta の `ldd` で確認）。ただし、ログインノードで手で plasmatest を動かすと、別の BLAS で測ることになる
7. **「学部時代」の記述の訂正。** xeon-e3 のデータは 2026-09-05〜13 の計測で、学部時代のデータではない（ユーザーによると、学部時代のデータを仮で分析したことがあり、それと取り違えていた）。machines.yaml の note を直した。ryzen7-5800x は本当に学部時代の分を含む（curation.yaml `ryzen7-5800x-qr_sweep-nb404-512-merged`）

## 2. 機種ごとの結果

| 機種 | OS・GCC | 計測で使う plasmatest（ビルド） | OpenBLAS（ビルド） | OpenBLAS の設定 |
|---|---|---|---|---|
| xeon-e3（E3-1220 v3） | Ubuntu 22.04・GCC 11.4 | `~/Library/plasma`、PLASMA 25.5.27（2026-09-05 19:45 UTC） | 0.3.28（2026-09-05 19:44 UTC） | `NO_AFFINITY USE_OPENMP HASWELL MAX_THREADS=4` |
| calc（Xeon Silver 4214） | Ubuntu 22.04・GCC 11.4 | `~/Library/plasma`、PLASMA 25.5.27（2026-08-03 06:43 JST） | 0.3.28（2026-08-03 06:28 JST） | `NO_AFFINITY USE_OPENMP SKYLAKEX MAX_THREADS=24` |
| ryzen（Ryzen 7 5800X） | Ubuntu 22.04・GCC 11.4 | `~/Library/plasma`（`build-o3`、11.9 MB。2025-10-29 13:51 JST） | **0.3.30.dev**（2025-10-29 13:49 JST） | `NO_AFFINITY USE_OPENMP ZEN MAX_THREADS=16` |
| dogwood（i7-6900K） | Ubuntu 20.04・**GCC 9.4** | `~/Library/plasma`、PLASMA 25.5.27（2026-08-03 07:58 JST） | **0.3.30.dev**（2025-07-16 14:45 JST） | `NO_AFFINITY USE_OPENMP HASWELL MAX_THREADS=8` |

- 4機種とも、plasmatest の `ldd` にあるのは libplasma・libplasma_core_blas・libopenblas・libgomp だけ。libiomp5 と MKL は無い
- calc にはシステムの `openblas-pthread` 0.3.20 があり、uv のキャッシュには numpy・scipy の OpenBLAS もある。どれも plasmatest からは読まれない
- ryzen の plasmatest は、ほかの機種（1.7 MB）と大きさが違う。PLASMA の版かビルドの設定（`build-o3`）が違う。版は今回の出力からは分からない

### 2.1 ビルドと計測の時刻（計測ファイル名の時刻は、その機械の時計）

| 機種 | ビルドの最後 | 最初の計測 | ビルドより前の計測 |
|---|---|---|---|
| xeon-e3 | 09-05 19:45:15 UTC（plasmatest） | 09-05 19:48:22（ssrfb size 4096） | 無い |
| calc | 08-03 06:43:14 JST | 08-03 06:47:12（ssrfb size 4096） | calc_s2 の 05-11・06-08（size 4096）、06-25（size 1024）、06-29（size 2048） |
| dogwood | 08-03 07:58:59 JST | 08-03 08:04:15（ssrfb size 4096） | 無い |
| ryzen | 2025-10-29 13:51:35 JST | 2026-08-30 08:17:45（ssrfb size 1024） | size 2048・4096 の nb 32〜400（学部時代。`Ryzen7-5800X_16_*_trial*.csv` を連結したもの） |

xeon-e3・calc・dogwood は、ビルドの3〜5分後に最初の計測がある。計測ファイル名の時刻とビルドの時刻は、同じ時計で付いたとみてよい。

## 3. 判定（machines.yaml の `runtime:` に書いたもの）

| config | 範囲 | openmp_runtime | blas | status |
|---|---|---|---|---|
| xeon-e3-1220v3_s1_smt-off | 全部 | libgomp | openblas 0.3.28 | inferred |
| calc_s1_smt-off | 全部 | libgomp | openblas 0.3.28 | inferred |
| calc_s2_smt-off | `calc_size8192_*`（09-13） | libgomp | openblas 0.3.28 | inferred |
| calc_s2_smt-off | `calc_size{1024,2048,4096}_*`（05-11〜06-29） | unknown | unknown | unknown |
| dogwood_s1_smt-off | 全部 | libgomp | openblas 0.3.30.dev | inferred |
| ryzen7-5800x_s1_smt-on | `ryzen_size1024_*`、size 2048・4096 の nb 404〜512 | libgomp | openblas 0.3.30.dev | inferred |
| ryzen7-5800x_s1_smt-on | size 2048・4096 の nb 32〜400 | unknown | unknown | unknown |

11-25 の表と合わせた全体の数は次のとおり（machines.yaml の `runtime:` の項目の数）。範囲で分けたのは、calc_s2 が2つ、ryzen が3つ（size 1024／size 2048・4096 の nb 404〜512／同じく nb 32〜400）、EPYC が2つ、aoba-b_s2 が2つ。raw/qr_sweep のどのファイルも、ちょうど1つの項目に当たることを確かめた（nb で分けた ryzen を除く）。

- 11-25：22 行。確かめた 1、推定 15、不明 6
- 12-01：26 項目。確かめた 1、推定 21、不明 4（calc_s2 の 05〜06 月の分、ryzen の学部時代の分、aoba-b_s2 の 06-07 の分、EPYC の「2025-01-01」の 4 件）。夕方に AOBA と i3-8100 を足した後の数。aoba-b_s2 を2つに分けたので 1 項目増えた

## 4. 気になる点

- **calc_s2 の size 1024・2048・4096 は、ランタイムが不明のまま。** 11-18 の3機種に入っているのは calc_s1 なので、モデルの表には効かない。calc_s2 を使うときは注意する
- **ryzen の size 2048・4096 は、1つの CSV の中でビルドが違う。** nb 400 と 404 の境目で値が飛んでいないかは見ていない
- **自宅機など 11 構成（i3-8100 を確かめたので 12 から 1 減った）の OpenBLAS の版は、setup から推定した「0.3.28」のまま。** §1 の 3 の理由で外れている可能性がある。ランタイム（libgomp）の推定は変わらない。確かめるなら、各機で同じチェックを流す（今回の出力の形で 1 分ほど）
- 今回の確認は「今のバイナリ」の状態。`LD_LIBRARY_PATH` は setup の `config.sh` が `~/Library/openblas` を先頭に置くので、計測のときも同じ OpenBLAS を読んだと推定している

## 5. AOBA と i3-8100（2026-12-01 夕方に追加）

| 機種 | OS・GCC | plasmatest（ビルド） | OpenBLAS（ビルド） | OpenBLAS の設定 |
|---|---|---|---|---|
| AOBA（front1、ログインノード） | RHEL 8.10・GCC 8.5 | `~/Library/plasma`、PLASMA 25.5.27（2026-09-05 01:36 JST） | 0.3.28（2026-06-07 22:12 JST） | `NO_AFFINITY USE_OPENMP ZEN MAX_THREADS=128` |
| i3-8100 | Ubuntu 24.04・GCC 13.3 | `~/Library/plasma`、PLASMA 25.5.27（2026-06-23 03:49 UTC） | 0.3.28（2026-06-23 03:48 UTC） | `NO_AFFINITY USE_OPENMP HASWELL MAX_THREADS=4` |

- 2機種とも、PLASMA と OpenBLAS の `GOMP_*` はすべて libgomp に結び付く。OpenBLAS 自体も `NEEDED` に libgomp を持つ
- **AOBA の計測の時刻とビルド**：aoba-b_s1 は 09-05 08:57〜、aoba-b_s2 は 09-05 14:13〜09-06 と 06-07 23:52〜23:56（size 4096 の 5 件）。06-07 の分だけが、今の PLASMA より前に取ったもの。OpenBLAS は 06-07 22:12 のビルドなので、06-07 の分も同じ OpenBLAS で測ったとみられる
- **AOBA で計測したときの記録**：09-05 04:07 JST の ssrfb のジョブ出力（`~/Download/aoba/ssrfb_aoba_s2.o271737`、計算ノード）にある `ldd` は `~/Library/plasma/lib` と `~/Library/openblas/lib`。対象は NoFlush のバイナリで qr_sweep の plasmatest ではないので、status は推定のまま。11-01・11-25・12-01 のジョブの meta も `~/Library/openblas/lib` で、md5 は `5ab16532…`
- **AOBA のログインノードの `LD_LIBRARY_PATH`**：`~/Library/openblas/lib64:~/Library/plasma/lib64` が2回ずつ入っていて、その後ろに AOCL・AOCC・`/usr/lib64` が続く。OpenBLAS は `lib/` にしか無いので、`lib/` を向く RUNPATH を持たない `~/Library/plasma/bin/plasmatest` は、`/usr/lib64/libopenblas.so.0` を読む（build ディレクトリの plasmatest は RUNPATH で `~/Library/openblas/lib` を読む）。ジョブは `config.sh` が `~/Library/openblas/lib:~/Library/plasma/lib` を先頭に足すので問題ない。`lib64` の行をどこで足したかは分からない（`tileQR_bench/setup/config.sh` の `detect_libdir` は、`lib64` に .so があるときだけ `lib64` を返す）
- AOBA には AOCC（LLVM の libomp）もある。aoba-b_s2 の 06-07 の分は、当時の PLASMA がどのコンパイラだったか分からないので、ランタイムを決めつけずに不明とした

## 再現

各機で、次のどちらかを実行した。出力は `data/` にある。

- 1回目：2026-11-30 の会話のスクリプト（`find ~ /usr/local /opt` で探す）
- dogwood：`find` が終わらなかったので、`-xdev -maxdepth` と `timeout` を付けた版
