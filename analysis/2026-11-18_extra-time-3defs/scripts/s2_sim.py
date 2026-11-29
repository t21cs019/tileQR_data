"""
s2：PLASMA dgeqrf の DAG を p = 6, 12, 32, 64 のワーカーでリストスケジューリングした模擬（policy = fifo）。
方法は analysis/2026-11-17_dag-parallelism/scripts/b_sim.py と同じ（common.py の build_dag・simulate・
critical_path・idle_profile・tile_dims を importlib で別名 dagcommon として読む。元のファイルは変えない）。
重みは単位 nb³/3 flop（A・β・E_カーネルを掛ける前）。

格子：eta_eff.csv（common10.load_s1）で、その p の CPU が持つ (size, nb) の和集合
  p=6：i5-8500・i5-9600・R5-7400F、p=12：Xeon4214 s1、p=32：EPYC7543、p=64：EPYC7702 s1
タスク数（DAG の実数 = N(N+1)(2N+1)/6）が 6M を超える点は模擬しない（メモリ）。

確かめ：
  - 全行で max(W/p, CP) ≤ T_sim ≤ W/p + CP（Brent）を assert
  - 最初に p = 192 で 2 点（1024/32, 4096/128）を模擬し、2026-11-17_dag-parallelism/data/b_sim_units.csv の fifo と一致を assert

出力：data/s2_sim_units.csv（列 p, size, nb, N, tasks, W_units, CP_units, T_sim, max_busy,
  idle_total, idle_start, idle_mid, idle_end, idle_never）。1点ごとに追記し、再実行では済んだ点を飛ばす。
  模擬しなかった点は data/s2_sim_units.csv には入れず、標準出力に SKIP と出す。
"""
import gc
import importlib.util
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
ROOT = OUT.parents[1]                                   # tileQR_data
DAG = ROOT / "analysis/2026-11-17_dag-parallelism"
CSV = OUT / "data/s2_sim_units.csv"
MAX_TASKS = 6_000_000
COLS = ["p", "size", "nb", "N", "tasks", "W_units", "CP_units", "T_sim", "max_busy",
        "idle_total", "idle_start", "idle_mid", "idle_end", "idle_never"]

_spec = importlib.util.spec_from_file_location("dagcommon", DAG / "scripts/common.py")
dagcommon = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dagcommon)

sys.path[:0] = [str(ROOT / "analysis/2026-11-10_serial-task-cost/scripts"),
                str(ROOT / "analysis/2026-10-27_gen4-kernel-term/scripts")]
from common10 import load_s1  # noqa: E402

GROUPS = {6: ["i5-8500", "i5-9600", "R5-7400F"], 12: ["Xeon4214 s1"], 32: ["EPYC7543"], 64: ["EPYC7702 s1"]}


def ntasks(N):
    return N * (N + 1) * (2 * N + 1) // 6


def run_point(size, nb, p):
    kind, fl, by, pr = dagcommon.build_dag(size, nb)
    unit = fl / (nb**3 / 3)
    N = len(dagcommon.tile_dims(size, nb))
    W = float(unit.sum()); CP = dagcommon.critical_path(unit, pr)
    st, fi = dagcommon.simulate(unit, pr, p=p, policy="fifo")
    ip = dagcommon.idle_profile(st, fi, unit, p=p)
    row = dict(p=p, size=size, nb=nb, N=N, tasks=len(kind), W_units=W, CP_units=CP,
               **{k: ip[k] for k in COLS[7:]})
    del kind, fl, by, pr, unit, st, fi
    gc.collect()
    T = row["T_sim"]
    lo, hi = max(W / p, CP), W / p + CP
    assert T >= lo * (1 - 1e-9) and T <= hi * (1 + 1e-9), (p, size, nb, T, lo, hi)
    assert row["tasks"] == ntasks(N)
    return row


def check_p192():
    ref = pd.read_csv(DAG / "data/b_sim_units.csv")
    ref = ref[ref.policy == "fifo"].set_index(["size", "nb"])
    for size, nb in [(1024, 32), (4096, 128)]:
        r = run_point(size, nb, 192)
        e = ref.loc[(size, nb)]
        for c in ["tasks", "W_units", "CP_units", "T_sim", "max_busy", "idle_total", "idle_start", "idle_mid", "idle_end"]:
            assert np.isclose(r[c], e[c], rtol=1e-9, equal_nan=True), (size, nb, c, r[c], e[c])
        print(f"p=192 {size}/{nb} reproduced: T_sim={r['T_sim']} (ref {e['T_sim']})", flush=True)


def main():
    t_all = time.time()
    check_p192()
    s1 = load_s1()
    done = set()
    if CSV.exists():
        d = pd.read_csv(CSV)
        done = set(zip(d.p, d["size"], d.nb))
    else:
        pd.DataFrame(columns=COLS).to_csv(CSV, index=False)
    for p, labels in GROUPS.items():
        g = s1[s1.label.isin(labels)]
        assert set(g.label) == set(labels) and (g.p == p).all(), (p, set(g.label))
        pts = sorted(set(zip(g["size"], g.nb)))
        t_p = time.time()
        for size, nb in pts:
            size, nb = int(size), int(nb)
            N = len(dagcommon.tile_dims(size, nb))
            if ntasks(N) > MAX_TASKS:
                print(f"SKIP p={p} size={size} nb={nb} tasks={ntasks(N)}", flush=True)
                continue
            if (p, size, nb) in done:
                continue
            t0 = time.time()
            row = run_point(size, nb, p)
            pd.DataFrame([row], columns=COLS).to_csv(CSV, mode="a", header=False, index=False)
            print(p, size, nb, row["tasks"], f"{time.time()-t0:.1f}s", flush=True)
        print(f"DONE p={p} points={len(pts)} {time.time()-t_p:.0f}s", flush=True)
    print(f"ALL {time.time()-t_all:.0f}s", flush=True)


if __name__ == "__main__":
    main()
