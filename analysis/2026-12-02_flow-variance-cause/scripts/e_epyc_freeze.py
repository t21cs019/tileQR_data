"""EPYC 7543 gomp の qr-gomp の trace：伸びたタスクが「同じ時刻にそろって」止まっていたか（全体が止まる＝freeze）を調べる。

各回で、時刻 t に「動いているタスク（depth 0）」のうち「その時点で 1 ms 以上、中央値の 5 倍を超えて伸びている」ものの割合を見るのは重いので、
代わりに：伸びたタスク（d_epyc_stretch.csv）を回ごとに集め、その全部に共通する時間 [max(t0), min(t1)] があるかを見る。
共通部分の長さ ≈ 伸びの大きさ なら、そのあいだ全スレッドが同時に止まっていた（freeze）と読める。
さらに freeze の間に「新しく始まったタスク」・「終わったタスク」が何本あるかも数える（0 なら本当に全部止まっていた）。
出力：data/e_epyc_freeze.csv（伸び ≥ 3 ms のタスクを 3 本以上含む回）
"""
import csv
import statistics as st

from common import OUT, QRG, trace_load, wcsv

KN = {"dgeqrt": 1, "dtsqrt": 2, "dormqr": 3, "dtsmqr": 4}
st_rows = list(csv.DictReader(open(OUT / "d_epyc_stretch.csv")))
runs = {}
for r in st_rows:
    if float(r["excess_ms"]) >= 3:
        runs.setdefault((r["kind"], int(r["size"]), int(r["nb"]), int(r["round"])), []).append(r)

out = []
for (kind, size, nb, rnd), _ in sorted(runs.items()):
    tag = f"{kind}_p32_s{size}_nb{nb}_r{rnd}"
    meta, recs = trace_load(str(QRG / "trace" / tag))
    s0, s1 = meta["stamps"][0]["mono_ns"], meta["stamps"][1]["mono_ns"]
    d0 = [x for x in recs if x[9] == 0 and s0 <= x[0] <= s1]
    med = {k: st.median([x[1] - x[0] for x in d0 if x[8] == k]) for k in set(x[8] for x in d0)}
    big = [x for x in d0 if (x[1] - x[0] - med[x[8]]) >= 3e6 and (x[1] - x[0]) >= 5 * med[x[8]]]
    if len(big) < 3:
        continue
    # 伸びの大きさでまとまりに分ける（±1 ms）
    big.sort(key=lambda x: x[1] - x[0] - med[x[8]])
    groups, cur = [], [big[0]]
    for x in big[1:]:
        if (x[1] - x[0] - med[x[8]]) - (cur[-1][1] - cur[-1][0] - med[cur[-1][8]]) <= 1e6:
            cur.append(x)
        else:
            groups.append(cur)
            cur = [x]
    groups.append(cur)
    for g in groups:
        if len(g) < 3:
            continue
        a, b = max(x[0] for x in g), min(x[1] for x in g)
        ex = st.median([(x[1] - x[0] - med[x[8]]) / 1e6 for x in g])
        started = sum(1 for x in d0 if a < x[0] < b)
        ended = sum(1 for x in d0 if a < x[1] < b)
        running = sum(1 for x in d0 if x[0] <= a and x[1] >= b)
        out.append(dict(kind=kind, size=size, nb=nb, round=rnd, n_stretched=len(g), n_cpus=len({x[7] for x in g}),
                        excess_med_ms=ex, common_ms=(b - a) / 1e6 if b > a else 0.0, at_frac=(a - s0) / (s1 - s0),
                        started_in=started, ended_in=ended, running_through=running))
wcsv("e_epyc_freeze.csv", out)
print("kind      size  nb  r | 本数 CPU数 | 伸び  共通の長さ  位置 | その間に始まった・終わった・通して動いていた")
for o in out:
    print(f"{o['kind']:9s} {o['size']:5d} {o['nb']:3d} r{o['round']} | {o['n_stretched']:4d} {o['n_cpus']:4d} |"
          f" {o['excess_med_ms']:5.2f} {o['common_ms']:7.2f} @{o['at_frac']:.2f} | {o['started_in']:4d} {o['ended_in']:4d} {o['running_through']:4d}")
