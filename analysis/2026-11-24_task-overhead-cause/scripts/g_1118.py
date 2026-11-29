"""11-18 の EPYC 7543 の perf（round 1 の perf script の生の出力）から、計測なしで分かることを出す。

1. blas_memory_alloc／free の試料が、どの命令（ページ内の位置 = アドレスの下位 12 ビット）に集まるか
   （perf script に symoff が無いので、関数の先頭からの位置は分からない。ページ内の位置は実行ごとに変わらない）
2. 1タスクあたりの alloc+free のコア時間（試料数 / freq / タスク数）。区間は 11-18 の b_r1_fixed（M1T）を使う
   → 1回あたりの時間の推定は、1タスクあたりの呼び出しの回数（pass で数える）で割る。ここでは回数を仮定しない
出力：data/g_1118_offsets.csv、data/g_1118_af_per_task.csv
"""
import sys, gzip
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import *

SMP = re.compile(r"^\s*(.+?)\s+(?:\d+/)?(\d+)\s+(\d+\.\d+):\s+([0-9a-fA-F]+)\s+(.*?)\s+\((.*)\)\s*$")
fixed = D1118.parent / "b_r1_fixed"
off_rows, pt_rows = [], []
for g in sorted((D1118 / "perf").glob("perf_p*_s*_nb*_r1.script.gz")):
    tag = g.name[: -len(".script.gz")]
    p, size, nb = map(int, re.match(r"perf_p(\d+)_s(\d+)_nb(\d+)_r1", tag).groups())
    if size == 512:
        continue
    w = json.load(open(fixed / f"{tag}_window.json"))
    ws, we = w["used_range"]
    freq = int(next(csv.DictReader(open(fixed / f"{tag}_cat.csv")))["freq"])
    cnt = __import__("collections").Counter()
    n_in = 0
    with gzip.open(g, "rt", errors="replace") as f:
        for line in f:
            m = SMP.match(line)
            if not m:
                continue
            t = float(m.group(3))
            if not (ws <= t <= we):
                continue
            n_in += 1
            sym = m.group(5).strip()
            if sym in ("blas_memory_alloc", "blas_memory_free"):
                cnt[(sym, int(m.group(4), 16) & 0xFFF)] += 1
    N = ntasks(size, nb)
    na = sum(v for (s, _), v in cnt.items() if s == "blas_memory_alloc")
    nf = sum(v for (s, _), v in cnt.items() if s == "blas_memory_free")
    pt_rows.append(dict(p=p, size=size, nb=nb, tasks=N, window_s=we - ws, freq=freq, samples_in=n_in,
                        alloc_samples=na, free_samples=nf,
                        alloc_core_us_per_task=na / freq / N * 1e6, free_core_us_per_task=nf / freq / N * 1e6,
                        af_wall_us_per_task=(na + nf) / freq / N / p * 1e6,
                        free_over_alloc=nf / na if na else None))
    for sym in ("blas_memory_alloc", "blas_memory_free"):
        tot = sum(v for (s, _), v in cnt.items() if s == sym) or 1
        for (s, o), v in sorted(cnt.items(), key=lambda kv: -kv[1]):
            if s == sym and v / tot >= 0.01:
                off_rows.append(dict(p=p, size=size, nb=nb, sym=sym, page_off=f"0x{o:03x}", samples=v, pct=100 * v / tot))

for name, rows in (("g_1118_offsets.csv", off_rows), ("g_1118_af_per_task.csv", pt_rows)):
    with open(DATA / name, "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        wr.writeheader()
        for r in rows:
            wr.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})

print("| p | size | nb | タスク数 | alloc コア µs/タスク | free コア µs/タスク | free/alloc | 壁の相当 µs/タスク |")
print("|---|---|---|---|---|---|---|---|")
for r in sorted(pt_rows, key=lambda r: (r["size"], r["nb"], r["p"])):
    print(f"| {r['p']} | {r['size']} | {r['nb']} | {r['tasks']} | {r['alloc_core_us_per_task']:.2f} | {r['free_core_us_per_task']:.2f} | "
          f"{r['free_over_alloc']:.2f} | {r['af_wall_us_per_task']:.3f} |")
print("\n命令の位置（ページ内）ごとの割合 [%]（1% 以上）")
for key in sorted({(r["p"], r["size"], r["nb"]) for r in off_rows}, key=lambda k: (k[1], k[2], k[0])):
    rs = [r for r in off_rows if (r["p"], r["size"], r["nb"]) == key]
    print(f" p={key[0]} size={key[1]} nb={key[2]}: " + "; ".join(f"{r['sym'][12:]}@{r['page_off']} {r['pct']:.0f}%" for r in rs))
