"""EPYC 7543 gomp の qr-gomp の trace：計時区間を「最初のタスクの前（pre）」「タスクの間（body）」「最後のタスクの後（post）」に分け、
同じ点の 3 回で Time の差が pre に入っているかを見る。

pre  ＝ depth 0 の最初のカーネルの開始 − stamp 0（区間の始まり）
post ＝ stamp 1 − depth 0 の最後のカーネルの終わり
body ＝ 残り
ramp ＝ 最初のカーネルから、32 本目のスレッドが最初のカーネルを始めるまで（全スレッドが仕事に入るまで）
出力：data/a_epyc_pre_runs.csv（1 回ずつ）、data/a_epyc_pre_delta.csv（同じ点の中で、最短の回からの差）
"""
from common import QRG, read_runs, trace_load, wcsv

P = 32
runs = [r for r in read_runs(QRG) if r["kind"] in ("trace", "tracetls", "perftrace")]
rows = []
for r in runs:
    meta, recs = trace_load(str(QRG / "trace" / r["tag"]))
    s0, s1 = meta["stamps"][0]["mono_ns"], meta["stamps"][1]["mono_ns"]
    d0 = [x for x in recs if x[9] == 0 and s0 <= x[0] <= s1]
    t_first = min(x[0] for x in d0)
    t_last = max(x[1] for x in d0)
    first_by_thr = {}
    for x in d0:
        first_by_thr[x[6]] = min(first_by_thr.get(x[6], 1 << 62), x[0])
    ft = sorted(first_by_thr.values())
    # 最初の dgeqrt（kern 1）の長さ
    g = sorted((x for x in d0 if x[8] == 1), key=lambda x: x[0])
    rows.append(dict(kind=r["kind"], size=r["size"], nb=r["nb"], round=r["round"],
                     time_ms=(s1 - s0) / 1e6, time_csv_ms=r["Time_sec"] * 1e3,
                     pre_ms=(t_first - s0) / 1e6, body_ms=(t_last - t_first) / 1e6, post_ms=(s1 - t_last) / 1e6,
                     nthr=len(ft), ramp_ms=(ft[-1] - ft[0]) / 1e6 if len(ft) else None,
                     first_geqrt_ms=(g[0][1] - g[0][0]) / 1e6))
wcsv("a_epyc_pre_runs.csv", rows)

# 同じ点の 3 回のなかで、最短の回からの差
delta = []
keys = sorted({(x["kind"], x["size"], x["nb"]) for x in rows})
for k in keys:
    g = [x for x in rows if (x["kind"], x["size"], x["nb"]) == k]
    b = min(g, key=lambda x: x["time_ms"])
    for x in g:
        if x is b:
            continue
        delta.append(dict(kind=k[0], size=k[1], nb=k[2], round=x["round"],
                          dtime_ms=x["time_ms"] - b["time_ms"], dpre_ms=x["pre_ms"] - b["pre_ms"],
                          dbody_ms=x["body_ms"] - b["body_ms"], dpost_ms=x["post_ms"] - b["post_ms"],
                          dtime_rel=(x["time_ms"] - b["time_ms"]) / b["time_ms"]))
wcsv("a_epyc_pre_delta.csv", delta)

# 表示：pre の大きさ、Time の差がどこに入るか
print("\n== pre・post（3 回の範囲）[ms] と Time に対する pre の割合")
for k in keys:
    g = [x for x in rows if (x["kind"], x["size"], x["nb"]) == k]
    pr = [x["pre_ms"] for x in g]
    ti = [x["time_ms"] for x in g]
    print(f"{k[0]:9s} {k[1]:5d} {k[2]:4d}  Time {min(ti):8.1f}〜{max(ti):8.1f}  pre {min(pr):6.2f}〜{max(pr):6.2f}"
          f"  post {min(x['post_ms'] for x in g):5.2f}〜{max(x['post_ms'] for x in g):5.2f}"
          f"  ramp {min(x['ramp_ms'] for x in g):5.2f}〜{max(x['ramp_ms'] for x in g):5.2f}")

print("\n== 差が大きい回（dtime ≥ 3 ms）：差のうち pre・body・post のどこか")
for d in sorted(delta, key=lambda d: -d["dtime_ms"]):
    if d["dtime_ms"] >= 3:
        print(f"{d['kind']:9s} {d['size']:5d} {d['nb']:4d} r{d['round']}  dT {d['dtime_ms']:7.2f}  "
              f"dpre {d['dpre_ms']:7.2f}  dbody {d['dbody_ms']:7.2f}  dpost {d['dpost_ms']:6.2f}")
