"""c：完了条件1〜3 の表。

c_points.csv（完了条件1）：実測 Time（qr-gomp-epyc の a_time.csv の3回の中央値：stamp・tls・trace・tracetls）、
  DAG の予測（①onecore・②trace・③tracetls、cp・fifo）、予測 ÷ 実測（①は stamp と tls、②は stamp、③は tls に対して）
c_decomp.csv（完了条件2）：trace・tracetls それぞれで
  T ＝ その種類の区間の長さ（3回の中央値）
  1コアの計算 comp1 ＝ ①の Σ重み ÷ p
  並列の遅れ delay ＝ comp_qr（Σタスクの時間 ÷ p、3回の中央値）− comp1
     うち kp ＝ 32 本同時（kernel-par、K = 0、qrstep）で再現できる分：dtsmqr・dormqr の comp1 × (累積の比 − 1)。
     trace は累積 none（①②③）、tracetls は累積 tls（①②）。nb 64〜192 だけ（kernel-par は size 4096 の形・この nb だけ）
  DAG の待ち wait ＝ ②（trace）または③（tracetls）の重みの模擬の時間 − Σ重み ÷ p（cp。fifo も列に残す）
  DAG の外 rest ＝ T − comp_qr − wait
c_idle.csv（完了条件3）：実際の空き（区間の中で depth 0 のタスクを持たないスレッドの時間の合計 ÷ p）を
  head・ramp・mid・drain・tail に分け（common.busy_profile）、同じ重みの模擬（cp）の待ちの ramp・mid・drain と並べる
"""
from common import *  # noqa: F403

at = pd.read_csv(AN / "2026-12-02_qr-gomp-epyc/data/a_time.csv")
T = {(r.kind, r.size, r.nb): r.Time_med * 1e3 for r in at.itertuples()}
sim = pd.read_csv(DATA / "b_sim.csv").set_index(["size", "nb", "weights"])
runs = pd.read_csv(DATA / "a_runs.csv")
med = runs.groupby(["kind", "size", "nb"]).median(numeric_only=True)
kp = pd.read_csv(AN / "2026-12-02_kernel-par-epyc/data/c_decomp.csv").query("K == '0' or K == 0")
kp = kp[kp.K_kind.astype(str) == "0"].set_index(["kernel", "nb"])

pts = []
for s in SIZES:
    for nb in NBS:
        r = dict(size=s, nb=nb, ref=(nb == 32))
        for k in ("stamp", "tls", "trace", "tracetls"):
            r[f"T_{k}"] = T[(k, s, nb)]
        for w in ("onecore", "trace", "tracetls"):
            for pol in ("cp", "fifo"):
                r[f"P_{w}_{pol}"] = sim.loc[(s, nb, w), f"T_{pol}"]
        for pol in ("cp", "fifo"):
            r[f"r_onecore_stamp_{pol}"] = r[f"P_onecore_{pol}"] / r["T_stamp"]
            r[f"r_onecore_tls_{pol}"] = r[f"P_onecore_{pol}"] / r["T_tls"]
            r[f"r_trace_stamp_{pol}"] = r[f"P_trace_{pol}"] / r["T_stamp"]
            r[f"r_tracetls_tls_{pol}"] = r[f"P_tracetls_{pol}"] / r["T_tls"]
            r[f"r_trace_trace_{pol}"] = r[f"P_trace_{pol}"] / r["T_trace"]
            r[f"r_tracetls_tracetls_{pol}"] = r[f"P_tracetls_{pol}"] / r["T_tracetls"]
        pts.append(r)
pts = pd.DataFrame(pts)
pts.to_csv(DATA / "c_points.csv", index=False, float_format="%.6g")

dec, idl = [], []
for kind in KINDS:
    cum = "cum_none" if kind == "trace" else "cum_tls"
    for s in SIZES:
        for nb in NBS:
            m = med.loc[(kind, s, nb)]
            one = sim.loc[(s, nb, "onecore")]
            me = sim.loc[(s, nb, kind)]
            Tw = m.T_win
            r = dict(kind=kind, size=s, nb=nb, T=Tw, comp1=one.comp, comp_qr=m.comp_qr)
            r["delay"] = r["comp_qr"] - r["comp1"]
            for k in KERNELS:
                r[f"delay_{k}"] = m[f"sum_{k}"] - one[f"comp_{k}"]
            if nb >= 64:
                r["delay_kp"] = sum(one[f"comp_{k}"] * (kp.loc[(k, nb), cum] - 1) for k in ("dtsmqr", "dormqr"))
                r["delay_other"] = r["delay"] - r["delay_kp"]
            r["wait"] = me.wait_cp
            r["wait_fifo"] = me.wait_fifo
            r["rest"] = Tw - r["comp_qr"] - r["wait"]
            r["rest_fifo"] = Tw - r["comp_qr"] - r["wait_fifo"]
            r["sim_comp"] = me.comp                         # Σ中央値 ÷ p（comp_qr との差 ＝ 裾の分）
            for c in ("comp1", "delay", "wait", "rest"):
                r[f"pct_{c}"] = 100 * r[c] / Tw
            dec.append(r)
            q = dict(kind=kind, size=s, nb=nb, T=Tw, comp_qr=m.comp_qr, idle=m.idle_total)
            for k in ("head", "ramp", "mid", "drain", "tail"):
                q[f"act_{k}"] = m[f"idle_{k}"]
            q["act_inside"] = q["act_ramp"] + q["act_mid"] + q["act_drain"]
            q["act_conc"] = m.conc_mean
            q["sim_T"] = me.T_cp
            q["sim_wait"] = me.wait_cp
            for k in ("ramp", "mid", "drain"):
                q[f"sim_{k}"] = me[f"idle_{k}"]
            q["sim_conc"] = me.conc_mean
            q["ratio_inside"] = q["sim_wait"] / q["act_inside"]
            q["ratio_total"] = q["sim_wait"] / q["idle"]
            idl.append(q)
dec = pd.DataFrame(dec); dec.to_csv(DATA / "c_decomp.csv", index=False, float_format="%.6g")
idl = pd.DataFrame(idl); idl.to_csv(DATA / "c_idle.csv", index=False, float_format="%.6g")
pd.set_option("display.width", 250)
print(pts[["size", "nb", "T_stamp", "T_tls", "P_onecore_cp", "P_trace_cp", "P_tracetls_cp",
           "r_onecore_stamp_cp", "r_trace_stamp_cp", "r_tracetls_tls_cp", "r_trace_trace_cp", "r_tracetls_tracetls_cp"]].round(3).to_string(index=False))
print(dec[["kind", "size", "nb", "T", "comp1", "delay", "delay_kp", "wait", "rest", "pct_comp1", "pct_delay", "pct_wait", "pct_rest"]].round(2).to_string(index=False))
print(idl[["kind", "size", "nb", "T", "idle", "act_head", "act_ramp", "act_mid", "act_drain", "act_tail", "sim_wait", "sim_ramp", "sim_mid", "sim_drain", "ratio_inside"]].round(2).to_string(index=False))
