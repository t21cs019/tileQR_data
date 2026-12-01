"""①（スレッドの生成）と②（各スレッドの最初の malloc）の時間の表と、p に対する増え方。
定義（ms、領域の入りから出まで＝主スレッドの GOMP_parallel の前後）：
  ①：none の区間の中の 1 つ目の領域（r1）。照合として thr の warm の領域（計時の前の空の並列領域＝生成だけ）
  ②：none の区間の中の 2 つ目の領域（r2）。照合として thr の区間の中の r2（warm で生成を済ませたあとの最初の malloc）と、
      tm の warm − thr の warm（中央値の差）
  残り：tm の区間の中の r1 + r2（①②を外に出したあとに区間に残る分）
出力：data/b_startup.csv（条件ごとの要約：n・中央値・四分位・最小・最大）、data/b_pscale.csv（size 1024 の p 8→32 の比と、log-log の傾き）
"""
import csv
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import OUT, summ, write_csv  # noqa: E402

rows = list(csv.DictReader(open(OUT / "a_per_process.csv")))
CASES = [(1024, 8), (1024, 16), (1024, 32), (4096, 32)]
QTY = [
    ("①生成", "none", "r1"),
    ("①生成(thrのwarm)", "thr", "warm_ms"),
    ("①で最後のスレッドが入るまで", "none", "r1_lastin"),
    ("②malloc", "none", "r2"),
    ("②malloc(thrの区間)", "thr", "r2"),
    ("②の1スレッドの最大", "none", "r2_maxthr"),
    ("②の1スレッドの中央値", "none", "r2_medthr"),
    ("①+②の warm(tm)", "thrmalloc", "warm_ms"),
    ("残り r1+r2(tm)", "thrmalloc", "r1+r2"),
]
out = []
for wait in ("def", "act"):
    for size, p in CASES:
        for name, warm, col in QTY:
            g = [r for r in rows if r["kind"] != "rep2" and r["warm"] == warm and r["wait"] == wait
                 and int(r["size"]) == size and int(r["p"]) == p]
            if col == "r1+r2":
                xs = [float(r["r1"]) + float(r["r2"]) for r in g]
            else:
                xs = [float(r[col]) for r in g]
            out.append({"wait": wait, "size": size, "p": p, "qty": name, "warm": warm, "col": col, **summ(xs)})
write_csv(OUT / "b_startup.csv", out)


def med(wait, size, p, name):
    return next(o["med"] for o in out if o["wait"] == wait and o["size"] == size and o["p"] == p and o["qty"] == name)


ps = []
for wait in ("def", "act"):
    for name, *_ in QTY:
        y = [med(wait, 1024, p, name) for p in (8, 16, 32)]
        slope = np.polyfit(np.log([8, 16, 32]), np.log(y), 1)[0] if min(y) > 0 else float("nan")
        # p=192 への外挿（目安）：傾きどおりのべき乗と、p に比例
        ps.append({"wait": wait, "qty": name, "p8": y[0], "p16": y[1], "p32": y[2],
                   "r16_8": y[1] / y[0], "r32_16": y[2] / y[1], "r32_8": y[2] / y[0], "slope": slope,
                   "p192_pow": y[2] * (192 / 32) ** slope, "p192_lin": y[2] * 6,
                   "s4096_over_1024_p32": med(wait, 4096, 32, name) / y[2]})
write_csv(OUT / "b_pscale.csv", ps)
for o in ps:
    print(f"{o['wait']} {o['qty']:24s} p8 {o['p8']:.3f} p16 {o['p16']:.3f} p32 {o['p32']:.3f} 32/8 {o['r32_8']:.2f} slope {o['slope']:.2f} 192pow {o['p192_pow']:.1f} lin {o['p192_lin']:.1f} 4096/1024 {o['s4096_over_1024_p32']:.2f}")
print()
for o in out:
    if o["qty"] in ("①生成", "②malloc", "①+②の warm(tm)", "残り r1+r2(tm)", "①生成(thrのwarm)", "②malloc(thrの区間)"):
        print(f"{o['wait']} {o['size']} p{o['p']:2d} {o['qty']:20s} med {o['med']:.3f} [{o['q25']:.3f},{o['q75']:.3f}] max {o['max']:.3f}")

# まれに大きい回：中央値の 3 倍を超える回の数と、その値（①②と、warm の領域。全 warm・待ち方の 750 − 30 プロセスから）
big = []
for r in rows:
    if r["kind"] == "rep2":
        continue
    for col, label in (("r1", "①(none)"), ("r2", "②(none・thr)"), ("warm_ms", "warm(thr・tm)")):
        if r[col] == "" or (col == "r1" and r["warm"] != "none") or (col == "r2" and r["warm"] == "thrmalloc"):
            continue
        name = {"r1": "①生成", "r2": "②malloc" if r["warm"] == "none" else "②malloc(thrの区間)",
                "warm_ms": "①生成(thrのwarm)" if r["warm"] == "thr" else "①+②の warm(tm)"}[col]
        m = med(r["wait"], int(r["size"]), int(r["p"]), name)
        if float(r[col]) > 3 * m:
            big.append({"tag": r["tag"], "qty": name, "ms": float(r[col]), "med": m, "T": float(r["T"])})
write_csv(OUT / "b_big.csv", big)
print(f"\n中央値の 3 倍を超える回: {len(big)}")
for b in big:
    print(f"  {b['tag']:28s} {b['qty']:18s} {b['ms']:.2f} (med {b['med']:.2f}) T {b['T']:.1f}")
