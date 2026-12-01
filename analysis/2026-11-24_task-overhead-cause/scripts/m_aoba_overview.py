"""m：AOBA で測ったことの全体像（12-01、ユーザーの依頼で追加。新しい計算はせず、既存の CSV を並べるだけ）。
入力 data/j_aoba_summary.csv、data/l_compare.csv、data/l_aoba_perf.csv。出力 fig_aoba_overview.png
 (a) size 4096：p を増やすと、確保と解放（blas_memory_alloc/free）が p × Time に占める割合（obshim）
 (b) size 4096：Time（共有の表＝stamp と、差し替え＝tls）。p = 128 は 2ソケット
 (c) size 4096：perf の内訳。EPYC 7543 p=32／AOBA p=64（表あり・差し替え）／不老・弐 p=192"""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

D = Path(__file__).resolve().parent.parent
plt.rcParams["font.family"] = "Noto Sans CJK JP"
plt.rcParams["axes.unicode_minus"] = False
j = pd.read_csv(D / "data/j_aoba_summary.csv")
j = j[j["size"] == 4096]
cmp_ = pd.read_csv(D / "data/l_compare.csv")
lp = pd.read_csv(D / "data/l_aoba_perf.csv")
lp = lp[lp["size"] == 4096]

fig = plt.figure(figsize=(14, 9))
gs = fig.add_gridspec(2, 2, height_ratios=[1, 1.1])
ax1, ax2, ax3 = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1]), fig.add_subplot(gs[1, :])
nbcol = {32: "#d62728", 64: "#ff7f0e", 96: "#2ca02c", 128: "#1f77b4", 192: "#9467bd"}

for nb, c in nbcol.items():
    a = j[(j.config == "aoba-b_s1_smt-off") & (j.nb == nb)].sort_values("p")
    e = j[(j.config == "epyc_s1_smt-off") & (j.nb == nb)].sort_values("p")
    ax1.plot(a.p, a.af_share_pct, "o-", color=c, label=f"AOBA nb {nb}")
    ax1.plot(e.p, e.af_share_pct, "x--", color=c, alpha=0.7, label=f"EPYC 7543 nb {nb}")
    ax2.plot(a.p, a.T_stamp, "o-", color=c, label=f"nb {nb} 共有の表")
    ax2.plot(a.p, a.T_tls, "s:", color=c, mfc="none", label=f"nb {nb} 差し替え")
ax1.axvspan(96, 136, color="gray", alpha=0.12); ax2.axvspan(96, 136, color="gray", alpha=0.12)
ax1.set(xlabel="p（スレッド数。灰色の帯 = p=128、2ソケット）", ylabel="確保と解放が p×Time に占める割合 [%]", xticks=[8, 16, 32, 48, 64, 128],
        title="(a) p を増やすと共有の表の取り合いが増える（11-25）")
ax2.set(xlabel="p（スレッド数。灰色の帯 = p=128、2ソケット）", ylabel="Time [s]（size 4096）", yscale="log", xticks=[8, 16, 32, 48, 64, 128],
        title="(b) 実行時間：表あり（●）と差し替え（□）。p=128 は p=64 より遅い")
ax1.legend(fontsize=7, ncol=2); ax2.legend(fontsize=7, ncol=1, loc="upper left", bbox_to_anchor=(1.01, 1))
for a in (ax1, ax2):
    a.grid(alpha=0.3)

cats = [("alloc_pct", "確保と解放（共有の表）", "#d62728"), ("omp_pct", "OpenMP ランタイム", "#1f77b4"),
        ("compute_pct", "計算（BLAS・カーネル）", "#2ca02c"), ("other_pct", "その他", "#bbbbbb"), ("offcpu_pct", "CPU 外（待ち）", "#555555")]
groups = [("EPYC 7543\np=32 表あり", cmp_[cmp_.config == "epyc_s1_smt-off"]),
          ("AOBA\np=64 表あり", lp[lp.kind == "perf"]),
          ("AOBA\np=64 差し替え", lp[lp.kind == "perftls"]),
          ("不老・弐\np=192 表あり", cmp_[cmp_.config.str.startswith("flow2")])]
nbs = [32, 64, 96, 128, 192]
x, labels, w = 0, [], 0.8
xt = []
for gi, (gname, g) in enumerate(groups):
    g = g[g["size"] == 4096] if "size" in g else g
    for nb in nbs:
        r = g[g.nb == nb]
        if len(r):
            bottom = 0
            for col, name, c in cats:
                v = float(r[col].iloc[0])
                ax3.bar(x, v, w, bottom=bottom, color=c, label=name if (gi == 0 and nb == 32) else None)
                bottom += v
        else:
            ax3.text(x, 3, "データ\nなし", ha="center", fontsize=7, color="gray")
        xt.append((x, f"{nb}"))
        x += 1
    ax3.text(x - 3, 106, gname, ha="center", fontsize=9)
    x += 0.8
ax3.set_xticks([p for p, _ in xt]); ax3.set_xticklabels([l for _, l in xt], fontsize=8)
ax3.set(ylim=(0, 118), ylabel="p × Time に占める割合 [%]", xlabel="nb（size 4096。ib は EPYC・AOBA が nb/4、不老・弐は過去の最適な ib）",
        title="(c) perf の内訳：EPYC と AOBA は「共有の表」、不老・弐は「OpenMP」が大きい。AOBA は差し替えると表の分が消え、OpenMP が残る（12-01）")
ax3.legend(fontsize=8, ncol=5, loc="upper center", bbox_to_anchor=(0.5, -0.13))
fig.suptitle("AOBA（EPYC 7702、libgomp、1ソケット=64コア）で測ったこと：size 4096", fontsize=12)
fig.tight_layout()
fig.savefig(D / "fig_aoba_overview.png", dpi=110)
