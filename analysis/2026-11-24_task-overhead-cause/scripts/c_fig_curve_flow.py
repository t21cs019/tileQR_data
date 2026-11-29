"""図：不老・弐（p = 192）の nb と実行時間。size 1024・4096。
  線（灰）      過去のベンチマーク（11-10、固定あり）。各 (nb, ib) の 5 回の中央値のうち、最も速い ib
  線（黒の破線） モデル（時間の上限 W/p + D から。E_並列 = 1/(1+x²)）。A = 99.7・β = 124（STATUS 問題6、ib = nb/8 の DTSMQR）
  線（紫の点線） モデル（時間の下限 max(W/p, D) から。E_並列 = min(1, 1/x²)）
  棒           今回の計測（共有の表あり、過去の最適な ib）。高さ ＝ stamp の Time（3回の中央値。perf を付けた実行は不老・弐では
               size 1024 で 1.9〜2.3 倍、4096 でも 1.0〜1.4 倍遅くなるので、高さには使わない）、区分 ＝ perf の割合 × stamp の Time。
               libgomp の分は d_flow_libgomp.csv（round 1）の割合で「ロック待ち」「バリアで待つ」「その他」に分けた
  W = 4/3·size³、x = √7.5·√p·nb/size。出力：fig_curve_flow.png
"""
import sys, glob
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import *
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
plt.rcParams["font.family"] = ["Noto Sans CJK JP", "DejaVu Sans"]

P, A, BETA = 192, 99.7, 124.0
RAW = ROOT.parent.parent / "raw" / "qr_sweep" / "flow2-t1_s1_smt-off"
perf = {(int(r["size"]), int(r["nb"])): r for r in csv.DictReader(open(DATA / "e_perf.csv"))
        if r["config"] == "flow2-t1_s1_smt-off@bestib" and r["kind"] == "perf"}
stampT = {(int(r["size"]), int(r["nb"])): float(r["T_med"]) for r in csv.DictReader(open(DATA / "a_runs.csv"))
          if r["config"] == "flow2-t1_s1_smt-off@bestib" and r["kind"] == "stamp"}
gomp = {(int(r["size"]), int(r["nb"])): r for r in csv.DictReader(open(DATA / "d_flow_libgomp.csv"))}
best_ib = {(int(a), int(b)): int(c) for a, b, c in
           (l.split() for l in open(ROOT / "scripts" / "best_ib_flow2_p192.txt") if l.strip() and not l.startswith("#"))}


def bench(size):
    g = defaultdict(list)
    for f in glob.glob(str(RAW / f"*_size{size}_t192_*.csv")):
        for r in csv.DictReader(open(f)):
            try:
                g[(int(r["nb"]), int(r["ib"]))].append(float(r["GFlops"]))
            except (KeyError, ValueError):
                pass
    best = {}
    for (nb, ib), v in g.items():
        m = median(v)
        if nb not in best or m > best[nb]:
            best[nb] = m
    return sorted(best.items())


C = {"計算": "#2a78d6", "確保と解放（OpenBLAS の共有の表）": "#eb6834", "libgomp：ロック待ち": "#c0392b",
     "libgomp：バリアで仕事を待つ": "#1baf7a", "libgomp：その他": "#8fd9bd", "カーネル等・CPU 外・その他": "#9a9a94"}
