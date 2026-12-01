"""d：概要図 fig_overview.png（a・b・c の CSV だけから描く）。
① 実効クロック（ghz_proc）と p（ib = nb/4、K = 0、kernel・nb の中央値と範囲）
② p = 32 tls の1コアに対する比：時間とサイクル数（indep・qrstep、K = 0、ib = nb/4）
③ QR の中の比（trace 全体）までの分解：各段の倍率を対数で積み上げ（クロック／同時実行（サイクル）／QR の形／共有の表／残り）
④ kernel-par の累積と QR の中の比（tls ↔ tracetls、none ↔ trace。全体と hi）
"""
import math
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import OUT, ROOT, KERNELS, NBS, PS, KCOLOR, load_csv, setup_fonts, onecore_ghz  # noqa: E402

F1 = onecore_ghz()[0]
plt = setup_fonts()
A = load_csv(OUT / "a_table.csv")
C = [r for r in load_csv(OUT / "c_decomp.csv") if r["K_kind"] == "0"]
fig, axes = plt.subplots(2, 2, figsize=(15, 10.5))

# ①
ax = axes[0, 0]
sty = {("indep", "tls"): ("#2a78d6", "-"), ("indep", "none"): ("#2a78d6", "--"),
       ("qrstep", "tls"): ("#eb6834", "-"), ("qrstep", "none"): ("#eb6834", "--")}
for (mode, shim), (c, ls) in sty.items():
    med, lo, hi = [], [], []
    for p in PS:
        v = [float(r["ghz"]) for r in A if r["mode"] == mode and r["shim"] == shim and int(r["p"]) == p
             and r["ib_kind"] == "nb/4" and r["K"] == "0"]
        med.append(st.median(v)); lo.append(min(v)); hi.append(max(v))
    ax.plot(PS, med, ls, marker="o", color=c, label=f"{mode}・{shim}")
    ax.fill_between(PS, lo, hi, color=c, alpha=0.08)
ax.axhline(F1, color="#555", lw=0.8, ls=":")
ax.text(1, F1 + 0.02, f"1コアの計測 {F1:.2f} GHz", fontsize=8)
ax.axhspan(2.729, 2.820, color="#b0302a", alpha=0.15)
ax.text(1, 2.74, "QR の計測（meta.txt の前後）2.73〜2.82 GHz", fontsize=8, color="#b0302a")
ax.set_xticks(PS)
ax.set_xlabel("p")
ax.set_ylabel("実効クロック ghz_proc [GHz]")
ax.set_ylim(2.6, 3.85)
ax.set_title("① 実効クロック（kernel 2 × nb 4 の中央値、帯は範囲。ib = nb/4、K = 0）", fontsize=10)
ax.legend(fontsize=8)

# ②
ax = axes[0, 1]
labels, x = [], 0
for k in KERNELS:
    for nb in NBS:
        for mode, off, c in (("indep", -0.2, "#2a78d6"), ("qrstep", 0.2, "#eb6834")):
            r = next(r for r in A if r["kernel"] == k and r["mode"] == mode and r["shim"] == "tls" and r["p"] == "32"
                     and int(r["nb"]) == nb and r["ib_kind"] == "nb/4" and r["K"] == "0")
            t, cy = float(r["ratio_1core"]), float(r["cyc_ratio_1core"])
            ax.bar(x + off, t - 1, 0.36, bottom=1, color=c, alpha=0.35, label=f"{mode}：時間" if x == 0 else None)
            ax.plot([x + off - 0.18, x + off + 0.18], [cy, cy], color=c, lw=2.5,
                    label=f"{mode}：サイクル数（時間 × GHz）" if x == 0 else None)
        labels.append(f"{k}\nnb {nb}")
        x += 1
ax.axhline(1, color="#888", lw=0.8)
ax.set_xticks(range(len(labels)))
ax.set_xticklabels(labels, fontsize=8)
ax.set_ylim(0.8, 1.5)
ax.set_ylabel("1コアに対する比")
ax.set_title("② p = 32、tls：1コアに対する比。棒 ＝ 時間、横線 ＝ サイクル数（クロックで直した比）", fontsize=10)
ax.legend(fontsize=8, ncol=2)

