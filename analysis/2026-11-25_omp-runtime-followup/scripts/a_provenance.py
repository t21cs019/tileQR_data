"""構成ごとの OpenMP のランタイムと BLAS の表（完了条件1）を作る。

機械で数えられるもの（raw/qr_sweep のファイル名の日付、raw_data の計測時の meta に残る ldd）を数え、
手で調べた判定と根拠（JUDGE。出典は RESULT.md §2）と並べて data/a_runtime_by_config.csv に書く。

    cd ~/Workspace/tileQR_data && uv run python analysis/2026-11-25_omp-runtime-followup/scripts/a_provenance.py
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]          # tileQR_data
OUT = Path(__file__).resolve().parents[1] / "data" / "a_runtime_by_config.csv"
DATE_RE = re.compile(r"_(20\d{6})-\d{6}")

# 手で調べた判定（RESULT.md §2 の表と同じ。確かめた／推定／不明）
# key: (config, 期間のラベル) → (openmp, blas, 判定, 根拠, 確かめ方)
SETUP = "plasma-workspace・tileQR_bench の setup（2026-05-31〜。gfortran＋cmake、OpenBLAS 0.3.28 を USE_OPENMP=1 で自前ビルド）"
JUDGE: dict[tuple[str, str], tuple[str, str, str, str, str]] = {
    ("flow2-t1_s1_smt-off", "all"): ("libgomp", "OpenBLAS 0.3.28（自前）", "確かめた",
        "計測時の meta 25 個（raw_data/flow2-t1_s1_smt-off/*_meta.txt。qr_sweep 20＋ssrfb 5）の ldd すべてに libgomp、libiomp5・MKL は 0", "—"),
    ("aoba-b_s1_smt-off", "all"): ("libgomp", "OpenBLAS（自前、版は 0.3.28 と推定）", "推定",
        "ldd は計測後の 11-01 のジョブの meta（~/Download/aoba/flow_bind-ab_20261101_163609/meta.txt）。" + SETUP,
        "AOBA の ~/Library/{openblas,plasma} の日付と openblas_get_config。計測時のジョブの出力（.o）が残っていればその ldd"),
    ("aoba-b_s2_smt-off", "all"): ("libgomp", "OpenBLAS（自前、版は 0.3.28 と推定）", "推定",
        "s1 と同じ。2026-06-07 の 3 件は 09 月より前で、作り直していないかは分からない",
        "s1 と同じ"),
    ("epyc_s1_smt-off", "2026"): ("libiomp5（oneAPI 2025.2）", "OpenBLAS 0.3.30.dev（/usr/local/lib）", "推定",
        "今の plasmatest（~/Library/plasma/bin、2025-11-04）・/usr/local/lib の libplasma（2025-07-28）は計測より古く、"
        "11-10・11-24 の LD_DEBUG=bindings で OpenMP は全部 libiomp5、BLAS は OpenBLAS",
        "（推定のまま。日付より後に作り直していないかは、/usr/local/lib と ~/Library の ls -l --time-style=full-iso で足しになる）"),
    ("epyc_s1_smt-off", "2025-01-01"): ("不明", "不明", "不明",
        "size 4096 の 4 件。日付は時計が合っていなかった値（docs/CHANGELOG.md「出所が怪しいまま取り込んだもの」）で、"
        "いつ・どのビルドで測ったか分からない。過去のベンチマークより 2〜3 割遅い食い違い（task-overhead-cause §4.6）と同じ size",
        "記録からは確かめられない。計測者の記憶か、当時の端末のログ"),
    ("calc_s1_smt-off", "all"): ("不明", "不明", "不明",
        "研究室の共用機（Xeon Silver 4214）。計測時のログなし。EPYC と同じく /usr/local に MKL・libiomp5 のビルドがある可能性",
        "calc で ldd ~/Library/plasma/bin/plasmatest と LD_DEBUG=bindings（11-10 の EPYC と同じ手順）、ファイルの日付"),
    ("calc_s2_smt-off", "all"): ("不明", "不明", "不明", "calc_s1 と同じ。2026-05〜09 と期間が長い", "calc_s1 と同じ"),
    ("dogwood_s1_smt-off", "all"): ("不明", "不明", "不明",
        "大学の機械（i7-6900K）。計測時のログなし", "dogwood で ldd と LD_DEBUG=bindings"),
    ("ryzen7-5800x_s1_smt-on", "all"): ("不明", "不明", "不明",
        "学部時代のデータ（nb 404〜512 だけ 2026-08-30〜09-01 に追加）。研究室の共用機。ビルドの記録なし",
        "ryzen で ldd と LD_DEBUG=bindings（2026-08〜09 の追加分の推定になる。学部時代の分は確かめられない）"),
    ("xeon-e3-1220v3_s1_smt-off", "all"): ("不明", "不明", "不明",
        "学部時代に計測したデータ（CHANGELOG・machines.yaml の note）。ビルドの記録なし",
        "記録からは確かめられない"),
}
HOME = ["i3-10100_s1_smt-off", "i3-10100_s1_smt-on", "i3-7100_s1_smt-off", "i3-7100_s1_smt-on",
        "i3-8100_s1_smt-off", "i5-7400_s1_smt-off", "i5-8500_s1_smt-off", "i5-9600_s1_smt-off",
        "i7-7700_s1_smt-off", "i7-7700_s1_smt-on", "ryzen5-7400f_s1_smt-off", "ryzen5-7400f_s1_smt-on"]
for c in HOME:
    JUDGE[(c, "all")] = ("libgomp", "OpenBLAS 0.3.28（自前）", "推定", SETUP + "。計測時のログなし",
                         "その機械で ldd ~/Library/plasma/bin/plasmatest（作り直していなければ）")


def dates(cfg: Path) -> list[str]:
    return sorted({m.group(1) for f in cfg.glob("*.csv") if (m := DATE_RE.search(f.name))})


def meta_runtimes(cfg: str) -> str:
    d = ROOT / "raw_data" / cfg
    metas = sorted(d.glob("*_meta.txt")) if d.is_dir() else []
    if not metas:
        return "meta なし"
    # ldd の行（「\tlibxxx.so => パス」）に出るかを数える
    found = {"libgomp": 0, "libiomp5": 0, "libmkl": 0}
    for m in metas:
        t = m.read_text(errors="replace")
        for k in found:
            if re.search(rf"^\s+{k}[\w.]*\.so\S* =>", t, re.M):
                found[k] += 1
    return f"meta {len(metas)} 個：" + "、".join(f"{k} {v}" for k, v in found.items())


def main() -> None:
    rows = []
    for cfg in sorted((ROOT / "raw" / "qr_sweep").iterdir()):
        if not cfg.is_dir():
            continue
        ds = dates(cfg)
        periods = ["2026", "2025-01-01"] if cfg.name == "epyc_s1_smt-off" else ["all"]
        for p in periods:
            sel = [d for d in ds if (p == "all") or (p == "2026" and d.startswith("2026")) or (p == "2025-01-01" and d == "20250101")]
            omp, blas, judge, basis, how = JUDGE[(cfg.name, p)]
            rows.append({"config": cfg.name, "period": p, "dates": f"{sel[0]}〜{sel[-1]}" if sel else "",
                         "n_dates": len(sel), "openmp_runtime": omp, "blas": blas, "status": judge,
                         "meta_ldd": meta_runtimes(cfg.name) if p != "2025-01-01" else "—",
                         "basis": basis, "how_to_check": how})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(f"{r['config']:28s} {r['period']:10s} {r['dates']:19s} {r['status']:5s} {r['openmp_runtime']:24s} {r['meta_ldd']}")
    print(f"→ {OUT.relative_to(ROOT)}  ({len(rows)} 行)")


if __name__ == "__main__":
    main()
