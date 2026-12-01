"""EPYC 7543 gomp（p = 32、libgomp、固定あり、--test=n、12-02）の size 1024 の 5 本：遅い側の裾（ex > 6 ms）の割合が
1 回の時間（nb で変わる）とともに増えるか、を見る。

- 時刻にランダムに起きる出来事（ほかのプロセスに CPU を取られる、など）なら、割合は 1 回の時間に比例して増える
- 1 プロセスに 1 回の出来事（起動直後など。不老・弐の report C2 では nb・size によらず 72〜78%）なら、割合は時間によらない
あわせて、実行の順で隣どうしの相関（時間的にかたまって起きるか）も見る。
ex ＝ その (nb, ib) の 5 回の最短からの差（trial-aggregation-check の b_epyc_gomp_tail.py と同じ定義）。
出力：data/h_epyc_tail_by_nb.csv
"""
import glob

import numpy as np
import pandas as pd

from common import BENCH_TESTN, wcsv

fl = lambda n: 4 / 3 * n**3 + 2 * n**2 + 14 / 3 * n  # noqa: E731
fs = sorted(f for f in glob.glob(str(BENCH_TESTN / "epyc_s1_smt-off_gomp" / "epyc-gomp_size1024_*.csv")) if f[-5].isdigit())
d = pd.concat([pd.read_csv(f).assign(rep=i, order=np.arange(len(pd.read_csv(f)))) for i, f in enumerate(fs)])
d["t_ms"] = fl(1024) / d.GFlops / 1e6
d["base"] = d.groupby(["nb", "ib"]).t_ms.transform("min")
d["ex"] = d.t_ms - d.base
d["slow"] = d.ex > 6
x = d[d.nb >= 64].copy()
bands = [64, 96, 128, 192, 256, 384, 513]
x["band"] = pd.cut(x.nb, bands, right=False)
rows = []
for b, g in x.groupby("band", observed=True):
    rows.append(dict(nb_band=str(b), runs=len(g), base_med_ms=g.base.median(), frac_ex_gt6=g.slow.mean(),
                     frac_ex_gt3=(g.ex > 3).mean(), ex_med_slow_ms=g.ex[g.slow].median() if g.slow.any() else None))
wcsv("h_epyc_tail_by_nb.csv", rows)
for r in rows:
    print(f"nb {r['nb_band']:12s} runs {r['runs']:5d}  最短の中央値 {r['base_med_ms']:6.1f} ms  ex>6 {r['frac_ex_gt6']:.3f}"
          f"  ex>3 {r['frac_ex_gt3']:.3f}  遅い側の ex の中央値 {r['ex_med_slow_ms']:.1f} ms")
# 割合 ÷ 1 回の時間（時刻にランダムなら、ほぼ一定）
print("割合 ÷ 最短の時間 [1/s]:", ", ".join(f"{r['frac_ex_gt6']/r['base_med_ms']*1e3:.1f}" for r in rows))
# 実行の順で隣どうしの相関
ac = []
for rep, g in x.sort_values("order").groupby("rep"):
    s = g.sort_values("order").slow.astype(float).values
    ac.append(np.corrcoef(s[:-1], s[1:])[0, 1])
print("実行の順で隣どうしの相関（5 本）:", ", ".join(f"{v:.3f}" for v in ac))
# 反復ごとの割合
print("反復ごとの ex>6 の割合:", ", ".join(f"{v:.3f}" for v in x.groupby("rep").slow.mean()))
