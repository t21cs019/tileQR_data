# EPYC 7543 で OpenMP のランタイムだけを libgomp に替えて比べる（2026-11-24）

指示書：`~/Documents/tileQR_research/chats/2026-11-24_epyc-libgomp_brief.md`。前の作業：`../2026-11-24_task-overhead-cause/`（RESULT.md §1・§4・§5.3）。

## 目的

小さい nb で実測がモデルより遅くなる遅れ（1タスクあたりの余分な時間）の主な原因は、研究室の EPYC 7543（libiomp5、p = 32）では OpenBLAS の共有の表 `memory[]` の取り合い、不老・弐（libgomp、p = 192）では libgomp のロック待ち（`gomp_mutex_lock_slow`）だった。2つの機種はランタイムとコア数が同時に違う。EPYC 7543 で p = 32 のままランタイムだけを libgomp に替えて、どちらが効いているかを切り分ける。

## 完了条件

（指示書の「完了条件」と同じ）

- [ ] 環境の表：比べる条件ごとに、libplasma・OpenBLAS（`openblas_get_config`）・OpenMP のランタイム。プロセスで使われているランタイムが1つだけであることの確認（`ldd`・`LD_DEBUG=bindings`・`/proc/<pid>/maps`）
- [ ] 比べた表：p = 32、libiomp5 と libgomp、size × nb（32〜192）の Time、1タスクあたりの余分な時間（τ）、perf の内訳（共有の表・OpenMP のランタイム（libgomp はロック待ちとバリアの待ちを分ける）・計算・カーネル）。ib は過去のベンチマークの最適な ib。区間は obshim の時刻で切る
- [ ] 判定：「EPYC 7543 で表が主」「不老・弐で libgomp のロック待ちが主」のそれぞれが、ランタイムの違い／コア数の違い／両方／分からない のどれか。モデルの「1タスクあたりの余分な時間」の項が何で決まりそうかの見通し
- [ ] ゼミで言ってよい形（言えること・言えないこと）
- [ ] この `analysis/` に置き、指示書の「結果」からリンクする

## 決めたこと（2026-11-24、pickup のチャットでユーザーと）

1. **ランタイムの替え方：同じバイナリのまま、ランタイムだけを替える。** plasmatest・`/usr/local/lib` の libplasma・OpenBLAS 0.3.30.dev はそのまま。自前ビルド（`~/Library/plasma/lib`）は preflight で記録するだけで使わない
2. **「ランタイムが1つだけ」の判定：** どちらの条件でも、プロセスには libiomp5 と libgomp の両方が読み込まれる（OpenBLAS の NEEDED に libgomp、plasmatest・libplasma が libiomp5 にリンク）。そこで「maps に1つだけ」ではなく、(1) `LD_DEBUG=bindings` で plasmatest・libplasma・OpenBLAS の OpenMP の名前の結び付き先が片方だけ、(2) スレッドの数が p（両方がスレッドを作れば p を超える）、(3) 計時区間の perf の試料にもう片方のランタイムが 0、の3つで判定する
3. **libiomp5 側は取り直す。** 前の作業の 11-24 のデータは使わず、同じ実行の中で点ごとに libiomp5 と libgomp を交互に流す（日による差を比べる量に入れない）
4. **種類：** stamp・pass・perf（共有の表は差し替えない）。加えて libgomp だけ、size 4096・nb 32・64・128 で perf `--call-graph dwarf`（どこからロック待ちに入ったか＝どのロックか）。表の差し替え（tls）は `KINDS` に足せば流せるようにしておくが、既定では流さない

### 替え方の実装：中継ライブラリ gompfwd.so（`scripts/mk_gompfwd.sh`）

11-24 の preflight の `LD_DEBUG=bindings` では、libplasma の `GOMP_parallel`・`GOMP_task`、plasmatest の `omp_get_wtime` の結び付きに `[VERSION]` と出ていた。これは、libiomp5 の版 `VERSION` を名指しで参照しているということ。glibc は版の名前が合わない定義を飛ばすので、**`LD_PRELOAD=libgomp.so.1` だけでは libgomp に替わらない**（devbox-lab で、版 `VERSION` を持つ偽のライブラリを作って確かめた。素の LD_PRELOAD では元のライブラリに結び付いたまま）。

