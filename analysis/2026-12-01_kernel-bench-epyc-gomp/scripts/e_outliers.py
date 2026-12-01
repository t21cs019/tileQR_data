"""e：mean と median の差、min・max と median の差（外れ値の多さ）をカーネルごとに要約する。
summary の 20 ファイル（各点・各回）と、raw の 1回ごとの時間（元の ~/Download/epyc/.../raw_*.csv.gz を読むだけ。コピーしない）を使う。
raw では各 (nb, ib, 回) の median に対して 1.1 倍を超えた回の割合と、1.5 倍・2 倍を超えた回の数を数える。
1.1 倍を超えた割合は、各点の最初の回（it = 0）とそれ以外に分けても出す。
出力 data/e_outlier_summary.csv（summary から）、data/e_raw_tail.csv（raw から）"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
import pandas as pd

from common import DATA, KERNELS, REPS, load_summary  # noqa: E402

RAW = Path.home() / "Download/epyc/kernel-bench_epyc7543_20261201/kernel-bench_20261201_005406"
pd.set_option("display.width", 240)

s = load_summary()
s["mean_med"] = s["mean"] / s["median"] - 1
s["med_min"] = s["median"] / s["min"] - 1
s["max_med"] = s["max"] / s["median"] - 1
rows = []
for k in KERNELS:
    for sub, q in [("全点", s[s.kernel == k]), ("nb>=64", s[(s.kernel == k) & (s.nb >= 64)])]:
        rows.append(dict(kernel=k, subset=sub, n=len(q),
                         mean_med_p50=q.mean_med.median(), mean_med_p90=q.mean_med.quantile(.9), mean_med_p99=q.mean_med.quantile(.99),
                         mean_med_max=q.mean_med.max(), frac_mean_med_gt1pct=(q.mean_med > .01).mean(), frac_mean_med_gt5pct=(q.mean_med > .05).mean(),
                         med_min_p50=q.med_min.median(), med_min_p90=q.med_min.quantile(.9), med_min_max=q.med_min.max(),
                         max_med_p50=q.max_med.median(), max_med_p90=q.max_med.quantile(.9), max_med_max=q.max_med.max()))
O = pd.DataFrame(rows)
O.to_csv(DATA / "e_outlier_summary.csv", index=False, float_format="%.4g")
print(O.round(4).to_string())

rows = []
for k in KERNELS:
    for r in REPS:
        d = pd.read_csv(RAW / f"raw_{k}_r{r}.csv.gz", header=None, names=["kernel", "nb", "ib", "mode", "trans", "init", "it", "time"])
        assert len(d) == 204200
        med = d.groupby(["nb", "ib"])["time"].transform("median")
        x = d.time / med
        first = d.it == d.groupby(["nb", "ib"])["it"].transform("min")
        rows.append(dict(kernel=k, rep=r, n=len(d), gt_1_1=(x > 1.1).mean(), n_gt_1_5=int((x > 1.5).sum()), n_gt_2=int((x > 2).sum()),
                         first_it_gt_1_1=(x[first] > 1.1).mean(), rest_gt_1_1=(x[~first] > 1.1).mean(),
                         first_it_ratio_med=float(x[first].median())))
T = pd.DataFrame(rows)
T.to_csv(DATA / "e_raw_tail.csv", index=False, float_format="%.5g")
print(T.groupby("kernel")[["gt_1_1", "n_gt_1_5", "n_gt_2", "first_it_gt_1_1", "rest_gt_1_1", "first_it_ratio_med"]].agg(["min", "max"]).round(5).to_string())
