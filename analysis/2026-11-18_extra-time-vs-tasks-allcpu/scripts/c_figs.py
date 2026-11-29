"""c：p ≥ 12 の4機種（xeon4214, epyc7543, epyc7702, flow2）の 余分な時間 vs タスク数 の当てはめと図（定義M・K）。
点は common.points()、当てはめは gcommon.slope_table（全点・nb < 予測 nb・nb ≥ 予測 nb、余分な時間 > 0 の点だけ）。
描き方は 2026-11-18_extra-time-vs-tasks/scripts/g_definitions.py の1パネル分を写したもの。
出力: data/c_fit.csv（cpu, panel, definition, subset, n_total, n_nonpositive, n, slope, R2, tau_us）、
      fig_<key>_M.png, fig_<key>_K.png（各 960×690）。
あわせて g_fit.csv との照合（n・傾き・R²・τ の最大差）を標準出力に出す。"""
import sys
import textwrap
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm
from matplotlib.lines import Line2D
import importlib.util
# common.py は 2026-11-18_extra-time-vs-tasks/scripts/common.py と同名で、`import common` だと循環 import になるため、別名で読む
_spec = importlib.util.spec_from_file_location("allcpu_common", Path(__file__).resolve().parent / "common.py")
_cm = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_cm)
points, slope_table, CPUS, OUT, AN = _cm.points, _cm.slope_table, _cm.CPUS, _cm.OUT, _cm.AN
from tileqr_data.style import _find_jp_font
matplotlib.rcParams['font.family'] = [_find_jp_font() or 'sans-serif']; matplotlib.rcParams['axes.unicode_minus'] = False

KEYS = ["xeon4214", "epyc7543", "epyc7702", "flow2"]
d = points()
d = d[d.cpu.isin(KEYS)]
rows = []
for dfn, col in (("M", "excess_M"), ("K", "excess_K")):
    t = slope_table(d, col, by=("cpu", "panel")); t.insert(2, "definition", dfn); rows.append(t)
f = pd.concat(rows, ignore_index=True)
f["cpu"] = pd.Categorical(f.cpu, KEYS); f = f.sort_values("cpu", kind="stable"); f["cpu"] = f.cpu.astype(str)
f.to_csv(OUT / "data/c_fit.csv", index=False, float_format="%.4g")
print(f.to_string())

# 照合：g_fit.csv（%.4g で保存）と、こちらを同じ %.4g に丸めた値を比べる
g = pd.read_csv(AN / "2026-11-18_extra-time-vs-tasks/data/g_fit.csv")
fr = pd.read_csv(OUT / "data/c_fit.csv")
m = fr.merge(g, on=["panel", "definition", "subset"], suffixes=("", "_g"), how="outer", indicator=True)
print("merge:", m._merge.value_counts().to_dict())
for c in ("n_total", "n_nonpositive", "n", "slope", "R2", "tau_us"):
    diff = (m[c] - m[c + "_g"]).abs()
    rel = (diff / m[c + "_g"].abs()).replace([np.inf], np.nan)
    print(f"check {c}: max abs diff = {diff.max():.3g}, max rel diff = {rel.max():.3g}")
# 丸める前の値と g_fit.csv の差（相対）
raw = f.merge(g, on=["panel", "definition", "subset"], suffixes=("", "_g"))
for c in ("slope", "R2", "tau_us"):
    print(f"raw {c}: max rel diff = {((raw[c] - raw[c + '_g']).abs() / raw[c + '_g'].abs()).max():.3g}")

INK, MUTED, GRID, BG = "#0b0b0b", "#898781", "#e1e0d9", "#fcfcfb"
MK = {1024: "o", 2048: "s", 4096: "^", 8192: "D", 16384: "v"}
NORM = LogNorm(32, 512); CM = plt.get_cmap("viridis_r")
DEF = {"M": "実測 − 当てはめなしのモデルの時間 W/(p·A·E_カーネル·E_並列)（r0 = 1、E_並列 は理論値 c = √7.5・k = 2）",
       "K": "実測 − W/(p·A·E_カーネル)（E_並列 を引かない）"}
SRC = {"flow2": "データ元：dag-parallelism の c_split.csv（kernel ib = nb/8、fifo）の 5回の平均・全格子（size 1024〜8192、8192 は nb ≥ 64）、A = 99.7・β = 124。予測 nb = 32/40/72/128。",
       None: "データ元：eta_eff.csv（各 nb で ib について最高の性能）。予測 nb = tau_predictions.csv の nb_theory。"}


