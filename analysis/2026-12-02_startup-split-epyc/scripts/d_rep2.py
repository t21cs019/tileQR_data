"""rep2（--repeat=2、warm none、既定の待ち方、p 32、size 1024）の 2 回目の区間と、tm-def（p 32、size 1024）の区間を比べる。
比べる量 [ms]：区間の時間 T、pre（区間の始め〜③の入り）、r1・r2（①②の領域）、③の長さ、post、区間の中の minflt。
あわせて rep2 の 1 回目と none-def（p 32、size 1024）。分布の差は Mann–Whitney の U 検定（両側）の p 値を参考に付ける。
出力：data/d_rep2.csv
"""
import csv
import sys
from pathlib import Path

from scipy.stats import mannwhitneyu

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import OUT, summ, write_csv  # noqa: E402

rows = list(csv.DictReader(open(OUT / "a_per_process.csv")))


def grp(kind):
    return [r for r in rows if r["kind"] == kind and r["p"] == "32" and r["size"] == "1024"]


rep, tm, no = grp("rep2"), grp("tm-def"), grp("none-def")
out = []
for col in ("T", "pre", "r1", "r2", "r3", "post", "d_minflt", "d_nvcsw"):
    pairs = [("rep2 2回目", [float(r["k2_" + col]) for r in rep]), ("tm-def", [float(r[col]) for r in tm]),
             ("rep2 1回目", [float(r[col]) for r in rep]), ("none-def", [float(r[col]) for r in no])]
    for (n1, a), (n2, b) in (pairs[0:2], pairs[2:4]):
        sa, sb = summ(a), summ(b)
        pv = mannwhitneyu(a, b, alternative="two-sided").pvalue
        out.append({"qty": col, "A": n1, "B": n2, "A_med": sa["med"], "A_q25": sa["q25"], "A_q75": sa["q75"], "A_max": sa["max"],
                    "B_med": sb["med"], "B_q25": sb["q25"], "B_q75": sb["q75"], "B_max": sb["max"],
                    "A_over_B_med": sa["med"] / sb["med"] if sb["med"] else float("nan"), "mwu_p": pv})
write_csv(OUT / "d_rep2.csv", out)
for o in out:
    print(f"{o['qty']:8s} {o['A']}: {o['A_med']:.3f} [{o['A_q25']:.3f},{o['A_q75']:.3f}] max {o['A_max']:.2f} | {o['B']}: {o['B_med']:.3f} [{o['B_q25']:.3f},{o['B_q75']:.3f}] max {o['B_max']:.2f} | ratio {o['A_over_B_med']:.3f} p {o['mwu_p']:.2g}")
