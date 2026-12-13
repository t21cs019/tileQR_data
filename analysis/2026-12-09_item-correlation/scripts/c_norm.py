"""size の影響を除いた相関（b_corr.py の続き）。3 つのやり方で同じ形のヒートマップを作る。

(1) 1 タスクあたり：区分の時間 × p ÷ タスク数 [µs/タスク]（全スレッドで合わせた時間をタスクで割る）
(2) 1 Flop あたり ：区分の時間 ÷ (演算量 / p) [ms/GFlop]（理想ならコア 1 つの計算の速さの逆数）
(3) size を固定した偏相関：区分の時間 [ms] と怪しい量の順位を、それぞれ size の順位で回帰した残りどうしの相関（partial Spearman）
出力：fig_corr_per_task.png、fig_corr_per_flop.png、fig_corr_partial_size.png、data/c_corr_norm.csv
"""
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
import pandas as pd
from tileqr_data import style

HERE = Path(__file__).resolve().parents[1]
t = pd.read_csv(HERE / "data/a_items.csv")
ITEMS = [("T_ms", "Time（全体）"), ("compute", "③d 計算"), ("alloc", "③c 共有の表"), ("omp", "③b libgomp（全体）"),
         ("lock", "　③b ロックの待ち"), ("tb", "　③b・③e タスクを待つバリア"), ("b", "　③b タスクを見ないバリア"),
         ("other", "その他（カーネル等・libc・PLASMA）"), ("offcpu", "CPU 外")]
FEAT = [("p", "コア数 p"), ("size", "size"), ("nb", "nb"), ("ib", "ib"), ("ib_over_nb", "ib / nb"),
        ("N", "N＝size/nb"), ("tasks", "タスク数"), ("tasks_per_p", "タスク数 / p"), ("D", "クリティカルパス D"),
        ("par_per_p", "平均の並列度 / p"), ("W_per_p", "演算量 / p"), ("mem_per_p", "行列のメモリ / p"),
        ("L3_per_core", "L3 / コア")]
MACH = ("EPYC 7543", "AOBA", "不老・弐")


def spearman(x, y):
    return x.rank().corr(y.rank())


def partial_spearman(x, y, z):
    rx, ry, rz = x.rank(), y.rank(), z.rank()
    if rz.nunique() < 2:
        return rx.corr(ry)
    res = lambda r: r - np.polyval(np.polyfit(rz, r, 1), rz)
    a, b = res(rx), res(ry)
    if a.std() < 1e-9 or b.std() < 1e-9:
        return np.nan
    return a.corr(b)


def corr_table(d, how):
    M = np.full((len(ITEMS), len(FEAT)), np.nan)
    for i, (y, _) in enumerate(ITEMS):
        for j, (x, _) in enumerate(FEAT):
            s = d[list(dict.fromkeys([x, y, "size"]))].dropna()
            if len(s) < 5 or s[x].nunique() < 2 or s[y].nunique() < 2:
                continue
            if how == "partial":
                if x in ("size", "W_per_p", "mem_per_p") and d.machine.nunique() == 1:
                    continue        # 機種の中では size と同じ順位なので、size を除くと何も残らない
                M[i, j] = partial_spearman(s[x], s[y], s["size"])
            else:
                M[i, j] = spearman(s[x], s[y])
    return M


VARIANTS = [
    ("per_task", "1 タスクあたりの時間（区分の時間 × p ÷ タスク数）と怪しい量の順位相関",
     lambda d: d.assign(**{k: d[k] * d.p / d.tasks * 1000 for k, _ in ITEMS}), "spearman"),
    ("per_flop", "1 Flop あたりの時間（区分の時間 ÷ 演算量/p）と怪しい量の順位相関",
     lambda d: d.assign(**{k: d[k] / d.W_per_p for k, _ in ITEMS}), "spearman"),
    ("partial_size", "size を固定した偏相関（区分の時間 [ms]、partial Spearman）",
     lambda d: d, "partial"),
]
out = []
style.use("slide")
for key, title, tf, how in VARIANTS:
    d0 = tf(t.copy())
    groups = [("3 機種まとめて", d0), *[(m, d0[d0.machine == m]) for m in MACH]]
    fig, axes = plt.subplots(2, 2, figsize=(22, 15.5), gridspec_kw=dict(wspace=0.04, hspace=0.42))
    for k, (ax, (gname, d)) in enumerate(zip(axes.flat, groups)):
        M = corr_table(d, how)
        for i, (y, _) in enumerate(ITEMS):
            for j, (x, _) in enumerate(FEAT):
                if not np.isnan(M[i, j]):
                    out.append(dict(variant=key, group=gname, item=y, feature=x, rho=round(M[i, j], 3)))
        im = ax.imshow(M, cmap="RdBu_r", vmin=-1, vmax=1, aspect="auto")
        for i in range(M.shape[0]):
            for j in range(M.shape[1]):
                ax.text(j, i, "—" if np.isnan(M[i, j]) else f"{M[i, j]:.2f}", ha="center", va="center",
                        fontsize=10, color="#999" if np.isnan(M[i, j]) else ("white" if abs(M[i, j]) > 0.6 else "black"))
        ax.set_xticks(range(len(FEAT)), [f for _, f in FEAT], rotation=40, ha="right", fontsize=11)
        ax.set_yticks(range(len(ITEMS)), [f for _, f in ITEMS] if k % 2 == 0 else [], fontsize=11)
        ax.grid(False)
        ax.set_title(f"{gname}（{len(d)} 条件。libgomp の内訳は {int(d['lock'].notna().sum())} 条件）", loc="left", fontsize=14)
    fig.colorbar(im, ax=axes, shrink=0.6, label="順位相関係数" if how != "partial" else "偏相関係数（size を固定）")
    fig.suptitle(title, x=0.01, ha="left", fontsize=16)
    note = {"per_task": "値 ＝ 区分の時間 [ms] × p ÷ タスク数（µs/タスク）。「タスク数に比例する時間」なら、怪しい量との相関は 0 に近くなる。",
            "per_flop": "値 ＝ 区分の時間 [ms] ÷ 演算量/p [GFlop]。「演算量に比例する時間」なら、怪しい量との相関は 0 に近くなる。",
            "partial_size": "size の順位で回帰した残りどうしの相関。機種の中では size・演算量/p・メモリ/p は size と同じ順位なので —。"}[key]
    fig.text(0.01, -0.01, note + "\n— ＝ 計算できない（機種の中で p・L3/コアは一定、EPYC 7543 は libgomp の内訳なし）。機種の中では N・タスク数・タスク数/p・D・平均の並列度/p の順位は同じ。",
             fontsize=11, color="#555", va="top", linespacing=1.6)
    fig.savefig(HERE / f"fig_corr_{key}.png", dpi=150, bbox_inches="tight")
    plt.close(fig)
o = pd.DataFrame(out); o.to_csv(HERE / "data/c_corr_norm.csv", index=False)
for key in ("per_task", "per_flop", "partial_size"):
    g = o[(o.variant == key) & (o.group == "3 機種まとめて")].pivot(index="item", columns="feature", values="rho")
    print("==", key); print(g[[f for f, _ in FEAT if f in g]].round(2).to_string())
