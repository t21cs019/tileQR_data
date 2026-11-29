"""f：余分な時間 vs タスク数 の図（1 CPU 1枚、960×690）を、定義（K・M・DAG）を選んで、実測最適 nb の強調あり／なしの2通り作る。

使い方：uv run python analysis/2026-11-18_extra-time-3defs/scripts/f_figs.py --def K|M|DAG
- 点：K・M は 2026-11-18_extra-time-vs-tasks-allcpu/data/common_points.csv（CSV で読む。そのディレクトリの common.py は import しない）。
       DAG は data/dag_points.csv（common_points.csv と同じ列＋excess_DAG。模擬しなかった点は NaN。司令塔が後で作る）。
       DAG で excess_DAG が NaN の点（模擬しなかった点）は、当てはめにも図にも使わない（n_total にも数えない）。
- 当てはめ：2026-11-18_extra-time-vs-tasks/scripts/gcommon.py の fit_loglog・slope_table を写したもの（同じ式）。
  3範囲（全点・nb < 予測 nb・nb ≥ 予測 nb）、余分な時間 > 0 の点だけ。
- 図：2026-11-18_extra-time-vs-tasks-allcpu/scripts/a_figs.py と同じ描き方（色 = nb、形 = size、塗り/白抜き = 予測 nb との大小、全点の τ の実線）。
  _best 版は size ごとの実測最適 nb（nb_opt）の点を赤の縁取りで強調（k_pred_figs.py の pred_marks を 960×690 向けに縮めたもの）。
  余分な時間 ≤ 0（DAG では模擬なしも）で描けない最適 nb は図の右下に書く。
出力：data/f_fit.csv（cpu, panel, definition, subset, n_total, n_nonpositive, n, slope, R2, tau_us。
      実行した定義の行だけを置き換える）、fig_<def>/fig_<cpu>.png、fig_<def>_best/fig_<cpu>.png（各 14 枚）。
      K・M では前回の allcpu/data/{a,b,c}_fit.csv との照合を標準出力に出す。"""
import argparse
import sys
import textwrap
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm
from matplotlib.lines import Line2D
from tileqr_data.style import _find_jp_font
matplotlib.rcParams['font.family'] = [_find_jp_font() or 'sans-serif']; matplotlib.rcParams['axes.unicode_minus'] = False

OUT = Path(__file__).resolve().parents[1]
AN = OUT.parent
PREV = AN / "2026-11-18_extra-time-vs-tasks-allcpu"

ap = argparse.ArgumentParser()
ap.add_argument("--def", dest="dfn", choices=["K", "M", "DAG"], required=True)
dfn = ap.parse_args().dfn
col = f"excess_{dfn}"


# ---- gcommon.py（2026-11-18_extra-time-vs-tasks/scripts/gcommon.py）の fit_loglog・slope_table を写したもの ----
def fit_loglog(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float)
    if len(x) < 3: return dict(n=len(x), slope=np.nan, R2=np.nan, tau_us=np.nan)
    lx, ly = np.log10(x), np.log10(y)
    s, a = np.polyfit(lx, ly, 1)
    R2 = 1 - ((ly - a - s * lx) ** 2).sum() / ((ly - ly.mean()) ** 2).sum()
    return dict(n=len(x), slope=s, R2=R2, tau_us=10 ** (ly - lx).mean() * 1e6)


def slope_table(d, col, by=("panel",)):
    rows = []
    for key, g in d.groupby(list(by), sort=False):
        for name, m in [("全点", g.nb > 0), ("nb < 予測 nb", g.cls == "lt_pred"), ("nb ≥ 予測 nb", g.cls == "ge_pred")]:
            h = g[m]; pos = h[h[col] > 0]
            rows.append(dict(**dict(zip(by, key if isinstance(key, tuple) else (key,))), subset=name, n_total=len(h), n_nonpositive=len(h) - len(pos), **fit_loglog(pos.tasks, pos[col])))
    return pd.DataFrame(rows)


# ---- 点 ----
src = OUT / "data/dag_points.csv" if dfn == "DAG" else PREV / "data/common_points.csv"
d_all = pd.read_csv(src)
KEYS = list(dict.fromkeys(d_all.cpu))          # common_points.csv の並び（i3-7100 … flow2）
d = d_all[d_all[col].notna()].copy()           # DAG：模擬しなかった点を除く（K・M では除かれる点は無い）
n_nan = d_all[col].isna().groupby(d_all.cpu).sum()

