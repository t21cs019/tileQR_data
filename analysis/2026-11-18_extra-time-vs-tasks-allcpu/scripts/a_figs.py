"""a：p = 2〜4 の5機種（i3-7100, i5-7400, i3-10100, i3-8100, e3-1220v3）について、定義M・K の 余分な時間 vs タスク数 の図と当てはめ表を作る。
点は common.points()、当てはめは common.slope_table（gcommon と同じ。全点・nb < 予測 nb・nb ≥ 予測 nb、余分な時間 > 0 の点だけ）。
図の描き方は 2026-11-18_extra-time-vs-tasks/scripts/g_definitions.py の1パネルと同じ。
出力: data/a_fit.csv（cpu, panel, definition, subset, n_total, n_nonpositive, n, slope, R2, tau_us）,
      fig_<key>_M.png, fig_<key>_K.png（各 960×690）"""
import sys
import textwrap
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import importlib.util
import numpy as np
import pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm
from matplotlib.lines import Line2D
# common.py は中で別の common（2026-11-18_extra-time-vs-tasks/scripts/common.py）を import するので、
# `import common` だと名前がぶつかり循環 import になる。別名 allcommon で読み込む（common.py は変えない）。
_spec = importlib.util.spec_from_file_location("allcommon", Path(__file__).resolve().parent / "common.py")
_c = importlib.util.module_from_spec(_spec); sys.modules["allcommon"] = _c; _spec.loader.exec_module(_c)
points, slope_table, CPUS, OUT = _c.points, _c.slope_table, _c.CPUS, _c.OUT
from tileqr_data.style import _find_jp_font
matplotlib.rcParams['font.family'] = [_find_jp_font() or 'sans-serif']; matplotlib.rcParams['axes.unicode_minus'] = False

KEYS = ["i3-7100", "i5-7400", "i3-10100", "i3-8100", "e3-1220v3"]
d = points()
d = d[d.cpu.isin(KEYS)].copy()
rows = []
for dfn, col in (("M", "excess_M"), ("K", "excess_K")):
    t = slope_table(d, col, by=("cpu", "panel")); t.insert(2, "definition", dfn); rows.append(t)
f = pd.concat(rows)
f["_o"] = f.cpu.map(KEYS.index)
f = f.sort_values(["_o", "definition"], kind="stable").drop(columns="_o")
f = f[["cpu", "panel", "definition", "subset", "n_total", "n_nonpositive", "n", "slope", "R2", "tau_us"]]
f.to_csv(OUT / "data/a_fit.csv", index=False, float_format="%.4g")
print(f.to_string())

INK, MUTED, GRID, BG = "#0b0b0b", "#898781", "#e1e0d9", "#fcfcfb"
MK = {1024: "o", 2048: "s", 4096: "^", 8192: "D", 16384: "v"}
NORM = LogNorm(32, 512); CM = plt.get_cmap("viridis_r")
DEF = {"M": "実測 − 当てはめなしのモデルの時間 W/(p·A·E_カーネル·E_並列)（r0 = 1、E_並列 は理論値 c = √7.5・k = 2）",
       "K": "実測 − W/(p·A·E_カーネル)（E_並列 を引かない）"}


def line(lab, r, tau=False):
    head = f"{lab}（n = {int(r.n)}、≤0: {int(r.n_nonpositive)}）："
    if np.isnan(r.slope):
        return head + "点不足"
    s = head + f"傾き {r.slope:.2f}、R² = {r.R2:.2f}"
    if tau: s += f"、τ = {r.tau_us:.1f} µs（実線）"
    return s


for key in KEYS:
    pn = CPUS[key][1]
    g = d[d.cpu == key]
    sizes = sorted(int(s) for s in g["size"].unique())
    for dfn, col in (("M", "excess_M"), ("K", "excess_K")):
        fig, ax = plt.subplots(figsize=(9.6, 6.9), dpi=100); fig.patch.set_facecolor(BG)
        pos = g[g[col] > 0]
        for size, h in pos.groupby("size"):
            for lt, hh in ((False, h[h.cls == "ge_pred"]), (True, h[h.cls == "lt_pred"])):
                if not len(hh): continue
                kw = dict(facecolors="none", edgecolors=CM(NORM(hh.nb)), linewidths=1.0) if lt else dict(c=hh.nb, cmap=CM, norm=NORM, linewidths=0)
                ax.scatter(hh.tasks, hh[col], s=24, marker=MK[int(size)], alpha=.85, **kw)
        ft = f[(f.cpu == key) & (f.definition == dfn)].set_index("subset")
        A, L, G = ft.loc["全点"], ft.loc["nb < 予測 nb"], ft.loc["nb ≥ 予測 nb"]
        if not np.isnan(A.tau_us):
            xs = np.array([g.tasks.min() / 1.5, g.tasks.max() * 1.5])
            ax.plot(xs, A.tau_us * 1e-6 * xs, color=INK, lw=1.3)
        ax.text(.02, .98, line("全点", A, tau=True) + "\n" + line("nb < 予測 nb", L) + "\n" + line("nb ≥ 予測 nb", G),
                transform=ax.transAxes, va="top", fontsize=9.5, color=INK, bbox=dict(fc=BG, ec="none", alpha=.85))
        ax.set_xscale("log"); ax.set_yscale("log"); ax.set_facecolor(BG); ax.grid(color=GRID, lw=.6); ax.set_axisbelow(True)
        for s in ("top", "right"): ax.spines[s].set_visible(False)
        ax.set_xlabel("タスク数 N³/3 + N²/2"); ax.set_ylabel("余分な時間 [s]")
        fig.suptitle(f"余分な時間とタスク数の関係（定義{dfn}）— {pn}", fontsize=14, x=.01, ha="left")
        fig.subplots_adjust(left=.09, right=.90, top=.92, bottom=.30)
        sm = plt.cm.ScalarMappable(norm=NORM, cmap=CM); sm.set_array([])
        cb = fig.colorbar(sm, ax=ax, pad=.015, fraction=.03); cb.set_label("nb"); cb.set_ticks([32, 64, 128, 256, 512]); cb.set_ticklabels(["32", "64", "128", "256", "512"]); cb.ax.minorticks_off()
        h = [Line2D([], [], marker=MK[s], ls="", color=MUTED, label=f"size {s}") for s in sizes]
        h += [Line2D([], [], marker="o", ls="", color=MUTED, label="塗り: nb ≥ 予測 nb"), Line2D([], [], marker="o", ls="", mfc="none", color=MUTED, label="白抜き: nb < 予測 nb")]
        fig.legend(handles=h, loc="lower center", ncol=len(h), frameon=False, fontsize=9, bbox_to_anchor=(.48, .165), columnspacing=1.0, handletextpad=.3)
        note = (f"定義{dfn}の余分な時間 = {DEF[dfn]}。タスク数 = N³/3 + N²/2（N = size/nb）。τ = 傾き1に固定した log-log 当てはめ（実線）。"
                "傾き・R² は傾きを自由にした log-log 当てはめ。余分な時間 ≤ 0 の点は描かない（その数を左上の「≤0」に書く。n は > 0 の点数）。"
                "正の点が 3 点未満の範囲は「点不足」。データ元 eta_eff.csv（各 nb で ib について最高）。予測 nb = tau_predictions.csv の nb_theory。")
        fig.text(.01, .01, textwrap.fill(note, 92), fontsize=8.5, va="bottom", color=INK)
        fig.savefig(OUT / f"fig_{key}_{dfn}.png", dpi=100, facecolor=BG); plt.close(fig)
