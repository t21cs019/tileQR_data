"""図：nb と実行時間（EPYC 7543、p = 32）。size ごとに1枚。
  線（灰）  過去のベンチマークの実行時間 t = W / G（G は各 nb で最も速い ib。2026-10-27_gen4-kernel-term/data/eta_eff.csv）
  線（黒の破線） 当てはめなしのモデル t = W / (p·A·E_カーネル·E_並列)（A = 60.09、β = 184.3、E_並列 は理論値）
  棒      今回の perf の内訳（過去の最適な ib、`epyc_s1_smt-off@bestib`）。各 nb で左が前（OpenBLAS のまま）、右が後（共有の表を使わない）。
          高さ ＝ Time（3回の中央値）、区分 ＝ perf の割合 × Time
  W = 4/3·size³。縦軸は nb ≥ 64 が見える範囲で切り、はみ出す棒は上に合計を書く。
引数：--before-only（左の棒＝前だけ）、--lower（時間の下限のモデルも描く：E_並列 = min(1, 1/x²)、T ≥ max(W/p, D)）
出力：fig_curve_epyc.png（引数なし）、fig_curve_epyc_before.png（--before-only）、fig_curve_epyc_models.png（--before-only --lower）
"""
import sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import *
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
plt.rcParams["font.family"] = ["Noto Sans CJK JP", "DejaVu Sans"]

CFG, P = "epyc_s1_smt-off", 32
BEFORE_ONLY = "--before-only" in sys.argv
LOWER = "--lower" in sys.argv
OUT = "fig_curve_epyc" + ("_models" if LOWER else "_before" if BEFORE_ONLY else "") + ".png"
ETA = ROOT.parent / "2026-10-27_gen4-kernel-term" / "data" / "eta_eff.csv"
eta = [r for r in csv.DictReader(open(ETA)) if r["config"] == CFG and int(r["p"]) == P]
perf = [r for r in csv.DictReader(open(DATA / "e_perf.csv")) if r["config"] == CFG + "@bestib"
        and (r["kind"] == "perf" or not BEFORE_ONLY)]
best_ib = {(int(a), int(b)): int(c) for a, b, c in
           (l.split() for l in open(ROOT / "scripts" / "best_ib_epyc7543_p32.txt") if l.strip() and not l.startswith("#"))}

GROUPS = [("計算", ["blas_compute", "core_blas"], "#2a78d6"),
          ("確保と解放（OpenBLAS の共有の表）", ["blas_alloc", "shim"], "#eb6834"),
          ("OpenMP のランタイム", ["omp_task", "omp_other", "omp_wait"], "#1baf7a"),
          ("カーネル等・CPU 外・その他", ["kernel", "offcpu", "libc", "plasma", "other_user"], "#9a9a94")]

