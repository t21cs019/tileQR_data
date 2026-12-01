"""共通：モデルの式・定数・データの場所。

モデル（2026-11-10_serial-task-cost/scripts/common10.py、2026-11-18_flow2-tau-ap と同じ式）
  W = 4/3·size³、N = size/nb（小数のまま）、タスク数 = N³/3 + N²/2
  E_カーネル = nb/(nb+β)、E_並列（理論）= 1/(1 + (√7.5·√p·nb/size)²)
  τ なし：時間 = W / (p·A·E_カーネル·E_並列)
  τ あり：上 + タスク数·τ、τ = a·p、a = 0.09 µs
"""
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parents[1]
ANA = OUT.parent
ROOT = ANA.parent
C_TH = np.sqrt(7.5)
A_TAU = 0.09  # µs

MACHINES = {
    # A・β：EPYC 7702 は 1コアの DTSMQR の当てはめ（eta_eff.csv の A_k・beta_k。common10.load_s1 と同じ）
    "aoba": dict(label="AOBA-B（EPYC 7702、p = 64）", p=64, A=53.15, beta=186.6,
                 src_kernel="analysis/2026-10-27_gen4-kernel-term/data/eta_eff.csv（A_k・beta_k）"),
    # 不老・弐：b_fits.csv の ib=nb/8・mean5
    "flow2": dict(label="不老・弐（EPYC 9965、p = 192）", p=192, A=99.689, beta=123.83,
                  src_kernel="analysis/2026-11-11_flow2-dtsmqr-1core/data/b_fits.csv（ib = nb/8、mean5）"),
}


def W(size):
    return 4 / 3 * np.asarray(size, float) ** 3


def tasks(size, nb):
    N = np.asarray(size, float) / np.asarray(nb, float)
    return N**3 / 3 + N**2 / 2


def t_notau(size, nb, p, A, beta):
    """[s]"""
    size, nb = np.asarray(size, float), np.asarray(nb, float)
    e_par = 1 / (1 + (C_TH * np.sqrt(p) * nb / size) ** 2)
    return W(size) / (p * A * nb / (nb + beta) * e_par) / 1e9


def t_tau(size, nb, p, A, beta, tau_us=None):
    """[s]。tau_us を省くと τ = a·p。"""
    tau = A_TAU * p if tau_us is None else tau_us
    return t_notau(size, nb, p, A, beta) + tasks(size, nb) * tau * 1e-6


def setup_plot():
    """2026-11-10_flow2-sweep-check/scripts/common.py の setup_plot と同じ設定。"""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.family"] = "Noto Sans CJK JP"
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["figure.dpi"] = 110
    return plt
