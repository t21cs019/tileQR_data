"""a. 種類ごとの Time（3回の中央値）と GFlops（3回の中央値）、種類どうしの比。

比はどれも「Time の中央値どうしの比」：
  tls_speedup = stamp / tls（> 1 なら tls が速い）
  trace_ovh = trace / stamp、tracetls_ovh = tracetls / tls、perf_ovh = perf / stamp
  参考：perftls_ovh = perftls / tls、perftrace_ovh = perftrace / stamp、pass_ovh = pass / stamp
出力：data/a_time.csv（kind × size × nb：Time の中央値・最小・最大、GFlops の中央値、n）
      data/a_ratio.csv（size × nb：上の比）
      data/a_over105.csv（overhead の比が 1.05 を超える点）
標準出力に Markdown の表。
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import *

rows = read_runs()
assert len(rows) == 360, len(rows)
bad = [r for r in rows if r["exit"] != 0 or r["Time_sec"] is None]
assert not bad
g = defaultdict(list)
for r in rows:
    g[(r["kind"], r["size"], r["nb"])].append(r)

a_rows = []
T = {}
for k in KINDS:
    for s in SIZES:
        for nb in NBS:
            v = g[(k, s, nb)]
            ts = [r["Time_sec"] for r in v]
            gf = [r["GFlops"] for r in v]
            assert len(v) == 3 and all(r["ib"] == IB[(s, nb)] for r in v)
            T[(k, s, nb)] = median(ts)
            a_rows.append(dict(kind=k, size=s, nb=nb, ib=IB[(s, nb)], n=len(v), Time_med=median(ts), Time_min=min(ts),
                               Time_max=max(ts), spread=(max(ts) - min(ts)) / median(ts), GFlops_med=median(gf),
                               GFlops_check=flops(s) / median(ts) / 1e9))
wcsv("a_time.csv", a_rows)

RAT = [("tls_speedup", "stamp", "tls"), ("trace_ovh", "trace", "stamp"), ("tracetls_ovh", "tracetls", "tls"),
       ("perf_ovh", "perf", "stamp"), ("perftls_ovh", "perftls", "tls"), ("perftrace_ovh", "perftrace", "stamp"),
       ("pass_ovh", "pass", "stamp")]
r_rows = []
for s in SIZES:
    for nb in NBS:
        rec = dict(size=s, nb=nb)
        for name, a, b in RAT:
            rec[name] = T[(a, s, nb)] / T[(b, s, nb)]
        r_rows.append(rec)
wcsv("a_ratio.csv", r_rows)

over = []
for r in r_rows:
    for name in ("trace_ovh", "tracetls_ovh", "perf_ovh", "perftls_ovh", "perftrace_ovh"):
        if r[name] > 1.05:
            over.append(dict(size=r["size"], nb=r["nb"], ratio=name, value=r[name]))
wcsv("a_over105.csv", over)

print("## Time [ms]（3回の中央値）")
print("| size | nb | " + " | ".join(KINDS) + " |")
print("|---|---|" + "---|" * len(KINDS))
for s in SIZES:
    for nb in NBS:
        print(f"| {s} | {nb} | " + " | ".join(f"{T[(k, s, nb)] * 1e3:.1f}" for k in KINDS) + " |")
print("\n## GFlops（3回の中央値）")
G = {(r["kind"], r["size"], r["nb"]): r["GFlops_med"] for r in a_rows}
print("| size | nb | " + " | ".join(KINDS) + " |")
print("|---|---|" + "---|" * len(KINDS))
for s in SIZES:
    for nb in NBS:
        print(f"| {s} | {nb} | " + " | ".join(f"{G[(k, s, nb)]:.1f}" for k in KINDS) + " |")
print("\n## 比")
print("| size | nb | " + " | ".join(n for n, _, _ in RAT) + " |")
print("|---|---|" + "---|" * len(RAT))
for r in r_rows:
    print(f"| {r['size']} | {r['nb']} | " + " | ".join(f"{r[n]:.3f}" for n, _, _ in RAT) + " |")
print("\n## 1.05 を超える点")
for o in over:
    print(o)
print("\n## 3回の幅（(max-min)/median）が 5% を超える点")
for r in a_rows:
    if r["spread"] > 0.05:
        print(r["kind"], r["size"], r["nb"], f"{r['spread']:.3f}")
print("GFlops 列と 4/3 n^3 / Time の比の最大のずれ:",
      max(abs(r["GFlops_med"] / r["GFlops_check"] - 1) for r in a_rows))
