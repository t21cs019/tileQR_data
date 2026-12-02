"""fig_libgomp：libgomp の中の内訳（ロックの待ち／タスク待ちのバリア／バリア／その他）を AOBA と不老・弐で並べる（2026-12-02、スライド用）。

AOBA（p = 64、最適な ib、OpenBLAS のまま、size 4096、round 1）：analysis/2026-12-02_aoba-bestib-gomp-split/data/b_gomp_split.csv
  （run = bestib、kind = perf。lock_of_gomp・team_barrier_of_gomp・barrier_of_gomp、その他 ＝ 100 − 3 つの和）
不老・弐（p = 192、最適な ib、size 4096）：analysis/2026-11-24_task-overhead-cause/data/d_flow_libgomp.csv
  （mutex_spin・team_barrier・barrier・other）
棒の上：libgomp が p × Time に占める割合（AOBA は b_gomp_split の libgomp_pct、不老・弐は data/a_breakdown.csv の omp）
出力：fig_libgomp_2cpu.png
"""
import sys
from pathlib import Path

import pandas as pd

OUT = Path(__file__).resolve().parents[1]
ANA = OUT.parent
sys.path.insert(0, str(OUT / "scripts"))
from fig import setup_plot  # noqa: E402

CATS = [("lock", "ロックの待ち：キューのロックが空くのを待つ", "#c0392b"),
        ("tb", "タスクを待つバリア：仕事が無く、タスクが来るのを待つ", "#2a78d6"),
        ("b", "タスクを見ないバリア：ほかのスレッドがそろうのを待つ", "#8fb8e8"),
        ("other", "その他", "#b5b5b0")]


def main():
    a = pd.read_csv(ANA / "2026-12-02_aoba-bestib-gomp-split/data/b_gomp_split.csv")
    a = a[(a.run == "bestib") & (a.kind == "perf") & (a["size"] == 4096)].sort_values("nb")
    aoba = pd.DataFrame(dict(nb=a.nb, lock=a.lock_of_gomp, tb=a.team_barrier_of_gomp, b=a.barrier_of_gomp,
                             gomp=a.libgomp_pct))
    aoba["other"] = 100 - aoba.lock - aoba.tb - aoba.b
    f = pd.read_csv(ANA / "2026-11-24_task-overhead-cause/data/d_flow_libgomp.csv")
    f = f[f["size"] == 4096].sort_values("nb")
    br = pd.read_csv(OUT / "data/a_breakdown.csv")
    om = br[br.machine == "flow2"].set_index("nb").omp
    flow = pd.DataFrame(dict(nb=f.nb, lock=f.mutex_spin, tb=f.team_barrier, b=f.barrier, other=f.other))
    flow["gomp"] = [om[n] for n in flow.nb]
    assert len(aoba) == 5 and len(flow) == 5
    pd.concat([aoba.assign(machine="aoba"), flow.assign(machine="flow2")]).to_csv(OUT / "data/c_libgomp.csv", index=False)
    plt = setup_plot()
    fig, axes = plt.subplots(1, 2, figsize=(14, 6.0), sharey=True, facecolor="white")
    for ax, (g, title) in zip(axes, [(aoba, "AOBA（EPYC 7702、p = 64、最適な ib）"),
                                     (flow, "不老・弐（EPYC 9965、p = 192、最適な ib）")]):
        g = g.reset_index(drop=True)
        x = range(len(g))
        bottom = [0.0] * len(g)
        for c, lab, col in CATS:
            ax.bar(x, g[c], bottom=bottom, color=col, width=0.7, label=lab, edgecolor="white", lw=0.5)
            bottom = [bb + v for bb, v in zip(bottom, g[c])]
        for i, r in g.iterrows():
            ax.text(i, 101.5, f"{r.gomp:.0f}%", ha="center", va="bottom", fontsize=10)
        ax.set_xticks(list(x))
        ax.set_xticklabels([str(int(n)) for n in g.nb])
        ax.set_xlabel("nb")
        ax.set_title(title, fontsize=12, loc="left")
        ax.set_ylim(0, 110)
        ax.grid(True, axis="y", color="#e6e5e1", lw=0.7)
        ax.set_axisbelow(True)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
    axes[0].set_ylabel("libgomp の時間の中の割合 [%]")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=2, frameon=False, fontsize=10, bbox_to_anchor=(0.5, 0.04))
    fig.suptitle("libgomp の時間の内訳（size 4096、OpenBLAS のまま）。棒の上は libgomp が p × Time に占める割合",
                 x=0.01, ha="left", fontsize=13)
    fig.text(0.01, 0.005, "AOBA：aoba-bestib-gomp-split（round 1 の perf script）。不老・弐：task-overhead-cause §5.3。"
             "数えているのは回って待つ時間（futex で寝ている時間は CPU 外）。関数の名前は機械語をソースと照らして付けた",
             fontsize=8, color="#595959", va="bottom", ha="left")
    fig.tight_layout(rect=(0, 0.14, 1, 0.94))
    fig.savefig(OUT / "fig_libgomp_2cpu.png", dpi=120, facecolor="white")
    print(pd.concat([aoba.assign(m="aoba"), flow.assign(m="flow2")]).round(1).to_string(index=False))


if __name__ == "__main__":
    main()
