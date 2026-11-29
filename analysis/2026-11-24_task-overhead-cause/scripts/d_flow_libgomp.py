"""不老・弐の perf（round 1 の perf script）で、libgomp の試料を関数ごとに分ける。
不老・弐の libgomp（libgomp-11.5.0-14.el9）はシンボルが削られているので、ログインノードで取った機械語（~/Download/flow/libgomp_flow.dis）と、
名前の分かる GOMP_task の試料（GOMP_task+off）から読み込み位置を出し、ファイル上のアドレスに直して区分けする。
区分（機械語を GCC 11 の libgomp の config/linux/mutex.c・bar.c・wait.h と照らして判定）：
  mutex_spin   0x1f520〜0x1f5df  gomp_mutex_lock_slow（ロックが空くのを回って待つ。lock cmpxchg・xchg -1・futex）
  team_barrier 0x1fe10〜0x1ff7f  gomp_team_barrier_wait_end（タスクを待つバリア。BAR_TASK_PENDING ならタスクを取りに行く）
  barrier      0x1fc70〜0x1fd8f  gomp_barrier_wait_end（バリアで回って待つ）
  other        それ以外の libgomp
GOMP_task のファイル上のアドレスは 0x18be0（nm -D）。出力：data/d_flow_libgomp.csv
"""
import sys, gzip, re, csv
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import *

GOMP_TASK = 0x18be0
REG = [("mutex_spin", 0x1f520, 0x1f5e0), ("team_barrier", 0x1fe10, 0x1ff80), ("barrier", 0x1fc70, 0x1fd90)]
SMP = re.compile(r"^\s*(.+?)\s+(?:\d+/)?(\d+)\s+(\d+\.\d+):\s+([0-9a-fA-F]+)\s+(.*?)\s+\((.*)\)\s*$")
D = next(DATA.glob("flow2-t1_s1_smt-off_tau-cause_*"))
rows = []
for g in sorted((D / "perf").glob("perf_p192_s*_nb*_r1.script.gz")):
    size, nb = map(int, re.search(r"_s(\d+)_nb(\d+)_", g.name).groups())
    w = json.load(open(str(g).replace(".script.gz", "_window.json")))
    ws, we = w["start"], w["end"]
    base, ips = None, []
    with gzip.open(g, "rt", errors="replace") as f:
        for line in f:
            m = SMP.match(line)
            if not m or "libgomp" not in m.group(6):
                continue
            ip = int(m.group(4), 16)
            if base is None:
                mm = re.match(r"GOMP_task\+0x([0-9a-f]+)$", m.group(5).strip())
                if mm:
                    base = ip - int(mm.group(1), 16) - GOMP_TASK
            if ws <= float(m.group(3)) <= we:
                ips.append(ip)
    if base is None:
        print("[warn] 読み込み位置が出せない:", g.name); continue
    cnt = defaultdict(int)
    for ip in ips:
        a = ip - base
        cnt[next((n for n, lo, hi in REG if lo <= a < hi), "other")] += 1
    tot = sum(cnt.values()) or 1
    rows.append(dict(size=size, nb=nb, libgomp_samples=tot, **{k: round(100 * cnt[k] / tot, 1) for k in ("mutex_spin", "team_barrier", "barrier", "other")}))
rows.sort(key=lambda r: (r["size"], r["nb"]))
with open(DATA / "d_flow_libgomp.csv", "w", newline="") as f:
    wr = csv.DictWriter(f, fieldnames=list(rows[0].keys())); wr.writeheader(); wr.writerows(rows)
print("| size | nb | libgomp の試料 | ロック待ち（gomp_mutex_lock_slow） | タスク待ちのバリア | バリア | その他 |")
print("|---|---|---|---|---|---|---|")
for r in rows:
    print(f"| {r['size']} | {r['nb']} | {r['libgomp_samples']} | {r['mutex_spin']}% | {r['team_barrier']}% | {r['barrier']}% | {r['other']}% |")
