"""f. 概要図 fig_overview.png（1枚で全体）。a〜e の data/ の CSV だけを読む。
  左上：GFlops と nb（stamp ＝ OpenBLAS のまま、tls ＝ 共有の表を使わない。3 size）
  右上：size 4096 の perf の5区分（perf・perftls、p × Time に対する %）
  左下：size 4096 の QR の中のカーネル1回の時間 ÷ 1コア（trace・tracetls）
  右下：size 4096 の「QR の終わり（c ≤ 8）」÷「多いところ（c ≥ 28）」の1回の時間（trace・tracetls）
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import *

plt = setup_fonts()
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

F = lambda v: float(v) if v not in (None, "") else float("nan")
A = {(r["kind"], int(r["size"]), int(r["nb"])): r for r in rcsv("a_time.csv")}
B = {(r["kind"], int(r["size"]), int(r["nb"])): r for r in rcsv("b_perf.csv")}
C = {(r["kind"], int(r["size"]), int(r["nb"]), r["kernel"]): r for r in rcsv("c_kernel.csv")}
E = {(r["kind"], int(r["size"]), int(r["nb"]), r["kernel"]): r for r in rcsv("e_kern_hilo.csv")}

fig, ax = plt.subplots(2, 2, figsize=(14, 9.5))
# 左上
a = ax[0, 0]
SC = {1024: "#9a9a94", 2048: "#1baf7a", 4096: "#2a78d6"}
for s in SIZES:
    for kind, ls in (("stamp", "-"), ("tls", "--")):
        a.plot(NBS, [F(A[(kind, s, nb)]["GFlops_med"]) for nb in NBS], ls, marker="o", ms=4, color=SC[s], lw=1.6)
a.set_xticks(NBS)
a.set_xlabel("nb（ib = nb/4）")
a.set_ylabel("GFlops（3回の中央値）")
a.set_title("① QR の速さ：共有の表を使わない（tls）と size 4096・nb 64 で 1.73 倍", fontsize=10)
a.legend(handles=[Line2D([], [], color=SC[s], lw=2, label=f"size {s}") for s in SIZES]
         + [Line2D([], [], color="#555", ls="-", label="stamp（OpenBLAS のまま）"),
            Line2D([], [], color="#555", ls="--", label="tls（共有の表を使わない）")], fontsize=8, frameon=False)
# 右上
a = ax[0, 1]
w = 0.38
for x, nb in enumerate(NBS):
    for j, kind in enumerate(("perf", "perftls")):
        r = B[(kind, 4096, nb)]
        bot = 0
        xx = x + (j - 0.5) * (w + 0.03)
        for g in GORDER:
            v = F(r[g + "_pct"])
            a.bar(xx, v, bottom=bot, width=w, color=GCOLOR[g], edgecolor="white", lw=0.6, hatch=None if kind == "perf" else "///")
            bot += v
a.set_xticks(range(len(NBS)))
a.set_xticklabels([str(n) for n in NBS])
a.set_ylim(0, 128)
a.set_yticks([0, 20, 40, 60, 80, 100])
a.set_xlabel("nb（各 nb の左 perf・右 perftls）")
a.set_ylabel("p × Time に対する %")
a.set_title("② size 4096 の perf の内訳：表の取り合い（橙）は tls で消え、nb 32 では OpenMP（緑）に移る", fontsize=10)
a.legend(handles=[Patch(facecolor=GCOLOR[g], label=GLABEL[g]) for g in GORDER], fontsize=7.5, frameon=False,
         loc="upper center", ncol=3)
# 左下
a = ax[1, 0]
for k in KERNELS:
    for kind, ls, mk in (("trace", "-", "o"), ("tracetls", "--", "s")):
        a.plot(NBS, [F(C[(kind, 4096, nb, k)]["ratio"]) for nb in NBS], ls, marker=mk, ms=4, color=KCOLOR[k], lw=1.5)
a.axhline(1, color="#555", lw=0.8)
a.set_yscale("log")
a.set_yticks([1, 1.5, 2, 3, 5, 10, 20])
a.set_yticklabels(["1", "1.5", "2", "3", "5", "10", "20"])
a.set_xticks(NBS)
a.set_xlabel("nb（ib = nb/4）")
a.set_ylabel("QR の中の1回の時間 ÷ 1コア（縦軸は対数）")
a.set_title("③ size 4096：QR の中のカーネルは1コアより遅い（tls でも 1.3〜2.0 倍）", fontsize=10)
a.legend(handles=[Line2D([], [], color=KCOLOR[k], lw=2, label=k) for k in KERNELS]
         + [Line2D([], [], color="#555", ls="-", marker="o", label="trace（OpenBLAS のまま）"),
            Line2D([], [], color="#555", ls="--", marker="s", label="tracetls（共有の表を使わない）")], fontsize=8, frameon=False, ncol=2)
# 右下
a = ax[1, 1]
for k in KERNELS:
    for kind, ls, mk in (("trace", "-", "o"), ("tracetls", "--", "s")):
        a.plot(NBS, [F(E[(kind, 4096, nb, k)]["loend_over_hi"]) for nb in NBS], ls, marker=mk, ms=4, color=KCOLOR[k], lw=1.5)
a.axhline(1, color="#555", lw=0.8)
a.set_ylim(0, 1.2)
a.set_xticks(NBS)
a.set_xlabel("nb（ib = nb/4。tracetls の nb 32 は c ≥ 28 にならず比べない）")
a.set_ylabel("1回の時間：QR の終わり（c ≤ 8）÷ 多いところ（c ≥ 28）")
a.set_title("④ size 4096：本数が少ないと1回が速い。tls では差が 5〜20% に縮む", fontsize=10)
fig.suptitle("EPYC 7543 gomp（epyc_s1_smt-off_gomp）、p = 32、ib = nb/4：QR の計測と trace の概要（2026-12-01 計測）", fontsize=12)
fig.tight_layout(rect=(0, 0, 1, 0.96))
fig.savefig(ROOT / "fig_overview.png", dpi=140)
print("saved fig_overview.png")
