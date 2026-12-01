"""b. perf の5区分の内訳（perf・perftls・perftrace。reduce_perf.py が EPYC で出した <tag>_cat.csv を読む）。

割合の分母は p × Time（task-overhead-cause の a_analyze.py の e 表と同じ）：
  区分の秒 ＝ 区間の中の試料数（main_in + worker_in）/ freq、CPU 外 ＝ p × Time − 試料の秒の合計
  5区分は common.GROUPS（確保と解放・OpenMP・計算・その他・CPU 外）。3回の中央値（区分ごとに中央値をとる）
  壁の相当 [ms] ＝ 割合 × Time（その種類の Time の3回の中央値）
妥当性の確かめ（data/b_check.csv）：区間と Time のずれ（rel_err）、主スレッドの確かめ（main_tid_check）、
  試料の率（区間の中の試料数 / (p × Time × freq)）、libgomp の試料のうち記号が [unknown] の割合（_top.csv の上位 80）
出力：data/b_perf.csv（kind × size × nb、5区分の % と ms、細かい区分の %）、data/b_check.csv、fig_perf_breakdown.png
"""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import *

plt = setup_fonts()
from matplotlib.patches import Patch  # noqa: E402

rows = read_runs()
ratio = {(int(r["size"]), int(r["nb"])): r for r in rcsv("a_ratio.csv")}
CATS = ["blas_compute", "core_blas", "blas_alloc", "shim", "omp_task", "omp_other", "omp_wait", "kernel", "libc",
        "plasma", "other_user"]
chk, out = [], []
for kind in ("perf", "perftls", "perftrace"):
    for s in SIZES:
        for nb in NBS:
            rs = [r for r in rows if r["kind"] == kind and r["size"] == s and r["nb"] == nb]
            shares = defaultdict(list)
            for r in rs:
                base = D / "perf" / r["tag"]
                cat = list(csv.DictReader(open(str(base) + "_cat.csv")))
                win = json.load(open(str(base) + "_window.json"))
                freq = int(cat[0]["freq"])
                assert freq == int(r["freq"])
                tot = P * r["Time_sec"]
                on = 0
                fine = defaultdict(float)
                for c in cat:
                    sec = (int(c["main_in"]) + int(c["worker_in"])) / freq
                    fine[c["cat"]] += 100 * sec / tot
                    on += sec
                fine["offcpu"] = 100 * (tot - on) / tot
                for c in CATS + ["offcpu"]:
                    shares[c].append(fine.get(c, 0.0))
                for gname, cs in GROUPS.items():
                    shares["g_" + gname].append(sum(fine.get(c, 0.0) for c in cs))
                top = list(csv.DictReader(open(str(base) + "_top.csv")))
                omp = [t for t in top if t["cat"].startswith("omp")]
                n_omp = sum(int(t["samples"]) for t in omp)
                n_unk = sum(int(t["samples"]) for t in omp if t["sym"] == "[unknown]")
                cat_omp = sum(int(c["main_in"]) + int(c["worker_in"]) for c in cat if c["cat"].startswith("omp"))
                chk.append(dict(kind=kind, size=s, nb=nb, round=r["round"], freq=freq, Time=r["Time_sec"],
                                rel_err=win["rel_err"], main_tid_check=win.get("main_tid_check"),
                                samples_in=win["samples_in"], sample_rate=win["samples_in"] / (tot * freq),
                                omp_unknown_frac=n_unk / n_omp if n_omp else None, omp_top_cover=n_omp / cat_omp if cat_omp else None,
                                shim_pct=fine.get("shim", 0.0), other_user_pct=fine.get("other_user", 0.0)))
            T = median([r["Time_sec"] for r in rs])
            rec = dict(kind=kind, size=s, nb=nb, T_med=T)
            for gname in GORDER:
                rec[gname + "_pct"] = median(shares["g_" + gname])
            for gname in GORDER:
                rec[gname + "_ms"] = rec[gname + "_pct"] / 100 * T * 1e3
            for c in CATS + ["offcpu"]:
                rec["c_" + c] = median(shares[c])
            ovh = {"perf": "perf_ovh", "perftls": "perftls_ovh", "perftrace": "perftrace_ovh"}[kind]
            rec["ovh"] = float(ratio[(s, nb)][ovh])
            out.append(rec)
wcsv("b_perf.csv", out)
wcsv("b_check.csv", chk)

