"""
h：図 fig_dag_vs_meas_beta.png（g の図に、β だけのモデルの予測を3本目の棒として足す。g の出力は変えない）。
  β の予測：DAG の模擬（p = 32、WAR あり）の重み ＝ カーネルの演算量 /(A·E(nb))。A = 60.09 GFlops、β = 184.3（DTSMQR の1コア）。
  perf の値は使わない。各カーネルの速さは同じで、時間は演算量の比（4・6・6・12）。
  取る順はタスクの実行シミュレータ（~/Download/タイルQR 実行シミュレータ.html）と同じ「クリティカルパスの残りが長い順」（policy='cp'）。
  fifo の値も CSV に残す
以下は g の説明：
g：図 fig_dag_vs_meas.png。EPYC 7543・p = 32・libgomp の nb ≥ 64 の 12 点で、
実測の内訳（perf、壁の時間に直した値 ＝ CPU 秒 ÷ p）と、DAG の模擬の予測（f の K：カーネルごとの重み）を並べる。
  実測の棒：計算 C_meas／DAG が予測した待ち（K の待ち。実測の待ちを上限）／DAG を超える待ち（バリア＋CPU の外の残り）
           ／ロック・共有の表／その他（カーネル・libc・plasma など。タイル形式への変換を含む）
  予測の棒：計算（C_meas と同じ）＋ DAG の待ち（p·T_K − C_meas）。黒い横線は U（一様）の予測
下段：実測 − 予測（K・U）の差 [ms] を nb ごとに。nb によらない時間なら横ばいになる
入力：data/c_existing_terms.csv、data/f_dag_kernel_weights.csv
配色は 11-24 の b_fig.py と同じ（dataviz の既定の categorical と灰色）
"""
import sys
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "2026-11-17_dag-parallelism/scripts"))
import common as dc  # noqa
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parents[1]
P = 32
plt.rcParams["font.family"] = ["Noto Sans CJK JP", "DejaVu Sans"]
INK, INK2, MUTED, GRID, AXIS, SURF = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7", "#fcfcfb"
BLUE, ORANGE, AQUA, YELLOW, GRAY = "#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#b5b3ab"

c = pd.read_csv(HERE / "data/c_existing_terms.csv").query("nb >= 64")
f = pd.read_csv(HERE / "data/f_dag_kernel_weights.csv")
m = c.merge(f[["size", "nb", "T_U", "T_K"]], on=["size", "nb"])
ms = lambda cpu_s: cpu_s / P * 1e3
rows = []
for _, r in m.iterrows():
    idle_K = P * r.T_K - r.C_meas
    dag_wait = min(idle_K, r.wait_meas)
    rows.append(dict(size=int(r["size"]), nb=int(r.nb), T=r.T_meas * 1e3, TK=r.T_K * 1e3, TU=r.T_U * 1e3,
                     comp=ms(r.C_meas), dagw=ms(dag_wait), xw=ms(r.wait_meas - dag_wait),
                     lt=ms(r.lock + r.table), rest=ms(r.rest), predw=ms(idle_K)))
d = pd.DataFrame(rows)
A, BETA = 60.09, 184.3
for i, r in d.iterrows():
    kind, fl, by, pr = dc.build_dag(r["size"], r.nb)
    w = dc.weights(fl, by, r.nb, A, BETA)
    for pol in ("cp", "fifo"):
        st, fi = dc.simulate(w, pr, p=P, policy=pol)
        d.loc[i, f"TB_{pol}"] = fi.max() * 1e3
    d.loc[i, "compB"] = w.sum() / P * 1e3
d["waitB"] = d["TB_cp"] - d["compB"]
d["TB"] = d["TB_cp"]
d["gapB"] = d["T"] - d["TB"]
d["gapK"], d["gapU"] = d["T"] - d["TK"], d["T"] - d["TU"]
d.round(2).to_csv(HERE / "data/h_dag_vs_meas_beta.csv", index=False)

CAT = [("comp", "計算（perf）", BLUE), ("dagw", "待ち：DAG が予測した分", AQUA), ("xw", "待ち：DAG を超える分（バリア・CPU の外）", YELLOW),
       ("lt", "ロック・共有の表", ORANGE), ("rest", "その他（タイル形式への変換など）", GRAY)]


def style(ax):
    ax.set_facecolor(SURF)
    for k in ("top", "right"):
        ax.spines[k].set_visible(False)
    for k in ("left", "bottom"):
        ax.spines[k].set_color(AXIS)
    ax.tick_params(colors=MUTED, labelsize=8)
    ax.grid(axis="y", color=GRID, lw=0.6)
    ax.set_axisbelow(True)


