"""b：クロックで直した比。p ごとの遅さ（1コアに対する時間の比）を、クロックの低下の分（f_1コア / f）と
それ以外（サイクル数の比）に分ける。

出力：
- data/b_clock.csv：全点（p > 1）。ratio_1core ＝ clock_factor × cyc_ratio_1core と、遅さ（ratio − 1）の対数での
  取り分 clock_share ＝ log(clock_factor) / log(ratio_1core)（ratio_1core ≤ 1.02 の点は空）
- data/b_clock_p32.csv：p = 32、ib = nb/4 の点だけ（RESULT.md の表）
- fig_clock.png：p と、時間の比・サイクル数の比（ib = nb/4、K = 0）
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import OUT, ROOT, KERNELS, NBS, KCOLOR, load_csv, write_csv, setup_fonts, onecore_ghz  # noqa: E402

F1 = onecore_ghz()[0]
T = load_csv(OUT / "a_table.csv")
for r in T:
    for c in ("p", "nb", "ib", "K"):
        r[c] = int(r[c])
    for c in ("t_us", "ratio_1core", "clock_factor_1core", "cyc_ratio_1core", "ghz", "ratio_p1", "cyc_ratio_p1"):
        r[c] = float(r[c])

rows = []
for r in T:
    if r["p"] == 1:
        continue
    ratio = r["ratio_1core"]
    share = math.log(r["clock_factor_1core"]) / math.log(ratio) if ratio > 1.02 else None
    rows.append(dict(kernel=r["kernel"], mode=r["mode"], shim=r["shim"], p=r["p"], nb=r["nb"], ib=r["ib"],
                     ib_kind=r["ib_kind"], K=r["K"], K_kind=r["K_kind"], t_us=r["t_us"], ghz=r["ghz"],
                     ratio_1core=ratio, clock_factor=r["clock_factor_1core"], cyc_ratio_1core=r["cyc_ratio_1core"],
                     clock_share=share if share is not None else "",
                     ratio_p1=r["ratio_p1"], cyc_ratio_p1=r["cyc_ratio_p1"]))
write_csv(OUT / "b_clock.csv", rows)
p32 = [r for r in rows if r["p"] == 32 and r["ib_kind"] == "nb/4"]
write_csv(OUT / "b_clock_p32.csv", p32)
for r in p32:
    if r["K_kind"] == "0":
        print(r["kernel"], r["mode"], r["shim"], r["nb"], f"{r['ratio_1core']:.3f} = {r['clock_factor']:.3f} x {r['cyc_ratio_1core']:.3f}",
              f"share {r['clock_share']}")

# 図
plt = setup_fonts()
fig, axes = plt.subplots(2, 4, figsize=(15, 7.5), sharex=True)
cols = [("indep", "tls"), ("qrstep", "tls"), ("indep", "none"), ("qrstep", "none")]
ls = {64: "-", 96: "--", 128: "-.", 192: ":"}
for j, (mode, shim) in enumerate(cols):
    for i, what in enumerate(["ratio_1core", "cyc_ratio_1core"]):
        ax = axes[i, j]
        for k in KERNELS:
            for nb in NBS:
                pts = sorted([(r["p"], r[what]) for r in T if r["kernel"] == k and r["mode"] == mode
                              and r["shim"] == shim and r["nb"] == nb and r["ib_kind"] == "nb/4" and r["K"] == 0])
                ax.plot([p for p, _ in pts], [v for _, v in pts], ls[nb], marker="o", ms=3, color=KCOLOR[k],
                        label=f"{k} nb {nb}")
        ax.axhline(1, color="#888", lw=0.8)
        ax.set_xticks([1, 8, 16, 32])
        ax.set_yscale("log")
        ax.set_title(f"{mode}・shim {shim}：" + ("時間 ÷ 1コア" if i == 0 else "サイクル数 ÷ 1コア"), fontsize=10)
        if i == 1:
            ax.set_xlabel("p（同時に流すスレッドの数）")
ymax = max(r["ratio_1core"] for r in T if r["ib_kind"] == "nb/4" and r["K"] == 0) * 1.1
for ax in axes.flat:
    ax.set_ylim(0.85, ymax)
    ax.set_yticks([1, 1.25, 1.5, 2, 3, 4])
    ax.get_yaxis().set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:g}"))
h, l = axes[0, 0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=8, fontsize=8, frameon=False)
fig.suptitle(f"EPYC 7543 gomp、kernel-par（ib = nb/4、K = 0、3回の中央値）。サイクル数 ＝ 時間 × ghz_proc、1コアは {F1:.2f} GHz", fontsize=11)
fig.tight_layout(rect=(0, 0.05, 1, 0.96))
fig.savefig(ROOT / "fig_clock.png", dpi=130)
