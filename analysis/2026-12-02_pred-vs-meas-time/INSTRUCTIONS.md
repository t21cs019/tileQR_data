# 指示（2026-12-02、司令塔から lab-worker へ）

テーマ：pred-vs-meas-time（フォルダは analysis/2026-12-02_pred-vs-meas-time/）。計測はしない。既存のデータとモデルの式から図を作るだけ。

## 作るもの
AOBA（EPYC 7702、p = 64）と不老・弐（EPYC 9965、p = 192）の2機種について、1機種1枚の図（fig_aoba.png、fig_flow2.png、16:9）。
- 列 = size（その機種にある size をすべて）
- 上段：横軸 nb、縦軸 実行時間 [s]。実測（実線＋点）と予測（破線）。縦軸は対数でよい（不老・弐は小さい nb で実測が予測の 100 倍近くになるため）
- 下段：同じ横軸で「実測 − 予測」[s] の推移。0 の横線を入れる。値の幅が大きすぎて読めなければ symlog にし、そうしたことを RESULT.md に書く
- 予測は2本：(1) τ なしのモデル 時間 = W/(p·A·E·η理論)、(2) τ ありのモデル（＋タスク数·τ、τ = a·p、a = 0.09 µs）。式・定数は analysis/2026-11-18_flow2-tau-ap/RESULT.md 41行目付近と analysis/2026-11-10_serial-task-cost/scripts/common10.py と同じにする（W = 4/3·size³、E = nb/(nb+β)、η理論 = 1/(1+(√7.5·√p·nb/size)²)、タスク数 = N³/3 + N²/2）。下段の差も2本（モデルごと）
- 図の中で η という記号は使わない（E_カーネル・E_並列 と書く）。日本語フォントは既存のスクリプト（例：analysis/2026-11-11_flow2-curves/scripts/）と同じ方法で

## データと定数
- 不老・弐：A = 99.689、β = 123.83（analysis/2026-11-11_flow2-dtsmqr-1core/data/b_fits.csv、ib = nb/8）。実測は analysis/2026-11-11_flow2-curves/data/curves.csv の flow2 の系列（ib について最大の GFlops、速い水準）を時間に直す（時間 = W/GFlops）。5回の平均も点線で重ねてよい
- AOBA：A・β は EPYC 7702 の1コアの当てはめ値を既存の解析から探す（analysis/2026-10-27_epyc-remeasure、2026-11-10_serial-task-cost、2026-11-18_extra-time-vs-tasks あたり）。実測は nb を細かく振った既存のスイープ（性能比の図 analysis/2026-10-27_epyc-remeasure/figures/fig_perf_by_config_loao57.png の元のデータ）を使う。そのデータの OpenMP の実装（libiomp5 か libgomp か）、ib の選び方を確かめて RESULT.md に書く。もし libgomp・最適な ib の AOBA の回（analysis/2026-11-24_task-overhead-cause/data/aoba-b_s1_smt-off_tau-cause_20261201_180830/、stamp の Time、3回の中央値。size 1024〜4096 × nb 32〜192）も同じ図に点（別の色の × など）で重ねられるなら重ねる
- 使った A・β・データの場所を、図の注と RESULT.md の両方に書く

## 完了条件
- fig_aoba.png・fig_flow2.png があり、上段に実測と予測2本、下段に差2本がある
- 点の値を data/*.csv（machine, size, nb, t_meas, t_pred_notau, t_pred_tau, diff_notau, diff_tau）に出す
- 検算：不老・弐の τ なしの予測時間から出した GFlops が analysis/2026-11-11_flow2-curves/data/qr_ratio.csv の予測と一致することを assert で確かめる。τ ありの予測が 2026-11-18_flow2-tau-ap の値と一致することも確かめる（どちらも相対 1e-6 程度）
- RESULT.md に結論（各機種で、予測が実測より短い／長い nb の範囲、差が最大の所）を数行で書く

コミットはしない。
