"""e：β を size 間の平均にするか、size 4096 の 1 本だけにするかで、精度はどのくらい違うか。

β・A は ib = nb/8 の断面（a_beta_curves.csv の how = nb8）。
  mean   : MRE ≤ 5% の曲線の size 間の平均（決めた手順）
  s4096  : size 4096 の曲線だけ（MRE を問わない。EPYC 7543 の 4096 は MRE 11.5% で、決めた手順では除く曲線）
  s4096x : size 4096 だけ。ただし MRE > 5% の機種（EPYC 7543）は平均で代わりにする
不老・弐はもともと 4096 だけなので 3 つとも同じ。
評価は c_tau_compare.py と同じ（T0・T1・T3、LOAO の a）。
出力：data/e_size4096_beta.csv、data/e_size4096_summary.csv、data/e_size4096_by_cond.csv
"""

from __future__ import annotations

import numpy as np
import pandas as pd

import common
import c_tau_compare as ctc
from common import CFG13, DATA, FLOW2_CFG, curves


def tables():
    c = pd.read_csv(DATA / "a_beta_curves.csv")
    c = c[(c.how == "nb8") & c.source.str.startswith("ssrfb")]
    t = pd.read_csv(DATA / "a_beta_arch.csv")
    t = t[t.how == "nb8"].set_index("arch")
    mean_b = t.beta_mean_used.to_dict()
    mean_a = t.A_mean_used.to_dict()
    s = c[c["size"] == 4096].set_index("arch")
    out = {"mean": (mean_b, mean_a),
           "s4096": (s.beta.to_dict(), s.A.to_dict())}
    bx = {k: (s.beta[k] if s.used[k] else mean_b[k]) for k in s.index}
    ax = {k: (s.A[k] if s.used[k] else mean_a[k]) for k in s.index}
    out["s4096x"] = (bx, ax)
    rows = [dict(arch=k, beta_mean=mean_b[k], beta_4096=s.beta[k], mre_4096=s.mre[k],
                 diff_pct=(s.beta[k] / mean_b[k] - 1) * 100) for k in s.index]
    return out, pd.DataFrame(rows)


def main():
    opts, btab = tables()
    btab.to_csv(DATA / "e_size4096_beta.csv", index=False, float_format="%.4g")
    print(btab.to_string(index=False, float_format="%.1f"))
    q0 = curves()
    allrows = []
    for name, (bmap, amap) in opts.items():
        common.beta_table = lambda how, b=bmap, a=amap: (b, a)   # t_model が読む β・A を差し替える
        q = q0.copy()
        q["tm"] = common.t_model(q, name)
        s13 = q[q.config.isin(CFG13)]
        a1 = ctc.fit_a(s13)
        a3, _ = ctc.fit_a_c0(s13)
        for cfg, g in q.groupby("config"):
            p = g.p.iloc[0]
            base = dict(beta=name, config=cfg, p=p)
            for r in ctc.evaluate(g, g.tm):
                allrows.append({**base, "form": "T0", **r})
            aa1 = a1 if cfg == FLOW2_CFG else ctc.fit_a(s13[s13.config != cfg])
            for r in ctc.evaluate(g, g.tm + aa1 * p * g.tasks * 1e-6):
                allrows.append({**base, "form": "T1", **r})
            aa3 = a3 if cfg == FLOW2_CFG else ctc.fit_a_c0(s13[s13.config != cfg])[0]
            for r in ctc.evaluate(g, g.tm + aa3 * p * g.tasks * 1e-6):
                allrows.append({**base, "form": "T3", "a": aa3, **r})
        print(name, "a(T1) =", round(a1, 4), "a(T3) =", round(a3, 4))
    d = pd.DataFrame(allrows)
    d.to_csv(DATA / "e_size4096_by_cond.csv", index=False, float_format="%.4g")
    grp = {"57条件": d.config != FLOW2_CFG, "p≤12": d.p <= 12,
           "EPYC7543": d.config == "epyc_s1_smt-off", "EPYC7702": d.config == "aoba-b_s1_smt-off",
           "不老・弐": d.config == FLOW2_CFG}
    s = []
    for (b, f), g in d.groupby(["beta", "form"]):
        for gn, m in grp.items():
            x = g[m.loc[g.index]]
            s.append(dict(beta=b, form=f, group=gn, n=len(x), perf_mean=x.perf.mean(), perf_min=x.perf.min(),
                          below95=int((x.perf < 0.95).sum())))
    s = pd.DataFrame(s)
    s.to_csv(DATA / "e_size4096_summary.csv", index=False, float_format="%.4g")
    pd.set_option("display.width", 200)
    print(s.pivot_table(index=["group", "form"], columns="beta", values=["perf_mean", "below95"]).round(3).to_string())
    # 機種ごとに性能比が変わった条件
    w = d[d.form == "T3"].pivot_table(index=["config", "size"], columns="beta", values="perf")
    w = w[(w["s4096"] - w["mean"]).abs() > 0.005]
    print(w.round(3).to_string())


if __name__ == "__main__":
    main()
