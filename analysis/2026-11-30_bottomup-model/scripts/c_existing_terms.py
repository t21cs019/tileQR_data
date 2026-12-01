"""
c：既存のデータで、EPYC 7543・p = 32・libgomp の 15 点（size 1024〜4096 × nb 32〜192、過去の最適な ib）の
p × Time を、計算・DAG の待ち・残りに分けて、perf の内訳と突き合わせる。計測なし。

入力
  - 2026-11-24_epyc-libgomp/data/e_perf.csv（rt = gomp。perf の区分の割合と T_perf_med、3回の中央値）
  - 2026-11-24_epyc-libgomp/data/f_gomp.csv（libgomp の中の区分：ロック待ち・バリアなど。p × Time に対する %）
  - 2026-11-18_extra-time-3defs/data/s2_sim_units.csv（p = 32 の DAG の模擬、fifo、WAR あり、単位 nb³/3 flop）
定義（すべて p × Time の CPU 秒）
  u        = (nb³/3) / (A·E(nb))        単位あたりの時間（全カーネル共通の A・β）
  C_beta   = W_units·u                   β から出した計算
  C_meas   = perf の OpenBLAS の計算＋core_blas
  gamma    = C_meas / C_beta
  I_beta   = idle_units·u                DAG の模擬の待ち（β の重み）
  I_gamma  = gamma·I_beta                重みを一様に gamma 倍したときの待ち（重みが一様に伸びれば待ちも同じ比で伸びる）
  R        = pT − C_meas − I_gamma       計算と DAG の待ちで説明できない残り
perf の側
  wait_meas = libgomp のバリア（team_barrier＋barrier＋handle_tasks）＋ CPU の外（offcpu）
  lock      = libgomp のロック待ち（mutex_spin）＋ GOMP_task ＋ libgomp のその他
  table     = 共有の表（blas_alloc）
  rest      = pT − C_meas − omp − table − offcpu（カーネル・libc・plasma・shim など）
出力：data/c_existing_terms.csv
"""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parents[1] / "data"
A, BETA, P = 60.09e9, 184.3, 32

e = pd.read_csv(ROOT / "2026-11-24_epyc-libgomp/data/e_perf.csv").query("rt == 'gomp'")
f = pd.read_csv(ROOT / "2026-11-24_epyc-libgomp/data/f_gomp.csv")
s = pd.read_csv(ROOT / "2026-11-18_extra-time-3defs/data/s2_sim_units.csv").query("p == @P")
m = e.merge(f, on=["p", "size", "nb"]).merge(s[["size", "nb", "tasks", "W_units", "CP_units", "T_sim", "idle_total"]],
                                             on=["size", "nb"])
assert len(m) == 15, len(m)
rows = []
for _, r in m.iterrows():
    pT = P * r.T_perf_med
    pc = lambda x: (0.0 if pd.isna(x) else x) / 100 * pT
    u = (r.nb ** 3 / 3) / (A * r.nb / (r.nb + BETA))
    C_beta, C_meas = r.W_units * u, pc(r.blas_compute) + pc(r.core_blas)
    g = C_meas / C_beta
    I_beta = r.idle_total * u
    omp = pc(r.omp_task) + pc(r.omp_other) + pc(r.omp_wait) + pc(r.omp_fwd)
    wait_bar = pc(r.pt_team_barrier) + pc(r.pt_barrier) + pc(r.pt_handle_tasks)
    lock = pc(r.pt_mutex_spin) + pc(r.pt_GOMP_task) + pc(r.pt_other) + pc(r.pt_thread_start)
    table, off = pc(r.blas_alloc), pc(r.offcpu)
    rows.append(dict(
        size=r["size"], nb=r.nb, tasks=int(r.tasks), T_meas=r.T_perf_med, pT=pT,
        C_beta=C_beta, C_meas=C_meas, gamma=g, I_beta=I_beta, I_gamma=g * I_beta,
        T_dag_beta=r.T_sim * u, T_dag_gamma=g * r.T_sim * u,
        R=pT - C_meas - g * I_beta,
        wait_bar=wait_bar, offcpu=off, wait_meas=wait_bar + off, lock=lock, table=table,
        rest=pT - C_meas - omp - table - off,
        share_C=C_meas / pT, share_I=g * I_beta / pT, share_R=(pT - C_meas - g * I_beta) / pT,
        ratio_T_dag_beta=r.T_sim * u / r.T_perf_med, ratio_T_dag_gamma=g * r.T_sim * u / r.T_perf_med))
df = pd.DataFrame(rows).sort_values(["size", "nb"])
df.to_csv(OUT / "c_existing_terms.csv", index=False)
pd.set_option("display.width", 250)
cols = ["size", "nb", "pT", "C_beta", "C_meas", "gamma", "I_gamma", "wait_meas", "R", "lock", "table", "offcpu", "rest",
        "share_C", "share_I", "share_R", "ratio_T_dag_beta", "ratio_T_dag_gamma"]
print(df[cols].round(3).to_string(index=False))
