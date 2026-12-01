"""b_epyc_gomp_tail.py — EPYC 7543 の gomp（p = 32、libgomp、固定あり、--test=n）の size 1024 の 5 本で、
各点の最短の時間との差 ex の分布を出す（2 つの水準や遅い側の裾があるか）。

入力：~/Download/epyc/bench-gomp_testn_20261202/epyc_s1_smt-off_gomp/epyc-gomp_size1024_*.csv（12-02、検算なし。参考のデータ）
出力：data/b_epyc_gomp_ex_hist.csv（ex の区間ごとの実行の数と割合。nb ≥ 96）
"""
from pathlib import Path
import glob
import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parents[1] / "data"
SRC = Path.home() / "Download/epyc/bench-gomp_testn_20261202/epyc_s1_smt-off_gomp"
fl = lambda n: 4 / 3 * n**3 + 2 * n**2 + 14 / 3 * n

fs = sorted(f for f in glob.glob(str(SRC / "epyc-gomp_size1024_*.csv")) if f[-5].isdigit())
d = pd.concat([pd.read_csv(f).assign(rep=i) for i, f in enumerate(fs)])
d["t_ms"] = fl(1024) / d.GFlops / 1e6
x = d[d.nb >= 96].copy()
x["ex"] = x.t_ms - x.groupby(["nb", "ib"]).t_ms.transform("min")
edges = [0, 0.5, 1, 2, 3, 4, 6, 8, 10, 15, 20, 40, np.inf]
h, _ = np.histogram(x.ex, bins=edges)
out = pd.DataFrame({"ex_from_ms": edges[:-1], "ex_to_ms": edges[1:], "runs": h, "frac": (h / len(x)).round(3)})
out.to_csv(OUT / "b_epyc_gomp_ex_hist.csv", index=False)
print(f"files={len(fs)} points={x.groupby(['nb','ib']).ngroups} runs={len(x)} median_min_ms={x.groupby(['nb','ib']).t_ms.min().median():.2f}")
print(f"ex > 6 ms: {(x.ex > 6).mean():.3f}")
print(out)
