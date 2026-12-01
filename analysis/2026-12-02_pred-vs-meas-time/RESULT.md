# 実行時間の実測と予測（τ なし・τ あり）を nb ごとに並べる（2026-12-02）

## 1. 結論

図：`fig_aoba.png`（AOBA-B、EPYC 7702、p = 64、size 1024〜16384）、`fig_flow2.png`（不老・弐、EPYC 9965、p = 192、size 1024〜8192）。上段に実測と予測2本（対数）、下段に「実測 − 予測」2本（**symlog**。値の幅が size の中で3〜5桁あり、線形では大きい nb の差が 0 に潰れるため。±linthresh の内側（灰色の帯）は線形、linthresh は size ごとに実測の最短時間の 1/10 を 10 のべきに切り下げた値）。点の値は `data/a_points.csv`、下の表は `data/c_summary.csv`。

**AOBA（スイープ、τ = 0.09 × 64 = 5.76 µs）**
- τ なし：予測は**ほぼ全域で実測より短い**。長いのは size 1024 の nb 376〜508 だけ（差は −0.009 s まで）。差が最大なのはどの size も nb 32（実測の 92〜93% が予測の外。size 16384 で 158 s）。実測の最適 nb でも予測は 29〜71% 短い
- τ あり：**小さい nb で予測が実測より長くなる**（size 1024：nb 32〜36、2048：32〜64、4096：32〜100、8192：32〜104、16384：32〜112）。それより大きい nb では予測が短い（size 1024 は nb 376〜508 でまた長い）。差（絶対値）が最大なのはどの size も nb 32 で、予測が長すぎる側（実測の 32〜59%。size 16384 で −100 s）。実測の最適 nb では予測が 25〜59% 短い
- libgomp・最適な ib の 12-01 の回（×）は、スイープの実測と同じ nb で 0.96〜1.12 倍（中央値 1.01）で、どちらの差の形も変わらない

**不老・弐（速い水準、τ = 0.09 × 192 = 17.28 µs）**
- τ なし：**全 size・全 nb で予測が実測より短い**。差が最大なのはどの size も nb 32（実測の 99.9%。実測 ÷ 予測は 675〜917 倍。size 8192 で 146 s）。実測の最適 nb で予測は 38〜68% 短い
- τ あり：予測が長いのは size 4096 の nb 136〜176 と size 8192 の nb 120〜216 だけ（size 1024・2048 はどの nb でも短い）。差が最大なのはどの size も nb 32 で、予測が短い側（実測の 33〜66%。size 8192 で 49 s）。実測の最適 nb で予測は 16〜60% 短い（11-18 の「14〜60% 短い」と同じ。§3）

| 機種 | size | 実測の最適 nb | 予測が実測より長い nb：τ なし | τ あり | 差が最大の nb（差 [s]、÷実測）τ なし | τ あり |
|---|---|---|---|---|---|---|
| AOBA | 1024 | 96 | 376–508 | 32–36、376–508 | 32（0.049、0.92） | 32（−0.017、−0.32） |
| AOBA | 2048 | 124 | なし | 32–64 | 32（0.34、0.93） | 32（−0.18、−0.48） |
| AOBA | 4096 | 196 | なし | 32–100 | 32（2.57、0.93） | 32（−1.50、−0.54） |
| AOBA | 8192 | 328 | なし | 32–104 | 32（20.0、0.93） | 32（−12.4、−0.58） |
| AOBA | 16384 | 432 | なし | 32–112 | 32（158、0.93） | 32（−100、−0.59） |
| 不老・弐 | 1024 | 176 | なし | なし | 32（0.59、1.00） | 32（0.39、0.66） |
| 不老・弐 | 2048 | 208 | なし | なし | 32（3.53、1.00） | 32（1.99、0.56） |
| 不老・弐 | 4096 | 220 | なし | 136–176 | 32（23.2、1.00） | 32（11.0、0.47） |
| 不老・弐 | 8192 | 400 | なし | 120–216 | 32（146、1.00） | 32（49.0、0.33） |

（nb の格子は 32〜512。AOBA の 8192・16384 と不老・弐の 8192 は 8 刻み、ほかは 4 刻み。「÷実測」は (実測 − 予測)/実測）

完了条件：1 図2枚（上段 実測＋予測2本、下段 差2本）あり／2 `data/a_points.csv` に指定の列（＋ `source` 列）／3 検算は assert で通った（ただし丸めのため相対 1e-6 ではなく、§3 の精度。「気になる点」）／4 上のとおり。

## 2. データの確認

