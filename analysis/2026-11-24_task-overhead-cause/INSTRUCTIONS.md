# τ の正体：OpenBLAS の作業領域の確保と解放（2026-11-24）

指示書：`~/Documents/tileQR_research/chats/2026-11-24_task-overhead-cause_brief.md`

目的：EPYC 7543 の perf（11-18）で、τ の約 7 割が OpenBLAS の `blas_memory_alloc`／`blas_memory_free` の中にあり、1回あたりの時間が p とともに増えた。その理由を突き止める（ソースと計測）。同じことが AOBA（EPYC 7702）と不老・弐でも起きているかを確かめ、仕組みを取り除いたときに τ と余分な時間が消えるか（因果）を見る。

**EPYC 7543 の結果を不老・弐に当てはめない。** 不老・弐は計測しない（ログとビルドスクリプトだけ）。

## 完了条件

（指示書の完了条件を写したもの。「結果」は指示書と `RESULT.md` に書く）

- [ ] **仕組み**：`blas_memory_alloc`／`free` が p とともに重くなる理由について、候補ごとに「確かめた／推定／否定／分からない」を根拠つきで書いた表がある。根拠は、実際に使われている版（0.3.30.dev）のソースと、EPYC 7543 の計測。nb 32・64・96・128・192 と p を変えたときの1回あたりの時間の表も入れる
- [ ] **因果**：仕組みを変えた条件で、τ と余分な時間がどれだけ減るかを、EPYC 7543 か AOBA の実測で比べた表がある。比べる区間は計時区間にぴったり合わせる（計時の開始・終わりの時刻を記録して切る。ページフォルトと strace の回数も計時区間の中だけで数える）
- [ ] **機種をまたいだ確認**：AOBA（EPYC 7702、p = 8〜64、できれば 128）で、11-18 と同じ内訳を p ごとに並べた表がある。不老・弐については、OpenBLAS の版・ビルドの設定・OpenMP のランタイムをログとビルドスクリプトから確かめ、「同じ仕組みが働きうるか」を書いてある（計測はしない）
- [ ] 「ゼミで言ってよい形」を、言えること・言えないことに分けて書いてある
- [ ] 長い分析はこのディレクトリに置き、指示書の「結果」からリンクする
- （2026-12-01 に追加：AOBA p = 64 の perf。データ `~/Download/aoba/aoba-b_s1_smt-off_tau-cause_20261201_113816/`。bestib として出したが ib = nb/4 で流れたので、11-25 の本体の p = 64 と同じ条件に perf を足したものとして扱う。RESULT.md §5.1.8）
- [x] AOBA p = 64 の perf・perftls の内訳の表（size・nb ごと）がある
- [x] EPYC 7543・不老・弐との並べた表がある
- [x] 11-25 の main との時間の比べがある
- [x] 判断1・2の状態が「気になる点」に書いてある

## 決めたこと（2026-11-24、pickup のチャット）

- 因果の条件は **LD_PRELOAD での差し替え**（`scripts/shim/obshim.c`）。`blas_memory_alloc`／`free` を、スレッドごとの作業領域を使い回す形に置き換える。libopenblas とカーネルは同じものを使うので、変わるのは確保と解放だけになる（作業領域が自分のコアのメモリに乗る効果は混ざる。perf の計算の区分で見る）
- 計測は **EPYC 7543 と AOBA の両方**で行う。EPYC 7543 は 11-18 とそのまま比べられる。AOBA は p = 8〜64 の内訳と一緒に、変える前と後の組も流す

---

# 第1部：計算機で実行すること（ユーザーが手で流す）

## 1. obshim（全実行に LD_PRELOAD する）

`scripts/shim/obshim.c`（C、約 300 行。計算機の上で gcc でビルドする。`0_preflight.sh` と `1_run.sh` がビルドする）。

| モード | `blas_memory_alloc`／`free` | 記録するもの |
|---|---|---|
| `stamp` | 本物をそのまま呼ぶ（手を加えない） | plasmatest の `omp_get_wtime`（計時の開始・終わり）の時刻（CLOCK_MONOTONIC・CLOCK_REALTIME・rdtsc）と、その時点の minflt・majflt・context switch（getrusage） |
| `pass` | 本物を呼び、前後で rdtsc を読む | 上に加え、区間ごとの呼び出しの回数、1回あたりのサイクル（合計・最大・log2 のヒストグラム）、作業領域の通し番号（最初に見た順＝表の何番目の枠か）の分布、呼び出し元の関数（`__builtin_return_address` → `dladdr`） |
| `tls` | 置き換える：スレッドごとに最大 8 個の作業領域を持ち、使い回す（最初の1回だけ本物を呼んで OpenBLAS の初期化を済ませる） | `pass` と同じ（探す深さは除く） |

