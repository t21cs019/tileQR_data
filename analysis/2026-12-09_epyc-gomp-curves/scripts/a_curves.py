"""EPYC 7543：過去の計測（libiomp5）と取り直し（libgomp）の nb-性能曲線を size ごとに並べる。

曲線は load_qr_curves（5 回を (nb, ib) ごとに平均 → 各 nb で ib を最大）。
出力：fig_curves.png、data/a_curves.csv（両方の曲線）、data/a_summary.csv（size ごとの要約）
"""
from pathlib import Path
import matplotlib.pyplot as plt
import pandas as pd
from tileqr_data import style
from tileqr_data.kurzak import load_qr_curves

HERE = Path(__file__).resolve().parents[1]
OLD, NEW = "epyc_s1_smt-off", "epyc_s1_smt-off_gomp"
SIZES = [1024, 2048, 4096, 8192]
LAB = {OLD: "過去（libiomp5）", NEW: "取り直し（libgomp）"}
COL = {OLD: "#8C8C8C", NEW: "#2CA02C"}  # 過去は灰色、取り直しは EPYC 7543 の緑（style の CONFIG_COLORS）

c = load_qr_curves()
c = c[c.config.isin([OLD, NEW]) & c["size"].isin(SIZES)]
c[["config", "size", "nb", "GFlops"]].to_csv(HERE / "data/a_curves.csv", index=False)

rows = []
style.use("slide")
fig, axes = plt.subplots(2, 2, figsize=(13, 8.6))
for ax, s in zip(axes.flat, SIZES):
    info = {}
    for cfg in (OLD, NEW):
        d = c[(c.config == cfg) & (c["size"] == s)].sort_values("nb")
        i = d.GFlops.idxmax(); nb, g = int(d.nb[i]), d.GFlops[i]
        band = d[d.GFlops >= 0.95 * g].nb
        info[cfg] = (nb, g)
        ax.plot(d.nb, d.GFlops, color=COL[cfg], lw=2.2 if cfg == NEW else 1.8,
                ls="-" if cfg == NEW else "--", label=LAB[cfg])
        ax.plot(nb, g, marker="*", ms=16, color=COL[cfg], mec="black", mew=0.6, zorder=5)
        rows.append(dict(size=s, config=cfg, nb_opt=nb, gflops_opt=round(g, 1),
                         nb_5pct_lo=int(band.min()), nb_5pct_hi=int(band.max()), n_nb=len(d)))
    # 共通の nb での比（取り直し ÷ 過去）
    m = c[c["size"] == s].pivot(index="nb", columns="config", values="GFlops").dropna()
    r = m[NEW] / m[OLD]
    rows[-1] |= dict(ratio_median=round(r.median(), 3), ratio_min=round(r.min(), 3),
                     ratio_max=round(r.max(), 3), nb_ratio_min=int(r.idxmin()), nb_ratio_max=int(r.idxmax()))
    (no, go), (nn, gn) = info[OLD], info[NEW]
    ax.set_title(f"size {s}", loc="left", fontweight="bold")
    ax.text(0.98, 0.04,
            f"最適 nb {no} → {nn}\n最高 {go:.0f} → {gn:.0f} GFlops（{(gn / go - 1) * 100:+.1f}%）\n"
            f"同じ nb での比（中央値） ×{r.median():.2f}",
            transform=ax.transAxes, ha="right", va="bottom", fontsize=12,
            bbox=dict(boxstyle="round,pad=0.35", fc="white", ec="#CCCCCC"))
    ax.set_xlim(32, 512); ax.set_ylim(0, None)
    ax.set_xlabel("nb"); ax.set_ylabel("GFlops")
axes.flat[0].legend(loc="upper right", fontsize=12)
fig.suptitle("EPYC 7543（p = 32）：タイル QR の性能曲線、過去の計測と取り直し（各 5 回の平均、各 nb で最適な ib、★ は最適 nb）",
             fontsize=14, x=0.01, ha="left")
fig.tight_layout()
fig.savefig(HERE / "fig_curves.png", dpi=200)
pd.DataFrame(rows).to_csv(HERE / "data/a_summary.csv", index=False)
print(pd.DataFrame(rows).to_string())
