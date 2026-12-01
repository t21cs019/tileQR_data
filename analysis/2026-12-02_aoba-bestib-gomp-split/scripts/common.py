"""共通：データの場所、libgomp の関数の表、perf script の読み込み。

データは 2026-11-24_task-overhead-cause/data/ の下を読むだけ（書かない）。
task-overhead-cause の scripts/common.py（read_runs・read_shim・ntasks・median）をそのまま使う。
"""
import csv, gzip, json, re, sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent            # このテーマのディレクトリ
OUT = HERE / "data"
TOC = HERE.parent / "2026-11-24_task-overhead-cause"
import importlib.util as _iu                               # noqa: E402
_spec = _iu.spec_from_file_location("toc_common", TOC / "scripts" / "common.py")   # task-overhead-cause の common.py（読むだけ）
toc = _iu.module_from_spec(_spec)
_spec.loader.exec_module(toc)
read_runs, read_shim, ntasks, median = toc.read_runs, toc.read_shim, toc.ntasks, toc.median

RUNS = {  # 名前 → ディレクトリ
    "nb4": TOC / "data" / "aoba-b_s1_smt-off_tau-cause_20261201_113816",    # 12-01 昼、ib = nb/4（par042）
    "bestib": TOC / "data" / "aoba-b_s1_smt-off_tau-cause_20261201_180830",  # 12-01 夜、最適な ib（par012）
}
LABEL = {"nb4": "ib = nb/4（12-01 昼）", "bestib": "最適な ib（12-01 夜）"}
NEWLIB = RUNS["bestib"]                                     # libgomp の記録（nm・objdump）があるのはこちらだけ
P = 64

# perf script の試料の行（reduce_perf.py と同じ正規表現）
SMP = re.compile(r"^\s*(.+?)\s+(?:\d+/)?(\d+)\s+(\d+\.\d+):\s+([0-9a-fA-F]+)\s+(.*?)\s+\((.*)\)\s*$")

# 機械語（libgomp_objdump.txt.gz）を GCC 8 の libgomp（config/linux/mutex.c・bar.c・wait.h、task.c）と照らして名前を付けた関数。
# nm -D に無い（内部の）関数。範囲は [開始, 終わり)。根拠は RESULT.md §3.1
INTERNAL = [
    ("gomp_mutex_lock_slow", 0x1d700, 0x1d884, "lock"),
    ("gomp_barrier_wait_end", 0x1de20, 0x1df15, "barrier"),
    ("gomp_barrier_wait", 0x1df20, 0x1df44, "barrier"),
    ("gomp_barrier_wait_last", 0x1df50, 0x1df71, "barrier"),
    ("gomp_team_barrier_wake", 0x1df80, 0x1dfd0, "barrier"),
    ("gomp_team_barrier_wait_end", 0x1dfd0, 0x1e14c, "team_barrier"),
    ("gomp_team_barrier_wait", 0x1e150, 0x1e174, "team_barrier"),
    ("gomp_team_barrier_wait_final", 0x1e180, 0x1e19e, "team_barrier"),
    ("gomp_team_barrier_wait_cancel_end", 0x1e1a0, None, "team_barrier"),   # 終わりは次の関数の開始
    ("gomp_barrier_handle_tasks", 0x144f0, None, "tasks"),
]

# 区分（図・表の列の順）
GROUPS = [
    ("lock", "ロックの待ち（gomp_mutex_lock_slow）"),
    ("team_barrier", "タスクを待つバリア（gomp_team_barrier_wait_end ほか）"),
    ("barrier", "バリア（gomp_barrier_wait_end ほか）"),
    ("tasks", "タスクの取り出しと実行の管理（gomp_barrier_handle_tasks）"),
    ("gomp_task", "GOMP_task（タスクの生成）"),
    ("other_named", "その他（名前の付く関数）"),
    ("unassigned", "割り当てられない"),
]


def load_nm(d=NEWLIB):
    """nm -D -S の T（コード）の関数：[(開始, 終わり, 名前)]"""
    out = []
    for l in open(d / "libgomp_nm.txt"):
        f = l.split()
        if len(f) == 4 and f[2] in ("T", "t"):
            a, s = int(f[0], 16), int(f[1], 16)
            out.append((a, a + s, f[3]))
    return sorted(out)


def load_objdump(d=NEWLIB):
    """逆アセンブルの命令の位置（集合）と endbr64 の位置（関数の入口の候補）"""
    ins, endbr = set(), []
    with gzip.open(d / "libgomp_objdump.txt.gz", "rt", errors="replace") as f:
        for l in f:
            m = re.match(r"^\s+([0-9a-f]+):\t(.*)$", l)
            if not m:
                continue
            a = int(m.group(1), 16)
            ins.add(a)
            if "endbr64" in m.group(2):
                endbr.append(a)
    return ins, sorted(endbr)


def function_table():
    """ファイル上のアドレス → (関数名, 区分, 出どころ)。出どころは nm・objdump（機械語で特定）"""
    nm = load_nm()
    _, endbr = load_objdump()
    starts = sorted(set(endbr) | {a for a, _, _ in nm})
    table = [(a, b, n, "nm") for a, b, n in nm]
    for name, a, b, grp in INTERNAL:
        if b is None:
            b = next(s for s in starts if s > a)
        table.append((a, b, name, "objdump"))
    table.sort()
    grp_of = {n: g for n, _, _, g in INTERNAL}
    return table, grp_of


def lookup(table, grp_of, a):
    """アドレスの関数と区分。nm の大きさの範囲か、INTERNAL の範囲に入らなければ unassigned"""
    for lo, hi, n, src in table:     # 表は 500 行足らずなので線形でよい（呼び出し側でアドレスごとにまとめてから引く）
        if lo <= a < hi:
            if src == "objdump":
                return n, grp_of[n], src
            return n, ("gomp_task" if n == "GOMP_task" else "other_named"), src
    return None, "unassigned", None


def read_libgomp_samples(script_gz, nm_by_name):
    """perf script（gz）から libgomp の試料を読む。返り値：(読み込み位置, 区間の中の ip の Counter, 区間の中の dso のパス, 時刻の区間)
    読み込み位置は、名前の付いた試料（GOMP_task+0x.. など）の ip − off − nm のアドレスで出す"""
    w = json.load(open(str(script_gz).replace(".script.gz", "_window.json")))
    ws, we = w["start"], w["end"]
    bases, ips, dsos = Counter(), Counter(), Counter()
    with gzip.open(script_gz, "rt", errors="replace") as f:
        for line in f:
            m = SMP.match(line)
            if not m or "libgomp" not in m.group(6):
                continue
            ip = int(m.group(4), 16)
            mm = re.match(r"(\w+)\+0x([0-9a-f]+)$", m.group(5).strip())
            if mm and mm.group(1) in nm_by_name:
                bases[ip - int(mm.group(2), 16) - nm_by_name[mm.group(1)]] += 1
            if ws <= float(m.group(3)) <= we:
                ips[ip] += 1
                dsos[m.group(6)] += 1
    return bases, ips, dsos, w


def wcsv(path, rows):
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})
