"""
f：DAG の模擬で、カーネルごとの誤差（速さの違い）を入れると全体の時間がどう変わるか。
EPYC 7543・p = 32・libgomp の 15 点のうち nb ≥ 64（12 点）。計算の合計は perf の量（c の C_meas）にそろえ、
その配り方だけを変えて模擬（fifo、WAR あり）の時間を比べる。
  U：一様（全カーネルを γ 倍。c の T_dag_gamma と同じ）
  K：カーネルごと。DTSMQR に対する相対の遅さ（a の推定、size 4096 の perfg）を使う。
     nb 64 は nb 64 の値（DORMQR 1.57、DTSQRT 1.51）、nb ≥ 96 は nb 128 の値（1.93、1.82）。DGEQRT は試料不足なので DTSQRT と同じとおく
  K3：感度。パネルのカーネル（DGEQRT・DTSQRT・DORMQR）を DTSMQR の 3 倍遅いとおく
出力：data/f_dag_kernel_weights.csv
"""
import sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "2026-11-17_dag-parallelism/scripts"))
import common as dc  # noqa
OUT = Path(__file__).resolve().parents[1] / "data"
A, BETA, P = 60.09, 184.3, 32
c = pd.read_csv(OUT / "c_existing_terms.csv").query("nb >= 64")
REL = {64: {dc.ORMQR: 1.945 / 1.236, dc.TSQRT: 1.862 / 1.236},
       128: {dc.ORMQR: 2.481 / 1.285, dc.TSQRT: 2.336 / 1.285}}
rows = []
for _, r in c.iterrows():
    size, nb = int(r["size"]), int(r.nb)
    kind, fl, by, pr = dc.build_dag(size, nb)
    w0 = dc.weights(fl, by, nb, A, BETA)                       # β の重み（全カーネル共通）
    rel = REL[64 if nb == 64 else 128]
    out = dict(size=size, nb=nb, T_meas=r.T_meas, C_meas=r.C_meas)
    for name, f in [("U", {}),
                    ("K", {dc.ORMQR: rel[dc.ORMQR], dc.TSQRT: rel[dc.TSQRT], dc.GEQRT: rel[dc.TSQRT]}),
                    ("K3", {dc.ORMQR: 3.0, dc.TSQRT: 3.0, dc.GEQRT: 3.0})]:
        m = np.ones(len(w0))
        for k, v in f.items():
            m[kind == k] = v
        w = w0 * m
        w *= r.C_meas / w.sum()                                 # 計算の合計を perf の量にそろえる
        st, fi = dc.simulate(w, pr, p=P, policy="fifo")
        out[f"T_{name}"] = fi.max()
        out[f"CP_{name}"] = dc.critical_path(w, pr)
        out[f"panel_share_{name}"] = w[kind != dc.TSMQR].sum() / w.sum()
    rows.append(out); print(out, flush=True)
df = pd.DataFrame(rows)
for n in ("K", "K3"):
    df[f"T_{n}/T_U"] = df[f"T_{n}"] / df.T_U
df["T_U/meas"] = df.T_U / df.T_meas; df["T_K/meas"] = df.T_K / df.T_meas
df.to_csv(OUT / "f_dag_kernel_weights.csv", index=False)
print(df[["size", "nb", "T_meas", "T_U", "T_K", "T_K3", "T_K/T_U", "T_K3/T_U", "T_U/meas", "T_K/meas",
          "panel_share_K", "CP_U", "CP_K"]].round(4).to_string(index=False))
