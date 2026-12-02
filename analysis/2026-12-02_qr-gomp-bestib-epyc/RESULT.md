# EPYC 7543（gomp）の QR を最適な ib で測った回の集計（1 回目、2026-12-02）

12-01 の qr-gomp（ib ＝ nb/4、`analysis/2026-12-02_qr-gomp-epyc`）と同じ条件・同じスクリプトで、ib だけを各 nb の最適な ib にした回。集計のスクリプトは 12-01 のもの（`a_time.py`・`b_perf.py`・`common.py`）を写し、データの場所と ib の確かめだけを替えた。

- データ：`~/Download/epyc/epyc_s1_smt-off_gomp_qr-gomp-bestib_20261202_093247/`（EPYC の REPORT.md：3.4 の確認はすべて期待どおり、344 秒）
- 計測の指示：plasma-bench `feat/qr-gomp-bestib`（6023a6c）の `scripts/hpc/epyc7543/campaigns/2026-12-02_qr-gomp/TASK_bestib.md`
- ib（`ib_bestib.txt`）：size 1024・2048 は gomp の取り直し（`epyc_s1_smt-off_gomp`）の最適な ib、**size 4096 は過去（libiomp5、`epyc_s1_smt-off`）のベンチマークの最適な ib**（16・32・48・64・64）。size 4096 は取り直しの後に gomp の最適な ib でもう一度測る（2 回目）

## 1. 結論

**(1) size 4096 の perf の内訳（p × Time に対する %、3 回の中央値。`data/b_perf.csv`）**

| nb（ib） | Time [ms]（perf） | 計算 | 確保と解放 | OpenMP（libgomp） | その他 | CPU 外 |
|---|---|---|---|---|---|---|
| 32（16） | 2161.0 | 15.8 | **15.0** | **68.0** | 0.7 | 0.6 |
| 64（32） | 339.6 | 67.2 | 12.3 | 13.9 | 3.2 | 3.2 |
| 96（48） | 220.6 | 79.2 | 3.3 | 7.0 | 6.1 | 4.0 |
| 128（64） | 194.0 | 78.9 | 1.2 | 8.8 | 6.9 | 4.2 |
| 192（64） | 182.0 | 72.4 | 0.7 | 16.4 | 6.9 | 3.7 |

差し替え（perftls）：nb 32 で確保と解放 0.5%・OpenMP 87.9%、nb 64 で 0.9%・21.5%、nb 96〜192 で 0.3〜0.5%・8.0〜17.7%

**(2) Time（stamp・tls、3 回の中央値、size 4096。`data/a_time.csv`・`a_ratio.csv`）**

| nb（ib） | stamp [ms] | tls [ms] | 表あり ÷ 差し替え | 参考：12-01（ib ＝ nb/4）の stamp [ms] |
|---|---|---|---|---|
| 32（16） | 2165.4 | 2428.9 | 0.89 | 2616.2 |
| 64（32） | 336.5 | 251.6 | 1.34 | 463.6 |
| 96（48） | 217.5 | 187.7 | 1.16 | 243.7 |
| 128（64） | 192.3 | 176.0 | 1.09 | 199.8 |
| 192（64） | 180.8 | 171.7 | 1.05 | 179.2 |

- 最適な ib にすると、確保と解放は nb 32 で 67.9 → 15.0%、nb 64 で 33.3 → 12.3%（ib ＝ nb/4 との比べ）。nb 32 は OpenMP（libgomp）が主になる（7.2 → 68.0%）。AOBA（最適な ib、nb 32 で確保と解放 2.5%・OpenMP 87.3%）に近い形
- 11-25 の epyc-libgomp（過去の PLASMA のランタイムだけを libgomp に替えた回、同じ ib）の size 4096・nb 32（確保と解放 14.0%・OpenMP 69.5%）とほぼ同じ
- 差し替えると nb 64〜192 は 1.05〜1.34 倍速いが、**nb 32 は 0.89 倍（遅くなる）**。11-24 の libiomp5 の最適な ib の回でも nb 32 は差し替えで遅くなっていた（task-overhead-cause §4.5）。理由は確かめていない

## 2. データの確認

- 360 行、exit ≠ 0 なし、trace の数え上げ 135 個すべて ok（EPYC の REPORT.md）。runs.csv の (size, nb, ib) は `ib_bestib.txt` と同じ（`a_time.py` の assert）
- perf の区間と Time のずれ（rel_err）は最大 0.32%。主スレッドの確かめはすべて True（`data/b_check.csv`）
- size 4096 では perf を付けても Time は 0.98〜1.01 倍（`a_ratio.csv` の perf_ovh・perftls_ovh）。size 1024 は 1.12〜1.41 倍遅くなる点があり（`a_over105.csv`）、割合は目安

## 3. 手順

```
cd ~/Workspace/tileQR_data
uv run python analysis/2026-12-02_qr-gomp-bestib-epyc/scripts/a_time.py
uv run python analysis/2026-12-02_qr-gomp-bestib-epyc/scripts/b_perf.py   # fig_perf_breakdown.png も
```

## 気になる点

- size 4096 の ib は過去（libiomp5）のベンチマークの最適な ib。gomp での最適な ib とは違うかもしれない（2 回目で確かめる）
- trace の集計（12-01 の c_kernel.py 以降）はしていない。スライドに要るのは perf の内訳と Time だけ
