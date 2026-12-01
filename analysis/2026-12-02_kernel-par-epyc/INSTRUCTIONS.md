# 指示（2026-12-02、司令塔から lab-worker へ。受け取ったとおり）

テーマ：`kernel-par-epyc`（日付 2026-12-02。`~/Workspace/tileQR_data/analysis/2026-12-02_kernel-par-epyc/` を作る）

## 作業
EPYC 7543（p = 32、libgomp、12-01 の gomp ビルド）で、DTSMQR と DORMQR を 32 本同時に流した計測（kernel-par）を集計し、「QR の中のカーネルが1コアより遅い（tls の回で size 4096 で 1.34〜1.96 倍）」理由を、クロック・同時実行（独立）・QR の形・共有の表 に分ける。解釈は最小限、数値と図を出す。

## 材料
- データ（司令塔で確認済み。TASK.md 3.6 の8項目すべて期待どおり）：`~/Download/epyc/kernel-par_20261201/results/kernel-par_20261201_233354/`（本番。runs.csv、summary_r1〜3.csv、raw/、info.txt、meta.txt、perf/、obshim/）。試走は `kernel-par_20261201_233050`、確かめは `kernel-par_verify_20261201_233039`（p = 1 の比、`[warn]` 1件：dormqr nb 64 r1 の比 1.0606、r2・r3 は 0.98・1.01）
- 計測の中身：`~/Workspace/plasma-bench/scripts/hpc/epyc7543/campaigns/2026-12-02_kernel-par/TASK.md`（モード indep＝各スレッドが自分のタイルを独立に／qrstep＝QR の K 段目の形で列を巡回に分ける、shim none（共有の表あり）と tls（差し替え）、p、K、クロックの取り方 perf_percpu＝runs.csv の ghz_proc・ghz_percpu）と `~/Workspace/plasma-bench/native/kernel_bench/kernel_bench.c`（summary の列：mean・median は1回、round_* は1回＝全スレッドの最大）
- 1コアの計測（同じビルド）：`~/Workspace/tileQR_data/analysis/2026-12-01_kernel-bench-epyc-gomp/`（a_grid.csv の t_rep。約 3.7 GHz）
- QR の中のカーネル1回の時間（同じビルド）：`~/Workspace/tileQR_data/analysis/2026-12-02_qr-gomp-epyc/RESULT.md` §1.3・§1.4 と data/c_kernel.csv・e_kern_hilo.csv（QR の計測のクロックは meta.txt で 2.7〜2.8 GHz）

## 完了条件
- [ ] 表：カーネル × モード（indep・qrstep）× shim × p × nb（× K）の1回の時間の中央値（3回の中央値）と、p = 1 に対する比、1コアの計測（同じ nb・ib）に対する比、実効クロック（GHz）
- [ ] クロックで直した比（時間 × GHz、つまりサイクル数での比）。p = 32 の遅さのうち、クロックの低下で説明できる分とそれ以外を数値で分ける
- [ ] 分解の表と図（DTSMQR・DORMQR、主な nb）：1コア → p = 32 indep（クロックと同時実行）→ qrstep（QR の形：タイルの共有）→ shim none（共有の表）の各段の倍率。qr-gomp-epyc の QR の中の比（trace・tracetls、hi 区間）と並べ、どこまで説明できたかを書く
- [ ] 概要図 1 枚 `fig_overview.png`

注意：
- 計測はしない。EPYC に接続しない。commit しない。書いてよいのは新しいディレクトリだけ
- 「判断が要る」は結論が選び方で大きく変わるときだけ。それ以外は「気になる点」に書いて進める
- 図の表記は η を使わず E_カーネル・E_並列。日本語のフォントは既存の analysis の図と同じ設定
