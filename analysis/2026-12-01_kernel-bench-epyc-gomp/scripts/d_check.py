"""d：確かめ。方法 A（50 回続けて測った平均。check の mean = median = min = max）と方法 B の時間の比を、同じ nb・ib・trans・init で出す。
4 組：
  1 dtsmqr T qr     ：check A_T_qr      / 本番 B（代表値 = 5回の median の中央値。5回の mean の中央値も並べる）
  2 dormqr T qr     ：check A_T_qr      / 本番 B（同上）
  3 dtsmqr N random ：check A_N_random  / check B_N_random（1回だけ。median と mean）
  4 dtsmqr B どうし ：check B_N_random  / 本番 B_T_qr（trans・init の違い。方法は同じ B）
nb ごとに、全 ib の比の中央値・最小・最大と、best ib（本番の代表値で決めたもの）での比を出す。
出力 data/d_ratio_points.csv（点ごと）、data/d_ratio_by_nb.csv（nb ごと）"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
import pandas as pd

from common import DATA, load_check, load_summary  # noqa: E402

pd.set_option("display.width", 240)
g = pd.read_csv(DATA / "a_grid.csv")
bi = pd.read_csv(DATA / "b_bestib.csv")
s = load_summary()
bmean = s.groupby(["kernel", "nb", "ib"])["mean"].median().rename("B_mean_rep").reset_index()
prod = g[["kernel", "nb", "ib", "t_rep"]].merge(bmean, on=["kernel", "nb", "ib"]).rename(columns={"t_rep": "B_med_rep"})

chk = {n: load_check(n) for n in ["dtsmqr_A_T_qr", "dormqr_A_T_qr", "dtsmqr_A_N_random", "dtsmqr_B_N_random"]}
for n, c in chk.items():
    assert len(c) == 208, n
    if "_A_" in n:
        assert np.allclose(c["mean"], c["median"]) and np.allclose(c["mean"], c["min"]), n

pairs = []


def pair(name, num, num_col, den, den_med, den_mean):
    m = num[["kernel", "nb", "ib", num_col]].rename(columns={num_col: "num"}).merge(den, on=["kernel", "nb", "ib"])
    m["pair"] = name
    m["ratio_med"] = m.num / m[den_med]
    m["ratio_mean"] = m.num / m[den_mean]
    pairs.append(m[["pair", "kernel", "nb", "ib", "ratio_med", "ratio_mean"]])


pair("1 dtsmqr A_T_qr / 本番 B_T_qr", chk["dtsmqr_A_T_qr"], "mean", prod, "B_med_rep", "B_mean_rep")
pair("2 dormqr A_T_qr / 本番 B_T_qr", chk["dormqr_A_T_qr"], "mean", prod, "B_med_rep", "B_mean_rep")
bnr = chk["dtsmqr_B_N_random"][["kernel", "nb", "ib", "median", "mean"]].rename(columns={"median": "B_med", "mean": "B_mean"})
pair("3 dtsmqr A_N_random / B_N_random", chk["dtsmqr_A_N_random"], "mean", bnr, "B_med", "B_mean")
pair("4 dtsmqr B_N_random / 本番 B_T_qr", chk["dtsmqr_B_N_random"], "median", prod, "B_med_rep", "B_mean_rep")
P = pd.concat(pairs, ignore_index=True)
P.to_csv(DATA / "d_ratio_points.csv", index=False, float_format="%.6g")

rows = []
for (pn, k, nb), q in P.groupby(["pair", "kernel", "nb"]):
    b = bi[(bi.kernel == k) & (bi.nb == nb)].best_ib.iloc[0]
    qb = q[q.ib == b]
    rows.append(dict(pair=pn, nb=nb, n_ib=len(q), med=q.ratio_med.median(), lo=q.ratio_med.min(), hi=q.ratio_med.max(),
                     ib_at_lo=int(q.loc[q.ratio_med.idxmin(), "ib"]), ib_at_hi=int(q.loc[q.ratio_med.idxmax(), "ib"]),
                     n_out_3pct=int((np.abs(q.ratio_med - 1) > 0.03).sum()),
                     best_ib=int(b), at_best=float(qb.ratio_med.iloc[0]) if len(qb) else np.nan,
                     mean_based_med=q.ratio_mean.median()))
R = pd.DataFrame(rows)
R.to_csv(DATA / "d_ratio_by_nb.csv", index=False, float_format="%.4f")
print(R.round(4).to_string())
