"""図：a_analyze.py の CSV（data/a_time.csv・d_excess.csv・e_perf.csv・f_gomp.csv）から。
  fig_time_rt.png       size ごとに、nb と Time（libiomp5・libgomp・当てはめなしのモデル）。縦軸は対数
  fig_breakdown_rt.png  size 2048・4096 の nb ごとに、時間の内訳（壁の時間に直した値 ＝ p × Time に対する割合 × Time）を
                        libiomp5（左）と libgomp（右）で並べる。libgomp はロック待ち（gomp_mutex_lock_slow）を分ける
配色は dataviz の既定の categorical（青・橙・アクア・黄、validate_palette.js で確認）と灰色
"""
import sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import *
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker

plt.rcParams["font.family"] = ["Noto Sans CJK JP", "DejaVu Sans"]
INK, INK2, MUTED, GRID, AXIS, SURF = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7", "#fcfcfb"
BLUE, ORANGE, AQUA, YELLOW, GRAY = "#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#b5b3ab"


def rd(name):
    return list(csv.DictReader(open(DATA / name)))


def style(ax):
    ax.set_facecolor(SURF)
    for k in ("top", "right"):
        ax.spines[k].set_visible(False)
    for k in ("left", "bottom"):
        ax.spines[k].set_color(AXIS)
    ax.tick_params(colors=MUTED, labelsize=8)
    ax.grid(axis="y", color=GRID, lw=0.6)
    ax.set_axisbelow(True)


# 1. Time と nb
A_ = rd("a_time.csv")
D_ = rd("d_excess.csv")
sizes = sorted({int(r["size"]) for r in A_})
fig, axs = plt.subplots(1, len(sizes), figsize=(4.2 * len(sizes), 3.6), facecolor=SURF)
for ax, s in zip(axs, sizes):
    rows = sorted([r for r in A_ if int(r["size"]) == s], key=lambda r: int(r["nb"]))
    nb = [int(r["nb"]) for r in rows]
    for rt, c, lab in (("iomp", BLUE, "libiomp5"), ("gomp", ORANGE, "libgomp")):
        y = [float(r[f"{rt}_T_med"]) * 1e3 for r in rows]
        lo = [float(r[f"{rt}_T_min"]) * 1e3 for r in rows]
        hi = [float(r[f"{rt}_T_max"]) * 1e3 for r in rows]
        ax.fill_between(nb, lo, hi, color=c, alpha=0.15, lw=0)
        ax.plot(nb, y, color=c, lw=2, marker="o", ms=5, label=lab, zorder=3)
        up = y[-1] >= [float(r[f"{o}_T_med"]) * 1e3 for r in rows for o in ("iomp", "gomp") if o != rt][-1]
        ax.annotate(lab, (nb[-1], y[-1]), xytext=(5, 6 if up else -6), textcoords="offset points", fontsize=8, color=INK2, va="center")
    m = sorted([r for r in D_ if int(r["size"]) == s and r["rt"] == "iomp"], key=lambda r: int(r["nb"]))
    ax.plot([int(r["nb"]) for r in m], [float(r["t_model"]) * 1e3 for r in m], color=MUTED, lw=1.5, ls="--", label="当てはめなしのモデル")
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
    ax.yaxis.set_minor_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}" if str(f"{v:g}")[0] in "1235" else ""))
    ax.set_xticks(nb)
    ax.set_xlim(nb[0] - 8, nb[-1] + 40)
    ax.set_title(f"size {s}（p = 32）", fontsize=10, color=INK)
    ax.set_xlabel("nb", fontsize=9, color=INK2)
    style(ax)
axs[0].set_ylabel("Time [ms]（対数。帯は 3 回の最小〜最大）", fontsize=9, color=INK2)
h, l = axs[0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=3, fontsize=8, frameon=False)
fig.suptitle("EPYC 7543：OpenMP のランタイムだけを替えたときの Time（同じ plasmatest・libplasma・OpenBLAS、過去の最適な ib）", fontsize=10, color=INK)
fig.tight_layout(rect=(0, 0.07, 1, 0.94))
fig.savefig(ROOT / "fig_time_rt.png", dpi=150)
plt.close(fig)

# 2. 内訳
E_ = {(r["rt"], int(r["size"]), int(r["nb"])): r for r in rd("e_perf.csv")}
F_ = {(int(r["size"]), int(r["nb"])): r for r in rd("f_gomp.csv")}
CAT = [("計算（OpenBLAS＋core_blas）", BLUE), ("共有の表（alloc/free）", ORANGE), ("libgomp のロック待ち", AQUA),
       ("OpenMP（ロック待ち以外）", YELLOW), ("カーネル・CPU 外・ほか", GRAY)]


def parts(rt, s, nb):
    r = E_[(rt, s, nb)]
    T = float(r["T_stamp_med"]) * 1e3
    f = lambda k: float(r[k]) / 100 * T
    omp = sum(f(k) for k in ("omp_task", "omp_other", "omp_wait", "omp_fwd"))
    lock = float(F_[(s, nb)].get("pt_mutex_spin") or 0) / 100 * T if rt == "gomp" else 0.0
    rest = T - (f("blas_compute") + f("core_blas")) - f("blas_alloc") - omp
    return [f("blas_compute") + f("core_blas"), f("blas_alloc"), lock, omp - lock, rest], T


nbs = [32, 64, 96, 128, 192]
fig, axs = plt.subplots(2, len(nbs), figsize=(2.3 * len(nbs), 6.0), facecolor=SURF)
for i, s in enumerate((2048, 4096)):
    for j, nb in enumerate(nbs):
        ax = axs[i][j]
        for x, rt in ((0, "iomp"), (1, "gomp")):
            ps, T = parts(rt, s, nb)
            b = 0
            for (lab, c), v in zip(CAT, ps):
                ax.bar(x, v, bottom=b, width=0.62, color=c, edgecolor=SURF, linewidth=1.5, label=lab if (i, j, x) == (0, 0, 1) else None)
                b += v
            ax.text(x, T, f"{T:.0f}", ha="center", va="bottom", fontsize=7, color=INK2)
        ax.set_xticks([0, 1], ["iomp", "gomp"], fontsize=8)
        ax.set_title(f"size {s}・nb {nb}", fontsize=9, color=INK)
        ax.margins(y=0.12)
        style(ax)
    axs[i][0].set_ylabel("壁の時間に直した内訳 [ms]", fontsize=9, color=INK2)
h, l = axs[0][0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=5, fontsize=8, frameon=False)
fig.suptitle("時間の内訳（perf の p × Time に対する割合 × stamp の Time。上の数字は Time [ms]。軸は図ごとに違う）", fontsize=10, color=INK)
fig.tight_layout(rect=(0, 0.05, 1, 0.95))
fig.savefig(ROOT / "fig_breakdown_rt.png", dpi=150)
print("書いた:", ROOT / "fig_time_rt.png", ROOT / "fig_breakdown_rt.png")