そこで、版を持たない小さな共有ライブラリ gompfwd.so を LD_PRELOAD する。版を持たない定義は、版つきの参照も受け付ける。gompfwd.so は、plasmatest・libplasma・libplasma_core_blas・libopenblas が参照する OpenMP の名前（`GOMP_*`・`omp_*`）のうち libgomp が定義しているものを、同じ名前で持つ。中身は libgomp の本物への `jmp` 1命令で、引数にも戻り値にも触らない。解決は初めて呼ばれたときに行う（libopenblas のコンストラクタが先に `omp_*` を呼んでも動くように）。libgomp に無い名前（`__kmpc_*` など）を参照していたら、作る段階で止まる。devbox-lab で、OpenMP のタスクを使う小さなプログラムに LD_PRELOAD し、すべての名前が libgomp に解決されて結果が変わらないこと、obshim と重ねても計時の時刻が取れることを確かめた。

- LD_PRELOAD の順番は `obshim.so:gompfwd.so`。obshim の `omp_get_wtime` は `RTLD_NEXT` で次の gompfwd を呼び、gompfwd が libgomp に渡す
- スレッドの固定：libiomp5 は `KMP_AFFINITY=granularity=core,compact`（plasma-bench の `hpc_set_cond` と同じ。`OMP_PLACES=cores` だと libiomp5 では全スレッドが CPU 0 に集まった、11-01）、libgomp は `OMP_PLACES=cores OMP_PROC_BIND=close`（不老・弐と同じ）。`hpc_set_cond` は ldd に libiomp5 があると `KMP_AFFINITY` だけを設定するので、libgomp の条件では `rt.sh` で設定し直す
- 待ち方（`OMP_WAIT_POLICY`・`KMP_BLOCKTIME`・`GOMP_SPINCOUNT`）はどちらも既定のまま（不老・弐・これまでの EPYC と同じ）。既定の待ち方はランタイムで違う（libiomp5 は約 200 ms 回り続け、libgomp は短く回ってから眠る）。これもランタイムの違いの一部として扱う

## 判定の目安（データを見る前に書いた案。データを見てからユーザーと決め直してよい）

前提：不老・弐では、libgomp のロックで詰まってタスクが順に処理される（1タスクあたり 27〜53 µs）ので、BLAS の呼び出しがまばらになり、表は取り合われなかった（1枠を読む時間 2〜9 ns）、と読める。つまり「表が主になるか」は、ランタイムが呼び出しの頻度を決めることを通して、ランタイムにもよりうる。

| p = 32 の libgomp で見えたこと | 「EPYC で表が主」は | 「不老・弐でロック待ちが主」は |
|---|---|---|
| A. 表の割合と alloc の1回あたりが libiomp5 とほぼ同じで、libgomp のロック待ちは小さい | コア数（と呼び出しの頻度）による。ランタイムによらない | コア数による（p = 32 ではロックは詰まらない） |
| B. libgomp のロック待ちが大きく、表の割合と alloc の1回あたりが下がる | ランタイムによる（libgomp では表の前にロックで詰まる） | ランタイムによる（p = 32 でも出る） |
| C. 両方が同じくらい | 両方 | 両方（p = 32 でも出るが、p = 192 ほどではない） |
| D. 時間が両方より大きくばらつく、試料の区分けができない、など | 分からない | 分からない |

- 「大きい／小さい」の目安：libgomp のロック待ちの p × Time に対する割合を、同じ点の表（alloc/free）の割合と比べる。size 4096・nb 32〜96（タスクが多い点）で読む
- 1タスクあたりの壁の時間（Time ÷ タスク数）と τ を、p = 32 の libgomp と p = 192 の libgomp（不老・弐）で並べる。p = 32 で数 µs、p = 192 で数十 µs なら、libgomp の遅れは p とともに増える（AOBA の p = 64 が届けば3点）
- 同じロックかどうかは、p = 32 の perf `--call-graph` の呼び出し元で見る。不老・弐とはコア数が違うので「同じロック」は推定にとどまる

