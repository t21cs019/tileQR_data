# 余分な時間とタスク数の図：全 CPU・3つの定義・最適 nb の強調あり／なし（2026-11-18）

任された作業：余分な時間とタスク数の関係を、すべての CPU（eta_eff.csv の 13 構成＋不老・弐の 14）について、3つの定義で図にする。今日のスライド（2026-11-18 の p.16〜18）の図のように、**実測で最も高い性能を出した nb（実測最適 nb）** を赤で強調した版と、強調しない版を作る。出力は 6 つのフォルダに分ける。計測はしない（DAG の模擬は計算機の外でローカルに行う）。

## 定義

- 定義M：余分な時間 = 実測 − W/(p·A·E_カーネル·E_並列)（r0 = 1、E_並列 は理論値 c = √7.5・k = 2）
- 定義K：余分な時間 = 実測 − W/(p·A·E_カーネル)（E_並列 を引かない）
- 定義DAG：余分な時間 = 実測 − T_sim（PLASMA dgeqrf の DAG を p 本のワーカーでリストスケジューリングした模擬の時間。fifo。`2026-11-17_dag-parallelism` の b_sim.py・c_split.py と同じ方法。T_sim = T_sim_units × (nb³/3)/(A·1e9·E_カーネル)）
- W = 4/3·size³、E_カーネル = nb/(nb+β)（A・β は機種ごと。不老・弐は A = 99.7・β = 124）、タスク数 = N³/3 + N²/2（N = size/nb）
- 実測最適 nb：3機種以外も含め eta_eff.csv の size ごとに G 最大の nb、不老・弐は T_obs_mean 最小の nb（`2026-11-18_extra-time-vs-tasks-allcpu/data/common_points.csv` の nb_opt）
- 点の元：`2026-11-18_extra-time-vs-tasks-allcpu/data/common_points.csv`（14 CPU、excess_M・excess_K・nb_opt・nb_pred）。不老・弐の定義DAG は `2026-11-17_dag-parallelism/data/c_split.csv`（kernel = ib=nb/8、policy = fifo）の rest_mean（= T_obs_mean − T_sim）

## 模擬の範囲（メモリの制約）

- この機械はメモリ 11 GB（空き約 4 GB）。模擬は 1.7M タスクで 13.5 秒・0.67 GB。**タスク数 6M を超える点（size 16384 の nb 32〜56）は模擬しない**（約 4500 万タスクでメモリに載らない）。その点は定義DAG の図に出さず、図の注と RESULT に書く
- 模擬は (size, nb, p) だけで決まる（単位 nb³/3 flop）。同じ p の CPU で共有する。p = 2, 4, 6, 8, 12, 32, 64 の 7 通り（192 は既存）

## 出力

```
fig_K/fig_<cpu>.png        fig_K_best/fig_<cpu>.png
fig_M/fig_<cpu>.png        fig_M_best/fig_<cpu>.png
fig_DAG/fig_<cpu>.png      fig_DAG_best/fig_<cpu>.png
```
<cpu> は common_points.csv の cpu 列（i3-7100 … flow2）。1枚 960×690。

## 完了条件

- 6 フォルダそれぞれに 14 CPU の図（計 84 枚、各 960×690）があり、図の注に定義（余分な時間、タスク数、τ の当てはめ方）が書いてある
- `_best` のフォルダの図では、size ごとの実測最適 nb の点が赤で強調されている。余分な時間 ≤ 0 で描けない最適 nb の点は、図の中に size と nb を書いてある
- 定義DAG の模擬の結果（p・size・nb ごとの T_sim_units）が `data/` の CSV にあり、模擬しなかった点が RESULT.md に書いてある
- RESULT.md の「1. 結論」に、CPU × 定義の全点の傾き・R²・τ の表と、傾き 0.8〜1.2 に入る CPU の数（定義ごと・範囲ごと）がある
