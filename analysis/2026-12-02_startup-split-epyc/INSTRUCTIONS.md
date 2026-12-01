# 指示（司令塔から lab-worker へ、2026-12-02）

テーマ：`startup-split-epyc`

## 作業
研究室の EPYC 7543（p ≤ 32、libgomp、スレッド固定あり）で、plasmatest dgeqrf の計時区間の始めを並列領域ごとに分けて測った計測（startup-split）を集計する。目的は、不老・弐（p = 192）の 2 つの水準（約 13〜15 ms の遅れが 4 回に 3 回入る）の原因の候補「①スレッドの生成」「②各スレッドの最初の malloc（glibc の arena の生成）」を、EPYC で大きさと p 依存を測ること。解釈は最小限。

## 材料
- データ（司令塔で確認済み。TASK.md 3.4 の 7 項目すべて期待どおり、noshim / none-def の Time の中央値の比 0.983）：`~/Download/epyc/startup-split_20261202/startup-split_20261202_061334/`（runs.csv、rg/*.jsonl 750 個、raw/、meta.txt、affinity_p*.txt、after.txt、REPORT.md）。試走 `startup-split-trial_*`、確認 `startup-split_check_*` も同じ所
- 計測の手順書とスクリプト：`~/Workspace/plasma-bench/scripts/hpc/epyc7543/campaigns/2026-12-03_startup-split/`（TASK.md に条件の表。shim `shim/rgshim.c` が書く jsonl の形、`check_rg.py` が読み方）
- 設計と、結果で分かること：`~/Workspace/tileQR_data/analysis/2026-12-02_flow-variance-cause/design/TASK_draft.md` の §5、同じディレクトリの RESULT.md §4（不老・弐の perf で、スレッドの生成の直後にほぼ全スレッドが 10〜17 ms カーネルの中にいる。直前は arena_get2）
- 条件の要点：size 1024・nb 192・ib 48（p 8・16・32）と size 4096（p 32）。warm＝計時の前に並列領域を流す（none／thr＝スレッドだけ／thrmalloc＝スレッドと最初の malloc）× 待ち方（OMP_WAIT_POLICY 既定／active）、各 30 プロセス。rep2（--repeat=2）と noshim（shim なし）は照合用。**検算あり**なので、計時の後にも検算の並列領域が開く（region は計時の終わりまでで数える）

## 完了条件
- ①（スレッドの生成）と②（最初の malloc）の時間の表：p 8・16・32（size 1024）と p 32（size 4096）、待ち方 2 通り。中央値と、ばらつき（四分位、最大）。p に対してどう増えるか（比例かそれより速いか）を数値で
- warm の効果の表：none・thr・thrmalloc で、計時区間の時間（中央値・ばらつき・最短から 10% 超遅い回の割合）がどう変わるか。thr と thrmalloc の差＝② の分
- rep2 の 2 回目と tm-def（thrmalloc・既定）が同じか（「--repeat の 2 回目 ≒ ①② を外に出したもの」と言えるか）
- 不老・弐の遅れ（12.7〜15.3 ms）と比べて言えること・言えないことを、RESULT の「気になる点」の前に短く（p = 192 への外挿は目安とはっきり書く）。概要図 `fig_overview.png`

## 注意
計測はしない。EPYC・不老・弐に接続しない。commit しない。書いてよいのは新しいディレクトリだけ。「判断が要る」は結論が選び方で大きく変わるときだけ。図の表記は η を使わない。日本語のフォントは既存の analysis の図と同じ設定
