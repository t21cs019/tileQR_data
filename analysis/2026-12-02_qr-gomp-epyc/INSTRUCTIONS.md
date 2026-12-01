# 指示（2026-12-02、司令塔から lab-worker へ。受け取ったとおり）

テーマ：`qr-gomp-epyc`（日付 2026-12-02 で `~/Workspace/tileQR_data/analysis/2026-12-02_qr-gomp-epyc/` を作る）

## 作業
EPYC 7543 で 12-01 に取った「gomp の PLASMA での QR 計測とタスクの時刻の記録（trace）」を集計する。解釈（なぜそうなるか）は最小限にし、数値と図を出す。

## 材料
- データ（確認済み。TASK.md 3.4 の 9 項目はすべて期待どおり）：`~/Download/epyc/qr-gomp_20261201/results/benchmark/epyc_s1_smt-off_gomp_qr-gomp_20261201_223913/`（runs.csv、run.log、meta.txt、REPORT.md、perf/、trace/、shim/、raw/）。同じ場所に試走 `..._qr-gomp-trial_*` と overhead の試し `..._qr-gomp-ovh_*` もある（参考）
- 計測の手順書とスクリプト：`~/Workspace/plasma-bench/scripts/hpc/epyc7543/campaigns/2026-12-02_qr-gomp/`（TASK.md の表に8種類の意味：stamp・pass・tls・perf・perftls・trace・tracetls・perftrace。`check_trace.py` の `load()` が trace の読み方。`analyze_trace.py --dir` が「同時に動くタスクの本数」ごとの集計。`reduce_perf.py` が perf の振り分け）。これらはまず使ってよいが、perf の部分は作り物の入力でしか試していないので、結果が妥当か確かめる
- 条件：size 1024・2048・4096 × nb 32・64・96・128・192、ib = nb/4、p = 32、3 回。libgomp。構成名 epyc_s1_smt-off_gomp（過去の libiomp5 の epyc_s1_smt-off とは混ぜない。比べるときは「参考」と明記）
- perf の5区分の定義：`~/Workspace/tileQR_data/analysis/2026-11-24_task-overhead-cause/scripts/common.py`（@perf1201 の SEPARATE、fig_breakdown_rt と同じ区分）を使う
- 同じビルドの1コアのカーネル計測：`~/Workspace/tileQR_data/analysis/2026-12-01_kernel-bench-epyc-gomp/`（RESULT.md と data/。4カーネルの nb・ib ごとの1回の時間。ib = nb/4 の点を使う）

## 完了条件
- [ ] 種類ごとの Time の表（size × nb、3回の中央値と GFlops）。stamp に対する tls の速さの比、trace・tracetls の overhead（trace/stamp、tracetls/tls）、perf の overhead（perf/stamp）を数値で。overhead が 1.05 を超える点を挙げる
- [ ] perf の5区分の内訳の表と図（perf と perftls、size 4096 を主、1024・2048 は参考。perf の overhead が大きい点はそう注記）
- [ ] trace から、カーネルごとの QR の中の1回の時間（中央値）と、1コアのカーネル計測（同じ nb、ib = nb/4）の比の表と図。trace（stamp）と tracetls の両方
- [ ] 同時に動くタスクの本数で時間を区切り、「多いところ」と「少ないところ」（QR の始まり・終わり）で、カーネルごとの1回の時間と、perftrace の perf の内訳を比べた表と図（ユーザーの発案：多いところの1区間と、少ないところの1区間を比べて、4カーネルの相互作用があるかを見たい）。区切り方（本数のしきい値など）は自分で決めてよいが、決め方を RESULT.md に書く
- [ ] 1枚で全体が分かる概要図 `fig_overview.png`

## 注意
- 計測はしない。EPYC に接続しない。commit しない
- 結果が過去の結論（task-overhead-cause の RESULT.md：alloc/free の割合、tls で速くなること）と食い違えば「判断が要る」ではなく「気になる点」に書いて先に進む。区切り方で結論が大きく変わるときだけ止まる
- 図の表記は η を使わず E_カーネル・E_並列 と書く（使うなら）。日本語のフォントは既存の analysis の図と同じ設定を使う
