"""d_spread_by_config.py — 機種（config）× size ごとに、同じ (nb, ib) の 5 回のばらつきを出す。

入力：derived/qr_sweep.parquet（HT 無効・1 ソケットと AOBA s2・calc s2）、
      参考に EPYC 7543 gomp の検算なしの size 1024（~/Download/epyc/bench-gomp_testn_20261202/、b_ と同じ 5 本）
対象：5 回そろった点だけ。遅れの割合は nb ≥ 96（b_ と同じ。nb が小さい側は時間が長く ms の基準が合わないため）
時間 t = flops ÷ GFlops（flops は a_・b_ と同じ 4/3·n³ + 2·n² + 14/3·n）。ex ＝ t − その点の 5 回の最短

出力：
  data/d_spread_by_config.csv   CV の中央値（全 nb）、ex > 6 ms と ex/最短 > 10% の割合、ex の区間ごとの割合、
                                「回」ごとの水準の差（AOBA・不老・弐はノードの差）
  data/d_ex_hist.csv            ex/最短 の区間ごとの割合（2 つの水準を見る）
  fig_d_ex_hist.png             ex/最短 の分布（機種ごと、size を重ねる）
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
GOMP = Path.home() / "Download/epyc/bench-gomp_testn_20261202/epyc_s1_smt-off_gomp"
fl = lambda n: 4 / 3 * n**3 + 2 * n**2 + 14 / 3 * n

df = pd.read_parquet(ROOT / "derived/qr_sweep.parquet")
df = df[df.config.str.contains("_s1_") & df.config.str.endswith("smt-off")
        | df.config.isin(["aoba-b_s2_smt-off", "calc_s2_smt-off"])].copy()
df["trial"] = df.source_file.astype(str) + "#" + df.rep.astype(str)
df["config"] = df.config.astype(str)

fs = sorted(f for f in glob.glob(str(GOMP / "epyc-gomp_size1024_*.csv")) if f[-5].isdigit())
g = pd.concat([pd.read_csv(f).assign(trial=Path(f).name) for f in fs])
g["config"] = "epyc-gomp-testn (ref)"
df = pd.concat([df[["config", "size", "nb", "ib", "GFlops", "trial"]],
                g[["config", "size", "nb", "ib", "GFlops", "trial"]]], ignore_index=True)
df["t_ms"] = fl(df["size"]) / df.GFlops / 1e6

REL_EDGES = [0, 0.01, 0.02, 0.05, 0.10, 0.20, 0.50, 1.0, np.inf]
MS_EDGES = [0, 1, 6, 15, np.inf]
rows, hist = [], []
for (cfg, s), x in df.groupby(["config", "size"]):
    p = x.pivot_table(index=["nb", "ib"], columns="trial", values="t_ms", aggfunc="mean")
    p = p.dropna(thresh=5)
    if p.shape[1] > 5:   # calc_s2 4096 のように 6 本目がある点は、5 回そろった列だけ
        p = p.loc[:, p.notna().sum() >= len(p) * 0.9].dropna()
    cv = (p.std(axis=1) / p.mean(axis=1)).median()
    big = p[p.index.get_level_values("nb") >= 96]
    tmin = big.min(axis=1)
    ex = big.sub(tmin, axis=0)
    rel = ex.div(tmin, axis=0)
    exv, relv = ex.values.ravel(), rel.values.ravel()
    exv, relv = exv[~np.isnan(exv)], relv[~np.isnan(relv)]
    h_ms, _ = np.histogram(exv, MS_EDGES)
    h_rel, _ = np.histogram(relv, REL_EDGES)
    # 回ごとの水準：点ごとの平均に対する比の中央値（11-04 の trial_level と同じ考え方、時間で）
    lvl = p.div(p.mean(axis=1), axis=0).median()
    rows.append(dict(
        config=cfg, size=s, trials=p.shape[1], points=len(p), points_nb_ge_96=len(big),
        tmin_median_ms=round(float(tmin.median()), 2),
        cv_median_pct=round(float(cv) * 100, 2),
        ex_gt_6ms=round(float((exv > 6).mean()), 3),
        rel_gt_10pct=round(float((relv > 0.10).mean()), 3),
        rel_gt_5pct=round(float((relv > 0.05).mean()), 3),
        **{f"ms_{a:g}_{b:g}": round(c / len(exv), 3) for a, b, c in zip(MS_EDGES[:-1], MS_EDGES[1:], h_ms)},
        trial_level_min=round(float(lvl.min()), 4), trial_level_max=round(float(lvl.max()), 4),
    ))
    for a, b, c in zip(REL_EDGES[:-1], REL_EDGES[1:], h_rel):
        hist.append(dict(config=cfg, size=s, rel_from=a, rel_to=b, frac=round(c / len(relv), 4)))

res = pd.DataFrame(rows)
res.to_csv(OUT / "d_spread_by_config.csv", index=False)
hh = pd.DataFrame(hist)
hh.to_csv(OUT / "d_ex_hist.csv", index=False)

# 図：ex/最短 の分布（対数の区間）。2 つの水準があれば、0 付近と離れた所に山が2つ出る
cfgs = list(res.config.unique())
ncol = 4
nrow = int(np.ceil(len(cfgs) / ncol))
fig, axes = plt.subplots(nrow, ncol, figsize=(4 * ncol, 2.6 * nrow), sharex=True)
bins = np.logspace(-3, 0.5, 40)
for ax, cfg in zip(axes.ravel(), cfgs):
    for s, x in df[df.config == cfg].groupby("size"):
        p = x.pivot_table(index=["nb", "ib"], columns="trial", values="t_ms", aggfunc="mean").dropna(thresh=5)
        p = p.loc[:, p.notna().sum() >= len(p) * 0.9].dropna()
        p = p[p.index.get_level_values("nb") >= 96]
        tmin = p.min(axis=1)
        r = p.sub(tmin, axis=0).div(tmin, axis=0).values.ravel()
        r = r[r > 0]
        ax.hist(r, bins=bins, histtype="step", density=True, label=str(s))
    ax.set_xscale("log")
    ax.set_title(cfg, fontsize=9)
    ax.legend(fontsize=6)
for ax in axes.ravel()[len(cfgs):]:
    ax.axis("off")
for ax in axes[-1]:
    ax.set_xlabel("(t - t_min) / t_min", fontsize=8)
fig.suptitle("Same (nb, ib), 5 runs: delay from the fastest run (nb >= 96, fastest run excluded)", fontsize=10)
fig.tight_layout()
fig.savefig(BASE / "fig_d_ex_hist.png", dpi=110)

pd.set_option("display.width", 250)
print(res.to_string(index=False))
