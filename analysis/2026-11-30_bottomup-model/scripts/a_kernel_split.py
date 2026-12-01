"""
a：perf --call-graph dwarf（11-25 epyc-libgomp の perfg、EPYC 7543・p = 32・libgomp・size 4096・nb 32/64/128・round 1・299 Hz）
の試料を、呼び出しの連なりにある PLASMA のカーネル（plasma_core_d*）ごとに分け、
カーネルごとの CPU 時間と、β から出した計算時間（flops / (A·E(nb))、全カーネル共通の A・β）を比べる。
出力：data/a_kernel_split.csv（カーネルごと）、data/a_sample_class.csv（試料の区分）
"""
import gzip, json, re, sys
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "2026-11-17_dag-parallelism/scripts"))
from common import build_dag, GEQRT, ORMQR, TSQRT, TSMQR  # noqa

OUT = Path(__file__).resolve().parents[1] / "data"
PERF = ROOT / "2026-11-24_epyc-libgomp/data/epyc_s1_smt-off_libgomp-ab_20261125_005013/perf"
A, BETA, P, SIZE, FREQ = 60.09e9, 184.3, 32, 4096, 299.0   # eta_eff.csv の EPYC 7543、perfg の -F 299
KNAME = {GEQRT: "dgeqrt", ORMQR: "dormqr", TSQRT: "dtsqrt", TSMQR: "dtsmqr"}
HDR = re.compile(r"^\S.*?\s(\d+)\s+(\d+\.\d+):\s*(.*)$")
KER = re.compile(r"plasma_core_(?:omp_)?(dgeqrt|dormqr|dtsqrt|dtsmqr|dlacpy|dlaset)\b")

def samples(path, t0, t1):
    with gzip.open(path, "rt", errors="replace") as f:
        cur = None
        for line in f:
            if not line.strip():
                if cur is not None:
                    yield cur
                cur = None
                continue
            if not line.startswith("\t") and not line.startswith(" "):
                m = HDR.match(line.rstrip("\n"))
                if m and "PERF_RECORD" not in m.group(3):
                    t = float(m.group(2))
                    cur = [] if t0 <= t <= t1 else None
                else:
                    cur = None
            elif cur is not None:
                cur.append(line.strip())
        if cur is not None:
            yield cur

def classify(fr):
    leaf = fr[0] if fr else ""
    ker = None
    for x in fr:
        m = KER.search(x)
        if m:
            ker = m.group(1)
            break
    if "libgomp" in leaf or "gompfwd" in leaf:
        return "omp", ker
    if "blas_memory_alloc" in leaf or "blas_memory_free" in leaf:
        return "table", ker
    if leaf.startswith("ffffffff") or "[unknown] ([unknown])" in leaf:
        return "os", ker
    if ker is not None:
        return "compute", ker
    if "libopenblas" in leaf or "libplasma_core_blas" in leaf:
        return "compute_nokernel", None
    return "other", None

rows, cls_rows = [], []
for nb in (32, 64, 128):
    stem = PERF / f"perfg_gomp_p32_s{SIZE}_nb{nb}_r1"
    w = json.load(open(f"{stem}_gwindow.json"))
    cnt = {}
    gcopy = {}   # カーネルが分かった試料のうち、葉が dgemm の前処理（dgemm_*copy・dgemm_beta）のもの
    n = 0
    for fr in samples(f"{stem}.script.gz", w["start"], w["end"]):
        n += 1
        c, k = classify(fr)
        cnt[(c, k)] = cnt.get((c, k), 0) + 1
        if c == "compute" and re.search(r"\sdgemm_(\w*copy|beta)\+", " " + fr[0]):
            gcopy[k] = gcopy.get(k, 0) + 1
    # dgemm_kernel（アセンブリで呼び出し元がたどれない）を、dgemm の前処理の試料数の比で配る（推定）
    nok = cnt.get(("compute_nokernel", None), 0)
    gsum = sum(gcopy.values()) or 1
    tot = {}
    for (c, k), v in cnt.items():
        tot[c] = tot.get(c, 0) + v
    cls_rows += [dict(nb=nb, cls=c, samples=v, cpu_s=v / FREQ, pct=100 * v / n) for c, v in sorted(tot.items())]
    kind, fl, _, _ = build_dag(SIZE, nb)
    E = nb / (nb + BETA)
    for kid, name in KNAME.items():
        flk = fl[kind == kid].sum()
        pred = flk / (A * E)
        s = cnt.get(("compute", name), 0)
        meas = s / FREQ
        s_est = s + nok * gcopy.get(name, 0) / gsum
        rows.append(dict(nb=nb, kernel=name, tasks=int((kind == kid).sum()), flop_share=flk / fl.sum(),
                         pred_s=pred, samples=s, meas_s=meas, ratio=meas / pred if pred else np.nan,
                         gemm_copy_samples=gcopy.get(name, 0), samples_est=s_est, meas_est_s=s_est / FREQ,
                         ratio_est=s_est / FREQ / pred if pred else np.nan,
                         rel_se=1 / np.sqrt(s) if s else np.nan,
                         GFlops_per_core=flk / meas / 1e9 if s else np.nan,
                         table_s=cnt.get(("table", name), 0) / FREQ))
    for name in ("dlacpy", "dlaset"):
        s = cnt.get(("compute", name), 0)
        if s:
            rows.append(dict(nb=nb, kernel=name, samples=s, meas_s=s / FREQ))
    print(nb, "samples in window", n, "(json", w["samples_in"], ")", "Time", w["time_sec"])

df = pd.DataFrame(rows); cl = pd.DataFrame(cls_rows)
df.to_csv(OUT / "a_kernel_split.csv", index=False); cl.to_csv(OUT / "a_sample_class.csv", index=False)
pd.set_option("display.width", 200)
print(cl.to_string(index=False))
print(df.round(3).to_string(index=False))
tot = df[df.kernel.isin(KNAME.values())].groupby("nb")[["pred_s", "meas_s", "meas_est_s"]].sum()
tot["ratio"] = tot.meas_s / tot.pred_s
tot["ratio_est"] = tot.meas_est_s / tot.pred_s
print(tot.round(3))
