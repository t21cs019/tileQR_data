"""図：11-18 の EPYC 7543 の perf から、1タスクあたりの alloc／free のコア時間（積み上げ）。data/g_1118_af_per_task.csv から。"""
import sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import *
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams["font.family"] = ["Noto Sans CJK JP", "DejaVu Sans"]

rows = list(csv.DictReader(open(DATA / "g_1118_af_per_task.csv")))
rows = sorted(rows, key=lambda r: (int(r["size"]), int(r["nb"]), int(r["p"])))
fig, ax = plt.subplots(figsize=(7.5, 3.8))
x = range(len(rows))
a = [float(r["alloc_core_us_per_task"]) for r in rows]
f = [float(r["free_core_us_per_task"]) for r in rows]
ax.bar(x, a, width=0.6, color="#2a78d6", label="blas_memory_alloc", edgecolor="white", linewidth=1)
ax.bar(x, f, bottom=a, width=0.6, color="#eb6834", label="blas_memory_free", edgecolor="white", linewidth=1)
for i, (ai, fi) in enumerate(zip(a, f)):
    ax.text(i, ai + fi + 1, f"{ai + fi:.1f}", ha="center", va="bottom", fontsize=8, color="#333")
ax.set_xticks(list(x))
ax.set_xticklabels([f"p={r['p']}\nnb {r['nb']}\n{r['size']}" for r in rows], fontsize=8)
ax.set_ylabel("コア時間 [µs / タスク]")
ax.set_title("EPYC 7543（11-18 の perf、round 1）：1タスクあたりの作業領域の確保と解放", fontsize=10)
ax.spines[["top", "right"]].set_visible(False)
ax.grid(axis="y", color="#ddd", linewidth=0.6)
ax.set_axisbelow(True)
ax.legend(fontsize=8, frameon=False)
fig.tight_layout()
fig.savefig(ROOT / "fig_1118_alloc_free_per_task.png", dpi=150)
print("saved", ROOT / "fig_1118_alloc_free_per_task.png")
