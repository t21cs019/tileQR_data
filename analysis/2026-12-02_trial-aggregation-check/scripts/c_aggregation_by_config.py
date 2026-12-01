"""c_aggregation_by_config.py — 機種（config）× size ごとに、5 回がどう入っているかと、
集計の順による最適点の違いを出す（計測はしない。derived/qr_sweep.parquet を読むだけ）。

集計の3通り（どれも各 nb で GFlops 最大の ib を取り、その中で最大の nb を最適点とする）：
  ingest … scripts/ingest.py の average_trials → best_over_ib。キーに node を含むので、
            ノードが回ごとに違う構成（AOBA・不老・弐）ではノードごとの組になり、平均されない。
            derived/optima.csv にはノードごとの行が入る
  kurzak … src/tileqr_data/kurzak.py の load_qr_curves。ノードごとに (nb, ib) を平均 → ib の最大 →
            ノードの間で平均（57 条件の精度・図はこれ）
  mean5  … ノードを無視して (nb, ib) ごとに全回を平均 → ib の最大（「5 回の平均」の決定どおり）

出力：data/c_aggregation_by_config.csv（config, size, ファイル数, ノード数, 点ごとの回数, 各集計の最適点）
"""
from pathlib import Path
import sys
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parents[1] / "data"
sys.path.insert(0, str(ROOT / "src"))

df = pd.read_parquet(ROOT / "derived/qr_sweep.parquet")
df = df[df.config.str.contains("_s1_") & df.config.str.endswith("smt-off")
        | df.config.isin(["aoba-b_s2_smt-off", "calc_s2_smt-off"])]


def best(curve: pd.DataFrame) -> tuple[int, float]:
    r = curve.loc[curve.GFlops.idxmax()]
    return int(r.nb), float(r.GFlops)


rows = []
for (cfg, s), x in df.groupby(["config", "size"], observed=True):
    files = x.source_file.nunique()
    nodes = x.node.nunique()
    trials = x.groupby(["nb", "ib"]).size()
    per_node_trials = x.groupby(["node", "nb", "ib"]).size()

    # mean5：ノードを無視
    a = x.groupby(["nb", "ib"], as_index=False).GFlops.mean()
    c_mean5 = a.loc[a.groupby("nb").GFlops.idxmax()]
    # kurzak：ノードごとに ib 最大 → ノード間で平均
    b = x.groupby(["node", "nb", "ib"], as_index=False).GFlops.mean()
    pn = b.loc[b.groupby(["node", "nb"]).GFlops.idxmax()]
    c_kurzak = pn.groupby("nb", as_index=False).GFlops.mean()
    # ingest：ノードごとの最適点（ノードが 1 つなら mean5 と同じ）
    ing = [best(g) for _, g in pn.groupby("node")]

    nb5, g5 = best(c_mean5)
    nbk, gk = best(c_kurzak)
    rows.append(dict(
        config=cfg, size=s, files=files, nodes=nodes,
        trials_per_point_min=int(trials.min()), trials_per_point_max=int(trials.max()),
        trials_per_node_point_max=int(per_node_trials.max()),
        stamps=x.stamp.nunique(),
        ingest_rows=len(ing),
        ingest_nb_opt=",".join(str(n) for n, _ in sorted(ing)),
        kurzak_nb_opt=nbk, kurzak_gflops=round(gk, 2),
        mean5_nb_opt=nb5, mean5_gflops=round(g5, 2),
        # kurzak の曲線を mean5 の曲線の最大で割る（同じ nb での差）
        kurzak_at_mean5_nb=round(float(c_kurzak.set_index("nb").GFlops[nb5]), 2),
        mean5_at_kurzak_nb=round(float(c_mean5.set_index("nb").GFlops[nbk]), 2),
    ))

out = pd.DataFrame(rows)
out["gflops_diff_pct"] = ((out.kurzak_gflops / out.mean5_gflops - 1) * 100).round(2)
out.to_csv(OUT / "c_aggregation_by_config.csv", index=False)
pd.set_option("display.width", 250)
print(out.drop(columns=["ingest_nb_opt"]).to_string(index=False))
