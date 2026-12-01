"""
d：図（2026-11-30_bottomup-model/scripts/k_fig_breakdown_models.py の形をそのまま使う）。
  実測の棒は fig_breakdown_rt と同じ5区分（Time は perf の回、stamp の Time は黒い横線）。予測は分けない。
  fig_breakdown_new.png      nb ごとに 実測・新（1コアの時間、cp）・β・K の4本
  fig_breakdown_comp_rest_new.png 上段：計算だけ。下段：計算以外（実測は4区分の積み上げ、予測は DAG の模擬の待ち）
  fig_fine_nb.png            各系列の最小との差 [ms]。新しい予測の時間（細かい格子、c）と、実測の4点（perf の回・stamp）。参考：過去の libiomp5 の最速の nb と 95% の範囲
入力：data/a_points.csv、data/c_fine_nb.csv、derived/optima.csv
"""
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.lines import Line2D

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[1]
plt.rcParams["font.family"] = ["Noto Sans CJK JP", "DejaVu Sans"]
INK, INK2, MUTED, GRID, AXIS, SURF = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7", "#fcfcfb"
BLUE, ORANGE, AQUA, YELLOW, GRAY = "#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#b5b3ab"
MODEL_WAIT, HATCH_EDGE = "#ffffff", "#52514e"

d = pd.read_csv(HERE / "data/a_points.csv").query("nb >= 64").sort_values(["size", "nb"])
CAT = [("comp", "計算（OpenBLAS＋core_blas）", BLUE), ("table", "共有の表（alloc/free）", ORANGE),
       ("lock", "libgomp のロック待ち", AQUA), ("omp_rest", "OpenMP（ロック待ち以外）", YELLOW),
       ("rest", "カーネル・CPU 外・ほか", GRAY)]
MODELS = ["実測", "新", "β", "K"]
HATCH = {"新": "xxx", "β": "...", "K": "///"}
ALPHA = {"新": 1.0, "β": 0.5, "K": 0.75}
W, OFF = 0.21, (-0.33, -0.11, 0.11, 0.33)
sizes, nbs = (1024, 2048, 4096), (64, 96, 128, 192)


def style(ax):
    ax.set_facecolor(SURF)
    for k in ("top", "right"):
        ax.spines[k].set_visible(False)
    for k in ("left", "bottom"):
        ax.spines[k].set_color(AXIS)
    ax.tick_params(colors=MUTED, labelsize=8)
    ax.grid(axis="y", color=GRID, lw=0.6)
    ax.set_axisbelow(True)


def xlabels(ax):
    ax.set_xticks([i + o for i in range(len(nbs)) for o in OFF], [m for _ in nbs for m in MODELS], fontsize=6.5)
    for i, nb in enumerate(nbs):
        ax.text(i, -0.12, f"nb {nb}", transform=ax.get_xaxis_transform(), ha="center", fontsize=8, color=INK)


def bar(ax, x, hgt, bottom, color, hatch=None, alpha=1.0):
    if hatch:
        ax.bar(x, hgt, bottom=bottom, width=W, color=color, alpha=alpha, edgecolor=HATCH_EDGE, linewidth=0.8, hatch=hatch)
    else:
        ax.bar(x, hgt, bottom=bottom, width=W, color=color, alpha=alpha, edgecolor=SURF, linewidth=1.0)


def measured(ax, x, r, keys):
    b = 0
    for k, _, c in CAT:
        if k in keys:
            bar(ax, x, r[k], b, c)
            b += r[k]
    return b


def model_vals(r):
    return {"新": (r.comp_new, r.wait_new, r.T_new_cp), "β": (r.compB, r.waitB, r.TB), "K": (r.comp, r.waitK, r.TK)}


