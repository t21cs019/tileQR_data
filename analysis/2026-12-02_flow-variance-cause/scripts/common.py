"""共通：データの場所と読み込み。元のデータは読むだけ。

- EPYC 7543 gomp の QR（trace つき）：~/Download/epyc/qr-gomp_20261201/.../epyc_s1_smt-off_gomp_qr-gomp_20261201_223913/
  trace の読み方は plasma-bench の campaigns/2026-12-02_qr-gomp/check_trace.py の load() をそのまま使う
  （t0・t1 と json の stamps[].mono_ns は同じ CLOCK_MONOTONIC [ns]）
- 不老・弐の perf つき計測（11-24）：~/Download/flow/flow2-t1_s1_smt-off_tau-cause_20261124_225430/
- EPYC 7543 gomp の bench（検算なし、12-02）：~/Download/epyc/bench-gomp_testn_20261202/
"""
import csv
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data"
QRG = Path.home() / "Download/epyc/qr-gomp_20261201/results/benchmark/epyc_s1_smt-off_gomp_qr-gomp_20261201_223913"
CAMP = Path.home() / "Workspace/plasma-bench/scripts/hpc/epyc7543/campaigns/2026-12-02_qr-gomp"
FLOW = Path.home() / "Download/flow/flow2-t1_s1_smt-off_tau-cause_20261124_225430"
BENCH_TESTN = Path.home() / "Download/epyc/bench-gomp_testn_20261202"

sys.path.insert(0, str(CAMP))
from check_trace import load as trace_load  # noqa: E402,F401


def read_runs(d):
    rows = []
    with open(d / "runs.csv") as f:
        for r in csv.DictReader(f):
            for k in ("round", "threads", "size", "nb", "ib", "exit"):
                r[k] = int(r[k])
            r["Time_sec"] = float(r["Time_sec"]) if r.get("Time_sec") else None
            r["tag"] = f"{r['kind']}_p{r['threads']}_s{r['size']}_nb{r['nb']}_r{r['round']}"
            rows.append(r)
    return rows


def median(x):
    x = [v for v in x if v is not None]
    return st.median(x) if x else None


def wcsv(name, rows):
    OUT.mkdir(exist_ok=True)
    if not rows:
        return
    keys = list(rows[0].keys())
    with open(OUT / name, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.6g}" if isinstance(v, float) else v) for k, v in r.items()})
    print(f"[write] data/{name} ({len(rows)} 行)")
