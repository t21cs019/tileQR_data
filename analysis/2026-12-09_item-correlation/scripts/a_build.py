"""perf の区分（駅）ごとの時間 [ms] と、怪しい量（タスク数・コア数など）を 1 つの表にする。新しい計測はなし。

対象：libgomp の perf（OpenBLAS のまま＝共有の表あり）、3 回の中央値。
  EPYC 7543 p 32：analysis/2026-12-02_qr-gomp-bestib-epyc（最適な ib）と 2026-12-02_qr-gomp-epyc（ib = nb/4）の b_perf.csv、kind = perf
  AOBA p 64     ：analysis/2026-12-02_aoba-bestib-gomp-split/data/c_bestib.csv（bestib・nb4）、libgomp の中は b_gomp_split.csv
  不老・弐 p 192：analysis/2026-11-24_task-overhead-cause/data/l_compare.csv（過去の最適な ib）、ib は同じジョブの runs.csv、libgomp の中は d_flow_libgomp.csv
各区分の ms ＝ Time × p × Time に対する割合（12-02 のスライド p.8 と同じ。スレッド 1 本あたりの平均）。
出力：data/a_items.csv
"""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
A = ROOT / "analysis"
OUT = Path(__file__).resolve().parents[1] / "data/a_items.csv"
IT = ["compute", "alloc", "omp", "other", "offcpu"]
rows = []

ibt = {}
for l in open(Path.home() / "Workspace/plasma-bench/scripts/hpc/epyc7543/campaigns/2026-12-02_qr-gomp/ib_bestib.txt"):
    if l.strip() and not l.startswith("#"):
        s, n, i = map(int, l.split()[:3]); ibt[(s, n)] = i
for src, setname in (("2026-12-02_qr-gomp-bestib-epyc", "bestib"), ("2026-12-02_qr-gomp-epyc", "nb4")):
    d = pd.read_csv(A / src / "data/b_perf.csv"); d = d[d.kind == "perf"]
    for _, r in d.iterrows():
        T = r.T_med * 1000
        ib = ibt[(r["size"], r.nb)] if setname == "bestib" else r.nb // 4
        rows.append(dict(machine="EPYC 7543", set=setname, p=32, size=r["size"], nb=r.nb, ib=ib, T_ms=T,
                         **{k: T * r[f"{k}_pct"] / 100 for k in IT}))

c = pd.read_csv(A / "2026-12-02_aoba-bestib-gomp-split/data/c_bestib.csv")
g = pd.read_csv(A / "2026-12-02_aoba-bestib-gomp-split/data/b_gomp_split.csv"); g = g[g.kind == "perf"]
for _, r in c.iterrows():
    T = r.T_perf_ms
    d = dict(machine="AOBA", set=r.run, p=64, size=r["size"], nb=r.nb, ib=r.ib, T_ms=T,
             **{k: T * r[f"perf_{k}_pct"] / 100 for k in IT})
    s = g[(g.run == r.run) & (g["size"] == r["size"]) & (g.nb == r.nb)]
    if len(s):
        s = s.iloc[0]
        d |= dict(lock=d["omp"] * s.lock_of_gomp / 100, tb=d["omp"] * s.team_barrier_of_gomp / 100,
                  b=d["omp"] * s.barrier_of_gomp / 100)
    rows.append(d)

l = pd.read_csv(A / "2026-11-24_task-overhead-cause/data/l_compare.csv"); l = l[l.config.str.startswith("flow2")]
fr = pd.read_csv(A / "2026-11-24_task-overhead-cause/data/flow2-t1_s1_smt-off_tau-cause_20261124_225430/runs.csv")
fib = fr.groupby(["size", "nb"]).ib.first().to_dict()
fg = pd.read_csv(A / "2026-11-24_task-overhead-cause/data/d_flow_libgomp.csv")
for _, r in l.iterrows():
    T = r.T_ms
    d = dict(machine="不老・弐", set="bestib", p=192, size=r["size"], nb=r.nb, ib=fib.get((r["size"], r.nb)), T_ms=T,
             **{k: T * r[f"{k}_pct"] / 100 for k in IT})
    s = fg[(fg["size"] == r["size"]) & (fg.nb == r.nb)]
    if len(s):
        s = s.iloc[0]
        d |= dict(lock=d["omp"] * s.mutex_spin / 100, tb=d["omp"] * s.team_barrier / 100, b=d["omp"] * s.barrier / 100)
    rows.append(d)

t = pd.DataFrame(rows)
N = -(-t["size"] // t.nb)                                           # 端の半端なタイルも 1 枚（切り上げ）
t["N"] = N
t["tasks"] = N + N * (N - 1) + (N - 1) * N * (2 * N - 1) // 6      # GEQRT N、TSQRT・ORMQR 各 N(N-1)/2、TSMQR Σ(N-k)^2
t["tasks_per_p"] = t.tasks / t.p
t["D"] = 30 * N - 28                                                # クリティカルパス（タスクの段数の目安、PLASMA の実装）
t["par_per_p"] = t.tasks / t.D / t.p                                # 平均の並列度 ÷ p（1 より小さいとコアが余る）
t["W_per_p"] = 4 / 3 * t["size"] ** 3 / t.p / 1e9                  # 1 コアあたりの演算量 [GFlop]
t["task_flop"] = t.nb ** 3                                          # 1 タスクの大きさの目安（∝ nb³）
t["ib_over_nb"] = t.ib / t.nb
t["mem_per_p"] = t["size"] ** 2 * 8 / t.p / 2**20                   # 1 コアあたりの行列のメモリ [MiB]
t["L3_per_core"] = t.machine.map({"EPYC 7543": 8, "AOBA": 4, "不老・弐": 2})  # MB（STATUS.md）
t.to_csv(OUT, index=False)
print(t.groupby("machine").size(), t[["lock"]].notna().groupby(t.machine).sum())
chk = c[["size", "nb", "tasks"]].drop_duplicates().merge(t[t.machine == "AOBA"][["size", "nb", "tasks"]].drop_duplicates(), on=["size", "nb"])
print("tasks の式の確認（AOBA の記録と一致）:", (chk.tasks_x == chk.tasks_y).all())
