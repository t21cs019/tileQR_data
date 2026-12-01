"""d：中間発表 p.20 と同じ形の棒グラフ（構成ごと、コア数の多い順、size ごとの棒）と要約の表。

図（16:9、スライドにそのまま貼る）
  fig_t0_theory.png  今のモデル（τ なし）、c, k は理論値（当てはめなし）
  fig_t0_loao.png    今のモデル（τ なし）、c, k を当てはめて 1 機種ずつ抜く
  fig_t3.png         τ の項を加えた案（検証中）、a は 1 機種ずつ抜いた値
  fig_bottomup.png   分解モデル：DTSMQR だけ（全機種）。EPYC 7543 は 4 カーネルの予測を ◆ で重ねる
  fig_bottomup_ts.png 同じ図から ◆（4 カーネル）を外したもの
共通：EPYC 7543 libiomp5 は斜線（参考）。不老・弐と EPYC 7543 libgomp は 57 条件の外（別の行）。
縦軸は 50〜100%。50% より下の棒は下端で切って値を書く。
出力：data/d_summary.csv、data/d_table_by_cond.csv
"""

from __future__ import annotations

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib import font_manager as fm  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

from common import DATA, FLOW2_CFG, GOMP_CFG, IOMP_CFG, ORDER, OUT, SHORT, summarize  # noqa: E402

fm.fontManager.addfont("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")
fm.fontManager.addfont("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc")
plt.rcParams["font.family"] = "Noto Sans CJK JP"

SIZE_COLOR = {1024: "#2a78d6", 2048: "#1baf7a", 4096: "#eda100", 8192: "#e87ba4", 16384: "#8a6a4f"}
PURPLE, INK, AXIS, GRID, MUTED = "#aa4eff", "#262626", "#595959", "#ececec", "#8a8a8a"
YMIN = 50


def group_stats(d):
    s57 = d[d.group == "57"]
    gomp = d[(d.group == "gomp") | ((d.group == "57") & (d.config != IOMP_CFG))]
    fl = d[d.group == "flow2"]
    return {"57": summarize(s57), "libgomp": summarize(gomp), "flow2": summarize(fl)}


def bars(d, fname, title, overlay=None, note=None):
    fig, ax = plt.subplots(figsize=(12.8, 7.2), dpi=170, layout="constrained")
    sizes = list(SIZE_COLOR)
    w = 0.16
    for gi, (cfg, _) in enumerate(ORDER):
        s = d[d.config == cfg].set_index("size")
        present = [z for z in sizes if z in s.index]
        for j, size in enumerate(present):
            x = gi + (j - (len(present) - 1) / 2) * w
            v = 100 * s.perf[size]
            hatch = "///" if cfg == IOMP_CFG else None
            ax.bar(x, max(v, YMIN) - YMIN, w * 0.94, bottom=YMIN, color=SIZE_COLOR[size], zorder=2,
                   hatch=hatch, edgecolor="white" if hatch else None, lw=0)
            if v < YMIN:
                ax.text(x, YMIN + 0.6, f"{v:.0f}", ha="center", va="bottom", fontsize=8, color=INK, rotation=90,
                        zorder=4)
                ax.plot([x - w * 0.47, x + w * 0.47], [YMIN + 0.25, YMIN + 0.25], color="white", lw=2.5, zorder=3)
            if overlay is not None:
                o = overlay[(overlay.config == cfg) & (overlay["size"] == size)]
                if len(o):
                    ax.plot(x, max(100 * o.perf.iloc[0], YMIN + 0.5), marker="D", ms=6.5, color=INK, mec="white",
                            mew=0.8, zorder=5)
    st = group_stats(d)
    mean = st["57"]["mean"]
    ax.axhline(mean, color=PURPLE, ls="--", lw=1.6, zorder=3)
    # 別の行の区切り
    for gi, (cfg, _) in enumerate(ORDER):
        if cfg in (FLOW2_CFG, GOMP_CFG):
            ax.axvspan(gi - 0.48, gi + 0.48, facecolor="#e3ecf8", edgecolor="#5b84c4", ls="--", lw=1.2, zorder=0)
            ax.text(gi, 100.6, "57 条件の外", ha="center", va="bottom", fontsize=9.5, color="#2f5d9e",
                    fontweight="bold", zorder=4)
    p = d.groupby("config").p.first()
    labels = []
    for cfg, t in ORDER:
        mark = ("＊" if cfg in (FLOW2_CFG, GOMP_CFG) else "")
        labels.append(f"{t}{mark}\np = {int(p.get(cfg, np.nan))}")
    ax.set_xticks(range(len(ORDER)), labels, fontsize=9.5)
    ax.set_xlim(-0.55, len(ORDER) - 0.45)
    ax.set_ylim(YMIN, 102.5)
    ax.set_yticks(range(YMIN, 101, 10), [f"{v}" if v < 100 else "100%" for v in range(YMIN, 101, 10)])
    ax.set_ylabel("性能比（予測 nb の性能 / 実測の最適 nb の性能）", color=INK, fontsize=12)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for sp in ["top", "right"]:
        ax.spines[sp].set_visible(False)
    for sp in ["left", "bottom"]:
        ax.spines[sp].set_color("#c8c8c8")
    ax.tick_params(colors=AXIS, labelsize=11, labelcolor=INK, length=0)
    ax.tick_params(axis="x", labelsize=9.5)
    a, g, f = st["57"], st["libgomp"], st["flow2"]
    txt = (f"57 条件：平均 {a['mean']:.1f}%・最低 {a['min']:.1f}%・95% 以上 {a['ge95']}/{a['n']}　｜　"
           f"libgomp だけ {g['n']} 条件：平均 {g['mean']:.1f}%・最低 {g['min']:.1f}%・95% 以上 {g['ge95']}/{g['n']}　｜　"
           f"＊不老・弐：平均 {f['mean']:.1f}%")
    ax.set_xlabel("構成（物理コア数 p の多い順）。斜線の EPYC 7543 libiomp5 は過去の計測で参考。\n"
                  "＊青い枠の 2 構成は 57 条件の外（不老・弐は各点の最大、EPYC 7543 libgomp は再計測の終わった size のみ）\n"
                  + (note + "\n" if note else "") + txt,
                  color=INK, fontsize=10.5)
    handles = [Patch(color=SIZE_COLOR[z], label=f"size {z}") for z in sizes]
    handles.append(Line2D([], [], color=PURPLE, ls="--", lw=1.6, label=f"57 条件の平均 {mean:.1f}%"))
    if overlay is not None:
        handles.append(Line2D([], [], marker="D", ls="", color=INK, mec="white", ms=7,
                              label="4 カーネル（EPYC 7543 libgomp のカーネル）"))
    ax.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=len(handles), frameon=False,
              fontsize=11 if overlay is not None else 11.5, labelcolor=INK, handlelength=1.4, columnspacing=1.4,
              title=title, title_fontproperties={"size": 14, "weight": "bold"})
    fig.savefig(OUT / fname, facecolor="white")
    plt.close(fig)


