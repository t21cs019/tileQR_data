"""EPYC 7543 gomp の qr-gomp の trace：同じ点の 3 回で、遅い回の遅れが「区間のどこで」入るかを見る。

1. 進み具合：終わった depth 0 のタスクの数が全体の q（1, 5, 10, 25, 50, 75, 90, 100%）に届いた時刻（stamp 0 から）。
   同じ点の最短の回との差を lag(q) とする。遅れが区間の最初に一度だけ入るなら lag(1%) ≈ lag(100%)、
   区間全体に広がるなら lag(q) は q とともに増える
2. 遅れの中身：body の差 ＝ タスクが遅くなった分（busy の合計の差 ÷ p）＋ 空き（それ以外）
出力：data/b_epyc_lag.csv（dT ≥ 3 ms の回）、data/b_epyc_lag_summary.csv
"""
from common import QRG, read_runs, trace_load, wcsv

P = 32
QS = [0.01, 0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 1.00]
runs = [r for r in read_runs(QRG) if r["kind"] in ("trace", "tracetls", "perftrace")]


def prof(tag):
    meta, recs = trace_load(str(QRG / "trace" / tag))
    s0, s1 = meta["stamps"][0]["mono_ns"], meta["stamps"][1]["mono_ns"]
    d0 = [x for x in recs if x[9] == 0 and s0 <= x[0] <= s1]
    ends = sorted(x[1] for x in d0)
    n = len(ends)
    tq = [(ends[max(0, min(n - 1, round(q * n) - 1))] - s0) / 1e6 for q in QS]
    busy = sum(x[1] - x[0] for x in d0) / 1e6
    return dict(time=(s1 - s0) / 1e6, tq=tq, busy=busy, n=n)


pr = {r["tag"]: (r, prof(r["tag"])) for r in runs}
out = []
keys = sorted({(r["kind"], r["size"], r["nb"]) for r in runs})
for k in keys:
    g = [v for v in pr.values() if (v[0]["kind"], v[0]["size"], v[0]["nb"]) == k]
    b = min(g, key=lambda v: v[1]["time"])
    for r, p in g:
        if r is b[0]:
            continue
        dT = p["time"] - b[1]["time"]
        if dT < 3:
            continue
        row = dict(kind=k[0], size=k[1], nb=k[2], round=r["round"], time_fast_ms=b[1]["time"], dT_ms=dT)
        for q, a, c in zip(QS, p["tq"], b[1]["tq"]):
            row[f"lag{int(q*100)}_ms"] = a - c
        row["dbusy_per_p_ms"] = (p["busy"] - b[1]["busy"]) / P
        out.append(row)
wcsv("b_epyc_lag.csv", out)

# まとめ：遅れの何割が、終わったタスクが 5% に届くまでに入っているか
summ = []
for row in out:
    summ.append(dict(kind=row["kind"], size=row["size"], nb=row["nb"], round=row["round"], dT_ms=row["dT_ms"],
                     frac_by5=row["lag5_ms"] / row["dT_ms"], frac_by50=row["lag50_ms"] / row["dT_ms"],
                     frac_busy=row["dbusy_per_p_ms"] / row["dT_ms"]))
wcsv("b_epyc_lag_summary.csv", summ)

print("kind      size  nb  r   dT   | lag 1% 5% 10% 25% 50% 75% 90% 100% [ms] | dbusy/p")
for row in sorted(out, key=lambda r: -r["dT_ms"]):
    lags = " ".join(f"{row[f'lag{int(q*100)}_ms']:6.1f}" for q in QS)
    print(f"{row['kind']:9s} {row['size']:5d} {row['nb']:3d} r{row['round']} {row['dT_ms']:6.1f} | {lags} | {row['dbusy_per_p_ms']:6.1f}")

for lo, hi in ((3, 6), (6, 1e9)):
    s = [x for x in summ if lo <= x["dT_ms"] < hi]
    n5 = sum(1 for x in s if x["frac_by5"] >= 0.5)
    n50 = sum(1 for x in s if x["frac_by50"] >= 0.5)
    print(f"dT {lo}〜{hi if hi < 1e9 else '':}ms: {len(s)} 回。5% までに半分以上 {n5} 回、50% までに半分以上 {n50} 回")
