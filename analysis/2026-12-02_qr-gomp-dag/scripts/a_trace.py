"""a：trace・tracetls の各実行（15 点 × 3 回）から、区間の長さ、タスクの時間の合計、実際の空きの内訳、
寸法ごとのカーネルの1回の時間（中央値）を出す。

出力：
  data/a_runs.csv  実行ごと：T_win [ms]、comp_qr ＝ Σタスクの時間 ÷ p [ms]、空き（head・ramp・mid・drain・tail、÷ p で ms）
  data/a_kmed.csv  (kind, size, nb, kernel, flops) ごと：回ごとの中央値 → 3回の中央値 [s]、1回あたりの個数
"""
from common import *  # noqa: F403

runs, km = [], []
for kind in KINDS:
    for s in SIZES:
        for nb in NBS:
            for r in (1, 2, 3):
                df, T = read_trace(kind, s, nb, r)
                d = df.t1 - df.t0
                bp = busy_profile(df.t0, df.t1, T)
                row = dict(kind=kind, size=s, nb=nb, round=r, n_tasks=len(df), T_win=T * 1e3,
                           comp_qr=d.sum() / P * 1e3, first=bp["first"] * 1e3, last=bp["last"] * 1e3,
                           conc_mean=bp["conc_mean"])
                for k in ("head", "ramp", "mid", "drain", "tail", "idle_total"):
                    row[f"idle_{k}" if k != "idle_total" else k] = bp[k] / P * 1e3
                for k in KERNELS:
                    row[f"sum_{k}"] = d[df.kernel == k].sum() / P * 1e3
                runs.append(row)
                g = df.assign(d=d).groupby(["kernel", "flops"]).d
                for (k, f), v in g:
                    km.append(dict(kind=kind, size=s, nb=nb, round=r, kernel=k, flops=f, n=len(v), med=v.median(),
                                   mean=v.mean()))
            print(kind, s, nb, flush=True)
runs = pd.DataFrame(runs)
runs["check"] = runs.comp_qr + runs.idle_total - runs.T_win          # ＝ 0 のはず
runs.to_csv(DATA / "a_runs.csv", index=False, float_format="%.6g")
km = pd.DataFrame(km)
kmed = km.groupby(["kind", "size", "nb", "kernel", "flops"]).agg(n=("n", "median"), med=("med", "median"),
                                                                 mean=("mean", "median"), rounds=("med", "size")).reset_index()
kmed["flops"] = kmed.flops.round().astype("int64")
kmed.to_csv(DATA / "a_kmed.csv", index=False, float_format="%.6g")
print("check max |Σ − T| [ms]", runs.check.abs().max())
