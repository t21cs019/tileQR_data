"""
共通層：EPYC 7543 gomp（構成名 epyc_s1_smt-off_gomp）の kernel_bench 1コア計測（2026-12-01_005406、size 4096、r1〜r5）の読み込み、
flop 数、E 形の当てはめ（kurzak.fit_E。analysis/2026-11-11_flow2-dtsmqr-1core/scripts/common.py と同じ）。

- データは data/epyc_s1_smt-off_gomp/ にコピーしたもの（元は ~/Download/epyc/kernel-bench_epyc7543_20261201/kernel-bench_20261201_005406/）
- flop 数（正方タイル m = n = k = nb、ib によらない。analysis/2026-11-17_dag-parallelism/scripts/common.py の 11 行目と同じ主要項）
    DGEQRT 4/3·nb³、DTSQRT 2·nb³、DORMQR 2·nb³、DTSMQR 4·nb³
  DTSMQR の 4·nb³ は過去の NoFlush の GFlops 列（raw/ssrfb/epyc/*.csv：Time_sec × GFlops = 4·nb³）と一致する
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parents[1]
ROOT = OUT.parents[1]                       # tileQR_data
DATA = OUT / "data"
CONFIG = "epyc_s1_smt-off_gomp"
SRC = DATA / CONFIG
sys.path.insert(0, str(ROOT / "src"))

from tileqr_data import kurzak  # noqa: E402

KERNELS = ["dgeqrt", "dtsqrt", "dormqr", "dtsmqr"]
REPS = [1, 2, 3, 4, 5]
FLOP_COEF = {"dgeqrt": 4 / 3, "dtsqrt": 2.0, "dormqr": 2.0, "dtsmqr": 4.0}
REF_IOMP = dict(A=60.09, beta=184.3)        # 参考・別の構成（iomp・NoFlush、size 1024/2048/8192 の ib=nb/8 断面の平均）


def flops(kernel: str, nb):
    return FLOP_COEF[kernel] * np.asarray(nb, float) ** 3


def load_summary(kernel: str | None = None) -> pd.DataFrame:
    out = []
    for k in ([kernel] if kernel else KERNELS):
        for r in REPS:
            d = pd.read_csv(SRC / f"summary_{k}_r{r}.csv")
            d["rep"] = r
            out.append(d)
    return pd.concat(out, ignore_index=True)


def load_check(name: str) -> pd.DataFrame:
    return pd.read_csv(SRC / f"check_{name}.csv")


def fit(nb, y) -> dict:
    nb, y = np.asarray(nb, float), np.asarray(y, float)
    A, beta = kurzak.fit_E(nb, y)
    rel = A * nb / (nb + beta) / y - 1
    return dict(A=float(A), beta=float(beta), mre=float(np.mean(np.abs(rel))), max_abs=float(np.abs(rel).max()), n=len(nb))


def setup_plot():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.family"] = "Noto Sans CJK JP"
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["figure.dpi"] = 110
    return plt