## 第1部 計算機で（研究室の EPYC 7543。EPYC の上の Claude Code が流す）

計測に使うスクリプトは、plasma-bench のブランチ `feat/libgomp-ab`（2026-11-25、commit 18121e7）の `scripts/hpc/epyc7543/campaigns/2026-11-24_libgomp-ab/` に写して push した。EPYC の Claude への指示書は同じ場所の `TASK.md`（手順、preflight の合否の表、止める条件、終わったあとの確認、REPORT.md）。**正本はこの `scripts/`。** どちらかを直したら、もう片方にも写す（EPYC の Claude が直したときは feat/libgomp-ab に commit が来る）。結果は git に入れず、ユーザーが手で持ち帰る。

1. EPYC で Claude Code に「`~/Workspace/plasma-bench` で `git fetch && git switch feat/libgomp-ab` して、`scripts/hpc/epyc7543/campaigns/2026-11-24_libgomp-ab/TASK.md` のとおりに進めて」と頼む
2. EPYC の Claude は preflight（`results/preflight_libgomp-ab_<時刻>/`）→ 合否の表で確かめる → 本計測（tmux、30〜60 分）→ 確認 → `REPORT.md` の順に進める。止める条件に当たれば、本計測の前に止まって報告する
3. 持ち帰るもの（devbox-lab の `~/Download/epyc/` へ。そのあと `data/` に置く）：`results/preflight_libgomp-ab_<時刻>/`、`results/benchmark/epyc_s1_smt-off_libgomp-ab_<時刻>/`、`results/libgomp-ab_console_<時刻>.txt`

| スクリプト | 役割 |
|---|---|
| `0_preflight.sh` | 環境の表の材料（ライブラリ・版・md5・結び付き・スレッド・maps・検算・libgomp の機械語） |
| `1_run.sh` | 本計測（ランタイムを点ごとに交互に） |
| `rt.sh` | ランタイムの条件（LD_PRELOAD とスレッドの固定）、実行中のプロセスの確認 |
| `mk_gompfwd.sh` | gompfwd.so を作る |
| `shim/obshim.c` | 前の作業と同じ（計時区間の時刻、alloc／free の回数と1回あたり） |
| `reduce_perf.py`・`perfmap.py` | perf を計時区間で切って区分け。libgomp の試料はファイル上のアドレスでも残す（EPYC の libgomp は内部の関数のシンボルが無いため） |
| `reduce_perfg.py` | perf `--call-graph` の呼び出しの連なりを数える |

## 第2部 devbox-lab で

1. 持ち帰ったものを `data/` に置く（`preflight_libgomp-ab_<時刻>/` と `epyc_s1_smt-off_libgomp-ab_<時刻>/`）。REPORT.md を先に読む
2. preflight の `libgomp.dis.gz`（と、取れていれば `libgomp_syms.txt`）から、libgomp の中の区分（ロック待ち `gomp_mutex_lock_slow`、タスク待ちのバリア `gomp_team_barrier_wait_end`、バリア `gomp_barrier_wait_end`）のアドレスの範囲を決め、`scripts/libgomp_regions_epyc.json` に書く（形：`{"libgomp": "<パッケージの版>", "regions": [{"name": "mutex_spin", "lo": "0x…", "hi": "0x…"}, …]}`）。判定の方法は不老・弐と同じ（前の作業の `scripts/d_flow_libgomp.py` の説明）
3. `cd ~/Workspace/tileQR_data && uv run python analysis/2026-11-24_epyc-libgomp/scripts/a_analyze.py` → `data/a_time.csv`〜`h_cross.csv` と Markdown の表
4. `uv run python analysis/2026-11-24_epyc-libgomp/scripts/b_fig.py` → `fig_time_rt.png`・`fig_breakdown_rt.png`

（2026-11-25：計測・解析とも済み。結果は RESULT.md。preflight の数え方の不具合 2 つは EPYC の Claude が直し（plasma-bench 0832fa4）、この `scripts/` にも写した）
