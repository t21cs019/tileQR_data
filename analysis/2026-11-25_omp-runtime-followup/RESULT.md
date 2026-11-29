# 過去のデータの OpenMP のランタイムの記録と、libgomp で計算が遅くなる原因の切り分け（2026-11-25）

指示書：`~/Documents/tileQR_research/chats/2026-11-25_omp-runtime-followup_brief.md`。決めたことは `INSTRUCTIONS.md`。計測はしていない。

## 1. 結論

1. **計測したときの記録でランタイムを確かめられるのは、不老・弐だけ。** 計測したときの meta 25 個（qr_sweep 20、ssrfb 5）の `ldd` すべてに libgomp があり、libiomp5 と MKL は 0 個。ほかの構成の `raw_data/` には CSV と lscpu などしか無く、`ldd` の記録は無い
2. **21 構成（EPYC は期間で2つに分けて 22 行）のうち、確かめた 1、推定 15、不明 6。** 推定の内訳は、libgomp が 14（AOBA の 2 構成と、自宅機など 12 構成）、libiomp5 が 1（EPYC 7543 の 2026 年の分）。不明は calc の 2 構成、dogwood、ryzen7-5800x、xeon-e3-1220v3、それに EPYC の size 4096 の 4 件（日付が「2025-01-01」）
3. **期間で分ける必要があるのは EPYC 7543 だけ。** size 4096 の 4 件は時計が合っていなかったときの記録で、いつ・どのビルドで測ったか分からない。同じ size で「今回の計測が過去のベンチマークより 2〜3 割速い」という食い違いが残っている（task-overhead-cause §4.6）。ほかの構成は、記録の範囲ではビルドを作り直した形跡が無い（ただし、記録が無いので無いことの証明にはならない）
4. **記録の場所は `spec/machines.yaml` の configs の `runtime:`（期間のリスト）。** 状態は `verified`／`inferred`／`unknown` の3つ。書き込みは司令塔で行う（§3 に断片を置いた）
5. **切り分けの計画は、待ち方をそろえる 2×2（§4）。** EPYC 7543・p = 32 で 6 点、Time 5 回と perf 3 回（perf はイベントの組 A・B に分けて各 3 回）。264 回で、本計測が約 7 分、preflight を入れて約 10 分。前回の計測の形（plasma-bench のブランチに TASK.md を置く）で流す。下書きは `TASK_draft.md`

## 2. 構成ごとのランタイムと BLAS（完了条件1。`data/a_runtime_by_config.csv`、`scripts/a_provenance.py`）

