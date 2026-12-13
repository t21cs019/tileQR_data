"""共通：データの場所、trace の読み込み、DAG の模擬、1コアの時間。

- trace の読み方は plasma-bench の campaigns/2026-12-02_qr-gomp/check_trace.py の load()
- DAG は 2026-11-17_dag-parallelism/scripts/common.py の build_dag（war=True）と simulate（kernel-bench-dag と同じ）
- trace のレコード (t0, t1, m, n, k, aux, thr, cpu, kern, depth)。kern 1..4 = dgeqrt, dtsqrt, dormqr, dtsmqr。
  寸法から演算量を出す（DAG の build_dag の flops と同じ式）：
    dgeqrt (m=n=d_k)            4/3·m³
    dtsqrt (m=d_m, n=d_k)       2·m·n²
    dormqr (m=d_k, n=d_n, k=d_k) 2·k²·n
    dtsmqr (m, n, k)             4·m·n·k
"""
import importlib.util
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parents[1]
AN = HERE.parent
DATA = HERE / "data"
DATA.mkdir(exist_ok=True)
D = Path.home() / "Download/epyc/qr-gomp_20261201/results/benchmark/epyc_s1_smt-off_gomp_qr-gomp_20261201_223913"
CAMP = Path.home() / "Workspace/plasma-bench/scripts/hpc/epyc7543/campaigns/2026-12-02_qr-gomp"
sys.path.insert(0, str(CAMP))
from check_trace import load as trace_load  # noqa: E402

_spec = importlib.util.spec_from_file_location("dagc", AN / "2026-11-17_dag-parallelism/scripts/common.py")
dagc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dagc)

P = 32
HI = 28                       # p·7/8（qr-gomp-epyc の hi と同じ）
SIZES = [1024, 2048, 4096]
NBS = [32, 64, 96, 128, 192]
KINDS = ["trace", "tracetls"]
KERNELS = ["dgeqrt", "dtsqrt", "dormqr", "dtsmqr"]
DAGK = {dagc.GEQRT: "dgeqrt", dagc.TSQRT: "dtsqrt", dagc.ORMQR: "dormqr", dagc.TSMQR: "dtsmqr"}
FULL = {"dgeqrt": 4 / 3, "dtsqrt": 2.0, "dormqr": 2.0, "dtsmqr": 4.0}   # × nb³


def rec_flops(kern, m, n, k):
    if kern == 1:
        return 4 / 3 * m ** 3
    if kern == 2:
        return 2.0 * m * n * n
    if kern == 3:
        return 2.0 * k * k * n
    return 4.0 * m * n * k


def prefix(kind, size, nb, r):
    return str(D / "trace" / f"{kind}_p{P}_s{size}_nb{nb}_r{r}")


def read_trace(kind, size, nb, r):
    """区間の中の depth 0 のタスク（DataFrame：t0, t1 [s、区間の始まりから]、kernel, flops, thr）と区間の長さ [s]。"""
    meta, recs = trace_load(prefix(kind, size, nb, r))
    s0, s1 = meta["stamps"][0]["mono_ns"], meta["stamps"][1]["mono_ns"]
    a = np.array([(x[0], x[1], x[2], x[3], x[4], x[6], x[8]) for x in recs if x[9] == 0], dtype=np.int64)
    a = a[(a[:, 0] >= s0) & (a[:, 0] <= s1)]
    df = pd.DataFrame({"t0": (a[:, 0] - s0) * 1e-9, "t1": (a[:, 1] - s0) * 1e-9,
                       "kernel": [KERNELS[k - 1] for k in a[:, 6]],
                       "flops": [rec_flops(k, m, n, kk) for m, n, kk, k in zip(a[:, 2], a[:, 3], a[:, 4], a[:, 6])],
                       "thr": a[:, 5]})
    return df, (s1 - s0) * 1e-9


def onecore():
    """(kernel, nb) -> 1コアの時間 [s]（a_grid.csv の t_rep、ib = nb/4）"""
    g = pd.read_csv(AN / "2026-12-01_kernel-bench-epyc-gomp/data/a_grid.csv")
    g = g[g.ib * 4 == g.nb]
    return {(r.kernel, int(r.nb)): float(r.t_rep) for r in g.itertuples()}


def busy_profile(t0, t1, T, p=P, full=HI):
    """走っているタスクの本数の区分ごとの空き（ワーカー・秒）。
    head ＝ 最初のタスクの前、tail ＝ 最後のタスクの後（どちらも p 本ぶん空く）。
    ramp ＝ 最初のタスクから、本数が初めて full 以上になるまで。drain ＝ 最後に full 以上だった時刻から最後のタスクの終わりまで。
    mid ＝ その間。一度も full にならなければ ramp に全部入れる（mid・drain は 0）。
    時刻 0〜T の区間で数える（模擬では T ＝ 模擬の時間）。"""
    t0 = np.asarray(t0, float); t1 = np.asarray(t1, float)
    ev_t = np.concatenate([t0, t1]); ev_d = np.concatenate([np.ones(len(t0)), -np.ones(len(t1))])
    o = np.lexsort((ev_d, ev_t)); ev_t, ev_d = ev_t[o], ev_d[o]
    busy = np.cumsum(ev_d)
    seg = np.diff(np.append(ev_t, max(T, ev_t[-1])))
    idle = (p - busy) * seg
    first, last = float(t0.min()), float(t1.max())
    head = p * first
    tail = p * max(T - last, 0.0)
    inside = idle[:-1].sum()      # 最初の事象から最後の事象まで（idle[-1] は最後のタスクの後 ＝ tail）
    f = np.where((busy >= full) & (seg > 0))[0]
    if len(f) == 0:
        ramp, mid, drain = inside, 0.0, 0.0
    else:
        i0, i1 = f[0], f[-1]
        ramp = idle[:i0].sum(); mid = idle[i0:i1 + 1].sum(); drain = idle[i1 + 1:-1].sum()
    occ_mean = (busy[:-1] * seg[:-1]).sum() / max(last - first, 1e-30)
    return dict(head=head, ramp=ramp, mid=mid, drain=drain, tail=tail,
                idle_total=head + ramp + mid + drain + tail, first=first, last=last, conc_mean=occ_mean)