- **AOBA の A・β**：A = 53.15 GFlops、β = 186.6（`analysis/2026-10-27_gen4-kernel-term/data/eta_eff.csv` の aoba-b_s1_smt-off の A_k・beta_k。EPYC 7702 の1コア DTSMQR、ib = nb/8 の断面の当てはめ。`2026-11-10_serial-task-cost/scripts/common10.py` の load_s1 と `2026-11-18_extra-time-vs-tasks` が使う値と同じ）
- **AOBA の実測（スイープ）**：`raw/qr_sweep/aoba-b_s1_smt-off/`（25 ファイル、threads = 64、2026-09-05〜06 計測）。読み込みは `tileqr_data.kurzak.load_qr_curves`（`fig_perf_by_config_loao57.png` の元 `2026-10-27_epyc-remeasure/scripts/common.py` の load_curves と同じ）。手順：同じ (ノード, nb, ib) の反復を平均 → **各 nb で ib について最大**（ib の格子は 8 刻みで 8〜nb/2。例：nb 32 は ib 8・16、nb 64 は 8〜32）→ ノード間で平均。nb 32〜512 の 485 点。eta_eff.csv の G と相対 4.4e-4 以内（eta_eff.csv は4桁に丸めた値）
- **AOBA スイープの OpenMP は libgomp（推定）**：`spec/machines.yaml` の aoba-b_s1_smt-off（434〜451 行）に `openmp_runtime: libgomp`（GCC 8.5）、OpenBLAS 0.3.28（USE_OPENMP、ZEN）、`status: inferred`、`check: 推定のまま`。根拠は plasmatest と OpenBLAS のビルド日時が計測より前であること（`analysis/2026-12-01_runtime-check/RESULT.md`）。libiomp5 ではない
- **AOBA の 12-01 の回（×）**：`analysis/2026-11-24_task-overhead-cause/data/aoba-b_s1_smt-off_tau-cause_20261201_180830/runs.csv` の kind = stamp の Time_sec、各 (size, nb) で3回の中央値（15 点、すべて3回、exit 0、threads 64）。meta.txt で libgomp（`/usr/lib64/libgomp.so.1`）を確認。ib は回ごとの最適な値（例：4096 で nb 32→16、64→32、96→48、128→40、192→48）
- **不老・弐**：A = 99.689、β = 123.83（`analysis/2026-11-11_flow2-dtsmqr-1core/data/b_fits.csv` の ib = nb/8・mean5）。実測は `analysis/2026-11-11_flow2-curves/data/curves.csv` の `flow2 p=192 base`（速い水準）と `flow2 p=192 mean`（5回の平均、図の点線）。各 424 点。時間 = W/GFlops。base は `2026-11-17_flow2-perf-ratio-3agg/data/a_curves.csv` の fast と相対 3.2e-5 以内（丸め）
- 式は `common.py`。`2026-11-10_serial-task-cost/scripts/common10.py` の _derive と同じ（W、タスク数、E_並列 の c = √7.5・k = 2）

## 3. 手順と検算

- `scripts/a_points.py` → `data/a_points.csv`（machine, source, size, nb, t_meas, t_pred_notau, t_pred_tau, diff_notau, diff_tau。source は sweep・gomp_bestib_1201・fast・mean5）。検算もここで assert
- `scripts/b_fig.py` → `fig_aoba.png`・`fig_flow2.png`
- `scripts/c_summary.py` → `data/c_summary.csv`（§1 の表）
- 実行：`cd ~/Workspace/tileQR_data && uv run python analysis/2026-12-02_pred-vs-meas-time/scripts/a_points.py`（b、c も同じ）

検算の結果：

1. **qr_ratio.csv**：`2026-11-11_flow2-curves/scripts/qr_ratio.py` は **A = 99.7**（99.689 ではない）で pred を出している。そこで τ なしの GFlops を 99.7/99.689 倍してから比べた。qr_ratio.py の `pred()` を読み込んで直接比べると相対 6.7e-16、qr_ratio.csv（`%.5g` で保存）と比べると相対 4.5e-5（丸めの範囲）。A = 99.689 のまま比べると相対 1.5e-4 ずれる
2. **tau-ap**：`2026-11-18_flow2-tau-ap` は **τ = 17.3 µs**（a·p = 17.28 を丸めた値）。τ = 17.3 で予測すると、summary.csv の fast の nb_pred（148・200・264・352）と nb_obs が4 size とも一致し、t_err_at_obsopt（`%.4g` で保存）と相対 2.6e-4 以内。図と CSV の τ ありは指示どおり τ = a·p = 17.28 µs で、17.3 との予測時間の差は相対 1.2e-3 以下

## 気になる点・判断を保留したこと

- 検算の「相対 1e-6 程度」は、比べる相手の CSV が `%.5g`・`%.4g` で丸めてあるため満たせない。式が同じことは、丸めのない `qr_ratio.pred()` との比較（6.7e-16）で確かめた。tau-ap はスクリプトが関数を持たないので CSV（相対 2.6e-4）だけ
- 資料の間で A と τ が少し違う：不老・弐の A は 11-11 の qr_ratio.py が 99.7、b_fits.csv が 99.689。τ は 11-18 が 17.3、a·p そのままは 17.28。この図は指示どおり 99.689 と 17.28 を使った。結論（範囲・最大の位置）は変わらない
- 指示の「不老・弐は小さい nb で実測が予測の 100 倍近く」は、τ なしの予測では nb 32 で **675〜917 倍**（100 倍よりずっと大きい）。τ ありでは 1.9〜3.2 倍
- AOBA の A・β の当てはめは ib = nb/8 の DTSMQR、QR の実測は ib について最大。AOBA の τ ありで小さい nb の予測が長すぎる（予測 ÷ 実測の最大は size ごとに 1.32〜1.68 倍、nb 32 の差 ÷ 実測は −0.32〜−0.59）のは、τ = a·p = 5.76 µs が AOBA の小さい nb には大きすぎることを示す。12-01 の解析（task-overhead-cause §5.1.8）の τ 4.55 µs（size 4096、nb 32 と 192 の2点）とも差がある。解釈はしていない
- AOBA スイープの OpenMP が libgomp なのは `machines.yaml` の推定（status: inferred）で、計測時の ldd の記録ではない

