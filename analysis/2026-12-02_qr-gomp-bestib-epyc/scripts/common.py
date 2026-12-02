"""共通：データの場所、runs.csv・trace・perf の読み込み、perf の5区分、1コアのカーネル計測、図の設定。

データ（読むだけ）：~/Download/epyc/epyc_s1_smt-off_gomp_qr-gomp-bestib_20261202_093247/
（2026-12-02 に analysis/2026-12-02_qr-gomp-epyc/scripts/common.py から写し、データの場所だけを替えた。最適な ib の回：plasma-bench feat/qr-gomp-bestib の TASK_bestib.md・ib_bestib.txt）
trace の読み方は plasma-bench の campaigns/2026-12-02_qr-gomp/check_trace.py の load() をそのまま使う。
"""
import csv
import math
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data"
BENCH = Path.home() / "Download/epyc"
D = BENCH / "epyc_s1_smt-off_gomp_qr-gomp-bestib_20261202_093247"
CAMP = Path.home() / "Workspace/plasma-bench/scripts/hpc/epyc7543/campaigns/2026-12-02_qr-gomp"
KB = ROOT.parent / "2026-12-01_kernel-bench-epyc-gomp" / "data" / "a_grid.csv"
P = 32
SIZES = [1024, 2048, 4096]
NBS = [32, 64, 96, 128, 192]
KINDS = ["stamp", "pass", "tls", "perf", "perftls", "trace", "tracetls", "perftrace"]
KERNELS = ["dgeqrt", "dtsqrt", "dormqr", "dtsmqr"]

# 最適な ib の表（plasma-bench feat/qr-gomp-bestib の ib_bestib.txt）
IB = {(int(a), int(b)): int(i) for a, b, i in (l.split()[:3] for l in open(CAMP / "ib_bestib.txt")
      if l.strip() and not l.startswith("#"))}
assert len(IB) == 15
sys.path.insert(0, str(CAMP))
from check_trace import load as trace_load  # noqa: E402,F401

# perf の5区分（task-overhead-cause の l_aoba_perf.py の GROUPS と同じ。fig_breakdown_rt と同じ区分）
GROUPS = {"alloc": ["blas_alloc", "shim"], "omp": ["omp_task", "omp_other", "omp_wait"],
          "compute": ["blas_compute", "core_blas"], "other": ["kernel", "libc", "plasma", "other_user"],
          "offcpu": ["offcpu"]}
GLABEL = {"compute": "計算", "alloc": "確保と解放（OpenBLAS の共有の表）", "omp": "OpenMP のランタイム（libgomp）",
          "other": "その他（カーネル等・libc・PLASMA）", "offcpu": "CPU 外"}
GCOLOR = {"compute": "#2a78d6", "alloc": "#eb6834", "omp": "#1baf7a", "other": "#9a9a94", "offcpu": "#d9d9d4"}
GORDER = ["compute", "alloc", "omp", "other", "offcpu"]
KCOLOR = {"dgeqrt": "#7a3fb0", "dtsqrt": "#eb6834", "dormqr": "#1baf7a", "dtsmqr": "#2a78d6"}


def cat2group(c):
    for g, cs in GROUPS.items():
        if c in cs:
            return g
    if c == "shim":
        return "alloc"
    return "other"


def ntiles(size, nb):
    return math.ceil(size / nb)


def flops(size):
    """plasmatest の dgeqrf の GFlops と同じ（正方行列：4/3·n³）。GFlops 列の確かめに使う"""
    return 4 / 3 * size ** 3


def median(x):
    x = [v for v in x if v is not None]
    return st.median(x) if x else None


def read_runs(d=D):
    rows = []
    with open(d / "runs.csv") as f:
        for r in csv.DictReader(f):
            for k in ("round", "threads", "size", "nb", "ib", "exit"):
                r[k] = int(r[k])
            for k in ("Time_sec", "GFlops"):
                r[k] = float(r[k]) if r.get(k) else None
            r["tag"] = f"{r['kind']}_p{r['threads']}_s{r['size']}_nb{r['nb']}_r{r['round']}"
            rows.append(r)
    return rows


def kernel_bench():
    """1コアの時間 [s]（a_grid.csv の t_rep ＝ 5回の median の中央値）。(kernel, nb, ib) -> t"""
    return {(r["kernel"], int(r["nb"]), int(r["ib"])): float(r["t_rep"]) for r in csv.DictReader(open(KB))}


def wcsv(name, rows):
    with open(OUT / name, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 6) if isinstance(v, float) else v) for k, v in r.items()})


def rcsv(name):
    return list(csv.DictReader(open(OUT / name)))


def setup_fonts():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.family"] = ["Noto Sans CJK JP", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    return plt
