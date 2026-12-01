# beta-tau-model（2026-12-02）

指示書：`~/Documents/tileQR_research/chats/2026-12-02_beta-tau-model_brief.md`（別のチャットで `/pickup`、ユーザーと相談しながら進めた）

- 目的：β（E_カーネル = nb/(nb+β)）の決め方を全機種でそろえ、τ の項を加えたモデルの形を 1 つに決める
- 入力：`raw/ssrfb`（DTSMQR 1 コア、io.load_ssrfb）、12-02 に直した derived と `kurzak.load_qr_curves`、
  不老・弐の各点の最大（`analysis/2026-12-02_trial-aggregation-check/data/e_flow2_curves.csv`）、
  EPYC 7543 gomp のカーネル計測（`analysis/2026-12-01_kernel-bench-epyc-gomp/data/a_grid.csv`）
- 計測はしていない。図の作り直し（完了条件 3）は `analysis/2026-12-02_pred-vs-meas-time/` の v2_*
