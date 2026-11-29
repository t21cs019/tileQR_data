"""図（a_analyze.py の CSV から。EPYC 7543）
  fig_percall.png  alloc＋free の1回あたりの時間と p（size 4096、nb ごと。p > 64 は破線）
  fig_excess.png   余分な時間（実測 − 当てはめなしのモデル）の前後（最大の p。AOBA は p = 64。2つ目の引数で p を選ぶと fig_excess_<機種>_p<p>.png）
  fig_shift.png    時間の内訳の前後（size 4096、nb 32・64・192、p = 8・32。壁の相当）
"""
import sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import *
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams["font.family"] = ["Noto Sans CJK JP", "DejaVu Sans"]
C = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#7a6fd0", "#9a9a94"]
CFG = sys.argv[1] if len(sys.argv) > 1 else "epyc_s1_smt-off"
# 図2の p。既定は最大の p（AOBA は p = 64：ソケット 0 の最大。p = 128 は2ソケットで NUMA が混ざるので別の図。11-29）
PEX = int(sys.argv[2]) if len(sys.argv) > 2 else None
BASE, _, VAR = CFG.partition("@")
NAME = {"epyc_s1_smt-off": "EPYC 7543", "aoba-b_s1_smt-off": "EPYC 7702（AOBA）"}.get(BASE, BASE) + ("（過去の最適な ib）" if VAR == "bestib" else "（ib = nb/4）")
SUF = ("" if BASE == "epyc_s1_smt-off" else "_" + BASE.split("_")[0]) + ("_bestib" if VAR else "")


def rd(name):
    return [r for r in csv.DictReader(open(DATA / name)) if r["config"] == CFG]


