"""d：DTSMQR 1コアの best ib と、タイル QR の best ib（MaxIB）はどのくらい同じか。

QR：io.load_sweeps を (config, size, nb, ib) で 5 回平均 → 各 nb で GFlops 最大の ib（load_qr_curves と同じ手順）
DTSMQR：io.load_ssrfb を (node, size, nb, ib) で 5 回平均 → 各 nb で最大の ib。同じ arch・同じ size の曲線と組む
  （不老・弐の DTSMQR は 4096 だけなので、QR の全 size をその 4096 と組む）
比べる nb は 64〜512（β の当てはめと同じ）。13 構成（57 条件）＋不老・弐（QR は 5 回平均。各点の最大は ib を持たないため）
指標：ib が一致する割合、ib_QR / ib_DTSMQR、ib/nb の中央値、
      DTSMQR の性能で見た損失：DTSMQR(ib_QR) / DTSMQR(best)、DTSMQR(nb/8) / DTSMQR(best)
出力：data/d_ib_points.csv、data/d_ib_summary.csv
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from common import CFG13, DATA, FLOW2_CFG, ROOT  # noqa: F401
from tileqr_data import io


def main():
    machines = io.load_machines()
    q = io.load_sweeps()
    q = q[q.config.isin(CFG13 + [FLOW2_CFG])]
    q = q[~((q.config == "dogwood_s1_smt-off") & (q["size"] == 16384))]
    qa = q.groupby(["config", "size", "nb", "ib"], as_index=False, observed=True)["GFlops"].mean()
    qb = qa.loc[qa.groupby(["config", "size", "nb"], observed=True)["GFlops"].idxmax()]
    qb = qb[(qb.nb >= 64) & (qb.nb <= 512)].rename(columns={"ib": "ib_qr"})
    qb["arch"] = qb.config.map(lambda c: machines["configs"][c]["arch"])

    s = io.load_ssrfb()
    s["arch"] = s.node.map(lambda n: machines["nodes"][n]["arch"])
    sa = s.groupby(["arch", "size", "nb", "ib"], as_index=False)["GFlops"].mean()
    sb = sa.loc[sa.groupby(["arch", "size", "nb"])["GFlops"].idxmax()].rename(
        columns={"ib": "ib_k", "GFlops": "G_k_best"})

    rows = []
    for _, r in qb.iterrows():
        ksize = 4096 if r.arch == "flow2-t1" else r["size"]
        g = sa[(sa.arch == r.arch) & (sa["size"] == ksize) & (sa.nb == r.nb)].set_index("ib").GFlops
        if g.empty or r.ib_qr not in g.index:
            continue
        ib_k = int(g.idxmax())
        ib8 = int(g.index[np.argmin(np.abs(g.index - r.nb / 8))])
        rows.append(dict(config=r.config, size=r["size"], nb=r.nb, ib_qr=int(r.ib_qr), ib_k=ib_k, ib_nb8=ib8,
                         k_at_qr=g[r.ib_qr] / g.max(), k_at_nb8=g[ib8] / g.max(),
                         ksize=ksize))
    d = pd.DataFrame(rows)
    d.to_csv(DATA / "d_ib_points.csv", index=False, float_format="%.4g")

    def summ(x):
        return pd.Series(dict(
            n=len(x),
            same=(x.ib_qr == x.ib_k).mean(),
            within4=(abs(x.ib_qr - x.ib_k) <= 4).mean(),
            ratio_med=(x.ib_qr / x.ib_k).median(),
            ibqr_over_nb=(x.ib_qr / x.nb).median(),
            ibk_over_nb=(x.ib_k / x.nb).median(),
            qr_eq_nb8=(x.ib_qr == x.ib_nb8).mean(),
            k_at_qr_med=x.k_at_qr.median(), k_at_qr_min=x.k_at_qr.min(),
            k_at_nb8_med=x.k_at_nb8.median(), k_at_nb8_min=x.k_at_nb8.min()))

    t = d.groupby("config").apply(summ, include_groups=False)
    t.loc["(57 条件の全点)"] = summ(d[d.config != FLOW2_CFG])
    t.to_csv(DATA / "d_ib_summary.csv", float_format="%.4g")
    pd.set_option("display.width", 250)
    print(t.to_string(float_format="%.3f"))
    # nb 帯ごと
    d["band"] = pd.cut(d.nb, [63, 128, 256, 512], labels=["64-128", "132-256", "260-512"])
    print(d[d.config != FLOW2_CFG].groupby("band", observed=True).apply(summ, include_groups=False)
          .to_string(float_format="%.3f"))


if __name__ == "__main__":
    main()
