"""b：β の決め方を変えると、当てはめなしのモデル（τ なし）の予測 nb と性能比がどう変わるか（相談の材料）。

予測 nb = argmax_nb E_カーネル·E_並列 = nb/(nb+β) · 1/(1+(√7.5·√p·nb/size)²)（実測の格子の上）
性能比 = 実測(予測 nb) ÷ 実測の最高
QR の実測：13 構成（HT 無効・1 ソケット、57 条件）は kurzak.load_qr_curves（12-02 に直した derived、除外なし）。
不老・弐は trial-aggregation-check の各点の最大（e_flow2_curves.csv の max）。
β：a_beta_arch.csv の 4 通り（nb8/maxib × 平均/中央値。いずれも MRE ≤ 5% の曲線）。
出力：data/b_beta_effect.csv（条件ごと）、data/b_beta_effect_summary.csv
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from tileqr_data import kurzak  # noqa: E402

DATA = OUT / "data"
FLOW2 = ROOT / "analysis/2026-12-02_trial-aggregation-check/data/e_flow2_curves.csv"
C = np.sqrt(7.5)
CFG13 = ["aoba-b_s1_smt-off", "calc_s1_smt-off", "dogwood_s1_smt-off", "epyc_s1_smt-off",
         "i3-10100_s1_smt-off", "i3-7100_s1_smt-off", "i3-8100_s1_smt-off", "i5-7400_s1_smt-off",
         "i5-8500_s1_smt-off", "i5-9600_s1_smt-off", "i7-7700_s1_smt-off", "ryzen5-7400f_s1_smt-off",
         "xeon-e3-1220v3_s1_smt-off"]


def curves():
    c = kurzak.load_qr_curves(exclude_config=(), exclude_points=())
    c = c[c.config.isin(CFG13)][["config", "arch", "p", "size", "nb", "GFlops"]]
    # STATUS の 57 条件に合わせる（dogwood の 16384 は eta_eff.csv の後に入った条件なので外す）
    c = c[~((c.config == "dogwood_s1_smt-off") & (c["size"] == 16384))]
    f = pd.read_csv(FLOW2)[["size", "nb", "max"]].rename(columns={"max": "GFlops"})
    f = f.assign(config="flow2-t1_s1_smt-off", arch="flow2-t1", p=192.0)
    return pd.concat([c, f], ignore_index=True)


def main():
    q = curves()
    t = pd.read_csv(DATA / "a_beta_arch.csv")
    opts = {}
    for how in ("nb8", "maxib"):
        for agg, col in (("mean", "beta_mean_used"), ("median", "beta_median_used")):
            opts[f"{how}_{agg}"] = t[t.how == how].set_index("arch")[col].to_dict()
    rows = []
    for (cfg, size), g in q.groupby(["config", "size"]):
        g = g.sort_values("nb")
        nb, G, p, arch = g.nb.to_numpy(float), g.GFlops.to_numpy(float), g.p.iloc[0], g.arch.iloc[0]
        eta = 1.0 / (1.0 + (C * np.sqrt(p) * nb / size) ** 2)
        r = dict(config=cfg, p=p, size=size, nb_opt=int(nb[np.argmax(G)]))
        for name, bmap in opts.items():
            b = bmap[arch]
            i = int(np.argmax(nb / (nb + b) * eta))
            r[f"beta_{name}"] = b
            r[f"nb_{name}"] = int(nb[i])
            r[f"perf_{name}"] = G[i] / G.max()
        rows.append(r)
    d = pd.DataFrame(rows)
    d.to_csv(DATA / "b_beta_effect.csv", index=False, float_format="%.4g")
    grp = {"57 条件（13 構成）": d.config != "flow2-t1_s1_smt-off",
           "p ≤ 12（11 構成）": d.p <= 12,
           "EPYC 7543・7702": d.config.isin(["epyc_s1_smt-off", "aoba-b_s1_smt-off"]),
           "不老・弐（4）": d.config == "flow2-t1_s1_smt-off"}
    s = []
    for gname, m in grp.items():
        for name in opts:
            x = d[m][f"perf_{name}"]
            s.append(dict(group=gname, beta=name, n=int(m.sum()), mean=x.mean(), min=x.min(),
                          below95=int((x < 0.95).sum())))
    s = pd.DataFrame(s)
    s.to_csv(DATA / "b_beta_effect_summary.csv", index=False, float_format="%.4g")
    print(s.to_string(index=False, float_format="%.3f"))
    print(d[["config", "size", "nb_opt", "nb_nb8_mean", "perf_nb8_mean", "nb_maxib_median", "perf_maxib_median"]]
          .to_string(index=False, float_format="%.3f"))


if __name__ == "__main__":
    main()
