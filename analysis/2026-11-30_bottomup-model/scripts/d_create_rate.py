"""
d：c の残り R のうち「DAG の模擬より長く待つ」分を、主スレッドのタスクの生成の速さで説明できるかの確認
（2026-11-17_dag-parallelism の e_create_check.py と同じ考え方を、EPYC 7543・p = 32・libgomp の点に当てる）。
主スレッドがタスクを作った順に1個 c 秒で作る（タスク i は (i+1)·c より前に始まらない）とし、
重みは flops/(A·E)·gamma（gamma は c の表の、perf で見た計算 ÷ β の見積もり）。
模擬の時間が実測の Time（perf、3回の中央値）に一致する c を二分法で求める。nb ≥ 64 だけ（nb 32 は表・ロックが主）。
出力：data/d_create_rate.csv
"""
import sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "2026-11-17_dag-parallelism/scripts"))
import common as dc  # noqa
OUT = Path(__file__).resolve().parents[1] / "data"
A, BETA, P = 60.09e9, 184.3, 32
c = pd.read_csv(OUT / "c_existing_terms.csv")
rows = []
for _, r in c[c.nb >= 64].iterrows():
    size, nb = int(r["size"]), int(r.nb)
    kind, fl, by, pr = dc.build_dag(size, nb)
    w = dc.weights(fl, by, nb, A / 1e9, BETA) * r.gamma   # weights は A を GFlops で受け取る
    n = len(w); idx = np.arange(1, n + 1)
    Tm = lambda cc: dc.simulate(w, pr, p=P, policy="fifo", release=idx * cc)[1].max()
    T0 = Tm(0.0)
    assert abs(T0 - r.T_dag_gamma) / r.T_dag_gamma < 0.02, (T0, r.T_dag_gamma)   # c の模擬の時間と一致（端数のタイルがある点は同時刻の並び順で 1% 未満ずれる）
    lo, hi = 0.0, r.T_meas / n * 2
    while Tm(hi) < r.T_meas:
        hi *= 2
    for _ in range(30):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if Tm(mid) < r.T_meas else (lo, mid)
    cc = (lo + hi) / 2
    rows.append(dict(size=size, nb=nb, tasks=n, T_meas=r.T_meas, T_sim_gamma=T0, c_us=cc * 1e6,
                     T_meas_per_task_us=r.T_meas / n * 1e6))
    print(rows[-1], flush=True)
df = pd.DataFrame(rows); df.to_csv(OUT / "d_create_rate.csv", index=False)
print(df.round(3).to_string(index=False))
