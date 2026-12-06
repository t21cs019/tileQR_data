"""条件ごとの要約 → data/b_conditions.csv（Time と ①②③ など）、b_levels.csv（固定ありの速い回・遅い回の内訳）"""
import csv
from common import OUT, KINDS, LABEL, SLOW_MS, summ, write_csv

rows = list(csv.DictReader(open(OUT / "a_per_process.csv")))
num = lambda r, k: float(r[k]) if r.get(k) else None

out = []
for k in KINDS:
    rs = [r for r in rows if r["kind"] == k]
    s = summ([num(r, "Time_ms") for r in rs])
    d = {"kind": k, "label": LABEL[k], **{f"Time_{a}": b for a, b in s.items()}, "cv": s["sd"] / s["mean"],
         "n_slow": sum(num(r, "Time_ms") >= SLOW_MS for r in rs)}
    if rs[0].get("T"):
        for c in ("r1", "r2", "r3", "pre", "post", "warm", "r1_lastin", "r1_medin", "r2_maxthr", "r2_medthr", "d_minflt", "d_nvcsw"):
            xs = [num(r, c) for r in rs if num(r, c) is not None]
            if xs:
                ss = summ(xs)
                d[f"{c}_med"] = ss["med"]
                d[f"{c}_q25"] = ss["q25"]
                d[f"{c}_q75"] = ss["q75"]
                if c == "r3":
                    d["r3_min"], d["r3_max"], d["r3_sd"] = ss["min"], ss["max"], ss["sd"]
    out.append(d)
write_csv(OUT / "b_conditions.csv", out)

lv = []
for k in ("noshim", "none-def"):
    for name, sel in (("fast", lambda t: t < SLOW_MS), ("slow", lambda t: t >= SLOW_MS)):
        rs = [r for r in rows if r["kind"] == k and sel(num(r, "Time_ms"))]
        d = {"kind": k, "level": name, "n": len(rs), "Time_med": summ([num(r, "Time_ms") for r in rs])["med"]}
        if k == "none-def":
            for c in ("r1", "r2", "r3", "post", "r2_maxthr", "r2_medthr", "r2_nthr_gt6", "d_minflt", "d_nvcsw"):
                d[f"{c}_min"] = min(num(r, c) for r in rs)
                d[f"{c}_max"] = max(num(r, c) for r in rs)
                d[f"{c}_med"] = summ([num(r, c) for r in rs])["med"]
        lv.append(d)
write_csv(OUT / "b_levels.csv", lv)

for d in out:
    print(f"{d['kind']:16s} T med {d['Time_med']:5.1f} [{d['Time_q25']:.1f},{d['Time_q75']:.1f}] sd {d['Time_sd']:.1f} slow {d['n_slow']}/50",
          *(f"{c} {d[c + '_med']:.2f}" for c in ("r1", "r2", "r3", "pre", "post", "warm") if d.get(c + "_med") is not None))
for d in lv:
    print(d)