LEG_MODEL = [Patch(color=BLUE, label="計算（新：1コアの時間の和。β：演算量 /(A·E)。K：perf の量）"),
             Patch(facecolor=MODEL_WAIT, hatch="xxx", edgecolor=HATCH_EDGE, label="待ち（新の DAG の模擬、cp）"),
             Patch(facecolor=MODEL_WAIT, alpha=0.5, hatch="...", edgecolor=HATCH_EDGE, label="待ち（β の DAG の模擬、cp）"),
             Patch(facecolor=MODEL_WAIT, alpha=0.75, hatch="///", edgecolor=HATCH_EDGE, label="待ち（K の DAG の模擬、fifo）"),
             Line2D([], [], color=INK, lw=1.4, label="stamp の Time（perf なし）")]

# ---- 1. 4本の棒 ----
fig, axs = plt.subplots(1, 3, figsize=(15, 6.2), facecolor=SURF)
for ax, s in zip(axs, sizes):
    style(ax)
    ds = d[d["size"] == s].set_index("nb")
    for i, nb in enumerate(nbs):
        r = ds.loc[nb]
        x = [i + o for o in OFF]
        measured(ax, x[0], r, [k for k, _, _ in CAT])
        ax.hlines(r.T_stamp, x[0] - W / 2, x[0] + W / 2, color=INK, lw=1.4)
        ax.text(x[0], max(r["T"], r.T_stamp), f"{r['T']:.0f}", ha="center", va="bottom", fontsize=6.5, color=INK, fontweight="bold")
        for xx, m in zip(x[1:], MODELS[1:]):
            comp, wait, T = model_vals(r)[m]
            bar(ax, xx, comp, 0, BLUE, None, ALPHA[m])
            bar(ax, xx, wait, comp, MODEL_WAIT, HATCH[m], ALPHA[m])
            ax.text(xx, T, f"{T:.0f}", ha="center", va="bottom", fontsize=6.5, color=INK2)
    xlabels(ax)
    ax.set_ylim(0, ds["T"].max() * 1.12)
    ax.set_title(f"size {s}", fontsize=10, color=INK)
axs[0].set_ylabel("壁の時間に直した内訳 [ms]", fontsize=9, color=INK2)
leg = [Patch(color=c, label=lab) for _, lab, c in CAT] + LEG_MODEL
fig.legend(handles=leg, loc="upper center", bbox_to_anchor=(0.5, 0.95), ncol=5, fontsize=7.5, frameon=False)
fig.suptitle("EPYC 7543・p = 32・libgomp：実測（fig_breakdown_rt と同じ区分。Time は perf の回）・新（1コアの4カーネルの時間）・β・K。棒の上は Time [ms]",
             fontsize=10, color=INK, y=0.995)
fig.subplots_adjust(top=0.80, bottom=0.12, wspace=0.15)
fig.savefig(HERE / "fig_breakdown_new.png", dpi=150, bbox_inches="tight")
plt.close(fig)

# ---- 2. 計算だけ・計算以外だけ ----
fig, axs = plt.subplots(2, 3, figsize=(15, 8.0), facecolor=SURF)
for j, s in enumerate(sizes):
    ds = d[d["size"] == s].set_index("nb")
    for row in (0, 1):
        ax = axs[row][j]
        style(ax)
        top = 0
        for i, nb in enumerate(nbs):
            r = ds.loc[nb]
            x = [i + o for o in OFF]
            mv = model_vals(r)
            if row == 0:
                m0 = measured(ax, x[0], r, ["comp"])
                vals = [mv[m][0] for m in MODELS[1:]]
                for xx, m, v in zip(x[1:], MODELS[1:], vals):
                    bar(ax, xx, v, 0, BLUE, None, ALPHA[m])
            else:
                m0 = measured(ax, x[0], r, ["table", "lock", "omp_rest", "rest"])
                vals = [mv[m][1] for m in MODELS[1:]]
                for xx, m, v in zip(x[1:], MODELS[1:], vals):
                    bar(ax, xx, v, 0, MODEL_WAIT, HATCH[m], ALPHA[m])
            ax.text(x[0], m0, f"{m0:.1f}", ha="center", va="bottom", fontsize=6, color=INK)
            for xx, v in zip(x[1:], vals):
                ax.text(xx, v, f"×{v / m0:.2f}", ha="center", va="bottom", fontsize=6, color=INK2, rotation=90)
            top = max(top, m0, *vals)
        ax.set_ylim(0, top * 1.28)
        xlabels(ax)
        if row == 0:
            ax.set_title(f"size {s}", fontsize=10, color=INK)
