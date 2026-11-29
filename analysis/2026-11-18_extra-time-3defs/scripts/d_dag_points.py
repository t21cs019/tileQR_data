"""d：定義DAG の点を作る（司令塔が作成）。
common_points.csv（14 CPU）に excess_DAG = t_obs − T_sim を足して data/dag_points.csv に出す。
  13 構成：T_sim = T_sim_units × (nb³/3)/(A·1e9·E_カーネル)。A·E_カーネル·1e9 = W/(p·t_ideal) なので、
           T_sim = T_sim_units × (nb³/3) × p × t_ideal / W（W = 4/3·size³）。T_sim_units は data/s1_sim_units.csv・s2_sim_units.csv（fifo）。
  不老・弐：2026-11-17_dag-parallelism/data/c_split.csv（kernel = ib=nb/8、policy = fifo）の T_sim をそのまま使う（t_obs は T_obs_mean）。
  模擬しなかった点（size 16384 の nb 32〜56）は excess_DAG = NaN。"""
from pathlib import Path
import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parents[1]
AN = OUT.parent
d = pd.read_csv(AN / "2026-11-18_extra-time-vs-tasks-allcpu/data/common_points.csv")
s = pd.concat([pd.read_csv(OUT / f"data/{x}_sim_units.csv") for x in ("s1", "s2")], ignore_index=True)
s = s[["p", "size", "nb", "T_sim"]].rename(columns={"T_sim": "T_sim_units"})
assert not s.duplicated(["p", "size", "nb"]).any()
d = d.merge(s, on=["p", "size", "nb"], how="left")
W = 4 / 3 * d["size"].astype(float) ** 3
d["T_sim"] = d.T_sim_units * d.nb.astype(float) ** 3 / 3 * d.p * d.t_ideal / W

c = pd.read_csv(AN / "2026-11-17_dag-parallelism/data/c_split.csv")
c = c[(c.kernel == "ib=nb/8") & (c.policy == "fifo")].set_index(["size", "nb"]).T_sim
f = d.cpu == "flow2"
d.loc[f, "T_sim"] = [c.get((int(a), int(b)), np.nan) for a, b in zip(d.loc[f, "size"], d.loc[f, "nb"])]
d["excess_DAG"] = d.t_obs - d.T_sim

# 確かめ：Brent の上限（T_sim ≤ W/p + D の時間 = t_model）と下限（T_sim ≥ t_ideal）
m = d.T_sim.notna()
assert (d.T_sim[m] <= d.t_model[m] * (1 + 1e-6)).all(), "T_sim > t_model"
assert (d.T_sim[m] >= d.t_ideal[m] * (1 - 1e-6)).all(), "T_sim < t_ideal"
d.to_csv(OUT / "data/dag_points.csv", index=False, float_format="%.6g")
print(d.groupby("cpu", sort=False).agg(n=("nb", "size"), no_sim=("T_sim", lambda x: x.isna().sum()),
      le0=("excess_DAG", lambda x: (x <= 0).sum()), sim_over_model_min=("T_sim", "min")).to_string())
print((d.T_sim / d.t_model).groupby(d.cpu, sort=False).agg(["min", "max"]).round(3).to_string())
