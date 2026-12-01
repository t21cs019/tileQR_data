"""
b：perf の計算の時間（OpenBLAS の計算＋core_blas）と、β から出した計算時間 W/(A·E(nb)) の比。
EPYC 7543・p = 32・過去の最適な ib。libgomp を主（11-30 に libgomp でそろえると決めた）、libiomp5 は参考。
入力：2026-11-24_epyc-libgomp/data/e_perf.csv（3回の中央値）
出力：data/b_compute_ratio.csv
"""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parents[1] / "data"
A, BETA = 60.09e9, 184.3
d = pd.read_csv(ROOT / "2026-11-24_epyc-libgomp/data/e_perf.csv")
rows = []
for _, r in d.iterrows():
    pT = r.p * r.T_perf_med
    s = lambda c: r[c] / 100 * pT
    pred = 4 / 3 * r["size"] ** 3 / (A * r.nb / (r.nb + BETA))
    comp = s("blas_compute") + s("core_blas")
    omp = s("omp_task") + s("omp_other") + s("omp_wait") + s("omp_fwd")
    rows.append(dict(rt=r.rt, size=r["size"], nb=r.nb, pT=pT, pred_s=pred, compute_s=comp,
                     ratio=comp / pred, table_s=s("blas_alloc"), omp_s=omp, offcpu_s=s("offcpu"),
                     rest_s=pT - comp - s("blas_alloc") - omp - s("offcpu")))
df = pd.DataFrame(rows).sort_values(["rt", "size", "nb"])
df.to_csv(OUT / "b_compute_ratio.csv", index=False)
print(df.round(3).to_string(index=False))
print(df.pivot_table(index=["rt", "size"], columns="nb", values="ratio").round(2))
