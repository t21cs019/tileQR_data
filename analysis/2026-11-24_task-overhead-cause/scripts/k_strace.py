"""strace（strace・stracetls）の計時区間の中のシステムコールの回数を、EPYC 7543 と AOBA で並べる（§5.1.5）。11-29 に追加。

入力：data/*_tau-cause_*/strace/<tag>.csv（reduce_strace.py の出力。計時区間の前・中・後の回数と区間の長さ）と
      shim/<tag>.jsonl（区間の中の minflt・majflt。common.read_shim で stamp の差が Time に最も近い組を選ぶ）
出力：data/k_strace.csv（機種・種類・p・nb ごとに、区間の中の回数と1タスクあたり、区間の長さ、ページフォルト、
      strace 下の Time と区間の長さのずれ）と、標準出力に Markdown の表
注意：strace は -T を付けていない（1_run.sh）ので、システムコールの時間は取れていない。strace 下の Time は strace の負担を含むので比べない
"""
import sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import *

KEYS = ["futex", "sched_yield", "mmap", "munmap", "mprotect", "madvise", "brk", "clone", "clone3"]
rows = []
for cfg, d in result_dirs():
    for r in read_runs(d):
        if r["kind"] not in ("strace", "stracetls") or r["exit"] != 0:
            continue
        f = d / "strace" / f"{r['tag']}.csv"
        if not f.exists():
            continue
        N = ntasks(r["size"], r["nb"])
        rec = dict(config=cfg, host=next((l.split(":", 1)[1].strip() for l in open(d / "meta.txt") if l.startswith("host:")), ""),
                   kind=r["kind"], p=r["threads"], size=r["size"], nb=r["nb"], tasks=N, T_strace=r["Time_sec"])
        win = None
        for row in csv.DictReader(open(f)):
            rec[row["syscall"]] = int(row["in_window"])
            win = float(row["window_len_sec"])
        rec["window_sec"] = win
        rec["window_vs_T"] = win / r["Time_sec"] - 1 if win else None
        sh = read_shim(d / "shim" / f"{r['tag']}.jsonl", r["Time_sec"])
        rec["minflt"] = sh["minflt"] if sh else None
        rec["majflt"] = sh["majflt"] if sh else None
        for k in KEYS + ["minflt"]:
            rec[k] = rec.get(k, 0) if k != "minflt" else rec[k]
            rec[k + "_per_task"] = rec[k] / N if rec[k] is not None else None
        rows.append(rec)

rows.sort(key=lambda r: (r["config"], r["p"], r["nb"], r["kind"]))
with open(DATA / "k_strace.csv", "w", newline="") as fo:
    w = csv.DictWriter(fo, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
    w.writeheader()
    for r in rows:
        w.writerow({k: (round(v, 6) if isinstance(v, float) else v) for k, v in r.items()})

print("| 機種 | p | nb | 種類 | タスク数 | futex | sched_yield | mmap | munmap | mprotect | brk | clone(3) | minflt | futex/タスク | minflt/タスク | 区間 [s] |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for r in rows:
    print(f"| {r['config'].split('_')[0]} | {r['p']} | {r['nb']} | {r['kind']} | {r['tasks']} | {r['futex']} | {r['sched_yield']} | {r['mmap']} | {r['munmap']} | "
          f"{r['mprotect']} | {r['brk']} | {r['clone'] + r['clone3']} | {r['minflt']} | {r['futex_per_task']:.3f} | {r['minflt_per_task']:.3f} | {r['window_sec']:.3f} |")
print("\nmajflt:", sorted({r["majflt"] for r in rows}), " 区間と Time のずれの最大:", max(abs(r["window_vs_T"]) for r in rows))
