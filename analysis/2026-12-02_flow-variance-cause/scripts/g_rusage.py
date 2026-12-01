"""obshim の stamp に残っている getrusage(RUSAGE_SELF)（プロセス全体）の差を、計時区間の中で取る：
  dminflt（小さいページフォルト）、dnvcsw（自分から CPU を譲った回数：futex で眠るなど）、dnivcsw（CPU を取られた回数）
と Time の関係を、不老・弐（11-24、p = 192）と EPYC 7543 gomp（12-01、p = 32）で見る。

速い・遅いの分け方：同じ点（kind, size, nb）の中の最短の Time からの差 dT。不老・弐は 3 回、EPYC は 3 回しかないので、
「遅い水準」は dT > 6 ms（11-10 の report の ex > 6 ms にそろえる）で読む。perf つきの回は perf の負荷が大きいので分けて表示する。
出力：data/g_rusage_runs.csv、data/g_rusage_summary.csv
"""
import json
import statistics as st

from common import FLOW, QRG, read_runs, wcsv


def stamps(path):
    s = {}
    for line in open(path):
        o = json.loads(line)
        if o.get("type") == "stamp":
            s[o["i"]] = o
    return s


rows = []
for mach, d, p in (("flow2", FLOW, 192), ("epyc7543", QRG, 32)):
    for r in read_runs(d):
        f = d / "shim" / f"{r['tag']}.jsonl"
        if not f.exists():
            continue
        s = stamps(f)
        if 0 not in s or 1 not in s:
            continue
        a, b = s[0], s[1]
        rows.append(dict(machine=mach, kind=r["kind"], size=r["size"], nb=r["nb"], round=r["round"],
                         time_ms=(b["mono_ns"] - a["mono_ns"]) / 1e6,
                         minflt_before=a["minflt"], dminflt=b["minflt"] - a["minflt"], dmajflt=b["majflt"] - a["majflt"],
                         dnvcsw=b["nvcsw"] - a["nvcsw"], dnivcsw=b["nivcsw"] - a["nivcsw"],
                         nvcsw_before=a["nvcsw"], nivcsw_before=a["nivcsw"]))
# 同じ点の最短からの差
for k in {(x["machine"], x["kind"], x["size"], x["nb"]) for x in rows}:
    g = [x for x in rows if (x["machine"], x["kind"], x["size"], x["nb"]) == k]
    tmin = min(x["time_ms"] for x in g)
    fast = min(g, key=lambda x: x["time_ms"])
    for x in g:
        x["dT_ms"] = x["time_ms"] - tmin
        x["d_dminflt"] = x["dminflt"] - fast["dminflt"]
        x["d_dnvcsw"] = x["dnvcsw"] - fast["dnvcsw"]
        x["d_dnivcsw"] = x["dnivcsw"] - fast["dnivcsw"]
rows.sort(key=lambda x: (x["machine"], x["kind"], x["size"], x["nb"], x["round"]))
wcsv("g_rusage_runs.csv", rows)

summ = []
print("machine  kind      size  nb  r   Time     dT | dminflt dnvcsw dnivcsw | 区間の前の nvcsw nivcsw")
for x in rows:
    if x["machine"] == "flow2" or x["kind"] in ("stamp", "trace"):
        print(f"{x['machine']:8s} {x['kind']:9s} {x['size']:5d} {x['nb']:3d} r{x['round']} {x['time_ms']:8.1f} {x['dT_ms']:6.1f} |"
              f" {x['dminflt']:7d} {x['dnvcsw']:6d} {x['dnivcsw']:6d} | {x['nvcsw_before']:5d} {x['nivcsw_before']:5d}")
print()
for mach in ("flow2", "epyc7543"):
    for kinds, lab in ((("stamp", "pass", "tls", "trace", "tracetls"), "perf なし"), (("perf", "perftls", "perftrace"), "perf つき")):
        g = [x for x in rows if x["machine"] == mach and x["kind"] in kinds]
        if not g:
            continue
        for lo, hi, l2 in ((-1, 3, "dT < 3"), (6, 1e9, "dT > 6")):
            s = [x for x in g if lo < x["dT_ms"] <= hi] if lo >= 0 else [x for x in g if x["dT_ms"] < hi]
            if not s:
                continue
            row = dict(machine=mach, perf=lab, group=l2, n=len(s),
                       med_dnivcsw=st.median(x["dnivcsw"] for x in s), med_dnvcsw=st.median(x["dnvcsw"] for x in s),
                       med_dminflt=st.median(x["dminflt"] for x in s),
                       med_d_dnivcsw=st.median(x["d_dnivcsw"] for x in s), med_d_dnvcsw=st.median(x["d_dnvcsw"] for x in s),
                       med_d_dminflt=st.median(x["d_dminflt"] for x in s))
            summ.append(row)
            print(f"{mach:8s} {lab:7s} {l2:7s} n={len(s):3d}  nivcsw {row['med_dnivcsw']:6.0f}（最短の回との差 {row['med_d_dnivcsw']:+5.0f}）"
                  f"  nvcsw {row['med_dnvcsw']:6.0f}（{row['med_d_dnvcsw']:+5.0f}）  minflt {row['med_dminflt']:7.0f}（{row['med_d_dminflt']:+6.0f}）")
wcsv("g_rusage_summary.csv", summ)
