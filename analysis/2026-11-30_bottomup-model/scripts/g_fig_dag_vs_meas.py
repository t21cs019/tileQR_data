"""
g：図 fig_dag_vs_meas.png。EPYC 7543・p = 32・libgomp の nb ≥ 64 の 12 点で、
実測の内訳（perf、壁の時間に直した値 ＝ CPU 秒 ÷ p）と、DAG の模擬の予測（f の K：カーネルごとの重み）を並べる。
  実測の棒：計算 C_meas／DAG が予測した待ち（K の待ち。実測の待ちを上限）／DAG を超える待ち（バリア＋CPU の外の残り）
           ／ロック・共有の表／その他（カーネル・libc・plasma など。タイル形式への変換を含む）
  予測の棒：計算（C_meas と同じ）＋ DAG の待ち（p·T_K − C_meas）。黒い横線は U（一様）の予測
下段：実測 − 予測（K・U）の差 [ms] を nb ごとに。nb によらない時間なら横ばいになる
入力：data/c_existing_terms.csv、data/f_dag_kernel_weights.csv
配色は 11-24 の b_fig.py と同じ（dataviz の既定の categorical と灰色）
"""
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parents[1]
P = 32
plt.rcParams["font.family"] = ["Noto Sans CJK JP", "DejaVu Sans"]
INK, INK2, MUTED, GRID, AXIS, SURF = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7", "#fcfcfb"
BLUE, ORANGE, AQUA, YELLOW, GRAY = "#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#b5b3ab"

c = pd.read_csv(HERE / "data/c_existing_terms.csv").query("nb >= 64")
f = pd.read_csv(HERE / "data/f_dag_kernel_weights.csv")
m = c.merge(f[["size", "nb", "T_U", "T_K"]], on=["size", "nb"])
ms = lambda cpu_s: cpu_s / P * 1e3
rows = []
for _, r in m.iterrows():
    idle_K = P * r.T_K - r.C_meas
    dag_wait = min(idle_K, r.wait_meas)
    rows.append(dict(size=int(r["size"]), nb=int(r.nb), T=r.T_meas * 1e3, TK=r.T_K * 1e3, TU=r.T_U * 1e3,
                     comp=ms(r.C_meas), dagw=ms(dag_wait), xw=ms(r.wait_meas - dag_wait),
                     lt=ms(r.lock + r.table), rest=ms(r.rest), predw=ms(idle_K)))
d = pd.DataFrame(rows)
d["gapK"], d["gapU"] = d["T"] - d["TK"], d["T"] - d["TU"]
d.round(2).to_csv(HERE / "data/g_dag_vs_meas.csv", index=False)

CAT = [("comp", "計算（perf）", BLUE), ("dagw", "待ち：DAG が予測した分", AQUA), ("xw", "待ち：DAG を超える分（バリア・CPU の外）", YELLOW),
       ("lt", "ロック・共有の表", ORANGE), ("rest", "その他（タイル形式への変換など）", GRAY)]


def style(ax):
    ax.set_facecolor(SURF)
    for k in ("top", "right"):
        ax.spines[k].set_visible(False)
    for k in ("left", "bottom"):
        ax.spines[k].set_color(AXIS)
    ax.tick_params(colors=MUTED, labelsize=8)
    ax.grid(axis="y", color=GRID, lw=0.6)
    ax.set_axisbelow(True)


sizes, nbs = (1024, 2048, 4096), (64, 96, 128, 192)
fig = plt.figure(figsize=(13, 8.2), facecolor=SURF)
gs = fig.add_gridspec(2, 3, height_ratios=[2.2, 1], hspace=0.45, wspace=0.18, top=0.86)
for j, s in enumerate(sizes):
    ax = fig.add_subplot(gs[0, j])
    style(ax)
    ds = d[d["size"] == s].set_index("nb")
    for i, nb in enumerate(nbs):
        r = ds.loc[nb]
        x0, x1 = i - 0.2, i + 0.2
        b = 0
        for k, lab, col in CAT:
            ax.bar(x0, r[k], bottom=b, width=0.38, color=col, edgecolor=SURF, linewidth=1.2,
                   label=lab if (j, i) == (0, 0) else None)
            b += r[k]
        ax.bar(x1, r.comp, width=0.38, color=BLUE, edgecolor=SURF, linewidth=1.2)
        ax.bar(x1, r.predw, bottom=r.comp, width=0.38, color=AQUA, edgecolor=SURF, linewidth=1.2, hatch="///")
        ax.hlines(r.TU, x1 - 0.19, x1 + 0.19, color=INK, lw=1.4, label="DAG の予測 U（一様）" if (j, i) == (0, 0) else None)
        ax.text(x0, r["T"], f"{r['T']:.0f}", ha="center", va="bottom", fontsize=7, color=INK2)
        ax.text(x1, r.TK, f"{r.TK:.0f}\n({r.TK / r['T']:.0%})", ha="center", va="bottom", fontsize=7, color=INK2)
    ax.set_xticks([i + dx for i in range(len(nbs)) for dx in (-0.2, 0.2)],
                  [t for _ in nbs for t in ("実測", "予測")], fontsize=7)
    for i, nb in enumerate(nbs):
        ax.text(i, -0.11, f"nb {nb}", transform=ax.get_xaxis_transform(), ha="center", fontsize=8, color=INK)
    ax.set_ylim(0, ds["T"].max() * 1.18)
    ax.set_title(f"size {s}", fontsize=10, color=INK)
    if j == 0:
        ax.set_ylabel("壁の時間に直した内訳 [ms]", fontsize=9, color=INK2)
# 予測の斜線の凡例
from matplotlib.patches import Patch
h, l = fig.axes[0].get_legend_handles_labels()
h.insert(2, Patch(facecolor=AQUA, edgecolor=SURF, hatch="///"))
l.insert(2, "予測の棒の待ち（DAG の模擬 K の待ち）")
fig.legend(h, l, loc="upper center", bbox_to_anchor=(0.5, 0.965), ncol=4, fontsize=8, frameon=False)

ax = fig.add_subplot(gs[1, :])
style(ax)
for s, col in zip(sizes, (BLUE, ORANGE, AQUA)):
    ds = d[d["size"] == s]
    ax.plot(ds["nb"], ds["gapK"], color=col, lw=2, marker="o", ms=5, label=f"size {s}：実測 − 予測 K")
    ax.plot(ds["nb"], ds["gapU"], color=col, lw=1.2, ls="--", marker="o", ms=3, alpha=0.7, label=f"size {s}：実測 − 予測 U")
ax.set_xticks(nbs)
ax.set_xlabel("nb", fontsize=9, color=INK2)
ax.set_ylabel("実測 − 予測 [ms]", fontsize=9, color=INK2)
ax.set_ylim(bottom=0)
ax.legend(fontsize=7.5, frameon=False, ncol=3, loc="upper right")
ax.set_title("DAG の模擬で足りない時間（実測 − 予測）。U（破線）は nb ≥ 96 で横ばい、K（実線）は nb が大きいほど少し減る", fontsize=9, color=INK)

fig.suptitle("EPYC 7543・p = 32・libgomp：実測の内訳（左の棒）と DAG の模擬の予測（右の棒）。棒の上は Time [ms]、括弧は予測 ÷ 実測",
             fontsize=10, color=INK, y=0.995)
fig.savefig(HERE / "fig_dag_vs_meas.png", dpi=150, bbox_inches="tight")
print(d.round(1).to_string(index=False))
