"""
e：perf --call-graph（epyc-libgomp の perfg、libgomp・p = 32・size 4096・nb 32/64/128・round 1）の試料を、
計時区間を10等分した区間ごとに数える。区分：lacpy（連なりに dlacpy＝タイル形式への変換）、gomp（葉が libgomp）、
kern（PLASMA のカーネルか dgemm_kernel）、other。lacpy の試料を出したスレッドの数も数える。
出力：data/e_time_profile.csv
"""
import gzip, json, re, sys
from pathlib import Path
from collections import defaultdict
ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parents[1]/"data"
rows=[]
P=ROOT/Path("2026-11-24_epyc-libgomp/data/epyc_s1_smt-off_libgomp-ab_20261125_005013/perf")
HDR=re.compile(r"^\S.*?\s(\d+)\s+(\d+\.\d+):\s*(.*)$")
for nb in (32,64,128):
    st=P/f"perfg_gomp_p32_s4096_nb{nb}_r1"; w=json.load(open(f"{st}_gwindow.json"))
    t0,t1=w["start"],w["end"]; L=t1-t0
    bins=defaultdict(lambda: defaultdict(int)); tids=defaultdict(set)
    cur=None
    def done(cur):
        if cur is None: return
        t,tid,fr=cur
        lab="lacpy" if any("dlacpy" in x for x in fr) else ("gomp" if fr and "libgomp" in fr[0] else ("kern" if any("plasma_core_d" in x for x in fr) or (fr and "dgemm_kernel" in fr[0]) else "other"))
        b=int(10*(t-t0)/L); bins[b][lab]+=1
        if lab=="lacpy": tids[b].add(tid)
    with gzip.open(f"{st}.script.gz","rt",errors="replace") as f:
        for line in f:
            if not line.strip(): done(cur); cur=None; continue
            if line[0] not in "\t ":
                m=HDR.match(line.rstrip("\n"))
                if m and "PERF_RECORD" not in m.group(3) and t0<=float(m.group(2))<=t1: cur=(float(m.group(2)),m.group(1),[])
                else: cur=None
            elif cur is not None: cur[2].append(line.strip())
        done(cur)
    print(f"nb {nb} T={L*1e3:.1f} ms; 10 区間ごと（lacpy/gomp/kern/other、lacpy のスレッド数）")
    for b in range(10):
        d=bins[b]; print(f"  {b}: {d['lacpy']:4d} {d['gomp']:5d} {d['kern']:5d} {d['other']:4d}  thr={len(tids[b])}")
        rows.append(dict(nb=nb, T_ms=L*1e3, bin=b, lacpy=d['lacpy'], gomp=d['gomp'], kern=d['kern'], other=d['other'], lacpy_threads=len(tids[b])))
import csv
with open(OUT/"e_time_profile.csv","w",newline="") as f:
    wr=csv.DictWriter(f, fieldnames=list(rows[0])); wr.writeheader(); wr.writerows(rows)
