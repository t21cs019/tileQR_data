"""
b：計算のずれをカーネルごとに見る。
 1. size 4096（nb 32・64・128）：perf のカーネルごとの CPU 時間（2026-11-30_bottomup-model/data/a_kernel_split.csv の
    meas_est_s。round 1・--call-graph dwarf の推定）÷ 新しい予測（1コアの時間 × タスク数、QR の ib）。
    比には、並列での遅れとビルドの違いの両方が入る（分けられない。12-01 に (a)+(b) と決めた）
 2. 1 の比で size 1024・2048 の計算を説明できるか（11-30 §j と同じ作り）：
    γ_k ＝ Σ（新しい予測でのカーネルの割合 × そのカーネルの 4096 の比）。nb 64 は nb 64 の比、nb ≥ 96 は nb 128 の比。
    DGEQRT は試料が 1〜3 個なので DTSQRT の比を使う（11-30 の K と同じ置き方）
 3. 感度：新しい重みを一様に γ 倍して（計算の合計を perf にそろえて）模擬したときの待ち（N×γ）。cp
出力：data/b_kernel_ratio_4096.csv、data/b_gamma_split.csv
"""
from pathlib import Path
import importlib.util
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parents[1]
AN = HERE.parent
spec = importlib.util.spec_from_file_location("dagc", AN / "2026-11-17_dag-parallelism/scripts/common.py")
dagc = importlib.util.module_from_spec(spec); spec.loader.exec_module(dagc)

a = pd.read_csv(HERE / "data/a_points.csv")
ks = pd.read_csv(AN / "2026-11-30_bottomup-model/data/a_kernel_split.csv").dropna(subset=["tasks"])
K4 = ["dgeqrt", "dormqr", "dtsqrt", "dtsmqr"]

rows = []
for _, r in ks.iterrows():
    nb = int(r.nb)
    p = a[(a["size"] == 4096) & (a.nb == nb)].iloc[0]
    new = p[f"cpu_{r.kernel}"]
    rows.append(dict(nb=nb, ib=int(p.ib), kernel=r.kernel, samples=int(r.samples), rel_se=r.rel_se,
                     perf_s=r.meas_est_s, new_s=new, ratio_new=r.meas_est_s / new, ratio_beta=r.ratio_est))
k4 = pd.DataFrame(rows)
k4.to_csv(HERE / "data/b_kernel_ratio_4096.csv", index=False, float_format="%.4g")
print(k4.round(3).to_string(index=False))

rat = {nb: k4[k4.nb == nb].set_index("kernel").ratio_new.to_dict() for nb in (64, 128)}
for nb in rat:
    rat[nb]["dgeqrt"] = rat[nb]["dtsqrt"]

P = 32
grid = pd.read_csv(AN / "2026-12-01_kernel-bench-epyc-gomp/data/a_grid.csv")
FULL = {dagc.GEQRT: 4 / 3, dagc.ORMQR: 2.0, dagc.TSQRT: 2.0, dagc.TSMQR: 4.0}
KN = {dagc.GEQRT: "dgeqrt", dagc.ORMQR: "dormqr", dagc.TSQRT: "dtsqrt", dagc.TSMQR: "dtsmqr"}
out = []
for _, p in a[a.nb >= 64].iterrows():
    s, nb, ib = int(p["size"]), int(p.nb), int(p.ib)
    tot = sum(p[f"cpu_{k}"] for k in K4)
    rr = rat[64] if nb == 64 else rat[128]
    gk = sum(p[f"cpu_{k}"] / tot * rr[k] for k in K4)
    share_panel = 1 - p["cpu_dtsmqr"] / tot
    # 感度 N×γ：新しい重みを一様に γ 倍
    kind, flops, nbytes, preds = dagc.build_dag(s, nb, war=True)
    g = grid[(grid.nb == nb) & (grid.ib == ib)].set_index("kernel").t_rep
    w = np.empty(len(kind))
    for k in KN:
        m = kind == k
        w[m] = g[KN[k]] * flops[m] / (FULL[k] * nb**3)
    w = w * p.gamma_new
    st, fi = dagc.simulate(w, preds, p=P, policy="cp")
    T_ng = fi.max() * 1e3
    out.append(dict(size=s, nb=nb, panel_share_new=share_panel, gamma_new=p.gamma_new, gamma_k=gk,
                    resid=p.gamma_new / gk, T_newgamma=T_ng, wait_newgamma=T_ng - p.comp,
                    noncomp=p.noncomp, omp_rest=p.omp_rest, waitK=p.waitK, waitU=p.waitU,
                    wait_ng_over_noncomp=(T_ng - p.comp) / p.noncomp, T_ng_over_T=T_ng / p["T"]))
o = pd.DataFrame(out)
o.to_csv(HERE / "data/b_gamma_split.csv", index=False, float_format="%.4g")
print(o.round(3).to_string(index=False))
