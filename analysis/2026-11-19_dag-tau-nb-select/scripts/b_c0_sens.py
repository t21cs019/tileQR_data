"""b（参考の感度）：τ の当てはめで c0 を分けたらどうなるか。
各機種で、余分な時間（定義DAG、実測 − T_sim）を excess = c0(size) + τ·N(nb) と最小二乗で当てはめ（c0 は size ごと、τ は機種で1つ、全点・≤0 の点も含む。
不老・弐は 3defs と同じ 5回の平均の時間）、その τ で T̂ = T_sim + τ·N の argmin を取り、性能比を出す（a と同じ定義）。
あわせて、1つの size だけで c0 + τ·N を当てはめて残りの size に当てる版（a の iii と同じ組み方）。
出力：data/b_c0_by_size.csv（cpu, size, tau_us, nb, perf）、data/b_c0_pairs.csv、data/b_c0_summary.csv。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
import pandas as pd
from common import points, g_max, ORDER, SHORT, OUT

d = points(); gm = g_max(d)
d = d[d.T_sim.notna()]


def fit(g):
    sz = sorted(g["size"].unique())
    X = np.column_stack([g.tasks.values] + [(g["size"] == s).values.astype(float) for s in sz])
    coef, *_ = np.linalg.lstsq(X, g.excess_DAG.values, rcond=None)
    return coef[0]


def perf(g, t):
    that = g.T_sim + t * g.tasks
    nb = int(g.nb[that.idxmin()])
    return nb, float(g.set_index("nb").G[nb] / gm[(g.cpu.iloc[0], g["size"].iloc[0])])


rows, pairs = [], []
for c in ORDER:
    g = d[d.cpu == c]; t = fit(g)
    for s, h in g.groupby("size"):
        nb, p = perf(h, t); rows.append(dict(cpu=c, size=s, tau_us=t * 1e6, nb=nb, perf=p))
    for sf, hf in g.groupby("size"):
        tf = fit(hf)
        for s, h in g.groupby("size"):
            if s == sf: continue
            nb, p = perf(h, tf); pairs.append(dict(cpu=c, fit_size=sf, eval_size=s, tau_us=tf * 1e6, nb=nb, perf=p))
R = pd.DataFrame(rows); P = pd.DataFrame(pairs)
R.to_csv(OUT / "data/b_c0_by_size.csv", index=False, float_format="%.4f")
P.to_csv(OUT / "data/b_c0_pairs.csv", index=False, float_format="%.4f")
S = pd.DataFrame([dict(cpu=c, name=SHORT[c], tau_us=R[R.cpu == c].tau_us.iloc[0], all_mean=R[R.cpu == c].perf.mean(), all_min=R[R.cpu == c].perf.min(),
                       one_mean=P[P.cpu == c].perf.mean(), one_min=P[P.cpu == c].perf.min(),
                       tau_one_range=f"{P[P.cpu == c].tau_us.min():.1f}〜{P[P.cpu == c].tau_us.max():.1f}") for c in ORDER])
S.to_csv(OUT / "data/b_c0_summary.csv", index=False, float_format="%.4f")
print(S.round(3).to_string())
print(R.pivot_table(index="cpu", columns="size", values="nb").loc[ORDER].to_string())