# ---- 当てはめ ----
f = slope_table(d, col, by=("cpu", "panel")); f.insert(2, "definition", dfn)
f["_o"] = f.cpu.map(KEYS.index); f = f.sort_values("_o", kind="stable").drop(columns="_o")
f = f[["cpu", "panel", "definition", "subset", "n_total", "n_nonpositive", "n", "slope", "R2", "tau_us"]]
fp = OUT / "data/f_fit.csv"
old = pd.read_csv(fp) if fp.exists() else None
allf = pd.concat([old[old.definition != dfn], f]) if old is not None else f
allf["_o"] = allf.cpu.map(KEYS.index); allf["_d"] = allf.definition.map({"K": 0, "M": 1, "DAG": 2})
allf = allf.sort_values(["_o", "_d"], kind="stable").drop(columns=["_o", "_d"])
allf.to_csv(fp, index=False, float_format="%.4g")
print(f.to_string())

if dfn in ("K", "M"):  # 前回の {a,b,c}_fit.csv との照合（どちらも %.4g に丸めた値で比べる）
    prev = pd.concat([pd.read_csv(PREV / f"data/{x}_fit.csv") for x in "abc"])
    prev = prev[prev.definition == dfn]
    mine = pd.read_csv(fp); mine = mine[mine.definition == dfn]
    m = mine.merge(prev, on=["cpu", "definition", "subset"], suffixes=("", "_p"), how="outer", indicator=True)
    print("照合 merge:", m._merge.value_counts().to_dict(), "panel 一致:", bool((m.panel == m.panel_p).all()))
    for c in ("n_total", "n_nonpositive", "n", "slope", "R2", "tau_us"):
        a, b = m[c], m[c + "_p"]
        same = ((a == b) | (a.isna() & b.isna())).all()
        print(f"照合 {c}: 全行一致 = {same}, 最大差 = {(a - b).abs().max():.3g}")

# ---- 図 ----
INK, MUTED, GRID, BG, RED = "#0b0b0b", "#898781", "#e1e0d9", "#fcfcfb", "#d62728"
MK = {1024: "o", 2048: "s", 4096: "^", 8192: "D", 16384: "v"}
NORM = LogNorm(32, 512); CM = plt.get_cmap("viridis_r")
DEF = {"M": "実測 − 当てはめなしのモデルの時間 W/(p·A·E_カーネル·E_並列)（r0 = 1、E_並列 は理論値 c = √7.5・k = 2）",
       "K": "実測 − W/(p·A·E_カーネル)（E_並列 を引かない）",
       "DAG": "実測 − T_sim（PLASMA dgeqrf の DAG を p 本でリストスケジューリングした模擬の時間、fifo。size 16384 の nb 32〜56 は模擬していない）"}
SRC = {"flow2": "データ元：dag-parallelism の c_split.csv（kernel ib = nb/8、fifo）の 5回の平均・全格子（size 1024〜8192、8192 は nb ≥ 64）、A = 99.7・β = 124。予測 nb = 32/40/72/128。実測最適 nb = size ごとに T_obs_mean 最小の nb。",
       None: "データ元：eta_eff.csv（各 nb で ib について最高の性能）。予測 nb = tau_predictions.csv の nb_theory。実測最適 nb = size ごとに G 最大の nb。"}


def line(lab, r, tau=False):
    head = f"{lab}（n = {int(r.n)}、≤0: {int(r.n_nonpositive)}）："
    if not np.isfinite(r.slope): return head + "点不足"
    s = head + f"傾き {r.slope:.2f}、R² = {r.R2:.2f}"
    return s + (f"、τ = {r.tau_us:.1f} µs（実線）" if tau else "")


