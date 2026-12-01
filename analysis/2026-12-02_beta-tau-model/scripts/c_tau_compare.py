"""c：β（nb8 / maxib）× τ の入れ方 の組み合わせを比べる。

τ の入れ方
  T0   : τ なし
  T1   : τ = a·p。a は全機種共通。13 構成で当てはめ（log 時間の二乗誤差を構成ごとに平均 → 構成間で平均。
         11-10 tau_universal.py と同じ損失）。評価は 1 機種ずつ抜く（LOAO）。不老・弐は 13 構成の a で予測（当てはめに不使用）
  T2   : 時間 = モデル + c0(size) + τ·タスク数。構成ごとに (c0(size), τ) を重みつき線形最小二乗
         （残差 ÷ 実測時間）。τ の評価（予測 nb）は 1 size ずつ抜いて当てはめた τ（LOSO）。
         c0 は argmin に効かないので、予測 nb には τ だけが効く
  T2+  : T2 で τ < 0 なら τ = 0 にした場合（τ が負になる機種の扱い）
  T3   : 時間 = モデル + c0(構成, size) + a·p·タスク数。a は全機種共通、c0 は条件ごと。13 構成で重みつき線形最小二乗
         （残差 ÷ 実測時間、構成ごとに同じ重み）。評価は LOAO の a。不老・弐は 13 構成の a
指標
  perf  = 実測(予測 nb) ÷ 実測の最高（予測 nb = 予測時間の argmin、実測の格子の上）
  terr  = 予測時間 ÷ 実測時間 − 1 の、全 nb での |.| の中央値（T2 は c0 を含む in-sample の値）
  terr_opt = 実測の最適 nb での 予測時間 ÷ 実測時間 − 1
出力：data/c_params.csv（a・τ・c0）、data/c_by_cond.csv（条件ごと）、data/c_summary.csv
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar

from common import CFG13, DATA, FLOW2_CFG, curves, t_model


def fit_a(d):
    def loss(la):
        a = np.exp(la)
        e = (np.log(d.tm + a * d.p * d.tasks * 1e-6) - np.log(d.t_obs)) ** 2
        return e.groupby(d.config).mean().mean()
    r = minimize_scalar(loss, bounds=(np.log(1e-4), np.log(10.0)), method="bounded")
    return float(np.exp(r.x))


def fit_c0tau(g):
    """g: 1 構成の点。戻り値 τ [s], {size: c0 [s]}"""
    sizes = sorted(g["size"].unique())
    X = np.column_stack([(g["size"] == s).astype(float) for s in sizes] + [g.tasks.to_numpy()])
    y = (g.t_obs - g.tm).to_numpy()
    w = 1.0 / g.t_obs.to_numpy()
    coef, *_ = np.linalg.lstsq(X * w[:, None], y * w, rcond=None)
    return float(coef[-1]), dict(zip(sizes, coef[:-1]))


def fit_a_c0(d):
    """T3：a（全機種共通）と c0（条件ごと）。戻り値 a [µs/コア], {(config, size): c0 [s]}"""
    keys = sorted(set(zip(d.config, d["size"])))
    X = np.zeros((len(d), len(keys) + 1))
    ix = {k: i for i, k in enumerate(keys)}
    for r, k in enumerate(zip(d.config, d["size"])):
        X[r, ix[k]] = 1.0
    X[:, -1] = (d.p * d.tasks * 1e-6).to_numpy()
    y = (d.t_obs - d.tm).to_numpy()
    n_cfg = d.groupby("config").config.transform("size").to_numpy()
    w = 1.0 / d.t_obs.to_numpy() / np.sqrt(n_cfg)
    coef, *_ = np.linalg.lstsq(X * w[:, None], y * w, rcond=None)
    return float(coef[-1]), {k: coef[i] for k, i in ix.items()}


def evaluate(g, t_pred):
    out = []
    for size, h in g.groupby("size"):
        tp = t_pred.loc[h.index]
        i = tp.idxmin()
        j = h.t_obs.idxmin()
        out.append(dict(size=size, nb_opt=int(h.nb[j]), nb_pred=int(h.nb[i]),
                        perf=float(h.t_obs.min() / h.t_obs[i]),
                        terr=float(np.median(np.abs(tp / h.t_obs - 1))),
                        terr_opt=float(tp[j] / h.t_obs[j] - 1)))
    return out


def main():
    q0 = curves()
    rows, params = [], []
    for how in ("nb8", "nb5", "nb4", "qrib", "maxib", "allpts"):
        q = q0.copy()
        q["tm"] = t_model(q, how)
        s13 = q[q.config.isin(CFG13)]
        a_all = fit_a(s13)
        params.append(dict(beta=how, form="T1", config="(13 構成)", a=a_all))
        a3_all, c03_all = fit_a_c0(s13)
        params.append(dict(beta=how, form="T3", config="(13 構成)", a=a3_all))
        for cfg, g in q.groupby("config"):
            p = g.p.iloc[0]
            base = dict(beta=how, config=cfg, p=p)
            for r in evaluate(g, g.tm):
                rows.append({**base, "form": "T0", **r})
            a = a_all if cfg == FLOW2_CFG else fit_a(s13[s13.config != cfg])
            params.append(dict(beta=how, form="T1", config=cfg, a=a, tau_us=a * p))
            for r in evaluate(g, g.tm + a * p * g.tasks * 1e-6):
                rows.append({**base, "form": "T1", "tau_us": a * p, **r})
            if cfg == FLOW2_CFG:
                a3 = a3_all
                _, c0f = fit_c0tau(g.assign(tm=g.tm + a3 * p * g.tasks * 1e-6, tasks=0.0 * g.tasks))
                c03 = {(cfg, s_): v for s_, v in c0f.items()}
            else:
                a3, _ = fit_a_c0(s13[s13.config != cfg])
                c03 = c03_all
            params.append(dict(beta=how, form="T3", config=cfg, a=a3, tau_us=a3 * p))
            t3 = g.tm + a3 * p * g.tasks * 1e-6
            t3in = g.tm + [c03[(cfg, s_)] for s_ in g["size"]] + a3_all * p * g.tasks * 1e-6
            ins3 = {r["size"]: r for r in evaluate(g, t3in)}
            for r in evaluate(g, t3):
                r["terr"], r["terr_opt"] = ins3[r["size"]]["terr"], ins3[r["size"]]["terr_opt"]
                rows.append({**base, "form": "T3", "tau_us": a3 * p, **r})
            tau, c0 = fit_c0tau(g)
            params.append(dict(beta=how, form="T2", config=cfg, tau_us=tau * 1e6,
                               **{f"c0_{s}_ms": v * 1e3 for s, v in c0.items()}))
            tin = g.tm + g["size"].map(c0) + tau * g.tasks
            ins = {r["size"]: r for r in evaluate(g, tin)}
            for form, clip in (("T2", False), ("T2+", True)):
                for size in sorted(g["size"].unique()):
                    gl = g[g["size"] != size]
                    tl, _ = fit_c0tau(gl)
                    if clip:
                        tl = max(tl, 0.0)
                    h = g[g["size"] == size]
                    r = evaluate(h, h.tm + tl * h.tasks)[0]
                    r["terr"], r["terr_opt"] = ins[size]["terr"], ins[size]["terr_opt"]
                    rows.append({**base, "form": form, "tau_us": tl * 1e6, **r})
    d = pd.DataFrame(rows)
    d.to_csv(DATA / "c_by_cond.csv", index=False, float_format="%.4g")
    pd.DataFrame(params).to_csv(DATA / "c_params.csv", index=False, float_format="%.4g")

    grp = {"57条件": d.config != FLOW2_CFG, "p≤12": d.p <= 12,
           "EPYC7543": d.config == "epyc_s1_smt-off", "EPYC7702": d.config == "aoba-b_s1_smt-off",
           "不老・弐": d.config == FLOW2_CFG}
    s = []
    for (how, form), g in d.groupby(["beta", "form"]):
        for name, m in grp.items():
            x = g[m.loc[g.index]]
            s.append(dict(beta=how, form=form, group=name, n=len(x), perf_mean=x.perf.mean(),
                          perf_min=x.perf.min(), below95=int((x.perf < 0.95).sum()),
                          terr_med=x.terr.median(), terr_opt_med=x.terr_opt.median()))
    s = pd.DataFrame(s)
    s.to_csv(DATA / "c_summary.csv", index=False, float_format="%.4g")
    pd.set_option("display.width", 250)
    print(s.to_string(index=False, float_format="%.3f"))
    pp = pd.DataFrame(params)
    print(pp[pp.form.isin(["T1", "T3"])].groupby(["beta", "form"]).a.agg(["min", "max"]))
    print(pp[pp.config == "(13 構成)"])
    print(pp[pp.form == "T2"][["beta", "config", "tau_us"]].pivot(index="config", columns="beta", values="tau_us"))


if __name__ == "__main__":
    main()