def fmt(r, lab, tau=False):
    head = f"{lab}（n = {int(r.n)}、≤0: {int(r.n_nonpositive)}）："
    if not np.isfinite(r.slope): return head + "点不足"
    s = head + f"傾き {r.slope:.2f}、R² = {r.R2:.2f}"
    return s + (f"、τ = {r.tau_us:.1f} µs（実線）" if tau else "")


for key in KEYS:
    pn = CPUS[key][1]
    gk = d[d.cpu == key]
    for dfn, col in (("M", "excess_M"), ("K", "excess_K")):
        fig, ax = plt.subplots(figsize=(9.6, 6.9), dpi=100); fig.patch.set_facecolor(BG)
        pos = gk[gk[col] > 0]
        for size, h in pos.groupby("size"):
            for lt, hh in ((False, h[h.cls == "ge_pred"]), (True, h[h.cls == "lt_pred"])):
                if not len(hh): continue
                kw = dict(facecolors="none", edgecolors=CM(NORM(hh.nb)), linewidths=1.0) if lt else dict(c=hh.nb, cmap=CM, norm=NORM, linewidths=0)
                ax.scatter(hh.tasks, hh[col], s=24, marker=MK[int(size)], alpha=.85, **kw)
        ft = f[(f.cpu == key) & (f.definition == dfn)].set_index("subset")
        A, L, G = ft.loc["全点"], ft.loc["nb < 予測 nb"], ft.loc["nb ≥ 予測 nb"]
        if np.isfinite(A.tau_us):
            xs = np.array([gk.tasks.min() / 1.5, gk.tasks.max() * 1.5])
            ax.plot(xs, A.tau_us * 1e-6 * xs, color=INK, lw=1.3)
        ax.text(.02, .98, "\n".join([fmt(A, "全点", tau=True), fmt(L, "nb < 予測 nb"), fmt(G, "nb ≥ 予測 nb")]),
                transform=ax.transAxes, va="top", fontsize=9.5, color=INK, bbox=dict(fc=BG, ec="none", alpha=.85))
        ax.set_xscale("log"); ax.set_yscale("log"); ax.set_facecolor(BG); ax.grid(color=GRID, lw=.6); ax.set_axisbelow(True)
        for s in ("top", "right"): ax.spines[s].set_visible(False)
        ax.set_title(pn, fontsize=12, loc="left"); ax.set_xlabel("タスク数 N³/3 + N²/2"); ax.set_ylabel("余分な時間 [s]")
        fig.suptitle(f"余分な時間とタスク数の関係（定義{dfn}）— {pn}", fontsize=14, x=.01, ha="left")
        fig.subplots_adjust(left=.09, right=.88, top=.89, bottom=.30)
        sm = plt.cm.ScalarMappable(norm=NORM, cmap=CM); sm.set_array([])
        cb = fig.colorbar(sm, ax=ax, pad=.02, fraction=.04); cb.set_label("nb"); cb.set_ticks([32, 64, 128, 256, 512]); cb.set_ticklabels(["32", "64", "128", "256", "512"]); cb.ax.minorticks_off()
        sizes = sorted(int(s) for s in gk["size"].unique())
        h = [Line2D([], [], marker=MK[s], ls="", color=MUTED, label=f"size {s}") for s in sizes]
        h += [Line2D([], [], marker="o", ls="", color=MUTED, label="塗り: nb ≥ 予測 nb"), Line2D([], [], marker="o", ls="", mfc="none", color=MUTED, label="白抜き: nb < 予測 nb")]
        fig.legend(handles=h, loc="lower center", ncol=4, frameon=False, fontsize=9, bbox_to_anchor=(.48, .145))
        src = SRC["flow2" if key == "flow2" else None]
        note = (f"定義{dfn}の余分な時間 = {DEF[dfn]}。タスク数 = N³/3 + N²/2（N = size/nb）。τ = 傾き1に固定した log-log 当てはめ（実線、全点）。"
                f"傾き・R² は傾きを自由にした log-log 当てはめ。余分な時間 ≤ 0 の点は描かず当てはめにも使わない（≤0 の点数を n の横に書く）。{src}")
        fig.text(.01, .008, textwrap.fill(note, 92), fontsize=8, va="bottom", color=INK)
        fig.savefig(OUT / f"fig_{key}_{dfn}.png", dpi=100, facecolor=BG); plt.close(fig)
print("done")
