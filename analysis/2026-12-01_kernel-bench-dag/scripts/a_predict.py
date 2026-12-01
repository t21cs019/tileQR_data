"""
a：EPYC 7543・p = 32・libgomp の 15 点（size 1024・2048・4096 × nb 32〜192）で、
12-01 の1コアのカーネル時間を DAG の模擬の重みにして、計算・待ち・合計を予測する。

重み：カーネルごとに、QR で使った ib（2026-11-24_epyc-libgomp/scripts/best_ib_epyc7543_p32.txt）での
      1コアの時間 t_rep（2026-12-01_kernel-bench-epyc-gomp/data/a_grid.csv。5回の median の中央値）。
      端のタイル（size が nb で割り切れない点）は、そのタスクの演算量 ÷ 大きさのそろったタイルの演算量 の比で縮める。
      感度として、端のタイルも縮めない（そろったタイルと同じ時間）ものも出す（T_noshrink）。
DAG ：2026-11-17_dag-parallelism/scripts/common.py の build_dag（war=True、30N − 28）、simulate（p = 32）
      取る順は cp（クリティカルパスの残りが長い順。HTML と同じ）を主、fifo を併記（12-01、ユーザー）
予測：計算 ＝ Σ重み ÷ p、待ち ＝ 模擬の時間 − 計算（どちらも壁の時間 [ms]）
実測：nb ≥ 64 は 2026-11-30_bottomup-model/data/k_breakdown_models.csv をそのまま使う（K・U・β も同じ）。
      nb 32（参考）は同じ式（k_fig_breakdown_models.py）で e_perf.csv・f_gomp.csv から作り、β（A 60.09・β 184.3、cp）を模擬する。K・U は無い
出力：data/a_points.csv
"""
from pathlib import Path
import importlib.util
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parents[1]
AN = HERE.parent
spec = importlib.util.spec_from_file_location("dagc", AN / "2026-11-17_dag-parallelism/scripts/common.py")
dagc = importlib.util.module_from_spec(spec); spec.loader.exec_module(dagc)

P = 32
FULL = {dagc.GEQRT: 4 / 3, dagc.ORMQR: 2.0, dagc.TSQRT: 2.0, dagc.TSMQR: 4.0}   # × nb³
KNAME = {dagc.GEQRT: "dgeqrt", dagc.ORMQR: "dormqr", dagc.TSQRT: "dtsqrt", dagc.TSMQR: "dtsmqr"}

grid = pd.read_csv(AN / "2026-12-01_kernel-bench-epyc-gomp/data/a_grid.csv")
ibs = pd.read_csv(AN / "2026-11-24_epyc-libgomp/scripts/best_ib_epyc7543_p32.txt", sep=r"\s+", comment="#",
                  names=["size", "nb", "ib"])
kb = pd.read_csv(AN / "2026-11-30_bottomup-model/data/k_breakdown_models.csv")
e = pd.read_csv(AN / "2026-11-24_epyc-libgomp/data/e_perf.csv").query("rt == 'gomp'")
f = pd.read_csv(AN / "2026-11-24_epyc-libgomp/data/f_gomp.csv")


def kernel_t(nb, ib):
    g = grid[(grid.nb == nb) & (grid.ib == ib)].set_index("kernel").t_rep
    return {k: float(g[KNAME[k]]) for k in KNAME}


def weights_from(kind, flops, nb, tk, shrink=True):
    w = np.empty(len(kind))
    for k in KNAME:
        m = kind == k
        full = FULL[k] * nb**3
        w[m] = tk[k] * (flops[m] / full if shrink else 1.0)
    return w


