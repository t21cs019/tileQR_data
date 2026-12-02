"""v2：τ の項を加えた案（検証中。今のモデルは τ なし）での実測と予測の時間（上段）と、実測 − 予測（下段）。12-02 の b_fig.py と同じ形。

入力：data/v2_points.csv、data/v2_c0.csv（v2_points.py の出力）
出力：fig_aoba_v2.png、fig_flow2_v2.png（16:9。3 本）、fig_aoba_v2_notau.png、fig_flow2_v2_notau.png（τ なしの予測と実測だけ。12-02 に追加）
下段は symlog（±linthresh は size ごとに、実測の最短時間の 1/10 を 10 のべきに切り下げた値。12-02 と同じ）。
12-02 との違い：τ = a·p の a が 0.09 → 0.055 µs、c0 を足した「当てはめ」の線を追加、
タスク数に N/6 を追加、実測は直した集計（AOBA）と各点の最大（不老・弐）、12-01 の × は描かない。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from common import OUT, setup_plot  # noqa: E402


INK, INK2, GRID = "#262626", "#595959", "#e6e5e1"
C_NOTAU, C_TAU = "#2a78d6", "#eb6834"

LABEL = {"aoba": ("AOBA-B（EPYC 7702、p = 64）", "sweep"), "flow2": ("不老・弐（EPYC 9965、p = 192）", "max")}
SRC_MEAS = {
    "aoba": "実測：raw/qr_sweep/aoba-b_s1_smt-off（2026-09 のスイープ）を kurzak.load_qr_curves で集計（12-02 に直した手順：全回を (nb, ib) ごとに平均 → 各 nb で ib 最大）",
    "flow2": "実測：analysis/2026-12-02_trial-aggregation-check/data/e_flow2_curves.csv（実線＝各点の最大、点線＝5 回の平均。ib について最大）。時間 = W / GFlops",
}


def main():
    for notau in (False, True):
        draw(notau)


def draw(notau):
    plt = setup_plot()
    d = pd.read_csv(OUT / "data/v2_points.csv")
    c0 = pd.read_csv(OUT / "data/v2_c0.csv")
    for mach, (title, main_src) in LABEL.items():
        dm = d[d.machine == mach]
        cm = c0[c0.machine == mach].set_index("size")
        p, A, beta = int(cm.p.iloc[0]), cm.A.iloc[0], cm.beta.iloc[0]
        tau = cm.tau_us.iloc[0]
        A_TAU = tau / p
        sizes = sorted(dm["size"].unique())
        fig, axes = plt.subplots(2, len(sizes), figsize=(16, 9), sharex=True, facecolor="white",
                                 gridspec_kw=dict(height_ratios=[1.15, 1]))
        for j, s in enumerate(sizes):
            a1, a2 = axes[0, j], axes[1, j]
            g = dm[(dm.source == main_src) & (dm["size"] == s)].sort_values("nb")
            h = dm[(dm.source == "mean5") & (dm["size"] == s)].sort_values("nb")
            a1.plot(g.nb, g.t_obs, color=INK, lw=1.6, marker="o", ms=2.6, label="実測")
            if len(h):
                a1.plot(h.nb, h.t_obs, color=INK, lw=1.1, ls=":", label="実測（5 回の平均）")
            a1.plot(g.nb, g.t_notau, color=C_NOTAU, lw=1.6, ls="--", label="予測（τ なし）")
            if not notau:
                a1.plot(g.nb, g.t_tau, color=C_TAU, lw=1.6, ls="--", label=f"予測（τ あり・検証中の案、τ = {tau:.2f} µs）")
                a1.plot(g.nb, g.t_tau_c0, color=C_TAU, lw=1.6, ls="-", label="当てはめ（τ あり ＋ c0・検証中の案）")
            a1.set_yscale("log")
            a1.set_title(f"size {s}" if notau else f"size {s}　c0 = {cm.c0_ms[s]:.3g} ms", loc="left", fontsize=11.5, color=INK)
            lin = 10 ** np.floor(np.log10(g.t_obs.min() / 10))
            a2.axhline(0, color=INK, lw=0.9)
            a2.plot(g.nb, g.diff_notau, color=C_NOTAU, lw=1.6, ls="--", label="実測 − 予測（τ なし）")
            if not notau:
                a2.plot(g.nb, g.diff_tau, color=C_TAU, lw=1.6, ls="--", label="実測 − 予測（τ あり）")
                a2.plot(g.nb, g.diff_tau_c0, color=C_TAU, lw=1.6, ls="-", label="実測 − 当てはめ（τ あり ＋ c0）")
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
        fig.legend(h1 + h2, l1 + l2, loc="upper right", ncol=3, frameon=False, fontsize=9.5,
                   bbox_to_anchor=(0.995, 0.985))
        sub = "実測と今のモデル（τ なし）の予測" if notau else "実測と予測（τ の項を加えた案は検証中）"
        fig.suptitle(f"{title}：QR の実行時間、{sub}", x=0.01, y=0.985, ha="left",
                     fontsize=14, color=INK)
        head = ("予測：時間 = W / (p·A·E_カーネル·E_並列)（今のモデル、τ なし）。" if notau else
                f"予測：時間 = W / (p·A·E_カーネル·E_並列)（τ なし）、＋ タスク数·τ（τ あり・検証中の案、τ = a·p、a = {A_TAU:.3f} µs）。"
                f"当てはめ：さらに ＋ c0(size)（a を固定し size ごとに当てはめ）。")
        note = (head +
                f"W = 4/3·size³、E_カーネル = nb/(nb+β)、E_並列 = 1/(1+(√7.5·√p·nb/size)²)、タスク数 = N³/3 + N²/2 + N/6（N = size/nb）\n"
                f"p = {p}、A = {A:.2f} GFlops、β = {beta:.1f}（DTSMQR 1 コア、ib = nb/8 の断面、nb 64〜512、MRE ≤ 5% の曲線の size 間の平均。"
                f"analysis/2026-12-02_beta-tau-model/data/a_beta_arch.csv）\n" + SRC_MEAS[mach])
        fig.text(0.01, 0.005, note, fontsize=7.8, color=INK2, va="bottom", ha="left")
        fig.tight_layout(rect=(0, 0.085, 1, 0.93))
        name = f"fig_{mach}_v2_notau.png" if notau else f"fig_{mach}_v2.png"
        fig.savefig(OUT / name, dpi=120, facecolor="white")
        plt.close(fig)
        print("wrote", OUT / name)


if __name__ == "__main__":
    main()
