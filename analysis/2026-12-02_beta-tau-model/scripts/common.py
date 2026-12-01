"""beta-tau-model の共通層。

モデル：時間 = W / (p·A·E_カーネル·E_並列) [+ c0(size)] [+ タスク数·τ]
  W = 4/3·size³、E_カーネル = nb/(nb+β)、E_並列 = 1/(1+(√7.5·√p·nb/size)²)
  タスク数 = N³/3 + N²/2 + N/6（N = size/nb、小数のまま）
β・A は a_beta_arch.csv（how = nb8 / maxib、MRE ≤ 5% の曲線の平均）。
実測：13 構成（57 条件）は kurzak.load_qr_curves（12-02 に直した derived、除外なし、dogwood 16384 は外す）、
不老・弐は trial-aggregation-check の各点の最大（e_flow2_curves.csv の max）。
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parents[1]
DATA = OUT / "data"
sys.path.insert(0, str(ROOT / "src"))
from tileqr_data import kurzak  # noqa: E402

FLOW2 = ROOT / "analysis/2026-12-02_trial-aggregation-check/data/e_flow2_curves.csv"
C = np.sqrt(7.5)
CFG13 = ["aoba-b_s1_smt-off", "calc_s1_smt-off", "dogwood_s1_smt-off", "epyc_s1_smt-off",
         "i3-10100_s1_smt-off", "i3-7100_s1_smt-off", "i3-8100_s1_smt-off", "i5-7400_s1_smt-off",
         "i5-8500_s1_smt-off", "i5-9600_s1_smt-off", "i7-7700_s1_smt-off", "ryzen5-7400f_s1_smt-off",
         "xeon-e3-1220v3_s1_smt-off"]
FLOW2_CFG = "flow2-t1_s1_smt-off"


def tasks(size, nb):
    N = size / nb
    return N**3 / 3 + N**2 / 2 + N / 6


def W(size):
    return 4.0 / 3.0 * size**3


def curves():
    c = kurzak.load_qr_curves(exclude_config=(), exclude_points=())
    c = c[c.config.isin(CFG13)][["config", "arch", "p", "size", "nb", "GFlops"]]
    c = c[~((c.config == "dogwood_s1_smt-off") & (c["size"] == 16384))]
    f = pd.read_csv(FLOW2)[["size", "nb", "max"]].rename(columns={"max": "GFlops"})
    f = f.assign(config=FLOW2_CFG, arch="flow2-t1", p=192.0)
    q = pd.concat([c, f], ignore_index=True)
    q["t_obs"] = W(q["size"]) / (q.GFlops * 1e9)
    q["tasks"] = tasks(q["size"].astype(float), q.nb.astype(float))
    return q


def beta_table(how):
    t = pd.read_csv(DATA / "a_beta_arch.csv")
    t = t[t.how == how].set_index("arch")
    # MRE ≤ 5% の曲線が無い機種（allpts は全機種、qrib は不老・弐）は全曲線の平均で代わりにする
    b = t.beta_mean_used.fillna(t.beta_mean_all)
    A = t.A_mean_used.fillna(t.A_mean_all) if "A_mean_all" in t else t.A_mean_used
    return b.to_dict(), A.to_dict()


def t_model(q, how):
    bmap, amap = beta_table(how)
    b = q.arch.map(bmap)
    A = q.arch.map(amap)
    nb, size, p = q.nb.astype(float), q["size"].astype(float), q.p.astype(float)
    E = nb / (nb + b)
    eta = 1.0 / (1.0 + (C * np.sqrt(p) * nb / size) ** 2)
    return W(size) / (p * A * 1e9 * E * eta)
