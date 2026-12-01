"""
g：fig_three_lines.png の上段の縦軸を変えた2枚（ユーザーの依頼、12-01）。下段（各線の最小との差 [ms]）は同じ。
  fig_three_lines_log.png     上段：時間 [ms] を対数の縦軸に（線の形を比べやすくする）
  fig_three_lines_gflops.png  上段：GFlops ＝ flops_dgeqrf(size) ÷ 時間（予測も同じ式で換算）
入力：data/f_three_lines.csv、data/f_three_lines_best.csv（f_fig_three_lines.py の出力。模擬はし直さない）
"""
from pathlib import Path
import importlib.util
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import LogLocator, ScalarFormatter, NullFormatter

HERE = Path(__file__).resolve().parents[1]
AN = HERE.parent
spec = importlib.util.spec_from_file_location("dagc", AN / "2026-11-17_dag-parallelism/scripts/common.py")
dagc = importlib.util.module_from_spec(spec); spec.loader.exec_module(dagc)
d = pd.read_csv(HERE / "data/f_three_lines.csv")
d = d[d.nb <= 256]
summ = pd.read_csv(HERE / "data/f_three_lines_best.csv")
SIZES = (1024, 2048, 4096)
for c in ("T_meas", "T_k4", "T_tsmqr"):
    d["G" + c[1:]] = dagc.flops_dgeqrf(d["size"].to_numpy()) / (d[c] * 1e-3) / 1e9

plt.rcParams["font.family"] = ["Noto Sans CJK JP", "DejaVu Sans"]
INK, INK2, MUTED, GRID, AXIS, SURF = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7", "#fcfcfb"
LINES = [("T_meas", "実測：タイル QR のベンチマーク（libiomp5・過去のビルド、ib は最速）", INK, "-", "o"),
         ("T_k4", "予測：4カーネルの1コアの時間（libgomp・新しいビルド）", "#2a78d6", "-", None),
         ("T_tsmqr", "予測：DTSMQR の1コアの時間だけ（全カーネルを DTSMQR の速さに）", "#eb6834", "--", None)]


def style(ax):
    ax.set_facecolor(SURF)
    for k in ("top", "right"):
        ax.spines[k].set_visible(False)
    for k in ("left", "bottom"):
        ax.spines[k].set_color(AXIS)
    ax.tick_params(colors=MUTED, labelsize=8)
    ax.grid(color=GRID, lw=0.6, which="major"); ax.set_axisbelow(True)


def draw(mode, fname, title):
    fig, axs = plt.subplots(2, 3, figsize=(15, 8.4), facecolor=SURF)
    for j, s in enumerate(SIZES):
        ds = d[d["size"] == s]
        sb = summ[summ["size"] == s]
        for row in (0, 1):
            ax = axs[row][j]
            style(ax)
            for col, lab, c, ls, mk in LINES:
                x = ds.dropna(subset=[col])
                if row == 1:
                    y = x[col] - x[col].min()
                elif mode == "gflops":
                    y = x["G" + col[1:]]
                else:
                    y = x[col]
                ax.plot(x.nb, y, color=c, ls=ls, lw=1.5, marker=mk, ms=2.5, label=lab)
            for (col, *_r), (_, r) in zip(LINES, sb.iterrows()):
                ax.axvline(r.best_nb, color=_r[1], ls=":", lw=1.0)
            if row == 0:
                bs = sb.best_nb.tolist()
                ax.set_title(f"size {s}：最速の nb　実測 {bs[0]}・4カーネル {bs[1]}・DTSMQR だけ {bs[2]}", fontsize=9, color=INK)
                if mode == "log":
                    ax.set_yscale("log")
                    ax.yaxis.set_major_locator(LogLocator(base=10, subs=(1, 2, 5)))
                    ax.yaxis.set_major_formatter(ScalarFormatter())
                    ax.yaxis.set_minor_formatter(NullFormatter())
                    lo = ds[["T_meas", "T_k4", "T_tsmqr"]].min().min()
                    ax.set_ylim(lo * 0.8, ds["T_meas"].max() * 1.2)
                else:
                    ax.set_ylim(0, ds[["G_meas", "G_k4", "G_tsmqr"]].max().max() * 1.08)
            else:
                ax.set_ylim(-0.03 * {1024: 15, 2048: 25, 4096: 120}[s], {1024: 15, 2048: 25, 4096: 120}[s])
                ax.set_xlabel("nb", fontsize=8, color=INK2)
    axs[0][0].set_ylabel("時間 [ms]（対数）" if mode == "log" else "GFlops（flops_dgeqrf ÷ 時間）", fontsize=9, color=INK2)
    axs[1][0].set_ylabel("各線の最小との差 [ms]", fontsize=9, color=INK2)
    h, l = axs[0][0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper center", ncol=3, fontsize=8, frameon=False, bbox_to_anchor=(0.5, 0.955))
    fig.suptitle(title, fontsize=9.5, color=INK, y=0.995)
    fig.subplots_adjust(top=0.86, hspace=0.28, wspace=0.17)
    fig.savefig(HERE / fname, dpi=150, bbox_inches="tight")
    plt.close(fig)


draw("log", "fig_three_lines_log.png",
     "EPYC 7543・p = 32：上段は時間の対数（縦の距離が比を表す）。予測には nb によらない時間が入っていない。点線は各線の最速の nb")
draw("gflops", "fig_three_lines_gflops.png",
     "EPYC 7543・p = 32：上段は GFlops（予測も flops_dgeqrf ÷ 時間で換算）。予測には nb によらない時間が入っていない。点線は各線の最速の nb")
print(d.groupby("size")[["G_meas", "G_k4", "G_tsmqr"]].max().round(0))
