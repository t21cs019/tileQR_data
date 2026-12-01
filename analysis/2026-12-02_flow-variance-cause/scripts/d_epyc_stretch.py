"""EPYC 7543 gomp の qr-gomp の trace：極端に伸びたタスク（同じ回・同じカーネルの中央値の 5 倍以上、かつ伸び ≥ 1 ms）を全部集め、
伸び（時間 − 中央値）の分布と、回の Time の差との関係を見る。

伸びが決まった大きさ（例：スケジューラの時間の割り当て）に集まるなら、「スレッドが CPU を取られた」と読める（推定）。
出力：data/d_epyc_stretch.csv（伸びたタスク 1 本ずつ）、data/d_epyc_stretch_hist.csv、data/d_epyc_stretch_runs.csv（回ごと）
"""
import statistics as st
from collections import Counter

from common import QRG, read_runs, trace_load, wcsv

KN = {1: "dgeqrt", 2: "dtsqrt", 3: "dormqr", 4: "dtsmqr"}
runs = [r for r in read_runs(QRG) if r["kind"] in ("trace", "tracetls", "perftrace")]
out, per_run = [], []
for r in runs:
    meta, recs = trace_load(str(QRG / "trace" / r["tag"]))
    s0, s1 = meta["stamps"][0]["mono_ns"], meta["stamps"][1]["mono_ns"]
    d0 = [x for x in recs if x[9] == 0 and s0 <= x[0] <= s1]
    med = {k: st.median([x[1] - x[0] for x in d0 if x[8] == k]) for k in KN if any(x[8] == k for x in d0)}
    n = 0
    tot = 0.0
    for x in d0:
        d = x[1] - x[0]
        ex = (d - med[x[8]]) / 1e6
        if d >= 5 * med[x[8]] and ex >= 1.0:
            n += 1
            tot += ex
            out.append(dict(kind=r["kind"], size=r["size"], nb=r["nb"], round=r["round"], kernel=KN[x[8]],
                            dur_ms=d / 1e6, med_ms=med[x[8]] / 1e6, excess_ms=ex, at_frac=(x[0] - s0) / (s1 - s0),
                            cpu=x[7], thr=x[6]))
    per_run.append(dict(kind=r["kind"], size=r["size"], nb=r["nb"], round=r["round"], time_ms=(s1 - s0) / 1e6,
                        n_stretch=n, sum_excess_ms=tot))
wcsv("d_epyc_stretch.csv", out)

# 伸びの分布（1 ms 刻み）
h = Counter(min(int(x["excess_ms"]), 40) for x in out)
hist = [dict(excess_ms_bin=f"{b}-{b+1}" if b < 40 else "40+", n=h.get(b, 0)) for b in range(1, 41)]
wcsv("d_epyc_stretch_hist.csv", hist)
print("伸び [ms] の分布（1 ms 刻み）")
for row in hist:
    if row["n"]:
        print(f"  {row['excess_ms_bin']:>6s} {row['n']:4d} " + "#" * min(row["n"], 80))
print(f"伸びたタスク {len(out)} 本（{len({(x['kind'], x['size'], x['nb'], x['round']) for x in out})} 回）。"
      f"伸びの中央値 {st.median([x['excess_ms'] for x in out]):.2f} ms")
for kind in ("trace", "tracetls", "perftrace"):
    e = [x["excess_ms"] for x in out if x["kind"] == kind]
    if e:
        print(f"  {kind}: {len(e)} 本、中央値 {st.median(e):.2f} ms、4 ms 以上 {sum(1 for v in e if v >= 4)} 本、"
              f"8 ms 以上 {sum(1 for v in e if v >= 8)} 本")

# 回ごと：Time の差と、伸びの合計
keys = sorted({(x["kind"], x["size"], x["nb"]) for x in per_run})
rr = []
for k in keys:
    g = [x for x in per_run if (x["kind"], x["size"], x["nb"]) == k]
    tmin = min(x["time_ms"] for x in g)
    for x in g:
        x["dT_ms"] = x["time_ms"] - tmin
        rr.append(x)
wcsv("d_epyc_stretch_runs.csv", rr)
for lo, hi, lab in ((0, 3, "dT < 3 ms"), (3, 6, "3〜6 ms"), (6, 1e9, "≥ 6 ms")):
    s = [x for x in rr if lo <= x["dT_ms"] < hi]
    big = sum(1 for x in s if any(o["excess_ms"] >= 8 for o in out
                                   if (o["kind"], o["size"], o["nb"], o["round"]) == (x["kind"], x["size"], x["nb"], x["round"])))
    print(f"{lab}: {len(s)} 回、伸び ≥ 8 ms のタスクを含む回 {big}")