## 追加（2026-12-02）：確定したモデルでの図

モデルは `analysis/2026-12-02_beta-tau-model/RESULT.md` §1 で確定したもの（ゼミで確認する案）。図：`fig_aoba_v2.png`、`fig_flow2_v2.png`（上の 12-02 の図・節は書き換えていない）。

**12-02 の図との違い**

- τ = a·p の a：0.09 → **0.055 µs**（AOBA 3.52 µs、不老・弐 10.56 µs）
- 線を 1 本追加：**当てはめ（τ あり ＋ c0）**。c0(size) は a を固定して size ごとに当てはめた（重みつき最小二乗、残差 ÷ 実測時間）。予測ではない
- タスク数：N³/3 + N²/2 → **N³/3 + N²/2 + N/6**
- 実測：AOBA は 12-02 に直した集計（全回を (nb, ib) ごとに平均 → ib 最大、`kurzak.load_qr_curves`）、不老・弐は**各点の最大**（`analysis/2026-12-02_trial-aggregation-check/data/e_flow2_curves.csv`。点線は 5 回の平均）
- β・A：ib = nb/8・size 間の平均（AOBA 186.55・53.145、不老・弐 123.83・99.689。12-02 の 186.6・53.15 は丸めた値）
- 12-01 の libgomp の回（×）は描かない（ユーザーの指示）。EPYC 7543 は入れない（gomp のスイープが届いてから）

**size ごとのまとめ**（`data/v2_summary.csv`。「予測の nb」＝予測時間が最小の nb、性能比＝実測（予測の nb）÷ 実測の最高）

| 機種 | size | 実測の最適 nb | 予測の nb・性能比：τ なし | τ あり | 実測の最適 nb での 予測÷実測 − 1：τ なし | τ あり | τ あり＋c0 | c0 [ms] |
|---|---|---|---|---|---|---|---|---|
| AOBA | 1024 | 96 | 40・0.565 | 92・0.988 | −72% | −65% | −18% | 10.6 |
| AOBA | 2048 | 136 | 72・0.868 | 124・0.987 | −58% | −51% | −2% | 28.7 |
| AOBA | 4096 | 196 | 124・0.853 | 176・0.976 | −40% | −34% | +3% | 66.2 |
| AOBA | 8192 | 328 | 208・0.888 | 256・0.921 | −29% | −27% | +4% | 256 |
| AOBA | 16384 | 472 | 344・0.967 | 384・0.988 | −30% | −29% | +6% | 1678 |
| 不老・弐 | 1024 | 176 | 32・0.020 | 136・0.912 | −65% | −60% | −3% | 9.09 |
| 不老・弐 | 2048 | 172 | 40・0.014 | 180・0.962 | −65% | −45% | +1% | 15.1 |
| 不老・弐 | 4096 | 196 | 72・0.030 | 240・0.914 | −63% | −26% | +10% | 32.7 |
| 不老・弐 | 8192 | 400 | 128・0.201 | 320・0.978 | −36% | −26% | +6% | 112 |

- **τ あり（予測、c0 なし）**：AOBA では小さい nb で予測が長すぎる形がほぼ消えた（予測が実測より長いのは size 4096 の nb 40〜72、8192・16384 の nb 64 の 1 点、1024 の nb 376〜508 だけ。12-02 は nb 32〜112）。全体では予測は実測より短い（全 nb の |誤差| の中央値 26〜31%）。不老・弐はどの nb でも予測が短く、差が最大なのはどの size も nb 32（実測の 75〜85%）
- **τ あり＋c0（当てはめ）**：全 nb の |誤差| の中央値は AOBA 2.2〜18%（size 1024 が最大）、不老・弐 4.6〜17%（1024 が最大）。AOBA の size 1024 は大きい nb（264〜512）で当てはめが実測より長く、不老・弐は nb 32 付近で実測の 75〜83% が当てはめの外に残る（τ = 10.56 µs が不老・弐の小さい nb には小さすぎる）
- 予測の nb は c0 の有無で変わらない（c0 は size ごとの定数）

**手順**

```
cd ~/Workspace/tileQR_data
uv run python analysis/2026-12-02_pred-vs-meas-time/scripts/v2_points.py   # data/v2_points.csv、v2_c0.csv（検算：τ なしは 12-02 の式と一致）
uv run python analysis/2026-12-02_pred-vs-meas-time/scripts/v2_fig.py      # fig_aoba_v2.png、fig_flow2_v2.png
uv run python analysis/2026-12-02_pred-vs-meas-time/scripts/v2_summary.py  # data/v2_summary.csv
```