sizes = [1024, 2048, 4096]
fig, axes = plt.subplots(1, 3, figsize=(15, 4.8))
for ax, s_ in zip(axes, sizes):
    rows = sorted([r for r in eta if int(r["size"]) == s_], key=lambda r: int(r["nb"]))
    W = 4 / 3 * s_ ** 3
    nb = [int(r["nb"]) for r in rows]
    t_obs = [W / float(r["G"]) / 1e9 * 1e3 for r in rows]
    A, beta = float(rows[0]["A_k"]), float(rows[0]["beta_k"])
    t_mod = [W / (P * A * 1e9 * n / (n + beta) * float(r["eta_th"])) * 1e3 for n, r in zip(nb, rows)]
    # 時間の下限：E_並列 = min(1, 1/x²)、x² = 1/eta_th − 1（eta_th = 1/(1+x²)）
    t_low = [W / (P * A * 1e9 * n / (n + beta) * min(1.0, 1 / max(1 / float(r["eta_th"]) - 1, 1e-12))) * 1e3 for n, r in zip(nb, rows)]
    # 縦軸の上限：nb ≥ 64 の線と棒が入る範囲
    tops = [t for n, t in zip(nb, t_obs) if n >= 64] + [t for n, t in zip(nb, t_mod) if n >= 64]
    for r in perf:
        if int(r["size"]) == s_ and int(r["nb"]) >= 64:
            tops.append(float(r["T_med"]) * 1e3)
    ymax = max(tops) * 1.25
    w = 14 if BEFORE_ONLY else 10
    for r in perf:
        if int(r["size"]) != s_:
            continue
        n = int(r["nb"]); T = float(r["T_med"]) * 1e3
        x = n if BEFORE_ONLY else (n - w / 2 - 0.5 if r["kind"] == "perf" else n + w / 2 + 0.5)
        bot = 0
        for name, cats, col in GROUPS:
            v = sum(float(r[c]) for c in cats if r.get(c) not in (None, "")) / 100 * T
            ax.bar(x, v, bottom=bot, width=w, color=col, edgecolor="white", linewidth=0.8,
                   hatch=None if r["kind"] == "perf" else "///", zorder=2)
            bot += v
        if bot > ymax:
            ax.text(x, ymax * 0.985, f"{bot:.0f}", ha="center", va="top", fontsize=7, color="#222", rotation=90,
                    bbox=dict(boxstyle="square,pad=0.1", fc="white", ec="none", alpha=0.8), zorder=4)
    ax.plot(nb, t_obs, color="#555", linewidth=1.6, zorder=3)
    ax.plot(nb, t_mod, color="#111", linewidth=1.6, linestyle="--", zorder=3)
    if LOWER:
        ax.plot(nb, t_low, color="#7a3fb0", linewidth=1.6, linestyle=":", zorder=3)
    ax.set_ylim(0, ymax)
    ax.set_xlim(16, 260)
    ax.set_xticks([32, 64, 96, 128, 160, 192, 224, 256])
    ax.set_xlabel("nb")
    ax.set_title(f"size {s_}（p = {P}）", fontsize=10)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#e2e2e2", linewidth=0.6, zorder=0)
    ax.text(0.98, 0.97, "棒の ib：" + "・".join(str(best_ib[(s_, n)]) for n in (32, 64, 96, 128, 192)) + "（nb 32〜192）",
            transform=ax.transAxes, ha="right", va="top", fontsize=7, color="#555")
axes[0].set_ylabel("実行時間 [ms]")
handles = [Line2D([], [], color="#555", linewidth=1.6, label="過去のベンチマーク（各 nb で最も速い ib）"),
           Line2D([], [], color="#111", linewidth=1.6, linestyle="--",
                  label="モデル（時間の上限 W/p + D から。E_並列 = 1/(1+x²)）" if LOWER else "当てはめなしのモデル")]
if LOWER:
    handles.append(Line2D([], [], color="#7a3fb0", linewidth=1.6, linestyle=":",
                          label="モデル（時間の下限 max(W/p, D) から。E_並列 = min(1, 1/x²)）"))
handles += [Patch(facecolor=c, edgecolor="white", label=n) for n, _, c in GROUPS]
if not BEFORE_ONLY:
    handles += [Patch(facecolor="white", edgecolor="#555", label="各 nb の左の棒：前（OpenBLAS のまま）"),
                Patch(facecolor="white", edgecolor="#555", hatch="///", label="右の棒：後（共有の表を使わない）")]
fig.legend(handles=handles, loc="lower center", ncol=4, fontsize=8, frameon=False)
fig.suptitle("EPYC 7543：nb と実行時間。線は過去のベンチマークとモデル、棒は今回の perf の内訳（高さ ＝ Time"
             + ("。OpenBLAS のまま・過去の最適な ib・スレッド固定あり）" if BEFORE_ONLY else "）"), fontsize=11)
fig.tight_layout(rect=(0, 0.1, 1, 0.96))
fig.savefig(ROOT / OUT, dpi=150)
print("saved", ROOT / OUT)
