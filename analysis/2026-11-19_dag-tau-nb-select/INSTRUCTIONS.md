# DAG の模擬＋τ·N で nb を一発で決める（2026-11-19、司令塔からの依頼を写したもの）

作業フォルダ：~/Workspace/tileQR_data/analysis/2026-11-19_dag-tau-nb-select/（INSTRUCTIONS.md にこの依頼を写し、RESULT.md に結果を書く。commit はしない）。計測はしない（既存データと既存の模擬の結果だけ）。

## 目的
タイルサイズ nb を「一発で」決める予測として、DAG の模擬の時間 T_sim(nb) に τ·タスク数 N(nb) を足した T̂(nb) = T_sim(nb) + τ·N(nb) の argmin を使うと、今の当てはめなしのモデル（W/(p·A·E_カーネル·E_並列) の最適 nb、「予測 nb」）より良くなるかを確かめる。c0（size ごとの一定の時間）は nb によらないとして argmin には入れない（それでよいかも結論で一言）。

## 材料
- ~/Workspace/tileQR_data/analysis/2026-11-18_extra-time-3defs/（RESULT.md、data/s1_sim_units.csv・s2_sim_units.csv・dag_points.csv・f_fit.csv、scripts/）：14 CPU の T_sim と定義DAG の余分な時間（実測 − T_sim）。p = 192（不老・弐）の T_sim は 11-17 の b_sim_units.csv（~/Workspace/tileQR_data/analysis/2026-11-17_dag-parallelism/）
- ~/Workspace/tileQR_data/analysis/2026-11-18_extra-time-vs-tasks-allcpu/data/common_points.csv：14 CPU の点（excess_M・excess_K・nb_opt）
- 性能比の定義：~/Workspace/tileQR_data/analysis/2026-11-17_flow2-perf-ratio-3agg/RESULT.md（予測 nb での性能 ÷ 実測の最高）。不老・弐の集計はそこでの「速い水準」に合わせる（11-11 のスライド p.9 と同じ）
- タスク数 N(nb) の数え方は 3defs と同じものを使う

## やること
1. 機種ごと・size ごとに、次の3つの nb で性能比を出す：(i) 今のモデルの予測 nb、(ii) T̂ の argmin で τ を機種ごとに全 size の定義DAG の余分な時間から当てはめたもの（傾き1固定の当てはめ。3defs の τ を使ってよい）、(iii) τ を1つの size だけで当てはめて他の size に当てたもの（leave-one-out の逆：当てはめ1 size → 残りで評価。どの size を使っても結果をまとめる）。参考に (iv) τ = 0（T_sim の argmin だけ）
2. T̂ の argmin は、実測のある nb の格子の上で取る（模擬のある nb に限られるなら、その旨を書く）
3. 14 CPU × size の表と、機種ごとの平均・最小の性能比の表。(ii) が (i) より悪くなる機種があれば、その理由の候補（比例しない範囲で τ を当てはめた、など）を書く

## 完了条件
- RESULT.md の「1. 結論」に、(i)〜(iv) の性能比の比較（機種ごと平均・最小）と、「一発で決める」の目安になる (iii) の結果が数値で書いてある
- 使ったデータと再現のコマンドが書いてある
- 「気になる点・判断を保留したこと」に、仮定（c0 を無視、τ を足し算で入れた、模擬の仮定は 3defs と同じ）を書いてある

スライド・図で η と書かず E_カーネル・E_並列 と書く。図は要らない（作るなら1〜2枚まで）。
