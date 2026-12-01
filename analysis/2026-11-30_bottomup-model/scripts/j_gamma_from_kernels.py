"""
j：計算のずれ γ（perf の計算 ÷ β の予測）を、カーネルごとの遅さ（a の推定、size 4096 の perfg）と
演算量の割合だけで説明できるかを見る。γ_k ＝ Σ（カーネルの β の時間の割合 × そのカーネルの 実測/予測）。
遅さは nb 64 は nb 64 の値、nb ≥ 96 は nb 128 の値（DTSMQR 1.236・1.285、DORMQR 1.945・2.481、DTSQRT 1.862・2.336、DGEQRT ＝ DTSQRT）
入力：data/i_comp_wait.csv（γ）。出力：data/j_gamma_from_kernels.csv
"""
import sys
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "2026-11-17_dag-parallelism/scripts"))
import common as dc  # noqa
OUT = Path(__file__).resolve().parents[1] / "data"
R = {64: {dc.TSMQR: 1.236, dc.ORMQR: 1.945, dc.TSQRT: 1.862, dc.GEQRT: 1.862},
     128: {dc.TSMQR: 1.285, dc.ORMQR: 2.481, dc.TSQRT: 2.336, dc.GEQRT: 2.336}}
rows = []
for _, r in pd.read_csv(OUT / "i_comp_wait.csv").iterrows():
    size, nb = int(r["size"]), int(r.nb)
    kind, fl, by, pr = dc.build_dag(size, nb)
    w = dc.weights(fl, by, nb, 60.09, 184.3)
    rr = R[64 if nb == 64 else 128]
    sh = {k: w[kind == k].sum() / w.sum() for k in rr}
    g = sum(sh[k] * rr[k] for k in rr)
    rows.append(dict(size=size, nb=nb, panel_share=1 - sh[dc.TSMQR], gamma_meas=r.gamma, gamma_kernels=g,
                     unexplained=r.gamma / g))
df = pd.DataFrame(rows)
df.round(3).to_csv(OUT / "j_gamma_from_kernels.csv", index=False)
print(df.round(2).to_string(index=False))
