# REPORT：EPYC 7543 libgomp-ab（2026-11-24_libgomp-ab）

EPYC 7543 の Claude Code が書いた。数字は写しただけで、解釈はしていない。

## preflight

preflight は 2 回流した。

- 1 回目 `results/preflight_libgomp-ab_20261125_004819`：スクリプトの不具合が 2 つあり、6 節と 5 節が期待と違った（下の「直したスクリプト」）。止める条件に見えたのは数え方のせいだった。
- 2 回目 `results/preflight_libgomp-ab_20261125_004933`：直したあと。どの行も期待どおりだった。

| 節 | 期待どおりか | 中身（2 回目） |
|---|---|---|
| 1. 他のジョブ | ○ | `other_users_cpu_pct=0` |
| 3. ライブラリ | ○ | `OpenBLAS 0.3.30.dev NO_AFFINITY USE_OPENMP ZEN MAX_THREADS=32`。libplasma は `/usr/local/lib`。ldd に libiomp5（`/opt/intel/oneapi/compiler/2025.2/lib`）と libgomp（`/lib/x86_64-linux-gnu`、libgomp1 12.3.0-1ubuntu1~22.04.3）の両方がある |
| 4. gompfwd.so | ○ | 参照 20 個、中継 20 個、`libgomp に無い 0 個`、`ok:`（md5 3449772d611438ccff901cc3e770ab05） |
| 5. iomp | ○ | plasma・OpenBLAS・plasmatest から libgomp に結び付いた名前は空。OpenBLAS の `omp_*`（4 個）は libiomp5 に結び付く |
| 5. gompnaive | ○（想定どおり） | libplasma（5）・core_blas（2）・plasmatest（2）は libiomp5 のまま。libopenblas（8）は libgomp |
| 5. gomp | ○ | libiomp5 に結び付いた名前は空。libplasma 5・core_blas 2・plasmatest 2・libopenblas 4 は、どれも `gompfwd.so` に結び付く |
| 6. 実行中のプロセス | ○ | iomp・gomp とも `threads=32`、`distinct_cpus=32`（スレッド i が CPU i）。gomp の OMP_DISPLAY_AFFINITY も thread i → cpus i（0〜31） |
| 7. 検算 | ○ | iomp・gomp とも `pass 4.09e-18`、`All tests passed` |
| 8. obshim | ○ | iomp・gomp とも `stamps=2`、`n_alloc=108160` |
| 9. libgomp の機械語 | ○（debug のシンボルは取れず） | `libgomp.dis.gz` 49221 行。futex 42、lock cmpxchg 185、pause 170。`debuginfod-find` がこの計算機に無い |
| 2'. perf --call-graph | ○ | `perf record exit=0`、試料 722、枠の行 6379 |
| 10. 自前ビルド | 記録だけ | ~/Library/openblas は 0.3.28、~/Library/plasma/lib の md5 は /usr/local/lib のものと違う（log.txt の 10 節） |

5 節について：gomp の「libgomp に結び付いた名前」の行に名前が並ぶのは、grep の `libgomp` が中継のパス（`.../2026-11-24_libgomp-ab/gompfwd/gompfwd.so`）のディレクトリ名に当たるため。数の表では、行き先はどれも `gompfwd.so`。直してはいない。

1 回目の中身（直す前）：6 節は iomp が `distinct_cpus=30`、gomp が `distinct_cpus=0`。ただしスレッドごとの行は iomp が CPU 0〜31 で 32 個とも別、gomp は空でない 26 行が CPU 0〜25 だった。5 節は、どの条件でも名前の一覧が空だった。

## 直したスクリプト

commit `0832fa4`（feat/libgomp-ab に push 済み）「libgomp-ab: preflight の確認の数え方の不具合を2つ直す」

1. `rt.sh` の `rt_proc_check`：`/proc/<pid>/task` を 2 回読んでいた（行を書く 1 回目と、`distinct_cpus` を数える 2 回目）。size 4096・nb 32 はすぐ終わるので、2 回目にはスレッドが消えていた。プロセスを `SIGSTOP` で止め、1 回だけ読んだ行から数えるようにした。そのため state は `T` と出る。この関数は確認のための別の実行だけで使う（本計測の `affinity_*_p32.txt` も同じ）。計測の条件は変えていない。
2. `0_preflight.sh` の 5 節：`LD_DEBUG` の行頭にある pid を外す sed が空白しか見ておらず、タブが残っていた。そのため `^binding file` に当たらず、結び付きの一覧がいつも空だった。`[[:space:]]` に直した。

## 本計測

- 始まり 2026-11-25 00:50:13、終わり 00:54:38（約 4.5 分。見込みの 30〜60 分より短いが、273 点すべてがそろっている。`elapsed_sec` の合計は 262 秒）
- 条件は既定のまま（環境変数では変えていない）
- 計測中、他のユーザーの負荷は無かった。ほかの重い処理は流していない

| # | 確かめたこと | 結果 |
|---|---|---|
| 1 | runs.csv の行数（見出しを除く） | 273（iomp・gomp × pass・perf・stamp が各 45、gomp の perfg が 3）。round 1 = 93、2 = 90、3 = 90。`exit` が 0 でない行 0、`Time_sec` が空の行 0 |
| 2 | run.log の `[warn]` | 0 |
| 3 | `perf/*_window.json` の rel_err | 90 ファイル。最大の \|rel_err\| は 0.00295（`perf_iomp_p32_s1024_nb96_r3`）。0.01 を超えるものは無い |
| 4 | `perf/perfg_gomp_*_chains.csv` | 3 つあり、どれも空でない。s4096 nb32：166 行、nb64：65 行、nb128：18 行 |
| 5 | affinity | iomp：`threads=32` `distinct_cpus=32`。gomp：`threads=32` `distinct_cpus=32` |
| 6 | other_cpu_before | 最大 0.0、10% を超えた点 0 |
| 7 | 大きさ | 全体 11M（perf 8.4M、raw 1.1M、shim 1.1M、ほかは 20K 以下）。preflight は 1 つ 416K、console は 40K |

## 持ち帰るもの（devbox-lab の `~/Download/epyc/` へ）

- `~/Workspace/plasma-bench/results/preflight_libgomp-ab_20261125_004933/`（直したあと。1 回目の `..._004819/` は、直す前の記録として要るときだけ）
- `~/Workspace/plasma-bench/results/benchmark/epyc_s1_smt-off_libgomp-ab_20261125_005013/`
- `~/Workspace/plasma-bench/results/libgomp-ab_console_20261125_005013.txt`

持ち帰ったら、devbox-lab のチャットで `/pickup ~/Documents/tileQR_research/chats/2026-11-24_epyc-libgomp_brief.md` の続きとして解析する。
