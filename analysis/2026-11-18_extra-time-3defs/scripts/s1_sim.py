"""
s1：PLASMA dgeqrf の DAG のリストスケジューリング模擬を p = 2, 4, 8 で行う（policy は fifo だけ）。
方法は 2026-11-17_dag-parallelism/scripts/b_sim.py と同じ（同じディレクトリの common.py の
build_dag・simulate・critical_path・idle_profile・tile_dims を importlib で dagcommon として読む）。
重みは単位 nb³/3 flop（unit = flops/(nb³/3)）。

格子：eta_eff.csv（common10.load_s1）の、その p の CPU が持つ (size, nb) の和集合
  p = 2：i3-7100、p = 4：i5-7400・i3-10100・i3-8100・E3-1220v3・i7-7700、p = 8：i7-6900K
タスク数が 6M を超える点は模擬しない（あれば標準出力に出す）。

確かめ：
  - 全行で max(W/p, CP) ≤ T_sim ≤ W/p + CP（Brent）を assert
  - 最初に p = 192 で b_sim_units.csv の fifo の 2 点を再現する

出力：data/s1_sim_units.csv（列 p, size, nb, N, tasks, W_units, CP_units, T_sim, max_busy,
  idle_total, idle_start, idle_mid, idle_end, idle_never）。1点ごとに追記し、再実行時は済んだ点を飛ばす。
"""
import gc
import importlib.util
import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
AN = OUT.parent
DAGDIR = AN / "2026-11-17_dag-parallelism"

_spec = importlib.util.spec_from_file_location("dagcommon", DAGDIR / "scripts/common.py")
dagcommon = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dagcommon)

sys.path[:0] = [str(AN / "2026-11-10_serial-task-cost/scripts"), str(AN / "2026-10-27_gen4-kernel-term/scripts")]
from common10 import load_s1  # noqa: E402

CPUS = {2: ["i3-7100"], 4: ["i5-7400", "i3-10100", "i3-8100", "E3-1220v3", "i7-7700"], 8: ["i7-6900K"]}
MAX_TASKS = 6_000_000
COLS = ["p", "size", "nb", "N", "tasks", "W_units", "CP_units", "T_sim", "max_busy",
        "idle_total", "idle_start", "idle_mid", "idle_end", "idle_never"]
CSV = OUT / "data" / "s1_sim_units.csv"


def n_tasks(size, nb):
    N = math.ceil(size / nb)
    return sum(1 + 2 * (N - k - 1) + (N - k - 1) ** 2 for k in range(N))


def run_point(p, size, nb):
    kind, fl, by, pr = dagcommon.build_dag(size, nb)
    unit = fl / (nb**3 / 3)
    W = float(unit.sum())
    CP = dagcommon.critical_path(unit, pr)
    st, fi = dagcommon.simulate(unit, pr, p=p, policy="fifo")
    ip = dagcommon.idle_profile(st, fi, unit, p=p)
    row = dict(p=p, size=size, nb=nb, N=len(dagcommon.tile_dims(size, nb)), tasks=len(kind),
               W_units=W, CP_units=CP, **{k: ip[k] for k in COLS[7:]})
    T = row["T_sim"]
    tol = 1e-9 * max(T, 1.0)
    assert T >= max(W / p, CP) - tol, (p, size, nb, T, W / p, CP)
    assert T <= W / p + CP + tol, (p, size, nb, T, W / p, CP)
    del kind, fl, by, pr, unit, st, fi
    return row


def check_p192():
    ref = pd.read_csv(DAGDIR / "data/b_sim_units.csv")
    ref = ref[ref.policy == "fifo"].set_index(["size", "nb"])
    for size, nb in [(1024, 32), (2048, 64)]:
        r = run_point(192, size, nb)
        e = ref.loc[(size, nb)]
        for k in ["tasks", "W_units", "CP_units", "T_sim", "max_busy", "idle_total", "idle_start", "idle_mid", "idle_end"]:
            assert np.isclose(r[k], e[k], rtol=1e-9), (size, nb, k, r[k], e[k])
        print(f"p=192 再現 OK: size={size} nb={nb} T_sim={r['T_sim']} (b_sim {e['T_sim']})", flush=True)


def main():
    t_all = time.time()
    check_p192()
    d = load_s1()
    done = set()
    if CSV.exists():
        old = pd.read_csv(CSV)
        done = set(zip(old.p, old["size"], old.nb))
    for p, cpus in CPUS.items():
        g = d[d.label.isin(cpus)][["size", "nb"]].drop_duplicates().sort_values(["size", "nb"], ascending=[True, False])
        t_p = time.time()
        skipped = []
        for size, nb in zip(g["size"], g.nb):
            size, nb = int(size), int(nb)
            if (p, size, nb) in done:
                continue
            nt = n_tasks(size, nb)
            if nt > MAX_TASKS:
                skipped.append((size, nb, nt))
                continue
            t0 = time.time()
            row = run_point(p, size, nb)
            pd.DataFrame([row], columns=COLS).to_csv(CSV, mode="a", header=not CSV.exists(), index=False)
            if nt > 1_000_000:
                gc.collect()
            print(p, size, nb, row["tasks"], f"{time.time()-t0:.1f}s", flush=True)
        print(f"p={p} 終了 {len(g)} 点 {time.time()-t_p:.0f}s 模擬せず {skipped}", flush=True)
    print(f"全体 {time.time()-t_all:.0f}s", flush=True)


if __name__ == "__main__":
    main()
