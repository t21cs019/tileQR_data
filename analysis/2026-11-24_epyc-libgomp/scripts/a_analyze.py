"""1_run.sh の結果（data/*_libgomp-ab_*）を、ランタイム（iomp・gomp）ごとに並べる。表は標準出力（Markdown）と data/ の CSV。

  a_time.csv     Time（stamp の round の中央値・最小・最大）、gomp/iomp の比、1タスクあたりの壁の時間
  b_percall.csv  pass：alloc／free の1回あたりの時間・1タスクあたりの回数・p × Time に対する割合（共有の表の取り合いの大きさ）
  c_tau.csv      「c0 ＋ τ·タスク数」の τ（nb 32 と 192 の2点、5点の最小二乗）
  d_excess.csv   余分な時間 ＝ 実測 − 当てはめなしのモデル（前の作業の h と同じ定義）
  e_perf.csv     perf の内訳（p × Time に対する割合）と、もう片方のランタイムの試料（使われているのが1つだけか）
  f_gomp.csv     libgomp の中の内訳（ロック待ち・タスク待ちのバリア・バリア・その他）。scripts/libgomp_regions_epyc.json が要る
  g_perfg.csv    perf --call-graph：ロック待ちに入った試料の呼び出し元
  h_cross.csv    libgomp の1タスクあたりの壁の時間を p = 32（今回）と p = 192（不老・弐、前の作業）で並べる
"""
import sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import *


def wcsv(name, rows):
    if not rows:
        return
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(DATA / name, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 5) if isinstance(v, float) else v) for k, v in r.items()})


def fmt(v, nd=2):
    return "—" if v is None else (f"{v:.{nd}f}" if isinstance(v, float) else str(v))


runs = [r for d in result_dirs() for r in read_runs(d) if r["exit"] == 0 and r["Time_sec"]]
if not runs:
    raise SystemExit(f"[a_analyze] {DATA} に *_libgomp-ab_* が無い")
fails = [r for d in result_dirs() for r in read_runs(d) if r["exit"] != 0 or not r["Time_sec"]]
T = defaultdict(list)
for r in runs:
    T[(r["kind"], r["rt"], r["threads"], r["size"], r["nb"])].append(r)
RTS = [x for x in ("iomp", "gomp") if any(k[1] == x for k in T)]
conds = sorted({(p, s, nb) for _, _, p, s, nb in T})
IB = {(r["size"], r["nb"]): r["ib"] for r in runs}
Tm = {k: median([r["Time_sec"] for r in rs]) for k, rs in T.items()}
A, beta = model_AB()
print(f"# libgomp の比較（{', '.join(d.name for d in result_dirs())}）")
print(f"実行 {len(runs)} 回成功、失敗 {len(fails)} 回。他のユーザーの CPU 使用率（各実行の前）の最大 {max(int(r['other_cpu_before']) for r in runs)}%")

# a: Time
a_rows = []
for p, s, nb in conds:
    N = ntasks(s, nb)
    rec = dict(p=p, size=s, nb=nb, ib=IB[(s, nb)], tasks=N)
    for rt in RTS:
        ts = [r["Time_sec"] for r in T.get(("stamp", rt, p, s, nb), [])]
        if not ts:
            continue
        rec.update({f"{rt}_T_med": median(ts), f"{rt}_T_min": min(ts), f"{rt}_T_max": max(ts), f"{rt}_n": len(ts),
                    f"{rt}_wall_us_per_task": median(ts) / N * 1e6})
    if rec.get("iomp_T_med") and rec.get("gomp_T_med"):
        rec["gomp_over_iomp"] = rec["gomp_T_med"] / rec["iomp_T_med"]
    a_rows.append(rec)
wcsv("a_time.csv", a_rows)
print("\n## a. Time（stamp、round の中央値 [最小〜最大]）")
print("| p | size | nb | ib | タスク数 | libiomp5 [ms] | libgomp [ms] | libgomp/libiomp5 | 壁の時間/タスク iomp→gomp [µs] |")
print("|---|---|---|---|---|---|---|---|---|")
for r in a_rows:
    cell = lambda rt: (f"{r[rt + '_T_med'] * 1e3:.1f} [{r[rt + '_T_min'] * 1e3:.1f}〜{r[rt + '_T_max'] * 1e3:.1f}]" if r.get(rt + "_T_med") else "—")
    print(f"| {r['p']} | {r['size']} | {r['nb']} | {r['ib']} | {r['tasks']} | {cell('iomp')} | {cell('gomp')} | {fmt(r.get('gomp_over_iomp'))} | "
          f"{fmt(r.get('iomp_wall_us_per_task'))}→{fmt(r.get('gomp_wall_us_per_task'))} |")