fig, axes = plt.subplots(1, 2, figsize=(13, 5))
for ax, s_ in zip(axes, (1024, 4096)):
    W = 4 / 3 * s_ ** 3
    b = bench(s_)
    nb = [n for n, _ in b]
    t_obs = [W / (g * 1e9) * 1e3 for _, g in b]
    x2 = [7.5 * P * (n / s_) ** 2 for n in nb]
    t_up = [W / (P * A * 1e9 * n / (n + BETA) / (1 + x)) * 1e3 for n, x in zip(nb, x2)]
    t_lo = [W / (P * A * 1e9 * n / (n + BETA) * min(1.0, 1 / x)) * 1e3 for n, x in zip(nb, x2)]
    bars = {}
    for (sz, n), r in perf.items():
        if sz != s_:
            continue
        T = stampT[(sz, n)] * 1e3
        v = lambda cs: sum(float(r[c] or 0) for c in cs) / 100 * T
        omp = v(["omp_task", "omp_other", "omp_wait"])
        gp = gomp.get((sz, n))
        if gp:
            lk, bw, ot = float(gp["mutex_spin"]) / 100, (float(gp["team_barrier"]) + float(gp["barrier"])) / 100, float(gp["other"]) / 100
        else:
            lk, bw, ot = 0, 0, 1
        bars[n] = [("計算", v(["blas_compute", "core_blas"])), ("確保と解放（OpenBLAS の共有の表）", v(["blas_alloc", "shim"])),
                   ("libgomp：ロック待ち", omp * lk), ("libgomp：バリアで仕事を待つ", omp * bw), ("libgomp：その他", omp * ot),
                   ("カーネル等・CPU 外・その他", v(["kernel", "offcpu", "libc", "plasma", "other_user"]))]
    tops = [t for n, t in zip(nb, t_obs) if n >= 128] + [sum(x for _, x in bars[n]) for n in bars if n >= 128] + t_up
    ymax = min(max(tops) * 1.3, max(t_up) * 6)
    for n, parts in bars.items():
        bot = 0
        for name, val in parts:
            ax.bar(n, val, bottom=bot, width=22, color=C[name], edgecolor="white", linewidth=0.8, zorder=2)
            bot += val
        if (s_, n) not in gomp:
            ax.text(n, bot, "libgomp の\n内訳なし", ha="center", va="bottom", fontsize=6.5, color="#555")
        if bot > ymax:
            ax.text(n, ymax * 0.985, f"{bot:.0f}", ha="center", va="top", fontsize=7.5, color="#222", rotation=90,
                    bbox=dict(boxstyle="square,pad=0.1", fc="white", ec="none", alpha=0.85), zorder=4)
    ax.plot(nb, t_obs, color="#555", linewidth=1.6, zorder=3)
    ax.plot(nb, t_up, color="#111", linewidth=1.6, linestyle="--", zorder=3)
    ax.plot(nb, t_lo, color="#7a3fb0", linewidth=1.6, linestyle=":", zorder=3)
    ax.set_ylim(0, ymax)
    ax.set_xlim(20, 420)
    ax.set_xticks([32, 64, 96, 128, 192, 256, 320, 384])
    ax.set_xlabel("nb")
    ax.set_title(f"size {s_}（p = {P}）", fontsize=10)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#e2e2e2", linewidth=0.6, zorder=0)
    ax.text(0.98, 0.97, "棒の ib：" + "・".join(str(best_ib[(s_, n)]) for n in (64, 96, 128, 192, 256)) + "（nb 64〜256）",
            transform=ax.transAxes, ha="right", va="top", fontsize=7.5, color="#555")
axes[0].set_ylabel("実行時間 [ms]")
handles = [Line2D([], [], color="#555", linewidth=1.6, label="過去のベンチマーク（11-10、各 nb で最も速い ib）"),
           Line2D([], [], color="#111", linewidth=1.6, linestyle="--", label="モデル（時間の上限 W/p + D から）"),
           Line2D([], [], color="#7a3fb0", linewidth=1.6, linestyle=":", label="モデル（時間の下限 max(W/p, D) から）")]
handles += [Patch(facecolor=c, edgecolor="white", label=n) for n, c in C.items()]
fig.legend(handles=handles, loc="lower center", ncol=3, fontsize=8, frameon=False)
fig.suptitle("不老・弐（EPYC 9965、p = 192、libgomp）：nb と実行時間。棒の高さ ＝ 素の Time（OpenBLAS のまま・過去の最適な ib）、色 ＝ perf の割合\n"
             "モデルは A = 99.7・β = 124（ib = nb/8 の DTSMQR）。size 1024 の色は perf による遅れ（約 2 倍）で歪んでいる。はみ出す棒は上に合計 [ms]", fontsize=10)
fig.tight_layout(rect=(0, 0.13, 1, 0.93))
fig.savefig(ROOT / "fig_curve_flow.png", dpi=150)
print("saved", ROOT / "fig_curve_flow.png")
