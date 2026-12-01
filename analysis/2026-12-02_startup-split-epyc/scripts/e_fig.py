"""概要図 fig_overview.png：
(a) ①（スレッドの生成）と②（最初の malloc）の中央値（四分位の幅つき）と p。size 1024、待ち方 2 通り。p に比例の線を p = 192 まで延ばす（目安）。
    不老・弐の遅れ 12.7〜15.3 ms の帯を重ねる
(b) 計時区間の始め〜③の入り（pre）：warm none・thr・thrmalloc、p 8・16・32（size 1024、既定の待ち方）
(c) 計時区間の時間 T（p 32、size 1024、既定の待ち方）：none・thr・thrmalloc と rep2 の 1 回目・2 回目
入力：data/a_per_process.csv、data/b_startup.csv
"""
import csv
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import OUT, ROOT  # noqa: E402

rows = list(csv.DictReader(open(OUT / "a_per_process.csv")))
bs = list(csv.DictReader(open(OUT / "b_startup.csv")))
fig, ax = plt.subplots(1, 3, figsize=(16, 4.8))
rng = np.random.default_rng(0)

# (a)
P = [8, 16, 32]
for name, col, lab in (("①生成", "#2a6fbb", "① スレッドの生成"), ("②malloc", "#eb6834", "② 最初の malloc")):
    for wait, mk, ls in (("def", "o", "-"), ("act", "s", "--")):
        g = {int(o["p"]): o for o in bs if o["qty"] == name and o["wait"] == wait and o["size"] == "1024"}
        m = np.array([float(g[p]["med"]) for p in P])
        lo = m - np.array([float(g[p]["q25"]) for p in P])
        hi = np.array([float(g[p]["q75"]) for p in P]) - m
        ax[0].errorbar(np.array(P) * (1.03 if wait == "act" else 1), m, yerr=[lo, hi], fmt=mk, ls=ls, color=col,
                       mfc="white" if wait == "act" else col, capsize=3,
                       label=f"{lab}（{'既定' if wait == 'def' else 'active'}）")
        if wait == "def":
            pp = np.array([32, 192])
            ax[0].plot(pp, m[-1] * pp / 32, ":", color=col, lw=1)
            ax[0].annotate(f"p 比例で {m[-1] * 6:.1f} ms（目安）", (192, m[-1] * 6), fontsize=7, color=col,
                           xytext=(-5, 6), textcoords="offset points", ha="right")
ax[0].axhspan(12.7, 15.3, color="#999999", alpha=0.25, label="不老・弐の遅れ 12.7〜15.3 ms")
ax[0].set_xscale("log", base=2)
ax[0].set_yscale("log")
ax[0].set_xticks([8, 16, 32, 64, 128, 192])
ax[0].set_xticklabels(["8", "16", "32", "64", "128", "192"])
ax[0].set_xlabel("スレッド数 p")
ax[0].set_ylabel("並列領域の長さ [ms]（中央値、四分位）")
ax[0].set_title("(a) ① と ② は p にほぼ比例（EPYC 7543、size 1024）\n点線は p = 192 への外挿（目安）", fontsize=9)
ax[0].legend(fontsize=7, loc="lower right")

# (b)
warms = [("none", "none"), ("thr", "thr"), ("thrmalloc", "thrmalloc")]
for i, p in enumerate(P):
    for j, (w, lab) in enumerate(warms):
        g = [float(r["pre"]) for r in rows if r["kind"] != "rep2" and r["warm"] == w and r["wait"] == "def"
             and r["size"] == "1024" and int(r["p"]) == p]
        x = i * 4 + j
        ax[1].scatter(x + rng.uniform(-0.25, 0.25, len(g)), g, s=8, color=["#2a6fbb", "#eb6834", "#3a9a5b"][j],
                      alpha=0.7, label=lab if i == 0 else None)
        ax[1].plot([x - 0.35, x + 0.35], [np.median(g)] * 2, color="k", lw=1.5)
ax[1].set_yscale("log")
ax[1].set_xticks([1, 5, 9])
ax[1].set_xticklabels(["p 8", "p 16", "p 32"])
ax[1].set_ylabel("区間の始め〜③ の入り [ms]")
ax[1].set_title("(b) warm で ①② を外に出すと、区間の始めの時間は 0.05〜0.08 ms に\n（size 1024、既定の待ち方、各 30 回、横線は中央値）", fontsize=9)
ax[1].legend(fontsize=7, title="warm", title_fontsize=7)

# (c)
grp = [("none", lambda r: r["kind"] == "none-def", "T"), ("thr", lambda r: r["kind"] == "thr-def", "T"),
       ("thrmalloc", lambda r: r["kind"] == "tm-def", "T"), ("rep2\n1 回目", lambda r: r["kind"] == "rep2", "T"),
       ("rep2\n2 回目", lambda r: r["kind"] == "rep2", "k2_T")]
for j, (lab, f, col) in enumerate(grp):
    g = [float(r[col]) for r in rows if f(r) and r["p"] == "32" and r["size"] == "1024"]
    ax[2].scatter(j + rng.uniform(-0.25, 0.25, len(g)), g, s=8, color="#555555" if j < 3 else "#8a4fbf", alpha=0.7)
    ax[2].plot([j - 0.35, j + 0.35], [np.median(g)] * 2, color="k", lw=1.5)
ax[2].set_xticks(range(len(grp)))
ax[2].set_xticklabels([g[0] for g in grp], fontsize=8)
ax[2].set_ylabel("計時区間の時間 [ms]")
ax[2].set_title("(c) p 32、size 1024、既定の待ち方：区間の時間\nrep2 の 2 回目は thrmalloc より約 7 ms 速く、ばらつきも小さい", fontsize=9)
ax[2].set_ylim(0, None)

fig.tight_layout()
fig.savefig(ROOT / "fig_overview.png", dpi=130)
print("saved", ROOT / "fig_overview.png")
