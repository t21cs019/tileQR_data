"""v2：size ごとのまとめ（12-02 の c_summary.py と同じ項目＋当てはめの線）。

項目：実測の最適 nb、予測（当てはめ）が実測より長い nb の範囲、差の絶対値が最大の nb（差 [s]、÷実測）、
実測の最適 nb での 予測÷実測 − 1、予測の最適 nb（予測時間の argmin）と、そこでの実測の性能比。
入力：data/v2_points.csv　出力：data/v2_summary.csv
"""
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parents[1]
MAIN = {"aoba": "sweep", "flow2": "max"}


def ranges(nb):
    """連続する格子点の nb を「a–b」にまとめる（格子の刻みは 4 か 8）"""
    nb = list(nb)
    if not nb:
        return "なし"
    out, start, prev = [], nb[0], nb[0]
    for x in nb[1:]:
        if x - prev > 8:
            out.append(f"{start}–{prev}" if start != prev else f"{start}")
            start = x
        prev = x
    out.append(f"{start}–{prev}" if start != prev else f"{start}")
    return "、".join(out)


def main():
    d = pd.read_csv(OUT / "data/v2_points.csv")
    rows = []
    for mach, src in MAIN.items():
        for size, g in d[(d.machine == mach) & (d.source == src)].groupby("size"):
            g = g.sort_values("nb").reset_index(drop=True)
            jo = g.t_obs.idxmin()
            r = dict(machine=mach, size=size, nb_opt=int(g.nb[jo]))
            for k in ("notau", "tau", "tau_c0"):
                diff = g[f"diff_{k}"]
                im = diff.abs().idxmax()
                jp = g[f"t_{k}"].idxmin()
                r[f"longer_{k}"] = ranges(g.nb[diff < 0])
                r[f"maxdiff_nb_{k}"] = int(g.nb[im])
                r[f"maxdiff_s_{k}"] = float(diff[im])
                r[f"maxdiff_rel_{k}"] = float(diff[im] / g.t_obs[im])
                r[f"err_at_opt_{k}"] = float(g[f"t_{k}"][jo] / g.t_obs[jo] - 1)
                r[f"medabs_err_{k}"] = float(np.median(np.abs(g[f"t_{k}"] / g.t_obs - 1)))
                r[f"nb_pred_{k}"] = int(g.nb[jp])
                r[f"perf_{k}"] = float(g.t_obs.min() / g.t_obs[jp])
            rows.append(r)
    s = pd.DataFrame(rows)
    s.to_csv(OUT / "data/v2_summary.csv", index=False, float_format="%.4g")
    pd.set_option("display.width", 250)
    for k in ("notau", "tau", "tau_c0"):
        print(f"--- {k}")
        print(s[["machine", "size", "nb_opt", f"longer_{k}", f"maxdiff_nb_{k}", f"maxdiff_s_{k}", f"maxdiff_rel_{k}",
                 f"err_at_opt_{k}", f"medabs_err_{k}", f"nb_pred_{k}", f"perf_{k}"]].to_string(index=False, float_format="%.3g"))


if __name__ == "__main__":
    main()
