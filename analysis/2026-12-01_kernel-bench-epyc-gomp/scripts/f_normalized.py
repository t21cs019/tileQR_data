"""f：best ib の時間を演算量の比で DTSMQR にそろえ、カーネルごとの遅さを比べる（12-01、ユーザーの依頼で追加）。
演算量の比 DGEQRT : DTSQRT : DORMQR : DTSMQR = 4/3 : 2 : 2 : 4（common.FLOP_COEF、ib によらない主要項）。
  そろえた時間 = t_best × (4 / 係数)   … そのカーネルが DTSMQR と同じ演算量をこなしたら何秒かかるか
  遅さの比     = そろえた時間 / DTSMQR の t_best = DTSMQR の GFLOP/s / そのカーネルの GFLOP/s
入力 data/b_bestib.csv。出力 data/f_normalized.csv、fig_bestib_normalized.png"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd

from common import DATA, FLOP_COEF, KERNELS, OUT, setup_plot  # noqa: E402

bi = pd.read_csv(DATA / "b_bestib.csv")
ref = bi[bi.kernel == "dtsmqr"].set_index("nb").t_best
bi["t_norm"] = bi.t_best * FLOP_COEF["dtsmqr"] / bi.kernel.map(FLOP_COEF)
bi["slow_ratio"] = bi.t_norm / bi.nb.map(ref)
bi[["kernel", "nb", "best_ib", "t_best", "t_norm", "slow_ratio"]].to_csv(DATA / "f_normalized.csv", index=False, float_format="%.6g")

for k in KERNELS:
    s = bi[bi.kernel == k]
    print(f"{k}: 遅さの比 中央 {s.slow_ratio.median():.2f}、nb>=64 の範囲 {s[s.nb >= 64].slow_ratio.min():.2f}〜{s[s.nb >= 64].slow_ratio.max():.2f}")
print(bi[bi.nb.isin([32, 64, 128, 192, 256, 384, 504, 512])].pivot(index="nb", columns="kernel", values="slow_ratio").round(2).to_string())

plt = setup_plot()
fig, axs = plt.subplots(1, 2, figsize=(12, 4.6))
col = {"dgeqrt": "#1f77b4", "dtsqrt": "#ff7f0e", "dormqr": "#2ca02c", "dtsmqr": "#d62728"}
lab = {k: f"{k}（×{4 / c:g}）" for k, c in FLOP_COEF.items()}
for k in KERNELS:
    s = bi[bi.kernel == k]
    axs[0].plot(s.nb, s.t_norm * 1e6, ".-", ms=3, lw=0.8, color=col[k], label=lab[k])
    axs[1].plot(s.nb, s.slow_ratio, ".-", ms=3, lw=0.8, color=col[k], label=k)
axs[0].set(xlabel="nb", ylabel="そろえた時間 [µs]（t_best × 4/演算量の係数）", yscale="log",
           title="DTSMQR と同じ演算量にそろえた時間（best ib）")
axs[1].axhline(1, color="gray", lw=0.8)
axs[1].set(xlabel="nb", ylabel="DTSMQR に対する遅さ（そろえた時間の比）",
           title="遅さの比 ＝ DTSMQR の GFLOP/s ÷ 各カーネルの GFLOP/s")
for a in axs:
    a.grid(alpha=0.3, which="both")
    a.legend(fontsize=8)
fig.suptitle("EPYC 7543 gomp（epyc_s1_smt-off_gomp）、1コア、size 4096、方法 B・T・qr、best ib（ib 4〜nb/2）。演算量の比 4/3 : 2 : 2 : 4", fontsize=10)
fig.tight_layout()
fig.savefig(OUT / "fig_bestib_normalized.png")