def measured_nb32(s):
    r = e[(e["size"] == s) & (e.nb == 32)].iloc[0]
    g = f[(f["size"] == s) & (f.nb == 32)].iloc[0]
    T = r.T_perf_med * 1e3
    pc = lambda k: (0.0 if pd.isna(r[k]) else r[k]) / 100 * T
    comp = pc("blas_compute") + pc("core_blas")
    table = pc("blas_alloc")
    omp = sum(pc(k) for k in ("omp_task", "omp_other", "omp_wait", "omp_fwd"))
    lock = (0.0 if pd.isna(g.pt_mutex_spin) else g.pt_mutex_spin) / 100 * T
    return dict(T=T, T_stamp=r.T_stamp_med * 1e3, comp=comp, table=table, lock=lock,
                omp_rest=omp - lock, rest=T - comp - table - omp)


rows = []
for _, q in ibs.iterrows():
    s, nb, ib = int(q["size"]), int(q.nb), int(q.ib)
    kind, flops, nbytes, preds = dagc.build_dag(s, nb, war=True)
    tk = kernel_t(nb, ib)
    w = weights_from(kind, flops, nb, tk)
    row = dict(size=s, nb=nb, ib=ib, N=int(np.ceil(s / nb)), edge=(s % nb != 0), tasks=len(w))
    comp_cpu = w.sum()
    for pol in ("cp", "fifo"):
        st, fi = dagc.simulate(w, preds, p=P, policy=pol)
        row[f"T_new_{pol}"] = fi.max() * 1e3
    row["comp_new"] = comp_cpu / P * 1e3
    row["wait_new"] = row["T_new_cp"] - row["comp_new"]
    row["cp_new"] = dagc.critical_path(w, preds) * 1e3
    for k in KNAME:                                   # カーネルごとの計算 [CPU s]
        row[f"cpu_{KNAME[k]}"] = w[kind == k].sum()
    if row["edge"]:
        w2 = weights_from(kind, flops, nb, tk, shrink=False)
        st, fi = dagc.simulate(w2, preds, p=P, policy="cp")
        row["T_noshrink"] = fi.max() * 1e3
        row["comp_noshrink"] = w2.sum() / P * 1e3
    if nb >= 64:
        m = kb[(kb["size"] == s) & (kb.nb == nb)].iloc[0]
        for c in ("T", "T_stamp", "comp", "table", "lock", "omp_rest", "rest", "TK", "TU", "TB", "compB", "waitK", "waitU", "waitB"):
            row[c] = m[c]
    else:
        row.update(measured_nb32(s))
        wb = dagc.weights(flops, nbytes, nb, 60.09, 184.3)
        st, fi = dagc.simulate(wb, preds, p=P, policy="cp")
        row["TB"] = fi.max() * 1e3
        row["compB"] = wb.sum() / P * 1e3
        row["waitB"] = row["TB"] - row["compB"]
    rows.append(row)
    print(s, nb, ib, f"T_new cp {row['T_new_cp']:.2f} fifo {row['T_new_fifo']:.2f} comp {row['comp_new']:.2f} meas {row['T']:.1f}", flush=True)

d = pd.DataFrame(rows).sort_values(["size", "nb"])
d["noncomp"] = d["T"] - d["comp"]
d["gamma_new"] = d["comp"] / d["comp_new"]              # perf の計算 ÷ 新しい予測の計算
d["wait_ratio"] = d["wait_new"] / d["noncomp"]          # 新しい予測の待ち ÷ 実測の計算以外
d["wait_ratio_omp"] = d["wait_new"] / d["omp_rest"]     # 参考：÷ OpenMP（ロック待ち以外）
d["T_ratio"] = d["T_new_cp"] / d["T"]
d["T_ratio_stamp"] = d["T_new_cp"] / d["T_stamp"]
d["fifo_over_cp"] = d["T_new_fifo"] / d["T_new_cp"]
d.to_csv(HERE / "data/a_points.csv", index=False, float_format="%.6g")
cols = ["size", "nb", "ib", "T", "T_stamp", "comp", "noncomp", "comp_new", "wait_new", "T_new_cp", "T_new_fifo",
        "gamma_new", "wait_ratio", "T_ratio", "TB", "TK"]
print(d[cols].round(3).to_string(index=False))
