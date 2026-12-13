"""計時区間を「計時区間の地図」の駅（確保・①・②・③・解放）に分け、各駅の時間を機種ごとに積み上げる。

元のデータ（読むだけ）：
  EPYC 7543  analysis/2026-12-02_startup-split-epyc/data/a_per_process.csv（kind none-def：温めない・既定の待ち方、固定なし、各 30 プロセス）
  不老・弐   analysis/2026-12-07_startup-split-flow/data/a_per_process.csv（kind none-def：温めない。固定あり 50・固定なし 50）
駅の時間（ms、rgshim の時刻から）：
  確保 = pre − ① − ②（計時の始め〜③の入りのうち、①②の並列領域の外。タイル形式の A・T の malloc など）
  ① = 1 つ目の並列領域、② = 2 つ目の並列領域、③ = 3 つ目の並列領域（分解。③a〜e と写し戻しを含む）
  解放 = post（③の出〜計時の終わり）
各駅は条件ごとの中央値。棒の上の数字は T（計時区間）の中央値なので、駅の和とは少し違う。
"""
from pathlib import Path
import matplotlib.pyplot as plt
import pandas as pd
from tileqr_data import style

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parents[1]
ST = [("alloc", "確保", "#7F7F7F"), ("r1", "① スレッドの生成", "#2F6FD0"),
      ("r2", "② 最初の malloc", "#E8692E"), ("r3", "③ 分解（③a〜e）", "#C9D3E3"),
      ("post", "解放（③の後〜計時の終わり）", "#8E5BB5")]

e = pd.read_csv(ROOT / "analysis/2026-12-02_startup-split-epyc/data/a_per_process.csv")
e = e[e.kind == "none-def"].copy()
e["cond"] = e.apply(lambda r: f"size {r['size']}\np {r.p}", axis=1)
order_e = ["size 1024\np 8", "size 1024\np 16", "size 1024\np 32", "size 4096\np 32"]

f = pd.read_csv(ROOT / "analysis/2026-12-07_startup-split-flow/data/a_per_process.csv")
f = f[f.kind.isin(["none-def", "none-def-nobind"])].copy()
f["cond"] = f.apply(lambda r: ("固定なし" if r["bind"] == "none" else
                               ("固定あり\n速い回" if r["T"] < 24 else "固定あり\n遅い回")), axis=1)
order_f = ["固定あり\n速い回", "固定あり\n遅い回", "固定なし"]

rows = []
for m, d, order in (("EPYC 7543", e, order_e), ("不老・弐", f, order_f)):
    d = d.copy(); d["alloc"] = d.pre - d.r1 - d.r2
    for c in order:
        g = d[d.cond == c]
        rows.append(dict(machine=m, cond=c.replace("\n", " "), n=len(g), T=g["T"].median(),
                         **{k: g[k].median() for k, _, _ in ST}))
t = pd.DataFrame(rows).round(3)
t.to_csv(HERE / "data/a_station_ms.csv", index=False)
print(t.to_string())

style.use("slide")
fig, axes = plt.subplots(2, 2, figsize=(14, 9.5), gridspec_kw=dict(width_ratios=[4, 3]))
titles = {"EPYC 7543": "EPYC 7543（p ≤ 32、libgomp、固定なし、各 30 回の中央値）",
          "不老・弐": "不老・弐（EPYC 9965、p = 192、libgomp、size 1024、中央値）"}
for col, (m, order) in enumerate((("EPYC 7543", order_e), ("不老・弐", order_f))):
    d = t[t.machine == m].reset_index(drop=True)
    for row, keys in enumerate((["alloc", "r1", "r2", "r3", "post"], ["alloc", "r1", "r2", "post"])):
        ax = axes[row, col]
        x = range(len(d)); bot = [0.0] * len(d)
        for k, lab, colr in ST:
            if k not in keys: continue
            ax.bar(x, d[k], bottom=bot, color=colr, width=0.62, edgecolor="white", linewidth=0.6,
                   label=lab if (row, col) == (0, 0) or k == "r3" else None)
            for i, v in enumerate(d[k]):
                h = ax.get_ylim()
                if row == 1 and v >= 0.06 * max(d[keys].sum(axis=1)):
                    ax.text(i, bot[i] + v / 2, f"{v:.1f}" if v < 10 else f"{v:.0f}", ha="center", va="center",
                            fontsize=11, color="white" if k in ("r1", "r2", "post") else "black")
            bot = [b + v for b, v in zip(bot, d[k])]
        for i in x:
            lab = f"T {d['T'][i]:.1f} ms" if row == 0 else f"{bot[i]:.1f} ms"
            ax.text(i, bot[i] * 1.01, lab, ha="center", va="bottom", fontsize=12)
        ax.set_xticks(list(x), [c for c in order], fontsize=12)
        ax.set_ylim(0, max(bot) * 1.15)
        ax.margins(x=0.08)
        if col == 0:
            ax.set_ylabel("計時区間 [ms]" if row == 0 else "③ を除いた時間 [ms]")
        if row == 0:
            ax.set_title(titles[m], loc="left", fontsize=13)
axes[0, 0].text(0.02, 0.97, "上段：計時区間の全体", transform=axes[0, 0].transAxes, va="top", fontsize=12, color="#555")
axes[1, 0].text(0.02, 0.97, "下段：③ を除いて拡大（確保・①・②・解放）", transform=axes[1, 0].transAxes, va="top", fontsize=12, color="#555")
h, l = [], []
for a in axes.flat:
    for hh, ll in zip(*a.get_legend_handles_labels()):
        if ll not in l: h.append(hh); l.append(ll)
fig.legend(h, l, loc="lower center", ncol=5, fontsize=12, bbox_to_anchor=(0.5, -0.01))
fig.suptitle("計時区間の各駅の時間（startup-split：rgshim で並列領域の出入りの時刻を記録、温めない）", x=0.01, ha="left", fontsize=15)
fig.text(0.01, -0.045, "駅は「計時区間の地図」の表記。確保 ＝ 計時の始め〜③の入り − ① − ②（0.03〜0.05 ms で、棒では見えない）。"
         "解放 ＝ ③の出〜計時の終わり（作業領域と A の解放。写し戻しは③の中：PLASMA compute/dgeqrf.c 146〜163 行）。\n"
         "各駅は中央値、上段の T は計時区間の中央値。AOBA は測っていない。"
         "出どころ：analysis/2026-12-02_startup-split-epyc（kind none-def）、2026-12-07_startup-split-flow（kind none-def、速い回・遅い回の境は T = 24 ms）",
         fontsize=10, color="#555", va="top", linespacing=1.6)
fig.tight_layout(rect=(0, 0.04, 1, 1))
fig.savefig(HERE / "fig_station_times.png", dpi=200, bbox_inches="tight")
