"""
i：図を2つ（ユーザーの依頼、11-30）。入力は h の data/h_dag_vs_meas_beta.csv（g・h と同じ 12 点、EPYC 7543・p = 32・libgomp）。
  fig_four_models.png      nb ごとに 実測・K・U・β の4本の棒（g・h と同じ形）
  fig_comp_wait_split.png  計算（青）と DAG の待ち（緑）だけを取り出して、4つで比べる
                           上段：計算。実測・K・U は perf の量（同じ値）、β は 演算量 /(A·E(nb))
                           下段：待ち。実測は libgomp のバリア＋CPU の外（DAG で説明できる分と超える分の合計）、
                                 K・U・β は DAG の模擬の空き（p·T − 計算）÷ p
すべて壁の時間に直した値（CPU 秒 ÷ 32）[ms]。K・U の取る順は fifo、β は cp（HTML と同じ）。DAG は WAR あり（30N − 28）
"""
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.lines import Line2D

HERE = Path(__file__).resolve().parents[1]
plt.rcParams["font.family"] = ["Noto Sans CJK JP", "DejaVu Sans"]
INK, INK2, MUTED, GRID, AXIS, SURF = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7", "#fcfcfb"
BLUE, ORANGE, AQUA, YELLOW, GRAY = "#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#b5b3ab"

d = pd.read_csv(HERE / "data/h_dag_vs_meas_beta.csv")
d["waitK"] = d["TK"] - d["comp"]
d["waitU"] = d["TU"] - d["comp"]
d["waitM"] = d["dagw"] + d["xw"]
sizes, nbs = (1024, 2048, 4096), (64, 96, 128, 192)
MODELS = [("実測", None), ("K", "///"), ("U", "\\\\\\"), ("β", "...")]
W, OFF = 0.21, (-0.33, -0.11, 0.11, 0.33)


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
    ax.set_xticks([i + o for i in range(len(nbs)) for o in OFF], [m for _ in nbs for m, _ in MODELS], fontsize=6.5)
    for i, nb in enumerate(nbs):
        ax.text(i, -0.12, f"nb {nb}", transform=ax.get_xaxis_transform(), ha="center", fontsize=8, color=INK)


def bar(ax, x, h, bottom, color, hatch, alpha=1.0):
    ax.bar(x, h, bottom=bottom, width=W, color=color, alpha=alpha, edgecolor=SURF, linewidth=1.0, hatch=hatch)


# ---- 1. 4本の棒 ----
CAT = [("comp", BLUE), ("dagw", AQUA), ("xw", YELLOW), ("lt", ORANGE), ("rest", GRAY)]
fig, axs = plt.subplots(1, 3, figsize=(15, 6.2), facecolor=SURF)
for ax, s in zip(axs, sizes):
    style(ax)
    ds = d[d["size"] == s].set_index("nb")
    for i, nb in enumerate(nbs):
        r = ds.loc[nb]
        x = [i + o for o in OFF]
        b = 0
        for k, c in CAT:
            bar(ax, x[0], r[k], b, c, None)
            b += r[k]
        for xx, (m, h), comp, wait, T in ((x[1], MODELS[1], r.comp, r.waitK, r.TK), (x[2], MODELS[2], r.comp, r.waitU, r.TU),
                                          (x[3], MODELS[3], r.compB, r.waitB, r.TB)):
            a = 0.5 if m == "β" else 1.0
            bar(ax, xx, comp, 0, BLUE, None, a)
            bar(ax, xx, wait, comp, AQUA, h, a)
            ax.text(xx, T, f"{T:.0f}", ha="center", va="bottom", fontsize=6.5, color=INK2)
        ax.text(x[0], r["T"], f"{r['T']:.0f}", ha="center", va="bottom", fontsize=6.5, color=INK, fontweight="bold")
    xlabels(ax)
    ax.set_ylim(0, ds["T"].max() * 1.12)
    ax.set_title(f"size {s}", fontsize=10, color=INK)
