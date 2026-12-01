"""
f：3本の線の図（ユーザーの依頼、12-01）。fig_fine_nb.png と同じ形。
  1. 実測：過去のタイル QR のベンチマーク（libiomp5、別のビルド。derived/qr_sweep.parquet の epyc_s1_smt-off、p = 32、
     nb 32〜512 の 4 刻み）。scripts/ingest.py の build_optima と同じ集計（(size, nb, ib) ごとに試行の平均 → ib について最大）。
     時間 ＝ flops_dgeqrf(size) / GFlops
  2. 予測（4カーネル）：各 (nb, ib) の4カーネルの1コアの時間を重みにした DAG の模擬（c と同じ）
  3. 予測（DTSMQR だけ）：全カーネルを DTSMQR の1コアの時間（同じ nb・ib）の速さとし、演算量の比で重みを付ける
     （重み ＝ t_DTSMQR × タスクの演算量 /(4·nb³)）
  2・3 の ib は同じ（各 nb で「Σタスク数 × 4カーネルの1コアの時間」が最小の ib。c と同じ選び方）。p = 32、cp、WAR あり、
  nb 32〜256 の 4 刻み。端のタイルは演算量の比で縮める。予測には nb によらない時間は入っていない
出力：data/f_three_lines.csv、fig_three_lines.png
"""
from pathlib import Path
import importlib.util
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parents[1]
AN = HERE.parent
ROOT = AN.parent
spec = importlib.util.spec_from_file_location("dagc", AN / "2026-11-17_dag-parallelism/scripts/common.py")
dagc = importlib.util.module_from_spec(spec); spec.loader.exec_module(dagc)
grid = pd.read_csv(AN / "2026-12-01_kernel-bench-epyc-gomp/data/a_grid.csv")
FULL = {dagc.GEQRT: 4 / 3, dagc.ORMQR: 2.0, dagc.TSQRT: 2.0, dagc.TSMQR: 4.0}
KN = {dagc.GEQRT: "dgeqrt", dagc.ORMQR: "dormqr", dagc.TSQRT: "dtsqrt", dagc.TSMQR: "dtsmqr"}
P, SIZES = 32, (1024, 2048, 4096)

# ---- 実測（libiomp5） ----
q = pd.read_parquet(ROOT / "derived/qr_sweep.parquet").query(
    "config == 'epyc_s1_smt-off' and threads == 32 and size in @SIZES")
avg = q.groupby(["size", "nb", "ib"], observed=True).GFlops.agg(["mean", "count"]).reset_index()
best = avg.loc[avg.groupby(["size", "nb"])["mean"].idxmax()]
best = best.rename(columns={"mean": "GFlops", "count": "trials"})
best["T_meas"] = [dagc.flops_dgeqrf(s) / (g * 1e9) * 1e3 for s, g in zip(best["size"], best.GFlops)]

# ---- 予測 ----
rows = []
for s in SIZES:
    for nb in range(32, 257, 4):
        kind, flops, nbytes, preds = dagc.build_dag(s, nb, war=True)
        frac = {k: (flops[kind == k] / (FULL[k] * nb**3)).sum() for k in KN}
        g = grid[grid.nb == nb].pivot(index="ib", columns="kernel", values="t_rep")
        ib = int(sum(frac[k] * g[KN[k]] for k in KN).idxmin())
        scale = np.empty(len(kind)); w4 = np.empty(len(kind))
        for k in KN:
            m = kind == k
            scale[m] = flops[m] / (FULL[k] * nb**3)
            w4[m] = g.loc[ib, KN[k]] * scale[m]
        wt = g.loc[ib, "dtsmqr"] * flops / (4.0 * nb**3)
        out = dict(size=s, nb=nb, ib=ib)
        for lab, w in (("k4", w4), ("tsmqr", wt)):
            st, fi = dagc.simulate(w, preds, p=P, policy="cp")
            out[f"T_{lab}"] = fi.max() * 1e3
            out[f"comp_{lab}"] = w.sum() / P * 1e3
        rows.append(out)
    print(s, flush=True)
pr = pd.DataFrame(rows)
d = pr.merge(best[["size", "nb", "ib", "GFlops", "trials", "T_meas"]].rename(columns={"ib": "ib_meas"}),
             on=["size", "nb"], how="outer").sort_values(["size", "nb"])
