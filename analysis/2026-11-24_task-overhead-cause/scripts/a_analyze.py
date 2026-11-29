"""1_run.sh の結果（data/*_tau-cause_*）をまとめる。表は標準出力（Markdown）と data/ の CSV（接頭辞 a_〜f_）。

  a_runs.csv     種類ごとの Time（round の中央値・最小・最大）
  b_percall.csv  pass：alloc／free の1回あたりの時間、1タスクあたりの回数、作業領域の番号（探す深さ）、呼び出し元
  c_causal.csv   stamp（変える前）と tls（変えた後）の差 ΔT、タスク1個あたり Δτ、pass から見込んだ量との比
  d_tau.csv      「c0 ＋ τ·タスク数」の τ（nb 32 と 192 の2点、および5点の最小二乗）を stamp と tls で
  e_perf.csv     perf の内訳（p × Time に対する割合）を perf と perftls で
  f_strace.csv   計時区間の中のシステムコール・ページフォルトの回数（1タスクあたり）
"""
import sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import *

OUTS = defaultdict(list)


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


a_rows, b_rows, c_rows, d_rows, e_rows, f_rows = [], [], [], [], [], []
# 同じ機種（config）のディレクトリ（本体・strace・小さい size）はまとめて扱う。各行に自分のディレクトリを持たせる
by_cfg = defaultdict(list)
for cfg, dd in result_dirs():
    for r in read_runs(dd):
        if r["exit"] == 0 and r["Time_sec"]:
            r["dir"] = dd
            by_cfg[cfg].append(r)