- 区間：`omp_get_wtime` が k 回呼ばれた後の呼び出しを phase k に入れる。plasmatest `--test=n` では計時区間は phase 1（`test_dgeqrf.c:102-104`）。解析では、stamp の差が plasmatest の Time に一致する組を選んで確かめる（ローカルの試運転で相対誤差 1e-5）
- perf は `-k CLOCK_MONOTONIC`、strace は `-ttt`（CLOCK_REALTIME）なので、obshim の時刻でそのまま切れる。**11-18 の「推定した区間（M1T）」の問題（タイル形式の確保が入らない、終わりがずれる）はこれで解消する**
- 前提：libopenblas の中で `blas_memory_alloc` が PLT 経由で呼ばれること（自分の 0.3.28 で確認：JUMP_SLOT あり、呼び出し箇所 276）。0.3.30.dev は `0_preflight.sh` の §3・§5 で確かめる（`pass` の n_alloc が 0 なら差し替えが効いていない）
- ローカル（devbox-lab、4コア、自前の 0.3.28、size 1024）で3モードと `1_run.sh`・`a_analyze.py` が最後まで動くことを確かめた（数値は使わない）

## 2. 条件

1点 ＝ 新しいプロセス。`--test=n`、ib = nb/4（11-18 と同じ）、スレッドは固定あり（`hpc_set_cond close bind`）。

| 軸 | EPYC 7543 | AOBA |
|---|---|---|
| size | 4096（＋ 8192 の nb 32・192、p = 32：11-18 と比べる）。別の実行で 1024・2048（5 回） | 1024、2048、4096 |
| nb | 32、64、96、128、192 | 同じ |
| p | 32、16、8 | 64、48、32、16、8（ソケット 0）。別のジョブで 128（両ソケット） |
| 種類 | stamp、pass、tls、perf、perftls を各 3 回 | 同じ（p = 128 は 2 回） |
| strace | strace・stracetls、nb 32・192、p = 32・8、1 回 | 同じ、p = 64・8 |

| 種類 | obshim | 取れるもの |
|---|---|---|
| stamp | stamp | 変える前の Time。区間の中のページフォルト |
| pass | pass | 1回あたりの時間・回数・探す深さ・呼び出し元。pass/stamp の Time の比で、rdtsc の読み取りが時間を変えないかを確かめる |
| tls | tls | 変えた後の Time |
| perf／perftls | stamp／tls | 区間の中の内訳（11-18 と同じ区分）と、alloc／free の命令の位置（`sym+off`）ごとの試料 |
| strace／stracetls | stamp／tls | 区間の中の `mmap`・`munmap`・`madvise`・`futex`・`sched_yield`・`clone` の回数 |

## 3. 所要時間の見積もり

- EPYC 7543 の小さい size（1024・2048、5 回、perf は 9999 Hz）：約 20〜30 分（1 実行は短いが、起動と perf の処理が 1 点 1〜3 秒）
- EPYC 7543：本体 約 30〜50 分（11-18 の Time から：nb 32・4096 で 3 秒前後、8192 の 2 点が 1 点 20 秒前後、perf は試料の処理が 1 点 数秒〜20 秒）。strace 約 5〜10 分
- AOBA：本体 約 1.5〜3 時間（size 1024・2048・4096。ジョブは 6 時間で取る）。strace 約 10 分、p = 128 約 30 分

## 4. 流し方

### 4.1 持っていく

このディレクトリの `scripts/` を計算機に持っていく（`scp -r`）。以下 `S=<計算機の上の置き場所>/scripts`。plasma-bench はブランチ `feat/tau-campaign`（`scripts/hpc/lib/common.sh`、`MACHINE=epyc7543|aoba` がある）。

### 4.2 EPYC 7543（共用機）

```bash
cd ~/Workspace/plasma-bench && git branch --show-current     # feat/tau-campaign
MACHINE=epyc7543 bash $S/0_preflight.sh 2>&1 | tee preflight_$(date +%Y%m%d_%H%M%S).txt
```

見るもの（出力ごと devbox-lab のチャットに貼る）：

1. `other_users_cpu_pct` が 100 以下（超えていれば流さない。`1_run.sh` も開始前に確かめて止まる）
2. `perf record -k CLOCK_MONOTONIC exit=0`
3. `openblas_get_config` の文字列（`USE_OPENMP`・`MAX_THREADS` など）、NEEDED（libgomp があるか）、`JUMP_SLOT: 2`
4. `LD_DEBUG=bindings` で `GOMP_parallel`・`omp_get_wtime` がどのライブラリに結び付くか
5. obshim の試し：`pass` の `n_alloc` が 0 でないこと、`caller:` の行（`cblas_dgemm` など）

