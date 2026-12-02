"""fig_ms：3 機種の perf の内訳を実行時間 [ms] で積み上げる（2026-12-02、スライド p.10 用。割合の図 fig_perf_3cpu.png は付録へ）。

壁の相当 [ms] ＝ p × Time に対する割合 [%] / 100 × Time（perf を付けた実行の Time）。
値は data/a_breakdown.csv（fig.py の出力）をそのまま使う。縦軸は機種ごとに別（時間の大きさが違うため）。
出力：fig_perf_3cpu_ms.png
"""
import sys
from pathlib import Path

import pandas as pd

OUT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(OUT / "scripts"))
from fig import CATS, PANELS, SIZE, setup_plot  # noqa: E402


def main():
    d = pd.read_csv(OUT / "data/a_breakdown.csv")
    for c, _, _ in CATS:
        d[c + "_ms"] = d[c] / 100 * d.T_ms
    d.to_csv(OUT / "data/b_breakdown_ms.csv", index=False)
    plt = setup_plot()
    fig, axes = plt.subplots(1, 3, figsize=(16, 6.2), facecolor="white")
    for ax, (m, title) in zip(axes, PANELS):
        g = d[d.machine == m].reset_index(drop=True)
        x = range(len(g))
        bottom = [0.0] * len(g)
        for c, lab, col in CATS:
            ax.bar(x, g[c + "_ms"], bottom=bottom, color=col, width=0.7, label=lab, edgecolor="white", lw=0.5)
            bottom = [b + v for b, v in zip(bottom, g[c + "_ms"])]
        top = max(g.T_ms)
        for i, r in g.iterrows():
            ax.text(i, r.T_ms + top * 0.015, f"{r.T_ms:.0f} ms", ha="center", va="bottom", fontsize=9.5)
        ax.set_ylim(0, top * 1.1)
        ax.set_xticks(list(x))
        ax.set_xticklabels([str(n) for n in g.nb])
        ax.set_xlabel("nb")
        ax.set_title(title, fontsize=11.5, loc="left")
        ax.grid(True, axis="y", color="#e6e5e1", lw=0.7)
        ax.set_axisbelow(True)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
    axes[0].set_ylabel("実行時間 [ms]（perf の割合 × Time）")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=5, frameon=False, fontsize=10, bbox_to_anchor=(0.5, 0.06))
    fig.suptitle(f"QR（size {SIZE}）の実行時間の内訳：perf、OpenBLAS のまま、3 回の中央値。縦軸は機種ごとに違う",
                 x=0.01, ha="left", fontsize=13)
    note = ("各区分の時間 ＝ p × Time に対する割合 × Time（perf を付けた実行）。出どころは fig_perf_3cpu.png と同じ（RESULT.md §2）。"
            "最適な ib ＝ 過去のベンチマークで最速の ib（EPYC 7543 の size 4096 は libiomp5 のベンチマーク）。不老・弐は nb 32 を測っていない")
    fig.text(0.01, 0.005, note, fontsize=8, color="#595959", va="bottom", ha="left")
    fig.tight_layout(rect=(0, 0.11, 1, 0.94))
    fig.savefig(OUT / "fig_perf_3cpu_ms.png", dpi=120, facecolor="white")
    print(d[["machine", "nb", "T_ms"] + [c + "_ms" for c, _, _ in CATS]].round(0).to_string(index=False))


if __name__ == "__main__":
    main()
