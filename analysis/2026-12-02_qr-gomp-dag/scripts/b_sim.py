"""b：DAG の模擬。15 点 × 重み 3 通り × 取る順 2 通り（cp・fifo）。

重み（タスクごと、[s]）：
  onecore  ①1コアの時間（a_grid.csv の t_rep、ib = nb/4）。端のタイルは演算量の比で縮める（kernel-bench-dag と同じ）
  trace    ②QR の中の1回の時間（a_kmed.csv の trace、同じカーネル・同じ寸法の中央値。端のタイルも実測の寸法ごとの値）
  tracetls ③同じく tracetls
DAG は build_dag(size, nb, war=True)（30N − 28 ではなく PLASMA の depend 句どおり）、p = 32。
計算 ＝ Σ重み ÷ p、待ち ＝ 模擬の時間 − 計算。cp のときは空きの内訳（busy_profile、ramp・mid・drain）も出す。
出力：data/b_sim.csv
"""
from common import *  # noqa: F403

t1 = onecore()
kmed = pd.read_csv(DATA / "a_kmed.csv")
rows = []
for s in SIZES:
    for nb in NBS:
        kind, flops, _, preds = dagc.build_dag(s, nb, war=True)
        kn = np.array([DAGK[k] for k in kind])
        W = {}
        W["onecore"] = np.array([t1[(k, nb)] * f / (FULL[k] * nb ** 3) for k, f in zip(kn, flops)])
        for wk in KINDS:
            q = kmed[(kmed.kind == wk) & (kmed["size"] == s) & (kmed.nb == nb)]
            lut = {(r.kernel, round(r.flops)): r.med for r in q.itertuples()}
            W[wk] = np.array([lut[(k, round(f))] for k, f in zip(kn, flops)])
        bl = None
        for wname, w in W.items():
            row = dict(size=s, nb=nb, weights=wname, tasks=len(w), comp=w.sum() / P * 1e3,
                       cp_len=dagc.critical_path(w, preds) * 1e3)
            for k in KERNELS:
                row[f"comp_{k}"] = w[kn == k].sum() / P * 1e3
            for pol in ("cp", "fifo"):
                st, fi = dagc.simulate(w, preds, p=P, policy=pol)
                row[f"T_{pol}"] = fi.max() * 1e3
                if pol == "cp":
                    bp = busy_profile(st, fi, fi.max())
                    for k in ("ramp", "mid", "drain"):
                        row[f"idle_{k}"] = bp[k] / P * 1e3
                    row["conc_mean"] = bp["conc_mean"]
            row["wait_cp"] = row["T_cp"] - row["comp"]
            row["wait_fifo"] = row["T_fifo"] - row["comp"]
            rows.append(row)
            print(s, nb, wname, f"T_cp {row['T_cp']:.2f} fifo {row['T_fifo']:.2f} comp {row['comp']:.2f}", flush=True)
pd.DataFrame(rows).to_csv(DATA / "b_sim.csv", index=False, float_format="%.6g")
