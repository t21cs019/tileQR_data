# 余分な時間とタスク数の図：全 CPU・定義K と M（2026-11-18）

任された作業：`analysis/2026-11-18_extra-time-vs-tasks/` の g 節（`scripts/g_definitions.py`、図 `fig_g_M.png`・`fig_g_K.png`）と同じ分析を、すべての CPU（eta_eff.csv の 13 構成＋不老・弐の 14）について行い、CPU ごとに定義M・定義K の図を1枚ずつ作る（計 28 枚）。計測はしない。

- 定義M：余分な時間 = 実測 − W/(p·A·E_カーネル·E_並列)（r0 = 1、E_並列 は理論値 c = √7.5・k = 2）
- 定義K：余分な時間 = 実測 − W/(p·A·E_カーネル)（E_並列 を引かない）
- タスク数 = N³/3 + N²/2（N = size/nb）。予測 nb = tau_predictions.csv の nb_theory（不老・弐は 32/40/72/128）
- 点・当てはめは `scripts/common.py`（g の gcommon.points / fit_loglog / slope_table を全 CPU に広げたもの。司令塔が作成）を使う
- 図の見た目は g_definitions.py の1パネルと同じ（色 = nb、形 = size、塗り = nb ≥ 予測 nb、白抜き = nb < 予測 nb、実線 = 全点の τ、左上に全点・nb < 予測・nb ≥ 予測 の傾き・R²・τ、注に定義）。1枚 960×690
- 作業は3つの lab-worker が CPU を分けて並列に行う（a：p = 2〜4 の5機種、b：p = 4〜8 の5機種、c：p ≥ 12 の4機種）。各担当は `scripts/<記号>_figs.py`、`data/<記号>_fit.csv`、`RESULT_<記号>.md` だけを書く。司令塔が RESULT.md にまとめる

## 完了条件

- 14 CPU すべてについて `fig_<CPU>_M.png` と `fig_<CPU>_K.png` があり（計 28 枚、各 960×690）、図の注に定義（余分な時間、タスク数、τ の当てはめ方）が書いてある
- 各点の元データが `data/common_points.csv`、CPU×定義×範囲（全点・nb < 予測 nb・nb ≥ 予測 nb）の傾き・R²・τ・n・≤ 0 の点数が `data/{a,b,c}_fit.csv` にある
- RESULT.md の「1. 結論」に、CPU ごと・定義ごとの全点の傾き・R²・τ の表と、傾き 0.8〜1.2 に入る CPU の数（定義M・K それぞれ）がある
- p ≥ 12 の4機種の値が既存の `2026-11-18_extra-time-vs-tasks/data/g_fit.csv` と一致することを確かめた
