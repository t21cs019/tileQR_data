# 計時区間の各駅の時間（EPYC 7543・不老・弐、2026-12-09）

司令塔のチャットで作った（指示書なし。新しい計測はなし）。図：`fig_station_times.png`。数値：`data/a_station_ms.csv`。
元のデータ（読むだけ）：`analysis/2026-12-02_startup-split-epyc/data/a_per_process.csv`、`analysis/2026-12-07_startup-split-flow/data/a_per_process.csv`（どちらも kind none-def＝温めない）。
駅の名前は「計時区間の地図」（`analysis/2026-12-07_timed-region-map/`）に合わせた。①②を測ったのはこの 2 機種だけで、AOBA は測っていない。

## 駅の定義（rgshim の時刻から）

- 確保 ＝ 計時の始め〜③の入り − ① − ②（タイル形式の A の desc の malloc など）
- ① ＝ 1 つ目の並列領域、② ＝ 2 つ目の並列領域、③ ＝ 3 つ目の並列領域
- 解放 ＝ ③の出〜計時の終わり
- PLASMA `compute/dgeqrf.c`（`~/Download/build_plasma`）146〜163 行：③ の並列領域の中で `plasma_omp_dge2desc`（写し）→ `plasma_omp_dgeqrf` → `plasma_omp_ddesc2ge`（写し戻し）、その後に `plasma_workspace_destroy` と `plasma_desc_destroy`。**写し戻しは③の中で、解放の駅は作業領域と A の解放だけ**

## 結論（中央値、ms）

| 機種・条件 | n | T | 確保 | ① | ② | ③ | 解放 |
|---|---|---|---|---|---|---|---|
| EPYC 7543 size 1024 p 8 | 30 | 18.6 | 0.03 | 0.45 | 0.25 | 17.1 | 0.61 |
| EPYC 7543 size 1024 p 16 | 30 | 23.1 | 0.03 | 0.92 | 0.52 | 18.9 | 0.65 |
| EPYC 7543 size 1024 p 32 | 30 | 26.2 | 0.03 | 1.76 | 0.93 | 22.5 | 0.66 |
| EPYC 7543 size 4096 p 32 | 30 | 183.7 | 0.05 | 1.65 | 1.36 | 171.3 | 9.05 |
| 不老・弐 size 1024 固定あり・速い回 | 20 | 19.6 | 0.04 | 5.61 | 2.93 | 10.4 | 0.20 |
| 不老・弐 size 1024 固定あり・遅い回 | 30 | 33.2 | 0.03 | 5.57 | 16.84 | 10.7 | 0.19 |
| 不老・弐 size 1024 固定なし | 50 | 47.1 | 0.03 | 11.84 | 13.73 | 21.0 | 0.21 |

- 確保は 0.03〜0.05 ms で、どの条件でも無視できる（malloc だけで、ページには触らない）
- 解放は EPYC の size 1024 で 0.6 ms、size 4096 で 9.0 ms（size の 2 乗に近い増え方）。不老・弐の size 1024 は 0.2 ms。qr-gomp-dag の「最後のタスクの後 約 9 ms」（size 4096）はこの駅と同じ大きさ（推定：その 9 ms には③の終わりの写し戻しも入るはずなので、同じものかは確かめていない）
- ③ 以外（確保・①・②・解放）の和は、EPYC の size 1024 で 1.3〜3.4 ms（T の 7〜13%）、size 4096 で 12.1 ms（7%）、不老・弐で 8.8〜25.8 ms（T の 45〜68%）

## 追加：p を上限に絞り 1 回ずつ並べた図（`fig_runs_pmax.png`、`scripts/b_runs.py`）

EPYC 7543 p 32（size 1024・4096、各 30 回）、不老・弐 p 192（size 1024、固定あり・なし各 50 回）。どれも nb 192・ib 48 だけ（ほかの size・nb は測っていない）。
EPYC size 1024 の T のばらつき（19〜34 ms）は③の中で、①②・解放は毎回ほぼ同じ（1 回だけ ① が 20 ms）。不老・弐の固定ありは ② だけで速い回・遅い回が分かれる。

## 追加：12-02 のスライド p.8 の perf の値を駅に寄せた図（`fig_perf_stations.png`、`scripts/c_perf_stations.py`）

size 4096・最適な ib・3 機種。元は `analysis/2026-12-02_perf-breakdown-3cpu`（a_breakdown.csv・c_libgomp.csv）、新しい計算は Time × 割合だけ。
寄せ方：計算 → ③d、確保と解放（共有の表）→ ③c、OpenMP → ③b（AOBA・不老・弐は ロックの待ち／タスクを待つバリア／タスクを見ないバリア／その他。EPYC 7543 は内訳なし）。タスクを待つバリアは仕事が無くて待つ時間なので ③e も入る。その他・CPU 外は 確保・①・②・③a・解放・③e が混ざり、perf では駅に分けられない。

## 再現

`cd ~/Workspace/tileQR_data && uv run python analysis/2026-12-09_station-times/scripts/a_fig.py`
`uv run python analysis/2026-12-09_station-times/scripts/b_runs.py`、`uv run python analysis/2026-12-09_station-times/scripts/c_perf_stations.py`
