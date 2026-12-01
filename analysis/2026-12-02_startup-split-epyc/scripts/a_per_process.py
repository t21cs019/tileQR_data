"""1 プロセスに 1 行の表を作る：runs.csv の Time と、jsonl から計時区間の分解（common.interval）と warm の領域の長さ。
出力：data/a_per_process.csv（750 行、noshim を除く）。rep2 は 2 つ目の区間も k2_ の列に入れる。
確かめ：stamp の差（T）と plasmatest の Time の差の最大を表示する。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import OUT, dur_ms, interval, load_rg, read_runs, write_csv  # noqa: E402

rows = []
maxrel = 0
for r in read_runs():
    if r["kind"] == "noshim":
        continue
    meta, stamps, regs = load_rg(r["tag"])
    w = [x for x in regs if x["warm"] == 1]
    o = {k: r[k] for k in ("tag", "round", "kind", "p", "size", "warm", "wait")}
    o["Time_ms"] = r["Time_sec"] * 1e3
    o["warm_ms"] = dur_ms(w[0]) if w else ""
    o["warm_lastin"] = max(w[0]["thr_in_us"]) / 1e3 if w else ""
    iv = interval(stamps, regs, 0)
    o.update(iv)
    maxrel = max(maxrel, abs(iv["T"] / o["Time_ms"] - 1))
    if r["kind"] == "rep2":
        o["Time2_ms"] = r["time2_sec"] * 1e3
        for k, v in interval(stamps, regs, 1).items():
            o["k2_" + k] = v
    rows.append(o)
keys = []
for o in rows:
    keys += [k for k in o if k not in keys]
rows = [{k: o.get(k, "") for k in keys} for o in rows]
write_csv(OUT / "a_per_process.csv", rows)
print(len(rows), "rows; max |T(stamp)/Time - 1| =", f"{maxrel * 100:.2f}%")
