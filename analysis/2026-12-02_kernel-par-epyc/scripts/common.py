"""共通：データの場所、summary・runs.csv・1コアの計測・QR の中の比の読み込み、図の設定。

データ（読むだけ）：~/Download/epyc/kernel-par_20261201/results/kernel-par_20261201_233354/
1回の時間 = summary の median 列（1回の呼び出し。全スレッド・全回の中央値）。3回（r1〜r3）の中央値をとる。
クロック = runs.csv の ghz_proc（プロセスの cycles / task-clock。動いていた時間だけ。実行全体の平均）。
"""
import csv
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data"
D = Path.home() / "Download/epyc/kernel-par_20261201/results/kernel-par_20261201_233354"
ANA = ROOT.parent
KB = ANA / "2026-12-01_kernel-bench-epyc-gomp" / "data" / "a_grid.csv"
KB_CLOCK = ANA / "2026-12-01_kernel-bench-epyc-gomp" / "data" / "epyc_s1_smt-off_gomp" / "clock.txt"
QR = ANA / "2026-12-02_qr-gomp-epyc" / "data"
KERNELS = ["dtsmqr", "dormqr"]
NBS = [64, 96, 128, 192]
PS = [1, 8, 16, 32]
QR_GHZ = (2.729, 2.820)  # qr-gomp の meta.txt の mean cpu MHz（計測の前後）
KCOLOR = {"dormqr": "#1baf7a", "dtsmqr": "#2a78d6"}


def median(x):
    x = [v for v in x if v is not None]
    return st.median(x) if x else None


def key(r):
    return (r["kernel"], r["mode"], r["shim"], int(r["p"]), int(r["nb"]), int(r["ib"]), int(r["K"]))


def load_summary():
    """{key: {rep: row}}。key = (kernel, mode, shim, p, nb, ib, K)"""
    out = {}
    for rep in (1, 2, 3):
        with open(D / f"summary_r{rep}.csv") as f:
            for r in csv.DictReader(f):
                out.setdefault(key(r), {})[rep] = r
    return out


def load_runs():
    out = {}
    with open(D / "runs.csv") as f:
        for r in csv.DictReader(f):
            out.setdefault(key(r), {})[int(r["rep"])] = r
    return out


def load_onecore():
    """{(kernel, nb, ib): t_rep [s]}"""
    out = {}
    with open(KB) as f:
        for r in csv.DictReader(f):
            out[(r["kernel"], int(r["nb"]), int(r["ib"]))] = float(r["t_rep"])
    return out


def onecore_ghz():
    """1コアの計測の clock.txt（1分ごとの cpu MHz）の中央値 [GHz]"""
    v = [float(l.split()[2]) for l in open(KB_CLOCK) if l.strip()]
    return st.median(v) / 1000, min(v) / 1000, max(v) / 1000


def load_csv(path):
    with open(path) as f:
        return list(csv.DictReader(f))


def write_csv(path, rows, fields=None):
    fields = fields or list(rows[0].keys())
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.6g}" if isinstance(v, float) else v) for k, v in r.items()})


def setup_fonts():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.family"] = ["Noto Sans CJK JP", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    return plt
