<!--
下書き（2026-11-25、devbox-lab の pickup のチャットで作成）。司令塔で次をしてから EPYC の Claude に渡す：
  1. plasma-bench に新しいブランチ（例：feat/omp-wait-ab）を作り、scripts/hpc/epyc7543/campaigns/<日付>_omp-wait-ab/ に置く
  2. 前回（2026-11-24_libgomp-ab）の 0_preflight.sh・rt.sh・mk_gompfwd.sh・shim/・perfmap.py・reduce_perf.py・best_ib_epyc7543_p32.txt を写す
  3. rt.sh に待ち方の条件（I-def・I-bt0・G-def・G-act）、1_run.sh に組 A・B、reduce_perfev.py（イベントごと・関数ごとに数える）、
     0_preflight.sh に §3.1 の 11〜13 の確認を足す
  4. <日付>・<ブランチ> を埋め、この注を消す
計画の根拠：analysis/2026-11-25_omp-runtime-followup/RESULT.md §4
-->

# 指示書：EPYC 7543 で OpenMP の待ち方をそろえて計測する（<日付>_omp-wait-ab）

あなた（研究室の EPYC 7543 の上の Claude Code）への指示書。devbox-lab の Claude が書いた。このディレクトリのスクリプトを流して計測し、結果の確認までを行う。**結果の解釈（どの条件が速いか、なぜか）はしない。** 解釈は devbox-lab 側で行う。

## 1. 何をするのか（背景は最小限）

前回（`2026-11-24_libgomp-ab`）と同じ plasmatest・libplasma・OpenBLAS のまま、p = 32 で `plasmatest dgeqrf` を流す。OpenMP のランタイム（libiomp5／libgomp）と、スレッドが手が空いたときの待ち方を組み合わせた 4 条件で、Time と perf の数え（関数ごと）を比べる。

| 名前 | ランタイム | 待ち方 | 環境変数（ほかの待ち方の変数は unset） |
|---|---|---|---|
| I-def | libiomp5 | 既定 | `KMP_AFFINITY=granularity=core,compact` |
| I-bt0 | libiomp5 | すぐ眠る | 上に `KMP_BLOCKTIME=0` |
| G-def | libgomp（gompfwd.so を LD_PRELOAD） | 既定 | `OMP_PLACES=cores OMP_PROC_BIND=close` |
| G-act | libgomp（同上） | 回り続ける | 上に `OMP_WAIT_POLICY=active` |

I-def・G-def は前回と同じ条件。ほかのもの（plasmatest、libplasma、OpenBLAS 0.3.30.dev、ib、スレッド数）は変えない。

## 2. 守ること

- **共用機。** 流す前に、他のユーザーの CPU 使用率を確かめる（`ps -eo user:20,pcpu --sort=-pcpu | head`）。他のユーザーの合計が 100% を超えていたら流さず、ユーザーに伝える。計測中にほかの重い処理を同時に流さない
- **書き換えないもの：** `/usr/local`、`/opt`、`~/Library`、`~/Download/build_*`。sudo は使わない。パッケージを入れない
- **git：** このブランチ `<ブランチ>` 以外に push しない。main にマージしない。結果（`results/` の下）は git に入れない
- **スクリプトを直すとき：** 明らかな不具合だけ直してよい。直したらこのブランチに commit して push し、`REPORT.md`（§5）に書く。計測の条件（size、nb、ib、p、条件、種類、round の数、スレッドの固定、待ち方の変数、perf のイベントと周期）は変えない。変えたくなったら止めてユーザーに聞く。例外は §3.1 の 11 の「イベントが無いとき」だけ
- 迷ったら止める

## 3. 手順

```bash
cd ~/Workspace/plasma-bench
git fetch origin
git switch <ブランチ>              # 無ければ: git switch -c <ブランチ> --track origin/<ブランチ>
git pull --ff-only
S=scripts/hpc/epyc7543/campaigns/<日付>_omp-wait-ab
df -h .                           # 空きが 5 GB 未満なら止める
```

### 3.1 preflight（2〜3 分。計測はしない）

```bash
MACHINE=epyc7543 bash $S/0_preflight.sh
```

`results/preflight_omp-wait-ab_<時刻>/log.txt` の各節が次のとおりかを確かめる。1〜8 は前回と同じ。

