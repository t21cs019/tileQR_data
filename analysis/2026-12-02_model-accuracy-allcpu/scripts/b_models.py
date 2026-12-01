"""b：今のモデル（τ なし）と τ 入りの案（T3）の性能比を条件ごとに出す。

モデル
  T0      : τ なし、c, k は理論値（√7.5, 2）。当てはめなし
  T0loao  : τ なし、c, k を当てはめて 1 機種ずつ抜く（kurzak.fit、m = 0.5・δ = 1 固定、β は nb8 で固定。
            10-27 の fold_constants57.py と同じ手続き。β だけ 12-02 にそろえた値）
  T3      : 時間 = τ なし ＋ c0(size) ＋ a·p·タスク数（beta-tau-model の T3。c0 は argmin に効かない）。
            a は 13 構成で c0 と同時に重みつき最小二乗、評価は 1 機種ずつ抜いた a
  当てはめに使うのは 57 条件だけ。不老・弐は 57 条件全体の c, k・a、EPYC 7543 gomp は EPYC 7543（libiomp5）を抜いた c, k・a
出力：data/b_by_cond.csv（条件ごと）、data/b_params.csv（c, k, a）
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from common import (C_TH, CFG13, DATA, FLOW2_CFG, GOMP_CFG, IOMP_CFG, K_TH, beta_table, curves,
                    evaluate, kurzak, t_model)

GEN3_FIXED = {"m": 0.5, "delta": 1.0, "ke": 0.0}


def fit_ck(train):
    bmap, _ = beta_table()
    beta = {a: bmap[a] for a in train.arch.unique()}
    r = kurzak.fit(train, fixed=GEN3_FIXED, beta_fixed=beta)
    return r["c2"], r["kappa"]


def fit_a_c0(d):
    """beta-tau-model c_tau_compare.fit_a_c0 と同じ。戻り値 a [µs/コア]"""
    keys = sorted(set(zip(d.config, d["size"])))
    ix = {k: i for i, k in enumerate(keys)}
    X = np.zeros((len(d), len(keys) + 1))
    for r, k in enumerate(zip(d.config, d["size"])):
        X[r, ix[k]] = 1.0
    X[:, -1] = (d.p * d.tasks * 1e-6).to_numpy()
    y = (d.t_obs - d.tm).to_numpy()
    n_cfg = d.groupby("config").config.transform("size").to_numpy()
    w = 1.0 / d.t_obs.to_numpy() / np.sqrt(n_cfg)
    coef, *_ = np.linalg.lstsq(X * w[:, None], y * w, rcond=None)
    return float(coef[-1])


def fold_of(cfg):
    """当てはめから抜く構成（None は抜かない）"""
    if cfg == FLOW2_CFG:
        return None
    if cfg == GOMP_CFG:
        return IOMP_CFG
    return cfg


def main():
    q = curves()
    q["tm"] = t_model(q)
    s57 = q[q.config.isin(CFG13)]
    assert s57.groupby("g").ngroups == 57, s57.groupby("g").ngroups

    folds = sorted({fold_of(c) for c in q.config.unique()}, key=lambda x: (x is not None, x or ""))
    params = {}
    for held in folds:
        tr = s57 if held is None else s57[s57.config != held]
        c, k = fit_ck(tr)
        a = fit_a_c0(tr)
        params[held] = dict(held_out=held or "ALL", n_train=tr.groupby("g").ngroups, c=c, k=k, a_us=a)
        print(params[held])

    rows = []
    for cfg, g in q.groupby("config"):
        pr = params[fold_of(cfg)]
        p = g.p.iloc[0]
        base = dict(config=cfg, p=p, group=g.group.iloc[0])
        preds = {"T0": g.tm,
                 "T0loao": t_model(g, pr["c"], pr["k"]),
                 "T3": g.tm + pr["a_us"] * p * g.tasks * 1e-6}
        for form, tp in preds.items():
            for r in evaluate(g, tp):
                rows.append({**base, "model": form, **r})
    d = pd.DataFrame(rows)
    d.to_csv(DATA / "b_by_cond.csv", index=False, float_format="%.4f")
    pd.DataFrame(params.values()).to_csv(DATA / "b_params.csv", index=False, float_format="%.5g")

    for form, x in d.groupby("model"):
        for grp, y in x.groupby("group"):
            print(f"{form:7s} {grp:5s} n={len(y):2d} mean={100*y.perf.mean():.1f} min={100*y.perf.min():.1f} "
                  f">=95: {(y.perf >= 0.95).sum()}")
    print(f"c, k 理論値 = {C_TH:.4f}, {K_TH}")


if __name__ == "__main__":
    main()
