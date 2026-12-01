"""a：全点の表。kernel × mode × shim × p × nb × ib × K の1回の時間（3回の中央値）、p = 1 に対する比、
1コアの計測（同じ nb・ib）に対する比、実効クロック、クロックで直した比（サイクル数の比）。

出力：data/a_table.csv（全 336 点）、data/a_check.csv（データの確かめ：件数・p = 1 indep と1コアの比・回の幅）
- t_us：summary の median 列（1回の呼び出し）の3回の中央値 [µs]。t_mean_us は mean 列の3回の中央値
- round_us：round_median（1回 ＝ 全スレッドの所要時間の最大）の3回の中央値
- ghz：runs.csv の ghz_proc の3回の中央値（参考に ghz_percpu）
- ratio_p1：同じ kernel・mode・shim・nb・ib・K の p = 1 に対する時間の比。cyc_ratio_p1：時間 × ghz での比
- ratio_1core：1コアの計測（a_grid の t_rep）に対する比。cyc_ratio_1core：1コアのクロックを clock.txt の中央値として
- clock_factor_1core ＝ f_1コア / ghz（クロックの低下で説明できる倍率）。ratio_1core ＝ clock_factor_1core × cyc_ratio_1core
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (OUT, load_summary, load_runs, load_onecore, onecore_ghz, median, write_csv)  # noqa: E402

S = load_summary()
R = load_runs()
OC = load_onecore()
F1, F1min, F1max = onecore_ghz()
print(f"1コアの clock.txt：中央値 {F1:.3f} GHz（{F1min:.3f}〜{F1max:.3f}）")

rows = {}
for k, reps in S.items():
    kernel, mode, shim, p, nb, ib, K = k
    assert len(reps) == 3, k
    t = [float(reps[r]["median"]) * 1e6 for r in (1, 2, 3)]
    tm = [float(reps[r]["mean"]) * 1e6 for r in (1, 2, 3)]
    rd = [float(reps[r]["round_median"]) * 1e6 for r in (1, 2, 3)]
    g = [float(R[k][r]["ghz_proc"]) for r in (1, 2, 3)]
    gp = [float(R[k][r]["ghz_percpu"]) for r in (1, 2, 3)]
    tmed = median(t)
    rows[k] = dict(kernel=kernel, mode=mode, shim=shim, p=p, nb=nb, ib=ib,
                   ib_kind=("nb/4" if ib == nb // 4 else "best"), K=K, K_kind=("0" if K == 0 else "mid"),
                   N=int(reps[1]["N"]), n_calls=int(reps[1]["n_calls"]),
                   t_us=tmed, t_r1=t[0], t_r2=t[1], t_r3=t[2], spread=(max(t) - min(t)) / tmed,
                   t_mean_us=median(tm), round_us=median(rd), ghz=median(g), ghz_min=min(g), ghz_max=max(g),
                   ghz_percpu=median(gp))

out = []
for k, r in sorted(rows.items(), key=lambda x: (x[0][0], x[0][1], x[0][2], x[0][4], x[0][5], x[0][6], x[0][3])):
    kernel, mode, shim, p, nb, ib, K = k
    b = rows[(kernel, mode, shim, 1, nb, ib, K)]
    r["ratio_p1"] = r["t_us"] / b["t_us"]
    r["cyc_ratio_p1"] = (r["t_us"] * r["ghz"]) / (b["t_us"] * b["ghz"])
    oc = OC.get((kernel, nb, ib))
    r["onecore_us"] = oc * 1e6
    r["ratio_1core"] = r["t_us"] / r["onecore_us"]
    r["clock_factor_1core"] = F1 / r["ghz"]
    r["cyc_ratio_1core"] = r["ratio_1core"] / r["clock_factor_1core"]
    out.append(r)
write_csv(OUT / "a_table.csv", out)

# 確かめ
chk = []
for r in out:
    if r["p"] == 1 and r["mode"] == "indep":
        chk.append(dict(what="indep p1 / 1コア", kernel=r["kernel"], shim=r["shim"], nb=r["nb"], ib=r["ib"],
                        value=r["ratio_1core"], r1=r["t_r1"] / r["onecore_us"], r2=r["t_r2"] / r["onecore_us"],
                        r3=r["t_r3"] / r["onecore_us"]))
write_csv(OUT / "a_check.csv", chk)
print("点の数", len(out))
print("indep p1 / 1コア：", f"{min(c['value'] for c in chk):.3f}〜{max(c['value'] for c in chk):.3f}")
sp = sorted(out, key=lambda r: -r["spread"])[:8]
for r in sp:
    print("幅の大きい点", r["kernel"], r["mode"], r["shim"], r["p"], r["nb"], r["ib"], r["K"], f"{r['spread']:.3f}")
print("mean/median の最大", max(r["t_mean_us"] / r["t_us"] for r in out))