| log.txt の節 | 期待 | 違ったら |
|---|---|---|
| 1. 他のジョブ | `other_users_cpu_pct` が 100 以下 | 止める |
| 3. ライブラリ | `openblas_get_config` が `OpenBLAS 0.3.30.dev NO_AFFINITY USE_OPENMP ZEN MAX_THREADS=32`、libplasma が `/usr/local/lib` | OpenBLAS の版が違えば止める。ほかは記録して続ける |
| 4. gompfwd.so | `libgomp に無い 0 個` と `ok:` | 止める |
| 5. 結び付き：iomp・gomp | iomp は libgomp へ 0、gomp は libiomp5 へ 0（前回と同じ） | 止める |
| 6. 実行中のプロセス | 4 条件とも `threads=32`、`distinct_cpus=32` | 止める |
| 7. 検算 | 4 条件とも `--test=y` が通る | 止める |
| 8. obshim | 4 条件とも `stamps` が 2 以上 | 止める |
| 11. perf のイベント | `perf list` に `ls_dmnd_fills_from_sys.lcl_l2`・`.int_cache`・`.ext_cache_local`・`.mem_io_local` がある | 無ければ、組 B を `cycles,L1-dcache-load-misses,L1-dcache-loads,cache-misses,cache-references` に替えて続け、REPORT に書く |
| 12. 時分割 | `perf stat` で組 A・B を数えたとき、どのイベントも `<not counted>`・`<not supported>` でなく、括弧の割合が 100% | 100% 未満なら記録して続ける（REPORT に値を書く）。`<not supported>` なら止める |
| 13. 待ち方の変数 | I-bt0 の `KMP_SETTINGS=1` の出力に `KMP_BLOCKTIME=0`、G-act の `OMP_DISPLAY_ENV=true` の出力に `OMP_WAIT_POLICY = 'ACTIVE'`。I-def・G-def では既定のまま（I-def は `KMP_BLOCKTIME=200`。G-def は未設定なので、libgomp の表示は `OMP_WAIT_POLICY = 'PASSIVE'` になる。表示がそうでも、実際は短く回ってから眠る） | 止める（条件が効いていない） |

止める条件に当たったら、本計測は流さず、どの節がどう違ったかを log.txt の該当部分を添えてユーザーに伝える。

### 3.2 本計測（tmux の中で。約 7 分の見込み）

```bash
tmux new -d -s omp-wait-ab "cd ~/Workspace/plasma-bench && MACHINE=epyc7543 bash $S/1_run.sh 2>&1 | tee results/omp-wait-ab_console_\$(date +%Y%m%d_%H%M%S).txt"
```

- 既定の条件のまま流す：p = 32、size 4096 の nb 64・96・128・192 と size 2048 の nb 96・128（ib は `best_ib_epyc7543_p32.txt`）、I-def・I-bt0・G-def・G-act、種類は stamp（5 round）・perfA（3 round）・perfB（3 round）。合計 264 回
- 他のユーザーが途中で重い処理を始めても、止めずに流しきる（各点の前の値が runs.csv の `other_cpu_before` に残る）。合計が長く 1000% を超えるなら、tmux のセッションを止めてユーザーに伝える
- 1 点が 900 秒で打ち切られることが続いたら、止めてユーザーに伝える

### 3.3 終わったあとの確認

結果は `results/benchmark/epyc_s1_smt-off_omp-wait-ab_<時刻>/`。

1. `runs.csv` の行数が 264（見出しを除く）。`exit` が 0 でない行と、`Time_sec` が空の行を数える
2. `run.log` の `[warn]` を数える
3. `perf/*_window.json` の `rel_err` の最大。0.01 を超えるものがあれば列挙する
4. `perf/*_events.csv`（reduce_perfev.py の出力）が perfA・perfB の回数（各 72）だけあり、空でない
5. `affinity_*_p32.txt` の 4 条件の `threads=` と `distinct_cpus=`
6. `other_cpu_before` の最大と、10% を超えた点の数
7. 各ディレクトリの大きさ（`du -sh`）

数字は写すだけにして、良し悪しの判断や解釈はしない。

## 4. ユーザーに伝えること（最後に）

- preflight の表の各行が期待どおりだったか（違った行は中身も）。11 でイベントを替えたかどうか
- 本計測の始まりと終わりの時刻、§3.3 の 1〜7 の結果
- 直したスクリプトがあれば、その commit
- **持ち帰るもの**（ユーザーが手で devbox-lab の `~/Download/epyc/` にコピーする）：
  - `results/preflight_omp-wait-ab_<時刻>/`
  - `results/benchmark/epyc_s1_smt-off_omp-wait-ab_<時刻>/`
  - `results/omp-wait-ab_console_<時刻>.txt`
- 持ち帰ったら、devbox-lab で解析する（計画は `~/Workspace/tileQR_data/analysis/2026-11-25_omp-runtime-followup/RESULT.md` §4）、と添える

## 5. REPORT.md

§4 と同じ内容を `results/benchmark/epyc_s1_smt-off_omp-wait-ab_<時刻>/REPORT.md` にも書く（preflight だけで止めたときは `results/preflight_omp-wait-ab_<時刻>/REPORT.md`）。

## 6. 参考

- 前回の計測：`scripts/hpc/epyc7543/campaigns/2026-11-24_libgomp-ab/`（TASK.md・スクリプト）。今回のスクリプトはそこから写して、待ち方の条件と perf の組 A・B を足したもの
- perf の組（サンプリングは `-c` で周期を固定。計時区間で切るのは前回と同じ）
  - 組 A：`-e task-clock -c 100000`（100 µs）、`-e cycles -c 1000003`、`-e instructions -c 1000003`
  - 組 B：`-e cycles -c 1000003`、`-e ls_dmnd_fills_from_sys.{lcl_l2,int_cache,ext_cache_local,mem_io_local} -c 10007`
