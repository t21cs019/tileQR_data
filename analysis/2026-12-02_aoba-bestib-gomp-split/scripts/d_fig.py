"""d：概要図 fig_overview.png（新しい計算はせず、b・c の CSV を並べるだけ）。
 (a)(b) size 4096・2048：libgomp の中の内訳（p × Time に対する %、round 1）。ib = nb/4 と最適な ib、perf（表あり）と perftls（差し替え）
 (c) 最適な ib ÷ ib = nb/4 の Time の比（stamp・tls、3 回の中央値）
 (d) 確保と解放が p × Time に占める割合（perf、3 回の中央値）：ib = nb/4 と最適な ib
"""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

D = Path(__file__).resolve().parent.parent
plt.rcParams["font.family"] = "Noto Sans CJK JP"
plt.rcParams["axes.unicode_minus"] = False
b = pd.read_csv(D / "data/b_gomp_split.csv")
c = pd.read_csv(D / "data/c_compare.csv")

cats = [("lock_pct", "ロックの待ち（gomp_mutex_lock_slow）", "#c0392b"),
        ("team_barrier_pct", "タスクを待つバリア（gomp_team_barrier_wait_end ほか）", "#2e6fb7"),
        ("barrier_pct", "バリア（gomp_barrier_wait_end ほか）", "#8fb8e0"),
        ("rest", "その他（タスクの管理・GOMP_task・割り当てなし）", "#b0b0b0")]
b["rest"] = b["tasks_pct"] + b["gomp_task_pct"] + b["other_named_pct"] + b["unassigned_pct"]
nbs = [32, 64, 96, 128, 192]
groups = [("nb4", "perf", "ib = nb/4\n表あり"), ("nb4", "perftls", "ib = nb/4\n差し替え"),
          ("bestib", "perf", "最適な ib\n表あり"), ("bestib", "perftls", "最適な ib\n差し替え")]

fig = plt.figure(figsize=(15, 11), layout="constrained")
gs = fig.add_gridspec(2, 2, height_ratios=[1.15, 1])
for k, size in enumerate((4096, 2048)):
    ax = fig.add_subplot(gs[0, k])
    x, xt = 0, []
    for gi, (run, kind, gname) in enumerate(groups):
        x0 = x
        for nb in nbs:
            r = b[(b.run == run) & (b.kind == kind) & (b["size"] == size) & (b.nb == nb)].iloc[0]
            bottom = 0
            for col, name, colr in cats:
                v = float(r[col])
                ax.bar(x, v, 0.8, bottom=bottom, color=colr, edgecolor="white", linewidth=1,
                       label=name if (gi == 0 and nb == 32) else None)
                bottom += v
            xt.append((x, str(nb)))
            x += 1
        ax.text((x0 + x - 1) / 2, 101, gname, ha="center", va="bottom", fontsize=8.5)
        x += 0.7
    ax.set_xticks([p for p, _ in xt]); ax.set_xticklabels([l for _, l in xt], fontsize=8)
    ax.set(ylim=(0, 115), ylabel="p × Time に占める割合 [%]", xlabel="nb",
           title=f"({'ab'[k]}) size {size}：libgomp の中の内訳（round 1）")
    ax.grid(axis="y", alpha=0.3)
    if k == 0:
        h, l = ax.get_legend_handles_labels()

ax = fig.add_subplot(gs[1, 0])
mk = {4096: "o", 2048: "s", 1024: "^"}
col = {4096: "#1b3a5c", 2048: "#2e6fb7", 1024: "#8fb8e0"}
for size in (4096, 2048, 1024):
    r = c[c["size"] == size].sort_values("nb")
    ax.plot(r.nb, r.T_stamp_ratio, marker=mk[size], color=col[size], lw=2, ms=8, label=f"size {size} 表あり（stamp）")
    ax.plot(r.nb, r.T_tls_ratio, marker=mk[size], color=col[size], lw=1.5, ls=":", ms=8, mfc="white", label=f"size {size} 差し替え（tls）")
    for _, rr in r[r.same_ib].iterrows():
        ax.annotate("ib 同じ", (rr.nb, rr.T_stamp_ratio), textcoords="offset points", xytext=(4, 6), fontsize=7, color="#555")
ax.axhline(1, color="#555", lw=1)
ax.set(xticks=nbs, xlabel="nb", ylabel="Time の比（最適な ib ÷ ib = nb/4）",
       title="(c) Time の比（最適な ib ÷ ib = nb/4）：表ありの小さい nb で 0.74〜0.82")
ax.grid(alpha=0.3); ax.legend(fontsize=7.5, ncol=2)

ax = fig.add_subplot(gs[1, 1])
w = 0.13
for i, size in enumerate((4096, 2048, 1024)):
    r = c[c["size"] == size].sort_values("nb")
    xs = [nbs.index(n) for n in r.nb]
    ax.bar([v + (2 * i - 2.5) * w for v in xs], r.perf_alloc_pct_nb4, w, color=col[size], edgecolor="white", label=f"size {size} ib = nb/4")
    ax.bar([v + (2 * i - 1.5) * w for v in xs], r.perf_alloc_pct_best, w, color=col[size], edgecolor=col[size], hatch="///", fill=False,
           label=f"size {size} 最適な ib")
ax.set_xticks(range(len(nbs))); ax.set_xticklabels([str(n) for n in nbs])
ax.set(xlabel="nb", ylabel="確保と解放が p × Time に占める割合 [%]（perf）",
       title="(d) 確保と解放（共有の表）：最適な ib では nb 32・64 で大きく減る")
ax.grid(axis="y", alpha=0.3); ax.legend(fontsize=7.5, ncol=3)

fig.suptitle("AOBA（EPYC 7702、p = 64、1ソケット、libgomp）：libgomp の中の内訳と、最適な ib で取り直した回（12-01）", fontsize=12)

fig.legend(h, l, loc="outside lower center", ncol=4, fontsize=8.5)
fig.savefig(D / "fig_overview.png", dpi=110)
