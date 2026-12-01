"""model-accuracy-allcpu の共通層。

対象（HT 無効・1 ソケット）
  - 57 条件：13 構成 × size（beta-tau-model の CFG13。dogwood 16384 は plan の外の計測なので外す、これまでどおり）。
    EPYC 7543 は過去の libiomp5（固定なし）で「参考」
  - 別の行：不老・弐 4 条件（速い水準＝各点の最大。trial-aggregation-check の e_flow2_curves.csv の max）
  - 別の行：EPYC 7543 gomp（epyc_s1_smt-off_gomp、検算あり・固定なし、5 回の平均）。届いた size だけ（12-02 は 1024）
実測の集計：kurzak.load_qr_curves（12-02 に直した derived、(nb, ib) で 5 回平均 → ib 最大。除外なし）
β・A：beta-tau-model の a_beta_arch.csv の how = nb8（MRE ≤ 5% の曲線の size 間の平均）。
       EPYC 7543 gomp は arch 'epyc-7543-gomp'（12-01 kernel-bench、size 4096 の 1 本）
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
AN = ROOT / "analysis"
OUT = Path(__file__).resolve().parents[1]
DATA = OUT / "data"
DATA.mkdir(exist_ok=True)
sys.path.insert(0, str(ROOT / "src"))
from tileqr_data import io, kurzak  # noqa: E402

BT = AN / "2026-12-02_beta-tau-model"
FLOW2 = AN / "2026-12-02_trial-aggregation-check/data/e_flow2_curves.csv"
GOMP_GRID = AN / "2026-12-01_kernel-bench-epyc-gomp/data/a_grid.csv"

C_TH, K_TH = np.sqrt(7.5), 2.0
CFG13 = ["aoba-b_s1_smt-off", "calc_s1_smt-off", "dogwood_s1_smt-off", "epyc_s1_smt-off",
         "i3-10100_s1_smt-off", "i3-7100_s1_smt-off", "i3-8100_s1_smt-off", "i5-7400_s1_smt-off",
         "i5-8500_s1_smt-off", "i5-9600_s1_smt-off", "i7-7700_s1_smt-off", "ryzen5-7400f_s1_smt-off",
         "xeon-e3-1220v3_s1_smt-off"]
FLOW2_CFG = "flow2-t1_s1_smt-off"
GOMP_CFG = "epyc_s1_smt-off_gomp"
IOMP_CFG = "epyc_s1_smt-off"

# 図の並び（物理コア数の多い順。同じ p は中間発表 p.20 の並び）と表示名
ORDER = [(FLOW2_CFG, "不老・弐\nEPYC 9965"), ("aoba-b_s1_smt-off", "EPYC\n7702"),
         (IOMP_CFG, "EPYC 7543\nlibiomp5"), (GOMP_CFG, "EPYC 7543\nlibgomp"),
         ("calc_s1_smt-off", "Xeon Silver\n4214"), ("dogwood_s1_smt-off", "Core\ni7-6900K"),
         ("i5-8500_s1_smt-off", "Core\ni5-8500"), ("ryzen5-7400f_s1_smt-off", "Ryzen 5\n7400F"),
         ("i5-9600_s1_smt-off", "Core\ni5-9600"), ("i3-10100_s1_smt-off", "Core\ni3-10100"),
         ("i5-7400_s1_smt-off", "Core\ni5-7400"), ("i7-7700_s1_smt-off", "Core\ni7-7700"),
         ("i3-8100_s1_smt-off", "Core\ni3-8100"), ("xeon-e3-1220v3_s1_smt-off", "Xeon\nE3-1220v3"),
         ("i3-7100_s1_smt-off", "Core\ni3-7100")]
SHORT = {c: lab.replace("\n", " ") for c, lab in ORDER}


def tasks(size, nb):
    N = size / nb
    return N**3 / 3 + N**2 / 2 + N / 6


def W(size):
    return 4.0 / 3.0 * size**3


def group_of(cfg):
    if cfg == FLOW2_CFG:
        return "flow2"
    if cfg == GOMP_CFG:
        return "gomp"
    return "57"


def curves() -> pd.DataFrame:
    """全対象の nb–性能曲線。列：config, arch, beta_arch, p, size, nb, GFlops, t_obs, tasks, group"""
    c = kurzak.load_qr_curves(exclude_config=(), exclude_points=())
    c = c[c.config.isin(CFG13 + [GOMP_CFG])][["config", "arch", "p", "size", "nb", "GFlops"]]
    c = c[~((c.config == "dogwood_s1_smt-off") & (c["size"] == 16384))]
    f = pd.read_csv(FLOW2)[["size", "nb", "max"]].rename(columns={"max": "GFlops"})
    f = f.assign(config=FLOW2_CFG, arch="flow2-t1", p=192.0)
    q = pd.concat([c, f], ignore_index=True)
    q["beta_arch"] = np.where(q.config == GOMP_CFG, "epyc-7543-gomp", q.arch)
    q["t_obs"] = W(q["size"]) / (q.GFlops * 1e9)
    q["tasks"] = tasks(q["size"].astype(float), q.nb.astype(float))
    q["group"] = q.config.map(group_of)
    q["g"] = list(zip(q.config, q["size"]))
    q["gmax"] = q.groupby("g").GFlops.transform("max")
    return q.sort_values(["config", "size", "nb"]).reset_index(drop=True)


def beta_table():
    t = pd.read_csv(BT / "data/a_beta_arch.csv")
    t = t[t.how == "nb8"].set_index("arch")
    return t.beta_mean_used.to_dict(), t.A_mean_used.to_dict()


def t_model(q, c=C_TH, k=K_TH):
    """τ なしの時間（A·E_カーネル·E_並列）。"""
    bmap, amap = beta_table()
    b = q.beta_arch.map(bmap)
    A = q.beta_arch.map(amap)
    nb, size, p = q.nb.astype(float), q["size"].astype(float), q.p.astype(float)
    E = nb / (nb + b)
    Epar = 1.0 / (1.0 + (c * np.sqrt(p) * nb / size) ** k)
    return W(size) / (p * A * 1e9 * E * Epar)


def evaluate(g, t_pred):
    """条件ごと：予測 nb ＝ 予測時間の argmin（実測の格子の上）、性能比 ＝ 実測(予測 nb) ÷ 実測の最大。"""
    out = []
    for size, h in g.groupby("size"):
        tp = np.asarray(t_pred.loc[h.index], float)
        i = h.index[int(np.argmin(tp))]
        j = h.GFlops.idxmax()
        out.append(dict(size=int(size), nb_opt=int(h.nb[j]), nb_pred=int(h.nb[i]),
                        perf=float(h.GFlops[i] / h.GFlops[j])))
    return out


def load_dagc():
    spec = importlib.util.spec_from_file_location("dagc", AN / "2026-11-17_dag-parallelism/scripts/common.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def summarize(d, col="perf"):
    """平均・最低・95% 以上の数（性能比は 0〜1）。"""
    x = d[col]
    return dict(n=len(x), mean=100 * x.mean(), min=100 * x.min(), ge95=int((x >= 0.95).sum()))