miss_rows = []
for best in (False, True):
    od = OUT / (f"fig_{dfn}_best" if best else f"fig_{dfn}"); od.mkdir(exist_ok=True)
    for key in KEYS:
        ga = d_all[d_all.cpu == key]; g = d[d.cpu == key]; pn = ga.panel.iloc[0]
        fig, ax = plt.subplots(figsize=(9.6, 6.9), dpi=100); fig.patch.set_facecolor(BG)
        pos = g[g[col] > 0]
        for size, h in pos.groupby("size"):
            for lt, hh in ((False, h[h.cls == "ge_pred"]), (True, h[h.cls == "lt_pred"])):
                if not len(hh): continue
                kw = dict(facecolors="none", edgecolors=CM(NORM(hh.nb)), linewidths=1.0) if lt else dict(c=hh.nb, cmap=CM, norm=NORM, linewidths=0)
                ax.scatter(hh.tasks, hh[col], s=24, marker=MK[int(size)], alpha=.85, **kw)
        ft = f[f.cpu == key].set_index("subset")
        A, L, G = ft.loc["全点"], ft.loc["nb < 予測 nb"], ft.loc["nb ≥ 予測 nb"]
        if np.isfinite(A.tau_us):
            xs = np.array([g.tasks.min() / 1.5, g.tasks.max() * 1.5])
            ax.plot(xs, A.tau_us * 1e-6 * xs, color=INK, lw=1.3)
        ax.text(.02, .98, "\n".join([line("全点", A, True), line("nb < 予測 nb", L), line("nb ≥ 予測 nb", G)]),
                transform=ax.transAxes, va="top", fontsize=9.5, color=INK, bbox=dict(fc=BG, ec="none", alpha=.85))
        if best:
            o = ga[ga.nb == ga.nb_opt]
            ok = o[o[col] > 0]
            for size, h in ok.groupby("size"):
                ax.scatter(h.tasks, h[col], s=110, marker=MK[int(size)], facecolors=CM(NORM(h.nb)), edgecolors=RED, linewidths=2.2, zorder=6)
            bad = o[~(o[col] > 0)].sort_values("size")
            for _, r in bad.iterrows():
                miss_rows.append(dict(cpu=key, size=int(r["size"]), nb=int(r.nb), excess=r[col]))
            if len(bad):
                why = "≤0 で描けない" if dfn != "DAG" else "≤0・模擬なしで描けない"
                txt = f"{why}最適 nb：\n" + "\n".join(f"size {int(r['size'])} nb {int(r.nb)}" + ("（模擬なし）" if pd.isna(r[col]) else "") for _, r in bad.iterrows())
                ax.text(.98, .02, txt, transform=ax.transAxes, va="bottom", ha="right", fontsize=9, color=RED,
                        bbox=dict(fc=BG, ec=RED, lw=.8, alpha=.9))
        ax.set_xscale("log"); ax.set_yscale("log"); ax.set_facecolor(BG); ax.grid(color=GRID, lw=.6); ax.set_axisbelow(True)
        for s in ("top", "right"): ax.spines[s].set_visible(False)
        ax.set_xlabel("タスク数 N³/3 + N²/2"); ax.set_ylabel("余分な時間 [s]")
        fig.suptitle(f"余分な時間とタスク数の関係（定義{dfn}）— {pn}", fontsize=13, x=.01, ha="left")
        fig.subplots_adjust(left=.09, right=.90, top=.92, bottom=.30)
        sm = plt.cm.ScalarMappable(norm=NORM, cmap=CM); sm.set_array([])
        cb = fig.colorbar(sm, ax=ax, pad=.015, fraction=.03); cb.set_label("nb"); cb.set_ticks([32, 64, 128, 256, 512]); cb.set_ticklabels(["32", "64", "128", "256", "512"]); cb.ax.minorticks_off()
        sizes = sorted(int(s) for s in ga["size"].unique())
        h = [Line2D([], [], marker=MK[s], ls="", color=MUTED, label=f"size {s}") for s in sizes]
        h += [Line2D([], [], marker="o", ls="", color=MUTED, label="塗り: nb ≥ 予測 nb"), Line2D([], [], marker="o", ls="", mfc="none", color=MUTED, label="白抜き: nb < 予測 nb")]
        fig.legend(handles=h, loc="lower center", ncol=len(h), frameon=False, fontsize=9, bbox_to_anchor=(.48, .19), columnspacing=1.0, handletextpad=.3)
        if best:
            hb = [Line2D([], [], marker="o", ls="", mfc=MUTED, mec=RED, mew=2.2, ms=9, label="赤の縁取り：実測最適 nb（size ごとに性能が最も高い nb）")]
            fig.legend(handles=hb, loc="lower center", frameon=False, fontsize=9, bbox_to_anchor=(.48, .155))
        extra = ""
        if dfn == "DAG" and n_nan.get(key, 0):
            extra = f"模擬しなかった {int(n_nan[key])} 点は描かず当てはめにも使わない（n にも ≤0 にも数えない）。"
        note = (f"定義{dfn}の余分な時間 = {DEF[dfn]}。タスク数 = N³/3 + N²/2（N = size/nb）。τ = 傾き1に固定した log-log 当てはめ（実線、全点）。"
                f"傾き・R² は傾きを自由にした log-log 当てはめ。余分な時間 ≤ 0 の点は描かず当てはめにも使わない（その数を「≤0」に書く。n は > 0 の点数）。"
                f"正の点が 3 点未満の範囲は「点不足」。{extra}{SRC['flow2' if key == 'flow2' else None]}")
        fig.text(.01, .008, textwrap.fill(note, 96), fontsize=8, va="bottom", color=INK)
        fig.savefig(od / f"fig_{key}.png", dpi=100, facecolor=BG); plt.close(fig)

miss = pd.DataFrame(miss_rows, columns=["cpu", "size", "nb", "excess"])
print(f"描けない最適 nb（定義{dfn}）:\n" + (miss.to_string(index=False) if len(miss) else "なし"))
print("done")