| 構成 | 期間（raw のファイル名の日付） | OpenMP | BLAS | 判定 | 根拠 | 不明・推定の確かめ方 |
|---|---|---|---|---|---|---|
| flow2-t1_s1_smt-off | 2026-11-10 | libgomp（GCC 11.5） | OpenBLAS 0.3.28（自前） | **確かめた** | 計測したときの meta 25 個の `ldd` すべてに libgomp、libiomp5・MKL は 0（`raw_data/flow2-t1_s1_smt-off/*_meta.txt`）。版は epyc-libgomp §2.1 | — |
| aoba-b_s1_smt-off | 2026-09-05〜06 | libgomp | OpenBLAS（自前。0.3.28 と推定） | 推定 | `ldd` の記録は計測より後の 11-01 のジョブの meta（`~/Download/aoba/flow_bind-ab_20261101_163609/meta.txt`）にしか無い。インストールスクリプト（下の注） | AOBA で `~/Library/{openblas,plasma}` の日付と `openblas_get_config` を見る。計測したときのジョブの出力（`.o`）が残っていれば、その中の `ldd` |
| aoba-b_s2_smt-off | 2026-06-07〜09-06 | libgomp | 同上 | 推定 | s1 と同じ。06-07 の 3 件は、09 月の前に作り直していないかが分からない | s1 と同じ |
| epyc_s1_smt-off（2026 年の分） | 2026-06-17〜10-27 | libiomp5（oneAPI 2025.2） | OpenBLAS 0.3.30.dev（`/usr/local/lib`） | 推定 | 今の plasmatest（2025-11-04）と `/usr/local/lib` の libplasma（2025-07-28）は、日付が計測より古い。11-10・11-24 の `LD_DEBUG=bindings` では、OpenMP の名前はすべて libiomp5、BLAS は OpenBLAS に結び付く | 推定のまま。`ls -l --time-style=full-iso` で、ライブラリの日付が計測より古いことを秒まで残すと根拠が足りる |
| epyc_s1_smt-off（size 4096 の 4 件） | 「2025-01-01 01:01:02〜05」 | 不明 | 不明 | 不明 | 時計が合っていなかったときの日付（`docs/CHANGELOG.md`「出所が怪しいまま取り込んだもの」）。どのビルドで測ったか分からない | 記録からは確かめられない（計測した人の記憶か、当時の端末のログ） |
| calc_s1_smt-off | 2026-08-26〜28 | 不明 | 不明 | 不明 | 研究室の共用機（Xeon 4214）。計測したときのログが無い。EPYC と同じように、管理者が `/usr/local` に入れた MKL・libiomp5 のビルドを読んでいる可能性がある | calc で `ldd ~/Library/plasma/bin/plasmatest` と `LD_DEBUG=bindings`（11-10 の EPYC と同じ手順）。ファイルの日付 |
| calc_s2_smt-off | 2026-05-11〜09-13 | 不明 | 不明 | 不明 | calc_s1 と同じ。期間が長い | calc_s1 と同じ |
| dogwood_s1_smt-off | 2026-08-30〜09-13 | 不明 | 不明 | 不明 | 大学の機械（i7-6900K）。ログが無い | dogwood で `ldd` と `LD_DEBUG=bindings` |
| ryzen7-5800x_s1_smt-on | 学部時代、nb 404〜512 だけ 2026-08-30〜09-01 | 不明 | 不明 | 不明 | 学部時代のデータに 2026 年の分をつないだもの。研究室の共用機。ビルドの記録が無い | ryzen で `ldd` と `LD_DEBUG=bindings`（確かめられるのは 2026 年の分の推定まで） |
| xeon-e3-1220v3_s1_smt-off | 学部時代 | 不明 | 不明 | 不明 | 学部時代に計測したデータ。ビルドの記録が無い | 記録からは確かめられない |
| 自宅機など 12 構成：i3-10100（off・on）、i3-7100（off・on）、i3-8100、i5-7400、i5-8500、i5-9600、i7-7700（off・on）、ryzen5-7400f（off・on） | 2026-06-23〜09-16 | libgomp | OpenBLAS 0.3.28（自前） | 推定 | インストールスクリプト（下の注）。計測したときのログは無い | その機械で `ldd ~/Library/plasma/bin/plasmatest`（作り直していなければ） |

注：インストールスクリプトは plasma-workspace と tileQR_bench の `setup/`（最初のコミットは 2026-05-31 で、2026-06 以降のデータはすべてこれより後）。gfortran と cmake で PLASMA を、`make USE_THREAD=1 USE_OPENMP=1` で OpenBLAS 0.3.28 を `~/Library` にビルドする。Intel のコンパイラも MKL も使わないので、リンクされるのは libgomp だけになる。

- 推定の根拠は「今のバイナリ」か「インストールスクリプト」のどちらか。上の表の「根拠」の列で区別した
- EPYC の BLAS について：plasmatest の見出しは MKL で、MKL も読み込まれる。ただし `cblas_dgemm` などは OpenBLAS に結び付く（11-10 の `LD_DEBUG`）。記録には `blas: openblas` と書き、MKL は読み込まれるだけで使われないことを `basis` に書く

## 3. 記録の場所と書き方（完了条件2）

### 3.1 決めたこと

- 場所：`spec/machines.yaml` の各 config に `runtime:` を足す。期間で変わる構成にも対応できるよう、1 つしか無いときも**期間のリスト**にする
- 状態：`status: verified | inferred | unknown`
  - `verified`：計測したときの記録（そのジョブの meta の `ldd`、`LD_DEBUG`）がある
  - `inferred`：今のバイナリ・インストールスクリプト・ファイルの日付からの推定
  - `unknown`：根拠が無い
- `files:` は、その期間に当たる raw のファイル名の glob（省略したら全部）。`validate.py`・`COVERAGE.md` から、ファイルごとにランタイムを引けるようにするため
- 書き込みは司令塔で行う。書き込んだら tileQR_data の `docs/CHANGELOG.md` に1行足す。`COVERAGE.md` に列を出すか、`validate.py` で `runtime:` の無い config を警告するかは、書き込むときに決める（このチャットでは決めていない）
- これからの計測：plasma-bench の `hpc_meta` はもう `ldd`（plasma・openblas・mkl・gomp・iomp の行）を meta に残している（`scripts/hpc/lib/common.sh` 201〜207 行）。新しいデータは meta があれば `verified` にできる。`LD_DEBUG=bindings` の要約と `openblas_get_config`、libgomp の版を足すかは、週次まとめの「ジョブの meta.txt に libgomp の版…を残すか決める」で決める

