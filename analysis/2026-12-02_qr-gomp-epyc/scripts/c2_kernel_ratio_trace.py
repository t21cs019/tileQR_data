"""c2：fig_kernel_ratio.png から tracetls（共有の表を使わない回）を外し、trace（OpenBLAS のまま）だけを描く（2026-12-02、スライド用）。

入力：data/c_kernel.csv（c_kernel.py の出力。kind = trace だけ使う）
出力：fig_kernel_ratio_trace.png
"""
import csv
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import KCOLOR, KERNELS, NBS, ROOT, SIZES, setup_fonts  # noqa: E402

plt = setup_fonts()
from matplotlib.lines import Line2D  # noqa: E402

idx = {(int(r["size"]), int(r["nb"]), r["kernel"]): float(r["ratio"])
       for r in csv.DictReader(open(ROOT / "data/c_kernel.csv")) if r["kind"] == "trace"}
assert len(idx) == len(SIZES) * len(NBS) * len(KERNELS)
fig, axes = plt.subplots(1, 3, figsize=(15, 4.6), sharey=True)
for ax, s in zip(axes, SIZES):
    for k in KERNELS:
        ax.plot(NBS, [idx[(s, nb, k)] for nb in NBS], "-", marker="o", ms=4, color=KCOLOR[k], lw=1.8)
    ax.axhline(1, color="#555", lw=0.8)
    ax.set_yscale("log")
    ax.set_yticks([1, 1.5, 2, 3, 5, 10, 20])
    ax.set_yticklabels(["1", "1.5", "2", "3", "5", "10", "20"])
    ax.set_xticks(NBS)
    ax.set_xlabel("nb（ib = nb/4）")
    ax.set_title(f"size {s}", fontsize=11)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(color="#e2e2e2", lw=0.6)
axes[0].set_ylabel("QR の中の1回 ÷ 1コア（対数）")
fig.legend(handles=[Line2D([], [], color=KCOLOR[k], lw=2, marker="o", label=k) for k in KERNELS],
           loc="lower center", ncol=4, fontsize=10, frameon=False)
fig.suptitle("EPYC 7543 gomp、p = 32：QR の中のカーネル1回の時間 ÷ 1コアの計測（同じビルド、同じ nb、ib = nb/4。3回の中央値）",
             fontsize=11)
fig.tight_layout(rect=(0, 0.07, 1, 0.95))
fig.savefig(ROOT / "fig_kernel_ratio_trace.png", dpi=150)
print("saved fig_kernel_ratio_trace.png")
