#!/usr/bin/env python3
"""strace -f -ttt の出力を、計時区間（obshim の stamp、CLOCK_REALTIME）の中と外に分けて数える。標準ライブラリだけ。

strace -ttt の時刻は CLOCK_REALTIME の秒。obshim の stamp の real_ns と同じ軸。
-f の出力は "<pid> <time> <syscall>(...)" の形。"<... xxx resumed>" は数えない（始まりの行で数える）。
引数：<strace の出力> --shim <jsonl> --time <plasmatest の Time> --out <csv>
"""
import argparse
import collections
import csv
import gzip
import json
import re

ap = argparse.ArgumentParser()
ap.add_argument("trace")
ap.add_argument("--shim", required=True)
ap.add_argument("--time", type=float, default=0.0)
ap.add_argument("--out", required=True)
a = ap.parse_args()

st = [json.loads(l) for l in open(a.shim)]
st = [s for s in st if s.get("type") == "stamp"]
best = None
for i in range(len(st) - 1):
    d = (st[i + 1]["real_ns"] - st[i]["real_ns"]) * 1e-9
    err = abs(d - a.time) if a.time > 0 else 0
    if best is None or err < best[0]:
        best = (err, i)
    if a.time <= 0:
        break
i = best[1]
ws, we = st[i]["real_ns"] * 1e-9, st[i + 1]["real_ns"] * 1e-9

LINE = re.compile(r"^(?:\[pid\s+)?(\d+)\]?\s+(\d+\.\d+)\s+(?!<\.\.\.)([a-z_0-9]+)\(")
cnt = collections.defaultdict(lambda: [0, 0, 0])   # before, in, after
op = gzip.open if a.trace.endswith(".gz") else open
with op(a.trace, "rt", errors="replace") as f:
    for line in f:
        m = LINE.match(line)
        if not m:
            continue
        t, name = float(m.group(2)), m.group(3)
        cnt[name][0 if t < ws else (1 if t <= we else 2)] += 1
with open(a.out, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["syscall", "before", "in_window", "after", "window_len_sec"])
    for k, v in sorted(cnt.items(), key=lambda kv: -kv[1][1]):
        w.writerow([k, *v, f"{we - ws:.6f}"])
print(f"[reduce_strace] window {we - ws:.4f}s; " +
      ", ".join(f"{k}={v[1]}" for k, v in sorted(cnt.items(), key=lambda kv: -kv[1][1])[:6]))
