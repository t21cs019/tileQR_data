"""c：分解モデル（1 コアのカーネルの時間を DAG の模擬に入れる）の性能比。

DAG と模擬は 2026-11-17_dag-parallelism/scripts/common.py（build_dag、WAR あり、simulate policy = cp）。
kernel-bench-dag §6 と同じ作り。p は物理コア数、端のタイルは演算量の比で縮める。nb によらない時間は入れない。

  ts : DTSMQR だけ。全カーネルを DTSMQR の 1 コアの速さとし、重み ＝ t_DTSMQR(nb) × タスクの演算量 /(4·nb³)
  k4 : 4 カーネル（EPYC 7543 gomp だけ）。重み ＝ t_kernel(nb) × タスクの演算量 /(そろったタイルの演算量)

DTSMQR の 1 コアの時間（12-02 の相談で決めた）
  - ib は nb/8 に最も近い格子上の ib（β と同じ断面。nb < 64 は格子の下限 ib = 8。gomp の格子は ib ≥ 4 がある）
  - raw/ssrfb（NoFlush、threads = 1）：(node, size, nb, ib) で回を平均 → 断面 → β で使った曲線（MRE ≤ 5%）の
    size の間で GFlops を平均 → t = 4·nb³ / GFlops。不老・弐は size 4096 の 1 本
  - EPYC 7543 gomp：12-01 kernel-bench（size 4096、方法 B）の a_grid.csv の t_rep。4 カーネルも同じ ib
  EPYC 7543 libiomp5 の QR は iomp の NoFlush の DTSMQR（ts）と、参考として gomp のカーネル（ts_gomp・k4、ビルドが違う）

予測 nb ＝ 実測の格子の上で模擬の時間が最小の nb。全 nb は模擬せず、下限 Σ重み/p の小さい順に模擬し、
下限がそれまでの最小を超えたら止める（argmin は全 nb を模擬したときと同じ）。
出力：data/c_kernel_times.csv、data/c_sim.csv（模擬した点）、data/c_by_cond.csv
"""

from __future__ import annotations

import math
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from common import (BT, DATA, GOMP_CFG, GOMP_GRID, IOMP_CFG, curves, io, load_dagc)

FULL = {"dgeqrt": 4 / 3, "dormqr": 2.0, "dtsqrt": 2.0, "dtsmqr": 4.0}


def nearest_ib(g, rho=8.0):
    rows = []
    for nb, sub in g.groupby("nb"):
        j = (sub["ib"] - nb / rho).abs().idxmin()
        rows.append(sub.loc[j])
    return pd.DataFrame(rows)


def kernel_times():
    """列：src（arch か 'epyc-7543-gomp'）, kernel, nb, ib, t [s]"""
    machines = io.load_machines()
    used = pd.read_csv(BT / "data/a_beta_curves.csv")
    used = used[(used.how == "nb8") & used.used & (used.source == "ssrfb(NoFlush)")]
    use = set(zip(used.node, used["size"]))
    s = io.load_ssrfb()
    s = s[s.threads == 1]
    out = []
    for node, g in s.groupby("node"):
        arch = machines["nodes"][node]["arch"]
        per = []
        for size, h in g.groupby("size"):
            if (node, size) not in use:
                continue
            a = h.groupby(["nb", "ib"], as_index=False).GFlops.mean()
            sl = nearest_ib(a)
            per.append(sl.assign(size=size))
        if not per:
            continue
        per = pd.concat(per)
        m = per.groupby("nb").agg(ib=("ib", "first"), GFlops=("GFlops", "mean"), n_size=("size", "nunique"),
                                  ib_n=("ib", "nunique")).reset_index()
        assert (m.ib_n == 1).all()
        m["t"] = 4.0 * m.nb.astype(float) ** 3 / (m.GFlops * 1e9)
        out.append(m.assign(src=arch, kernel="dtsmqr")[["src", "kernel", "nb", "ib", "t", "n_size"]])
    k = pd.read_csv(GOMP_GRID)
    common_ib = None
    for kern, g in k.groupby("kernel"):
        ibs = set(zip(g.nb, g.ib))
        common_ib = ibs if common_ib is None else common_ib & ibs
    k = k[[(a, b) in common_ib for a, b in zip(k.nb, k.ib)]]
    for kern, g in k.groupby("kernel"):
        sl = nearest_ib(g.rename(columns={"t_rep": "t"})[["nb", "ib", "t"]])
        out.append(sl.assign(src="epyc-7543-gomp", kernel=kern, n_size=1)[["src", "kernel", "nb", "ib", "t", "n_size"]])
    t = pd.concat(out, ignore_index=True)
    t["nb"] = t.nb.astype(int)
    t["ib"] = t.ib.astype(int)
    return t


