"""d. 同時に動くタスクの本数 c(t) で計時区間を区切り、「多いところ」と「少ないところ（QR の始まり・終わり）」で、
カーネルごとの1回の時間と perftrace の perf の内訳を比べる。

c(t)：計時区間の中で、depth 0 のタスク（入れ子の dtsmqr は数えない）が動いている本数（analyze_trace.Conc）。
区切り方（既定。--hi・--lo で変える）：
  hi       ：c ≥ HI（既定 28 ＝ p·7/8。analyze_trace.py の既定と同じ）
  lo_start ：c ≤ LO（既定 8 ＝ p/4）で、最初のタスクの開始から「初めて c ≥ HI になる時刻」まで
  lo_end   ：c ≤ LO で、「最後に c ≥ HI だった時刻」から最後のタスクの終了まで
  （c ≤ LO でも、その間（QR の途中の落ち込み）にあるものは lo_mid として別にし、比べない。
    最初のタスクの前・最後のタスクの後の c = 0 の時間は idle_pre・idle_post として別にする。
    ここは記録した4カーネルの外の処理（行列の形の変換など。推定）で、QR の始まり・終わりには入れない）
  1度も c ≥ HI にならない実行では hi が無く、lo_start・lo_end も決まらないので比べない（表に n = 0 と出る）
タスクの区分：そのタスクが動いていた間の c の時間平均（自分を含む）と、タスクの中点の位置で決める（上と同じ規則）
perf の試料の区分：試料の時刻の c(t) と位置で決める。試料のスレッドがそのときタスクの中にいたかも見る
集計：3回をまとめて（タスク・試料を足し合わせて）から、カーネルの1回の時間はそろったタイル（m = n = nb、k は 0 か nb）の中央値、
      perf は5区分（common.GROUPS。trshim の試料は「その他」）。分母：区分の時間の合計 × p（全体）、
      または区分の中のタスクの時間の合計（タスクの中だけ）。CPU 外 ＝ 分母 − 試料の秒（全体のときだけ）
出力：data/d_conc_hist.csv（kind × size × nb：c ごとの時間の割合、3回の平均）
      data/d_kern_class.csv（kind × size × nb × kernel × class：n、中央値 [us]、平均 [us]）
      data/d_perf_class.csv（size × nb × class × scope(all/in_task)：5区分の %、区分の時間 [ms]）
      data/d_profile.csv（kind × size × nb × round 1：区間を 200 に分けた c の平均。図用）
引数：--hi N --lo N --suffix _xx（しきい値を変えたときの出力名の接尾辞）
"""
import argparse
import bisect
import gzip
import os
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import *
from analyze_trace import SMP, Conc, categorize  # noqa: E402  （CAMP は common で sys.path に入っている）

ap = argparse.ArgumentParser()
ap.add_argument("--hi", type=int, default=28)
ap.add_argument("--lo", type=int, default=8)
ap.add_argument("--suffix", default="")
ap.add_argument("--sizes", default="1024,2048,4096")
a = ap.parse_args()
HI, LO, SFX = a.hi, a.lo, a.suffix
CLASSES = ["hi", "lo_start", "lo_end", "lo_mid", "mid"]


def cat5(sym, dso):
    if os.path.basename(dso).startswith("trshim"):
        return "other"
    return cat2group(categorize(sym, dso))


def segments(conc, ts, te):
    """hi の最初の開始・最後の終了（ns）。無ければ None"""
    first = last = None
    for i, (t, c) in enumerate(zip(conc.T, conc.C)):
        if c >= HI:
            if first is None:
                first = t
            last = conc.T[i + 1] if i + 1 < len(conc.T) else te
    return first, last


def klass(c, t, first, last, ts, te):
    if t < ts:
        return "idle_pre"
    if t >= te:
        return "idle_post"
    if c >= HI:
        return "hi"
    if c <= LO:
        if first is None:
            return "lo_nohi"
        if t < first:
            return "lo_start"
        if t > last:
            return "lo_end"
        return "lo_mid"
    return "mid"