for cfg, runs in by_cfg.items():
    T = defaultdict(list)
    for r in runs:
        T[(r["kind"], r["threads"], r["size"], r["nb"])].append(r)
    conds = sorted({(p, s, nb) for _, p, s, nb in T})
    # a: Time
    for (k, p, s, nb), rs in sorted(T.items()):
        ts = [r["Time_sec"] for r in rs]
        a_rows.append(dict(config=cfg, kind=k, p=p, size=s, nb=nb, n=len(ts), T_med=median(ts), T_min=min(ts), T_max=max(ts)))
    Tm = {key: median([r["Time_sec"] for r in rs]) for key, rs in T.items()}

    # b: pass（と tls の1回あたり）
    for p, s, nb in conds:
        N = ntasks(s, nb)
        rec = dict(config=cfg, p=p, size=s, nb=nb, tasks=N)
        for kind in ("pass", "tls"):
            vals = defaultdict(list)
            calls = defaultdict(list)
            for r in T.get((kind, p, s, nb), []):
                sh = read_shim(r["dir"] / "shim" / f"{r['tag']}.jsonl", r["Time_sec"])
                if not sh or not sh["phase"]:
                    continue
                ph, hz = sh["phase"], sh["hz"]
                na, nf = ph["n_alloc"], ph["n_free"]
                vals["calls_per_task"].append(na / N)
                vals["alloc_us"].append(ph["cyc_alloc"] / na / hz * 1e6)
                vals["free_us"].append(ph["cyc_free"] / max(nf, 1) / hz * 1e6)
                vals["alloc_p50_us"].append(hist_quantile(ph["hist_alloc_log2cyc"], 0.5) / hz * 1e6)
                vals["alloc_p99_us"].append(hist_quantile(ph["hist_alloc_log2cyc"], 0.99) / hz * 1e6)
                core = (ph["cyc_alloc"] + ph["cyc_free"]) / hz
                vals["af_core_us_per_task"].append(core / N * 1e6)
                vals["af_wall_us_per_task"].append(core / p / N * 1e6)      # 壁の時間の相当
                vals["af_share_pct"].append(100 * core / (p * r["Time_sec"]))
                vals["thr_imbalance"].append(ph["n_alloc_thr_max"] / max(ph["n_alloc_thr_min"], 1))
                if "hist_depth" in ph:
                    h = ph["hist_depth"]
                    used = [i for i, v in enumerate(h) if v]
                    vals["depth_mean"].append(sum(i * v for i, v in enumerate(h)) / max(sum(h), 1))
                    vals["depth_first"].append(used[0] if used else None)
                    vals["depth_last"].append(used[-1] if used else None)
                tot = sum(c["n"] for c in sh["callers"]) or 1
                for c in sh["callers"]:
                    calls[c["sym"]].append(c["n"] / tot)
            if not vals:
                continue
            pre = "" if kind == "pass" else "tls_"
            for k, v in vals.items():
                if kind == "tls" and k.startswith("depth"):
                    continue
                rec[pre + k] = median(v)
            if kind == "pass":
                rec["callers"] = "; ".join(f"{k} {100 * median(v):.0f}%" for k, v in sorted(calls.items(), key=lambda kv: -median(kv[1]))[:5])
        if "calls_per_task" not in rec:
            continue
        rec["T_pass_over_stamp"] = (Tm.get(("pass", p, s, nb)) or 0) / Tm[("stamp", p, s, nb)] if Tm.get(("stamp", p, s, nb)) else None
        b_rows.append(rec)

    # c: 因果
    bidx = {(r["p"], r["size"], r["nb"]): r for r in b_rows if r["config"] == cfg}
    for p, s, nb in conds:
        t0, t1 = Tm.get(("stamp", p, s, nb)), Tm.get(("tls", p, s, nb))
        if not (t0 and t1):
            continue
        N = ntasks(s, nb)
        exp = bidx.get((p, s, nb), {}).get("af_wall_us_per_task")
        tls_cost = bidx.get((p, s, nb), {}).get("tls_af_wall_us_per_task")
        dtau = (t0 - t1) / N * 1e6
        flt = {}
        for kind in ("stamp", "tls"):
            v = []
            for r in T.get((kind, p, s, nb), []):
                sh = read_shim(r["dir"] / "shim" / f"{r['tag']}.jsonl", r["Time_sec"])
                if sh:
                    v.append(sh["minflt"])
            flt[kind] = median(v)
        c_rows.append(dict(config=cfg, p=p, size=s, nb=nb, tasks=N, T_stamp=t0, T_tls=t1, dT_ms=(t0 - t1) * 1e3,
                           dT_pct=100 * (t0 - t1) / t0, dtau_us=dtau, expected_us=exp,
                           expected_minus_tls_us=(exp - tls_cost) if exp is not None and tls_cost is not None else None,
                           dtau_over_expected=(dtau / (exp - (tls_cost or 0))) if exp else None,
                           minflt_stamp_per_task=flt["stamp"] / N if flt["stamp"] is not None else None,
                           minflt_tls_per_task=flt["tls"] / N if flt["tls"] is not None else None))

    # d: τ の当てはめ（stamp と tls）
    for p, s in sorted({(p, s) for p, s, _ in conds}):
        rec = dict(config=cfg, p=p, size=s)
        for kind in ("stamp", "tls"):
            pts = [(ntasks(s, nb), Tm[(kind, p, s, nb)]) for _, _, nb in [c for c in conds if c[0] == p and c[1] == s]
                   if (kind, p, s, nb) in Tm]
            nbs = {ntasks(s, nb): nb for _, _, nb in conds}
            if len(pts) < 2:
                continue
            pts.sort()
            hi, lo = pts[-1], pts[0]       # タスクが最多（nb 最小）と最少（nb 最大）
            rec[f"{kind}_tau2_us"] = (hi[1] - lo[1]) / (hi[0] - lo[0]) * 1e6
            rec[f"{kind}_tau2_nbs"] = f"{nbs[hi[0]]}-{nbs[lo[0]]}"
            if len(pts) >= 3:
                xs, ys = [x for x, _ in pts], [y for _, y in pts]
                mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
                b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
                c0 = my - b * mx
                rec[f"{kind}_tauLS_us"] = b * 1e6
                rec[f"{kind}_c0LS_ms"] = c0 * 1e3
                rec[f"{kind}_LS_maxrelres_pct"] = max(abs(y - (c0 + b * x)) / y for x, y in pts) * 100
        d_rows.append(rec)

    # e: perf
    for kind in ("perf", "perftls"):
        for p, s, nb in conds:
            shares = defaultdict(list)
            offs = defaultdict(list)
            for r in T.get((kind, p, s, nb), []):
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
                ofc = list(csv.DictReader(open(str(base) + "_off.csv")))
                tot_o = sum(int(o["samples"]) for o in ofc) or 1
                for o in ofc[:6]:
                    offs[f"{o['sym'].replace('blas_memory_', '')}+{o['off']}"].append(100 * int(o["samples"]) / tot_o)
            if not shares:
                continue
            rec = dict(config=cfg, kind=kind, p=p, size=s, nb=nb, T_med=median([r["Time_sec"] for r in T.get((kind, p, s, nb), [])]))
            rec.update({k: median(v) for k, v in sorted(shares.items())})
            rec["alloc_offsets"] = "; ".join(f"{k} {median(v):.0f}%" for k, v in sorted(offs.items(), key=lambda kv: -median(kv[1]))[:5])
            e_rows.append(rec)

    # f: strace
    for kind in ("strace", "stracetls"):
        for p, s, nb in conds:
            for r in T.get((kind, p, s, nb), []):
                fcsv = r["dir"] / "strace" / f"{r['tag']}.csv"
                if not fcsv.exists():
                    continue
                N = ntasks(s, nb)
                rec = dict(config=cfg, kind=kind, p=p, size=s, nb=nb, round=r["round"])
                for row in csv.DictReader(open(fcsv)):
                    rec[row["syscall"] + "_per_task"] = int(row["in_window"]) / N
                sh = read_shim(r["dir"] / "shim" / f"{r['tag']}.jsonl", r["Time_sec"])
                if sh:
                    rec["minflt_per_task"] = sh["minflt"] / N
                f_rows.append(rec)

