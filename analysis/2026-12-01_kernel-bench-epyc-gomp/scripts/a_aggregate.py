"""a：(kernel, nb, ib) ごとに r1〜r5 の median を集め、代表値（5回の median の中央値）、回のばらつき、GFLOP/s を出す。
外れ値の目安（mean/median、min/median、max/median）も代表値と同じく5回の中央値で残す。
出力 data/a_grid.csv（全格子）、data/a_spread_summary.csv（カーネルごとのばらつきの要約）、data/a_rep_level.csv（回ごとの平均の差）"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
import pandas as pd

from common import DATA, KERNELS, flops, load_summary  # noqa: E402

pd.set_option("display.width", 220)

d = load_summary()
# 格子の確認
for (k, r), g in d.groupby(["kernel", "rep"]):
    assert len(g) == 4084, (k, r, len(g))
    assert (g[["mode", "trans", "init"]].drop_duplicates().values.tolist() == [["B", "T", "qr"]])
    assert (g.n_it == 50).all() and (g["size"] == 4096).all()
assert d[["mean", "median", "min", "max"]].notna().all().all() and (d["median"] > 0).all()

d["mean_med"] = d["mean"] / d["median"]
d["min_med"] = d["min"] / d["median"]
d["max_med"] = d["max"] / d["median"]
w = d.pivot_table(index=["kernel", "nb", "ib"], columns="rep", values="median")
w.columns = [f"med_r{r}" for r in w.columns]
g = w.copy()
g["t_rep"] = w.median(axis=1)
g["t_min_rep"] = w.min(axis=1)
g["t_max_rep"] = w.max(axis=1)
g["rep_max_over_min"] = g.t_max_rep / g.t_min_rep
g["rep_range_rel"] = (g.t_max_rep - g.t_min_rep) / g.t_rep
for c in ["mean_med", "min_med", "max_med"]:
    g[c] = d.groupby(["kernel", "nb", "ib"])[c].median()
g = g.reset_index()
g["gflops"] = [flops(k, nb) / t / 1e9 for k, nb, t in zip(g.kernel, g.nb, g.t_rep)]
g.to_csv(DATA / "a_grid.csv", index=False, float_format="%.6g")

rows = []
for k in KERNELS:
    s = g[g.kernel == k]
    q = s.rep_range_rel.quantile([0.5, 0.9, 0.99]).to_numpy()
    worst = s.loc[s.rep_range_rel.idxmax()]
    rows.append(dict(kernel=k, n=len(s), range_p50=q[0], range_p90=q[1], range_p99=q[2], range_max=s.rep_range_rel.max(),
                     worst_nb=int(worst.nb), worst_ib=int(worst.ib), n_over_2pct=int((s.rep_range_rel > 0.02).sum()),
                     n_over_5pct=int((s.rep_range_rel > 0.05).sum()),
                     n_over_5pct_nb_ge64=int(((s.rep_range_rel > 0.05) & (s.nb >= 64)).sum())))
sp = pd.DataFrame(rows)
sp.to_csv(DATA / "a_spread_summary.csv", index=False, float_format="%.4g")
print(sp.to_string())

# 回ごとの水準：各点の med_r / t_rep の平均（回の順の傾向）
lv = []
for k in KERNELS:
    s = g[g.kernel == k]
    lv.append({"kernel": k, **{f"r{r}": float((s[f"med_r{r}"] / s.t_rep - 1).mean()) for r in [1, 2, 3, 4, 5]}})
lv = pd.DataFrame(lv)
lv.to_csv(DATA / "a_rep_level.csv", index=False, float_format="%.4g")
print(lv.to_string())
print("5% を超える点（nb>=64）:")
print(g[(g.rep_range_rel > 0.05) & (g.nb >= 64)][["kernel", "nb", "ib", "med_r1", "med_r2", "med_r3", "med_r4", "med_r5", "rep_range_rel"]].to_string())