rows = read_runs()
sizes = [int(x) for x in a.sizes.split(",")]
hist_rows, kern_rows, perf_rows, prof_rows = [], [], [], []
for kind in ("trace", "tracetls", "perftrace"):
    for s in sizes:
        for nb in NBS:
            durs = defaultdict(list)            # (kernel, class) -> [us]
            hist = defaultdict(float)
            pk = defaultdict(float)             # (class, scope, group) -> 秒
            cls_time = defaultdict(float)       # class -> ns（区間の中の時間）
            task_time = defaultdict(float)      # class -> ns（タスクの時間。試料の区分と同じ c(t) で分ける）
            nrun = 0
            for r in [r for r in rows if r["kind"] == kind and r["size"] == s and r["nb"] == nb]:
                nrun += 1
                meta, recs = trace_load(str(D / "trace" / r["tag"]))
                w0, w1 = meta["stamps"][0]["mono_ns"], meta["stamps"][1]["mono_ns"]
                tasks = [t for t in recs if t[9] == 0 and w0 <= t[0] <= w1]
                conc = Conc([(t[0], t[1]) for t in tasks])
                ts, te = min(t[0] for t in tasks), max(t[1] for t in tasks)
                first, last = segments(conc, ts, te)
                for c, v in conc.hist(w0, w1).items():
                    hist[c] += v / (w1 - w0)
                # 区分ごとの時間（区間の中）と、区分ごとのタスクの時間（c(t) × dt を足す）
                bounds = [w0] + [t for t in conc.T if w0 < t < w1] + [w1]
                for x0, x1 in zip(bounds[:-1], bounds[1:]):
                    c = conc.at(x0)
                    cl = klass(c, x0, first, last, ts, te)
                    cls_time[cl] += x1 - x0
                    task_time[cl] += c * (x1 - x0)
                if r["round"] == 1:
                    L = w1 - w0
                    prof_rows += [dict(kind=kind, size=s, nb=nb, i=i, c=conc.mean(w0 + L * i / 200, w0 + L * (i + 1) / 200))
                                  for i in range(200)]
                for t in tasks:
                    if t[2] == nb and t[3] == nb and t[4] in (0, nb):
                        mid = (t[0] + t[1]) // 2
                        cl = klass(conc.mean(t[0], t[1]), mid, first, last, ts, te)
                        durs[(KERNELS[t[8] - 1], cl)].append((t[1] - t[0]) * 1e-3)
                if kind != "perftrace":
                    continue
                tid2thr = {x["tid"]: x["thr"] for x in meta["threads"]}
                per = defaultdict(list)
                for t in tasks:
                    per[t[6]].append((t[0], t[1], t[8]))
                starts = {}
                for k in per:
                    per[k].sort()
                    starts[k] = [x[0] for x in per[k]]
                freq = int(r["freq"])
                with gzip.open(D / "perf" / (r["tag"] + ".script.gz"), "rt", errors="replace") as f:
                    for line in f:
                        m = SMP.match(line)
                        if not m:
                            continue
                        t = round(float(m.group(3)) * 1e9)
                        if not (w0 <= t <= w1):
                            continue
                        g = cat5(m.group(5).strip().partition("+")[0], m.group(6))
                        cl = klass(conc.at(t), t, first, last, ts, te)
                        thr = tid2thr.get(int(m.group(2)))
                        intask = False
                        if thr is not None and thr in per:
                            i = bisect.bisect_right(starts[thr], t) - 1
                            intask = i >= 0 and per[thr][i][1] >= t
                        pk[(cl, "all", g)] += 1 / freq
                        pk[(cl, "all", "n")] += 1
                        if intask:
                            pk[(cl, "in_task", g)] += 1 / freq
                            pk[(cl, "in_task", "n")] += 1
            hist_rows += [dict(kind=kind, size=s, nb=nb, conc=c, frac=v / nrun) for c, v in sorted(hist.items())]
            for k in KERNELS:
                for cl in CLASSES + ["lo_nohi"]:
                    v = durs.get((k, cl), [])
                    kern_rows.append(dict(kind=kind, size=s, nb=nb, kernel=k, cls=cl, n=len(v),
                                          median_us=st.median(v) if v else None, mean_us=st.fmean(v) if v else None))
            for cl in CLASSES + ["lo_nohi", "idle_pre", "idle_post"]:
                rec0 = dict(kind=kind, size=s, nb=nb, cls=cl, cls_ms=cls_time[cl] * 1e-6 / nrun,
                            cls_frac=cls_time[cl] / sum(cls_time.values()), mean_conc=task_time[cl] / cls_time[cl] if cls_time[cl] else None)
                if kind != "perftrace":
                    perf_rows.append(dict(rec0, scope="time"))
                    continue
                for scope in ("all", "in_task"):
                    den = (P * cls_time[cl] if scope == "all" else task_time[cl]) * 1e-9
                    rec = dict(rec0, scope=scope, denom_core_s=den, n_samples=int(pk.get((cl, scope, "n"), 0)))
                    on = 0
                    for g in GORDER[:-1]:
                        v = pk.get((cl, scope, g), 0.0)
                        rec[g + "_pct"] = 100 * v / den if den else None
                        on += v
                    rec["offcpu_pct"] = (100 * (den - on) / den if den else None) if scope == "all" else None
                    perf_rows.append(rec)
            print(f"[d] {kind} {s} {nb} done", flush=True)
wcsv(f"d_conc_hist{SFX}.csv", hist_rows)
wcsv(f"d_kern_class{SFX}.csv", kern_rows)
wcsv(f"d_perf_class{SFX}.csv", perf_rows)
if not SFX:
    wcsv("d_profile.csv", prof_rows)