print("## 確かめ")
print("rel_err の範囲:", min(c["rel_err"] for c in chk), max(c["rel_err"] for c in chk))
print("main_tid_check:", collections_count := {v: sum(1 for c in chk if c["main_tid_check"] == v) for v in (True, False, None)})
print("試料の率 の範囲:", min(c["sample_rate"] for c in chk), max(c["sample_rate"] for c in chk))
print("omp の [unknown] の割合の範囲:", min(c["omp_unknown_frac"] or 0 for c in chk), max(c["omp_unknown_frac"] or 0 for c in chk))
print("shim % の最大:", max(c["shim_pct"] for c in chk), " other_user % の最大:", max(c["other_user_pct"] for c in chk))
print("\n## 5区分（p × Time に対する %、3回の中央値）。ovh = その種類の Time / 対の素の Time")
print("| 種類 | size | nb | Time [ms] | ovh | " + " | ".join(GLABEL[g] for g in GORDER) + " |")
print("|---|---|---|---|---|" + "---|" * len(GORDER))
for r in out:
    print(f"| {r['kind']} | {r['size']} | {r['nb']} | {r['T_med'] * 1e3:.1f} | {r['ovh']:.2f} | "
          + " | ".join(f"{r[g + '_pct']:.1f}" for g in GORDER) + " |")

# 図：size ごとに1段。各 nb で左 perf・右 perftls。高さ ＝ Time、区分 ＝ 割合 × Time
fig, axes = plt.subplots(1, 4, figsize=(19, 5.0))
idx = {(r["kind"], r["size"], r["nb"]): r for r in out}
for pi, (ax, s) in enumerate(zip(axes, [1024, 2048, 4096, 4096])):
    pct = pi == 3
    xs = list(range(len(NBS)))
    w = 0.38
    for j, kind in enumerate(("perf", "perftls")):
        for x, nb in zip(xs, NBS):
            r = idx[(kind, s, nb)]
            bot = 0
            xx = x + (j - 0.5) * (w + 0.03)
            for g in GORDER:
                v = r[g + "_pct"] if pct else r[g + "_ms"]
                ax.bar(xx, v, bottom=bot, width=w, color=GCOLOR[g], edgecolor="white", linewidth=0.6,
                       hatch=None if kind == "perf" else "///", zorder=2)
                bot += v
            if pi == 2 and bot > 520:
                ax.text(xx, 515, f"{bot:.0f}", ha="center", va="top", fontsize=7, rotation=90,
                        bbox=dict(boxstyle="square,pad=0.1", fc="white", ec="none", alpha=0.85), zorder=4)
            elif r["ovh"] > 1.05 and not pct:
                ax.text(xx, bot, f"×{r['ovh']:.2f}", ha="center", va="bottom", fontsize=6.5, color="#b0302a", rotation=90)
    ax.set_xticks(xs)
    ax.set_xticklabels([str(n) for n in NBS])
    ax.set_xlabel("nb（ib = nb/4）")
    if pct:
        ax.set_ylim(0, 100)
        ax.set_ylabel("p × Time に対する %")
        ax.set_title(f"size {s}（主。割合）", fontsize=10)
    elif s == 4096:
        ax.set_ylim(0, 520)
        ax.set_title(f"size {s}（主。nb 32 は上を切り、合計 [ms] を書いた）", fontsize=10)
    else:
        ax.set_title(f"size {s}（参考。perf で遅くなる点が多い）", fontsize=10)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#e2e2e2", linewidth=0.6, zorder=0)
axes[0].set_ylabel("Time [ms]（区分 ＝ p × Time に対する割合 × Time）")
handles = [Patch(facecolor=GCOLOR[g], edgecolor="white", label=GLABEL[g]) for g in GORDER]
handles += [Patch(facecolor="white", edgecolor="#555", label="各 nb の左：perf（OpenBLAS のまま）"),
            Patch(facecolor="white", edgecolor="#555", hatch="///", label="右：perftls（共有の表を使わない）"),
            Patch(facecolor="white", edgecolor="white", label="赤い ×数：perf を付けた Time / 付けない Time が 1.05 超")]
fig.legend(handles=handles, loc="lower center", ncol=4, fontsize=8, frameon=False)
fig.suptitle("EPYC 7543 gomp（epyc_s1_smt-off_gomp）、p = 32：perf の5区分の内訳（3回の中央値）", fontsize=11)
fig.tight_layout(rect=(0, 0.1, 1, 0.95))
fig.savefig(ROOT / "fig_perf_breakdown.png", dpi=150)
print("saved fig_perf_breakdown.png")