問題がなければ tmux の中で：

```bash
SESSION=tc scripts/local/run_campaign.sh -- env MACHINE=epyc7543 bash $S/1_run.sh
# 本体の後で
MACHINE=epyc7543 KINDS="strace stracetls" NB_LIST="32 192" THREADS="32 8" EXTRA="" ROUNDS=1 bash $S/1_run.sh
# 小さい size（11-24 に追加。モデルが最も外れるのは size 1024）
MACHINE=epyc7543 SIZES="1024 2048" EXTRA="" ROUNDS=5 bash $S/1_run.sh
# 過去のベンチマークの最適な ib で（11-24 に追加。perf を含む全種類。約 15〜25 分）
MACHINE=epyc7543 IB_TABLE=$S/best_ib_epyc7543_p32.txt SIZES="1024 2048 4096" THREADS="32" EXTRA="" ROUNDS=3 bash $S/1_run.sh
# （任意）差し替えた後に最適な ib が動くかを見たいときだけ：ib を 8〜nb/2 で振る（stamp・tls のみ）
# MACHINE=epyc7543 IB_SWEEP=1 KINDS="stamp tls" SIZES="1024 2048 4096" THREADS="32" EXTRA="" ROUNDS=3 bash $S/1_run.sh
```

最適な ib で流す理由（11-24、ユーザーの指摘と提案）：モデルは ib が最適である前提で、STATUS の精度の表も「各 nb で最も速い ib」（best-of-ib）の実測と比べている。本体は ib = nb/4 に固定しているので、因果（前後の差）は見られるが、モデルとの比較の絶対値は STATUS とそろわない。10-27 の EPYC 7543 のスイープでは、nb 32・64 の最適な ib は nb/2 で、nb/4 より 18〜58% 速かった。ib が大きいほど1タスクあたりの BLAS の呼び出し（＝表の取り合い）が減るので、差し替えると最適な ib が動く可能性もある。ユーザーの提案で、全部の ib を振るのではなく、過去のベンチマークで最も速かった ib（`scripts/best_ib_epyc7543_p32.txt`・`best_ib_aoba_p64.txt`。raw/qr_sweep から取り出した、モデルの表 eta_eff.csv の G と同じ元）だけを、perf を含めて流す。注意：差し替えた後に最適な ib が動いた場合、後の値は「後の最適」ではなく「前の最適な ib での値」になる（余分な時間の減り方を小さめに見積もる側）。

研究室のもう1人が使い始めたら中断してよい（それまでの行は使える）。他の計測と同時に流さない。

### 4.3 AOBA（NQSV、`lx` キュー。11-24 に計測の許可あり）

```bash
cd ~/Workspace/plasma-bench
qsub -v S=$S $S/job_aoba.sh                    # 本体（p = 64 48 32 16 8）。最初に 0_preflight.sh を流して preflight_aoba_*.txt に残す
qsub -v S=$S,STEP=strace $S/job_aoba.sh        # strace
qsub -v S=$S,STEP=p128 $S/job_aoba.sh          # p = 128（両ソケット。NUMA が混ざるので別に扱う）
```

計算ノードに perf・strace が無いときは、その種類を外して続ける（`[warn] perf が無いので…`）。そのときの内訳は obshim の alloc／free の時間だけになる（OpenMP のランタイムなどの区分は取れない）。

### 4.3b 不老・弐（11-24 に計測の許可。共有の表ありだけ）

条件：p = 192（ソケット 0）、stamp・pass・perf（差し替えはしない）、size 1024・4096 × nb 64・96・128・192・256、ib は過去の不老・弐のスイープで最も速かった ib（`scripts/best_ib_flow2_p192.txt`。5回の中央値で比べた）、各 3 回。nb 32 は 1 回 37 秒（size 4096）かかるので外した。`t1-single`（1 ノード占有）、walltime 1 時間、見込み 20〜40 分。

```bash
cd ~/Workspace/plasma-bench
git status --short; git fetch origin
git switch feat/tau-campaign 2>/dev/null || git switch -c feat/tau-campaign --track origin/feat/tau-campaign
git pull --ff-only
S=<不老・弐の上の scripts の場所>
qsub -v S=$S $S/job_flow.sh
```

