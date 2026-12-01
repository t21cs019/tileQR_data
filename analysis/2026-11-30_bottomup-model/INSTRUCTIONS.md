# 2026-11-30 分解モデルの検討：手順

指示書：`~/Documents/tileQR_research/chats/2026-11-30_bottomup-model_brief.md`（pickup のチャットで相談しながら進める）。計測はしない。

## a：カーネルごとの計算時間（11-30、ユーザーの依頼）

- 問い：β から出した計算時間（W/(A·E_カーネル)、全カーネルで DTSMQR の A・β）と比べて、各カーネル（DGEQRT・DORMQR・DTSQRT・DTSMQR）の実際の計算時間はどのくらい違うか
- データ：perf の呼び出しの連なりがあるのは、`2026-11-24_epyc-libgomp` の perfg の3点だけ（EPYC 7543・p = 32・**libgomp**・size 4096・nb 32/64/128・round 1・299 Hz・`--call-graph dwarf`）。11-24 の task-overhead-cause の perf（libiomp5）には呼び出し元が無く、カーネルに分けられない
- 方法：計時区間の試料を、呼び出しの連なりにある最初の `plasma_core_(omp_)d*` で分ける。葉が libgomp ならランタイム、`blas_memory_alloc/free` なら共有の表、それ以外でカーネルが分かれば計算
- `dgemm_kernel`（OpenBLAS のアセンブリ）は呼び出し元がたどれない（連なりの長さ 1）。これは、カーネルが分かった試料のうち葉が `dgemm_*copy`・`dgemm_beta` のものの数の比で各カーネルに配る（推定）
- 予測：カーネルごとの演算量（`2026-11-17_dag-parallelism/scripts/common.py` の `build_dag`）/ (A·E(nb))、A = 60.09 GFlops、β = 184.3（`2026-10-27_gen4-kernel-term/data/eta_eff.csv`）
- 実行：`cd ~/Workspace/tileQR_data && uv run python analysis/2026-11-30_bottomup-model/scripts/a_kernel_split.py`

## b〜d（11-30）

- 11-30 にユーザーが「これからは OpenMP のランタイムを libgomp にそろえる」と決めた。分析は libgomp を主、libiomp5 を参考にする
- b：`scripts/b_compute_ratio.py`。入力 `2026-11-24_epyc-libgomp/data/e_perf.csv`、出力 `data/b_compute_ratio.csv`
- c・d：`2026-11-17_dag-parallelism/scripts/common.py` の `build_dag` で演算量とクリティカルパスを計算（その場の計算。結果は RESULT.md に書いた）

## e（11-30）

- 方針（ユーザー）：今のモデルの要素は使うが、新しいモデルとして始める。最初の一歩は既存のデータでどこまで分かるかを見る
- `scripts/c_existing_terms.py`：EPYC 7543・p = 32・libgomp の 15 点で、計算・DAG の待ち・残り → `data/c_existing_terms.csv`
- `scripts/d_create_rate.py`：主スレッドの生成の速さ c を二分法で当てる（nb ≥ 64）→ `data/d_create_rate.csv`
- `scripts/e_time_profile.py`：perfg の試料を計時区間の10区間ごとに数える → `data/e_time_profile.csv`
- `scripts/f_dag_kernel_weights.py`：DAG の模擬で、計算の合計をそろえたままカーネルごとの重みを変える（U・K・K3）→ `data/f_dag_kernel_weights.csv`
- `scripts/g_fig_dag_vs_meas.py`：12 点の実測の内訳と DAG の予測（K・U）を並べた図 → `fig_dag_vs_meas.png`・`data/g_dag_vs_meas.csv`
- `scripts/h_fig_dag_vs_meas_beta.py`：g の図に、β と演算量の比だけの DAG の予測（policy='cp'、HTML と同じ取る順）を足した図 → `fig_dag_vs_meas_beta.png`・`data/h_dag_vs_meas_beta.csv`
- `scripts/i_fig_four_models.py`：実測・K・U・β の4本の図と、計算・待ちを分けた図 → `fig_four_models.png`・`fig_comp_wait_split.png`・`data/i_comp_wait.csv`。HTML と `build_dag` のクリティカルパスが 30N − 28 であることも確認
- `scripts/j_gamma_from_kernels.py`：γ をカーネルごとの遅さ（a）と演算量の割合で説明できるか → `data/j_gamma_from_kernels.csv`
- `scripts/k_fig_breakdown_models.py`：i の図を、実測は 11-24 の fig_breakdown_rt と同じ5区分で描き直す → `fig_breakdown_models.png`・`fig_breakdown_comp_rest.png`・`data/k_breakdown_models.csv`