# ③
ax = axes[1, 0]
segs = [("s1_clock", "クロックの低下（f_1コア / f_indep）", "#9a9a94"), ("s1_cyc", "同時実行（indep のサイクル）", "#2a78d6"),
        ("s2", "QR の形（qrstep / indep、tls）", "#eb6834"), ("s3", "共有の表（none / tls）", "#7a3fb0"),
        ("resid_none", "残り（QR trace 全体 / kernel-par）", "#d9d9d4")]
x = 0
labels = []
for k in KERNELS:
    for nb in NBS:
        r = next(r for r in C if r["kernel"] == k and int(r["nb"]) == nb)
        up, dn = 0.0, 0.0
        for c, lab, col in segs:
            v = math.log(float(r[c]))
            if v >= 0:
                ax.bar(x, v, 0.6, bottom=up, color=col, edgecolor="white", label=lab if x == 0 else None)
                if v > 0.06:
                    ax.text(x, up + v / 2, f"×{float(r[c]):.2f}", ha="center", va="center", fontsize=7)
                up += v
            else:
                ax.bar(x, v, 0.6, bottom=dn, color=col, edgecolor="white", label=lab if x == 0 else None)
                dn += v
        tot = float(r["qr_trace"])
        ax.plot([x], [math.log(tot)], "D", color="#b0302a", ms=5, label="QR の中（trace 全体）" if x == 0 else None)
        ax.text(x, math.log(tot) + 0.03, f"{tot:.2f}", ha="center", fontsize=7.5, color="#b0302a")
        labels.append(f"{k}\nnb {nb}")
        x += 1
ax.axhline(0, color="#888", lw=0.8)
ax.set_xticks(range(len(labels)))
ax.set_xticklabels(labels, fontsize=8)
yt = [0.9, 1, 1.25, 1.5, 2, 3, 4]
ax.set_yticks([math.log(v) for v in yt])
ax.set_yticklabels([f"{v:g}" for v in yt])
ax.set_ylabel("1コアに対する時間の比（対数で積み上げ）")
ax.set_title("③ QR の中（trace、size 4096）の遅さの分解（K = 0、ib = nb/4）。1 より下の段を差し引いた位置が ◆", fontsize=10)
ax.legend(fontsize=7.5, loc="upper right")

# ④
ax = axes[1, 1]
for r in C:
    k = r["kernel"]
    for cum, q, m, lab in (("cum_tls", "qr_tracetls", "o", "tls ↔ tracetls"), ("cum_none", "qr_trace", "s", "none ↔ trace"),
                           ("cum_tls", "qr_tracetls_hi", "^", "tls ↔ tracetls hi"), ("cum_none", "qr_trace_hi", "v", "none ↔ trace hi")):
        if r[q] == "":
            continue
        ax.plot(float(r[cum]), float(r[q]), m, color=KCOLOR[k], mfc="none" if "hi" in q else KCOLOR[k], ms=6,
                label=f"{k}：{lab}")
lim = (1, 4.2)
ax.plot(lim, lim, color="#888", lw=0.8, label="y = x")
ax.plot(lim, [v * 3.2 / 2.775 for v in lim], ":", color="#b0302a", lw=0.8,
        label="参考：y = x × 3.2/2.775（qrstep p32 の約 3.2 GHz と QR の 2.73〜2.82 GHz の差）")
ax.set_xscale("log"); ax.set_yscale("log")
ax.set_xlim(*lim); ax.set_ylim(*lim)
for a in (ax.xaxis, ax.yaxis):
    a.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:g}"))
ax.set_xticks([1, 1.25, 1.5, 2, 3, 4]); ax.set_yticks([1, 1.25, 1.5, 2, 3, 4])
ax.set_xlabel("kernel-par の qrstep p32 ÷ 1コア（K = 0）")
ax.set_ylabel("QR の中 ÷ 1コア（size 4096）")
ax.set_title("④ kernel-par と QR の中の比（nb 64〜192）", fontsize=10)
h, l = ax.get_legend_handles_labels()
seen = {}
for hh, ll in zip(h, l):
    seen.setdefault(ll, hh)
ax.legend(seen.values(), seen.keys(), fontsize=7, ncol=2, loc="upper left")

fig.suptitle("EPYC 7543 gomp：32 本同時に流したカーネル（kernel-par）と QR の中のカーネルの遅さ（3回の中央値）", fontsize=12)
fig.tight_layout(rect=(0, 0, 1, 0.97))
fig.savefig(ROOT / "fig_overview.png", dpi=120)
