"""実測と予測（τ なし・τ あり）の時間を点ごとに並べ、検算する。

入力
  AOBA 実測（スイープ）：raw/qr_sweep/aoba-b_s1_smt-off（tileqr_data.kurzak.load_qr_curves。反復の平均 → ib について最大
      → ノード間の平均。fig_perf_by_config_loao57.png の元と同じ読み込み）
  AOBA 実測（libgomp・最適な ib）：analysis/2026-11-24_task-overhead-cause/data/aoba-b_s1_smt-off_tau-cause_20261201_180830/runs.csv
      の kind = stamp の Time_sec、3回の中央値
  不老・弐 実測：analysis/2026-11-11_flow2-curves/data/curves.csv の flow2 p=192 base（速い水準）と mean（5回の平均）
出力
  data/a_points.csv（machine, source, size, nb, t_meas, t_pred_notau, t_pred_tau, diff_notau, diff_tau）[s]
検算（assert）
  1. 不老・弐の τ なしの GFlops が qr_ratio.csv の pred と一致（qr_ratio.py は A = 99.7 なので A の比で直してから）
  2. τ = 17.3 µs のとき、2026-11-18_flow2-tau-ap/data/summary.csv の fast の nb_pred と t_err_at_obsopt を再現
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from common import ANA, MACHINES, OUT, ROOT, W, t_notau, t_tau  # noqa: E402

sys.path.insert(0, str(ROOT / "src"))
from tileqr_data import kurzak  # noqa: E402

BESTIB = ANA / "2026-11-24_task-overhead-cause/data/aoba-b_s1_smt-off_tau-cause_20261201_180830/runs.csv"


def rows(machine, source, size, nb, t_meas):
    m = MACHINES[machine]
    d = pd.DataFrame(dict(machine=machine, source=source, size=np.asarray(size, int), nb=np.asarray(nb, int),
                          t_meas=np.asarray(t_meas, float)))
    d["t_pred_notau"] = t_notau(d["size"], d.nb, m["p"], m["A"], m["beta"])
    d["t_pred_tau"] = t_tau(d["size"], d.nb, m["p"], m["A"], m["beta"])
    d["diff_notau"] = d.t_meas - d.t_pred_notau
    d["diff_tau"] = d.t_meas - d.t_pred_tau
    return d


def main():
    out = []
    # AOBA スイープ
    c = kurzak.load_qr_curves(exclude_config=(), exclude_points=())
    a = c[(c.config == "aoba-b_s1_smt-off") & (c.nb >= 32) & (c.nb <= 512)].sort_values(["size", "nb"])
    assert (a.threads == 64).all()
    out.append(rows("aoba", "sweep", a["size"], a.nb, W(a["size"]) / a.GFlops / 1e9))
    # AOBA libgomp・最適な ib（12-01）
    r = pd.read_csv(BESTIB)
    r = r[r.kind == "stamp"]
    assert (r.threads == 64).all() and (r.exit == 0).all()
    g = r.groupby(["size", "nb"]).agg(t=("Time_sec", "median"), n=("Time_sec", "size"), ib=("ib", "first")).reset_index()
    assert (g.n == 3).all(), g
    out.append(rows("aoba", "gomp_bestib_1201", g["size"], g.nb, g.t))
    # 不老・弐
    cu = pd.read_csv(ANA / "2026-11-11_flow2-curves/data/curves.csv")
    for ser, src in [("flow2 p=192 base", "fast"), ("flow2 p=192 mean", "mean5")]:
        f = cu[cu.series == ser].sort_values(["size", "nb"])
        out.append(rows("flow2", src, f["size"], f.nb, W(f["size"]) / f.GFlops / 1e9))
    d = pd.concat(out, ignore_index=True)

    # 検算1：qr_ratio.csv
    m = MACHINES["flow2"]
    q = pd.read_csv(ANA / "2026-11-11_flow2-curves/data/qr_ratio.csv")
    q = q[q.series == "flow2 p=192 base"]
    ff = d[(d.machine == "flow2") & (d.source == "fast")].merge(q, on=["size", "nb"])
    assert len(ff) == len(q) == 424
    g_pred = W(ff["size"]) / ff.t_pred_notau / 1e9 * (99.7 / m["A"])
    rel1 = np.abs(g_pred / ff.pred - 1).max()
    assert rel1 < 5e-5, rel1          # qr_ratio.csv は %.5g（相対の丸め 5e-5 以内）
    # 式そのものを qr_ratio.py の pred() と比べる（丸めなし）
    sys.path.insert(0, str(ANA / "2026-11-11_flow2-curves/scripts"))
    import qr_ratio
    rel1b = np.abs(g_pred / qr_ratio.pred(ff.nb.astype(float), ff["size"].astype(float)) - 1).max()
    assert rel1b < 1e-12, rel1b
    # 比をとらずに A = 99.689 のまま比べたときのずれ
    rel1c = np.abs(W(ff["size"]) / ff.t_pred_notau / 1e9 / ff.pred - 1).max()
    print(f"検算1: qr_ratio.csv と相対 {rel1:.2e}（A 99.7 に直して）、pred() と {rel1b:.1e}。A = 99.689 のままでは {rel1c:.2e}")

    # 検算2：tau-ap summary.csv（τ = 17.3、fast）
    s = pd.read_csv(ANA / "2026-11-18_flow2-tau-ap/data/summary.csv")
    s = s[(s.tau == 17.3) & (s["agg"] == "fast")].set_index("size")
    mx = 0.0
    for size, gs in d[(d.machine == "flow2") & (d.source == "fast")].groupby("size"):
        gs = gs.reset_index(drop=True)
        tp = t_tau(gs["size"], gs.nb, m["p"], m["A"], m["beta"], tau_us=17.3)
        nb_pred = int(gs.nb[int(np.argmin(tp))])
        io = int(np.argmin(gs.t_meas))
        err = tp[io] / gs.t_meas[io] - 1
        assert nb_pred == s.loc[size, "nb_pred"] and int(gs.nb[io]) == s.loc[size, "nb_obs"]
        assert abs(err - s.loc[size, "t_err_at_obsopt"]) < 5e-4 * abs(s.loc[size, "t_err_at_obsopt"]) + 1e-12, (size, err)
        mx = max(mx, abs(err / s.loc[size, "t_err_at_obsopt"] - 1))
    print(f"検算2: tau-ap summary の nb_pred・nb_obs が一致、t_err_at_obsopt と相対 {mx:.2e}（summary は %.4g）")
    # τ = 17.28（a·p そのまま）と 17.3 の差
    f = d[(d.machine == "flow2")]
    t173 = t_tau(f["size"], f.nb, m["p"], m["A"], m["beta"], tau_us=17.3)
    print(f"τ 17.28 と 17.3 の予測時間の差：相対最大 {np.abs(f.t_pred_tau / t173 - 1).max():.2e}")

    d.to_csv(OUT / "data/a_points.csv", index=False, float_format="%.6g")
    print(d.groupby(["machine", "source"]).size())


if __name__ == "__main__":
    main()
