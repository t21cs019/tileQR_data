# EPYC 7543 gomp の4カーネル1コア計測の集計（2026-12-01）

司令塔から lab-worker に任された作業。受け取ったとおりに写す。

---

EPYC 7543 で gomp（GCC で作り直した PLASMA 548e0bd ＋ ~/Library/openblas 0.3.28 libgomp）を使い、4つのカーネルを1コアで測った結果の集計をお願いします。

## データ（devbox-lab に展開済み。読むだけ）
~/Download/epyc/kernel-bench_epyc7543_20261201/
- kernel-bench_20261201_005406/ … 本番。REPORT.md・meta.txt・run.log・clock.txt・timer.txt があります
  - summary_<kernel>_r<1..5>.csv（見出し: kernel,nb,ib,size,n_it,mode,trans,init,mean,median,min,max。1ファイル 4084 点。size 4096、nb 32〜512・ib 4〜nb をどちらも 4 刻み、N_IT 50、方法 B＝毎回タイルを元に戻し、1回ずつ測る）
  - raw_<kernel>_r<rep>.csv.gz（見出しなし: kernel,nb,ib,mode,trans,init,it,time）
  - check_*.csv（nb {32,64,…,512} の確かめ。dtsmqr は A_T_qr・A_N_random・B_N_random、dormqr は A_T_qr。方法 A＝50 回続けて測る、NoFlush と同じ）。本番 summary は B・T・qr
- kernel-bench_20261201_003541/ … 時間の見積もり（STEP 32）。参考
- check・verify・build のログ
測り方のコード：~/Workspace/plasma-bench の feat/kernel-bench ブランチ、native/kernel_bench/kernel_bench.c、scripts/hpc/epyc7543/campaigns/2026-12-01_kernel-bench/（TASK.md・4_sweep.sh）

## 置き場所
~/Workspace/tileQR_data/analysis/2026-12-01_kernel-bench-epyc-gomp/（INSTRUCTIONS.md にこの依頼の目的と完了条件を写してから始める。データは data/ に必要なものをコピー。構成名は epyc_s1_smt-off_gomp とし、過去の iomp のデータとは混ぜない）。git の commit はしない。

## やること
1. 4つのカーネルそれぞれについて、(nb, ib) ごとに 5 回（r1〜r5）の median を集め、代表値（5 回の median の中央値）と回のばらつき（最大/最小 など）を表にする。GFLOP/s も出す。flop 数は PLASMA/LAPACK の標準の式を使い、使った式を RESULT.md に書く（DTSMQR は過去の解析と同じ式。tileQR_data の過去の DTSMQR 1コア解析・β を求めたスクリプトを探して合わせる）
2. 各カーネル・各 nb で最も速い ib（best ib）と、その時間・GFLOP/s の表と図（nb を横軸、4 カーネル）
3. 過去と同じやり方で、DTSMQR の best ib の性能から A と β（E_カーネル＝nb/(nb+β)）を当てはめる。ほかの3カーネルにも同じ形を当てはめた値を参考として出す。過去の EPYC の値（iomp・NoFlush：A=60.09、β=184.3）は「参考・別の構成」として並べるだけ
4. 確かめ：check の方法 A と、本番の方法 B（同じ nb・ib・trans・init）の比を nb ごとに出す。dtsmqr は B_N_random と A_N_random も比べる。差が数 % を超えるところがあれば書く
5. mean と median の差、min との差（外れ値の多さ）を、カーネルごとに要約する

解釈（なぜ速い・遅いか）は書かなくてよい。数値と図だけ。RESULT.md は「## 1. 結論」と「## 気になる点・判断を保留したこと」の節を必ず置く（司令塔は /review でこの2つだけ読む）。判断が必要なことは「判断が要る：」で始める。

## 完了条件
- 4 カーネルの best ib の表（nb ごとの時間・GFLOP/s）と図がある
- DTSMQR の A・β の値（gomp）と、当てはめの範囲・方法が書いてある
- 方法 A と B の比が、確かめの4組について nb ごとに表になっている
- r1〜r5 のばらつきの要約がある