def main():
    b = pd.read_csv(DATA / "b_by_cond.csv")
    c = pd.read_csv(DATA / "c_by_cond.csv")
    ts = c[(c.model == "ts") & ~((c.config == IOMP_CFG) & (c.src == "epyc-7543-gomp"))]
    k4 = c[c.model == "k4"]
    ts_g = c[(c.model == "ts") & (c.config == IOMP_CFG) & (c.src == "epyc-7543-gomp")]

    pa = pd.read_csv(DATA / "b_params.csv").set_index("held_out")
    note3 = (f"＊不老・弐は当てはめに入れていないので 13 構成すべてで当てはめた a（{pa.a_us['ALL']:.4f} µs）。"
             f"＊EPYC 7543 libgomp は EPYC 7543（libiomp5）を抜いて当てはめた a（{pa.a_us[IOMP_CFG]:.4f} µs）")
    note_loao = (f"＊不老・弐は当てはめに入れていないので 57 条件すべてで当てはめた c, k（{pa.c['ALL']:.3f}, {pa.k['ALL']:.3f}）。"
                 f"＊EPYC 7543 libgomp は EPYC 7543（libiomp5）を抜いて当てはめた c, k（{pa.c[IOMP_CFG]:.3f}, {pa.k[IOMP_CFG]:.3f}）")
    bars(b[b.model == "T0"], "fig_t0_theory.png", "今のモデル（τ なし）：c, k は理論値（√7.5, 2）、当てはめなし")
    bars(b[b.model == "T0loao"], "fig_t0_loao.png", "今のモデル（τ なし）：c, k を当てはめ、1 機種ずつ抜く交差検証", note=note_loao)
    bars(b[b.model == "T3"], "fig_t3.png", "τ の項を加えた案（検証中）：c, k は理論値、a は 1 機種ずつ抜いて当てはめ", note=note3)
    bars(ts, "fig_bottomup.png", "分解モデル：DTSMQR の 1 コアの時間だけを DAG の模擬に入れる", overlay=k4)
    bars(ts, "fig_bottomup_ts.png", "分解モデル：DTSMQR の 1 コアの時間だけを DAG の模擬に入れる")

    # 要約の表
    sets = {"T0": b[b.model == "T0"], "T0loao": b[b.model == "T0loao"], "T3": b[b.model == "T3"], "ts": ts}
    rows = []
    for m, d in sets.items():
        for k, v in group_stats(d).items():
            rows.append(dict(model=m, set=k, **v))
    # EPYC 7543 の分解モデル（4 カーネル・DTSMQR だけ）
    for lab, d in (("k4", k4), ("ts", c[(c.model == "ts") & c.config.isin([IOMP_CFG, GOMP_CFG])]), ("ts_gompkernel", ts_g)):
        for cfg, x in d.groupby("config"):
            rows.append(dict(model=lab, set=SHORT[cfg].replace(" ", "_"), **summarize(x)))
    s = pd.DataFrame(rows)
    s.to_csv(DATA / "d_summary.csv", index=False, float_format="%.1f")
    print(s.to_string(index=False, float_format="%.1f"))

    # 条件ごとの表（横に並べる）
    t = b.pivot_table(index=["group", "config", "p", "size", "nb_opt"], columns="model", values=["nb_pred", "perf"])
    t.columns = [f"{a}_{m}" for a, m in t.columns]
    t = t.reset_index()
    for lab, d in (("ts", ts), ("k4", k4), ("ts_gompkernel", ts_g)):
        t = t.merge(d[["config", "size", "nb_pred", "perf"]].rename(
            columns={"nb_pred": f"nb_pred_{lab}", "perf": f"perf_{lab}"}), on=["config", "size"], how="left")
    order = {c: i for i, (c, _) in enumerate(ORDER)}
    t = t.sort_values(["config", "size"], key=lambda x: x.map(order) if x.name == "config" else x)
    t.insert(1, "name", t.config.map(SHORT))
    t.to_csv(DATA / "d_table_by_cond.csv", index=False, float_format="%.4f")


if __name__ == "__main__":
    main()
