"""AOBA の perf（12-01 のジョブ、p = 64、ib = nb/4。config は aoba-b_s1_smt-off@perf1201）を §5.1.8 用にまとめる。

入力：data/e_perf.csv（a_analyze.py の e 表。round の中央値の %）、data/a_runs.csv（Time の round の中央値）、
      data/b_percall.csv（obshim の pass の確保と解放の割合）
出力：
  data/l_aoba_perf.csv     AOBA p = 64 の内訳（perf・perftls）を区分にまとめた %（p × Time に対する）と壁の相当 [ms]
  data/l_compare.csv       同じ size・nb の EPYC 7543（p = 32、ib = nb/4、perf）・AOBA（p = 64）・不老・弐（p = 192、過去の最適な ib）の内訳
  data/l_time_vs_1125.csv  stamp・pass・tls の Time（3回の中央値）を 11-25 の本体の p = 64 と比べた差 [%]
  標準出力に Markdown の表

区分（a_analyze.py の g 表と同じまとめ方）：
  確保と解放 = blas_alloc + shim、OpenMP = omp_task + omp_other + omp_wait（AOBA・不老・弐は libgomp）、
  計算 = blas_compute + core_blas、その他 = kernel + libc + plasma + other_user、CPU 外 = offcpu
"""
import sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import *

NEW, MAIN = "aoba-b_s1_smt-off@perf1201", "aoba-b_s1_smt-off"
EPYC, FLOW = "epyc_s1_smt-off", "flow2-t1_s1_smt-off@bestib"
GROUPS = {"alloc": ["blas_alloc", "shim"], "omp": ["omp_task", "omp_other", "omp_wait"],
          "compute": ["blas_compute", "core_blas"], "other": ["kernel", "libc", "plasma", "other_user"], "offcpu": ["offcpu"]}
F = lambda v: float(v) if v not in (None, "") else 0.0

E = list(csv.DictReader(open(DATA / "e_perf.csv")))


def grouped(r):
    g = {k: sum(F(r.get(c)) for c in cs) for k, cs in GROUPS.items()}
    g["omp_task"] = F(r.get("omp_task"))
    g["omp_other"] = F(r.get("omp_other"))
    return g


def wcsv(name, rows):
    with open(DATA / name, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})


# 1. AOBA p = 64 の内訳
B = {(r["config"], int(r["size"]), int(r["nb"]), int(r["p"])): r for r in csv.DictReader(open(DATA / "b_percall.csv"))}
l_rows = []
for r in sorted((r for r in E if r["config"] == NEW), key=lambda r: (r["kind"], int(r["size"]), int(r["nb"]))):
    g = grouped(r)
    T = float(r["T_med"])
    rec = dict(kind=r["kind"], size=int(r["size"]), nb=int(r["nb"]), p=int(r["p"]), T_ms=T * 1e3)
    rec.update({k + "_pct": v for k, v in g.items()})
    rec.update({k + "_ms": v / 100 * T * 1e3 for k, v in g.items() if k in GROUPS})
    b = B.get((NEW, rec["size"], rec["nb"], rec["p"]))
    rec["obshim_pass_af_pct"] = F(b["af_share_pct"]) if b else None
    rec["alloc_offsets"] = r["alloc_offsets"]
    l_rows.append(rec)
wcsv("l_aoba_perf.csv", l_rows)

print("## AOBA p = 64（12-01、ib = nb/4）の内訳：p × Time に対する %（3回の中央値）")
print("| 種類 | size | nb | Time [ms] | 確保と解放 | OpenMP（libgomp） | うち GOMP_task | 計算 | その他 | CPU 外 | obshim pass の確保と解放 |")
print("|---|---|---|---|---|---|---|---|---|---|---|")
for r in l_rows:
    ob = r["obshim_pass_af_pct"]
    ob_s = f"{ob:.1f}" if r["kind"] == "perf" and ob is not None else ""
    print(f"| {r['kind']} | {r['size']} | {r['nb']} | {r['T_ms']:.1f} | {r['alloc_pct']:.1f} | {r['omp_pct']:.1f} | {r['omp_task_pct']:.1f} | "
          f"{r['compute_pct']:.1f} | {r['other_pct']:.1f} | {r['offcpu_pct']:.1f} | {ob_s} |")

print("\n## 前後（perf → perftls）の壁の相当 [ms]（割合 × Time、後 − 前）")
print("| size | nb | Time 前→後 [ms] | 確保と解放 | OpenMP | 計算 | その他 | CPU 外 |")
print("|---|---|---|---|---|---|---|---|")
idx = {(r["kind"], r["size"], r["nb"]): r for r in l_rows}
for (k, s, nb), r0 in sorted(idx.items(), key=lambda kv: (kv[0][1], kv[0][2])):
    if k != "perf" or ("perftls", s, nb) not in idx:
        continue
    r1 = idx[("perftls", s, nb)]
    print(f"| {s} | {nb} | {r0['T_ms']:.1f}→{r1['T_ms']:.1f} | " + " | ".join(f"{r1[g + '_ms'] - r0[g + '_ms']:+.1f}" for g in GROUPS) + " |")