### 3.2 書き込む断片（machines.yaml の configs の下。configs の冒頭の説明にも足す）

configs の冒頭のコメントに足す：

```yaml
  # runtime（2026-11-25 追加）: OpenMP のランタイムと BLAS。期間ごとのリスト。
  #   files           その期間に当たる raw/qr_sweep のファイル名の glob（省略 = 全部）
  #   openmp_runtime  libgomp | libiomp5 | unknown
  #   blas            openblas | mkl | unknown（読み込まれるだけで使われないものは書かない）
  #   status          verified（計測したときの ldd・LD_DEBUG がある）| inferred（今のバイナリ・
  #                   インストールスクリプト・日付からの推定）| unknown
  #   basis           根拠（1〜2 文）。check は inferred・unknown の確かめ方
  # 出典：analysis/2026-11-25_omp-runtime-followup/RESULT.md §2
```

各 config に足す（例。値は §2 の表と同じ）：

```yaml
  flow2-t1_s1_smt-off:
    runtime:
      - openmp_runtime: libgomp
        openmp_version: "GCC 11.5 (libgomp-11.5.0-14.el9)"
        blas: openblas
        blas_version: "0.3.28"
        status: verified
        basis: 計測したときの meta 25 個（raw_data/flow2-t1_s1_smt-off/*_meta.txt）の ldd すべてに libgomp、libiomp5・MKL は無い

  epyc_s1_smt-off:
    runtime:
      - files: "epyc_size*_t32_nb32-512_2026*"
        openmp_runtime: libiomp5
        openmp_version: "oneAPI 2025.2"
        blas: openblas
        blas_version: "0.3.30.dev (/usr/local/lib)"
        status: inferred
        basis: >
          今の plasmatest（2025-11-04）と /usr/local/lib の libplasma（2025-07-28）は計測より古い。
          11-10・11-24 の LD_DEBUG=bindings で OpenMP はすべて libiomp5、BLAS は OpenBLAS（MKL は読み込まれるだけ）
        check: /usr/local/lib と ~/Library/plasma の ls -l --time-style=full-iso を残す
      - files: "epyc_size4096_t32_nb32-512_20250101-*"
        openmp_runtime: unknown
        blas: unknown
        status: unknown
        basis: 日付は時計が合っていなかった値（docs/CHANGELOG.md）。いつ・どのビルドで測ったか分からない
        check: 記録からは確かめられない

  aoba-b_s1_smt-off:          # aoba-b_s2_smt-off も同じ（basis に「06-07 の 3 件は 09 月より前」を足す）
    runtime:
      - openmp_runtime: libgomp
        blas: openblas
        blas_version: "0.3.28 (推定)"
        status: inferred
        basis: ldd は計測より後の 11-01 のジョブの meta だけ（libgomp だけ）。plasma-workspace の setup は GCC と OpenBLAS（USE_OPENMP=1）
        check: AOBA の ~/Library の日付と openblas_get_config、計測したときのジョブの出力の ldd

  i5-7400_s1_smt-off:         # 自宅機など 12 構成は同じ形
    runtime:
      - openmp_runtime: libgomp
        blas: openblas
        blas_version: "0.3.28"
        status: inferred
        basis: plasma-workspace・tileQR_bench の setup（2026-05-31〜）で GCC と OpenBLAS（USE_OPENMP=1）をビルド。計測したときのログは無い
        check: その機械で ldd ~/Library/plasma/bin/plasmatest

  calc_s1_smt-off:            # calc_s2・dogwood・ryzen7-5800x・xeon-e3-1220v3 も unknown
    runtime:
      - openmp_runtime: unknown
        blas: unknown
        status: unknown
        basis: 研究室の共用機で、計測したときのログが無い。/usr/local の MKL・libiomp5 のビルドを読んでいる可能性がある
        check: calc で ldd と LD_DEBUG=bindings（11-10 の EPYC と同じ手順）
```

全 21 構成の値は `data/a_runtime_by_config.csv`（`basis`・`how_to_check` の列）からそのまま写せる。

## 4. 計算が遅くなる原因の切り分けの計画（完了条件3）

### 4.1 何を分けるか

epyc-libgomp §3.3：libgomp に替えると、size 2048・4096 の nb 64〜128 で計算（OpenBLAS＋core_blas）の時間が延びる（4096 で +16〜19%、2048 で +39〜63%）。候補は2つ（epyc-libgomp §3.3・§6）。

