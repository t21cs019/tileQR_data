"""不老・弐（p = 192）の 11-24 の perf（round 1 の 10 回、script.gz があるもの）：計時区間の中の時間の流れ。

perf script の各試料（comm tid time: addr sym (dso)）を、区間の始まり（_window.json の start）からの時刻で 1 ms ごとに分け、
- 動いている CPU の数の目安 ＝ 試料数 ÷ (freq × 1 ms)
- 区分：kernel（アドレスが ffffffff…）、libgomp、OpenBLAS（blas_memory_* は alloc、それ以外は compute）、core_blas、その他
- そのビンで試料が出たスレッド（tid）の数
を数える。さらに、各スレッドが区間の中で最初に試料を出した時刻（＝スレッドが動き始めた時刻の目安）を並べる。
出力：data/f_flow_timeline.csv（回 × ビン）、data/f_flow_threads.csv（回 × スレッドの最初の試料の時刻）、data/f_flow_summary.csv
注意：perf つきの Time は素の時間の 1.3〜2 倍（perf の負荷）。ここでは「区間の中のどこに何があるか」だけを見る。
"""
import gzip
import json
import re
from collections import Counter, defaultdict

from common import FLOW, wcsv

LINE = re.compile(r"^\s*(\S.*?)\s+(\d+)\s+(\d+\.\d+):\s+(?:\d+\s+\S+:\s+)?([0-9a-f]+)\s+(\S+)\s+\((.*)\)\s*$")


def cat(addr, sym, dso):
    if addr.startswith("ffffffff"):
        return "kernel"
    if "libgomp" in dso:
        return "omp"
    if "openblas" in dso:
        return "alloc" if sym.startswith("blas_memory") else "compute"
    if "core_blas" in dso:
        return "core_blas"
    if "libplasma" in dso:
        return "plasma"
    if "libc" in dso:
        return "libc"
    return "other"


CATS = ["kernel", "omp", "alloc", "compute", "core_blas", "plasma", "libc", "other"]
tl, th, sm = [], [], []
for sc in sorted((FLOW / "perf").glob("perf_*.script.gz")):
    tag = sc.name.replace(".script.gz", "")
    w = json.load(open(FLOW / "perf" / f"{tag}_window.json"))
    s0, s1, freq = w["start"], w["end"], w["freq"]
    size, nb = int(re.search(r"_s(\d+)_", tag).group(1)), int(re.search(r"_nb(\d+)_", tag).group(1))
    bins = defaultdict(Counter)
    tids = defaultdict(set)
    first = {}
    pid = None
    nbin = int((s1 - s0) * 1000) + 1
    for line in gzip.open(sc, "rt", errors="replace"):
        m = LINE.match(line)
        if not m:
            continue
        comm, tid, t, addr, sym, dso = m.groups()
        if not comm.startswith("plasmatest"):
            continue
        t = float(t)
        if t < s0 or t > s1:
            continue
        b = int((t - s0) * 1000)
        c = cat(addr, sym.split("+")[0], dso)
        bins[b][c] += 1
        tids[b].add(tid)
        first.setdefault(tid, t - s0)
    for b in range(nbin):
        row = dict(tag=tag, size=size, nb=nb, t_ms=b, ncpu=sum(bins[b].values()) / (freq * 1e-3), nthr=len(tids[b]))
        for c in CATS:
            row[c] = bins[b][c] / (freq * 1e-3)
        tl.append(row)
    ft = sorted(first.values())
    for i, v in enumerate(ft):
        th.append(dict(tag=tag, size=size, nb=nb, rank=i, first_ms=v * 1e3))
    tot = Counter()
    for b in range(nbin):
        tot.update(bins[b])
    n = sum(tot.values())
    # 区間の最初の 20 ms の中身
    head = Counter()
    for b in range(min(20, nbin)):
        head.update(bins[b])
    hn = sum(head.values())
    sm.append(dict(tag=tag, size=size, nb=nb, time_ms=(s1 - s0) * 1e3, nthreads_seen=len(ft),
                   t_10thr_ms=ft[9] * 1e3 if len(ft) > 9 else None,
                   t_96thr_ms=ft[95] * 1e3 if len(ft) > 95 else None,
                   t_all_ms=ft[-1] * 1e3 if ft else None,
                   busy_frac=n / (freq * (s1 - s0) * 192),
                   **{f"frac_{c}": tot[c] / n for c in CATS},
                   **{f"head20_{c}": head[c] / hn if hn else 0 for c in ("kernel", "omp", "compute")}))
    print(f"{tag}: Time {(s1-s0)*1e3:.1f} ms、スレッド {len(ft)} 本、最初の試料の時刻：10 本目 {ft[9]*1e3:.1f}、"
          f"96 本目 {ft[95]*1e3:.1f}、最後 {ft[-1]*1e3:.1f} ms。CPU の埋まり {n/(freq*(s1-s0)*192):.2f}。"
          f"kernel {tot['kernel']/n:.2f} omp {tot['omp']/n:.2f} compute {(tot['compute']+tot['core_blas'])/n:.2f} alloc {tot['alloc']/n:.2f}")
wcsv("f_flow_timeline.csv", tl)
wcsv("f_flow_threads.csv", th)
wcsv("f_flow_summary.csv", sm)
