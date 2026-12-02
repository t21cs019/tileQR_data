"""l：分解モデルの最初の一歩を、スライド用に 2 枚の図にする（2026-12-02）。

入力：data/c_existing_terms.csv（c_existing_terms.py の出力。§e の 15 点：EPYC 7543・p = 32・libgomp・過去の最適な ib）
出力：
  fig_first_step_method.png：何をしたか。1 点（size 2048・nb 192。3 つの区分が同じくらいの大きさの点）で、実測の p × Time を「計算（perf）＋ DAG の待ち ＋ 残り」に分け、
                             今のモデルの要素だけ（計算 ＝ β から、待ち ＝ DAG の模擬）の予測と並べる。壁の時間 [ms] ＝ CPU 秒 ÷ p
  fig_first_step_result.png：結果。15 点の p × Time に対する割合（計算・DAG の待ち・残り）と、今のモデルの要素だけの予測 ÷ 実測（◆）。
                             棒の上は残り（壁の時間 [ms]）
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

plt.rcParams["font.family"] = ["Noto Sans CJK JP", "DejaVu Sans"]
ROOT = Path(__file__).resolve().parents[1]
P = 32
C_COMP, C_WAIT, C_REST, C_BETA, C_BWAIT = "#2a78d6", "#1baf7a", "#b5b5b0", "#9cc3ef", "#a8e0c9"

d = pd.read_csv(ROOT / "data/c_existing_terms.csv")
assert len(d) == 15
for c in ("C_meas", "I_gamma", "R", "C_beta", "I_beta", "pT"):
    d[c + "_ms"] = d[c] / P * 1000

# ---- 何をしたか（1 点）
r = d[(d["size"] == 2048) & (d.nb == 192)].iloc[0]
fig, ax = plt.subplots(figsize=(14, 5.2), facecolor="white")
segs_m = [("計算", r.C_meas_ms, C_COMP, "perf で測った\n（OpenBLAS ＋ core_blas）"),
          ("DAG の待ち", r.I_gamma_ms, C_WAIT, "測っていない：模擬の空き\n× γ（計算の実測 ÷ β の計算）"),
          ("残り", r.R_ms, C_REST, "実測 − 計算 − 待ち")]
segs_b = [("計算（β から）", r.C_beta_ms, C_BETA, "演算量 ÷ (A·E_カーネル)"),
          ("DAG の待ち", r.I_beta_ms, C_BWAIT, "DAG の模擬の空き")]
for y, segs in ((1, segs_m), (0, segs_b)):
    x = 0
    for name, v, col, how in segs:
        ax.barh(y, v, left=x, color=col, edgecolor="white", height=0.55)
        if v > r.pT_ms * 0.06:
            ax.text(x + v / 2, y, f"{name}\n{v:.0f} ms", ha="center", va="center", fontsize=12,
                    color="white" if col in (C_COMP, C_WAIT) else "#262626")
        if how:
            ax.text(x + v / 2, y + 0.36 if y == 1 else y - 0.36, how, ha="center", va="bottom" if y == 1 else "top",
                    fontsize=10.5, color="#444")
        x += v
    ax.text(x + r.pT_ms * 0.015, y, f"{x:.0f} ms", va="center", fontsize=12, fontweight="bold")
ax.set_yticks([0, 1])
ax.set_yticklabels(["予測：QR 全体の時間\n（今のモデルの要素だけ）", "実測：QR 全体の時間\n（Time）を 3 つに分けた"], fontsize=12)
ax.set_xlabel("壁の時間 [ms]（p × Time を p で割った値）")
ax.set_xlim(0, r.pT_ms * 1.12)
ax.set_ylim(-0.75, 1.75)
for sp in ("top", "right"):
    ax.spines[sp].set_visible(False)
ax.set_title("例：EPYC 7543・p = 32・libgomp、size 2048・nb 192（11-24 の計測、過去の最適な ib）", loc="left", fontsize=13)
fig.tight_layout()
fig.savefig(ROOT / "fig_first_step_method.png", dpi=130, facecolor="white")

# ---- 結果（15 点）
fig, axes = plt.subplots(1, 3, figsize=(16, 6.0), sharey=True, facecolor="white")
for ax, s in zip(axes, (1024, 2048, 4096)):
    g = d[d["size"] == s].sort_values("nb").reset_index(drop=True)
    x = range(len(g))
    ax.bar(x, g.share_C * 100, color=C_COMP, width=0.7, label="計算（perf）")
    ax.bar(x, g.share_I * 100, bottom=g.share_C * 100, color=C_WAIT, width=0.7, label="DAG の待ち")
    ax.bar(x, g.share_R * 100, bottom=(g.share_C + g.share_I) * 100, color=C_REST, width=0.7, label="残り")
    ax.plot(x, g.ratio_T_dag_beta * 100, "D", color="#262626", ms=8, label="今のモデルの要素だけの予測 ÷ 実測")
    for i, row in g.iterrows():
        ax.text(i, 101.5, f"{row.R_ms:.0f} ms", ha="center", va="bottom", fontsize=10)
    ax.set_xticks(list(x))
    ax.set_xticklabels([str(n) for n in g.nb])
    ax.set_xlabel("nb")
    ax.set_title(f"size {s}", fontsize=13)
    ax.set_ylim(0, 110)
    ax.grid(True, axis="y", color="#e6e5e1", lw=0.7)
    ax.set_axisbelow(True)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
axes[0].set_ylabel("p × Time に対する割合 [%]")
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=4, frameon=False, fontsize=11)
# 上 14% はスライドで赤字を重ねるために空けておく（題は付けない。条件はスライドのノートに書く）
fig.tight_layout(rect=(0, 0.08, 1, 0.86))
fig.savefig(ROOT / "fig_first_step_result.png", dpi=130, facecolor="white")
print(r[["C_meas_ms", "I_gamma_ms", "R_ms", "C_beta_ms", "I_beta_ms", "pT_ms"]].round(1).to_dict())
