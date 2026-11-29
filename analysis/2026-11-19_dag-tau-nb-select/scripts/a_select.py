"""a：T̂(nb) = T_sim(nb) + τ·N(nb) の argmin で nb を選び、性能比（選んだ nb の性能 ÷ size ごとの実測の最高）を出す。
方法（性能比はすべて同じ定義）：
  i   今のモデルの予測 nb（dag_points.csv の nb_pred = tau_predictions.csv の nb_theory。不老・弐は 11-11 と同じ A 99.7・β 124）
  ii  τ = 3defs の定義DAG・全点の τ（f_fit.csv）
  iii τ を1つの size（当てはめ size）の点だけで当てはめ（同じ式）、残りの size で評価
  iv  τ = 0（T_sim の argmin）
  ii_fast（不老・弐だけの感度）：τ を速い水準の時間 − T_sim で当てはめ直したもの
N(nb) = N³/3 + N²/2（N = size/nb、実数。3defs と同じ）。argmin は T_sim のある nb（模擬した nb）の上で取る。
出力：data/a_by_size.csv（cpu×size×方法：選んだ nb、性能比）、data/a_iii_pairs.csv（iii の当てはめ size × 評価 size）、
      data/a_tau.csv（τ：全点・size ごと）、data/a_summary.csv（機種ごとの平均・最小）。
確かめ：i の性能比を tau_predictions.csv の perf_theory、不老・弐を 3agg の b_summary.csv（fast）と照合して表示する。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
import pandas as pd
from common import points, g_max, fit_tau, tau_all, ORDER, SHORT, OUT, AN, AGG3

d = points()
gm = g_max(d)
tau = tau_all()
sizes = {c: sorted(d[d.cpu == c]["size"].unique()) for c in ORDER}


def pick(g, t):
    """g：1 CPU・1 size の点。T̂ の argmin の nb と性能比。"""
    h = g[g.T_sim.notna()]
    that = h.T_sim + t * h.tasks
    nb = int(h.nb[that.idxmin()])
    return nb


def ratio(c, s, nb):
    g = d[(d.cpu == c) & (d["size"] == s)].set_index("nb")
    return float(g.G[nb] / gm[(c, s)])


# τ：size ごと
trows = []
for c in ORDER:
    g = d[d.cpu == c]
    trows.append(dict(cpu=c, fit="全点(3defs)", tau_us=tau[c] * 1e6, tau_us_recalc=fit_tau(g.tasks, g.excess_DAG) * 1e6))
    for s in sizes[c]:
        h = g[g["size"] == s]
        trows.append(dict(cpu=c, fit=str(s), tau_us=fit_tau(h.tasks, h.excess_DAG) * 1e6, n_pos=int((h.excess_DAG > 0).sum())))
    if c == "flow2":
        trows.append(dict(cpu=c, fit="全点(速い水準)", tau_us=fit_tau(g.tasks, g.t_fast - g.T_sim) * 1e6))
T = pd.DataFrame(trows)
T.to_csv(OUT / "data/a_tau.csv", index=False, float_format="%.4g")
tau_s = T[T.fit.str.isdigit()].assign(size=lambda x: x.fit.astype(int)).set_index(["cpu", "size"]).tau_us * 1e-6
tau_fast = float(T[(T.cpu == "flow2") & (T.fit == "全点(速い水準)")].tau_us.iloc[0]) * 1e-6

rows, pairs = [], []
for c in ORDER:
    for s in sizes[c]:
        g = d[(d.cpu == c) & (d["size"] == s)]
        nb_opt = int(g.nb[g.G.idxmax()]) if c != "flow2" else None
        base = dict(cpu=c, size=s)
        nbp = int(g.nb_pred.iloc[0])
        assert nbp in set(g.nb), (c, s, nbp)
        rows.append(dict(base, method="i", nb=nbp, perf=ratio(c, s, nbp)))
        for m, t in [("ii", tau[c]), ("iv", 0.0)] + ([("ii_fast", tau_fast)] if c == "flow2" else []):
            nb = pick(g, t); rows.append(dict(base, method=m, nb=nb, perf=ratio(c, s, nb)))
        for sf in sizes[c]:
            if sf == s: continue
            nb = pick(g, tau_s[(c, sf)])
            pairs.append(dict(cpu=c, fit_size=sf, eval_size=s, tau_us=tau_s[(c, sf)] * 1e6, nb=nb, perf=ratio(c, s, nb)))
        # 実測の最適 nb（参考）
        if c == "flow2":
            fc = pd.read_csv(AGG3 / "data/a_curves.csv"); fc = fc[fc["size"] == s]; nb_opt = int(fc.nb[fc.fast.idxmax()])
        rows.append(dict(base, method="opt", nb=nb_opt, perf=1.0))
R = pd.DataFrame(rows)
P = pd.DataFrame(pairs)
# iii を size ごとに：当てはめ size を変えたときの平均・最小
iii = P.groupby(["cpu", "eval_size"]).agg(perf=("perf", "mean"), perf_min=("perf", "min"),
                                          nb=("nb", lambda x: "/".join(str(v) for v in sorted(set(x))))).reset_index().rename(columns={"eval_size": "size"})
iii["method"] = "iii"
R = pd.concat([R, iii], ignore_index=True)
R.to_csv(OUT / "data/a_by_size.csv", index=False, float_format="%.4f")
P.to_csv(OUT / "data/a_iii_pairs.csv", index=False, float_format="%.4f")

# 機種ごとの平均・最小（iii は全ペアの平均・最小）
srow = []
for c in ORDER:
    r = dict(cpu=c, name=SHORT[c])
    for m in ["i", "ii", "iii", "iv"]:
        if m == "iii":
            v = P[P.cpu == c].perf
        else:
            v = R[(R.cpu == c) & (R.method == m)].perf
        r[f"{m}_mean"] = v.mean(); r[f"{m}_min"] = v.min()
    # iii：当てはめ size ごとの平均のうち最悪
    r["iii_worst_fit_mean"] = P[P.cpu == c].groupby("fit_size").perf.mean().min()
    srow.append(r)
S = pd.DataFrame(srow)
S.to_csv(OUT / "data/a_summary.csv", index=False, float_format="%.4f")

# 確かめ
tp = pd.read_csv(AN / "2026-11-10_serial-task-cost/data/tau_predictions.csv")
lab = {"i3-7100": "i3-7100", "i5-7400": "i5-7400", "i3-10100": "i3-10100", "i3-8100": "i3-8100", "e3-1220v3": "E3-1220v3", "i7-7700": "i7-7700",
       "i5-8500": "i5-8500", "i5-9600": "i5-9600", "r5-7400f": "R5-7400F", "i7-6900k": "i7-6900K", "xeon4214": "Xeon4214 s1", "epyc7543": "EPYC7543", "epyc7702": "EPYC7702 s1"}
ri = R[R.method == "i"].copy(); ri["label"] = ri.cpu.map(lab)
chk = ri.merge(tp, on=["label", "size"], how="inner")
print("i vs perf_theory: max|diff| =", (chk.perf - chk.perf_theory).abs().max(), " nb mismatch =", (chk.nb != chk.nb_theory).sum(), " rows", len(chk))
bs = pd.read_csv(AGG3 / "data/b_summary.csv"); bs = bs[(bs.kernel == "ib=nb/8") & (bs["agg"] == "fast")]
bs = bs.set_index("size")
cf = ri[ri.cpu == "flow2"].set_index("size")
print("flow2 i vs 3agg fast: max|diff| =", (cf.perf - bs.perf.reindex(cf.index)).abs().max(),
      " nb 一致", bool((cf.nb.astype(int) == bs.nb_pred.reindex(cf.index)).all()), " 行", len(cf))
print("tau 全点 recalc max rel diff:", (T.tau_us_recalc / T.tau_us - 1).abs().max())
pd.set_option("display.width", 250)
print(S.round(3).to_string())
print(R.pivot_table(index=["cpu", "size"], columns="method", values="perf").round(3).loc[ORDER].to_string())
print(R.pivot_table(index=["cpu", "size"], columns="method", values="nb", aggfunc="first").loc[ORDER].to_string())
print(T.round(1).to_string())
