"""fig_overview.png：(a) 6 条件の Time の分布、(b) 計時区間の内訳（①②③の中央値。固定あり・温めないは速い回・遅い回に分ける）"""
import csv
import random
import matplotlib.pyplot as plt
from common import ROOT, OUT, KINDS, LABEL, SLOW_MS

rows = list(csv.DictReader(open(OUT / "a_per_process.csv")))
lv = {(r["kind"], r["level"]): r for r in csv.DictReader(open(OUT / "b_levels.csv"))}
cond = {r["kind"]: r for r in csv.DictReader(open(OUT / "b_conditions.csv"))}

fig, (a, b) = plt.subplots(1, 2, figsize=(13, 5.2), gridspec_kw={"width_ratios": [1.15, 1]})
random.seed(0)
for i, k in enumerate(KINDS):
    ys = [float(r["Time_ms"]) for r in rows if r["kind"] == k]
    xs = [i + random.uniform(-0.18, 0.18) for _ in ys]
    a.scatter(xs, ys, s=14, alpha=0.6, color="#3b6ea5" if "nobind" not in k else "#c0504d")
    a.hlines(sorted(ys)[len(ys) // 2], i - 0.3, i + 0.3, color="k", lw=1.5)
a.axhline(SLOW_MS, ls=":", color="gray", lw=1)
a.set_xticks(range(len(KINDS)), [LABEL[k].replace("・", "\n") for k in KINDS], fontsize=9)
a.set_ylabel("計時区間の時間 [ms]")
a.set_ylim(0, None)
a.set_title("(a) Time（各 50 回、横線は中央値）")

bars = [("固定あり\n温めない\n速い回", lv[("none-def", "fast")]), ("固定あり\n温めない\n遅い回", lv[("none-def", "slow")]),
        ("固定あり\n温める", cond["tm-def"]), ("固定なし\n温めない", cond["none-def-nobind"]), ("固定なし\n温める", cond["tm-def-nobind"])]
parts = [("r1", "① スレッドの生成", "#9bbb59"), ("r2", "② 最初の malloc", "#f79646"), ("r3", "③ 分解", "#4f81bd")]
for i, (name, d) in enumerate(bars):
    bottom = 0
    for c, lab, col in parts:
        v = float(d[f"{c}_med"])
        b.bar(i, v, bottom=bottom, color=col, label=lab if i == 0 else None, width=0.6)
        if v > 1.5:
            b.text(i, bottom + v / 2, f"{v:.1f}", ha="center", va="center", fontsize=9)
        bottom += v
b.set_xticks(range(len(bars)), [n for n, _ in bars], fontsize=9)
b.set_ylabel("中央値 [ms]")
b.set_title("(b) 計時区間の内訳")
b.legend(fontsize=9, loc="upper left")
fig.suptitle("不老・弐 p 192・size 1024・nb 192・ib 48（2026-12-07）")
fig.tight_layout()
fig.savefig(ROOT / "fig_overview.png", dpi=150)
print("fig_overview.png")
