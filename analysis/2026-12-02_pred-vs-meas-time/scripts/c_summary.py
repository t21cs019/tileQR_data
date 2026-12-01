"""size ごとに、予測が実測より長い nb（実測 − 予測 < 0）の範囲と、差が最大（絶対値）の所をまとめる。

入力：data/a_points.csv。対象は主の系列（AOBA は sweep、不老・弐は fast）。
出力：data/c_summary.csv（machine, model, size, nb_min, nb_max, n_pts, nb_pred_longer, n_longer,
      nb_absmax, diff_absmax, t_meas_at, rel_at（差 ÷ 実測）, nb_meas_opt, rel_at_meas_opt）
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pandas as pd  # noqa: E402
from common import OUT  # noqa: E402



def main():
    d = pd.read_csv(OUT / "data/a_points.csv")
    d = d[((d.machine == "aoba") & (d.source == "sweep")) | ((d.machine == "flow2") & (d.source == "fast"))]
    rows = []
    for (mach, size), g in d.groupby(["machine", "size"]):
        g = g.sort_values("nb").reset_index(drop=True)
        grid = list(g.nb)
        io = g.t_meas.idxmin()
        for model in ["notau", "tau"]:
            df = g[f"diff_{model}"]
            neg = g.nb[df < 0].tolist()
            # 区間にまとめる
            segs, cur = [], []
            for nb in neg:
                if cur and grid.index(nb) != grid.index(cur[-1]) + 1:
                    segs.append(cur); cur = []
                cur.append(nb)
            if cur:
                segs.append(cur)
            i = df.abs().idxmax()
            rows.append(dict(machine=mach, model=model, size=size, nb_min=grid[0], nb_max=grid[-1], n_pts=len(g),
                             nb_pred_longer=" ".join(f"{s[0]}-{s[-1]}" if len(s) > 1 else f"{s[0]}" for s in segs) or "なし",
                             n_longer=len(neg), nb_absmax=int(g.nb[i]), diff_absmax=df[i], t_meas_at=g.t_meas[i],
                             rel_at=df[i] / g.t_meas[i], nb_meas_opt=int(g.nb[io]), rel_at_meas_opt=df[io] / g.t_meas[io]))
    r = pd.DataFrame(rows)
    pd.set_option("display.width", 250)
    print(r.to_string(index=False, float_format=lambda x: f"{x:.4g}"))
    r.to_csv(OUT / "data/c_summary.csv", index=False, float_format="%.4g")


if __name__ == "__main__":
    main()
