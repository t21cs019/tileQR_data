"""EPYC 7543 gomp の qr-gomp の trace：遅れが段のように入る回で、その段が何かを見る。

各回について
- 最長のタスク：1 回の時間が、同じ回・同じカーネルの中央値の何倍か（スレッドが止められた・追い出された、なら 1 本だけ極端に長い）
- 最長の「新しいタスクが始まらない」間（区間の中、最初のタスクの後）と、その間に動いていたタスクの数
- pre（最初のタスクの前）
を出し、同じ点の最短の回と並べる。
出力：data/c_epyc_stall.csv（全 135 回）
"""
import statistics as st

from common import QRG, read_runs, trace_load, wcsv

KN = {1: "dgeqrt", 2: "dtsqrt", 3: "dormqr", 4: "dtsmqr"}
runs = [r for r in read_runs(QRG) if r["kind"] in ("trace", "tracetls", "perftrace")]
rows = []
for r in runs:
    meta, recs = trace_load(str(QRG / "trace" / r["tag"]))
    s0, s1 = meta["stamps"][0]["mono_ns"], meta["stamps"][1]["mono_ns"]
    d0 = sorted((x for x in recs if x[9] == 0 and s0 <= x[0] <= s1), key=lambda x: x[0])
    med = {k: st.median([x[1] - x[0] for x in d0 if x[8] == k]) for k in KN if any(x[8] == k for x in d0)}
    worst = max(d0, key=lambda x: (x[1] - x[0]) / med[x[8]])
    # 新しいタスクが始まらない最長の間
    starts = [x[0] for x in d0]
    gaps = [(b - a, a) for a, b in zip(starts, starts[1:])]
    g, ga = max(gaps)
    running = sum(1 for x in d0 if x[0] <= ga and x[1] > ga)
    rows.append(dict(kind=r["kind"], size=r["size"], nb=r["nb"], round=r["round"], time_ms=(s1 - s0) / 1e6,
                     pre_ms=(d0[0][0] - s0) / 1e6,
                     worst_kernel=KN[worst[8]], worst_ms=(worst[1] - worst[0]) / 1e6,
                     worst_over_med=(worst[1] - worst[0]) / med[worst[8]],
                     worst_at_frac=(worst[0] - s0) / (s1 - s0), worst_cpu=worst[7],
                     maxgap_ms=g / 1e6, maxgap_at_frac=(ga - s0) / (s1 - s0), running_in_gap=running))
wcsv("c_epyc_stall.csv", rows)

keys = sorted({(x["kind"], x["size"], x["nb"]) for x in rows})
print("kind      size  nb  r  Time    dT   pre | 最長のタスク（中央値の何倍・ms・位置）| 最長の空き（ms・位置・動いていた本数）")
for k in keys:
    g = sorted([x for x in rows if (x["kind"], x["size"], x["nb"]) == k], key=lambda x: x["round"])
    tmin = min(x["time_ms"] for x in g)
    if max(x["time_ms"] for x in g) - tmin < 6:
        continue
    for x in g:
        print(f"{x['kind']:9s} {x['size']:5d} {x['nb']:3d} r{x['round']} {x['time_ms']:7.1f} {x['time_ms']-tmin:5.1f} {x['pre_ms']:5.1f} |"
              f" {x['worst_kernel']} ×{x['worst_over_med']:6.1f} {x['worst_ms']:6.2f} ms @{x['worst_at_frac']:.2f} |"
              f" {x['maxgap_ms']:6.2f} ms @{x['maxgap_at_frac']:.2f} ({x['running_in_gap']} 本)")
    print()
