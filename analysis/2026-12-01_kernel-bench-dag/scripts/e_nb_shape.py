"""
e：nb による時間の変わり方を、size ごとの最小との差 [ms] で比べる（size ごとに一定の時間は打ち消される）。
 15 点（QR の ib）。実測は perf の回の Time と stamp の Time、予測は新（cp）。nb 32 は参考。
出力：data/e_nb_shape.csv
"""
from pathlib import Path
import pandas as pd
HERE = Path(__file__).resolve().parents[1]
a = pd.read_csv(HERE / "data/a_points.csv")
rows = []
for s, ds in a.groupby("size"):
    d64 = ds[ds.nb >= 64]
    for _, r in ds.iterrows():
        rows.append(dict(size=s, nb=r.nb, T=r["T"], T_stamp=r.T_stamp, T_new=r.T_new_cp,
                         dT=r["T"] - d64["T"].min(), dT_stamp=r.T_stamp - d64.T_stamp.min(),
                         dT_new=r.T_new_cp - d64.T_new_cp.min(), dTB=r.TB - d64.TB.min(),
                         best_meas=int(d64.loc[d64["T"].idxmin()].nb), best_stamp=int(d64.loc[d64.T_stamp.idxmin()].nb),
                         best_new=int(d64.loc[d64.T_new_cp.idxmin()].nb), best_new_fifo=int(d64.loc[d64.T_new_fifo.idxmin()].nb)))
e = pd.DataFrame(rows)
e.to_csv(HERE / "data/e_nb_shape.csv", index=False, float_format="%.4g")
print(e.round(2).to_string(index=False))