# b: pass（共有の表の取り合いの大きさ）
b_rows = []
for p, s, nb in conds:
    N = ntasks(s, nb)
    for rt in RTS:
        vals = defaultdict(list)
        for r in T.get(("pass", rt, p, s, nb), []):
            sh = read_shim(r["dir"] / "shim" / f"{r['tag']}.jsonl", r["Time_sec"])
            if not sh or not sh["phase"]:
                continue
            ph, hz = sh["phase"], sh["hz"]
            na, nf = ph["n_alloc"], ph["n_free"]
            if not na:
                continue
            core = (ph["cyc_alloc"] + ph["cyc_free"]) / hz
            vals["calls_per_task"].append(na / N)
            vals["alloc_us"].append(ph["cyc_alloc"] / na / hz * 1e6)
            vals["free_us"].append(ph["cyc_free"] / max(nf, 1) / hz * 1e6)
            vals["alloc_p99_us"].append(hist_quantile(ph["hist_alloc_log2cyc"], 0.99) / hz * 1e6)
            vals["af_wall_us_per_task"].append(core / p / N * 1e6)
            vals["af_share_pct"].append(100 * core / (p * r["Time_sec"]))
            vals["threads_seen"].append(sh["meta"]["threads_seen"])
            if "hist_depth" in ph:
                h = ph["hist_depth"]
                vals["depth_mean"].append(sum(i * v for i, v in enumerate(h)) / max(sum(h), 1))
        if vals:
            b_rows.append(dict(rt=rt, p=p, size=s, nb=nb, **{k: median(v) for k, v in vals.items()}))
wcsv("b_percall.csv", b_rows)
print("\n## b. OpenBLAS の共有の表（pass、round の中央値）")
print("| size | nb | ランタイム | 回数/タスク | alloc [µs] | free [µs] | alloc p99 [µs] | 借りた枠の番号 | p × Time に対する % | alloc を呼んだスレッド |")
print("|---|---|---|---|---|---|---|---|---|---|")
for r in sorted(b_rows, key=lambda r: (r["p"], r["size"], r["nb"], r["rt"])):
    print(f"| {r['size']} | {r['nb']} | {RT_NAME[r['rt']]} | {fmt(r['calls_per_task'], 1)} | {fmt(r['alloc_us'], 3)} | {fmt(r['free_us'], 3)} | "
          f"{fmt(r['alloc_p99_us'])} | {fmt(r.get('depth_mean'), 1)} | {fmt(r['af_share_pct'], 1)} | {fmt(r['threads_seen'], 0)} |")

# c: τ
c_rows = []
for p, s in sorted({(p, s) for p, s, _ in conds}):
    for rt in RTS:
        pts = sorted((ntasks(s, nb), Tm[("stamp", rt, p, s, nb)]) for p2, s2, nb in conds if (p2, s2) == (p, s) and ("stamp", rt, p, s, nb) in Tm)
        if len(pts) < 2:
            continue
        rec = dict(rt=rt, p=p, size=s, n_points=len(pts))
        hi, lo = pts[-1], pts[0]
        rec["tau2_us"] = (hi[1] - lo[1]) / (hi[0] - lo[0]) * 1e6
        if len(pts) >= 3:
            xs, ys = [x for x, _ in pts], [y for _, y in pts]
            mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
            b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
            c0 = my - b * mx
            rec.update(tauLS_us=b * 1e6, c0LS_ms=c0 * 1e3, LS_maxrelres_pct=max(abs(y - (c0 + b * x)) / y for x, y in pts) * 100)
        c_rows.append(rec)
wcsv("c_tau.csv", c_rows)
print("\n## c. τ（c0 ＋ τ·タスク数。stamp の中央値）")
print("| size | p | ランタイム | τ 2点（nb 最小・最大）[µs] | τ 最小二乗 [µs] | c0 [ms] | 直線からのずれの最大 |")
print("|---|---|---|---|---|---|---|")
for r in c_rows:
    print(f"| {r['size']} | {r['p']} | {RT_NAME[r['rt']]} | {fmt(r['tau2_us'])} | {fmt(r.get('tauLS_us'))} | {fmt(r.get('c0LS_ms'), 1)} | {fmt(r.get('LS_maxrelres_pct'), 0)}% |")

