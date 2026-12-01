"""b：カーネルごと・nb ごとに最も速い ib（best ib。代表値 t_rep で決める）と、その時間・GFLOP/s。
あわせて、best ib が格子の上端（ib = nb/2 を 4 に丸めた値）に当たる nb の数、2 番目に速い ib との差、
回ごとに best ib を決めたときの GFLOP/s の幅も出す。
出力 data/b_bestib.csv（縦長）、data/b_bestib_wide.csv（nb × カーネル）、fig_bestib.png"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
import pandas as pd

from common import DATA, KERNELS, OUT, REPS, flops, setup_plot  # noqa: E402

pd.set_option("display.width", 220)
g = pd.read_csv(DATA / "a_grid.csv")

rows = []
for (k, nb), s in g.groupby(["kernel", "nb"]):
    s = s.sort_values("t_rep")
    b, s2 = s.iloc[0], s.iloc[1]
    ib_top = s.ib.max()
    # 回ごとの best ib と GFLOP/s
    per = [(int(s.loc[s[f"med_r{r}"].idxmin(), "ib"]), flops(k, nb) / s[f"med_r{r}"].min() / 1e9) for r in REPS]
    gf_r = [p[1] for p in per]
    rows.append(dict(kernel=k, nb=nb, best_ib=int(b.ib), t_best=b.t_rep, gflops=b.gflops,
                     ib_top=int(ib_top), at_top=bool(b.ib == ib_top),
                     second_ib=int(s2.ib), second_gap=s2.t_rep / b.t_rep - 1,
                     best_ib_reps="/".join(str(p[0]) for p in per),
                     gflops_rep_min=min(gf_r), gflops_rep_max=max(gf_r),
                     rep_range_rel=b.rep_range_rel))
bi = pd.DataFrame(rows)
bi.to_csv(DATA / "b_bestib.csv", index=False, float_format="%.6g")

wide = bi.pivot(index="nb", columns="kernel", values=["best_ib", "t_best", "gflops"])
wide.columns = [f"{k}_{v}" for v, k in wide.columns]
wide = wide[[f"{k}_{v}" for k in KERNELS for v in ["best_ib", "t_best", "gflops"]]]
wide.to_csv(DATA / "b_bestib_wide.csv", float_format="%.6g")

for k in KERNELS:
    s = bi[bi.kernel == k]
    print(f"{k}: best ib が上端の nb {int(s.at_top.sum())}/{len(s)}（nb>=64: {int(s[s.nb >= 64].at_top.sum())}）、"
          f"2番目との差 中央 {100 * s.second_gap.median():.2f}%、GFLOP/s 最大 {s.gflops.max():.2f}（nb {int(s.loc[s.gflops.idxmax(), 'nb'])}）、"
          f"回で best ib が変わる nb {int((s.best_ib_reps.str.split('/').apply(lambda x: len(set(x)) > 1)).sum())}")
sel = bi[bi.nb.isin([32, 64, 96, 128, 160, 192, 256, 320, 384, 448, 512])]
print(sel.pivot(index="nb", columns="kernel", values=["best_ib", "gflops"]).round(2).to_string())

plt = setup_plot()
fig, axs = plt.subplots(1, 2, figsize=(12, 4.6))
col = {"dgeqrt": "#1f77b4", "dtsqrt": "#ff7f0e", "dormqr": "#2ca02c", "dtsmqr": "#d62728"}
for k in KERNELS:
    s = bi[bi.kernel == k]
    axs[0].plot(s.nb, s.gflops, ".-", ms=3, lw=0.8, color=col[k], label=k)
    axs[0].fill_between(s.nb, s.gflops_rep_min, s.gflops_rep_max, color=col[k], alpha=0.25, lw=0)
    axs[1].plot(s.nb, s.best_ib, ".-", ms=3, lw=0.8, color=col[k], label=k)
axs[1].plot(bi.nb.unique(), np.floor(bi.nb.unique() / 2 / 4) * 4, ":", color="gray", lw=1, label="格子の上端（nb/2）")
axs[1].plot(bi.nb.unique(), bi.nb.unique() / 8, "--", color="gray", lw=0.8, label="nb/8")
axs[0].set(xlabel="nb", ylabel="GFLOP/s（best ib、5回の median の中央値）", title="best ib の性能（帯は回ごとの best の幅）")
axs[1].set(xlabel="nb", ylabel="best ib", title="best ib")
for a in axs:
    a.grid(alpha=0.3)
    a.legend(fontsize=8)
fig.suptitle("EPYC 7543 gomp（epyc_s1_smt-off_gomp）、1コア、size 4096、方法 B・T・qr、N_IT 50、r1〜r5", fontsize=10)
fig.tight_layout()
fig.savefig(OUT / "fig_bestib.png")
