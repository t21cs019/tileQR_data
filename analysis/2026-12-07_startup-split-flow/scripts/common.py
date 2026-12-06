"""共通：データの場所と、1 プロセスの jsonl（rgshim の出力）を区間の時間に直す関数。元のデータは読むだけ。

- データ：~/Download/flow/startup-split-flow_20261207_025930/（runs.csv 300 行、rg/<tag>.jsonl 200 個）
  不老・弐（EPYC 9965、t1-single）、p 192・size 1024・nb 192・ib 48、6 条件 × 50 回（plasma-bench feat/flow-startup-split 668c793）
- jsonl の形は EPYC の解析（analysis/2026-12-02_startup-split-epyc/scripts/common.py）と同じ：
  stamp.mono_ns と region.enter_ns・exit_ns は同じ CLOCK_MONOTONIC [ns]。thr_in_us・thr_out_us は主スレッドが GOMP_parallel に入った時刻からの µs。
  region.after_stamps = 1 は計時区間の中、warm = 1 は計時の前に shim が流した領域
- 計時区間の中の領域は 3 つ：①スレッドの生成 ②各スレッドの最初の malloc ③分解
"""
import csv
import json
import statistics as st
from pathlib import Path

import matplotlib

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data"
RUN = Path.home() / "Download/flow/startup-split-flow_20261207_025930"

KINDS = ["noshim", "none-def", "tm-def", "noshim-nobind", "none-def-nobind", "tm-def-nobind"]
LABEL = {
    "noshim": "固定あり・shim なし", "none-def": "固定あり・温めない", "tm-def": "固定あり・温める",
    "noshim-nobind": "固定なし・shim なし", "none-def-nobind": "固定なし・温めない", "tm-def-nobind": "固定なし・温める",
}
SLOW_MS = 24.0  # 固定ありの 2 つのかたまりの境目（18〜21 ms と 26 ms 以上の間が空いている）

matplotlib.rcParams["font.family"] = "Noto Sans CJK JP"  # 既存の analysis の図と同じ


def read_runs():
    rows = []
    with open(RUN / "runs.csv") as f:
        for r in csv.DictReader(f):
            r["round"] = int(r["round"])
            r["Time_ms"] = float(r["Time_sec"]) * 1e3
            rows.append(r)
    return rows


def load_rg(tag):
    meta, stamps, regs = None, [], []
    with open(RUN / "rg" / f"{tag}.jsonl") as f:
        for line in f:
            d = json.loads(line)
            if d["type"] == "meta":
                meta = d
            elif d["type"] == "stamp":
                stamps.append(d)
            else:
                regs.append(d)
    return meta, stamps, regs


def dur_ms(r):
    return (r["exit_ns"] - r["enter_ns"]) / 1e6


def interval(stamps, regs):
    """計時区間の分解 [ms]：T（stamp の差）、r1・r2・r3、pre・post、warm の領域の長さ、
    ①でスレッドが入った時刻（最後・中央値）、②の各スレッドの malloc の時間（最大・中央値）、区間の中の rusage の差"""
    s0, s1 = stamps[0], stamps[1]
    rr = [r for r in regs if r["warm"] == 0 and r["after_stamps"] == 1]
    assert len(rr) == 3, len(rr)
    assert all(r["nthr"] == 192 for r in rr), [r["nthr"] for r in rr]
    w = [r for r in regs if r["warm"] == 1]
    r1, r2, r3 = rr
    t0 = s0["mono_ns"]
    m2 = [o - i for i, o in zip(r2["thr_in_us"], r2["thr_out_us"])]
    return {
        "T": (s1["mono_ns"] - t0) / 1e6,
        "r1": dur_ms(r1), "r2": dur_ms(r2), "r3": dur_ms(r3),
        "pre": (r3["enter_ns"] - t0) / 1e6,
        "post": (s1["mono_ns"] - r3["exit_ns"]) / 1e6,
        "warm": dur_ms(w[0]) if w else None,
        "r1_lastin": max(r1["thr_in_us"]) / 1e3,
        "r1_medin": st.median(r1["thr_in_us"]) / 1e3,
        "r2_maxthr": max(m2) / 1e3,
        "r2_medthr": st.median(m2) / 1e3,
        "r2_nthr_gt6": sum(v > 6000 for v in m2),  # ② で malloc に 6 ms を超えたスレッドの数
        "d_minflt": s1["minflt"] - s0["minflt"],
        "d_nvcsw": s1["nvcsw"] - s0["nvcsw"],
        "d_nivcsw": s1["nivcsw"] - s0["nivcsw"],
    }


def q(xs, f):
    xs = sorted(xs)
    pos = f * (len(xs) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def summ(xs):
    """中央値・四分位・最小・最大・平均・SD"""
    return {"n": len(xs), "med": st.median(xs), "q25": q(xs, .25), "q75": q(xs, .75),
            "min": min(xs), "max": max(xs), "mean": st.mean(xs), "sd": st.stdev(xs) if len(xs) > 1 else 0.0}


def write_csv(path, rows):
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.4f}" if isinstance(v, float) else ("" if v is None else v)) for k, v in r.items()})
