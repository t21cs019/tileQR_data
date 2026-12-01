"""c：分解。1コア → p = 32 indep tls（クロックと同時実行）→ p = 32 qrstep tls（QR の形）→ p = 32 qrstep none（共有の表）
の各段の倍率を出し、qr-gomp-epyc の QR の中の比（size 4096。trace・tracetls の全体と hi 区間）と並べる。

ib = nb/4（QR の計測と同じ）。K = 0 を主、K = mid を参考。
出力：
- data/c_decomp.csv：kernel × nb × K の各段の倍率と累積、QR の比、説明できた割合
  - s1_clock ＝ f_1コア / f(indep32 tls)、s1_cyc ＝ s1 / s1_clock、s1 ＝ indep32 tls / 1コア
  - s2 ＝ qrstep32 tls / indep32 tls（s2_clock ＝ f(indep) / f(qrstep)、s2_cyc ＝ s2 / s2_clock）
  - s3 ＝ qrstep32 none / qrstep32 tls（s3_clock、s3_cyc も同様）
  - cum_tls ＝ s1·s2、cum_none ＝ s1·s2·s3
  - qr_tracetls・qr_tracetls_hi・qr_trace・qr_trace_hi：qr-gomp-epyc の c_kernel.csv の ratio と e_kern_hilo.csv の hi_over_1core
  - expl_tls ＝ log(cum_tls) / log(qr_tracetls)（遅さのうち kernel-par で出た割合。対数で）、resid_tls ＝ qr_tracetls / cum_tls
  - expl_none・resid_none は trace と cum_none で同じ
  - （参考）qr_*_cyc_lo/hi ＝ QR の比 × (2.729 / 2.820 GHz) / f_1コア：QR のクロックを meta.txt の値としたときのサイクル数の比
  - 参考：qrstep_p1 ＝ qrstep p = 1 tls / 1コア、indep_none_over_tls ＝ indep32 none / indep32 tls
- fig_decomp.png
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import OUT, ROOT, QR, KERNELS, NBS, QR_GHZ, KCOLOR, load_csv, write_csv, setup_fonts, onecore_ghz  # noqa: E402

F1 = onecore_ghz()[0]
T = {}
for r in load_csv(OUT / "a_table.csv"):
    if r["ib_kind"] != "nb/4":
        continue
    T[(r["kernel"], r["mode"], r["shim"], int(r["p"]), int(r["nb"]), r["K_kind"])] = r
qr_all = {(r["kind"], r["kernel"], int(r["nb"])): float(r["ratio"])
          for r in load_csv(QR / "c_kernel.csv") if r["size"] == "4096"}
qr_hi = {(r["kind"], r["kernel"], int(r["nb"])): float(r["hi_over_1core"])
         for r in load_csv(QR / "e_kern_hilo.csv") if r["size"] == "4096" and r["valid"] == "1"}

rows = []
for k in KERNELS:
    for nb in NBS:
        for Kk in ("0", "mid"):
            ind = T[(k, "indep", "tls", 32, nb, "0")]
            ind_n = T[(k, "indep", "none", 32, nb, "0")]
            qt = T[(k, "qrstep", "tls", 32, nb, Kk)]
            qn = T[(k, "qrstep", "none", 32, nb, Kk)]
            q1 = T[(k, "qrstep", "tls", 1, nb, Kk)]
            f = lambda r, c="t_us": float(r[c])  # noqa: E731
            oc = f(ind, "onecore_us")
            s1 = f(ind) / oc
            s1c = F1 / f(ind, "ghz")
            s2 = f(qt) / f(ind)
            s2c = f(ind, "ghz") / f(qt, "ghz")
            s3 = f(qn) / f(qt)
            s3c = f(qt, "ghz") / f(qn, "ghz")
            row = dict(kernel=k, nb=nb, ib=nb // 4, K_kind=Kk, K=int(qt["K"]), onecore_us=oc,
                       ghz_indep=f(ind, "ghz"), ghz_qrstep_tls=f(qt, "ghz"), ghz_qrstep_none=f(qn, "ghz"),
                       s1=s1, s1_clock=s1c, s1_cyc=s1 / s1c, s2=s2, s2_clock=s2c, s2_cyc=s2 / s2c,
                       s3=s3, s3_clock=s3c, s3_cyc=s3 / s3c, cum_tls=s1 * s2, cum_none=s1 * s2 * s3,
                       cum_tls_clock=F1 / f(qt, "ghz"), cum_tls_cyc=s1 * s2 / (F1 / f(qt, "ghz")),
                       cum_none_clock=F1 / f(qn, "ghz"), cum_none_cyc=s1 * s2 * s3 / (F1 / f(qn, "ghz")),
                       qrstep_p1=f(q1) / oc, indep_none_over_tls=f(ind_n) / f(ind))
            for kind in ("tracetls", "trace"):
                row[f"qr_{kind}"] = qr_all.get((kind, k, nb), "")
                row[f"qr_{kind}_hi"] = qr_hi.get((kind, k, nb), "")
            for kind, cum, tag in (("tracetls", row["cum_tls"], "tls"), ("trace", row["cum_none"], "none")):
                for sfx in ("", "_hi"):
                    q = row[f"qr_{kind}{sfx}"]
                    row[f"expl_{tag}{sfx}"] = math.log(cum) / math.log(q) if q != "" and q > 1 else ""
                    row[f"resid_{tag}{sfx}"] = q / cum if q != "" else ""
                    row[f"qr_{kind}{sfx}_cyc_lo"] = q * QR_GHZ[0] / F1 if q != "" else ""
                    row[f"qr_{kind}{sfx}_cyc_hi"] = q * QR_GHZ[1] / F1 if q != "" else ""
            rows.append(row)
write_csv(OUT / "c_decomp.csv", rows)
for r in rows:
    if r["K_kind"] == "0":
        print(r["kernel"], r["nb"], f"s1 {r['s1']:.3f} ({r['s1_clock']:.3f}x{r['s1_cyc']:.3f}) s2 {r['s2']:.3f} s3 {r['s3']:.3f}",
              f"cum_tls {r['cum_tls']:.3f} vs QR tls {r['qr_tracetls']:.3f} hi {r['qr_tracetls_hi']}",
              f"| cum_none {r['cum_none']:.3f} vs QR {r['qr_trace']:.3f} hi {r['qr_trace_hi']}")

# 図：段ごとの累積（対数軸）。右に QR の中の比
plt = setup_fonts()
fig, axes = plt.subplots(2, 4, figsize=(16, 8.5), sharey="row")
stages = ["1コア\n(%.2f GHz)" % F1, "クロック分\nだけ", "indep\np32 tls", "qrstep\np32 tls", "qrstep\np32 none"]
for i, k in enumerate(KERNELS):
    for j, nb in enumerate(NBS):
        ax = axes[i, j]
        for Kk, alpha, lsty in (("0", 1.0, "-"), ("mid", 0.45, "--")):
            r = next(x for x in rows if x["kernel"] == k and x["nb"] == nb and x["K_kind"] == Kk)
            y = [1, r["s1_clock"], r["s1"], r["cum_tls"], r["cum_none"]]
            ax.plot(range(5), y, lsty, marker="o", color=KCOLOR[k], alpha=alpha,
                    label=("kernel-par（K = 0）" if Kk == "0" else "kernel-par（K = N/2、参考）"))
            if Kk == "0":
                for x, v in enumerate(y):
                    ax.annotate(f"{v:.2f}", (x, v), textcoords="offset points", xytext=(-4, 7), fontsize=7.5,
                                ha="right")
                qa = [(3.25, r["qr_tracetls"], "tracetls 全体", "s"), (3.5, r["qr_tracetls_hi"], "tracetls hi", "^"),
                      (4.25, r["qr_trace"], "trace 全体", "s"), (4.5, r["qr_trace_hi"], "trace hi", "^")]
                for x, v, lab, m in qa:
                    if v == "":
                        continue
                    ax.plot([x], [v], m, mfc="none", mec="#b0302a", ms=8, label=f"QR の中：{lab}")
                    ax.annotate(f"{v:.2f}", (x, v), textcoords="offset points", xytext=(0, 7 if m == "s" else -12), fontsize=7,
                                ha="center", color="#b0302a")
                # QR のクロックを meta.txt の値としたときのクロック分（参考）
                ax.axhline(F1 / (sum(QR_GHZ) / 2), color="#b0302a", lw=0.7, ls=":",
                           label=f"参考：QR のクロック分 {F1:.2f}/{sum(QR_GHZ) / 2:.2f} GHz")
        ax.axhline(1, color="#888", lw=0.8)
        ax.set_xticks(range(5))
        ax.set_xticklabels(stages, fontsize=8)
        ax.set_xlim(-0.3, 4.75)
        ax.set_yscale("log")
        ax.set_title(f"{k.upper()} nb {nb}（ib {nb // 4}）", fontsize=10)
        if j == 0:
            ax.set_ylabel("1コアに対する時間の比（累積）")
for ax in axes.flat:
    ax.set_yticks([1, 1.25, 1.5, 2, 3, 4])
    ax.get_yaxis().set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:g}"))
h, l = axes[0, 0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=4, fontsize=8.5, frameon=False)
fig.suptitle("EPYC 7543 gomp：QR の中のカーネルの遅さの分解（size 4096 相当、p = 32、ib = nb/4、3回の中央値）", fontsize=11)
fig.tight_layout(rect=(0, 0.07, 1, 0.96))
fig.savefig(ROOT / "fig_decomp.png", dpi=130)
