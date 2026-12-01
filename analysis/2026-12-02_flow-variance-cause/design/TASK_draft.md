<!--
下書き（2026-12-02、devbox-lab の pickup のチャットで作成。ユーザーが「区間の始めを分けて測る」を選んだ）。流すかはユーザーが決める。
流すなら、司令塔で次をしてから EPYC の Claude に渡す：
  1. plasma-bench に新しいブランチ（例：feat/startup-split）を作り、scripts/hpc/epyc7543/campaigns/<日付>_startup-split/ に
     この TASK.md と shim/rgshim.c を置く。0_check.sh・1_run.sh・2_estimate.sh は 2026-12-02_qr-gomp の形を写して §3 の内容にする
  2. <日付>・<ブランチ> を埋め、この注を消す
スレッドの固定あり／なしの比べ（size 1024、10 巡）は司令塔が別に流しているので、ここでは固定あり（close）だけにする。
根拠：analysis/2026-12-02_flow-variance-cause/RESULT.md §4
-->

# 指示書：EPYC 7543 で計時区間の始めを並列領域ごとに分けて測る（<日付>_startup-split）

あなた（研究室の EPYC 7543 の上の Claude Code）への指示書。このディレクトリのスクリプトを流して計測し、終わったあとの確認までを行う。**結果の解釈はしない。** 解釈は devbox-lab 側で行う。

## 1. 何をするのか

`plasmatest dgeqrf` の計時区間（`omp_get_wtime` の 2 回の間）の中で、PLASMA は 3 つの並列領域を順に開く：
①スレッドを作る（`plasma_workspace_create` の 1 つ目）②各スレッドが最初の `malloc` をする（同 2 つ目）③分解。
LD_PRELOAD の `rgshim.so` で、それぞれの入り・出の時刻と、各スレッドが入った時刻をプロセスごとに記録する。
さらに、計時の前に並列領域を 1 回流して①（と②）を区間の外に出す条件（warm）と、待ち方（`OMP_WAIT_POLICY`）を変える。

## 2. 条件

共通：`~/Library/plasma`（gomp）の plasmatest、`OMP_PLACES=cores OMP_PROC_BIND=close`、`OPENBLAS_NUM_THREADS=1`、`numactl --cpunodebind=0 --membind=0`（2026-12-02_qr-gomp と同じ）、`--test=y`（bench-gomp と同じ。検算は区間の後）。**1 回の計測 ＝ 1 プロセス**（`--repeat` は rep2 だけ）。`GOMP_SPINCOUNT` は unset。

| 種類 | LD_PRELOAD | RGSHIM_WARM | OMP_WAIT_POLICY | p | size / nb / ib | プロセスの数 |
|---|---|---|---|---|---|---|
| none-def | rgshim.so | none | unset | 8, 16, 32 | 1024 / 192 / 48 | 30 ずつ |
| thr-def | rgshim.so | thr | unset | 8, 16, 32 | 同 | 30 ずつ |
| tm-def | rgshim.so | thrmalloc | unset | 8, 16, 32 | 同 | 30 ずつ |
| none-act・thr-act・tm-act | 同上 | 同上 | active | 8, 16, 32 | 同 | 30 ずつ |
| 上の 6 種類 | 同上 | 同上 | 同上 | 32 | 4096 / 192 / 48 | 30 ずつ |
| rep2 | rgshim.so | none | unset | 32 | 1024 / 192 / 48、`--repeat=2` | 30 |
| noshim | なし | − | unset | 32 | 1024 / 192 / 48 | 30 |

- 計 540 ＋ 180 ＋ 30 ＋ 30 ＝ **780 プロセス**
- 順番：30 巡（round）。各巡で全条件を 1 回ずつ、条件の順を巡ごとに入れ替える（時間とともに変わるものが条件に偏らないように）
- `RGSHIM_MALLOC_BYTES` は (nb + ib·nb)·8 ＝ 75264（PLASMA の作業領域と同じ大きさ）
- 記録：runs.csv（round, kind, p, size, nb, ib, warm, wait, Time_sec, GFlops, other_cpu_before, load1_before, exit, elapsed_sec）と、プロセスごとの `rg/<tag>.jsonl`

## 3. 手順

1. `0_check.sh`：他のユーザーの CPU（> 100% なら流さない）、ldd（gomp・`~/Library` の OpenBLAS、libiomp5 なし）、`objdump -R libplasma.so` に `GOMP_parallel` と `omp_get_wtime` の JUMP_SLOT があること、rgshim.so のビルド、p = 4 で各 warm の試走 1 回ずつ（jsonl に region が none で 3 つ・thr／thrmalloc で 4 つ、①の nthr が p、`found_parallel` と `found_wtime` が 1）、`OMP_DISPLAY_AFFINITY=true` の 1 回で固定を確かめる
2. 試走：全条件 1 巡 → 経過時間 × 30 ＋ 2 分を見込みとして出す（見込みが 30 分を超えたら止めて聞く）
3. 本番：30 巡
4. 終わったあとの確認：runs.csv が 780 行、exit ≠ 0 が 0、jsonl が 750 個、rgshim の Time（stamp の差）と plasmatest の Time が 1% 以内、noshim と none-def（p 32、size 1024）の Time の中央値の比

## 4. 守ること

2026-12-02_qr-gomp の TASK.md と同じ（共用機の確認、書き換えないもの、git はこのブランチだけ、条件は変えない、迷ったら止める）。

## 5. 見込みと、結果で分かること（devbox 側の解釈の予定。EPYC では書かない）

- 時間：size 1024 は 1 プロセス約 0.3〜0.5 秒 × 600、size 4096 は約 2〜3 秒 × 180（検算つき）。**約 15 分**（試走で確かめる）
- 分かること
  - ①（スレッドの生成）と②（最初の malloc）の時間が、p = 8・16・32 でどう増えるか（p に比例か、それより速いか）。p = 192 への外挿は目安にとどめる
  - warm で①②を区間の外に出すと、区間の時間と、その回ごとのばらつき・遅い裾がどれだけ減るか。thr と thrmalloc の差が②の分
  - 待ち方（active）で①②や裾が変わるか
  - rep2 の 2 回目と tm-def が同じなら、「`--repeat` の 2 回目 ≒ ①②を外に出したもの」と言える（不老・弐で `--repeat` を使う相談の材料）
- 分からないこと：不老・弐の 2 つの水準そのもの（EPYC の p = 32 では出ない）。それを見るには、同じ shim で不老・弐の 1 ジョブ（p = 192、none-def と tm-def を各 30 プロセス、size 1024）が要る（有償。司令塔で相談）
