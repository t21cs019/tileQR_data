"""共通：データの場所、タスク数、obshim の出力の読み込み。data/ は読むだけ。"""
import csv, glob, json, math, os, re, statistics as st
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("TAU_DATA", ROOT / "data"))   # TAU_DATA は試運転用（ローカルの出力で動作を確かめる）
D1118 = ROOT.parent / "2026-11-18_epyc-perf-breakdown" / "data" / "epyc_s1_smt-off_perf-breakdown_20261118_095221"


def ntasks(size, nb):
    """11-18 と同じ（タイルの QR のタスク数 n(n+1)(2n+1)/6、n = ceil(size/nb)）"""
    n = math.ceil(size / nb)
    return n * (n + 1) * (2 * n + 1) // 6


def median(x):
    x = [v for v in x if v is not None]
    return st.median(x) if x else None


def is_sweep(d):
    """ib を振った実行（1_run.sh の IB_SWEEP=1）か"""
    return any("IB_SWEEP=1" in l for l in open(d / "meta.txt"))


def result_dirs(pattern="*_tau-cause_*", sweep=False):
    """data/ の下の計測結果（1_run.sh の出力）。機種は meta.txt の config から。sweep=True なら ib を振ったものだけ、False なら除く"""
    out = []
    for d in sorted(DATA.glob(pattern)):
        if not (d / "runs.csv").exists() or is_sweep(d) != sweep:
            continue
        cfg = next((l.split(":", 1)[1].strip() for l in open(d / "meta.txt") if l.startswith("config:")), d.name)
        # 過去の最適な ib で流したもの（IB_TABLE）は、ib = nb/4 の本体と混ぜないよう別の名前にする
        if any(re.search(r"IB_TABLE=\S", l) for l in open(d / "meta.txt")):
            cfg += "@bestib"
        # 12-01 の AOBA の perf のジョブ（p = 64、ib = nb/4。11-25 の本体と同じ条件だが別の日・別のノード）は、本体と混ぜない
        cfg += SEPARATE.get(d.name, "")
        out.append((cfg, d))
    return out


# 同じ config・同じ条件でも、別に扱うディレクトリ（名前 → config に足す接尾辞）
SEPARATE = {"aoba-b_s1_smt-off_tau-cause_20261201_113816": "@perf1201"}


def read_runs(d, sweep=False):
    rows = []
    with open(d / "runs.csv") as f:
        for r in csv.DictReader(f):
            for k in ("round", "threads", "size", "nb", "ib", "exit"):
                r[k] = int(r[k])
            for k in ("Time_sec", "GFlops"):
                r[k] = float(r[k]) if r.get(k) else None
            r["tag"] = (f"{r['kind']}_p{r['threads']}_s{r['size']}_nb{r['nb']}_ib{r['ib']}_r{r['round']}" if sweep
                        else f"{r['kind']}_p{r['threads']}_s{r['size']}_nb{r['nb']}_r{r['round']}")
            rows.append(r)
    return rows


def read_shim(path, time_sec=None):
    """obshim の jsonl。計時区間（stamp の差が Time に最も近い連続した組）の phase を選ぶ"""
    meta, stamps, phases, callers = None, [], {}, []
    for l in open(path):
        d = json.loads(l)
        t = d["type"]
        if t == "meta":
            meta = d
        elif t == "stamp":
            stamps.append(d)
        elif t == "phase":
            phases[d["phase"]] = d
        elif t == "caller":
            callers.append(d)
    best = None
    for i in range(len(stamps) - 1):
        dl = (stamps[i + 1]["mono_ns"] - stamps[i]["mono_ns"]) * 1e-9
        err = abs(dl - time_sec) / time_sec if time_sec else 0
        if best is None or err < best[0]:
            best = (err, i, dl)
    if best is None:
        return None
    err, i, dl = best
    s0, s1 = stamps[i], stamps[i + 1]
    return dict(meta=meta, phase=phases.get(i + 1), callers=callers, win_len=dl, win_err=err,
                minflt=s1["minflt"] - s0["minflt"], majflt=s1["majflt"] - s0["majflt"],
                nvcsw=s1["nvcsw"] - s0["nvcsw"], nivcsw=s1["nivcsw"] - s0["nivcsw"], hz=meta["tsc_hz"])


def hist_quantile(h, q):
    """log2(サイクル) のヒストグラムの分位点（ビンの下端 2^b）"""
    tot = sum(h)
    if not tot:
        return None
    c = 0
    for b, v in enumerate(h):
        c += v
        if c >= q * tot:
            return 2 ** b
    return 2 ** (len(h) - 1)
