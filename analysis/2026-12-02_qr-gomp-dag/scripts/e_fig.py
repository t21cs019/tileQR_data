"""e：図。c_points・c_decomp・c_idle・d_dist の CSV だけから描く。
色：4つの項は dataviz の参照パレットの固定順（青・橙・水色・黄）。内訳は斜線で分ける。カーネルの色は tileqr_data.style.KERNEL_COLORS。
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from tileqr_data import style
from common import *  # noqa: F403

style.use("slide")
plt.rcParams["hatch.linewidth"] = 0.8
C = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]
pts = pd.read_csv(DATA / "c_points.csv")
dec = pd.read_csv(DATA / "c_decomp.csv")
idl = pd.read_csv(DATA / "c_idle.csv")
NB4 = [64, 96, 128, 192]
KJ = {"trace": "trace（共有の表あり）", "tracetls": "tracetls（差し替え）"}

# --- 1. 分解 ---
fig, axs = plt.subplots(1, 3, figsize=(17, 5.6), gridspec_kw=dict(width_ratios=[1, 1, 1.25]))
for ax, s in zip(axs, SIZES):
    x = np.arange(len(NB4)); wd = 0.38
    for j, kind in enumerate(KINDS):
        q = dec[(dec.kind == kind) & (dec["size"] == s)].set_index("nb").loc[NB4]
        qi = idl[(idl.kind == kind) & (idl["size"] == s)].set_index("nb").loc[NB4]
        xx = x + (j - 0.5) * (wd + 0.03)
        segs = [(q.comp1, C[0], None, "1コアの計算"),
                (q.delay_kp, C[1], None, "並列の遅れ：32本同時で再現できる分"),
                (q.delay_other, C[1], "///", "並列の遅れ：残り"),
                (q.wait, C[2], None, "DAG の待ち（模擬、cp）"),
                (qi.act_head, C[3], None, "DAG の外：最初のタスクの前"),
                (qi.act_tail, C[3], "\\\\\\", "DAG の外：最後のタスクの後"),
                (q.rest - qi.act_head - qi.act_tail, C[3], "...", "DAG の外：途中の空きのうち模擬より多い分")]
        bot = np.zeros(len(NB4))
        for v, c, h, lab in segs:
            v = np.asarray(v, float)
            ax.bar(xx, v, wd, bottom=bot, color=c, hatch=h, edgecolor="white", linewidth=1.2,
                   label=lab if (s == SIZES[0] and j == 0) else None)
            bot += v
        for xi, T in zip(xx, q["T"]):
            ax.text(xi, T, f"{T:.0f}" if s > 1024 else f"{T:.1f}", ha="center", va="bottom", fontsize=10)
        for xi in xx:
            ax.text(xi, -0.015 * bot.max(), "表あり" if kind == "trace" else "tls", ha="center", va="top", fontsize=9,
                    color="#666666")
    ax.set_xticks(x); ax.set_xticklabels([f"\n nb {n}" for n in NB4])
    ax.set_title(f"size {s}" + ("（主）" if s == 4096 else ""))
    ax.set_ylabel("ms（各棒の上 ＝ 区間の長さ、3回の中央値）" if s == SIZES[0] else "")
    ax.grid(axis="x", visible=False)
fig.legend(loc="lower center", ncol=4, fontsize=11, bbox_to_anchor=(0.5, -0.08))
fig.suptitle("Time の分解（EPYC 7543・libgomp・p = 32・ib = nb/4。左 = trace、右 = tracetls）", fontsize=15)
fig.savefig(HERE / "fig_decomp.png", dpi=150, bbox_inches="tight"); plt.close(fig)

# --- 2. 実際の空きと模擬の待ち ---
fig, axs = plt.subplots(2, 2, figsize=(15, 9), sharex=True)
PH = [("head", "最初のタスクの前"), ("ramp", "始まり（本数が初めて28に届くまで）"), ("mid", "途中"),
      ("drain", "終わり（最後に28以上だった後）"), ("tail", "最後のタスクの後")]
for i, s in enumerate((2048, 4096)):
    for j, kind in enumerate(KINDS):
        ax = axs[i, j]
        q = idl[(idl.kind == kind) & (idl["size"] == s)].set_index("nb").loc[NB4]
        x = np.arange(len(NB4)); wd = 0.38
        b1 = np.zeros(len(NB4)); b2 = np.zeros(len(NB4))
        for k, (ph, lab) in enumerate(PH):
            v = q[f"act_{ph}"].to_numpy()
            ax.bar(x - 0.2, v, wd, bottom=b1, color=C[k], edgecolor="white", linewidth=1.2,
                   label=lab if (i == 0 and j == 0) else None)
            b1 += v
            if ph in ("ramp", "mid", "drain"):
                v2 = q[f"sim_{ph}"].to_numpy()
                ax.bar(x + 0.2, v2, wd, bottom=b2, color=C[k], hatch="///", edgecolor="white", linewidth=1.2)
                b2 += v2
        for xi, a, b in zip(x, b1, b2):
            ax.text(xi - 0.2, a, f"{a:.1f}", ha="center", va="bottom", fontsize=10)
            ax.text(xi + 0.2, b, f"{b:.1f}", ha="center", va="bottom", fontsize=10)
        ax.set_xticks(x); ax.set_xticklabels([f"nb {n}\n実測｜模擬" for n in NB4], fontsize=11)
        ax.set_title(f"size {s}・{KJ[kind]}", fontsize=14)
        ax.set_ylabel("空き ÷ p [ms]" if j == 0 else "")
        ax.grid(axis="x", visible=False)
fig.legend(loc="lower center", ncol=5, fontsize=11, bbox_to_anchor=(0.5, -0.04))
fig.suptitle("実際の空き（trace、左の棒）と DAG の模擬の待ち（同じ QR の中のカーネルの時間、cp、右の斜線）", fontsize=15)
fig.savefig(HERE / "fig_idle.png", dpi=150, bbox_inches="tight"); plt.close(fig)

# --- 3. 予測 ÷ 実測 ---
fig, axs = plt.subplots(1, 3, figsize=(16, 4.8), sharey=True)
L = [("r_onecore_stamp", "①1コアの時間 ÷ stamp", C[0]), ("r_trace_stamp", "②QR の中（trace）÷ stamp", C[1]),
     ("r_tracetls_tls", "③QR の中（tracetls）÷ tls", C[2])]
for ax, s in zip(axs, SIZES):
    q = pts[pts["size"] == s]
    for col, lab, c in L:
        ax.plot(q.nb, q[f"{col}_cp"], "-o", color=c, label=lab + "（cp）" if s == 1024 else None)
        ax.plot(q.nb, q[f"{col}_fifo"], "--", color=c, marker="o", mfc="white", lw=1.4,
                label=lab + "（fifo）" if s == 1024 else None)
    ax.axhline(1, color="#666666", lw=1)
    ax.axvspan(26, 38, color="#eeeeee", zorder=0)
    ax.set_xticks(NBS); ax.set_xlabel("nb（灰色の nb 32 は参考）"); ax.set_title(f"size {s}")
    ax.set_ylim(0, 1.1)
axs[0].set_ylabel("DAG の予測 ÷ 実測の Time")
fig.legend(loc="lower center", ncol=3, fontsize=11, bbox_to_anchor=(0.5, -0.14))
fig.savefig(HERE / "fig_pred_ratio.png", dpi=150, bbox_inches="tight"); plt.close(fig)

# --- 4. 並列の遅れのカーネルごと（size 4096）---
fig, axs = plt.subplots(1, 2, figsize=(13, 4.8), sharey=True)
for ax, kind in zip(axs, KINDS):
    q = dec[(dec.kind == kind) & (dec["size"] == 4096)].set_index("nb").loc[NB4]
    x = np.arange(len(NB4)); bot = np.zeros(len(NB4))
    for k in KERNELS:
        v = q[f"delay_{k}"].to_numpy()
        ax.bar(x, v, 0.6, bottom=bot, color=style.kernel_color(k), edgecolor="white", linewidth=1.2,
               label=k.upper() if kind == "trace" else None)
        bot += v
    ax.plot(x, q.delay_kp, "D", color="#191919", ms=8, label="32本同時で再現できる分（DTSMQR・DORMQR）" if kind == "trace" else None)
    ax.set_xticks(x); ax.set_xticklabels([f"nb {n}" for n in NB4]); ax.set_title(f"size 4096・{KJ[kind]}")
    ax.grid(axis="x", visible=False)
axs[0].set_ylabel("並列の遅れ（QR の中 − 1コア）÷ p [ms]")
fig.legend(loc="lower center", ncol=5, fontsize=11, bbox_to_anchor=(0.5, -0.1))
fig.savefig(HERE / "fig_delay_kernel.png", dpi=150, bbox_inches="tight"); plt.close(fig)
print("ok")
