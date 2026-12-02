"""h：p.19 用。p.17 と同じ 15 点（EPYC 7543・p = 32・gomp・最適な ib）で、実測（perf の内訳 [ms]）と
2 つの予測（QR 全体の時間）を並べる（2026-12-02）。

予測（どちらも DAG の模擬、cp、p = 32、端のタイルは演算量の比で縮める。a_predict.py と同じ）：
  4 カーネル    ：重み ＝ 各カーネルの1コアの時間（QR と同じ (nb, ib)。kernel-bench-epyc-gomp の a_grid.csv の t_rep）
  DTSMQR だけ   ：重み ＝ DTSMQR の1コアの時間 × そのタスクの演算量 ÷ DTSMQR の演算量（4·nb³）
                  （全カーネルを DTSMQR の速さとみる。model-accuracy-allcpu の分解モデルと同じ考え方）
ib：plasma-bench の campaigns/2026-12-02_qr-gomp/ib_bestib.txt（QR の計測と同じ）
実測：analysis/2026-11-30_bottomup-model/data/n_first_step_perf_all.csv（p.17 と同じ値。同じ gomp ビルド）
出力：data/h_4k_vs_dtsmqr.csv、fig_4k_vs_dtsmqr.png
"""
from pathlib import Path
import importlib.util

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

plt.rcParams["font.family"] = ["Noto Sans CJK JP", "DejaVu Sans"]
HERE = Path(__file__).resolve().parents[1]
AN = HERE.parent
spec = importlib.util.spec_from_file_location("dagc", AN / "2026-11-17_dag-parallelism/scripts/common.py")
dagc = importlib.util.module_from_spec(spec); spec.loader.exec_module(dagc)
P = 32
FULL = {dagc.GEQRT: 4 / 3, dagc.ORMQR: 2.0, dagc.TSQRT: 2.0, dagc.TSMQR: 4.0}
KNAME = {dagc.GEQRT: "dgeqrt", dagc.ORMQR: "dormqr", dagc.TSQRT: "dtsqrt", dagc.TSMQR: "dtsmqr"}
grid = pd.read_csv(AN / "2026-12-01_kernel-bench-epyc-gomp/data/a_grid.csv")
ibs = pd.read_csv(Path.home() / "Workspace/plasma-bench/scripts/hpc/epyc7543/campaigns/2026-12-02_qr-gomp/ib_bestib.txt",
                  sep=r"\s+", comment="#", names=["size", "nb", "ib"])
meas = pd.read_csv(AN / "2026-11-30_bottomup-model/data/n_first_step_perf_all.csv")
CATS = [("compute", "計算", "#2a78d6"), ("alloc", "確保と解放（OpenBLAS の共有の表）", "#eb6834"),
        ("omp", "OpenMP（libgomp）", "#1baf7a"), ("other", "その他", "#9a9a96"), ("offcpu", "CPU 外", "#d6d5d0")]

rows = []
for _, q in ibs.iterrows():
    s, nb, ib = int(q["size"]), int(q.nb), int(q.ib)
    g = grid[(grid.nb == nb) & (grid.ib == ib)].set_index("kernel").t_rep
    tk = {k: float(g[KNAME[k]]) for k in KNAME}
    kind, flops, nbytes, preds = dagc.build_dag(s, nb, war=True)
    w4 = np.empty(len(kind)); w1 = np.empty(len(kind))
    for k in KNAME:
        mk = kind == k
        w4[mk] = tk[k] * flops[mk] / (FULL[k] * nb**3)
        w1[mk] = tk[dagc.TSMQR] * flops[mk] / (FULL[dagc.TSMQR] * nb**3)
    r = dict(size=s, nb=nb, ib=ib)
    for tag, w in (("k4", w4), ("dt", w1)):
        st, fi = dagc.simulate(w, preds, p=P, policy="cp")
        r[f"T_{tag}"] = fi.max() * 1e3
        r[f"comp_{tag}"] = w.sum() / P * 1e3
    rows.append(r)
    print(s, nb, ib, round(r["T_k4"], 2), round(r["T_dt"], 2), flush=True)
d = pd.DataFrame(rows).merge(meas, on=["size", "nb"])
assert len(d) == 15
d["k4_over_meas"] = d.T_k4 / d.T_ms
d["dt_over_meas"] = d.T_dt / d.T_ms
d.to_csv(HERE / "data/h_4k_vs_dtsmqr.csv", index=False, float_format="%.6g")

fig, axes = plt.subplots(1, 3, figsize=(16, 6.2), facecolor="white")
for ax, s in zip(axes, (1024, 2048, 4096)):
    g = d[d["size"] == s].sort_values("nb").reset_index(drop=True)
    pos = np.arange(len(g))
    bottom = np.zeros(len(g))
    for c, lab, col in CATS:
        ax.bar(pos, g[c + "_ms"], bottom=bottom, color=col, width=0.7, label=lab, edgecolor="white", lw=0.5, alpha=0.55)
        bottom += g[c + "_ms"].values
    ax.plot(pos - 0.15, g.T_dt, "o", color="#7a3fb0", ms=10, label="予測：DTSMQR だけ")
    ax.plot(pos + 0.15, g.T_k4, "D", color="#262626", ms=9, label="予測：4 カーネル")
    top = g.T_ms.max()
    for i, r in g.iterrows():
        ax.text(i, r.T_ms + top * 0.015, f"{r.T_ms:.0f} ms", ha="center", va="bottom", fontsize=9.5)
    ax.set_ylim(0, top * 1.12)
    ax.set_xticks(pos)
    ax.set_xticklabels([f"{n}\n(ib {i})" for n, i in zip(g.nb, g.ib)])
    ax.set_xlabel("nb")
    ax.set_title(f"size {s}", fontsize=13)
    ax.grid(True, axis="y", color="#e6e5e1", lw=0.7)
    ax.set_axisbelow(True)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
axes[0].set_ylabel("実行時間 [ms]（棒は実測：perf の割合 × Time）")
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=4, frameon=False, fontsize=10.5)
fig.tight_layout(rect=(0, 0.11, 1, 0.88))
fig.savefig(HERE / "fig_4k_vs_dtsmqr.png", dpi=130, facecolor="white")
print(d[["size", "nb", "ib", "T_ms", "compute_ms", "T_dt", "T_k4", "comp_dt", "comp_k4", "dt_over_meas", "k4_over_meas"]].round(2).to_string(index=False))