# h: 余分な時間 ＝ 実測 − 当てはめなしのモデル（11-18 の extra-time-vs-tasks と同じ定義M）
#    t_model = W / (p·A·E_カーネル·E_並列)、E_カーネル = nb/(nb+β)、E_並列 = 1/(1+x²)、x = √7.5·√p·nb/size
#    A・β は 2026-10-27_gen4-kernel-term/data/eta_eff.csv の同じ config の値。W は plasmatest の GFlops × Time
ETA = ROOT.parent / "2026-10-27_gen4-kernel-term" / "data" / "eta_eff.csv"
AB = {}
for r in csv.DictReader(open(ETA)):
    AB.setdefault(r["config"], (float(r["A_k"]), float(r["beta_k"])))
h_rows = []
for cfg, runs in by_cfg.items():
    if cfg.split("@")[0] not in AB:
        continue
    A, beta = AB[cfg.split("@")[0]]
    T = defaultdict(list)
    for r in runs:
        if r["kind"] in ("stamp", "tls") and r["GFlops"]:
            T[(r["threads"], r["size"], r["nb"])].append(r)
    for (p, s_, nb) in sorted({k for k in T}):
        rs = T[(p, s_, nb)]
        W = median([r["GFlops"] * r["Time_sec"] * 1e9 for r in rs])
        x = math.sqrt(7.5) * math.sqrt(p) * nb / s_
        tm = W / (p * A * 1e9 * nb / (nb + beta) / (1 + x * x))
        t0 = median([r["Time_sec"] for r in rs if r["kind"] == "stamp"])
        t1 = median([r["Time_sec"] for r in rs if r["kind"] == "tls"])
        if t0 is None or t1 is None:
            continue
        h_rows.append(dict(config=cfg, p=p, size=s_, nb=nb, A=A, beta=beta, t_model=tm, T_stamp=t0, T_tls=t1,
                           excess_stamp_ms=(t0 - tm) * 1e3, excess_tls_ms=(t1 - tm) * 1e3,
                           excess_removed_pct=100 * (t0 - t1) / (t0 - tm) if t0 > tm else None,
                           perf_ratio_stamp=tm / t0, perf_ratio_tls=tm / t1))
