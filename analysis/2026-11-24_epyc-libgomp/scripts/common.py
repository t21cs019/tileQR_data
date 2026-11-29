"""共通：データの場所、タスク数、obshim の出力の読み込み、モデル。data/ は読むだけ。
（前の作業 2026-11-24_task-overhead-cause/scripts/common.py から、ランタイム（rt）の列を足して写した）"""
import csv, json, math, os, re, statistics as st
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("LG_DATA", ROOT / "data"))      # LG_DATA は試運転用
PREV = ROOT.parent / "2026-11-24_task-overhead-cause" / "data"
ETA = ROOT.parent / "2026-10-27_gen4-kernel-term" / "data" / "eta_eff.csv"
RT_NAME = {"iomp": "libiomp5", "gomp": "libgomp"}


def ntasks(size, nb):
    """11-18 と同じ（タイルの QR のタスク数 n(n+1)(2n+1)/6、n = ceil(size/nb)）"""
    n = math.ceil(size / nb)
    return n * (n + 1) * (2 * n + 1) // 6


def median(x):
    x = [v for v in x if v is not None]
    return st.median(x) if x else None


def result_dirs(pattern="*_libgomp-ab_*"):
    return [d for d in sorted(DATA.glob(pattern)) if (d / "runs.csv").exists()]


def read_runs(d):
    rows = []
    with open(d / "runs.csv") as f:
        for r in csv.DictReader(f):
            for k in ("round", "threads", "size", "nb", "ib", "exit"):
                r[k] = int(r[k])
            for k in ("Time_sec", "GFlops"):
                r[k] = float(r[k]) if r.get(k) else None
            r["tag"] = f"{r['kind']}_{r['rt']}_p{r['threads']}_s{r['size']}_nb{r['nb']}_r{r['round']}"
            r["dir"] = d
            rows.append(r)
    return rows


def read_shim(path, time_sec=None):
    """obshim の jsonl。計時区間（stamp の差が Time に最も近い連続した組）の phase を選ぶ"""
    if not Path(path).exists():
        return None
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
    return dict(meta=meta, phase=phases.get(i + 1), callers=callers, win_len=dl, win_err=err, hz=meta["tsc_hz"])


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


def model_AB(config="epyc_s1_smt-off"):
    for r in csv.DictReader(open(ETA)):
        if r["config"] == config:
            return float(r["A_k"]), float(r["beta_k"])
    raise KeyError(config)


def t_model(W, p, size, nb, A, beta):
    """当てはめなしのモデル（11-18・前の作業と同じ）：W / (p·A·E_カーネル·E_並列)、E_並列 = 1/(1+x²)、x = √7.5·√p·nb/size"""
    x = math.sqrt(7.5) * math.sqrt(p) * nb / size
    return W / (p * A * 1e9 * nb / (nb + beta) / (1 + x * x))


def load_regions():
    """libgomp の中の区分（scripts/libgomp_regions_epyc.json）。preflight の機械語を見てから作る。無ければ None"""
    p = Path(__file__).resolve().parent / "libgomp_regions_epyc.json"
    if not p.exists():
        return None
    return [(r["name"], int(r["lo"], 16), int(r["hi"], 16)) for r in json.load(open(p))["regions"]]


def region_of(v, regions):
    for n, lo, hi in regions:
        if lo <= v < hi:
            return n
    return "other"
