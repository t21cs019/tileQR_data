"""d（感度）：重みを中央値ではなく分布のまま入れる模擬。size 2048・4096、nb 64〜192、trace・tracetls、cp。
各 round r（1〜3）について、その回の trace の同じカーネル・同じ寸法の1回の時間から、DAG のタスクごとに無作為に1つ選ぶ
（復元抽出、乱数の種 = r）。Σ重み ÷ p はその回の comp_qr とほぼ同じになるので、待ち・DAG の外がそのまま比べられる。
出力：data/d_dist.csv（回ごと）
"""
from common import *  # noqa: F403

rows = []
for kind in KINDS:
    for s in (2048, 4096):
        for nb in (64, 96, 128, 192):
            k_, flops, _, preds = dagc.build_dag(s, nb, war=True)
            kn = np.array([DAGK[k] for k in k_])
            key = [(k, round(f)) for k, f in zip(kn, flops)]
            for r in (1, 2, 3):
                df, T = read_trace(kind, s, nb, r)
                df["d"] = df.t1 - df.t0
                pool = {(k, round(f)): g.d.to_numpy() for (k, f), g in df.groupby(["kernel", "flops"])}
                rng = np.random.default_rng(r)
                w = np.empty(len(key))
                for kk in set(key):
                    idx = np.array([i for i, x in enumerate(key) if x == kk])
                    w[idx] = rng.choice(pool[kk], size=len(idx), replace=True)
                st, fi = dagc.simulate(w, preds, p=P, policy="cp")
                comp = w.sum() / P * 1e3
                comp_qr = df.d.sum() / P * 1e3
                rows.append(dict(kind=kind, size=s, nb=nb, round=r, T_win=T * 1e3, comp_qr=comp_qr, comp_dist=comp,
                                 T_sim=fi.max() * 1e3, wait_dist=fi.max() * 1e3 - comp,
                                 rest_dist=T * 1e3 - comp_qr - (fi.max() * 1e3 - comp)))
                print(rows[-1], flush=True)
pd.DataFrame(rows).to_csv(DATA / "d_dist.csv", index=False, float_format="%.6g")