- (a) **タスクが走る場所**：libiomp5 はスレッドごとのキューで、タスクは出したスレッドの近くで走りやすい。libgomp はチームで1つのキューなので、前のタスクのデータが別の CCX の L2・L3 に残っていることが増える
- (b) **待ち方**：libiomp5 は約 200 ms 回り続ける（`KMP_BLOCKTIME` の既定）。libgomp は短く回ってから眠る。眠ったコアが起きるときの遅れや、周波数の違いが計算に出る

### 4.2 比べる条件（EPYC 7543、p = 32、前回と同じ plasmatest・`/usr/local/lib` の libplasma・OpenBLAS 0.3.30.dev・gompfwd.so）

| 名前 | ランタイム | 待ち方 | 環境変数（ほかの待ち方の変数は unset） |
|---|---|---|---|
| I-def | libiomp5 | 既定（約 200 ms 回る） | `KMP_AFFINITY=granularity=core,compact` |
| I-bt0 | libiomp5 | すぐ眠る（libgomp に近づける） | 上に `KMP_BLOCKTIME=0` |
| G-def | libgomp | 既定（短く回って眠る） | `OMP_PLACES=cores OMP_PROC_BIND=close`、LD_PRELOAD gompfwd.so |
| G-act | libgomp | 回り続ける（libiomp5 に近づける） | 上に `OMP_WAIT_POLICY=active` |

- I-def・G-def は前回（epyc-libgomp）と同じ条件。前回の Time と比べて、日による違いが無いかも確かめられる
- `OMP_WAIT_POLICY` は libiomp5 も読むので、I の条件では unset にする。`KMP_BLOCKTIME` は G の条件では unset、`GOMP_SPINCOUNT` はどの条件でも unset

### 4.3 点・回数・時間

- 点：size 4096 の nb 64・96・128・192、size 2048 の nb 96・128（6 点）。ib は前回と同じ「過去に最も速かった ib」（`analysis/2026-11-24_epyc-libgomp/scripts/best_ib_epyc7543_p32.txt`：4096 は nb 64・96・128・192 で ib 32・48・64・64、2048 は nb 96・128 で ib 48・32）
  - 4096 の nb 192 は、前回の計算の差が小さかった（+13 ms）ので対照にする
  - nb 32（ロック待ちが主で、計算の差が読みにくい）と size 1024（1 回 15〜45 ms で、perf を付けると最大 47% 遅くなる）は外す
- 種類と回数：
  - stamp（perf なし、obshim で計時区間）：5 回
  - perf 組 A：`task-clock`（-c 100000 ＝ 100 µs ごと）、`cycles`、`instructions`：3 回
  - perf 組 B：`cycles` と Zen3 の取り寄せ先 4 つ（`ls_dmnd_fills_from_sys.lcl_l2`・`.int_cache`・`.ext_cache_local`・`.mem_io_local`）：3 回
  - 組を分けるのは、ハードウェアのカウンタ（Zen3 は 6 本）に収め、時分割で数がぶれないようにするため。サンプリングは `-c`（回数を固定）にして、「試料の数 × 周期」で数を出す
- 順番：round ごとに、点 → 4 条件 → 種類（stamp・A・B）の順に交互に流す（前回と同じ形）
- 回数の合計：6 点 × 4 条件 × (5 ＋ 3 ＋ 3) ＝ 264 回。前回は 1 回 1〜2 秒で 273 回を約 4 分で流せた。今回は perf の組が 2 つあるので、約 7 分の見込み。preflight（2〜3 分）を足して約 10 分

### 4.4 集計（devbox-lab で。前回の `reduce_perf.py` と `perfmap.py` の区分けを使う）

計時区間の中の試料を、前回の区分（計算 ＝ OpenBLAS ＋ libplasma_core_blas、OpenMP、共有の表、カーネル、そのほか）と関数ごとに数え、条件ごとに 3 回の中央値を出す。

- 計算の CPU 時間 C ＝ 計算の task-clock の試料 × 100 µs
- 計算の中の周波数 ＝ cycles ÷ task-clock（組 A）
- 計算の中の IPC ＝ instructions ÷ cycles（組 A）
- 取り寄せ先の割合 ＝ 4 つの fill の合計に対する、それぞれの割合（組 B）。ほかの CCX から（`ext_cache_local`）と、DRAM から（`mem_io_local`）を見る
- 関数ごと：OpenBLAS のカーネル（`dgemm_kernel` など）と core_blas の関数（`core_dtsmqr` など）。呼ぶ回数はアルゴリズムで決まり、ランタイムでは変わらないので、時間が延びた関数が「1回あたりが延びた」場所になる
- Time（stamp、5 回の中央値）も並べる

