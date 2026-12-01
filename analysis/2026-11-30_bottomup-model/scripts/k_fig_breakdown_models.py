"""
k：図を2つ（ユーザーの依頼、12-01）。i の図の実測の棒を、11-24 の fig_breakdown_rt.png と同じ切り方にする
（予測の分とそれ以外には分けない）。i の図はそのまま。
  実測の棒：2026-11-24_epyc-libgomp/scripts/b_fig.py の parts('gomp', …) と同じ5区分
    計算（OpenBLAS＋core_blas）／共有の表（alloc/free）／libgomp のロック待ち（mutex_spin）／OpenMP（ロック待ち以外）／カーネル・CPU 外・ほか
    割合（perf の p × Time に対する %）× Time。**Time は perf の回の中央値（T_perf_med）**。K・U の計算（perf の量）とそろえるため。
    fig_breakdown_rt.png は stamp（perf なし）の Time を掛けている。stamp の Time は黒い横線で示す
  予測の棒：K・U（計算は perf の量、待ちは DAG の模擬）、β（計算は演算量 /(A·E)、待ちは DAG の模擬、取る順は HTML と同じ cp）
  fig_breakdown_models.png    nb ごとに 実測・K・U・β の4本
  fig_breakdown_comp_rest.png 上段：計算だけ。下段：計算以外（実測は4区分の積み上げ、予測は DAG の模擬の待ち）
入力：2026-11-24_epyc-libgomp/data/e_perf.csv・f_gomp.csv、data/h_dag_vs_meas_beta.csv
出力：上の2つの図、data/k_breakdown_models.csv
"""
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.lines import Line2D

HERE = Path(__file__).resolve().parents[1]
SRC = HERE.parent / "2026-11-24_epyc-libgomp/data"
plt.rcParams["font.family"] = ["Noto Sans CJK JP", "DejaVu Sans"]
INK, INK2, MUTED, GRID, AXIS, SURF = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7", "#fcfcfb"
BLUE, ORANGE, AQUA, YELLOW, GRAY = "#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#b5b3ab"
MODEL_WAIT = "#ffffff"   # 予測の待ち（DAG の模擬）。実測の区分の色と分けるため白地＋濃い斜線
HATCH_EDGE = "#52514e"

e = pd.read_csv(SRC / "e_perf.csv").query("rt == 'gomp' and nb >= 64")
f = pd.read_csv(SRC / "f_gomp.csv")
h = pd.read_csv(HERE / "data/h_dag_vs_meas_beta.csv")
rows = []
for _, r in e.iterrows():
    s, nb = int(r["size"]), int(r.nb)
    T = r.T_perf_med * 1e3
    pc = lambda k: (0.0 if pd.isna(r[k]) else r[k]) / 100 * T
    g = f[(f["size"] == s) & (f["nb"] == nb)].iloc[0]
    comp = pc("blas_compute") + pc("core_blas")
    table = pc("blas_alloc")
    omp = sum(pc(k) for k in ("omp_task", "omp_other", "omp_wait", "omp_fwd"))
    lock = (0.0 if pd.isna(g.pt_mutex_spin) else g.pt_mutex_spin) / 100 * T
    hh = h[(h["size"] == s) & (h["nb"] == nb)].iloc[0]
    rows.append(dict(size=s, nb=nb, T=T, T_stamp=r.T_stamp_med * 1e3, comp=comp, table=table, lock=lock,
                     omp_rest=omp - lock, rest=T - comp - table - omp,
                     TK=hh.TK, TU=hh.TU, TB=hh.TB, compB=hh.compB))
d = pd.DataFrame(rows).sort_values(["size", "nb"])
d["waitK"], d["waitU"], d["waitB"] = d.TK - d.comp, d.TU - d.comp, d.TB - d.compB
d["noncomp"] = d["T"] - d["comp"]
d.round(3).to_csv(HERE / "data/k_breakdown_models.csv", index=False)

CAT = [("comp", "計算（OpenBLAS＋core_blas）", BLUE), ("table", "共有の表（alloc/free）", ORANGE),
       ("lock", "libgomp のロック待ち", AQUA), ("omp_rest", "OpenMP（ロック待ち以外）", YELLOW),
       ("rest", "カーネル・CPU 外・ほか", GRAY)]
MODELS = ["実測", "K", "U", "β"]
HATCH = {"K": "///", "U": "\\\\\\", "β": "..."}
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
    return {"K": (r.comp, r.waitK, r.TK), "U": (r.comp, r.waitU, r.TU), "β": (r.compB, r.waitB, r.TB)}


LEG_MODEL = [Patch(color=BLUE, alpha=0.5, label="計算（β：演算量 /(A·E)）"),
             Patch(facecolor=MODEL_WAIT, hatch="///", edgecolor=HATCH_EDGE, label="待ち（K の DAG の模擬）"),
             Patch(facecolor=MODEL_WAIT, hatch="\\\\\\", edgecolor=HATCH_EDGE, label="待ち（U の DAG の模擬）"),
             Patch(facecolor=MODEL_WAIT, alpha=0.5, hatch="...", edgecolor=HATCH_EDGE, label="待ち（β の DAG の模擬）"),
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
            a = 0.5 if m == "β" else 1.0
            bar(ax, xx, comp, 0, BLUE, None, a)
            bar(ax, xx, wait, comp, MODEL_WAIT, HATCH[m], a)
            ax.text(xx, T, f"{T:.0f}", ha="center", va="bottom", fontsize=6.5, color=INK2)
    xlabels(ax)
    ax.set_ylim(0, ds["T"].max() * 1.12)
    ax.set_title(f"size {s}", fontsize=10, color=INK)
axs[0].set_ylabel("壁の時間に直した内訳 [ms]", fontsize=9, color=INK2)
leg = [Patch(color=c, label=lab) for _, lab, c in CAT] + LEG_MODEL
fig.legend(handles=leg, loc="upper center", bbox_to_anchor=(0.5, 0.95), ncol=5, fontsize=7.5, frameon=False)
fig.suptitle("EPYC 7543・p = 32・libgomp：実測（fig_breakdown_rt と同じ区分。Time は perf の回）・K・U・β。棒の上は Time [ms]",
             fontsize=10, color=INK, y=0.995)
fig.subplots_adjust(top=0.80, bottom=0.12, wspace=0.15)
fig.savefig(HERE / "fig_breakdown_models.png", dpi=150, bbox_inches="tight")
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
                    bar(ax, xx, v, 0, BLUE, None, 0.5 if m == "β" else 1.0)
            else:
                m0 = measured(ax, x[0], r, ["table", "lock", "omp_rest", "rest"])
                vals = [mv[m][1] for m in MODELS[1:]]
                for xx, m, v in zip(x[1:], MODELS[1:], vals):
                    bar(ax, xx, v, 0, MODEL_WAIT, HATCH[m], 0.5 if m == "β" else 1.0)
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
fig.savefig(HERE / "fig_breakdown_comp_rest.png", dpi=150, bbox_inches="tight")
print(d[["size", "nb", "T", "T_stamp", "comp", "table", "lock", "omp_rest", "rest", "waitK", "waitU", "waitB"]].round(1).to_string(index=False))
