"""p を上限（EPYC 7543 は 32、不老・弐は 192）に絞り、1 プロセスずつ駅の時間を積み上げる（中央値にまとめない）。

条件は startup-split で測ったものだけ：nb 192・ib 48、温めない（kind none-def）。
EPYC 7543：size 1024（30 回）、size 4096（30 回）。不老・弐：size 1024 の固定あり（50 回）、固定なし（50 回）。
棒は T の小さい順に並べた。左：計時区間の全体、右：③を除いて拡大。
出力：fig_runs_pmax.png、data/b_runs_pmax.csv
"""
from pathlib import Path
import matplotlib.pyplot as plt
import pandas as pd
from tileqr_data import style

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parents[1]
ST = [("alloc", "確保", "#7F7F7F"), ("r1", "① スレッドの生成", "#2F6FD0"),
      ("r2", "② 最初の malloc", "#E8692E"), ("r3", "③ 分解（写し・写し戻しを含む）", "#C9D3E3"),
      ("post", "解放", "#8E5BB5")]

e = pd.read_csv(ROOT / "analysis/2026-12-02_startup-split-epyc/data/a_per_process.csv")
e = e[(e.kind == "none-def") & (e.p == 32)].copy()
e["panel"] = e["size"].map(lambda s: f"EPYC 7543・p 32・size {s}")
f = pd.read_csv(ROOT / "analysis/2026-12-07_startup-split-flow/data/a_per_process.csv")
f = f[f.kind.isin(["none-def", "none-def-nobind"])].copy()
f["panel"] = f["bind"].map(lambda b: "不老・弐・p 192・size 1024・" + ("固定あり" if b == "close" else "固定なし"))
d = pd.concat([e, f], ignore_index=True)
d["alloc"] = d.pre - d.r1 - d.r2
panels = ["EPYC 7543・p 32・size 1024", "EPYC 7543・p 32・size 4096",
          "不老・弐・p 192・size 1024・固定あり", "不老・弐・p 192・size 1024・固定なし"]
d[["panel", "T", "alloc", "r1", "r2", "r3", "post"]].round(4).to_csv(HERE / "data/b_runs_pmax.csv", index=False)

style.use("slide")
fig, axes = plt.subplots(4, 2, figsize=(16, 15), gridspec_kw=dict(width_ratios=[1, 1]))
for r, pn in enumerate(panels):
    g = d[d.panel == pn].sort_values("T").reset_index(drop=True)
    for c, keys in enumerate((["alloc", "r1", "r2", "r3", "post"], ["alloc", "r1", "r2", "post"])):
        ax = axes[r, c]; bot = 0
        for k, lab, col in ST:
            if k not in keys: continue
            ax.bar(g.index + 1, g[k], bottom=bot, color=col, width=0.8, linewidth=0, label=lab)
            bot = bot + g[k]
        med = g[keys].median()
        txt = "中央値 " + "・".join(f"{dict((a, b) for a, b, _ in ST)[k].split()[0]} {med[k]:.2f}" for k in keys)
        ax.set_title(f"{pn}（{len(g)} 回）" if c == 0 else "③ を除いて拡大", loc="left", fontsize=13)
        ax.text(0.01, 0.97, txt + " ms", transform=ax.transAxes, va="top", fontsize=10.5, color="#333",
                bbox=dict(fc="white", ec="none", alpha=0.8))
        ax.set_xlim(0.3, len(g) + 0.7); ax.set_ylim(0, bot.max() * 1.22)
        ax.set_ylabel("ms"); ax.grid(axis="x", visible=False)
        if r == 3: ax.set_xlabel("回（T の小さい順）")
        if pn.endswith("固定あり"):
            k = (g["T"] < 24).sum()
            ax.axvline(k + 0.5, color="black", lw=1, ls=":")
            ax.text(k + 0.7, ax.get_ylim()[1] * 0.72, "T ≥ 24 ms（遅い回）→", fontsize=10.5)
h, l = axes[0, 0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=5, fontsize=12, bbox_to_anchor=(0.5, -0.005))
fig.suptitle("p を上限に絞った計時区間の駅の時間：1 回ずつ（nb 192・ib 48、温めない。startup-split の記録）", x=0.01, ha="left", fontsize=15)
fig.text(0.01, -0.03, "確保 ＝ 計時の始め〜③の入り − ① − ②（0.03〜0.05 ms で見えない）。解放 ＝ ③の出〜計時の終わり（作業領域と A の解放）。"
         "縦軸は図ごとに違う。測ったのは nb 192 だけで、ほかの nb・size（EPYC の 2048・8192、不老・弐の 1024 以外）は測っていない。",
         fontsize=10, color="#555", va="top", wrap=True)
fig.tight_layout(rect=(0, 0.03, 1, 1))
fig.savefig(HERE / "fig_runs_pmax.png", dpi=170, bbox_inches="tight")
print(d.groupby("panel").size())
