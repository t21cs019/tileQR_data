"""不老・弐（p = 192）の 11-24 の perf（round 1 の 10 回）：区間の始めにある「ほぼ全スレッドがカーネルの中にいる時間」（kernel phase）を測る。

- 1 ms ビンで kernel の CPU 数（f_flow_timeline.csv）が 96 を超えるビンの最初と最後 → 始まり・終わり・長さ
- その前後で、各スレッドが最後に／最初に出したユーザー空間の試料の関数（libc の malloc 系か、libgomp か）を数える
  （カーネルの記号は kptr_restrict で読めないので、カーネルの中の関数は分からない）
出力：data/i_flow_kernel_phase.csv、data/i_flow_kernel_phase_syms.csv
"""
import csv
import gzip
import json
import re
from collections import Counter, defaultdict

from common import FLOW, OUT, wcsv

LINE = re.compile(r"^\s*(\S.*?)\s+(\d+)\s+(\d+\.\d+):\s+(?:\d+\s+\S+:\s+)?([0-9a-f]+)\s+(\S+)\s+\((.*)\)\s*$")
tl = list(csv.DictReader(open(OUT / "f_flow_timeline.csv")))
summ, syms = [], []
for tag in sorted({r["tag"] for r in tl}):
    g = sorted((r for r in tl if r["tag"] == tag), key=lambda r: int(r["t_ms"]))
    hot = [int(r["t_ms"]) for r in g if float(r["kernel"]) > 96 and int(r["t_ms"]) < 200]
    if not hot:
        continue
    a, b = hot[0], hot[-1]
    # 連続した範囲だけ（最初のかたまり）
    blk = [a]
    for t in hot[1:]:
        if t - blk[-1] <= 2:
            blk.append(t)
        else:
            break
    a, b = blk[0], blk[-1]
    kcpu = sum(float(r["kernel"]) for r in g if a <= int(r["t_ms"]) <= b) / (b - a + 1)
    # 試料の関数
    w = json.load(open(FLOW / "perf" / f"{tag}_window.json"))
    s0 = w["start"]
    last_before, first_after = {}, {}
    for line in gzip.open(FLOW / "perf" / f"{tag}.script.gz", "rt", errors="replace"):
        m = LINE.match(line)
        if not m or not m.group(1).startswith("plasmatest"):
            continue
        tid, t, addr, sym, dso = m.group(2), (float(m.group(3)) - s0) * 1e3, m.group(4), m.group(5).split("+")[0], m.group(6)
        if addr.startswith("ffffffff"):
            continue
        lab = f"{sym} ({dso.split('/')[-1]})"
        if 0 <= t < a:
            last_before[tid] = lab
        elif t > b + 1 and tid not in first_after:
            first_after[tid] = lab
    cb, ca = Counter(last_before.values()), Counter(first_after.values())
    summ.append(dict(tag=tag, time_ms=(w["end"] - s0) * 1e3, kphase_start_ms=a, kphase_end_ms=b + 1, kphase_len_ms=b - a + 1,
                     kernel_cpus_mean=kcpu, top_before=cb.most_common(1)[0][0], top_after=ca.most_common(1)[0][0]))
    for lab, n in cb.most_common(4):
        syms.append(dict(tag=tag, when="before", sym=lab, threads=n))
    for lab, n in ca.most_common(4):
        syms.append(dict(tag=tag, when="after", sym=lab, threads=n))
    print(f"{tag}: Time {summ[-1]['time_ms']:.1f} ms  kernel phase {a}〜{b+1} ms（{b-a+1} ms、平均 {kcpu:.0f} CPU）")
    print("    直前のユーザー空間:", "; ".join(f"{k} ×{v}" for k, v in cb.most_common(3)))
    print("    直後のユーザー空間:", "; ".join(f"{k} ×{v}" for k, v in ca.most_common(3)))
wcsv("i_flow_kernel_phase.csv", summ)
wcsv("i_flow_kernel_phase_syms.csv", syms)
