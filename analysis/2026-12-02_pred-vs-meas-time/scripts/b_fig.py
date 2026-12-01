"""実測と予測の時間（上段）と、実測 − 予測（下段）を、機種ごとに1枚（列 = size）描く。

入力：data/a_points.csv（a_points.py の出力）
出力：fig_aoba.png、fig_flow2.png（16:9）
下段は値の幅が3桁以上あるので symlog（線形の範囲 ±linthresh は size ごとに、その size の実測の最短時間の 1/10 を
10 のべきに切り下げた値）。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from common import A_TAU, MACHINES, OUT, setup_plot  # noqa: E402

INK, INK2, GRID = "#262626", "#595959", "#e6e5e1"
C_NOTAU, C_TAU, C_GOMP = "#2a78d6", "#eb6834", "#1baf7a"

SRC_MEAS = {
    "aoba": ("実測：raw/qr_sweep/aoba-b_s1_smt-off（2026-09 の AOBA-B スイープ、libgomp（推定）、反復の平均 → ib について最大 → ノード間の平均。"
             "fig_perf_by_config_loao57.png と同じ）\n"
             "×：analysis/2026-11-24_task-overhead-cause/data/aoba-b_s1_smt-off_tau-cause_20261201_180830（libgomp、最適な ib、stamp の Time、3回の中央値）"),
    "flow2": ("実測：analysis/2026-11-11_flow2-curves/data/curves.csv（flow2 p=192、ib について最大。実線＝速い水準、点線＝5回の平均）。"
              "時間 = W / GFlops"),
}


def main():
    plt = setup_plot()
    d = pd.read_csv(OUT / "data/a_points.csv")
    for mach, main_src, sub_src in [("aoba", "sweep", "gomp_bestib_1201"), ("flow2", "fast", "mean5")]:
        m = MACHINES[mach]
        dm = d[d.machine == mach]
        sizes = sorted(dm["size"].unique())
        fig, axes = plt.subplots(2, len(sizes), figsize=(16, 9), sharex=True, facecolor="white",
                                 gridspec_kw=dict(height_ratios=[1.15, 1]))
        for j, s in enumerate(sizes):
            a1, a2 = axes[0, j], axes[1, j]
            g = dm[(dm.source == main_src) & (dm["size"] == s)].sort_values("nb")
            h = dm[(dm.source == sub_src) & (dm["size"] == s)].sort_values("nb")
            # 上段
            a1.plot(g.nb, g.t_meas, color=INK, lw=1.6, marker="o", ms=2.6, label="実測")
            if mach == "flow2":
                a1.plot(h.nb, h.t_meas, color=INK, lw=1.1, ls=":", label="実測（5回の平均）")
            elif len(h):
                a1.plot(h.nb, h.t_meas, ls="none", marker="x", ms=8, mew=2, color=C_GOMP,
                        label="実測（libgomp・最適な ib、12-01）")
            a1.plot(g.nb, g.t_pred_notau, color=C_NOTAU, lw=1.6, ls="--", label="予測（τ なし）")
            a1.plot(g.nb, g.t_pred_tau, color=C_TAU, lw=1.6, ls="--", label=f"予測（τ あり、τ = {A_TAU * m['p']:.2f} µs）")
            a1.set_yscale("log")
            a1.set_title(f"size {s}", loc="left", fontsize=12, color=INK)
            # 下段
            lin = 10 ** np.floor(np.log10(g.t_meas.min() / 10))
            a2.axhline(0, color=INK, lw=0.9)
            a2.plot(g.nb, g.diff_notau, color=C_NOTAU, lw=1.6, label="実測 − 予測（τ なし）")
            a2.plot(g.nb, g.diff_tau, color=C_TAU, lw=1.6, label="実測 − 予測（τ あり）")
            if mach == "aoba" and len(h):
                a2.plot(h.nb, h.diff_notau, ls="none", marker="x", ms=7, mew=1.8, color=C_NOTAU)
                a2.plot(h.nb, h.diff_tau, ls="none", marker="x", ms=7, mew=1.8, color=C_TAU)
            a2.set_yscale("symlog", linthresh=lin)
            a2.axhspan(-lin, lin, color="#f3f2ee", zorder=0)
            a2.text(0.98, 0.02, f"±{lin:g} s の内側は線形", transform=a2.transAxes, ha="right", va="bottom",
                    fontsize=8, color=INK2)
            a2.set_xlabel("nb")
            for ax in (a1, a2):
                ax.grid(True, color=GRID, lw=0.7)
                for sp in ("top", "right"):
                    ax.spines[sp].set_visible(False)
                ax.set_xlim(24, 520)
                ax.set_xticks([32, 128, 256, 384, 512])
        axes[0, 0].set_ylabel("実行時間 [s]（対数）")
        axes[1, 0].set_ylabel("実測 − 予測 [s]（symlog）")
        h1, l1 = axes[0, 0].get_legend_handles_labels()
        h2, l2 = axes[1, 0].get_legend_handles_labels()
        fig.legend(h1 + h2, l1 + l2, loc="upper right", ncol=3, frameon=False, fontsize=9.5, bbox_to_anchor=(0.995, 0.985))
        fig.suptitle(f"{m['label']}：QR の実行時間、実測と予測", x=0.01, y=0.985, ha="left", fontsize=14, color=INK)
        note = (f"予測：時間 = W / (p·A·E_カーネル·E_並列)（τ なし）、＋ タスク数·τ（τ あり、τ = a·p、a = {A_TAU} µs）。"
                f"W = 4/3·size³、E_カーネル = nb/(nb+β)、E_並列 = 1/(1+(√7.5·√p·nb/size)²)、タスク数 = N³/3 + N²/2（N = size/nb）\n"
                f"p = {m['p']}、A = {m['A']} GFlops、β = {m['beta']}（{m['src_kernel']}）\n" + SRC_MEAS[mach])
        fig.text(0.01, 0.005, note, fontsize=7.8, color=INK2, va="bottom", ha="left")
        fig.tight_layout(rect=(0, 0.085, 1, 0.93))
        fig.savefig(OUT / f"fig_{mach}.png", dpi=120, facecolor="white")
        print("wrote", OUT / f"fig_{mach}.png")


if __name__ == "__main__":
    main()
