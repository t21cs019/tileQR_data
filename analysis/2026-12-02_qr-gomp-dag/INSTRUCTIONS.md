# 指示（2026-12-07、/pickup で受け取ったもの）

指示書：`~/Documents/tileQR_research/chats/2026-12-02_qr-gomp-dag_brief.md`（目的・入力・完了条件はそちらが正）。

テーマ：同じ gomp ビルドの QR（trace つき）で、カーネルの1回の時間を DAG の模擬に入れ、実測と比べて「並列の遅れ」と「待ち」を分ける。

## 始める前に決めたこと（12-07、ユーザー）
- trace（共有の表あり、stamp と同じ条件）と tracetls（差し替え、tls と同じ条件）の両方で同じ分解を作って並べる
- 分解の「QR の中の計算」は trace の全タスク（depth 0、区間の中、端のタイルも含む）の時間の合計 ÷ p。DAG の模擬の重みはカーネルごと（同じ寸法ごと）の中央値

## 入力（読むだけ）
- QR：`~/Download/epyc/qr-gomp_20261201/results/benchmark/epyc_s1_smt-off_gomp_qr-gomp_20261201_223913/`（trace/、runs.csv）
- 集計済み：`../2026-12-02_qr-gomp-epyc/data/`（a_time.csv の Time の中央値）
- 1コア：`../2026-12-01_kernel-bench-epyc-gomp/data/a_grid.csv`（ib = nb/4 の t_rep）
- DAG：`../2026-11-17_dag-parallelism/scripts/common.py` の build_dag（war=True）・simulate（kernel-bench-dag の a_predict.py と同じ）
- 32 本同時：`../2026-12-02_kernel-par-epyc/data/`（並列の遅れの内訳に使う）

計測はしない。commit しない。
