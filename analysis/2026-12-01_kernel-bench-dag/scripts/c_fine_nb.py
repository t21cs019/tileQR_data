"""
c：粗い格子（nb 64・96・128・192）だけで最速の nb を判定しないため、新しい予測を細かい格子で出す（参考）。
 nb 48〜256 の 4 刻み、size 1024・2048・4096、p = 32、cp。
 ib：QR の ib は 15 点しか分からないので、各 nb で「Σ タスク数 × 1コアの時間」（全カーネル同じ ib）が最小の ib を使う
     （1コアの計測の格子 ib 4〜nb/2 の中で）。15 点の ib とは違うことがある（列 ib）。
 予測には nb によらない時間（11-30 §e）が入っていないが、size ごとの定数なら最速の nb は変わらない。
出力：data/c_fine_nb.csv
"""
from pathlib import Path
import importlib.util
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parents[1]
AN = HERE.parent
spec = importlib.util.spec_from_file_location("dagc", AN / "2026-11-17_dag-parallelism/scripts/common.py")
dagc = importlib.util.module_from_spec(spec); spec.loader.exec_module(dagc)
grid = pd.read_csv(AN / "2026-12-01_kernel-bench-epyc-gomp/data/a_grid.csv")
FULL = {dagc.GEQRT: 4 / 3, dagc.ORMQR: 2.0, dagc.TSQRT: 2.0, dagc.TSMQR: 4.0}
KN = {dagc.GEQRT: "dgeqrt", dagc.ORMQR: "dormqr", dagc.TSQRT: "dtsqrt", dagc.TSMQR: "dtsmqr"}
P = 32
rows = []
for s in (1024, 2048, 4096):
    for nb in range(48, 257, 4):
        kind, flops, nbytes, preds = dagc.build_dag(s, nb, war=True)
        frac = {k: (flops[kind == k] / (FULL[k] * nb**3)).sum() for k in KN}   # そろったタイル換算のタスク数
        g = grid[grid.nb == nb].pivot(index="ib", columns="kernel", values="t_rep")
        tot = sum(frac[k] * g[KN[k]] for k in KN)
        ib = int(tot.idxmin())
        w = np.empty(len(kind))
        for k in KN:
            m = kind == k
            w[m] = g.loc[ib, KN[k]] * flops[m] / (FULL[k] * nb**3)
        st, fi = dagc.simulate(w, preds, p=P, policy="cp")
        rows.append(dict(size=s, nb=nb, ib=ib, T_new_cp=fi.max() * 1e3, comp_new=w.sum() / P * 1e3,
                         cp_len=dagc.critical_path(w, preds) * 1e3))
    print(s, flush=True)
d = pd.DataFrame(rows)
d.to_csv(HERE / "data/c_fine_nb.csv", index=False, float_format="%.5g")
for s, ds in d.groupby("size"):
    b = ds.loc[ds.T_new_cp.idxmin()]
    near = ds[ds.T_new_cp <= b.T_new_cp * 1.05].nb
    print(s, "best nb", int(b.nb), "ib", int(b.ib), f"T {b.T_new_cp:.2f} ms", "5%以内", int(near.min()), "-", int(near.max()))
