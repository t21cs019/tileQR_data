"""概要図 fig_overview.png：
(a) 遅い回の割合と 1 回の時間：不老・弐（report の c2_fraction.csv の nb 帯、写し）と EPYC 7543 gomp（h_epyc_tail_by_nb.csv）
(b) 不老・弐の perf（size 1024、nb 128、r1）：区間の始めの 70 ms の CPU の使い方（f_flow_timeline.csv）
(c) EPYC gomp の trace：極端に伸びたタスクの伸びの分布（d_epyc_stretch_hist.csv）
"""
import csv

import matplotlib
import matplotlib.pyplot as plt

from common import OUT, ROOT

matplotlib.rcParams["font.family"] = "Noto Sans CJK JP"
fig, ax = plt.subplots(1, 3, figsize=(16, 4.6))

# (a)
c2 = list(csv.DictReader(open(ROOT.parent / "2026-11-10_flow2-sweep-check/data/c2_fraction.csv")))
for size, mk in (("1024", "o"), ("2048", "s"), ("4096", "^")):
    g = [r for r in c2 if r["size"] == size and r["by"] == "nb"]
    ax[0].plot([float(r["base_ms"]) for r in g], [float(r["slow_frac"]) for r in g], mk, color="#eb6834",
               label=f"不老・弐 p=192 size {size}")
h = list(csv.DictReader(open(OUT / "h_epyc_tail_by_nb.csv")))
ax[0].plot([float(r["base_med_ms"]) for r in h], [float(r["frac_ex_gt6"]) for r in h], "D-", color="#2a78d6",
           label="EPYC 7543 gomp p=32 size 1024")
ax[0].set_xscale("log")
ax[0].set_xlabel("1 回の時間（速い水準・最短）[ms]")
ax[0].set_ylabel("遅い回（+6 ms 超）の割合")
ax[0].set_ylim(0, 1)
ax[0].set_title("(a) 遅い回の割合\n不老・弐は時間によらず、EPYC は時間とともに増える", fontsize=9)
ax[0].legend(fontsize=7)

# (b)
tl = [r for r in csv.DictReader(open(OUT / "f_flow_timeline.csv")) if r["tag"] == "perf_p192_s1024_nb128_r1"]
t = [int(r["t_ms"]) for r in tl]
ax[1].stackplot(t, [float(r["kernel"]) for r in tl], [float(r["omp"]) for r in tl],
                [float(r["compute"]) + float(r["core_blas"]) for r in tl],
                labels=["カーネル", "libgomp", "計算"], colors=["#9a9a94", "#1baf7a", "#2a78d6"])
ax[1].set_xlabel("計時の開始からの時刻 [ms]")
ax[1].set_ylabel("動いている CPU の数（試料から）")
ax[1].set_title("(b) 不老・弐 perf（size 1024, nb 128, r1）\nスレッドの生成のあと、ほぼ全スレッドが 17 ms カーネルの中（10 回では 10〜17 ms）", fontsize=9)
ax[1].legend(fontsize=7, loc="upper right")

# (c)
hh = list(csv.DictReader(open(OUT / "d_epyc_stretch_hist.csv")))
ax[2].bar(range(1, 41), [int(r["n"]) for r in hh], color="#7a3fb0")
ax[2].set_yscale("log")
ax[2].set_xlabel("タスクの伸び（時間 − 中央値）[ms]、1 ms 刻み")
ax[2].set_ylabel("タスクの数")
ax[2].set_title("(c) EPYC gomp trace：伸びたタスクの伸び\n6〜7 ms・15〜16 ms の山は、1 回の中で同時に止まった組", fontsize=9)
fig.tight_layout()
fig.savefig(ROOT / "fig_overview.png", dpi=130)
print("[write] fig_overview.png")