d.to_csv(HERE / "data/f_three_lines.csv", index=False, float_format="%.5g")

# ---- 最速の nb と 5% 以内（各線の中で） ----
summ = []
for s in SIZES:
    ds = d[d["size"] == s]
    for col, lab in (("T_meas", "実測 libiomp5"), ("T_k4", "予測 4カーネル"), ("T_tsmqr", "予測 DTSMQR だけ")):
        x = ds.dropna(subset=[col]); x = x[x.nb <= 256]
        b = x.loc[x[col].idxmin()]
        near = x[x[col] <= b[col] * 1.05].nb
        summ.append(dict(size=s, line=lab, best_nb=int(b.nb), T_min=b[col], nb_lo5=int(near.min()), nb_hi5=int(near.max())))
summ = pd.DataFrame(summ)
summ.to_csv(HERE / "data/f_three_lines_best.csv", index=False, float_format="%.4g")
print(summ.round(2).to_string(index=False))

# ---- 図 ----
plt.rcParams["font.family"] = ["Noto Sans CJK JP", "DejaVu Sans"]
INK, INK2, MUTED, GRID, AXIS, SURF = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7", "#fcfcfb"
LINES = [("T_meas", "実測：タイル QR のベンチマーク（libiomp5・過去のビルド、ib は最速）", INK, "-", "o"),
         ("T_k4", "予測：4カーネルの1コアの時間（libgomp・新しいビルド）", "#2a78d6", "-", None),
         ("T_tsmqr", "予測：DTSMQR の1コアの時間だけ（全カーネルを DTSMQR の速さに）", "#eb6834", "--", None)]
fig, axs = plt.subplots(2, 3, figsize=(15, 8.4), facecolor=SURF)
for j, s in enumerate(SIZES):
    ds = d[(d["size"] == s) & (d.nb <= 256)]
    for row in (0, 1):
        ax = axs[row][j]
        ax.set_facecolor(SURF)
        for k in ("top", "right"):
            ax.spines[k].set_visible(False)
        for k in ("left", "bottom"):
            ax.spines[k].set_color(AXIS)
        ax.tick_params(colors=MUTED, labelsize=8)
        ax.grid(color=GRID, lw=0.6); ax.set_axisbelow(True)
        for col, lab, c, ls, mk in LINES:
            x = ds.dropna(subset=[col])
            y = x[col] if row == 0 else x[col] - x[col].min()
            ax.plot(x.nb, y, color=c, ls=ls, lw=1.5, marker=mk, ms=2.5, label=lab)
        for (col, lab, c, ls, mk), (_, r) in zip(LINES, summ[summ["size"] == s].iterrows()):
            ax.axvline(r.best_nb, color=c, ls=":", lw=1.0)
        if row == 0:
            top = ds[["T_meas", "T_k4", "T_tsmqr"]].min().max() * 2.2
            ax.set_ylim(0, top)
            bs = summ[summ["size"] == s].best_nb.tolist()
            ax.set_title(f"size {s}：最速の nb　実測 {bs[0]}・4カーネル {bs[1]}・DTSMQR だけ {bs[2]}", fontsize=9, color=INK)
        else:
            ax.set_ylim(-0.03 * {1024: 15, 2048: 25, 4096: 120}[s], {1024: 15, 2048: 25, 4096: 120}[s])
            ax.set_xlabel("nb", fontsize=8, color=INK2)
axs[0][0].set_ylabel("時間 [ms]", fontsize=9, color=INK2)
axs[1][0].set_ylabel("各線の最小との差 [ms]", fontsize=9, color=INK2)
h, l = axs[0][0].get_legend_handles_labels()
fig.legend(h, l, loc="upper center", ncol=3, fontsize=8, frameon=False, bbox_to_anchor=(0.5, 0.955))
fig.suptitle("EPYC 7543・p = 32：実測（libiomp5）と、1コアのカーネルの時間を入れた DAG の模擬（cp）。点線は各線の最速の nb。"
             "予測には nb によらない時間が入っていない（下段は差なので打ち消される）", fontsize=9.5, color=INK, y=0.995)
fig.subplots_adjust(top=0.86, hspace=0.28, wspace=0.17)
fig.savefig(HERE / "fig_three_lines.png", dpi=150, bbox_inches="tight")
print("ok")
