# 担当 F：余分な時間とタスク数の図（定義K・M、実測最適 nb の強調あり／なし）（2026-11-18）

## 1. 結論

- 図：fig_K/・fig_K_best/・fig_M/・fig_M_best/ に各 14 枚、計 56 枚。すべて 960×690。
  - `_best` では size ごとの実測最適 nb（common_points.csv の nb_opt）の点を赤の縁取りで強調し、凡例に「赤の縁取り：実測最適 nb（size ごとに性能が最も高い nb）」を入れた。描けない最適 nb は図の右下に赤枠で「≤0 で描けない最適 nb：size … nb …」と書いた。
  - 強調なし版は、赤の点・赤の凡例・右下の注だけを除いた同じ図。
- 前回の当てはめとの照合：data/f_fit.csv（84 行 = 14 CPU × 定義 K・M × 3範囲）の K・M を、`2026-11-18_extra-time-vs-tasks-allcpu/data/{a,b,c}_fit.csv`（42 行ずつ）と cpu・definition・subset で結合し、%.4g で保存した値どうしを比べた。n_total・n_nonpositive・n・slope・R2・tau_us の**全行が一致**（最大差 0、panel も一致、結合漏れ 0）。
- `--def DAG`：分岐を実装済み（data/dag_points.csv の excess_DAG を読み、NaN の点は図・当てはめ・n_total から除く。描けない最適 nb には「（模擬なし）」を付ける。注の定義は指示どおり）。本物のデータは無いので、仮の dag_points.csv（excess_K×0.5、size 16384 の nb ≤ 56 と最適 nb を NaN）をスクラッチに置いて動作だけ確かめた（14 枚×2、エラーなし）。本番の fig_DAG*/ は作っていない。

定義 K・M で、実測最適 nb の点が余分な時間 ≤ 0 で描けなかったもの：

| 定義 | CPU | size（nb） |
|---|---|---|
| K | — | なし（14 CPU すべて描けた） |
| M | i3-7100 | 1024（208）、2048（240） |
| M | i5-7400 | 1024（152）、2048（240） |
| M | i3-10100 | 1024（148）、2048（264） |
| M | i3-8100 | 1024（148）、2048（232） |
| M | e3-1220v3 | 1024（136）、2048（240）、4096（376） |
| M | i7-7700 | 1024（148）、2048（260） |
| M | i5-8500 | 1024（116）、2048（176） |
| M | i5-9600 | 1024（120）、2048（192） |
| M | r5-7400f | 1024（96）、2048（176）、4096（380）、8192（456）、16384（472）（全 size） |
| M | i7-6900k | 2048（176）、4096（280） |

定義M で描けない最適 nb は 10 CPU・24 点。p ≥ 12 の4機種（xeon4214, epyc7543, epyc7702, flow2）は K・M とも全 size で描けた。

## 2. データの確認

- 点：`2026-11-18_extra-time-vs-tasks-allcpu/data/common_points.csv` を CSV で読んだ（14 CPU、計 6,297 点。common.py は import していない）。nb == nb_opt の点は 61 点で、(cpu, size) の組 61 と一致（各 size に最適 nb の点がちょうど 1 つある）。
- 当てはめ：gcommon.py（`2026-11-18_extra-time-vs-tasks/scripts/gcommon.py` 54〜69 行）の fit_loglog・slope_table を f_figs.py に写した（式は同じ）。
- 見た目は allcpu の a_figs.py に合わせた。強調は k_pred_figs.py の pred_marks（41〜43 行：s=260・linewidths 3.2・赤 #d62728・zorder 6）を 960×690 用に s=110・linewidths 2.2 に縮めた。不老・弐の注のデータ元は c_figs.py の SRC と同じ文。
- 指示と違っていた点：なし。

## 3. 手順

- `cd ~/Workspace/tileQR_data && uv run python analysis/2026-11-18_extra-time-3defs/scripts/f_figs.py --def K`（M も）。f_fit.csv は実行した定義の行だけを置き換えるので、K・M・DAG を順に走らせても他の定義の行は残る。
- Read で確かめた図：fig_M_best/fig_r5-7400f（右下に 5 行の注、重なりなし）、fig_M_best/fig_flow2、fig_K_best/fig_i7-6900k、fig_M/fig_e3-1220v3（点が少ない図）、仮データの fig_DAG_best/fig_epyc7702。赤の強調、文字の重なり・はみ出しは見当たらなかった。

## 気になる点・判断を保留したこと

- 注に「実測最適 nb = …」の一文を強調なし版にも入れている（_best と注を同じにするため）。不要なら消すだけ。
- DAG 版の注の「≤0」の数には、模擬しなかった点（NaN）を含めない（別に「模擬しなかった k 点は描かず当てはめにも使わない」と書く）。このため DAG の n_total は K・M より小さくなる（size 16384 を持つ CPU で）。
- 不老・弐の実測最適 nb（184/188/212/408）は予測 nb（32/40/72/128）よりずっと大きい。common_points.csv の値をそのまま使った。