axs[0][0].set_ylabel("計算 [ms]", fontsize=9, color=INK2)
axs[1][0].set_ylabel("計算以外 [ms]", fontsize=9, color=INK2)
leg = [Patch(color=c, label=lab) for _, lab, c in CAT] + LEG_MODEL[:4]
fig.legend(handles=leg, loc="upper center", bbox_to_anchor=(0.5, 0.955), ncol=5, fontsize=7.5, frameon=False)
fig.suptitle("計算と計算以外に分けて比べる（実測は fig_breakdown_rt と同じ区分、Time は perf の回）。実測の棒の上は値 [ms]、ほかは実測に対する比",
             fontsize=10, color=INK, y=0.995)
fig.subplots_adjust(top=0.86, bottom=0.08, hspace=0.42, wspace=0.15)
fig.savefig(HERE / "fig_breakdown_comp_rest_new.png", dpi=150, bbox_inches="tight")
plt.close(fig)

# ---- 3. 細かい格子の最速の nb ----
c = pd.read_csv(HERE / "data/c_fine_nb.csv")
opt = pd.read_csv(ROOT / "derived/optima.csv").query("config == 'epyc_s1_smt-off' and threads == 32")
fig, axs = plt.subplots(1, 3, figsize=(15, 4.6), facecolor=SURF)
for ax, s in zip(axs, sizes):
    style(ax)
    cs = c[c["size"] == s]
    ds = d[d["size"] == s]
    ax.plot(cs.nb, cs.T_new_cp - cs.T_new_cp.min(), color=BLUE, lw=1.6, label="新の予測（細かい格子、ib は1コアの和が最小のもの）")
    ax.plot(ds.nb, ds["T"] - ds["T"].min(), "o", color=INK, ms=5, label="実測 libgomp（perf の回）")
    ax.plot(ds.nb, ds.T_stamp - ds.T_stamp.min(), "s", mfc="none", color=INK2, ms=6, label="実測 libgomp（stamp）")
    o = opt[opt["size"] == s].iloc[0]
    ax.axvspan(o.nb_lo95, o.nb_hi95, color=YELLOW, alpha=0.18, label="参考：過去の libiomp5 の 95% の範囲（121 点）")
    ax.axvline(o.nb_opt, color=YELLOW, lw=1.2)
    b = cs.loc[cs.T_new_cp.idxmin()]
    ax.axvline(b.nb, color=BLUE, lw=1.0, ls="--")
    ax.set_title(f"size {s}：予測の最速 nb {int(b.nb)}、libiomp5 の最速 {int(o.nb_opt)}", fontsize=9, color=INK)
    ax.set_xlabel("nb", fontsize=8, color=INK2)
    ax.set_ylim(-0.05 * {1024: 15, 2048: 20, 4096: 160}[s], {1024: 15, 2048: 20, 4096: 160}[s])
axs[0].set_ylabel("各系列の最小との差 [ms]", fontsize=9, color=INK2)
fig.legend(*axs[0].get_legend_handles_labels(), loc="lower center", ncol=4, fontsize=7.5, frameon=False, bbox_to_anchor=(0.5, -0.06))
fig.suptitle("最速の nb：新の予測（nb によらない時間は入っていない）と実測。差で描くので、size ごとに一定の時間は打ち消される", fontsize=10, color=INK)
fig.subplots_adjust(top=0.85, wspace=0.18)
fig.savefig(HERE / "fig_fine_nb.png", dpi=150, bbox_inches="tight")
print("ok")
