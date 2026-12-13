"""機種ごとに log(区分の時間) = c + a·log(size) + b·log(nb) を当てはめ、size と nb の何乗で増えるかを見る（参考）。

目安：演算量に比例 → a = 3, b = 0。タスク数に比例 → a = 3, b = −3。行列の大きさに比例 → a = 2, b = 0。1 回ごとに一定 → a = 0, b = 0。
ib は nb と一緒に変わるので（最適な ib・nb/4）、b には ib の効果も入る。
出力：data/d_powerlaw.csv
"""
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parents[1]
t = pd.read_csv(HERE / "data/a_items.csv")
ITEMS = ["T_ms", "compute", "alloc", "omp", "lock", "tb", "b", "other", "offcpu"]
rows = []
for m, g in t.groupby("machine"):
    for y in ITEMS:
        s = g[["size", "nb", y]].dropna(); s = s[s[y] > 0]
        if len(s) < 6:
            continue
        X = np.column_stack([np.ones(len(s)), np.log(s["size"]), np.log(s.nb)])
        coef, *_ = np.linalg.lstsq(X, np.log(s[y]), rcond=None)
        pred = X @ coef; r2 = 1 - ((np.log(s[y]) - pred) ** 2).sum() / ((np.log(s[y]) - np.log(s[y]).mean()) ** 2).sum()
        rows.append(dict(machine=m, item=y, n=len(s), a_size=round(coef[1], 2), b_nb=round(coef[2], 2), R2=round(r2, 3)))
d = pd.DataFrame(rows); d.to_csv(HERE / "data/d_powerlaw.csv", index=False)
print(d.pivot(index="item", columns="machine", values=["a_size", "b_nb", "R2"]).reindex(ITEMS).to_string())
