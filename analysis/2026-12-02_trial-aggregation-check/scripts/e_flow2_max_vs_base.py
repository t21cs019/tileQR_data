"""e_flow2_max_vs_base.py — 不老・弐（p = 192）の速い水準を「各点の最大（最短時間）」にしたときの曲線を、
今の base（11-11 のスライド・STATUS の値）と 5 回の平均に並べる（12-02 の決定の影響を見るため）。

入力：raw/qr_sweep/flow2-t1_s1_smt-off/*.csv（各 size 5 本）
      analysis/2026-11-11_flow2-curves/data/curves.csv の "flow2 p=192 base" と "flow2 p=192 mean"（写すだけ）
集計：各点の最大 ＝ (nb, ib) ごとに 5 回の GFlops の最大 → 各 nb で ib の最大（mean5 も同じ順）
出力：data/e_flow2_curves.csv（size, nb, max, base, mean5）
      data/e_flow2_optima.csv（size, 集計, 最適 nb, GFlops, 5% 以内の nb の範囲）
      data/e_flow2_allslow.csv（nb の帯ごとの、5 回とも遅い水準の点の割合。ex は各点の最短から、
                               遅いの判定は base から 6 ms 超 ＝ report C の定義。base が当てになる範囲だけ）
      fig_e_flow2_max_vs_base.png
"""
from pathlib import Path
import glob
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "data"

d = pd.concat([pd.read_csv(f).assign(rep=i % 5) for i, f in
               enumerate(sorted(glob.glob(str(ROOT / "raw/qr_sweep/flow2-t1_s1_smt-off/*.csv"))))])
pt = d.groupby(["size", "nb", "ib"]).GFlops.agg(["max", "mean", "count"]).reset_index()
assert (pt["count"] == 5).all()
cur = pt.groupby(["size", "nb"]).agg(max=("max", "max"), mean5=("mean", "max")).reset_index()

cv = pd.read_csv(ROOT / "analysis/2026-11-11_flow2-curves/data/curves.csv")
b = cv[cv.series == "flow2 p=192 base"][["size", "nb", "GFlops"]].rename(columns={"GFlops": "base"})
m11 = cv[cv.series == "flow2 p=192 mean"][["size", "nb", "GFlops"]].rename(columns={"GFlops": "mean5_1111"})
cur = cur.merge(b, on=["size", "nb"], how="left").merge(m11, on=["size", "nb"], how="left")
cur.round(3).to_csv(OUT / "e_flow2_curves.csv", index=False)


def band(s: pd.DataFrame, col: str):
    s = s.dropna(subset=[col]).sort_values("nb").reset_index(drop=True)
    i = s[col].idxmax()
    ok = s[col] >= 0.95 * s[col].max()
    lo = hi = i
    while lo > 0 and ok[lo - 1]:
        lo -= 1
    while hi < len(s) - 1 and ok[hi + 1]:
        hi += 1
    return int(s.nb[i]), round(float(s[col][i]), 1), int(s.nb[lo]), int(s.nb[hi])


rows = []
for s, x in cur.groupby("size"):
    for col in ["max", "base", "mean5"]:
        nb, gf, lo, hi = band(x, col)
        rows.append(dict(size=s, agg=col, nb_opt=nb, gflops=gf, nb_lo95=lo, nb_hi95=hi))
opt = pd.DataFrame(rows)
opt.to_csv(OUT / "e_flow2_optima.csv", index=False)

# 曲線の比：max / base（nb の帯ごとの中央値）。max が base より上にいるか下にいるか
cur["max_over_base"] = cur["max"] / cur["base"]
cur["max_over_mean5"] = cur["max"] / cur["mean5"]
bands = [(32, 64), (64, 96), (96, 160), (160, 256), (256, 513)]
r2 = []
for s, x in cur.groupby("size"):
    for lo, hi in bands:
        y = x[(x.nb >= lo) & (x.nb < hi)]
        r2.append(dict(size=s, nb_from=lo, nb_to=hi - 1,
                       max_over_base_median=round(float(y.max_over_base.median()), 3),
                       max_over_mean5_median=round(float(y.max_over_mean5.median()), 3),
                       # 曲線のぎざぎざ：隣の nb との比の |log| の中央値
                       rough_max=round(float(np.abs(np.diff(np.log(y["max"].values))).mean()), 4) if len(y) > 2 else np.nan,
                       rough_base=round(float(np.abs(np.diff(np.log(y["base"].dropna().values))).mean()), 4) if len(y) > 2 else np.nan))
r2 = pd.DataFrame(r2)
r2.to_csv(OUT / "e_flow2_ratio_by_nb.csv", index=False)

fig, axes = plt.subplots(1, 4, figsize=(16, 3.6))
for ax, (s, x) in zip(axes, cur.groupby("size")):
    for col, c in [("max", "C3"), ("base", "C0"), ("mean5", "C7")]:
        ax.plot(x.nb, x[col], color=c, lw=1, label=col)
    ax.axvline({1024: 96, 2048: 96, 4096: 160, 8192: 192}[s], color="k", ls=":", lw=0.8)
    ax.set_title(f"flow2 p=192 size {s}")
    ax.set_xlabel("nb")
axes[0].set_ylabel("GFlops (best ib)")
axes[0].legend(fontsize=8)
fig.tight_layout()
fig.savefig(BASE / "fig_e_flow2_max_vs_base.png", dpi=110)

pd.set_option("display.width", 200)
print(opt.to_string(index=False))
print(r2.to_string(index=False))
chk = cur.dropna(subset=["mean5_1111"])
print("mean5 vs 11-11 mean: max abs diff", float((chk.mean5 - chk.mean5_1111).abs().max()))