ジョブは最初に `0_preflight.sh` を流して `preflight_flow_*.txt` を残す（`openblas_get_config` の MAX_THREADS、perf が使えるか、差し替えが効くか）。perf が無ければ perf を外して続ける。`perf_event_paranoid` が 2 以上ならユーザー空間だけ（`cpu-clock:u`）で取る。OpenBLAS の表があふれると "precompiled NUM_THREADS exceeded" が `raw/*.txt` に出る。

### 4.4 持ち帰る

`results/benchmark/<config>_tau-cause_<時刻>/`（runs.csv、meta.txt、`objdump_blas_memory.txt`、shim/、perf/、strace/、raw/）と `preflight_*.txt` を、devbox-lab の `~/Download/epyc/epyc_20261124/`・`~/Download/aoba/aoba_20261124/` に置く。perf.data と strace の生の出力は消してある（round 1 の perf script は `perf/*.script.gz` に残る）。

---

# 第2部：devbox-lab で解析すること（結果が届いてから）

1. 結果のディレクトリを `data/` に写す（`data/<config>_tau-cause_<時刻>/`）
2. `cd ~/Workspace/tileQR_data && uv run python analysis/2026-11-24_task-overhead-cause/scripts/a_analyze.py` → `data/a_runs.csv`〜`f_strace.csv` と Markdown の表
   - b：1回あたりの alloc／free の時間（nb × p）、回数／タスク、探す深さ、呼び出し元
   - c：ΔT ＝ T(stamp) − T(tls)、Δτ ＝ ΔT／タスク数、見込み（pass の alloc+free の壁の相当 − tls の分）との比、ページフォルト／タスク
   - d：τ（nb 32 と 192 の2点、5点の最小二乗）を変える前と後で
   - e：perf の内訳（11-18 と同じ区分。`blas_alloc` が消え、`blas_compute`（NUMA の効果）や `omp_*` に移らないか）と、alloc の命令の位置
   - f：strace の回数（区間の中）
3. `objdump_blas_memory.txt` で、perf の命令の位置（`sym+off`）が alloc のどの命令か（`xchg` のロック、`used` を読む探索のループ）を確かめる
4. `RESULT.md` の §3〜§5 を埋め、判定の表（§2）を更新する

## 解析で気を付けること

- `pass` は alloc／free の前後で rdtsc を読むので、時間が少し変わる。pass/stamp の比で確かめ、Time は stamp を使う
- `tls` では作業領域を、使うスレッドが最初に触る（自分の NUMA ノードに乗る）。ΔT には「共有の表の取り合いが消えた分」と「作業領域が近くなった分」が混ざる。perf の `blas_compute` の変化で後者の大きさを見る
- Δτ は ΔT をタスク数で割ったもので、11-18 の τ（nb 32 と 192 の差から出した値）とは定義が違う。d で同じ定義の τ を前後で並べる
- 図・スライドでは η と書かず、E_カーネル・E_並列と書く

---

# 追加の作業（2026-12-01、司令塔から lab-worker に）

AOBA（EPYC 7702、libgomp、1ソケット）の p = 64 の perf（`~/Download/aoba/aoba-b_s1_smt-off_tau-cause_20261201_113816/`。size 1024・2048・4096、nb 32〜192、ROUNDS 3、KINDS = stamp pass tls perf perftls）を、過去の AOBA 3本と同じく `data/` の下に実体をコピーして、RESULT.md §5.1 に続きの節を足し、結論にも反映する。

- AOBA 側の `1_run.sh` が古く `IB_TABLE` を読まなかったので ib = nb/4（`IB_DIV=4`）で流れた。11-25 の main（p = 64、ib = nb/4、perf なし）と同じ条件で perf を足したデータとして扱う。best ib のデータではない
- `perf_event_paranoid=-1`、`kptr_restrict=1`（カーネルのシンボルは解決されない）

1. p = 64 の p × Time の内訳（blas_alloc（確保と解放）、OpenMP（libgomp）、計算、その他）を size・nb ごとに。perf（共有の表）と perftls（差し替え）の両方
2. 同じ条件の EPYC 7543（p = 32）の perf の内訳と、不老・弐（p = 192）の内訳と並べる（既存の数値を写すだけ）
3. stamp・pass・tls の時間を 11-25 の main の p = 64 と比べ、日を変えても同じかを確かめる（差を%で）
4. 古い RESULT の「判断が要る」のうち、判断1（AOBA の内訳を perf で取る）がこれで答えられたかを書く。判断2（best ib での確認）はまだ未実行と書く

解釈は「表の取り合いが p × Time の何 % か」の程度まで。git の commit はしない。完了条件は上の「## 完了条件」の 12-01 の4項目。
