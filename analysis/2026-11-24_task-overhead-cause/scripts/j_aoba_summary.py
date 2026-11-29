"""AOBA（aoba-b_s1_smt-off、11-25 の本体。ib = nb/4、perf なし）を、a_analyze.py の CSV から §5.1 用に1枚にまとめる。

入力：data/b_percall.csv、c_causal.csv、h_excess.csv（a_analyze.py の出力）。同じ形の EPYC 7543（epyc_s1_smt-off、ib = nb/4）も並べる
出力：data/j_aoba_summary.csv（機種・size・nb・p ごとに、1回あたりの alloc・free、借りた枠の番号の平均、1枠を読む時間、
      確保と解放の p × Time に対する割合、Time 前後、1タスクあたりの壁の時間（Time ÷ タスク数）前後、余分な時間の消えた割合、モデル/実測 前後）
      と、標準出力に Markdown の表
"""
import sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import *

CFGS = ("aoba-b_s1_smt-off", "epyc_s1_smt-off")
b = {(r["config"], r["size"], r["nb"], r["p"]): r for r in csv.DictReader(open(DATA / "b_percall.csv")) if r["config"] in CFGS}
c = {(r["config"], r["size"], r["nb"], r["p"]): r for r in csv.DictReader(open(DATA / "c_causal.csv")) if r["config"] in CFGS}
h = {(r["config"], r["size"], r["nb"], r["p"]): r for r in csv.DictReader(open(DATA / "h_excess.csv")) if r["config"] in CFGS}
F = lambda r, k: float(r[k]) if r and r.get(k) not in (None, "") else None

rows = []
for k in sorted(b, key=lambda k: (k[0], int(k[1]), int(k[2]), int(k[3]))):
    cfg, s, nb, p = k
    rb, rc, rh = b[k], c.get(k), h.get(k)
    N = ntasks(int(s), int(nb))
    rows.append(dict(config=cfg, size=int(s), nb=int(nb), p=int(p), tasks=N,
                     alloc_us=F(rb, "alloc_us"), free_us=F(rb, "free_us"), alloc_p99_us=F(rb, "alloc_p99_us"),
                     depth_mean=F(rb, "depth_mean"), per_slot_ns=F(rb, "alloc_us") / F(rb, "depth_mean") * 1e3,
                     af_share_pct=F(rb, "af_share_pct"), tls_alloc_us=F(rb, "tls_alloc_us"), tls_free_us=F(rb, "tls_free_us"),
                     T_stamp=F(rc, "T_stamp"), T_tls=F(rc, "T_tls"), dT_pct=F(rc, "dT_pct"),
                     wall_per_task_stamp_us=F(rc, "T_stamp") / N * 1e6 if rc else None,
                     wall_per_task_tls_us=F(rc, "T_tls") / N * 1e6 if rc else None,
                     excess_stamp_ms=F(rh, "excess_stamp_ms"), excess_tls_ms=F(rh, "excess_tls_ms"),
                     excess_removed_pct=F(rh, "excess_removed_pct"),
                     ratio_stamp_pct=100 * F(rh, "perf_ratio_stamp") if rh else None,
                     ratio_tls_pct=100 * F(rh, "perf_ratio_tls") if rh else None))

with open(DATA / "j_aoba_summary.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    for r in rows:
        w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})


def fm(v, nd):
    return "—" if v is None else f"{v:.{nd}f}"


for s in (4096, 2048, 1024):
    print(f"\n### size {s}")
    print("| 機種 | nb | p | alloc [µs] | free [µs] | 枠の番号 平均 | 1枠 [ns] | p×Time の % | Time 前→後 [ms]（%） | 壁/タスク 前→後 [µs] | 余分な時間 前→後 [ms] | 消えた割合 | モデル/実測 前→後 |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        if r["size"] != s:
            continue
        print(f"| {r['config'].split('_')[0]} | {r['nb']} | {r['p']} | {fm(r['alloc_us'], 3)} | {fm(r['free_us'], 3)} | {fm(r['depth_mean'], 1)} | "
              f"{fm(r['per_slot_ns'], 0)} | {fm(r['af_share_pct'], 1)} | {fm(r['T_stamp'] and r['T_stamp'] * 1e3, 1)}→{fm(r['T_tls'] and r['T_tls'] * 1e3, 1)}（{fm(r['dT_pct'] and -r['dT_pct'], 1)}%） | "
              f"{fm(r['wall_per_task_stamp_us'], 2)}→{fm(r['wall_per_task_tls_us'], 2)} | {fm(r['excess_stamp_ms'], 1)}→{fm(r['excess_tls_ms'], 1)} | "
              f"{fm(r['excess_removed_pct'], 0)}% | {fm(r['ratio_stamp_pct'], 1)}→{fm(r['ratio_tls_pct'], 1)}% |")