sizes, nbs = (1024, 2048, 4096), (64, 96, 128, 192)
fig = plt.figure(figsize=(13, 8.2), facecolor=SURF)
gs = fig.add_gridspec(2, 3, height_ratios=[2.2, 1], hspace=0.45, wspace=0.18, top=0.86)
for j, s in enumerate(sizes):
    ax = fig.add_subplot(gs[0, j])
    style(ax)
    ds = d[d["size"] == s].set_index("nb")
    for i, nb in enumerate(nbs):
        r = ds.loc[nb]
        x0, x1, x2 = i - 0.28, i, i + 0.28
        b = 0
        for k, lab, col in CAT:
            ax.bar(x0, r[k], bottom=b, width=0.26, color=col, edgecolor=SURF, linewidth=1.2,
                   label=lab if (j, i) == (0, 0) else None)
            b += r[k]
        ax.bar(x1, r.comp, width=0.26, color=BLUE, edgecolor=SURF, linewidth=1.2)
        ax.bar(x1, r.predw, bottom=r.comp, width=0.26, color=AQUA, edgecolor=SURF, linewidth=1.2, hatch="///")
        ax.hlines(r.TU, x1 - 0.13, x1 + 0.13, color=INK, lw=1.4, label="DAG の予測 U（一様）" if (j, i) == (0, 0) else None)
        ax.text(x0, r["T"], f"{r['T']:.0f}", ha="center", va="bottom", fontsize=7, color=INK2)
        ax.text(x1, r.TK, f"{r.TK:.0f}\n({r.TK / r['T']:.0%})", ha="center", va="bottom", fontsize=6.5, color=INK2)
        ax.bar(x2, r.compB, width=0.26, color=BLUE, alpha=0.45, edgecolor=SURF, linewidth=1.2,
               label="β のモデルの計算（演算量 /(A·E)）" if (j, i) == (0, 0) else None)
        ax.bar(x2, r.waitB, bottom=r.compB, width=0.26, color=AQUA, alpha=0.45, edgecolor=SURF, linewidth=1.2, hatch="...",
               label="β のモデルの待ち（DAG の模擬）" if (j, i) == (0, 0) else None)
        ax.text(x2, r.TB, f"{r.TB:.0f}\n({r.TB / r['T']:.0%})", ha="center", va="bottom", fontsize=6.5, color=INK2)
    ax.set_xticks([i + dx for i in range(len(nbs)) for dx in (-0.28, 0, 0.28)],
                  [t for _ in nbs for t in ("実測", "K", "β")], fontsize=7)
    for i, nb in enumerate(nbs):
        ax.text(i, -0.11, f"nb {nb}", transform=ax.get_xaxis_transform(), ha="center", fontsize=8, color=INK)
    ax.set_ylim(0, max(ds["T"].max(), ds["TB"].max()) * 1.18)
    ax.set_title(f"size {s}", fontsize=10, color=INK)
    if j == 0:
        ax.set_ylabel("壁の時間に直した内訳 [ms]", fontsize=9, color=INK2)
# 予測の斜線の凡例
from matplotlib.patches import Patch
h, l = fig.axes[0].get_legend_handles_labels()
h.insert(2, Patch(facecolor=AQUA, edgecolor=SURF, hatch="///"))
l.insert(2, "予測の棒の待ち（DAG の模擬 K の待ち）")
fig.legend(h, l, loc="upper center", bbox_to_anchor=(0.5, 0.965), ncol=4, fontsize=7.5, frameon=False)

ax = fig.add_subplot(gs[1, :])
style(ax)
for s, col in zip(sizes, (BLUE, ORANGE, AQUA)):
    ds = d[d["size"] == s]
    ax.plot(ds["nb"], ds["gapK"], color=col, lw=2, marker="o", ms=5, label=f"size {s}：実測 − 予測 K")
    ax.plot(ds["nb"], ds["gapU"], color=col, lw=1.2, ls="--", marker="o", ms=3, alpha=0.7, label=f"size {s}：実測 − 予測 U")
    ax.plot(ds["nb"], ds["gapB"], color=col, lw=1.2, ls=":", marker="s", ms=4, label=f"size {s}：実測 − β のモデル")
ax.set_xticks(nbs)
ax.set_xlabel("nb", fontsize=9, color=INK2)
ax.set_ylabel("実測 − 予測 [ms]", fontsize=9, color=INK2)
ax.axhline(0, color=AXIS, lw=0.8)
ax.legend(fontsize=7.5, frameon=False, ncol=3, loc="upper right")
ax.set_title("DAG の模擬で足りない時間（実測 − 予測）。実線 K、破線 U、点線 β のモデル（perf を使わない）", fontsize=9, color=INK)

fig.suptitle("EPYC 7543・p = 32・libgomp：実測の内訳（左）・DAG の模擬 K（中、計算は perf）・β だけのモデル（右、計算は演算量 /(A·E)、取る順は HTML と同じ）。棒の上は Time [ms]、括弧は予測 ÷ 実測",
             fontsize=10, color=INK, y=0.995)
fig.savefig(HERE / "fig_dag_vs_meas_beta.png", dpi=150, bbox_inches="tight")
print(d[["size","nb","T","TK","TU","TB_cp","TB_fifo","compB","waitB","gapB"]].round(1).to_string(index=False))
