"""共通：データの場所と、1 プロセスの jsonl（rgshim の出力）を区間ごとの時間に直す関数。元のデータは読むだけ。

- 本番：~/Download/epyc/startup-split_20261202/startup-split_20261202_061334/（runs.csv、rg/<tag>.jsonl）
- jsonl の形は plasma-bench の campaigns/2026-12-03_startup-split/shim/rgshim.c・check_rg.py のとおり：
  stamp.mono_ns と region.enter_ns・exit_ns は同じ CLOCK_MONOTONIC [ns]。thr_in_us・thr_out_us は主スレッドが GOMP_parallel に入った時刻からの µs。
  region.after_stamps = その領域の前の stamp の数（1 なら 1 つ目の計時区間の中、3 なら 2 つ目の区間の中）。warm = 1 は計時の前に shim が流した領域
- 計時区間 k の中の領域は 3 つ：①スレッドの生成（plasma_workspace_create の 1 つ目）②各スレッドの最初の malloc（2 つ目）③分解
"""
import csv
import json
import statistics as st
from pathlib import Path

import matplotlib

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data"
RUN = Path.home() / "Download/epyc/startup-split_20261202/startup-split_20261202_061334"

matplotlib.rcParams["font.family"] = "Noto Sans CJK JP"  # 既存の analysis の図と同じ


def read_runs():
    rows = []
    with open(RUN / "runs.csv") as f:
        for r in csv.DictReader(f):
            for k in ("round", "p", "size", "nb", "ib", "exit"):
                r[k] = int(r[k])
            r["Time_sec"] = float(r["Time_sec"])
            r["time2_sec"] = float(r["time2_sec"]) if r["time2_sec"] else None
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


def interval(stamps, regs, k):
    """計時区間 k の分解 [ms]：T（stamp の差）、r1・r2・r3（①②③の領域の長さ）、
    pre（区間の始め〜③の入り）、post（③の出〜区間の終わり）、①で最後のスレッドが入った時刻、
    ②でいちばん遅いスレッドの malloc（thr_out − thr_in の最大）、区間の中の rusage の差"""
    s0, s1 = stamps[2 * k], stamps[2 * k + 1]
    rr = [r for r in regs if r["warm"] == 0 and r["after_stamps"] == 2 * k + 1]
    assert len(rr) == 3, (k, len(rr))
    r1, r2, r3 = rr
    t0 = s0["mono_ns"]
    return {
        "T": (s1["mono_ns"] - t0) / 1e6,
        "r1": dur_ms(r1), "r2": dur_ms(r2), "r3": dur_ms(r3),
        "pre": (r3["enter_ns"] - t0) / 1e6,
        "post": (s1["mono_ns"] - r3["exit_ns"]) / 1e6,
        "r1_lastin": max(r1["thr_in_us"]) / 1e3,
        "r2_maxthr": max(o - i for i, o in zip(r2["thr_in_us"], r2["thr_out_us"])) / 1e3,
        "r2_medthr": st.median(o - i for i, o in zip(r2["thr_in_us"], r2["thr_out_us"])) / 1e3,
        "d_minflt": s1["minflt"] - s0["minflt"],
        "d_nvcsw": s1["nvcsw"] - s0["nvcsw"],
        "d_nivcsw": s1["nivcsw"] - s0["nivcsw"],
    }


def q(xs, f):
    xs = sorted(xs)
    n = len(xs)
    pos = f * (n - 1)
    lo = int(pos)
    hi = min(lo + 1, n - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def summ(xs):
    """中央値・四分位（q25, q75）・最小・最大"""
    return {"n": len(xs), "med": st.median(xs), "q25": q(xs, .25), "q75": q(xs, .75), "min": min(xs), "max": max(xs)}


def write_csv(path, rows):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.4f}" if isinstance(v, float) else v) for k, v in r.items()})