wcsv("h_excess.csv", h_rows)
print("\n## h. 余分な時間（実測 − 当てはめなしのモデル）を、差し替えの前と後で")
print("| 機種 | size | p | nb | モデル [ms] | 余分な時間 前→後 [ms] | 消えた割合 | 性能比（モデル/実測） 前→後 |")
print("|---|---|---|---|---|---|---|---|")
for r in sorted(h_rows, key=lambda r: (r["config"], r["size"], r["p"], r["nb"])):
    print(f"| {r['config']} | {r['size']} | {r['p']} | {r['nb']} | {r['t_model'] * 1e3:.1f} | {r['excess_stamp_ms']:.1f}→{r['excess_tls_ms']:.1f} | "
          f"{fmt(r['excess_removed_pct'], 0)}% | {100 * r['perf_ratio_stamp']:.1f}%→{100 * r['perf_ratio_tls']:.1f}% |")

# i: ib を振った実行（IB_SWEEP=1）から best-of-ib（ベンチマークと同じ定義：各 nb で GFlops が最大の ib）を、差し替えの前と後で
i_rows = []
for cfg, dd in result_dirs(sweep=True):
    if cfg not in AB:
        continue
    A, beta = AB[cfg]
    G = defaultdict(list)
    for r in read_runs(dd, sweep=True):
        if r["exit"] == 0 and r["Time_sec"] and r["GFlops"] and r["kind"] in ("stamp", "tls"):
            G[(r["kind"], r["threads"], r["size"], r["nb"], r["ib"])].append(r)
    for (p, s_, nb) in sorted({(k[1], k[2], k[3]) for k in G}):
        rec = dict(config=cfg, p=p, size=s_, nb=nb)
        for kind in ("stamp", "tls"):
            cand = []
            for (k, p2, s2, nb2, ib), rs in G.items():
                if (k, p2, s2, nb2) == (kind, p, s_, nb):
                    cand.append((median([r["GFlops"] for r in rs]), ib, median([r["Time_sec"] for r in rs]),
                                 median([r["GFlops"] * r["Time_sec"] * 1e9 for r in rs])))
            if not cand:
                continue
            gbest, ibbest, tbest, W = max(cand)
            g4 = next((g for g, ib, _, _ in cand if ib == nb // 4), None)
            x = math.sqrt(7.5) * math.sqrt(p) * nb / s_
            tm = W / (p * A * 1e9 * nb / (nb + beta) / (1 + x * x))
            pre = "" if kind == "stamp" else "tls_"
            rec.update({pre + "best_ib": ibbest, pre + "G_best": gbest, pre + "G_nb4": g4, pre + "T_best": tbest,
                        pre + "excess_ms": (tbest - tm) * 1e3, pre + "model_over_obs": tm / tbest, "t_model": tm})
        if "best_ib" in rec and "tls_best_ib" in rec:
            rec["excess_removed_pct"] = 100 * (rec["excess_ms"] - rec["tls_excess_ms"]) / rec["excess_ms"] if rec["excess_ms"] > 0 else None
        i_rows.append(rec)
wcsv("i_bestib.csv", i_rows)
if i_rows:
    print("\n## i. best-of-ib（ベンチマークと同じ：各 nb で GFlops 最大の ib。Time・GFlops は round の中央値）で、差し替えの前と後")
    print("| 機種 | size | p | nb | 最適 ib 前→後 | GFlops（最適 ib）前→後 | ib=nb/4 との比 前 | 余分な時間 前→後 [ms] | 消えた割合 | モデル/実測 前→後 |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for r in sorted(i_rows, key=lambda r: (r["config"], r["size"], r["p"], r["nb"])):
        print(f"| {r['config']} | {r['size']} | {r['p']} | {r['nb']} | {r.get('best_ib')}→{r.get('tls_best_ib')} | "
              f"{fmt(r.get('G_best'), 1)}→{fmt(r.get('tls_G_best'), 1)} | {fmt(r['G_best'] / r['G_nb4'] if r.get('G_nb4') else None, 2)} | "
              f"{fmt(r.get('excess_ms'), 1)}→{fmt(r.get('tls_excess_ms'), 1)} | {fmt(r.get('excess_removed_pct'), 0)}% | "
              f"{fmt(100 * r['model_over_obs'] if 'model_over_obs' in r else None, 1)}%→{fmt(100 * r['tls_model_over_obs'] if 'tls_model_over_obs' in r else None, 1)}% |")

for name, rows in (("a_runs.csv", a_rows), ("b_percall.csv", b_rows), ("c_causal.csv", c_rows),
                   ("d_tau.csv", d_rows), ("e_perf.csv", e_rows), ("f_strace.csv", f_rows)):
    wcsv(name, rows)

print("## b. alloc／free の1回あたり（pass、round の中央値）")
print("| 機種 | p | nb | 回数/タスク | alloc [µs] | free [µs] | alloc p99 [µs] | 1タスクの壁の相当 [µs] | p×Time の % | 作業領域の番号 平均（最初〜最後） | tls の alloc+free 壁の相当 [µs] | pass/stamp |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|")
for r in sorted(b_rows, key=lambda r: (r["config"], r["size"], r["nb"], r["p"])):
    print(f"| {r['config']} | {r['p']} | {r['nb']}{'' if r['size'] == 4096 else ' (' + str(r['size']) + ')'} | {fmt(r.get('calls_per_task'), 1)} | {fmt(r.get('alloc_us'), 3)} | "
          f"{fmt(r.get('free_us'), 3)} | {fmt(r.get('alloc_p99_us'), 2)} | {fmt(r.get('af_wall_us_per_task'), 2)} | {fmt(r.get('af_share_pct'), 1)} | "
          f"{fmt(r.get('depth_mean'), 1)}（{r.get('depth_first')}〜{r.get('depth_last')}） | {fmt(r.get('tls_af_wall_us_per_task'), 3)} | {fmt(r.get('T_pass_over_stamp'), 3)} |")
print("\n呼び出し元（pass）:")
for r in b_rows:
    if r.get("callers"):
        print(f"  {r['config']} p{r['p']} nb{r['nb']}: {r['callers']}")
print("\n## c. 因果（stamp＝変える前、tls＝変えた後。Time は round の中央値）")
print("| 機種 | p | nb | タスク数 | T 前 [s] | T 後 [s] | ΔT [ms]（%） | Δτ [µs/タスク] | 見込み [µs] | Δτ/見込み | ページフォルト/タスク 前→後 |")
print("|---|---|---|---|---|---|---|---|---|---|---|")
for r in sorted(c_rows, key=lambda r: (r["config"], r["size"], r["nb"], r["p"])):
    print(f"| {r['config']} | {r['p']} | {r['nb']}{'' if r['size'] == 4096 else ' (' + str(r['size']) + ')'} | {r['tasks']} | {r['T_stamp']:.4f} | {r['T_tls']:.4f} | "
          f"{r['dT_ms']:.1f}（{r['dT_pct']:.1f}%） | {r['dtau_us']:.2f} | {fmt(r['expected_minus_tls_us'])} | {fmt(r['dtau_over_expected'])} | "
          f"{fmt(r['minflt_stamp_per_task'], 3)}→{fmt(r['minflt_tls_per_task'], 3)} |")
print("\n## d. τ（c0 ＋ τ·タスク数）を変える前と後で")
print("| 機種 | p | size | τ 2点 前→後 [µs] | τ 最小二乗 前→後 [µs] | c0 最小二乗 前→後 [ms] | 残差の最大 前／後 [%] |")
print("|---|---|---|---|---|---|---|")
for r in d_rows:
    print(f"| {r['config']} | {r['p']} | {r['size']} | {fmt(r.get('stamp_tau2_us'))}→{fmt(r.get('tls_tau2_us'))}（nb {r.get('stamp_tau2_nbs')}） | "
          f"{fmt(r.get('stamp_tauLS_us'))}→{fmt(r.get('tls_tauLS_us'))} | {fmt(r.get('stamp_c0LS_ms'), 1)}→{fmt(r.get('tls_c0LS_ms'), 1)} | "
          f"{fmt(r.get('stamp_LS_maxrelres_pct'), 1)}／{fmt(r.get('tls_LS_maxrelres_pct'), 1)} |")
if e_rows:
    cats = ["blas_compute", "core_blas", "blas_alloc", "shim", "omp_task", "omp_other", "omp_wait", "kernel", "libc", "plasma", "other_user", "offcpu"]
    print("\n## e. perf の内訳（p × Time に対する %、round の中央値）")
    print("| 機種 | 種類 | size | p | nb | " + " | ".join(cats) + " | alloc の命令の位置 |")
    print("|" + "---|" * (len(cats) + 6))
    for r in sorted(e_rows, key=lambda r: (r["config"], r["kind"], r["size"], r["nb"], r["p"])):
        print(f"| {r['config']} | {r['kind']} | {r['size']} | {r['p']} | {r['nb']} | " + " | ".join(fmt(r.get(c), 1) for c in cats) + f" | {r['alloc_offsets']} |")
    # g: 前後のコア時間の差（壁の相当 ＝ コア秒 / p、ms）。区分をまとめる
    groups = {"計算": ["blas_compute", "core_blas"], "確保と解放": ["blas_alloc", "shim"],
              "OpenMP（タスク）": ["omp_task"], "OpenMP（その他）": ["omp_other"], "OpenMP（待ち）": ["omp_wait"],
              "カーネル等": ["kernel"], "CPU 外": ["offcpu"], "その他": ["libc", "plasma", "other_user"]}
    eidx = {(r["config"], r["kind"], r["size"], r["p"], r["nb"]): r for r in e_rows}
    g_rows = []
    for (cfg_, kind, s_, p_, nb_), r0 in sorted(eidx.items()):
        if kind != "perf" or (cfg_, "perftls", s_, p_, nb_) not in eidx:
            continue
        r1 = eidx[(cfg_, "perftls", s_, p_, nb_)]
        rec = dict(config=cfg_, size=s_, p=p_, nb=nb_, T_perf=r0["T_med"], T_perftls=r1["T_med"])
        for g, cs in groups.items():
            w0 = sum(r0.get(c) or 0 for c in cs) / 100 * r0["T_med"] * 1e3     # 壁の相当 [ms]（割合 × Time）
            w1 = sum(r1.get(c) or 0 for c in cs) / 100 * r1["T_med"] * 1e3
            rec[g + "_前_ms"], rec[g + "_後_ms"], rec[g + "_差_ms"] = w0, w1, w1 - w0
        g_rows.append(rec)
    wcsv("g_shift.csv", g_rows)
    print("\n## g. 差し替えの前後で、時間がどの区分から減り、どこへ移ったか（壁の相当 [ms] ＝ 割合 × Time。後 − 前）")
    print("| 機種 | size | p | nb | Time 前→後 [ms] | " + " | ".join(groups) + " |")
    print("|" + "---|" * (len(groups) + 5))
    for r in g_rows:
        print(f"| {r['config']} | {r['size']} | {r['p']} | {r['nb']} | {r['T_perf'] * 1e3:.1f}→{r['T_perftls'] * 1e3:.1f} | "
              + " | ".join(f"{r[g + '_差_ms']:+.1f}" for g in groups) + " |")
if f_rows:
    print("\n## f. 計時区間の中のシステムコール（1タスクあたり）")
    keys = ["mmap", "munmap", "madvise", "mprotect", "brk", "futex", "sched_yield", "clone", "clone3"]
    print("| 機種 | 種類 | p | nb | " + " | ".join(keys) + " | minflt |")
    print("|" + "---|" * (len(keys) + 5))
    for r in f_rows:
        print(f"| {r['config']} | {r['kind']} | {r['p']} | {r['nb']} | " + " | ".join(fmt(r.get(k + '_per_task'), 3) for k in keys) + f" | {fmt(r.get('minflt_per_task'), 3)} |")
