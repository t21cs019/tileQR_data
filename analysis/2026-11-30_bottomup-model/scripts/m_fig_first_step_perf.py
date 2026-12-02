"""m：p.16 用。上の棒を p.8（3 機種の実行時間の内訳）と同じ perf の測った値だけにする（2026-12-02）。

実測：EPYC 7543・p = 32・gomp ビルド・size 4096・nb 128（ib 64）の perf の 5 区分 [ms]
      ＝ analysis/2026-12-02_perf-breakdown-3cpu/data/b_breakdown_ms.csv（p.8 の図と同じ値）。予測の値は入れない
予測：今のモデルの要素だけで QR 全体の時間を出す ＝ β から出した計算 ＋ DAG の模擬の待ち
      data/c_existing_terms.csv の 4096・128 の点の C_beta・I_beta（A = 60.09、β = 184.3）を、
      gomp の DTSMQR の A = 55.98・β = 153.7（ib = nb/8、kernel-bench-epyc-gomp）に置き直した（u の比を掛けるだけ。
      DAG の模擬は演算量の重みなので、空きの単位数は A・β によらない）
出力：fig_first_step_perf.png
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

plt.rcParams["font.family"] = ["Noto Sans CJK JP", "DejaVu Sans"]
ROOT = Path(__file__).resolve().parents[1]
P, NB = 32, 128
A0, B0, A1, B1 = 60.09, 184.3, 55.98, 153.7

m = pd.read_csv(ROOT.parent / "2026-12-02_perf-breakdown-3cpu/data/b_breakdown_ms.csv")
m = m[(m.machine == "epyc") & (m.nb == NB)].iloc[0]
d = pd.read_csv(ROOT / "data/c_existing_terms.csv")
r = d[(d["size"] == 4096) & (d.nb == NB)].iloc[0]
k = (A0 * NB / (NB + B0)) / (A1 * NB / (NB + B1))   # u1 / u0
c_pred, w_pred = r.C_beta / P * 1000 * k, r.I_beta / P * 1000 * k

top = [("計算", m.compute_ms, "#2a78d6", True), ("確保と解放", m.alloc_ms, "#eb6834", False),
       ("OpenMP\n（libgomp）", m.omp_ms, "#1baf7a", True), ("その他", m.other_ms, "#9a9a96", True),
       ("CPU 外", m.offcpu_ms, "#d6d5d0", False)]
bot = [("計算（β から）", c_pred, "#9cc3ef", True), ("DAG の待ち", w_pred, "#a8e0c9", False)]
fig, ax = plt.subplots(figsize=(14, 4.8), facecolor="white")
for y, segs in ((1, top), (0, bot)):
    x = 0
    for name, v, col, lab in segs:
        ax.barh(y, v, left=x, color=col, edgecolor="white", height=0.55)
        if lab:
            ax.text(x + v / 2, y, f"{name}\n{v:.0f} ms", ha="center", va="center", fontsize=12,
                    color="white" if col in ("#2a78d6", "#1baf7a") else "#262626")
        x += v
    ax.text(x + 2, y, f"{x:.0f} ms", va="center", fontsize=13, fontweight="bold")
ax.text(c_pred + w_pred / 2, -0.38, f"DAG の待ち {w_pred:.0f} ms", ha="center", va="top", fontsize=11, color="#444")
ax.text(m.compute_ms + m.alloc_ms / 2, 1.36, f"確保と解放 {m.alloc_ms:.0f} ms・CPU 外 {m.offcpu_ms:.0f} ms（右端）",
        ha="left", va="bottom", fontsize=10.5, color="#444")
ax.set_yticks([0, 1])
ax.set_yticklabels(["予測：QR 全体の時間\n（今のモデルの要素だけ）", "実測：QR 全体の時間\n（perf の内訳。p.8 と同じ）"], fontsize=12)
ax.set_xlabel("実行時間 [ms]")
ax.set_xlim(0, m.T_ms * 1.12)
ax.set_ylim(-0.75, 1.75)
for sp in ("top", "right"):
    ax.spines[sp].set_visible(False)
ax.set_title("例：EPYC 7543・p = 32・gomp、size 4096・nb 128（ib 64）", loc="left", fontsize=13)
fig.tight_layout()
fig.savefig(ROOT / "fig_first_step_perf.png", dpi=130, facecolor="white")
print({"meas": round(m.T_ms, 1), **{n.split("\n")[0]: round(v, 1) for n, v, _, _ in top},
       "pred_comp": round(c_pred, 1), "pred_wait": round(w_pred, 1), "ratio": round((c_pred + w_pred) / m.T_ms, 3),
       "comp_meas/pred": round(m.compute_ms / c_pred, 2)})
