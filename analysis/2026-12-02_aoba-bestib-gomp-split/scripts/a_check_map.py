"""a：libgomp の試料をファイル上のアドレスに直せるか、12-01 の2つの回が同じ libgomp かを確かめる。

各 perf script（round 1 だけが残っている。perf・perftls × 15 条件 × 2 つの回 ＝ 60 本）について：
  1. 名前の付いた試料（GOMP_task+0x.. など）から読み込み位置を出す（nm -D のアドレスを引く）
  2. 名前の付いた試料が無い本は、ページ境界の候補のうち「試料の ip が逆アセンブルの命令の位置に乗る割合」が最大のものを使う
  3. どちらの本も、試料の ip が新しい回の逆アセンブル（libgomp_objdump.txt.gz）の命令の位置に乗る割合を出す
     （別の libgomp なら命令の位置に乗らない試料が多く出る）
出力：data/a_map_check.csv（本ごとの読み込み位置、出し方、命令の位置に乗る割合、dso のパス）
      data/a_functions.csv（2つの回・perf と perftls ごとに、関数ごとの試料数。上位）
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import *

nm = load_nm()
nm_by_name = {n: a for a, _, n in nm}
ins, _ = load_objdump()
table, grp_of = function_table()
HOT = [0x1d74d, 0x1e02a, 0x1d742, 0x1de62]     # 全体で多い位置（下の「乗る割合」で決める候補の種）

rows, fn_rows = [], []
fn_cnt = defaultdict(Counter)
for run, d in RUNS.items():
    for g in sorted((d / "perf").glob("*_r1.script.gz")):
        kind, size, nb = re.match(r"(perf|perftls)_p64_s(\d+)_nb(\d+)_r1", g.name).groups()
        bases, ips, dsos, w = read_libgomp_samples(g, nm_by_name)
        tot = sum(ips.values())

        def on_ins(b):
            return sum(c for ip, c in ips.items() if (ip - b) in ins) / max(tot, 1)
        named = [b for b in bases if b % 0x1000 == 0]
        if len(bases) == 1 and named:
            base, how = named[0], "名前の付いた試料"
        else:
            cands = {ip - h for ip, _ in ips.most_common(20) for h in HOT if (ip - h) % 0x1000 == 0}
            base = max(cands, key=on_ins) if cands else None
            how = "命令の位置に乗る割合が最大" + ("（名前の付いた試料と食い違い）" if bases and base not in bases else "")
        frac = on_ins(base) if base is not None else None
        rows.append(dict(run=run, kind=kind, size=int(size), nb=int(nb), base=hex(base) if base else None, how=how,
                         n_named_bases=len(bases), libgomp_samples_in=tot, on_instruction_frac=frac,
                         dso=";".join(dsos)))
        for ip, c in ips.items():
            n, grp, src = lookup(table, grp_of, ip - base)
            fn_cnt[(run, kind)][(n or "（割り当てなし）", grp, src or "")] += c

wcsv(OUT / "a_map_check.csv", rows)
for (run, kind), cnt in fn_cnt.items():
    tot = sum(cnt.values())
    for (n, grp, src), c in cnt.most_common(15):
        fn_rows.append(dict(run=run, kind=kind, function=n, group=grp, source=src, samples=c, pct_of_libgomp=100 * c / tot))
wcsv(OUT / "a_functions.csv", fn_rows)

print("| 回 | 本数 | 読み込み位置の出し方（名前／乗る割合） | 命令の位置に乗る割合（最小） | dso |")
print("|---|---|---|---|---|")
for run in RUNS:
    rs = [r for r in rows if r["run"] == run]
    print(f"| {run} | {len(rs)} | {sum(r['how'] == '名前の付いた試料' for r in rs)}／{sum(r['how'] != '名前の付いた試料' for r in rs)} | "
          f"{min(r['on_instruction_frac'] for r in rs):.4f} | {sorted(set(r['dso'] for r in rs))} |")
print()
for r in fn_rows:
    print(r["run"], r["kind"], r["function"], r["group"], r["source"], r["samples"], f"{r['pct_of_libgomp']:.1f}")
