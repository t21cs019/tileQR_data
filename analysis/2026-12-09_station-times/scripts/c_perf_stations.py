"""12-02 のスライド p.8（perf の内訳、size 4096、最適な ib）を、「計時区間の地図」の駅に寄せて描き直す。

元：analysis/2026-12-02_perf-breakdown-3cpu/data/a_breakdown.csv（p × Time に対する %、3 回の中央値）
    analysis/2026-12-02_perf-breakdown-3cpu/data/c_libgomp.csv（AOBA・不老・弐の libgomp の中の割合。EPYC 7543 は無い）
各区分の ms ＝ Time × 割合（スライド p.8 と同じ。スレッド 1 本あたりの平均）。
駅への寄せ方：
  計算 → ③d、確保と解放（共有の表） → ③c、OpenMP（libgomp） → ③b（AOBA・不老・弐は ロック／タスクを待つバリア／タスクを見ないバリア／その他 に分ける）
  タスクを待つバリア は「仕事が無くて待つ」時間なので、③e（DAG の空き）もここに入る
  その他（カーネル等・libc・PLASMA）と CPU 外 は、確保・①・②・③a・解放・③e が混ざっていて、perf では分けられない
出力：fig_perf_stations.png、data/c_perf_stations_ms.csv
"""
from pathlib import Path
import matplotlib.pyplot as plt
import pandas as pd
from tileqr_data import style

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parents[1]
SRC = ROOT / "analysis/2026-12-02_perf-breakdown-3cpu/data"
a = pd.read_csv(SRC / "a_breakdown.csv")
g = pd.read_csv(SRC / "c_libgomp.csv")

ST = [("compute", "③d カーネルの計算", "#2F6FD0"),
      ("alloc", "③c OpenBLAS の共有の表（確保と解放）", "#E8692E"),
      ("omp_all", "③b libgomp（内訳を測っていない。EPYC 7543）", "#6FBFA0"),
      ("lock", "③b libgomp：ロックの待ち", "#B03A2E"),
      ("tb", "③b・③e libgomp：タスクを待つバリア（仕事が無い）", "#1E9E73"),
      ("b", "③b libgomp：タスクを見ないバリア", "#8FD3B8"),
      ("omp_other", "③b libgomp：その他", "#C8E9DC"),
      ("other", "分けられない：その他（カーネル等・libc・PLASMA）", "#8C8C8C"),
      ("offcpu", "分けられない：CPU 外（寝ている）", "#D6D6D6")]

rows = []
for _, r in a.iterrows():
    ms = lambda pct: r.T_ms * pct / 100
    d = dict(machine=r.machine, nb=int(r.nb), ib=None if pd.isna(r.ib) else int(r.ib), T_ms=r.T_ms,
             compute=ms(r.compute), alloc=ms(r.alloc), other=ms(r.other), offcpu=ms(r.offcpu))
    s = g[(g.machine == r.machine) & (g.nb == r.nb)]
    if len(s):
        s = s.iloc[0]; omp = ms(r.omp)
        d |= dict(omp_all=0.0, lock=omp * s.lock / 100, tb=omp * s.tb / 100, b=omp * s.b / 100,
                  omp_other=omp * s.other / 100)
    else:
        d |= dict(omp_all=ms(r.omp), lock=0.0, tb=0.0, b=0.0, omp_other=0.0)
    rows.append(d)
t = pd.DataFrame(rows)
t.round(2).to_csv(HERE / "data/c_perf_stations_ms.csv", index=False)
print(t.round(1).to_string())

style.use("slide")
PANELS = [("epyc", "EPYC 7543（p = 32、libgomp、最適な ib）"),
          ("aoba", "AOBA（EPYC 7702、p = 64、libgomp、最適な ib）"),
          ("flow2", "不老・弐（EPYC 9965、p = 192、libgomp、最適な ib）")]
fig, axes = plt.subplots(2, 3, figsize=(19, 10.5), gridspec_kw=dict(height_ratios=[1, 1]))
for c, (m, title) in enumerate(PANELS):
    d = t[t.machine == m].reset_index(drop=True)
    for r in range(2):
        ax = axes[r, c]; bot = pd.Series(0.0, index=d.index)
        for k, lab, col in ST:
            v = d[k]
            if v.sum() == 0: continue
            ax.bar(d.index, v, bottom=bot, color=col, width=0.66, edgecolor="white", linewidth=0.5, label=lab,
                   hatch="//" if k == "omp_all" else None)
            bot = bot + v
        lim = None if r == 0 else (300 if m != "flow2" else 400)
        for i in d.index:
            if lim is None or bot[i] <= lim:
                ax.text(i, bot[i], f"{d.T_ms[i]:.0f} ms", ha="center", va="bottom", fontsize=11)
        ax.set_xticks(d.index, [str(n) for n in d.nb])
        if r == 0:
            ax.set_title(title, loc="left", fontsize=13)
        else:
            ax.set_ylim(0, lim)
            for i in d.index:
                if bot[i] > lim:
                    ax.text(i, lim * 0.97, f"↑ {d.T_ms[i]:.0f} ms", ha="center", va="top", fontsize=10.5,
                            bbox=dict(fc="white", ec="none", alpha=0.85))
            ax.set_xlabel("nb")
        if c == 0:
            ax.set_ylabel("実行時間 [ms]（Time × perf の割合）" if r == 0 else "縦軸を 0〜300 ms に拡大 [ms]")
axes[1, 2].set_ylabel("0〜400 ms に拡大 [ms]")
h, l = [], []
for ax in axes[0]:
    for hh, ll in zip(*ax.get_legend_handles_labels()):
        if ll not in l: h.append(hh); l.append(ll)
fig.legend(h, l, loc="lower center", ncol=3, fontsize=12, bbox_to_anchor=(0.5, 0.0))
fig.suptitle("QR（size 4096）の実行時間を「計時区間の地図」の駅に寄せた内訳：12-02 のスライド p.8 と同じ perf の値", x=0.01, ha="left", fontsize=15)
fig.text(0.01, -0.01,
         "perf の区分 → 駅：計算 → ③d、確保と解放 → ③c、OpenMP → ③b（AOBA・不老・弐は libgomp の中を 4 つに分けた。EPYC 7543 は内訳を測っていない）。"
         "「タスクを待つバリア」は仕事が無くて待つ時間なので、③e（DAG の空き）もここに入る。\n"
         "灰色の 2 つ（その他・CPU 外）は、確保・①・②・③a（写しとページフォルト）・解放・③e が混ざっていて、perf では駅に分けられない。"
         "参考：startup-split（EPYC 7543、p 32、size 4096、nb 192・ib 48）では ① 1.6・② 1.4・解放 9.0 ms。\n"
         "出どころ：analysis/2026-12-02_perf-breakdown-3cpu（a_breakdown.csv・c_libgomp.csv）。各区分 ＝ Time × p × Time に対する割合。不老・弐は nb 32 を測っていない。",
         fontsize=10, color="#555", va="top", linespacing=1.6)
fig.tight_layout(rect=(0, 0.12, 1, 1))
fig.savefig(HERE / "fig_perf_stations.png", dpi=170, bbox_inches="tight")