# 2. 機種の比べ（perf、共有の表あり）
c_rows = []
for cfg, p, label in ((EPYC, 32, "EPYC 7543（p = 32、ib = nb/4、libiomp5）"), (NEW, 64, "AOBA（p = 64、ib = nb/4、libgomp）"),
                      (FLOW, 192, "不老・弐（p = 192、過去の最適な ib、libgomp）")):
    for r in E:
        if r["config"] == cfg and r["kind"] == "perf" and int(r["p"]) == p:
            g = grouped(r)
            c_rows.append(dict(machine=label, config=cfg, p=p, size=int(r["size"]), nb=int(r["nb"]), T_ms=float(r["T_med"]) * 1e3,
                               **{k + "_pct": v for k, v in g.items() if k in GROUPS}))
c_rows.sort(key=lambda r: (r["size"], r["nb"], r["p"]))
wcsv("l_compare.csv", c_rows)
print("\n## 機種の比べ（perf、p × Time に対する %）")
print("| size | nb | 機種 | Time [ms] | 確保と解放 | OpenMP | 計算 | その他 | CPU 外 |")
print("|---|---|---|---|---|---|---|---|---|")
for r in c_rows:
    print(f"| {r['size']} | {r['nb']} | {r['machine']} | {r['T_ms']:.1f} | {r['alloc_pct']:.1f} | {r['omp_pct']:.1f} | {r['compute_pct']:.1f} | {r['other_pct']:.1f} | {r['offcpu_pct']:.1f} |")

# 3. Time を 11-25 の本体（p = 64）と比べる
A = {(r["config"], r["kind"], int(r["p"]), int(r["size"]), int(r["nb"])): r for r in csv.DictReader(open(DATA / "a_runs.csv"))}
t_rows = []
for (cfg, kind, p, s, nb), r in sorted(A.items(), key=lambda kv: (kv[0][1], kv[0][3], kv[0][4])):
    if cfg != NEW or kind not in ("stamp", "pass", "tls"):
        continue
    m = A.get((MAIN, kind, p, s, nb))
    if not m:
        continue
    t1, t0 = float(r["T_med"]), float(m["T_med"])
    t_rows.append(dict(kind=kind, p=p, size=s, nb=nb, T_1125=t0, T_1201=t1, diff_pct=100 * (t1 - t0) / t0,
                       range_1125_pct=100 * (float(m["T_max"]) - float(m["T_min"])) / t0,
                       range_1201_pct=100 * (float(r["T_max"]) - float(r["T_min"])) / t1))
# perf/stamp と perftls/tls（perf を付けたことによる遅れ）
for row in t_rows:
    k2 = {"stamp": "perf", "tls": "perftls"}.get(row["kind"])
    if k2 and (NEW, k2, row["p"], row["size"], row["nb"]) in A:
        row["perf_over_same_mode"] = float(A[(NEW, k2, row["p"], row["size"], row["nb"])]["T_med"]) / row["T_1201"]
wcsv("l_time_vs_1125.csv", t_rows)
print("\n## 11-25 の本体（p = 64）との Time の比べ（3回の中央値。差 ＝ 12-01 ÷ 11-25 − 1）")
print("| size | nb | stamp 11-25→12-01 [ms]（差） | pass（差） | tls（差） | perf/stamp | perftls/tls |")
print("|---|---|---|---|---|---|---|")
ti = {(r["kind"], r["size"], r["nb"]): r for r in t_rows}
for s, nb in sorted({(r["size"], r["nb"]) for r in t_rows}):
    cells = []
    for k in ("stamp", "pass", "tls"):
        r = ti.get((k, s, nb))
        cells.append(f"{r['T_1125'] * 1e3:.1f}→{r['T_1201'] * 1e3:.1f}（{r['diff_pct']:+.1f}%）" if r else "—")
    ps, pt = ti.get(("stamp", s, nb), {}).get("perf_over_same_mode"), ti.get(("tls", s, nb), {}).get("perf_over_same_mode")
    print(f"| {s} | {nb} | " + " | ".join(cells) + f" | {ps:.2f} | {pt:.2f} |")
d = [abs(r["diff_pct"]) for r in t_rows]
print(f"\n|差| の中央値 {st.median(d):.1f}%、最大 {max(d):.1f}%（{len(d)} 条件）")
