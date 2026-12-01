"""e. d_conc.py の出力から、「多いところ（hi）」と「少ないところ（lo_start・lo_end）」の比べの表と図を作る。

入力：data/d_kern_class{SFX}.csv、data/d_perf_class{SFX}.csv、data/d_profile.csv、data/c_kernel.csv（1コアの時間）
出力：data/e_kern_hilo{SFX}.csv（kind × size × nb × kernel：hi・lo_start・lo_end の中央値と n、lo_end/hi、hi/1コア、lo_end/1コア）
      data/e_perf_hilo{SFX}.csv（perftrace、size × nb × class(hi, lo_start, lo_end) × scope：5区分の %、試料数）
      fig_conc.png（既定のしきい値のときだけ）
引数：--suffix（d_conc.py と同じ）
標準出力に Markdown の表（size 4096 と 2048）。
"""
import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import *

ap = argparse.ArgumentParser()
ap.add_argument("--suffix", default="")
a = ap.parse_args()
SFX = a.suffix
F = lambda v: float(v) if v not in (None, "") else None

# hi の時間が計時区間の 10% 未満の実行（例：tracetls の nb 32 は c ≈ 5 のまま）は、「多いところ」と「終わり」が
# 決まらないので比べない（比を空にし、valid = 0）
HIF = {(r["kind"], int(r["size"]), int(r["nb"])): float(r["cls_frac"]) for r in rcsv(f"d_perf_class{SFX}.csv")
       if r["cls"] == "hi" and r["scope"] in ("time", "all")}
KC = {(r["kind"], int(r["size"]), int(r["nb"]), r["kernel"], r["cls"]): r for r in rcsv(f"d_kern_class{SFX}.csv")}
ONE = {(int(r["nb"]), r["kernel"]): float(r["onecore_us"]) for r in rcsv("c_kernel.csv")}
rows = []
for kind in ("trace", "tracetls", "perftrace"):
    for s in SIZES:
        for nb in NBS:
            for k in KERNELS:
                rec = dict(kind=kind, size=s, nb=nb, kernel=k, onecore_us=ONE[(nb, k)])
                for cl in ("hi", "lo_start", "lo_end", "mid"):
                    r = KC[(kind, s, nb, k, cl)]
                    rec[cl + "_us"], rec[cl + "_n"] = F(r["median_us"]), int(r["n"])
                rec["hi_time_frac"] = HIF[(kind, s, nb)]
                rec["valid"] = int(rec["hi_time_frac"] >= 0.10)
                rec["loend_over_hi"] = (rec["lo_end_us"] / rec["hi_us"] if rec["valid"] and rec["hi_us"] and rec["lo_end_us"]
                                        else None)
                rec["hi_over_1core"] = rec["hi_us"] / rec["onecore_us"] if rec["hi_us"] else None
                rec["loend_over_1core"] = rec["lo_end_us"] / rec["onecore_us"] if rec["lo_end_us"] else None
                rows.append(rec)
wcsv(f"e_kern_hilo{SFX}.csv", rows)
PC = [r for r in rcsv(f"d_perf_class{SFX}.csv") if r["kind"] == "perftrace" and r["cls"] in ("hi", "lo_start", "lo_end")]
wcsv(f"e_perf_hilo{SFX}.csv", PC)

idx = {(r["kind"], r["size"], r["nb"], r["kernel"]): r for r in rows}
f1 = lambda v, d=0: "-" if v is None else f"{v:.{d}f}"
for kind in ("trace", "tracetls"):
    for s in (4096, 2048):
        print(f"\n## {kind} size {s}：1回の時間の中央値 [us]（n）。hi → lo_end、比 lo_end/hi。（lo_start は n が小さい）")
        print("| nb | " + " | ".join(KERNELS) + " |")
        print("|---|" + "---|" * 4)
        for nb in NBS:
            cells = []
            for k in KERNELS:
                r = idx[(kind, s, nb, k)]
                if not r["valid"]:
                    cells.append(f"比べない（hi の時間 {100 * r['hi_time_frac']:.1f}%）")
                    continue
                cells.append(f"{f1(r['hi_us'])}（{r['hi_n']}）→ {f1(r['lo_end_us'])}（{r['lo_end_n']}）、{f1(r['loend_over_hi'], 2)}")
            print(f"| {nb} | " + " | ".join(cells) + " |")