# d: 余分な時間
d_rows = []
for p, s, nb in conds:
    for rt in RTS:
        rs = [r for r in T.get(("stamp", rt, p, s, nb), []) if r["GFlops"]]
        if not rs:
            continue
        W = median([r["GFlops"] * r["Time_sec"] * 1e9 for r in rs])
        tm = t_model(W, p, s, nb, A, beta)
        t0 = median([r["Time_sec"] for r in rs])
        N = ntasks(s, nb)
        d_rows.append(dict(rt=rt, p=p, size=s, nb=nb, A=A, beta=beta, t_model=tm, T=t0, excess_ms=(t0 - tm) * 1e3,
                           excess_us_per_task=(t0 - tm) / N * 1e6, model_over_obs=tm / t0))
wcsv("d_excess.csv", d_rows)
print(f"\n## d. 余分な時間（実測 − 当てはめなしのモデル。A = {A}、β = {beta}、E_並列 は理論値）")
print("| size | nb | モデル [ms] | 余分な時間 iomp→gomp [ms] | 1タスクあたり iomp→gomp [µs] | モデル/実測 iomp→gomp |")
print("|---|---|---|---|---|---|")
di = {(r["rt"], r["p"], r["size"], r["nb"]): r for r in d_rows}
for p, s, nb in conds:
    a_, b_ = di.get(("iomp", p, s, nb)), di.get(("gomp", p, s, nb))
    g = lambda r, k, m=1, nd=1: fmt(r[k] * m, nd) if r else "—"
    print(f"| {s} | {nb} | {g(a_ or b_, 't_model', 1e3)} | {g(a_, 'excess_ms')}→{g(b_, 'excess_ms')} | {g(a_, 'excess_us_per_task', 1, 2)}→{g(b_, 'excess_us_per_task', 1, 2)} | "
          f"{g(a_, 'model_over_obs', 100)}%→{g(b_, 'model_over_obs', 100)}% |")

# e: perf の内訳
CATS = ["blas_compute", "core_blas", "blas_alloc", "omp_task", "omp_other", "omp_wait", "omp_fwd", "kernel", "libc", "plasma", "shim", "other_user", "offcpu"]
e_rows = []
for p, s, nb in conds:
    for rt in RTS:
        shares, rtsh, perr = defaultdict(list), defaultdict(list), []
        for r in T.get(("perf", rt, p, s, nb), []):
            base = r["dir"] / "perf" / r["tag"]
            if not Path(str(base) + "_cat.csv").exists():
                continue
            cat = list(csv.DictReader(open(str(base) + "_cat.csv")))
            freq = int(cat[0]["freq"]) if cat else 1
            tot = p * r["Time_sec"]
            on = 0
            for c in cat:
                sec = (int(c["main_in"]) + int(c["worker_in"])) / freq
                shares[c["cat"]].append(100 * sec / tot)
                on += sec
            shares["offcpu"].append(100 * (tot - on) / tot)
            if Path(str(base) + "_rt.csv").exists():
                for c in csv.DictReader(open(str(base) + "_rt.csv")):
                    key = "iomp" if c["dso"].startswith("libiomp5") else ("gomp" if c["dso"].startswith("libgomp") else "fwd")
                    rtsh[key].append(100 * (int(c["main_in"]) + int(c["worker_in"])) / freq / tot)
            w = json.load(open(str(base) + "_window.json"))
            if w.get("rel_err") is not None:
                perr.append(abs(w["rel_err"]))
        if not shares:
            continue
        rec = dict(rt=rt, p=p, size=s, nb=nb, n=len(shares["offcpu"]), T_perf_med=median([r["Time_sec"] for r in T[("perf", rt, p, s, nb)]]),
                   T_stamp_med=Tm.get(("stamp", rt, p, s, nb)), window_err_max_pct=100 * max(perr) if perr else None)
        rec.update({c: median(shares[c]) if c in shares else 0.0 for c in CATS})
        for k in ("iomp", "gomp", "fwd"):
            rec[f"rt_{k}_pct"] = median(rtsh[k]) if rtsh.get(k) else 0.0
        e_rows.append(rec)
