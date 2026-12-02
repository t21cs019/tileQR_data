"""v2：τ の項を加えた案（検証中。今のモデルは τ なし）（2026-12-02 beta-tau-model の「決めたこと」）で、実測と予測の時間を nb ごとに並べる。

モデル
  τ なし        ：時間 = W / (p·A·E_カーネル·E_並列)
  τ あり（予測）：＋ a·p·タスク数、a = 0.055 µs（c0 は入れない）
  τ あり＋c0（当てはめ）：さらに ＋ c0(size)。c0 は a を固定して size ごとに当てはめ
                          （重みつき最小二乗、残差 ÷ 実測時間。beta-tau-model の T3 と同じ重み）
  W = 4/3·size³、E_カーネル = nb/(nb+β)、E_並列 = 1/(1+(√7.5·√p·nb/size)²)、
  タスク数 = N³/3 + N²/2 + N/6（N = size/nb、小数のまま）
  β・A：ib = nb/8 の断面、nb 64〜512、MRE ≤ 5% の曲線の size 間の平均（beta-tau-model の a_beta_arch.csv の nb8）
実測
  AOBA：kurzak.load_qr_curves（12-02 に直した derived：全回を平均 → 各 nb で ib 最大）の aoba-b_s1_smt-off
  不老・弐：trial-aggregation-check の各点の最大（max）。5 回の平均（mean5）は参考の点線用
出力：data/v2_points.csv、data/v2_c0.csv
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parents[1]
BTM = OUT.parent / "2026-12-02_beta-tau-model/scripts"
sys.path.insert(0, str(BTM))
from common import FLOW2, curves, t_model, tasks, beta_table  # noqa: E402

A_TAU = 0.055  # µs（beta-tau-model で決めた値）
MACH = {"aoba": ("aoba-b_s1_smt-off", "aoba-b"), "flow2": ("flow2-t1_s1_smt-off", "flow2-t1")}


def c0_fit(t_obs, t_pred):
    """size 1 つ分：min Σ((c0 − r)/t)² の解 c0 = Σ(r/t²)/Σ(1/t²)"""
    r = t_obs - t_pred
    w = 1.0 / t_obs**2
    return float((r * w).sum() / w.sum())


def main():
    q = curves()
    q["t_notau"] = t_model(q, "nb8")
    bmap, amap = beta_table("nb8")
    rows, c0rows = [], []
    for mach, (cfg, arch) in MACH.items():
        g = q[q.config == cfg].copy()
        p = g.p.iloc[0]
        g["t_tau"] = g.t_notau + g.tasks * A_TAU * p * 1e-6
        for size, h in g.groupby("size"):
            c0 = c0_fit(h.t_obs, h.t_tau)
            c0rows.append(dict(machine=mach, size=size, p=p, A=amap[arch], beta=bmap[arch],
                               tau_us=A_TAU * p, c0_ms=c0 * 1e3))
            g.loc[h.index, "t_tau_c0"] = h.t_tau + c0
        g["source"] = "max" if mach == "flow2" else "sweep"
        rows.append(g)
        if mach == "flow2":
            m5 = pd.read_csv(FLOW2)[["size", "nb", "mean5"]]
            m5 = m5.assign(t_obs=(4 / 3 * m5["size"].astype(float) ** 3) / (m5.mean5 * 1e9),
                           config=cfg, source="mean5")
            rows.append(m5.drop(columns="mean5"))
    d = pd.concat(rows, ignore_index=True)
    d["machine"] = d.config.map({v[0]: k for k, v in MACH.items()})
    for k in ("notau", "tau", "tau_c0"):
        d[f"diff_{k}"] = d.t_obs - d[f"t_{k}"]
    cols = ["machine", "source", "size", "nb", "t_obs", "t_notau", "t_tau", "t_tau_c0",
            "diff_notau", "diff_tau", "diff_tau_c0"]
    d = d[cols].sort_values(["machine", "source", "size", "nb"])
    d.to_csv(OUT / "data/v2_points.csv", index=False, float_format="%.6g")
    c = pd.DataFrame(c0rows)
    c.to_csv(OUT / "data/v2_c0.csv", index=False, float_format="%.5g")
    print(c.to_string(index=False))

    # 検算：t_notau を 12-02 の式（common.t_notau）と比べる（β・A が同じなので一致するはず）
    sys.path.insert(0, str(OUT / "scripts"))
    import importlib.util
    spec = importlib.util.spec_from_file_location("c1202", OUT / "scripts/common.py")
    c1202 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(c1202)
    for mach, (cfg, arch) in MACH.items():
        x = d[(d.machine == mach) & (d.source != "mean5")]
        ref = c1202.t_notau(x["size"], x.nb, 64 if mach == "aoba" else 192, amap[arch], bmap[arch])
        assert np.allclose(x.t_notau, ref, rtol=1e-9), mach
        # タスク数の式も確かめる（N/6 を足した分だけ違う）
        n = x["size"] / x.nb
        assert np.allclose(tasks(x["size"].astype(float), x.nb.astype(float)), n**3 / 3 + n**2 / 2 + n / 6)
    print("検算 OK：τ なしは 12-02 の式と一致（同じ β・A のとき）")


if __name__ == "__main__":
    main()
