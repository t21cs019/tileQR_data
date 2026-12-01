"""warm（none・thr・thrmalloc）で計時区間の時間がどう変わるか。
区間の時間 T は rgshim の stamp の差 [ms]（plasmatest の Time と最大 0.29% の差。Time は 0.1 ms 単位なので T を使う）。
条件（size, p, wait, warm）ごとに：n・中央値・四分位・最小・最大・「同じ条件の最短から 10% 超遅い回の割合」（slow10）、
「none・thr・thrmalloc の 3 つを合わせた最短から 10% 超遅い回の数」（slow10c。最短が 1 回の外れ値に引かれる分の照合）、
あわせて pre（区間の始め〜③の入り）・③の長さ・post の中央値。
中央値の差：none − thr（①の分）、thr − thrmalloc（②の分）、none − thrmalloc。
出力：data/c_warm.csv、data/c_warm_diff.csv
"""
import csv
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import OUT, summ, write_csv  # noqa: E402

rows = list(csv.DictReader(open(OUT / "a_per_process.csv")))
CASES = [(1024, 8), (1024, 16), (1024, 32), (4096, 32)]
out = []
for wait in ("def", "act"):
    for size, p in CASES:
        cmin = min(float(r["T"]) for r in rows if r["kind"] != "rep2" and r["wait"] == wait
                   and int(r["size"]) == size and int(r["p"]) == p)
        for warm in ("none", "thr", "thrmalloc"):
            g = [r for r in rows if r["kind"] != "rep2" and r["warm"] == warm and r["wait"] == wait
                 and int(r["size"]) == size and int(r["p"]) == p]
            T = [float(r["T"]) for r in g]
            s = summ(T)
            o = {"wait": wait, "size": size, "p": p, "warm": warm, **s,
                 "iqr_rel": (s["q75"] - s["q25"]) / s["med"],
                 "slow10_frac": sum(t > 1.1 * s["min"] for t in T) / len(T),
                 "slow10_n": sum(t > 1.1 * s["min"] for t in T),
                 "slow10c_n": sum(t > 1.1 * cmin for t in T),
                 "pre_med": st.median(float(r["pre"]) for r in g),
                 "r3_med": st.median(float(r["r3"]) for r in g),
                 "post_med": st.median(float(r["post"]) for r in g),
                 "minflt_med": st.median(int(r["d_minflt"]) for r in g)}
            out.append(o)
write_csv(OUT / "c_warm.csv", out)

diff = []
for wait in ("def", "act"):
    for size, p in CASES:
        m = {o["warm"]: o for o in out if o["wait"] == wait and o["size"] == size and o["p"] == p}
        diff.append({"wait": wait, "size": size, "p": p,
                     "none_minus_thr": m["none"]["med"] - m["thr"]["med"],
                     "thr_minus_tm": m["thr"]["med"] - m["thrmalloc"]["med"],
                     "none_minus_tm": m["none"]["med"] - m["thrmalloc"]["med"],
                     "pre_none_minus_tm": m["none"]["pre_med"] - m["thrmalloc"]["pre_med"],
                     "r3_none_minus_tm": m["none"]["r3_med"] - m["thrmalloc"]["r3_med"]})
write_csv(OUT / "c_warm_diff.csv", diff)
for o in out:
    print(f"{o['wait']} {o['size']} p{o['p']:2d} {o['warm']:9s} med {o['med']:7.2f} [{o['q25']:.2f},{o['q75']:.2f}] min {o['min']:.2f} max {o['max']:.2f} slow10 {o['slow10_n']:2d}/30 c {o['slow10c_n']:2d} pre {o['pre_med']:.2f} r3 {o['r3_med']:.2f} post {o['post_med']:.2f} minflt {o['minflt_med']}")
for d in diff:
    print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in d.items()})
