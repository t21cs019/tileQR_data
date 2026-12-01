"""c：最適な ib の回（12-01 夜）を集計し、ib = nb/4 の回（12-01 昼）と比べる（②）。

集計は task-overhead-cause の a_analyze.py・l_aoba_perf.py と同じ：
  Time・GFlops は 3 回の中央値。perf の割合は回ごとに「区分の試料 ÷ 499 Hz ÷ (p × Time)」を出し、区分ごとに 3 回の中央値をとってから 5 区分に足す
  （確保と解放 ＝ blas_alloc＋shim、OpenMP ＝ omp_*、計算 ＝ blas_compute＋core_blas、その他 ＝ kernel＋libc＋plasma＋other_user、CPU 外 ＝ 100 − オンCPU）。
  obshim の pass の確保と解放の割合 ＝ (cyc_alloc＋cyc_free)/hz ÷ (p × Time) の 3 回の中央値（a_analyze.py の af_share_pct）
ib = nb/4 の回は自分で計算し直し、task-overhead-cause の l_aoba_perf.csv・b_percall.csv と同じ値になることを確かめる
出力：data/c_bestib.csv（回ごと・size × nb の表）、data/c_compare.csv（最適な ib ÷ ib = nb/4 の比べ）
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import *

GR = {"alloc": ["blas_alloc", "shim"], "omp": ["omp_task", "omp_other", "omp_wait"],
      "compute": ["blas_compute", "core_blas"], "other": ["kernel", "libc", "plasma", "other_user"], "offcpu": ["offcpu"]}

rows = []
for run, d in RUNS.items():
    runs = [r for r in read_runs(d) if r["exit"] == 0 and r["Time_sec"]]
    T = defaultdict(list)
    for r in runs:
        T[(r["kind"], r["size"], r["nb"])].append(r)
    for s, nb in sorted({(k[1], k[2]) for k in T}):
        rec = dict(run=run, size=s, nb=nb, ib=T[("stamp", s, nb)][0]["ib"], tasks=ntasks(s, nb))
        for k in ("stamp", "pass", "tls", "perf", "perftls"):
            rs = T[(k, s, nb)]
            assert len({r["ib"] for r in rs}) == 1
            rec[f"T_{k}_ms"] = median([r["Time_sec"] for r in rs]) * 1e3
            rec[f"n_{k}"] = len(rs)
        rec["GFlops_stamp"] = median([r["GFlops"] for r in T[("stamp", s, nb)]])
        rec["GFlops_tls"] = median([r["GFlops"] for r in T[("tls", s, nb)]])
        rec["speed_tls_over_stamp"] = rec["T_stamp_ms"] / rec["T_tls_ms"]           # tls の速さの比（stamp の Time ÷ tls の Time）
        # perf の 5 区分
        for kind in ("perf", "perftls"):
            shares = defaultdict(list)
            for r in T[(kind, s, nb)]:
                cat = list(csv.DictReader(open(d / "perf" / f"{r['tag']}_cat.csv")))
                freq = int(cat[0]["freq"])
                tot, on = P * r["Time_sec"], 0
                for c in cat:
                    sec = (int(c["main_in"]) + int(c["worker_in"])) / freq
                    shares[c["cat"]].append(100 * sec / tot)
                    on += sec
                shares["offcpu"].append(100 * (tot - on) / tot)
            med = {c: median(v) for c, v in shares.items()}
            for g, cs in GR.items():
                rec[f"{kind}_{g}_pct"] = sum(med.get(c, 0.0) for c in cs)
        # obshim の pass の確保と解放
        af, cpt, aus = [], [], []
        for r in T[("pass", s, nb)]:
            sh = read_shim(d / "shim" / f"{r['tag']}.jsonl", r["Time_sec"])
            if sh and sh["phase"]:
                ph = sh["phase"]
                af.append(100 * (ph["cyc_alloc"] + ph["cyc_free"]) / sh["hz"] / (P * r["Time_sec"]))
                cpt.append(ph["n_alloc"] / ntasks(s, nb))                       # 1タスクあたりの確保の回数
                aus.append(ph["cyc_alloc"] / ph["n_alloc"] / sh["hz"] * 1e6)     # 確保1回の時間 [µs]
        rec["obshim_pass_af_pct"] = median(af)
        rec["calls_per_task"], rec["alloc_us"] = median(cpt), median(aus)
        rows.append(rec)
wcsv(OUT / "c_bestib.csv", rows)

# ib = nb/4 の回を task-overhead-cause の表と照らす
L = {(r["kind"], int(r["size"]), int(r["nb"])): r for r in csv.DictReader(open(TOC / "data" / "l_aoba_perf.csv"))}
B = {(int(r["size"]), int(r["nb"])): r for r in csv.DictReader(open(TOC / "data" / "b_percall.csv")) if r["config"] == "aoba-b_s1_smt-off@perf1201"}
dmax = 0.0
for r in rows:
    if r["run"] != "nb4":
        continue
    for kind in ("perf", "perftls"):
        l = L[(kind, r["size"], r["nb"])]
        for g in GR:
            dmax = max(dmax, abs(float(l[f"{g}_pct"]) - r[f"{kind}_{g}_pct"]))
    dmax = max(dmax, abs(float(B[(r["size"], r["nb"])]["af_share_pct"]) - r["obshim_pass_af_pct"]))
print(f"ib = nb/4 の回：l_aoba_perf.csv・b_percall.csv との差の最大 {dmax:.2e} ポイント")

# 比べ
idx = {(r["run"], r["size"], r["nb"]): r for r in rows}
cmp_ = []
for (run, s, nb), b in sorted(idx.items(), key=lambda kv: (-kv[0][1], kv[0][2])):
    if run != "bestib":
        continue
    a = idx[("nb4", s, nb)]
    rec = dict(size=s, nb=nb, ib_nb4=a["ib"], ib_best=b["ib"], same_ib=a["ib"] == b["ib"])
    for k in ("stamp", "tls", "perf", "perftls"):
        rec[f"T_{k}_ratio"] = b[f"T_{k}_ms"] / a[f"T_{k}_ms"]
    for c in ("perf_alloc_pct", "perf_omp_pct", "perf_compute_pct", "perftls_omp_pct", "obshim_pass_af_pct"):
        rec[f"{c}_nb4"], rec[f"{c}_best"] = a[c], b[c]
    # 壁の相当 [ms]（割合 × Time。perf の実行の Time）
    rec["perf_alloc_ms_nb4"] = a["perf_alloc_pct"] / 100 * a["T_perf_ms"]
    rec["perf_alloc_ms_best"] = b["perf_alloc_pct"] / 100 * b["T_perf_ms"]
    rec["calls_per_task_nb4"], rec["calls_per_task_best"] = a["calls_per_task"], b["calls_per_task"]
    rec["alloc_us_nb4"], rec["alloc_us_best"] = a["alloc_us"], b["alloc_us"]
    rec["speed_tls_nb4"], rec["speed_tls_best"] = a["speed_tls_over_stamp"], b["speed_tls_over_stamp"]
    cmp_.append(rec)
wcsv(OUT / "c_compare.csv", cmp_)

print("\n## 最適な ib の回（3 回の中央値。perf の区分は p × Time に対する %）")
print("| size | nb | ib | stamp Time [ms] | GFlops | tls Time [ms] | 速さの比 stamp÷tls | perf：確保と解放 | OpenMP | 計算 | その他 | CPU 外 | perftls：確保と解放 | OpenMP | 計算 | obshim pass 確保と解放 |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for r in sorted((r for r in rows if r["run"] == "bestib"), key=lambda r: (-r["size"], r["nb"])):
    print(f"| {r['size']} | {r['nb']} | {r['ib']} | {r['T_stamp_ms']:.1f} | {r['GFlops_stamp']:.1f} | {r['T_tls_ms']:.1f} | {r['speed_tls_over_stamp']:.2f} | "
          f"{r['perf_alloc_pct']:.1f} | {r['perf_omp_pct']:.1f} | {r['perf_compute_pct']:.1f} | {r['perf_other_pct']:.1f} | {r['perf_offcpu_pct']:.1f} | "
          f"{r['perftls_alloc_pct']:.1f} | {r['perftls_omp_pct']:.1f} | {r['perftls_compute_pct']:.1f} | {r['obshim_pass_af_pct']:.1f} |")
print("\n## ib = nb/4 との比べ（比 ＝ 最適な ib ÷ ib = nb/4）")
print("| size | nb | ib（nb/4→最適） | Time の比 stamp | tls | 速さの比 stamp÷tls（nb/4→最適） | perf 確保と解放 %（nb/4→最適） | 壁の相当 [ms] | obshim pass 確保と解放 % | perf OpenMP % | perftls OpenMP % |")
print("|---|---|---|---|---|---|---|---|---|---|---|")
for c in cmp_:
    print(f"| {c['size']} | {c['nb']} | {c['ib_nb4']}→{c['ib_best']}{'（同じ）' if c['same_ib'] else ''} | {c['T_stamp_ratio']:.3f} | {c['T_tls_ratio']:.3f} | "
          f"{c['speed_tls_nb4']:.2f}→{c['speed_tls_best']:.2f} | {c['perf_alloc_pct_nb4']:.1f}→{c['perf_alloc_pct_best']:.1f} | "
          f"{c['perf_alloc_ms_nb4']:.1f}→{c['perf_alloc_ms_best']:.1f} | {c['obshim_pass_af_pct_nb4']:.1f}→{c['obshim_pass_af_pct_best']:.1f} | "
          f"{c['perf_omp_pct_nb4']:.1f}→{c['perf_omp_pct_best']:.1f} | {c['perftls_omp_pct_nb4']:.1f}→{c['perftls_omp_pct_best']:.1f} |")
same = [c["T_stamp_ratio"] for c in cmp_ if c["same_ib"]]
print("\n## 確保の回数と1回の時間（obshim の pass、3 回の中央値。nb/4→最適）")
print("| size | nb | 1タスクあたりの確保の回数 | 確保1回 [µs] |")
print("|---|---|---|---|")
for c in cmp_:
    print(f"| {c['size']} | {c['nb']} | {c['calls_per_task_nb4']:.2f}→{c['calls_per_task_best']:.2f} | {c['alloc_us_nb4']:.2f}→{c['alloc_us_best']:.2f} |")
print(f"\nib が同じ条件（{len(same)} 点）の stamp の Time の比：{', '.join(f'{v:.3f}' for v in same)}")
