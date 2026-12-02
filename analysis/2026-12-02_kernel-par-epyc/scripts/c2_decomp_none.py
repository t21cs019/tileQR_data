"""c2：fig_decomp.png の「共有の表あり（OpenBLAS のまま、shim none）」の段だけを描く（2026-12-02、スライド用）。

1コア → クロック分だけ（3.711 GHz ÷ 32 本同時（独立）のクロック）→ 32 本同時（独立、indep p32 none）→ 32 本同時（QR の形、qrstep p32 none）
と、QR の中の比（qr-gomp-epyc の trace、size 4096）。ib = nb/4、K = 0。値は data/a_table.csv・c_decomp.csv から読むだけ。
出力：fig_decomp_none.png
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import KCOLOR, KERNELS, NBS, OUT, ROOT, load_csv, onecore_ghz, setup_fonts  # noqa: E402

plt = setup_fonts()
F1 = onecore_ghz()[0]
T = {(r["kernel"], r["mode"], int(r["nb"])): r for r in load_csv(OUT / "a_table.csv")
     if r["ib_kind"] == "nb/4" and r["shim"] == "none" and r["p"] == "32" and r["K_kind"] == "0"}
D = {(r["kernel"], int(r["nb"])): r for r in load_csv(OUT / "c_decomp.csv") if r["K"] == "0"}
assert len(T) == 16 and len(D) == 8
stages = ["1コア\n(%.2f GHz)" % F1, "クロック分\nだけ", "32 本同時\n（独立）", "32 本同時\n（QR の形）"]
fig, axes = plt.subplots(2, 4, figsize=(16, 7.6), sharex=True)
for i, k in enumerate(KERNELS):
    for j, nb in enumerate(NBS):
        ax = axes[i, j]
        ind, qs = T[(k, "indep", nb)], T[(k, "qrstep", nb)]
        y = [1, F1 / float(ind["ghz"]), float(ind["ratio_1core"]), float(qs["ratio_1core"])]
        ax.plot(range(4), y, "-o", color=KCOLOR[k], lw=2, ms=6)
        for x, v in enumerate(y):
            ax.text(x, v * 1.04, f"{v:.2f}", ha="center", va="bottom", fontsize=9)
        qr = float(D[(k, nb)]["qr_trace"])
        ax.plot([3.45], [qr], "s", mfc="none", mec="#b0302a", ms=9, mew=1.6)
        ax.text(3.45, qr * 1.04, f"{qr:.2f}", ha="center", va="bottom", fontsize=9, color="#b0302a")
        ax.set_yscale("log")
        ax.set_yticks([1, 1.5, 2, 3, 4])
        ax.set_yticklabels(["1", "1.5", "2", "3", "4"])
        ax.set_ylim(0.9, 5.2)
        ax.set_xlim(-0.3, 3.8)
        ax.set_xticks(range(4))
        ax.set_xticklabels(stages, fontsize=8.5)
        ax.set_title(f"{k.upper()} nb {nb}（ib {nb // 4}）", fontsize=11)
        ax.grid(color="#e6e5e1", lw=0.6)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
    axes[i, 0].set_ylabel("1コアに対する1回の時間の比（対数）")
from matplotlib.lines import Line2D  # noqa: E402
h = [Line2D([], [], color=KCOLOR[k], marker="o", lw=2, label=k.upper()) for k in KERNELS]
h.append(Line2D([], [], color="#b0302a", marker="s", mfc="none", lw=0, ms=9, label="QR の中（trace、size 4096）"))
fig.legend(handles=h, loc="lower center", ncol=3, fontsize=10.5, frameon=False)
# 上 10% はスライドで赤字を重ねるために空けておく
fig.tight_layout(rect=(0, 0.05, 1, 0.9))
fig.savefig(ROOT / "fig_decomp_none.png", dpi=130)
for k in KERNELS:
    for nb in NBS:
        ind, qs = T[(k, "indep", nb)], T[(k, "qrstep", nb)]
        print(k, nb, "clock", round(F1 / float(ind["ghz"]), 3), "indep", ind["ratio_1core"], "cyc", ind["cyc_ratio_1core"],
              "qrstep", qs["ratio_1core"], "cyc", qs["cyc_ratio_1core"], "QR", D[(k, nb)]["qr_trace"])