wcsv("e_perf.csv", e_rows)
print("\n## e. perf の内訳（p × Time に対する %、round の中央値）")
print("| size | nb | ランタイム | 計算（OpenBLAS＋core_blas） | 共有の表（alloc/free） | OpenMP（計） | カーネル等 | CPU 外 | ほか | libiomp5 の試料 | libgomp の試料 | perf/stamp |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|")
for r in sorted(e_rows, key=lambda r: (r["p"], r["size"], r["nb"], r["rt"])):
    omp = r["omp_task"] + r["omp_other"] + r["omp_wait"] + r["omp_fwd"]
    other = r["libc"] + r["plasma"] + r["shim"] + r["other_user"]
    ratio = r["T_perf_med"] / r["T_stamp_med"] if r["T_stamp_med"] else None
    print(f"| {r['size']} | {r['nb']} | {RT_NAME[r['rt']]} | {r['blas_compute'] + r['core_blas']:.1f} | {r['blas_alloc']:.1f} | {omp:.1f} | {r['kernel']:.1f} | "
          f"{r['offcpu']:.1f} | {other:.1f} | {r['rt_iomp_pct']:.2f} | {r['rt_gomp_pct']:.2f} | {fmt(ratio)} |")
print("（「libiomp5 の試料」「libgomp の試料」は、区間の中でそのライブラリにいた試料の p × Time に対する %。もう片方が 0 なら、使われているランタイムは1つ）")

# f: libgomp の中の内訳
REG = load_regions()
f_rows = []
hot = defaultdict(int)
for p, s, nb in conds:
    cnt = defaultdict(int)
    nrun = 0
    for r in T.get(("perf", "gomp", p, s, nb), []):
        fo = r["dir"] / "perf" / f"{r['tag']}_gompoff.csv"
        if not fo.exists():
            continue
        nrun += 1
        for row in csv.DictReader(open(fo)):
            v = int(row["vaddr"], 16) if row["vaddr"] != "-1" else -1
            k = int(row["samples"])
            if REG:
                cnt[region_of(v, REG) if v >= 0 else "unmapped"] += k
            if s == max(x[1] for x in conds) and nb <= 64 and v >= 0:
                hot[v & ~0x3f] += k
    if REG and cnt:
        tot = sum(cnt.values())
        rec = dict(p=p, size=s, nb=nb, runs=nrun, libgomp_samples=tot, **{k: 100 * v / tot for k, v in sorted(cnt.items())})
        er = next((r for r in e_rows if (r["rt"], r["p"], r["size"], r["nb"]) == ("gomp", p, s, nb)), None)
        if er:   # p × Time に対する % に直す（libgomp の試料の割合 × 区分の割合）。共有の表の割合と同じ物差し
            for k in list(cnt):
                rec["pt_" + k] = er["rt_gomp_pct"] * rec[k] / 100
            rec["pt_blas_alloc"] = er["blas_alloc"]
        f_rows.append(rec)
wcsv("f_gomp.csv", f_rows)
if REG:
    names = [n for n, _, _ in REG] + ["other", "unmapped"]
    print("\n## f. libgomp の中の内訳（libgomp の試料に対する %、round を合計）")
    print("| size | nb | 試料 | " + " | ".join(names) + " |")
    print("|---|---|---|" + "---|" * len(names))
    for r in f_rows:
        print(f"| {r['size']} | {r['nb']} | {r['libgomp_samples']} | " + " | ".join(fmt(r.get(n, 0.0), 1) for n in names) + " |")
    print("\n## f'. libgomp の条件で、p × Time に対する %：ロック待ち・バリアの待ち（タスク待ち＋タスクを取りに行く処理）と共有の表")
    print("| size | nb | ロック待ち（mutex_spin） | タスク待ちのバリア（team_barrier） | タスクを取りに行く（handle_tasks） | GOMP_task | バリア（barrier） | 共有の表（alloc/free） |")
    print("|---|---|---|---|---|---|---|---|")
    for r in f_rows:
        g = lambda k: fmt(r.get("pt_" + k, 0.0), 1)
        print(f"| {r['size']} | {r['nb']} | {g('mutex_spin')} | {g('team_barrier')} | {g('handle_tasks')} | {g('GOMP_task')} | {g('barrier')} | {g('blas_alloc')} |")
