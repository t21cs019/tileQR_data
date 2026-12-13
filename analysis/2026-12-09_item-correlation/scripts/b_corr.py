"""区分（駅）ごとの時間 [ms] と怪しい量の順位相関（Spearman）を、3 機種まとめてと機種ごとに出し、ヒートマップにする。

出力：data/b_spearman.csv（全部の組）、data/b_pearson_log.csv（参考：log どうしの Pearson）、fig_corr_heatmap.png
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
GROUPS = [("3 機種まとめて", t), *[(m, t[t.machine == m]) for m in ("EPYC 7543", "AOBA", "不老・弐")]]

out_s, out_p = [], []
mats = {}
for gname, d in GROUPS:
    M = np.full((len(ITEMS), len(FEAT)), np.nan); Nn = np.zeros((len(ITEMS), len(FEAT)), int)
    for i, (y, _) in enumerate(ITEMS):
        for j, (x, _) in enumerate(FEAT):
            s = d[[x, y]].dropna()
            if len(s) < 5 or s[x].nunique() < 2 or s[y].nunique() < 2:
                continue
            rho = s[x].corr(s[y], method="spearman")
            M[i, j] = rho; Nn[i, j] = len(s)
            out_s.append(dict(group=gname, item=y, feature=x, n=len(s), spearman=round(rho, 3)))
            pos = s[(s[x] > 0) & (s[y] > 0)]
            if len(pos) >= 5:
                out_p.append(dict(group=gname, item=y, feature=x, n=len(pos),
                                  pearson_log=round(np.log(pos[x]).corr(np.log(pos[y])), 3)))
    mats[gname] = (M, Nn)
pd.DataFrame(out_s).to_csv(HERE / "data/b_spearman.csv", index=False)
pd.DataFrame(out_p).to_csv(HERE / "data/b_pearson_log.csv", index=False)

style.use("slide")
fig, axes = plt.subplots(2, 2, figsize=(22, 15.5), gridspec_kw=dict(wspace=0.04, hspace=0.42))
for ax, (gname, d) in zip(axes.flat, GROUPS):
    M, Nn = mats[gname]
    im = ax.imshow(M, cmap="RdBu_r", vmin=-1, vmax=1, aspect="auto")
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            if np.isnan(M[i, j]):
                ax.text(j, i, "—", ha="center", va="center", fontsize=10, color="#999")
            else:
                ax.text(j, i, f"{M[i, j]:.2f}", ha="center", va="center", fontsize=10,
                        color="white" if abs(M[i, j]) > 0.6 else "black")
    ax.set_xticks(range(len(FEAT)), [f for _, f in FEAT], rotation=40, ha="right", fontsize=11)
    col = list(axes.flat).index(ax) % 2
    ax.set_yticks(range(len(ITEMS)), [f for _, f in ITEMS] if col == 0 else [], fontsize=11)
    ax.grid(False)
    nlock = int(d["lock"].notna().sum())
    ax.set_title(f"{gname}（{len(d)} 条件。libgomp の内訳は {nlock} 条件）", loc="left", fontsize=14)
fig.colorbar(im, ax=axes, shrink=0.6, label="Spearman の順位相関係数")
fig.suptitle("区分（駅）ごとの時間 [ms] と、怪しい量の順位相関（libgomp・perf・OpenBLAS のまま）", x=0.01, ha="left", fontsize=16)
fig.text(0.01, -0.01,
         "— ＝ 計算できない（機種の中で p・L3 / コアは一定、EPYC 7543 は libgomp の内訳を測っていない、5 条件未満）。"
         "条件：EPYC 7543 p 32（size 1024・2048・4096 × nb 32〜192 × 最適な ib・ib = nb/4）、AOBA p 64（同じ格子）、不老・弐 p 192（size 1024・4096 × nb 64〜256、最適な ib）。\n"
         "怪しい量どうしも強く相関している（nb・N・タスク数・タスク数 / p・D は、同じ size の中ではどれも nb の順に並ぶ）。相関はどれが原因かを分けない。",
         fontsize=11, color="#555", va="top", linespacing=1.6)
fig.savefig(HERE / "fig_corr_heatmap.png", dpi=150, bbox_inches="tight")
