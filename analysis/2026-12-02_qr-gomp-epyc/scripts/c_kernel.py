"""c. trace から、カーネルごとの QR の中の1回の時間と、1コアのカーネル計測（同じビルド、同じ nb、ib = nb/4）の比。

trace の読み方は check_trace.load()。数えるのは depth 0（入れ子の dtsmqr は数えない。dtsqrt の時間に含まれる）、
計時区間（stamp 0〜1）の中で始まったもの、そろったタイルだけ（m = n = nb、k は 0 か nb。端のタイルは除く。nb 96 だけが端を持つ）。
1回分の値：その実行（round）の中での中央値。3回の値：round ごとの中央値の中央値。
1コアの時間：2026-12-01_kernel-bench-epyc-gomp の data/a_grid.csv の t_rep（5回の median の中央値）、ib = nb/4。
あわせて、タスクの時間の合計 /(p × 区間の長さ)（以下「タスクの占有率」）を出す（perf の計算＋確保と解放と比べる確かめ用）。
出力：data/c_kernel.csv（kind × size × nb × kernel：n、中央値 [us]、平均 [us]、1コア [us]、比）、
      data/c_busy.csv（kind × size × nb：タスクの占有率の3回の中央値）、fig_kernel_ratio.png
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import *

plt = setup_fonts()
from matplotlib.lines import Line2D  # noqa: E402

KB1 = kernel_bench()
rows = read_runs()
out, busy = [], []
for kind in ("trace", "tracetls", "perftrace"):
    for s in SIZES:
        for nb in NBS:
            per = defaultdict(list)     # kernel -> [round の中央値]
            mean = defaultdict(list)
            cnt = defaultdict(list)
            occ = []
            for r in [r for r in rows if r["kind"] == kind and r["size"] == s and r["nb"] == nb]:
                meta, recs = trace_load(str(D / "trace" / r["tag"]))
                w0, w1 = meta["stamps"][0]["mono_ns"], meta["stamps"][1]["mono_ns"]
                d = defaultdict(list)
                tot = 0
                for t in recs:
                    if t[9] != 0 or not (w0 <= t[0] <= w1):
                        continue
                    tot += t[1] - t[0]
                    if t[2] == nb and t[3] == nb and t[4] in (0, nb):
                        d[KERNELS[t[8] - 1]].append((t[1] - t[0]) * 1e-3)
                occ.append(tot / (P * (w1 - w0)))
                for k in KERNELS:
                    per[k].append(st.median(d[k]))
                    mean[k].append(st.fmean(d[k]))
                    cnt[k].append(len(d[k]))
            busy.append(dict(kind=kind, size=s, nb=nb, task_occupancy=median(occ)))
            for k in KERNELS:
                t1 = KB1[(k, nb, nb // 4)] * 1e6
                m = median(per[k])
                out.append(dict(kind=kind, size=s, nb=nb, kernel=k, n_per_round=cnt[k][0], median_us=m,
                                median_min_us=min(per[k]), median_max_us=max(per[k]), mean_us=median(mean[k]),
                                onecore_us=t1, ratio=m / t1, ratio_mean=median(mean[k]) / t1))
wcsv("c_kernel.csv", out)
wcsv("c_busy.csv", busy)

idx = {(r["kind"], r["size"], r["nb"], r["kernel"]): r for r in out}
for kind in ("trace", "tracetls", "perftrace"):
    print(f"\n## {kind}：QR の中の1回の時間の中央値 [us] / 1コア [us] ＝ 比")
    print("| size | nb | " + " | ".join(KERNELS) + " |")
    print("|---|---|" + "---|" * 4)
    for s in SIZES:
        for nb in NBS:
            print(f"| {s} | {nb} | " + " | ".join(
                f"{idx[(kind, s, nb, k)]['median_us']:.1f} / {idx[(kind, s, nb, k)]['onecore_us']:.1f} = {idx[(kind, s, nb, k)]['ratio']:.2f}"
                for k in KERNELS) + " |")
print("\n## タスクの占有率（3回の中央値）")
for b in busy:
    print(b["kind"], b["size"], b["nb"], f"{b['task_occupancy']:.3f}")

# 図：size ごとに1枚、横軸 nb、縦軸 比。実線 trace、破線 tracetls
fig, axes = plt.subplots(1, 3, figsize=(15, 4.6), sharey=True)
for ax, s in zip(axes, SIZES):
    for k in KERNELS:
        for kind, ls, mk in (("trace", "-", "o"), ("tracetls", "--", "s")):
            ys = [idx[(kind, s, nb, k)]["ratio"] for nb in NBS]
            ax.plot(NBS, ys, ls, marker=mk, ms=4, color=KCOLOR[k], lw=1.5)
    ax.axhline(1, color="#555", lw=0.8)
    ax.set_yscale("log")
    ax.set_yticks([1, 1.5, 2, 3, 5, 10, 20])
    ax.set_yticklabels(["1", "1.5", "2", "3", "5", "10", "20"])
    ax.set_xticks(NBS)
    ax.set_xlabel("nb（ib = nb/4）")
    ax.set_title(f"size {s}", fontsize=10)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(color="#e2e2e2", lw=0.6)
axes[0].set_ylabel("QR の中の1回の時間（中央値）/ 1コアの時間（対数）")
h = [Line2D([], [], color=KCOLOR[k], lw=2, label=k) for k in KERNELS]
h += [Line2D([], [], color="#555", ls="-", marker="o", label="trace（OpenBLAS のまま）"),
      Line2D([], [], color="#555", ls="--", marker="s", label="tracetls（共有の表を使わない）")]
fig.legend(handles=h, loc="lower center", ncol=6, fontsize=8.5, frameon=False)
fig.suptitle("EPYC 7543 gomp、p = 32：QR の中のカーネル1回の時間 ÷ 1コアの計測（同じビルド、同じ nb、ib = nb/4。そろったタイルだけ、3回の中央値）",
             fontsize=10.5)
fig.tight_layout(rect=(0, 0.07, 1, 0.95))
fig.savefig(ROOT / "fig_kernel_ratio.png", dpi=150)
print("saved fig_kernel_ratio.png")
