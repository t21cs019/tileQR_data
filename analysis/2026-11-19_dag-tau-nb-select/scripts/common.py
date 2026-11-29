"""共通の読み込み。
points(): 14 CPU の点（2026-11-18_extra-time-3defs/data/dag_points.csv）に、性能比に使う性能 G を足して返す。
  13 構成：G = 1/t_obs（t_obs = W/G、eta_eff.csv の各 nb で ib について最高の性能。size の中の比だけを使うので W は要らない）
  不老・弐：G = 2026-11-17_flow2-perf-ratio-3agg/data/a_curves.csv の fast（速い水準、ib について最大。11-11 p.9 と同じ）
g_max(): size ごとの実測の最高（性能比の分母）。不老・弐は a_curves の全 nb（size 8192 の nb 32〜60 を含む）で取る。
tau_all(): 3defs の f_fit.csv の定義DAG・全点の τ [s]（傾き1固定：余分な時間 > 0 の点の excess/tasks の幾何平均）。
fit_tau(): 同じ式で τ を当てはめる（3defs の fit_loglog の tau_us と同じ）。"""
from __future__ import annotations
from pathlib import Path
import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parents[1]
AN = OUT.parent
DEFS = AN / "2026-11-18_extra-time-3defs"
AGG3 = AN / "2026-11-17_flow2-perf-ratio-3agg"
ORDER = ["i3-7100", "i5-7400", "i3-10100", "i3-8100", "e3-1220v3", "i7-7700", "i5-8500", "i5-9600", "r5-7400f",
         "i7-6900k", "xeon4214", "epyc7543", "epyc7702", "flow2"]
SHORT = {"i3-7100": "i3-7100", "i5-7400": "i5-7400", "i3-10100": "i3-10100", "i3-8100": "i3-8100", "e3-1220v3": "E3-1220 v3",
         "i7-7700": "i7-7700", "i5-8500": "i5-8500", "i5-9600": "i5-9600", "r5-7400f": "R5-7400F", "i7-6900k": "i7-6900K",
         "xeon4214": "Xeon 4214", "epyc7543": "EPYC 7543", "epyc7702": "EPYC 7702", "flow2": "不老・弐"}


def fast_curves() -> pd.DataFrame:
    return pd.read_csv(AGG3 / "data/a_curves.csv")[["size", "nb", "fast"]]


def points() -> pd.DataFrame:
    d = pd.read_csv(DEFS / "data/dag_points.csv")
    d["G"] = 1.0 / d.t_obs
    f = d.cpu == "flow2"
    fc = fast_curves().set_index(["size", "nb"]).fast
    d.loc[f, "G"] = [fc[(int(a), int(b))] for a, b in zip(d.loc[f, "size"], d.loc[f, "nb"])]
    # 不老・弐の速い水準の時間（感度の τ 用）。W/G の W は 3defs と同じ 4/3·size³
    d["t_fast"] = np.where(f, 4 / 3 * d["size"].astype(float) ** 3 / (d.G * 1e9), np.nan)
    return d


def g_max(d: pd.DataFrame) -> pd.Series:
    m = d.groupby(["cpu", "size"]).G.max()
    fc = fast_curves().groupby("size").fast.max()
    for s, v in fc.items():
        if ("flow2", s) in m.index:
            m[("flow2", s)] = max(m[("flow2", s)], v)
    return m


def fit_tau(tasks, excess) -> float:
    tasks = np.asarray(tasks, float); excess = np.asarray(excess, float)
    k = excess > 0
    if k.sum() < 3: return np.nan
    return float(10 ** (np.log10(excess[k]) - np.log10(tasks[k])).mean())


def tau_all() -> pd.Series:
    f = pd.read_csv(DEFS / "data/f_fit.csv")
    f = f[(f.definition == "DAG") & (f.subset == "全点")]
    return f.set_index("cpu").tau_us * 1e-6