def flop_sums(size, nb):
    """カーネルごとの Σ演算量（端のタイル込み）。build_dag と同じ式を O(N) で。"""
    N = math.ceil(size / nb)
    d = np.array([nb] * (N - 1) + [size - (N - 1) * nb], float)
    suf = np.concatenate([np.cumsum(d[::-1])[::-1], [0.0]])  # suf[i] = Σ_{j≥i} d_j
    s = dict(dgeqrt=0.0, dormqr=0.0, dtsqrt=0.0, dtsmqr=0.0)
    for k in range(N):
        dk, rest = d[k], suf[k + 1]
        s["dgeqrt"] += 4 / 3 * dk**3
        s["dormqr"] += 2 * dk * dk * rest
        s["dtsqrt"] += 2 * rest * dk * dk
        s["dtsmqr"] += 4 * dk * rest * rest
    return s


def scale_per_kernel(kt, src, nb, mode):
    """カーネル → 1 flop あたりの時間"""
    g = kt[(kt.src == src) & (kt.nb == nb)].set_index("kernel").t
    if mode == "ts":
        return {k: g["dtsmqr"] / (4.0 * nb**3) for k in FULL}
    return {k: g[k] / (FULL[k] * nb**3) for k in FULL}


KIND2NAME = None


def run_cond(job):
    cfg, size, p, nbs, src, mode, kt = job
    dagc = load_dagc()
    k2n = {dagc.GEQRT: "dgeqrt", dagc.ORMQR: "dormqr", dagc.TSQRT: "dtsqrt", dagc.TSMQR: "dtsmqr"}
    lb = {}
    for nb in nbs:
        sc = scale_per_kernel(kt, src, nb, mode)
        fs = flop_sums(size, nb)
        lb[nb] = sum(sc[k] * fs[k] for k in FULL) / p
    best, rows = math.inf, []
    for nb in sorted(nbs, key=lambda x: lb[x]):
        if lb[nb] >= best:
            break
        sc = scale_per_kernel(kt, src, nb, mode)
        kind, flops, _, preds = dagc.build_dag(size, nb, war=True)
        w = np.empty(len(kind))
        for kc, name in k2n.items():
            m = kind == kc
            w[m] = flops[m] * sc[name]
        _, fi = dagc.simulate(w, preds, p=int(p), policy="cp")
        T = float(fi.max())
        rows.append(dict(config=cfg, size=size, mode=mode, src=src, nb=nb, T=T, lb=lb[nb], n_tasks=len(kind)))
        best = min(best, T)
    return rows


def main():
    kt = kernel_times()
    kt.to_csv(DATA / "c_kernel_times.csv", index=False, float_format="%.6g")
    q = curves()
    jobs = []
    for (cfg, size), h in q.groupby(["config", "size"]):
        p = float(h.p.iloc[0])
        nbs = sorted(int(x) for x in h.nb)
        src = h.beta_arch.iloc[0]
        jobs.append((cfg, size, p, nbs, src, "ts", kt))
        if cfg in (GOMP_CFG, IOMP_CFG):
            jobs.append((cfg, size, p, nbs, "epyc-7543-gomp", "k4", kt))
            if cfg == IOMP_CFG:
                jobs.append((cfg, size, p, nbs, "epyc-7543-gomp", "ts", kt))
    # 重い条件から先に
    jobs.sort(key=lambda j: -(j[1] / 32) ** 3 * j[2] ** 0.0)
    t0 = time.time()
    rows = []
    with ProcessPoolExecutor(max_workers=4) as ex:
        for r in ex.map(run_cond, jobs):
            rows += r
            if r:
                print(f"{r[0]['config']:28s} {r[0]['size']:6d} {r[0]['mode']} {r[0]['src']:16s} "
                      f"sims={len(r):3d} {time.time() - t0:6.0f}s", flush=True)
    sim = pd.DataFrame(rows)
    sim.to_csv(DATA / "c_sim.csv", index=False, float_format="%.6g")

    out = []
    for (cfg, size, mode, src), s in sim.groupby(["config", "size", "mode", "src"]):
        h = q[(q.config == cfg) & (q["size"] == size)].set_index("nb")
        nbp = int(s.loc[s["T"].idxmin(), "nb"])
        label = {"ts": "DTSMQR だけ", "k4": "4 カーネル"}[mode]
        if cfg == IOMP_CFG and src == "epyc-7543-gomp":
            label += "（gomp のカーネル、参考）"
        out.append(dict(config=cfg, size=size, p=h.p.iloc[0], group=h.group.iloc[0], model=mode, src=src,
                        label=label, nb_opt=int(h.GFlops.idxmax()), nb_pred=nbp,
                        perf=float(h.GFlops[nbp] / h.GFlops.max()), T_pred_ms=1e3 * s["T"].min(), n_sim=len(s)))
    d = pd.DataFrame(out)
    d.to_csv(DATA / "c_by_cond.csv", index=False, float_format="%.4f")
    for (m, src, grp), x in d.groupby(["model", "src", "group"]):
        print(f"{m} {src:16s} {grp:5s} n={len(x):2d} mean={100 * x.perf.mean():.1f} min={100 * x.perf.min():.1f} "
              f">=95: {(x.perf >= 0.95).sum()}")


if __name__ == "__main__":
    main()
