"""共通層（司令塔が作成）。2026-11-18_extra-time-vs-tasks/scripts/gcommon.py の points() を、eta_eff.csv の全 13 構成＋不老・弐に広げたもの。
定義・当てはめ（fit_loglog, slope_table）は gcommon と同じ（import して使う）。
実行すると data/common_points.csv（全 CPU・全点、excess_M・excess_K）を出す。
CPUS: key（図のファイル名に使う）-> (eta_eff.csv の label, 表示名)。不老・弐の label は None。"""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parents[1]
AN = OUT.parent
sys.path.insert(0, str(AN / "2026-11-18_extra-time-vs-tasks" / "scripts"))
from gcommon import points as g_points, fit_loglog, slope_table, FLOW2  # noqa: E402,F401
from common import load_s1  # noqa: E402  (2026-11-18 の common 経由で common10.load_s1)

OLD = {"EPYC7543": "EPYC 7543（p = 32）", "EPYC7702 s1": "EPYC 7702（p = 64、1ソケット）", "Xeon4214 s1": "Xeon Silver 4214（p = 12、1ソケット）"}
CPUS = {
    "i3-7100": ("i3-7100", "i3-7100（p = 2）"),
    "i5-7400": ("i5-7400", "i5-7400（p = 4）"),
    "i3-10100": ("i3-10100", "i3-10100（p = 4）"),
    "i3-8100": ("i3-8100", "i3-8100（p = 4）"),
    "e3-1220v3": ("E3-1220v3", "Xeon E3-1220 v3（p = 4）"),
    "i7-7700": ("i7-7700", "i7-7700（p = 4）"),
    "i5-8500": ("i5-8500", "i5-8500（p = 6）"),
    "i5-9600": ("i5-9600", "i5-9600（p = 6）"),
    "r5-7400f": ("R5-7400F", "Ryzen 5 7400F（p = 6）"),
    "i7-6900k": ("i7-6900K", "i7-6900K（p = 8）"),
    "xeon4214": ("Xeon4214 s1", OLD["Xeon4214 s1"]),
    "epyc7543": ("EPYC7543", OLD["EPYC7543"]),
    "epyc7702": ("EPYC7702 s1", OLD["EPYC7702 s1"]),
    "flow2": (None, FLOW2),
}


def points() -> pd.DataFrame:
    """全 CPU の点。p ≥ 12 の4機種は gcommon.points() そのもの、それ以外は gcommon と同じ式で作る。列 cpu（CPUS の key）を足す。"""
    old = g_points()
    inv = {v: k for k, (_, v) in CPUS.items()}
    old["cpu"] = old.panel.map(inv)
    e = load_s1()
    pr = pd.read_csv(AN / "2026-11-10_serial-task-cost/data/tau_predictions.csv")
    rows = []
    for key, (lab, pn) in CPUS.items():
        if lab is None or lab in OLD: continue
        g = e[e.label == lab].copy()
        g["t_ideal"] = g.W / (g.p * g.A_k * g.nb / (g.nb + g.beta_k)) / 1e9
        nbp = pr[pr.label == lab].set_index("size").nb_theory
        opt = g.loc[g.groupby("size").G.idxmax()].set_index("size").nb
        for _, r in g.iterrows():
            rows.append(dict(panel=pn, cpu=key, p=r.p, size=r["size"], nb=r.nb, tasks=r.tasks, t_obs=r.t_obs, t_model=r.t_model, t_ideal=r.t_ideal,
                             nb_pred=nbp[r["size"]], nb_opt=opt[r["size"]]))
    d = pd.DataFrame(rows)
    d["N"] = d["size"] / d.nb
    d["excess_M"] = d.t_obs - d.t_model
    d["excess_K"] = d.t_obs - d.t_ideal
    d["cls"] = np.where(d.nb < d.nb_pred, "lt_pred", "ge_pred")
    d = pd.concat([d, old], ignore_index=True)
    order = list(CPUS)
    return d.sort_values(["cpu", "size", "nb"], key=lambda s: s.map(order.index) if s.name == "cpu" else s).reset_index(drop=True)


if __name__ == "__main__":
    d = points()
    d.to_csv(OUT / "data/common_points.csv", index=False, float_format="%.6g")
    print(d.groupby("cpu", sort=False).agg(panel=("panel", "first"), n=("nb", "size"), nM_le0=("excess_M", lambda s: (s <= 0).sum()), nK_le0=("excess_K", lambda s: (s <= 0).sum())))