### 4.5 判定の目安と、それぞれで分かること

ΔC ＝ C(G-def) − C(I-def)。点ごとに、ΔC が C(I-def) の 5% を超える点だけで判定する（4096・nb 192 は対照）。

- r_G ＝ (C(G-act) − C(I-def)) / ΔC、r_I ＝ (C(I-bt0) − C(I-def)) / ΔC

| 結果 | 読み方 |
|---|---|
| r_G ≤ 0.3 かつ r_I ≥ 0.7 | **待ち方が主（b）**：回り続ければ libgomp も速く、すぐ眠れば libiomp5 も遅い。周波数の差（下）があれば、どちらの仕組み（周波数か、起きるときの遅れ）かも分かる |
| r_G ≥ 0.7 かつ r_I ≤ 0.3 | **待ち方ではない**。取り寄せ先で (a) を見る |
| どちらでもない | 両方が効いている。r の値をそのまま報告する |
| 計算の中の周波数が G-def と I-def で 3% 以上違う | 周波数が効いている。3% 未満なら、周波数の説明は外せる |
| G-def で ext_cache_local・mem_io_local の割合が I-def の 1.2 倍以上で、G-act でも変わらない | **タスクが走る場所（a）を支持**：データを別の CCX や DRAM から取り寄せることが増えている。IPC の低下と合わせて読む |

前回の計測から分かっていることとの関係：計算の差は epyc-libgomp §3.3 と同じ点で出るはず（I-def・G-def は前回と同じ条件）。出なければ、まず日による違いを疑う。

### 4.6 流し方

- 前回と同じ形：plasma-bench の新しいブランチ（例：`feat/omp-wait-ab`）に、`campaigns/2026-11-2x_omp-wait-ab/` として前回の `0_preflight.sh`・`rt.sh`・`mk_gompfwd.sh`・`shim/`・`perfmap.py`・`reduce_perf.py` を写し、`rt.sh` に待ち方の条件、`1_run.sh` に組 A・B、`reduce_perfev.py`（イベントごと・関数ごとに数える）を足す。EPYC の Claude に `TASK.md` を渡し、結果は手で `~/Download/epyc/` に持ち帰る
- このチャットでは `TASK_draft.md`（指示書の下書き）だけを作った。ブランチを作ること、スクリプトを作ること、流してもらうことは司令塔で行う
- preflight で確かめること：`perf list` に `ls_dmnd_fills_from_sys.*` があるか（無ければ組 B を `L1-dcache-load-misses` などの一般のイベントに替え、REPORT に書く）、組 A・B を `perf stat` で数えて時分割（`<not counted>` や 100% 未満）が無いか、I-bt0・G-act の環境変数が効いているか（`KMP_SETTINGS=1`、`OMP_DISPLAY_ENV=true` の出力）

## 5. 気になる点・判断を保留したこと

- **EPYC の size 4096 の過去のデータ（4 件）は、ランタイムが分からない。** モデルの表（`eta_eff.csv` の G）と、前回の「過去に最も速かった ib」はこの 4 件から取っている。11-24 の「方針：ベンチマークは取り直さない」はそのままで、記録には `unknown` と書く
- **calc は研究室の共用機で、EPYC と同じく `/usr/local` に MKL・libiomp5 の版がある可能性がある。** calc_s1（Xeon 4214）は、11-18 の余分な時間の整理（STATUS 問題5）で 3 機種の 1 つとして使っている。無償で数秒の確認（`ldd`・`LD_DEBUG`）で済むので、司令塔で確かめるのを勧める
- 推定の 14 構成（libgomp）は、作り直していなければ今のバイナリの `ldd` で「推定」の根拠を足せるが、「確かめた」にはならない（決めたこと1）
- §4 の判定の目安（0.3・0.7・3%・1.2 倍）はこのチャットで置いたもの。結果を見る前に変えない
- 待ち方の 2×2 でも、(a) と (b) が両方効いていれば、きれいには分かれない。そのときは r の値をそのまま書き、追加の計測（タスクを出したスレッドで走らせる実装の違いを直接見るなど）は改めて相談する

## 再現

- `cd ~/Workspace/tileQR_data && uv run python analysis/2026-11-25_omp-runtime-followup/scripts/a_provenance.py`（§2 の表の CSV。日付と meta の `ldd` は機械で数え、判定と根拠はスクリプトの中の `JUDGE` に書いた）
