"""a_flow2_order_stats.py — 不老・弐（p = 192）の本番スイープで、5 回の集計（最大・2 番目・中央値・平均）ごとの最適点と、
2 番目の値が速い水準になる点の割合を出す。

入力：raw/qr_sweep/flow2-t1_s1_smt-off/*.csv（各 size 5 本）
出力：data/a_flow2_order_stats.csv（size, 集計, 最適 nb, GFlops）、data/a_flow2_second_fast.csv
時間は PLASMA の flops_dgeqrf（4/3·n³ + 2·n² + 14/3·n）÷ GFlops。ib は各 nb で最大を取る（ingest.py と同じ）。
"""
from pathlib import Path
import glob
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parents[1] / "data"
fl = lambda n: 4 / 3 * n**3 + 2 * n**2 + 14 / 3 * n

d = pd.concat([pd.read_csv(f).assign(rep=f) for f in sorted(glob.glob(str(ROOT / "raw/qr_sweep/flow2-t1_s1_smt-off/*.csv")))])
d["t_ms"] = fl(d["size"]) / d.GFlops / 1e6
rows, fast = [], []
for s, x in d.groupby("size"):
    g = x.groupby(["nb", "ib"])["t_ms"].apply(lambda v: np.sort(v.values))
    g = g[g.apply(len) == 5]
    stats = {"max": g.apply(lambda a: a[0]), "second": g.apply(lambda a: a[1]),
             "median": g.apply(lambda a: a[2]), "mean": g.apply(lambda a: a.mean())}
    for k, t in stats.items():
        best = (fl(s) / t / 1e6).groupby(level=0).max()
        rows.append({"size": s, "agg": k, "best_nb": int(best.idxmax()), "gflops": round(best.max(), 1)})
    big = g[g.index.get_level_values(0) >= 96]
    fast.append({"size": s, "n_points_nb_ge_96": len(big),
                 "frac_second_within_6ms_of_min": round(float(np.mean([(a[1] - a[0]) <= 6 for a in big])), 3)})
pd.DataFrame(rows).to_csv(OUT / "a_flow2_order_stats.csv", index=False)
pd.DataFrame(fast).to_csv(OUT / "a_flow2_second_fast.csv", index=False)
print(pd.DataFrame(rows).pivot(index="size", columns="agg", values=["best_nb", "gflops"]))
print(pd.DataFrame(fast))