axs[0].set_ylabel("壁の時間に直した内訳 [ms]", fontsize=9, color=INK2)
leg = [Patch(color=BLUE, label="計算（実測・K・U は perf）"), Patch(color=BLUE, alpha=0.5, label="計算（β：演算量 /(A·E)）"),
       Patch(color=AQUA, label="待ち：DAG が予測した分（実測は K の分まで）"),
       Patch(facecolor=AQUA, hatch="///", edgecolor=SURF, label="待ち（K の模擬）"),
       Patch(facecolor=AQUA, hatch="\\\\\\", edgecolor=SURF, label="待ち（U の模擬）"),
       Patch(facecolor=AQUA, alpha=0.5, hatch="...", edgecolor=SURF, label="待ち（β の模擬）"),
       Patch(color=YELLOW, label="待ち：DAG を超える分（バリア・CPU の外）"), Patch(color=ORANGE, label="ロック・共有の表"),
       Patch(color=GRAY, label="その他（タイル形式への変換など）")]
fig.legend(handles=leg, loc="upper center", bbox_to_anchor=(0.5, 0.95), ncol=5, fontsize=7.5, frameon=False)
fig.suptitle("EPYC 7543・p = 32・libgomp：実測・K（カーネルごとの速さ）・U（同じ速さ、計算は perf）・β（perf を使わない）。棒の上は Time [ms]",
             fontsize=10, color=INK, y=0.995)
fig.subplots_adjust(top=0.80, bottom=0.12, wspace=0.15)
fig.savefig(HERE / "fig_four_models.png", dpi=150, bbox_inches="tight")
plt.close(fig)

# ---- 2. 計算と待ちだけ ----
fig, axs = plt.subplots(2, 3, figsize=(15, 8.0), facecolor=SURF)
for j, s in enumerate(sizes):
    ds = d[d["size"] == s].set_index("nb")
    for row, (key, col) in enumerate((("comp", BLUE), ("wait", AQUA))):
        ax = axs[row][j]
        style(ax)
        top = 0
        for i, nb in enumerate(nbs):
            r = ds.loc[nb]
            if key == "comp":
                vals = [r.comp, r.comp, r.comp, r.compB]
            else:
                vals = [r.waitM, r.waitK, r.waitU, r.waitB]
            for k, ((m, h), v) in enumerate(zip(MODELS, vals)):
                a = 0.5 if m == "β" else 1.0
                bar(ax, i + OFF[k], v, 0, col, h, a)
                if k == 0 and key == "wait":
                    bar(ax, i + OFF[k], r.xw, r.dagw, YELLOW, None)
                lab = f"{v:.1f}" if k == 0 else f"×{v / vals[0]:.2f}" if vals[0] > 0 else ""
                ax.text(i + OFF[k], v, lab, ha="center", va="bottom", fontsize=6, color=INK if k == 0 else INK2,
                        rotation=90 if k else 0)
            top = max(top, max(vals))
        ax.set_ylim(0, top * 1.28)
        xlabels(ax)
        if row == 0:
            ax.set_title(f"size {s}", fontsize=10, color=INK)
    axs[0][0].set_ylabel("計算 [ms]", fontsize=9, color=INK2)
    axs[1][0].set_ylabel("待ち [ms]", fontsize=9, color=INK2)
leg = [Patch(color=BLUE, label="計算（実測・K・U はすべて perf の量）"), Patch(color=BLUE, alpha=0.5, label="計算（β：演算量 /(A·E)）"),
       Patch(color=AQUA, label="実測の待ちのうち K の模擬の分"), Patch(color=YELLOW, label="実測の待ちのうち DAG を超える分"),
       Patch(facecolor=AQUA, hatch="///", edgecolor=SURF, label="K の待ち"), Patch(facecolor=AQUA, hatch="\\\\\\", edgecolor=SURF, label="U の待ち"),
       Patch(facecolor=AQUA, alpha=0.5, hatch="...", edgecolor=SURF, label="β の待ち")]
fig.legend(handles=leg, loc="upper center", bbox_to_anchor=(0.5, 0.955), ncol=4, fontsize=7.5, frameon=False)
fig.suptitle("計算と待ちだけを取り出す（壁の時間に直した値）。実測の棒の上は値 [ms]、ほかの棒の上は 実測に対する比",
             fontsize=10, color=INK, y=0.995)
fig.subplots_adjust(top=0.86, bottom=0.08, hspace=0.42, wspace=0.15)
fig.savefig(HERE / "fig_comp_wait_split.png", dpi=150, bbox_inches="tight")
out = d[["size", "nb", "T", "comp", "compB", "waitM", "dagw", "xw", "waitK", "waitU", "waitB"]].copy()
out["gamma"] = out["comp"] / out["compB"]
out.round(2).to_csv(HERE / "data/i_comp_wait.csv", index=False)
print(out.round(2).to_string(index=False))