elif hot:
    print("\n## f. libgomp の区分（scripts/libgomp_regions_epyc.json）がまだ無い。試料の多いアドレス（64 バイトごと、最大 size・nb ≤ 64）:")
    tot = sum(hot.values())
    for v, k in sorted(hot.items(), key=lambda kv: -kv[1])[:15]:
        print(f"  {v:#x}  {100 * k / tot:.1f}%")

# g: perf --call-graph
g_rows = []
for r in runs:
    if r["kind"] != "perfg":
        continue
    fc = r["dir"] / "perf" / f"{r['tag']}_chains.csv"
    if not fc.exists():
        continue
    caller = defaultdict(int)
    leafreg = defaultdict(int)
    for row in csv.DictReader(open(fc)):
        k = int(row["samples"])
        frames = [row[f"f{i}"] for i in range(6) if row.get(f"f{i}")]

        def nm(fr):
            if fr.startswith("libgomp") and REG:
                return "libgomp:" + region_of(int(fr.split(":")[1], 16), REG)
            return fr
        names_ = [nm(f) for f in frames]
        leafreg[names_[0]] += k
        # 葉と同じ区分の枠を飛ばし、最初に違う枠を呼び出し元とする
        c = next((n for n in names_[1:] if n != names_[0]), "(なし)")
        caller[(names_[0], c)] += k
    tot = sum(leafreg.values()) or 1
    for (lf, c), k in sorted(caller.items(), key=lambda kv: -kv[1])[:20]:
        g_rows.append(dict(rt=r["rt"], p=r["threads"], size=r["size"], nb=r["nb"], leaf=lf, caller=c, pct_of_libgomp_leaf=100 * k / tot))
wcsv("g_perfg.csv", g_rows)
if g_rows:
    print("\n## g. perf --call-graph：libgomp が葉の試料の、葉の区分と呼び出し元（上位）")
    print("| size | nb | 葉 | 呼び出し元 | libgomp が葉の試料に対する % |")
    print("|---|---|---|---|---|")
    for r in g_rows:
        print(f"| {r['size']} | {r['nb']} | {r['leaf']} | {r['caller']} | {r['pct_of_libgomp_leaf']:.1f} |")

# h: 機種をまたいだ libgomp の1タスクあたりの壁の時間
h_rows = []
for r in a_rows:
    if r.get("gomp_T_med"):
        h_rows.append(dict(machine="EPYC 7543", p=r["p"], runtime="libgomp", size=r["size"], nb=r["nb"], tasks=r["tasks"],
                           T=r["gomp_T_med"], wall_us_per_task=r["gomp_wall_us_per_task"]))
    if r.get("iomp_T_med"):
        h_rows.append(dict(machine="EPYC 7543", p=r["p"], runtime="libiomp5", size=r["size"], nb=r["nb"], tasks=r["tasks"],
                           T=r["iomp_T_med"], wall_us_per_task=r["iomp_wall_us_per_task"]))
if (PREV / "a_runs.csv").exists():
    for r in csv.DictReader(open(PREV / "a_runs.csv")):
        if r["config"].startswith(("flow2", "aoba")) and r["kind"] == "stamp":
            s, nb = int(r["size"]), int(r["nb"])
            N = ntasks(s, nb)
            h_rows.append(dict(machine="不老・弐 EPYC 9965" if r["config"].startswith("flow2") else "AOBA EPYC 7702", p=int(r["p"]),
                               runtime="libgomp", size=s, nb=nb, tasks=N, T=float(r["T_med"]), wall_us_per_task=float(r["T_med"]) / N * 1e6))
wcsv("h_cross.csv", h_rows)
print("\n## h. 1タスクあたりの壁の時間（Time / タスク数。不老・弐・AOBA は前の作業の a_runs.csv の stamp）")
print("| 機種 | p | ランタイム | size | nb | タスク数 | Time [ms] | 壁の時間/タスク [µs] |")
print("|---|---|---|---|---|---|---|---|")
for r in sorted(h_rows, key=lambda r: (r["size"], r["nb"], r["p"], r["runtime"])):
    if r["size"] in (1024, 2048, 4096):
        print(f"| {r['machine']} | {r['p']} | {r['runtime']} | {r['size']} | {r['nb']} | {r['tasks']} | {r['T'] * 1e3:.1f} | {r['wall_us_per_task']:.2f} |")
