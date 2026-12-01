"""c：E 形 GFLOP/s ≈ A·nb/(nb+β) の当てはめ（kurzak.fit_E、相対残差の最小二乗。analysis/2026-11-11_flow2-dtsmqr-1core と同じ関数）。
主：DTSMQR の best ib の曲線（代表値 = 5回の median の中央値）、nb 64〜512（過去の手続きと同じ nb ≥ 64）。
並べるもの：回ごとの当てはめ（各回で best ib を決める）、ib = nb/8 の断面（過去の beta_from_ssrfb の手続き。kurzak.ib_rule_slice）、
nb の範囲への感度、8 の倍数の nb だけ・それ以外だけ、ib の上端（nb/2）に当たらない nb だけ。ほかの3カーネルは参考。
出力 data/c_fits.csv, data/c_curves.csv, fig_fit.png"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
import pandas as pd

from common import DATA, KERNELS, OUT, REF_IOMP, REPS, fit, flops, kurzak, setup_plot  # noqa: E402

pd.set_option("display.width", 240)
g = pd.read_csv(DATA / "a_grid.csv")
bi = pd.read_csv(DATA / "b_bestib.csv")

fits, curves = [], []


def add(kernel, curve_name, subset, nb, y, rep="rep"):
    f = fit(nb, y)
    fits.append(dict(kernel=kernel, curve=curve_name, subset=subset, rep=rep, nb_min=int(min(nb)), nb_max=int(max(nb)), **f))
    return f


for k in KERNELS:
    s = bi[bi.kernel == k].sort_values("nb")
    m64 = s.nb >= 64
    f = add(k, "best ib", "nb 64-512", s.nb[m64], s.gflops[m64])
    c = s[["kernel", "nb", "best_ib", "gflops"]].assign(curve="best ib")
    c["fit"] = f["A"] * c.nb / (c.nb + f["beta"])
    curves.append(c.rename(columns={"best_ib": "ib"}))
    add(k, "best ib", "nb 32-512", s.nb, s.gflops)
    # 回ごと（各回で best ib を決める）
    gk = g[g.kernel == k]
    for r in REPS:
        t = gk.groupby("nb")[f"med_r{r}"].min()
        t = t[t.index >= 64]
        add(k, "best ib", "nb 64-512", t.index, flops(k, t.index) / t.to_numpy() / 1e9, rep=f"r{r}")
    # ib = nb/8 の断面（過去の手続き）
    a = gk[["nb", "ib", "gflops"]].rename(columns={"gflops": "GFlops"})
    sl = kurzak.ib_rule_slice(a, rho=8.0)
    f8 = add(k, "ib=nb/8", "nb 64-512", sl.nb, sl.GFlops)
    c8 = sl.rename(columns={"GFlops": "gflops"}).assign(kernel=k, curve="ib=nb/8")
    c8["fit"] = f8["A"] * c8.nb / (c8.nb + f8["beta"])
    curves.append(c8)
    if k == "dtsmqr":
        for lo, hi in [(64, 256), (96, 512), (128, 512), (64, 508)]:
            mm = (s.nb >= lo) & (s.nb <= hi)
            add(k, "best ib", f"nb {lo}-{hi}", s.nb[mm], s.gflops[mm])
        mm = m64 & (s.nb % 8 == 0)
        add(k, "best ib", "nb 64-512, 8の倍数", s.nb[mm], s.gflops[mm])
        mm = m64 & (s.nb % 8 != 0)
        add(k, "best ib", "nb 64-512, 8の倍数以外", s.nb[mm], s.gflops[mm])
        mm = m64 & ~s.at_top
        add(k, "best ib", "nb 64-512, 上端に当たらない nb", s.nb[mm], s.gflops[mm])

F = pd.DataFrame(fits)
F.to_csv(DATA / "c_fits.csv", index=False, float_format="%.6g")
C = pd.concat(curves, ignore_index=True)
C["rel_resid"] = C.gflops / C.fit - 1
C.to_csv(DATA / "c_curves.csv", index=False, float_format="%.6g")

main = F[F.rep == "rep"]
print(main[["kernel", "curve", "subset", "A", "beta", "mre", "max_abs", "n"]].round(4).to_string())
per = F[F.rep != "rep"].groupby(["kernel", "curve"]).agg(A_min=("A", "min"), A_max=("A", "max"), b_min=("beta", "min"),
                                                         b_max=("beta", "max"), mre_min=("mre", "min"), mre_max=("mre", "max"))
print(per.round(4).to_string())

plt = setup_plot()
fig, axs = plt.subplots(2, 4, figsize=(17, 7), sharex=True, gridspec_kw=dict(height_ratios=[3, 1.4]))
for j, k in enumerate(KERNELS):
    for cv, col in [("best ib", "#d62728"), ("ib=nb/8", "#1f77b4")]:
        c = C[(C.kernel == k) & (C.curve == cv)]
        f = main[(main.kernel == k) & (main.curve == cv) & (main.subset == "nb 64-512")].iloc[0]
        axs[0, j].plot(c.nb, c.gflops, ".", ms=3, color=col, label=f"{cv}（実測）")
        nb = np.linspace(32, 512, 200)
        axs[0, j].plot(nb, f.A * nb / (nb + f.beta), "-", lw=1, color=col,
                       label=f"当てはめ nb≥64：A={f.A:.1f}, β={f.beta:.0f}, MRE {100 * f.mre:.1f}%")
        cc = c[c.nb >= 64]
        axs[1, j].plot(cc.nb, 100 * cc.rel_resid, ".-", ms=2, lw=0.5, color=col)
    if k == "dtsmqr":
        nb = np.linspace(32, 512, 200)
        axs[0, j].plot(nb, REF_IOMP["A"] * nb / (nb + REF_IOMP["beta"]), "--", color="gray", lw=1,
                       label=f"参考・別の構成（iomp・NoFlush）A={REF_IOMP['A']}, β={REF_IOMP['beta']}")
    axs[0, j].set(title=k + ("（主）" if k == "dtsmqr" else "（参考）"), ylabel="GFLOP/s")
    axs[0, j].legend(fontsize=7, loc="lower right")
    axs[1, j].axhline(0, color="k", lw=0.5)
    axs[1, j].set(xlabel="nb", ylabel="実測/当てはめ − 1 [%]")
    for a in axs[:, j]:
        a.grid(alpha=0.3)
fig.suptitle("E 形の当てはめ（EPYC 7543 gomp、1コア、size 4096、代表値 = 5回の median の中央値）", fontsize=10)
fig.tight_layout()
fig.savefig(OUT / "fig_fit.png")