def style(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#ddd", linewidth=0.6)
    ax.set_axisbelow(True)


# 1. 1回あたり（p が2つ以上あるときだけ）
b = rd("b_percall.csv")
if len({r["p"] for r in b}) < 2:
    b = []
fig, ax = plt.subplots(figsize=(6.4, 4))
nbs = sorted({int(r["nb"]) for r in b})
for i, nb in enumerate(nbs):
    rs = sorted([r for r in b if int(r["nb"]) == nb and int(r["size"]) == 4096], key=lambda r: int(r["p"]))
    if not rs:
        continue
    x = [int(r["p"]) for r in rs]
    y = [float(r["alloc_us"]) + float(r["free_us"]) for r in rs]
    # p > 64（AOBA の p = 128、2ソケット）は破線・白抜きでつなぐ（11-29）
    k = sum(1 for v in x if v <= 64)
    ax.plot(x[:k], y[:k], marker="o", markersize=6, linewidth=2, color=C[i], label=f"nb {nb}", zorder=3)
    if k < len(x):
        ax.plot(x[k - 1:], y[k - 1:], marker="o", markersize=6, linewidth=1.5, linestyle="--", color=C[i], markerfacecolor="white", zorder=2)
    ax.annotate(f"nb {nb}", (x[-1], y[-1]), xytext=(6, 0), textcoords="offset points", va="center", fontsize=8, color="#333")
tls = sorted([r for r in b if int(r["nb"]) == 32 and int(r["size"]) == 4096], key=lambda r: int(r["p"]))
ax.set_yscale("log")
ax.set_xticks(sorted({int(r["p"]) for r in b}))
ax.set_xlabel("p（スレッド数）")
ax.set_ylabel("alloc＋free の1回あたり [µs]（対数）")
ax.set_title((f"{NAME}・size 4096：作業領域の確保と解放の1回あたりの時間\n（obshim pass。破線・白抜きは p = 128：2ソケットで NUMA が混ざる）"
              if any(int(r["p"]) > 64 for r in b) else f"{NAME}・size 4096：作業領域の確保と解放の1回あたりの時間（obshim pass）"), fontsize=9.5)
style(ax)
ax.legend(fontsize=8, frameon=False, loc="upper left")
fig.tight_layout()
if b:
    fig.savefig(ROOT / f"fig_percall{SUF}.png", dpi=150)
plt.close(fig)

# 2. 余分な時間の前後（p = 最大）
h = rd("h_excess.csv")
pmax = PEX or (64 if BASE.startswith("aoba") else max(int(r["p"]) for r in h))
sizes = sorted({int(r["size"]) for r in h if int(r["p"]) == pmax and int(r["size"]) <= 4096})
fig, axes = plt.subplots(1, len(sizes), figsize=(3.4 * len(sizes), 3.8), sharey=True)
axes = list(axes) if len(sizes) > 1 else [axes]
for ax, s_ in zip(axes, sizes):
    rs = sorted([r for r in h if int(r["p"]) == pmax and int(r["size"]) == s_], key=lambda r: int(r["nb"]))
    x = range(len(rs))
    y0 = [100 * float(r["perf_ratio_stamp"]) for r in rs]
    y1 = [100 * float(r["perf_ratio_tls"]) for r in rs]
    ax.bar([i - 0.19 for i in x], y0, width=0.36, color=C[7], label="前（OpenBLAS のまま）", edgecolor="white", linewidth=1)
    ax.bar([i + 0.19 for i in x], y1, width=0.36, color=C[0], label="後（共有の表を使わない）", edgecolor="white", linewidth=1)
    ax.axhline(100, color="#555", linewidth=0.8, linestyle="--")
    ax.set_xticks(list(x))
    ax.set_xticklabels([r["nb"] for r in rs], fontsize=8)
    ax.set_xlabel("nb")
    ax.set_title(f"size {s_}", fontsize=9)
    style(ax)
axes[0].set_ylabel(f"モデル／実測 [%]（p = {pmax}）")
axes[0].legend(fontsize=7.5, frameon=False, loc="upper left")
fig.suptitle(f"{NAME}：当てはめなしのモデルに対する実測（100% ＝ モデルどおり）", fontsize=10)
fig.tight_layout()
fig.savefig(ROOT / f"fig_excess{SUF}{'' if PEX is None else f'_p{PEX}'}.png", dpi=150)

# 3. 内訳の前後（perf が無い機種（AOBA の 11-25 の本体）は g_shift.csv に行が無いので作らない）
g = rd("g_shift.csv")
if not g:
    print("g_shift.csv に", CFG, "の行が無い（perf なし）。fig_shift は作らない")
    print("saved figs", SUF or "(epyc)")
    sys.exit(0)
groups = ["計算", "確保と解放", "OpenMP（タスク）", "OpenMP（その他）", "OpenMP（待ち）", "カーネル等", "CPU 外", "その他"]
ps = sorted({int(r["p"]) for r in g})
sel = [(p_, nb) for p_ in sorted({ps[0], ps[-1]}) for nb in (32, 64, 192)]
fig, axes = plt.subplots(1, len(sel), figsize=(max(1.9 * len(sel) + 1.6, 7.5), 4.4))
for ax, (p_, nb) in zip(axes, sel):
    r = next((r for r in g if int(r["p"]) == p_ and int(r["nb"]) == nb and int(r["size"]) == 4096), None)
    if r is None:
        ax.axis("off")
        continue
    for j, (when, lab) in enumerate((("前", "前"), ("後", "後"))):
        bot = 0
        for k, gname in enumerate(groups):
            v = float(r[f"{gname}_{when}_ms"])
            ax.bar(j, v, bottom=bot, width=0.7, color=C[k], edgecolor="white", linewidth=1,
                   label=gname if (ax is axes[0] and j == 0) else None)
            bot += v
        ax.text(j, bot, f"{bot:.0f}", ha="center", va="bottom", fontsize=7.5, color="#333")
    ax.set_xticks([0, 1])
    ax.set_xticklabels(["前", "後"], fontsize=8)
    ax.set_title(f"p={p_}・nb {nb}", fontsize=8.5)
    style(ax)
axes[0].set_ylabel("壁の時間の相当 [ms]（割合 × Time）")
fig.legend(fontsize=7.5, frameon=False, loc="center right")
fig.suptitle(f"{NAME}・size 4096：時間の内訳（perf）\n共有の表をやめると、nb 32 では時間が OpenMP のランタイムに移る", fontsize=9.5)
fig.tight_layout(rect=(0, 0, 0.80 if len(sel) <= 3 else 0.86, 1))
fig.savefig(ROOT / f"fig_shift{SUF}.png", dpi=150)
print("saved figs", SUF or "(epyc)")
