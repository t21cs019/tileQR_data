# AOBA の libgomp の中の分け方と、最適な ib の回の集計（2026-12-02）

司令塔から lab-worker に任された作業（受け取ったとおりに写す）。テーマ：`aoba-bestib-gomp-split`

## 作業
AOBA（EPYC 7702、p = 64、1ソケット、libgomp）の task-overhead-cause の計測について、次の2つを集計する。

① **libgomp の中の時間を「ロックの待ち」と「バリア（など）の待ち」に分ける。** 12-01 の perf（ib = nb/4）と、新しい perf（最適な ib）の両方で。
② **最適な ib（過去のベンチマークで GFlops 最大の ib）で取り直した回の集計。** ib = nb/4 の回と比べる。

## 材料
- データ（どちらも `~/Workspace/tileQR_data/analysis/2026-11-24_task-overhead-cause/data/` の下）
  - `aoba-b_s1_smt-off_tau-cause_20261201_113816`：12-01 の回。ib = nb/4（IB_TABLE が効かなかった）。perf・perftls つき。task-overhead-cause の RESULT.md §5.1.8・結論 12 で集計済み（`scripts/common.py` の SEPARATE で `@perf1201` として区別している）
  - `aoba-b_s1_smt-off_tau-cause_20261201_180830`：12-01 夜の回（新しい）。**最適な ib**（meta.txt の IB_TABLE。15 点とも表どおりと司令塔で確かめた）。種類は stamp・pass・tls・perf・perftls、各 45 行、exit はすべて 0。**libgomp の記録あり**：`libgomp_info.txt`（/usr/lib64/libgomp.so.1.0.0 と md5）、`libgomp_nm.txt`（nm -D -S）、`libgomp_objdump.txt.gz`（逆アセンブル）
- これまでの集計のスクリプト：`~/Workspace/tileQR_data/analysis/2026-11-24_task-overhead-cause/scripts/`（`common.py`、`l_aoba_perf.py`、`m_aoba_overview.py`、perf の5区分の定義）と RESULT.md。perf の読み方・区分はこれに合わせる
- 参考：不老・弐（p = 192、libgomp）では libgomp の中の 8 割以上が `gomp_mutex_lock_slow`（Vault の `chats/2026-11-24_epyc-libgomp_brief.md` の §5.3 の写し）

## 完了条件
- ①：libgomp の中の試料を、関数（シンボル）ごとに分けた表（size × nb、perf と perftls、12-01 の両方の回）。少なくとも「ロックの待ち（gomp_mutex_lock_slow など）」「バリアの待ち（gomp_team_barrier_wait_end・gomp_barrier_wait_end など）」「その他」の3つに分け、p × Time に対する割合で出す。シンボルが無い・名前の付かない試料は、新しい回の `libgomp_nm.txt`（アドレスと大きさ）で関数に割り当て、割り当てられなかった割合も出す。12-01 の古い回には libgomp の記録が無いので、同じ libgomp か（AOBA の同じパス）を確かめたうえで、新しい回の表を使ってよい
- ②：最適な ib の回の表（size × nb：Time の中央値と GFlops、tls の速さの比、perf の5区分）と、ib = nb/4 の回との比べ（Time の比、alloc/free の割合の変わり方）
- 概要図 1 枚 `fig_overview.png`（①の内訳の積み上げと、②の ib の比べ）
- 12-01 の結論 12（task-overhead-cause の RESULT.md）と食い違う点があれば「気になる点」に書く

## 注意
- task-overhead-cause のディレクトリには書かない（読むだけ）。新しいディレクトリにだけ書く
- 計測はしない。AOBA に接続しない。commit しない
- 図の表記は η を使わず E_カーネル・E_並列。日本語のフォントは既存の analysis の図と同じ設定
