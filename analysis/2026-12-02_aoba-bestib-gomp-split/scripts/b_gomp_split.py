"""b：libgomp の中の試料を関数ごとに分け、p × Time に対する割合で出す（①）。

入力：2つの回（ib = nb/4 と 最適な ib）の perf script（round 1 だけ。perf・perftls × 15 条件）、
      同じ本の *_cat.csv（reduce_perf.py の区分。libgomp の合計＝omp_task＋omp_other＋omp_wait と照らす）、runs.csv の Time（round 1）
読み込み位置は a_check_map.py と同じ出し方（名前の付いた試料、無ければ命令の位置に乗る割合が最大のページ境界）。
割合 ＝ 試料数 ÷ 499 Hz ÷ (p × Time)。Time は perf を付けた実行の round 1 の値（区間の長さと 0.2% 以内で一致）
出力：data/b_gomp_split.csv（回 × 種類 × size × nb：区分ごとの % と、libgomp の中の構成比 %）
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import *

nm = load_nm()
nm_by_name = {n: a for a, _, n in nm}
ins, _ = load_objdump()
table, grp_of = function_table()
HOT = [0x1d74d, 0x1e02a, 0x1d742, 0x1de62]
G = [g for g, _ in GROUPS]

rows = []
for run, d in RUNS.items():
    T = {(r["kind"], r["size"], r["nb"]): r for r in read_runs(d) if r["round"] == 1}
    for g in sorted((d / "perf").glob("*_r1.script.gz")):
        kind, size, nb = re.match(r"(perf|perftls)_p64_s(\d+)_nb(\d+)_r1", g.name).groups()
        size, nb = int(size), int(nb)
        bases, ips, _, w = read_libgomp_samples(g, nm_by_name)
        if len(bases) == 1:
            base = next(iter(bases))
        else:
            cands = {ip - h for ip, _ in ips.most_common(20) for h in HOT if (ip - h) % 0x1000 == 0}
            base = max(cands, key=lambda b: sum(c for ip, c in ips.items() if (ip - b) in ins))
        cnt = Counter()
        for ip, c in ips.items():
            cnt[lookup(table, grp_of, ip - base)[1]] += c
        freq = w["freq"]
        r = T[(kind, size, nb)]
        denom = P * r["Time_sec"]
        cat = {c["cat"]: int(c["main_in"]) + int(c["worker_in"]) for c in csv.DictReader(open(str(g).replace(".script.gz", "_cat.csv")))}
        omp_cat = sum(v for k, v in cat.items() if k.startswith("omp_"))
        tot = sum(cnt.values())
        rec = dict(run=run, kind=kind, size=size, nb=nb, ib=r["ib"], T_ms=r["Time_sec"] * 1e3, freq=freq,
                   libgomp_samples=tot, cat_omp_samples=omp_cat, libgomp_pct=100 * tot / freq / denom)
        rec.update({f"{k}_pct": 100 * cnt[k] / freq / denom for k in G})
        rec.update({f"{k}_of_gomp": 100 * cnt[k] / max(tot, 1) for k in G})
        # 3つの区分（完了条件の形）：ロック／バリア（タスク待ちのバリア＋バリア）／その他
        rec["wait_lock_pct"] = rec["lock_pct"]
        rec["wait_barrier_pct"] = rec["team_barrier_pct"] + rec["barrier_pct"]
        rec["rest_pct"] = rec["tasks_pct"] + rec["gomp_task_pct"] + rec["other_named_pct"] + rec["unassigned_pct"]
        rows.append(rec)
rows.sort(key=lambda r: (r["run"] != "nb4", r["kind"], -r["size"], r["nb"]))
wcsv(OUT / "b_gomp_split.csv", rows)

bad = [r for r in rows if r["libgomp_samples"] != r["cat_omp_samples"]]
print(f"libgomp の試料数と _cat.csv の omp_* の合計が合わない本：{len(bad)}（全 {len(rows)} 本）")
for run in RUNS:
    print(f"\n## {LABEL[run]}：p × Time に対する %（round 1）")
    print("| 種類 | size | nb | ib | Time [ms] | libgomp 計 | ロックの待ち | タスクを待つバリア | バリア | タスクの管理 | GOMP_task | その他（名前あり） | 割り当てなし | 構成比：ロック／バリア計／その他 |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        if r["run"] != run:
            continue
        b = r["team_barrier_of_gomp"] + r["barrier_of_gomp"]
        print(f"| {r['kind']} | {r['size']} | {r['nb']} | {r['ib']} | {r['T_ms']:.1f} | {r['libgomp_pct']:.1f} | **{r['lock_pct']:.1f}** | {r['team_barrier_pct']:.1f} | "
              f"{r['barrier_pct']:.1f} | {r['tasks_pct']:.1f} | {r['gomp_task_pct']:.2f} | {r['other_named_pct']:.2f} | {r['unassigned_pct']:.2f} | "
              f"{r['lock_of_gomp']:.0f}／{b:.0f}／{100 - r['lock_of_gomp'] - b:.0f} |")
un = [r["unassigned_of_gomp"] for r in rows]
print(f"\n割り当てなしの libgomp の中の割合：最小 {min(un):.2f}%、最大 {max(un):.2f}%、中央値 {median(un):.2f}%")
