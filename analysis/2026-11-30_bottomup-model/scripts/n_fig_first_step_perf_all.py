"""n：p.17 用。15 点すべてで、測った値（perf の 5 区分 [ms]）と今のモデルの要素だけの予測（◆）を並べる（2026-12-02）。

実測：analysis/2026-12-02_qr-gomp-bestib-epyc/data/b_perf.csv（kind = perf。EPYC 7543・p = 32・gomp・最適な ib、
      size 1024〜4096 × nb 32〜192、3 回の中央値）。各区分 [ms] ＝ p × Time に対する割合 × Time（perf を付けた実行）。p.8・p.16 と同じ
予測：QR 全体の時間 ＝ DAG の模擬の時間（β から出した重み）。data/c_existing_terms.csv の T_dag_beta（A = 60.09・β = 184.3）を
      gomp の DTSMQR の A = 55.98・β = 153.7 に置き直した（u の比を掛けるだけ）。予測の値は棒には入れない
出力：fig_first_step_perf_all.png、data/n_first_step_perf_all.csv
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

plt.rcParams["font.family"] = ["Noto Sans CJK JP", "DejaVu Sans"]
ROOT = Path(__file__).resolve().parents[1]
A0, B0, A1, B1 = 60.09, 184.3, 55.98, 153.7
CATS = [("compute", "計算", "#2a78d6"), ("alloc", "確保と解放（OpenBLAS の共有の表）", "#eb6834"),
        ("omp", "OpenMP（libgomp）", "#1baf7a"), ("other", "その他", "#9a9a96"), ("offcpu", "CPU 外", "#d6d5d0")]

m = pd.read_csv(ROOT.parent / "2026-12-02_qr-gomp-bestib-epyc/data/b_perf.csv")
m = m[m.kind == "perf"][["size", "nb", "T_med"] + [c + "_pct" for c, _, _ in CATS]].copy()
m["T_ms"] = m.T_med * 1000
for c, _, _ in CATS:
    m[c + "_ms"] = m[c + "_pct"] / 100 * m.T_ms
d = pd.read_csv(ROOT / "data/c_existing_terms.csv")[["size", "nb", "T_dag_beta", "C_beta"]]
d["k"] = (A0 * d.nb / (d.nb + B0)) / (A1 * d.nb / (d.nb + B1))
d["pred_ms"] = d.T_dag_beta * 1000 * d.k
x = m.merge(d[["size", "nb", "pred_ms"]], on=["size", "nb"])
assert len(x) == 15
x["pred_over_meas"] = x.pred_ms / x.T_ms
x.to_csv(ROOT / "data/n_first_step_perf_all.csv", index=False)

fig, axes = plt.subplots(1, 3, figsize=(16, 6.2), facecolor="white")
for ax, s in zip(axes, (1024, 2048, 4096)):
    g = x[x["size"] == s].sort_values("nb").reset_index(drop=True)
    pos = range(len(g))
    bottom = [0.0] * len(g)
    for c, lab, col in CATS:
        ax.bar(pos, g[c + "_ms"], bottom=bottom, color=col, width=0.7, label=lab, edgecolor="white", lw=0.5)
        bottom = [b + v for b, v in zip(bottom, g[c + "_ms"])]
    ax.plot(pos, g.pred_ms, "D", color="#262626", ms=9, label="予測：今のモデルの要素だけの QR 全体の時間")
    top = g.T_ms.max()
    for i, r in g.iterrows():
        ax.text(i, r.T_ms + top * 0.015, f"{r.T_ms:.0f} ms\n（×{r.pred_over_meas:.2f}）", ha="center", va="bottom", fontsize=9.5)
    ax.set_ylim(0, top * 1.18)
    ax.set_xticks(list(pos))
    ax.set_xticklabels([str(n) for n in g.nb])
    ax.set_xlabel("nb（最適な ib）")
    ax.set_title(f"size {s}", fontsize=13)
    ax.grid(True, axis="y", color="#e6e5e1", lw=0.7)
    ax.set_axisbelow(True)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
axes[0].set_ylabel("実行時間 [ms]（perf の割合 × Time）")
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=3, frameon=False, fontsize=10.5)
# 上 12% はスライドで赤字を重ねるために空けておく。棒の上は実測の Time と（予測 ÷ 実測）
fig.tight_layout(rect=(0, 0.11, 1, 0.88))
fig.savefig(ROOT / "fig_first_step_perf_all.png", dpi=130, facecolor="white")
print(x[["size", "nb", "T_ms", "compute_ms", "omp_ms", "alloc_ms", "pred_ms", "pred_over_meas"]].round(2).to_string(index=False))
