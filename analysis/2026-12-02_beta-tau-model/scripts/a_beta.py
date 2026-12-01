"""a：β の決め方を機種ごとに並べる（DTSMQR 1コア）。

計測（raw/ssrfb、NoFlush、threads = 1）は io.load_ssrfb() をそのまま使う。
1. (node, size, nb, ib) で 5 回を平均（beta_from_ssrfb と同じ）
2. 曲線を2通り作る
   - nb8   : ib = nb/8 の断面（kurzak.ib_rule_slice、nb ≥ 64。これまでの手続き）
   - maxib : 各 nb で ib について最大（nb ≥ 64。QR の集計と同じ ib の選び方。
             ib の格子は ssrfb・QR とも 8〜nb/2 の 4 刻みで同じ）
3. kurzak.fit_E で (A, β)。nb 64〜512（i5-8500 の 4096 だけ格子が 768 まである → 512 で切った値も出す）
4. 機種でまとめる：MRE ≤ 5% の曲線の平均（これまで）／中央値／全曲線の平均

EPYC 7543 gomp（12-01 の kernel-bench、size 4096、方法 B、5回）は
analysis/2026-12-01_kernel-bench-epyc-gomp/data/a_grid.csv から同じ2通りを作る
（代表値は 12-01 と同じ「回ごとの median の中央値」t_rep。ib ≥ 8 に絞った maxib も出す）。

出力：data/a_beta_curves.csv（曲線ごと）、data/a_beta_arch.csv（機種ごと）
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from tileqr_data import io, kurzak  # noqa: E402

DATA = OUT / "data"
DATA.mkdir(exist_ok=True)
GOMP = ROOT / "analysis/2026-12-01_kernel-bench-epyc-gomp/data/a_grid.csv"


def curve(a, how, nb_max=512, qrib=None):
    a = a[(a.nb >= 64) & (a.nb <= nb_max)]
    if how in ("nb8", "nb5", "nb4"):
        sl = kurzak.ib_rule_slice(a, rho={"nb8": 8.0, "nb5": 5.0, "nb4": 4.0}[how])
        return sl.nb.to_numpy(float), sl.GFlops.to_numpy(float), sl.ib.to_numpy(float)
    if how == "allpts":   # ib を区別せず、計測した全点（nb 64〜512）に当てはめる
        return a.nb.to_numpy(float), a.GFlops.to_numpy(float), a.ib.to_numpy(float)
    if how == "qrib":     # 各 nb で、タイル QR が選んだ ib（MaxIB）の点
        m = a.merge(qrib, on=["nb", "ib"])
        m = m.sort_values("nb")
        return m.nb.to_numpy(float), m.GFlops.to_numpy(float), m.ib.to_numpy(float)
    i = a.groupby("nb")["GFlops"].idxmax()
    sl = a.loc[i].sort_values("nb")
    return sl.nb.to_numpy(float), sl.GFlops.to_numpy(float), sl.ib.to_numpy(float)


def fitrow(nb, y, ib):
    A, beta = kurzak.fit_E(nb, y)
    mre = float(np.mean(np.abs(A * nb / (nb + beta) / y - 1)))
    return dict(A=A, beta=beta, mre=mre, n=len(nb), nb_max=nb.max(),
                ib_over_nb_med=float(np.median(ib / nb)))


def qr_best_ib():
    """タイル QR の best ib（5 回平均 → 各 nb で最大。load_qr_curves と同じ）を arch・size ごとに。
    1 ソケット・HT 無効の構成だけ（aoba-b は s1）。"""
    machines = io.load_machines()
    q = io.load_sweeps()
    q = q[q.config.str.endswith("_s1_smt-off")]
    qa = q.groupby(["config", "size", "nb", "ib"], as_index=False, observed=True)["GFlops"].mean()
    qb = qa.loc[qa.groupby(["config", "size", "nb"], observed=True)["GFlops"].idxmax()]
    qb["arch"] = qb.config.map(lambda c: machines["configs"][c]["arch"])
    return qb[["arch", "size", "nb", "ib"]]


def main():
    machines = io.load_machines()
    s = io.load_ssrfb()
    qb = qr_best_ib()
    rows = []
    for (node, size), g in s.groupby(["node", "size"]):
        a = g.groupby(["nb", "ib"], as_index=False)["GFlops"].mean()
        arch = machines["nodes"][node]["arch"]
        for how in ("nb8", "nb5", "nb4", "maxib", "allpts", "qrib"):
            qi = None
            if how == "qrib":
                # 同じ size の QR の ib。不老・弐は DTSMQR が 4096 だけなので QR の 4096 の ib
                qi = qb[(qb.arch == arch) & (qb["size"] == size)][["nb", "ib"]]
                if qi.empty:
                    continue
            nb, y, ib = curve(a, how, qrib=qi)
            rows.append(dict(source="ssrfb(NoFlush)", node=node, arch=arch, size=size, how=how,
                             **fitrow(nb, y, ib)))
    # EPYC 7543 gomp（12-01 kernel-bench）
    k = pd.read_csv(GOMP)
    k = k[k.kernel == "dtsmqr"].copy()
    flop = 4.0 * k.nb**3  # DTSMQR 1回の演算量（GFLOP/s の列と同じか確かめる）
    assert np.allclose(flop / k.t_rep / 1e9, k.gflops, rtol=1e-4), "gflops 列の定義が違う"
    k = k.rename(columns={"gflops": "GFlops"})[["nb", "ib", "GFlops"]]
    for how, sub, lab in (("nb8", k, "nb8"), ("nb5", k, "nb5"), ("nb4", k, "nb4"), ("allpts", k[k.ib >= 8], "allpts"),
                          ("maxib", k, "maxib(ib≥4)"),
                          ("maxib", k[k.ib >= 8], "maxib")):
        nb, y, ib = curve(sub, how)
        rows.append(dict(source="kernel-bench(gomp,12-01)", node="epyc", arch="epyc-7543-gomp",
                         size=4096, how=lab, **fitrow(nb, y, ib)))
    c = pd.DataFrame(rows)
    c["used"] = c.mre <= 0.05
    c.to_csv(DATA / "a_beta_curves.csv", index=False, float_format="%.5g")

    out = []
    for (arch, how), g in c.groupby(["arch", "how"]):
        u = g[g.used]
        out.append(dict(arch=arch, how=how, nodes=",".join(sorted(set(g.node))),
                        sizes=",".join(str(x) for x in sorted(g["size"])),
                        n_used=len(u), sizes_dropped=",".join(str(x) for x in g[~g.used]["size"]),
                        beta_mean_used=u.beta.mean(), beta_median_used=u.beta.median(),
                        beta_mean_all=g.beta.mean(), beta_min=g.beta.min(), beta_max=g.beta.max(),
                        A_mean_used=u.A.mean(), A_mean_all=g.A.mean(), mre_med=g.mre.median(), mre_max_used=u.mre.max(),
                        ib_over_nb_med=g.ib_over_nb_med.median()))
    t = pd.DataFrame(out)
    t.to_csv(DATA / "a_beta_arch.csv", index=False, float_format="%.5g")
    pd.set_option("display.width", 250)
    print(t.drop(columns=["nodes"]).to_string(index=False, float_format="%.1f"))


if __name__ == "__main__":
    main()
