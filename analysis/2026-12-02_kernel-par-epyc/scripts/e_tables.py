"""e：RESULT.md 用の表（markdown）を data/e_tables.md に書く（a・b・c の CSV から。計算し直さない）。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import OUT, KERNELS, NBS, PS, load_csv  # noqa: E402

A = load_csv(OUT / "a_table.csv")
C = load_csv(OUT / "c_decomp.csv")
L = []
f2 = lambda v: f"{float(v):.2f}"  # noqa: E731
f3 = lambda v: f"{float(v):.3f}"  # noqa: E731


def get(k, mode, shim, p, nb, ibk, Kk):
    return next(r for r in A if r["kernel"] == k and r["mode"] == mode and r["shim"] == shim and int(r["p"]) == p
                and int(r["nb"]) == nb and r["ib_kind"] == ibk and r["K_kind"] == Kk)


for ibk in ("nb/4", "best"):
    L.append(f"\n#### ib = {ibk}\n")
    L.append("| kernel | mode | shim | K | nb | ib | t [µs] p1 / 8 / 16 / 32 | p32 ÷ p1 | p32 ÷ 1コア（1コア µs） | GHz p1 / 8 / 16 / 32 | p32 サイクル ÷ 1コア |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for k in KERNELS:
        for mode in ("indep", "qrstep"):
            for shim in ("tls", "none"):
                for Kk in (("0",) if mode == "indep" else ("0", "mid")):
                    for nb in NBS:
                        try:
                            rs = [get(k, mode, shim, p, nb, ibk, Kk) for p in PS]
                        except StopIteration:
                            continue
                        if ibk == "best" and rs[0]["ib"] == str(nb // 4):
                            continue
                        r32 = rs[-1]
                        L.append(f"| {k} | {mode} | {shim} | {r32['K']} | {nb} | {r32['ib']} | "
                                 + " / ".join(f"{float(r['t_us']):.1f}" for r in rs)
                                 + f" | {f3(r32['ratio_p1'])} | {f3(r32['ratio_1core'])}（{float(r32['onecore_us']):.1f}） | "
                                 + " / ".join(f2(r["ghz"]) for r in rs) + f" | {f3(r32['cyc_ratio_1core'])} |")

L.append("\n#### 分解（ib = nb/4）\n")
L.append("| kernel | nb | K | ① indep p32 tls ÷ 1コア ＝ クロック × サイクル | ② qrstep tls ÷ indep tls | ③ none ÷ tls | 累積 tls（①②） | QR tracetls 全体 / hi | 説明できた割合（対数） / 残り | 累積 none（①②③） | QR trace 全体 / hi | 説明できた割合 / 残り | QR を 2.73〜2.82 GHz で直した tracetls |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for Kk in ("0", "mid"):
    for k in KERNELS:
        for nb in NBS:
            r = next(x for x in C if x["kernel"] == k and int(x["nb"]) == nb and x["K_kind"] == Kk)
            L.append(f"| {k} | {nb} | {r['K']} | {f3(r['s1'])} ＝ {f3(r['s1_clock'])} × {f3(r['s1_cyc'])} | {f3(r['s2'])} | {f3(r['s3'])} | "
                     f"{f3(r['cum_tls'])} | {f3(r['qr_tracetls'])} / {f3(r['qr_tracetls_hi'])} | {float(r['expl_tls']):.0%} / ×{f3(r['resid_tls'])} | "
                     f"{f3(r['cum_none'])} | {f3(r['qr_trace'])} / {f3(r['qr_trace_hi'])} | {float(r['expl_none']):.0%} / ×{f3(r['resid_none'])} | "
                     f"{f3(r['qr_tracetls_cyc_lo'])}〜{f3(r['qr_tracetls_cyc_hi'])} |")
(OUT / "e_tables.md").write_text("\n".join(L) + "\n")
print("\n".join(L))
