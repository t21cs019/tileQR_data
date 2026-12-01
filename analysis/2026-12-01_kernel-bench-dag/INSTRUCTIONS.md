# 4カーネルの1コア計測を DAG の模擬に入れる（2026-12-01）

指示書：`~/Documents/tileQR_research/chats/2026-12-01_kernel-bench-dag_brief.md`（目的・入力・完了条件はそちら）。計測はしていない。

## 12-01 にユーザーと決めたこと

- ビルドの違い：(a)＋(b)。違いを書いたうえで1コアの時間をそのまま重みに使い、size 4096 で perf のカーネルごとの時間との比を「並列の遅れ＋ビルドの差の合計」として載せる
- 取る順：cp を主、fifo を併記
- nb 32：参考として表に載せる。図と最速の nb の判定には入れない

## 再現

```
cd ~/Workspace/tileQR_data
uv run python analysis/2026-12-01_kernel-bench-dag/scripts/a_predict.py       # 15 点の予測と実測 → data/a_points.csv
uv run python analysis/2026-12-01_kernel-bench-dag/scripts/b_compute_split.py # カーネルごとの比、γ の分け方、N×γ → data/b_*.csv
uv run python analysis/2026-12-01_kernel-bench-dag/scripts/c_fine_nb.py       # 細かい格子の予測 → data/c_fine_nb.csv
uv run python analysis/2026-12-01_kernel-bench-dag/scripts/d_fig.py           # 図 3 枚
uv run python analysis/2026-12-01_kernel-bench-dag/scripts/e_nb_shape.py      # 最小との差 → data/e_nb_shape.csv
```
