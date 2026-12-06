"""1 プロセス 1 行：runs.csv の Time と、shim ありの条件では計時区間の分解 → data/a_per_process.csv"""
from common import OUT, read_runs, load_rg, interval, write_csv

rows = []
for r in read_runs():
    assert r["exit"] == "0" and r["Time_sec"], r["tag"]
    d = {"kind": r["kind"], "bind": r["bind"], "warm": r["warm"], "round": r["round"], "Time_ms": r["Time_ms"]}
    if r["kind"].startswith(("none-def", "tm-def")):
        meta, stamps, regs = load_rg(r["tag"])
        d.update(interval(stamps, regs))
        assert abs(d["T"] - r["Time_ms"]) / r["Time_ms"] < 0.01 or abs(d["T"] - r["Time_ms"]) < 0.1, (r["tag"], d["T"], r["Time_ms"])
    rows.append(d)
assert len(rows) == 300
write_csv(OUT / "a_per_process.csv", rows)
print("a_per_process.csv", len(rows))
