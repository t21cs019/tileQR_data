"""3 機種の perf の内訳（size 4096、OpenBLAS のまま＝共有の表あり）を同じ形で並べる。新しい計測はしない。

入力（既存の集計をそのまま使う）
  EPYC 7543 gomp：analysis/2026-12-02_qr-gomp-bestib-epyc/data/b_perf.csv（kind = perf、最適な ib、3 回の中央値。
    12-02 に ib = nb/4 の analysis/2026-12-02_qr-gomp-epyc から差し替えた）
  AOBA：analysis/2026-12-02_aoba-bestib-gomp-split/data/c_bestib.csv（run = bestib、最適な ib、3 回の中央値）
  不老・弐：analysis/2026-11-24_task-overhead-cause/data/l_compare.csv（過去の最適な ib、3 回の中央値）
出力：data/a_breakdown.csv、fig_perf_3cpu.png
"""
import sys
from pathlib import Path

import pandas as pd

OUT = Path(__file__).resolve().parents[1]
ANA = OUT.parent
sys.path.insert(0, str(ANA / "2026-12-02_pred-vs-meas-time/scripts"))
from common import setup_plot  # noqa: E402

CATS = [("compute", "計算", "#2a78d6"), ("alloc", "確保と解放（OpenBLAS の共有の表）", "#eb6834"),
        ("omp", "OpenMP のランタイム（libgomp）", "#1baf7a"), ("other", "その他（カーネル等・libc・PLASMA）", "#9a9a96"),
        ("offcpu", "CPU 外", "#d6d5d0")]
SIZE = 4096


def load():
    rows = []
    e = pd.read_csv(ANA / "2026-12-02_qr-gomp-bestib-epyc/data/b_perf.csv")
    ibt = {(int(a), int(b)): int(c) for a, b, c in (l.split()[:3] for l in open(
        Path.home() / "Workspace/plasma-bench/scripts/hpc/epyc7543/campaigns/2026-12-02_qr-gomp/ib_bestib.txt")
        if l.strip() and not l.startswith("#"))}
    e = e[(e.kind == "perf") & (e["size"] == SIZE)]
    for _, r in e.iterrows():
        rows.append(dict(machine="epyc", nb=int(r.nb), ib=ibt[(SIZE, int(r.nb))], T_ms=r.T_med * 1000,
                         **{c: r[f"{c}_pct"] for c, _, _ in CATS}))
    a = pd.read_csv(ANA / "2026-12-02_aoba-bestib-gomp-split/data/c_bestib.csv")
    a = a[(a.run == "bestib") & (a["size"] == SIZE)]
    for _, r in a.iterrows():
        rows.append(dict(machine="aoba", nb=int(r.nb), ib=int(r.ib), T_ms=r.T_perf_ms,
                         **{c: r[f"perf_{c}_pct"] for c, _, _ in CATS}))
    f = pd.read_csv(ANA / "2026-11-24_task-overhead-cause/data/l_compare.csv")
    f = f[f.config.str.startswith("flow2") & (f["size"] == SIZE)]
    for _, r in f.iterrows():
        rows.append(dict(machine="flow2", nb=int(r.nb), ib=None, T_ms=r.T_ms,
                         **{c: r[f"{c}_pct"] for c, _, _ in CATS}))
    d = pd.DataFrame(rows).sort_values(["machine", "nb"])
    d["sum_pct"] = d[[c for c, _, _ in CATS]].sum(axis=1)
    return d


PANELS = [("epyc", "EPYC 7543（p = 32、libgomp、最適な ib）"),
          ("aoba", "AOBA（EPYC 7702、p = 64、libgomp、最適な ib）"),
          ("flow2", "不老・弐（EPYC 9965、p = 192、libgomp、最適な ib）")]


def main():
    d = load()
    d.to_csv(OUT / "data/a_breakdown.csv", index=False)
    plt = setup_plot()
    fig, axes = plt.subplots(1, 3, figsize=(16, 6.2), sharey=True, facecolor="white")
    for ax, (m, title) in zip(axes, PANELS):
        g = d[d.machine == m].reset_index(drop=True)
        x = range(len(g))
        bottom = [0.0] * len(g)
        for c, lab, col in CATS:
            ax.bar(x, g[c], bottom=bottom, color=col, width=0.7, label=lab, edgecolor="white", lw=0.5)
            bottom = [b + v for b, v in zip(bottom, g[c])]
        for i, r in g.iterrows():
            ax.text(i, 101.5, f"{r.T_ms:.0f} ms", ha="center", va="bottom", fontsize=9, color="#262626")
        ax.set_xticks(list(x))
        ax.set_xticklabels([str(n) for n in g.nb])
        ax.set_xlabel("nb")
        ax.set_title(title, fontsize=11.5, loc="left")
        ax.set_ylim(0, 108)
        ax.grid(True, axis="y", color="#e6e5e1", lw=0.7)
        ax.set_axisbelow(True)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
    axes[0].set_ylabel("p × Time に対する割合 [%]（perf）")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=5, frameon=False, fontsize=10, bbox_to_anchor=(0.5, 0.06))
    fig.suptitle(f"QR（size {SIZE}）の時間の内訳：perf、OpenBLAS のまま（共有の表あり）、3 回の中央値。棒の上は perf を付けた実行の Time",
                 x=0.01, ha="left", fontsize=13)
    note = ("EPYC 7543：analysis/2026-12-02_qr-gomp-bestib-epyc（12-02 の計測、gomp ビルド。size 4096 の ib は過去（libiomp5）のベンチマークで最速の ib）。AOBA：analysis/2026-12-02_aoba-bestib-gomp-split（最適な ib ＝ 過去のベンチマークで最速の ib）。"
            "不老・弐：analysis/2026-11-24_task-overhead-cause §5.3（nb 32 は測っていない）。\n"
            "不老・弐は perf を付けると遅くなる（size 4096 で perf の Time ÷ stamp の Time ＝ 1.02〜1.37）。不老・弐の「その他」にはカーネル等 0.3〜22% を含む。"
            "最適な ib ＝ 過去のベンチマークで最速の ib")
    fig.text(0.01, 0.005, note, fontsize=8, color="#595959", va="bottom", ha="left")
    fig.tight_layout(rect=(0, 0.13, 1, 0.94))
    fig.savefig(OUT / "fig_perf_3cpu.png", dpi=120, facecolor="white")
    print(d.round(1).to_string(index=False))


if __name__ == "__main__":
    main()