pidx = {(int(r["size"]), int(r["nb"]), r["cls"], r["scope"]): r for r in PC}
for scope in ("in_task", "all"):
    print(f"\n## perftrace の5区分（scope = {scope}）。hi / lo_start / lo_end。% と試料数")
    print("| size | nb | 区分 | 時間 [ms/回] | 平均の本数 | 計算 | 確保と解放 | OpenMP | その他 | CPU 外 | 試料数 |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for s in (4096, 2048):
        for nb in NBS:
            for cl in ("hi", "lo_start", "lo_end"):
                r = pidx.get((s, nb, cl, scope))
                if not r or not F(r["cls_ms"]):
                    continue
                print(f"| {s} | {nb} | {cl} | {F(r['cls_ms']):.2f} | {F(r['mean_conc']):.1f} | "
                      + " | ".join(f1(F(r[g + '_pct']), 1) for g in GORDER) + f" | {r['n_samples']} |")

if SFX:
    sys.exit()
plt = setup_fonts()
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

prof = defaultdict(list)
for r in rcsv("d_profile.csv"):
    prof[(r["kind"], int(r["size"]), int(r["nb"]))].append(float(r["c"]))
fig = plt.figure(figsize=(16, 11))
gs = fig.add_gridspec(3, 4, height_ratios=[1, 1, 1.05], hspace=0.5, wspace=0.28)
# 1段目：c(t)（size 4096、round 1）
for j, nb in enumerate((32, 64, 128, 192)):
    ax = fig.add_subplot(gs[0, j])
    for kind, col in (("trace", "#2a78d6"), ("tracetls", "#eb6834")):
        y = prof[(kind, 4096, nb)]
        ax.plot([(i + 0.5) / len(y) for i in range(len(y))], y, color=col, lw=1.3)
    ax.axhspan(28, 32.5, color="#2a78d6", alpha=0.07)
    ax.axhspan(0, 8, color="#9a9a94", alpha=0.15)
    ax.set_ylim(0, 33)
    ax.set_xlim(0, 1)
    ax.set_title(f"size 4096・nb {nb}：同時に動くタスクの本数", fontsize=9)
    ax.set_xlabel("計時区間の中の位置（0 = 始め、1 = 終わり）", fontsize=8)
    ax.spines[["top", "right"]].set_visible(False)
    if j == 0:
        ax.set_ylabel("本数 c（区間を 200 に分けた平均）", fontsize=8)
        ax.text(0.02, 29.5, "hi：c ≥ 28", fontsize=7.5, color="#2a78d6")
        ax.text(0.02, 2.5, "lo：c ≤ 8", fontsize=7.5, color="#555")
# 2段目：lo_end/hi（size 4096、2048）
for j, s in enumerate((4096, 2048)):
    ax = fig.add_subplot(gs[1, 2 * j:2 * j + 2])
    for k in KERNELS:
        for kind, ls, mk in (("trace", "-", "o"), ("tracetls", "--", "s")):
            ys = [idx[(kind, s, nb, k)]["loend_over_hi"] for nb in NBS]
            ax.plot(NBS, [v if v is not None else float("nan") for v in ys], ls, marker=mk, ms=4, color=KCOLOR[k], lw=1.5)
    ax.axhline(1, color="#555", lw=0.8)
    ax.set_ylim(0, 1.5)
    ax.set_xticks(NBS)
    ax.set_xlabel("nb（ib = nb/4）", fontsize=8)
    ax.set_ylabel("1回の時間：lo_end / hi", fontsize=8)
    ax.set_title(f"size {s}{'（参考）' if s == 2048 else ''}：QR の終わり（c ≤ 8）と多いところ（c ≥ 28）の1回の時間の比（中央値どうし）", fontsize=9)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(color="#e2e2e2", lw=0.6)
h = [Line2D([], [], color=KCOLOR[k], lw=2, label=k) for k in KERNELS]
h += [Line2D([], [], color="#2a78d6", lw=1.3, label="上段：trace（OpenBLAS のまま）"),
      Line2D([], [], color="#eb6834", lw=1.3, label="上段：tracetls（共有の表を使わない）"),
      Line2D([], [], color="#555", ls="-", marker="o", label="中段：trace"),
      Line2D([], [], color="#555", ls="--", marker="s", label="中段：tracetls")]
# 3段目：perftrace の in_task の内訳 hi と lo_end（size 4096、2048）
for j, s in enumerate((4096, 2048)):
    ax = fig.add_subplot(gs[2, 2 * j:2 * j + 2])
    w = 0.36
    for x, nb in enumerate(NBS):
        for i, cl in enumerate(("hi", "lo_end")):
            r = pidx.get((s, nb, cl, "in_task"))
            xx = x + (i - 0.5) * (w + 0.04)
            if not r or not F(r["cls_ms"]) or HIF[("perftrace", s, nb)] < 0.10:
                continue
            vals = {g: max(F(r[g + "_pct"]) or 0, 0) for g in GORDER[:-1]}
            tot = sum(vals.values()) or 1
            bot = 0
            for g in GORDER[:-1]:
                v = 100 * vals[g] / tot
                ax.bar(xx, v, bottom=bot, width=w, color=GCOLOR[g], edgecolor="white", lw=0.6,
                       hatch=None if cl == "hi" else "///")
                bot += v
            ax.text(xx, 101, r["n_samples"], ha="center", va="bottom", fontsize=6.5, rotation=90, color="#555")
    ax.set_xticks(range(len(NBS)))
    ax.set_xticklabels([str(n) for n in NBS])
    ax.set_ylim(0, 118)
    ax.set_xlabel("nb（左 hi・右 lo_end。棒の上の数は試料数）", fontsize=8)
    ax.set_ylabel("タスクの中の試料の内訳 [%]", fontsize=8)
    ax.set_title(f"size {s}{'（参考。perf で 1.05〜1.15 倍遅い）' if s == 2048 else ''}：perftrace、タスクの中の perf の内訳（試料の合計を 100%）", fontsize=9)
    ax.spines[["top", "right"]].set_visible(False)
h += [Patch(facecolor=GCOLOR[g], label=GLABEL[g]) for g in GORDER[:-1]]
fig.legend(handles=h, loc="lower center", ncol=6, fontsize=8, frameon=False)
fig.suptitle("EPYC 7543 gomp、p = 32：同時に動くタスクの本数で区切った比べ（3回をまとめた値）", fontsize=11)
fig.subplots_adjust(top=0.93, bottom=0.1, left=0.05, right=0.98)
fig.savefig(ROOT / "fig_conc.png", dpi=140)
print("saved fig_conc.png")
