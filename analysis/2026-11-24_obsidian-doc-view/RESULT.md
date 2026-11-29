# devbox-lab の文書と analysis の結果を Obsidian で見る：Vault の generated/ にコピー（2026-11-24）

## 1. 結論

- **方式**：`tileQR_data/scripts/sync_docs_view.py`（11-24 に analysis の下から移した）で、Vault の `generated/` の下に一方向にコピーする。Git には載せない。Syncthing で Windows に届く
  - 何を：`~/Documents/devbox-lab/*.md`（4本）と、`tileQR_data/analysis/*/` の `*.md`・`*.png`（22 ディレクトリ、229 ファイル、約 31 MB。csv・txt・py は写さない）
  - どこへ：`generated/devbox-lab/` と `generated/analysis/<dir>/`（元と同じ構成）。一覧は `generated/analysis/INDEX.md`
  - いつ：`/review` と lab-worker の最後に自動で動く（11-24 に司令塔で決定）。手で動かすなら `cd ~/Workspace/tileQR_data && uv run python scripts/sync_docs_view.py`
  - Git：Vault の `.gitignore` に `generated/devbox-lab/` と `generated/analysis/` を足した
- 図：元の RESULT.md は図を `` `fig_x.png` `` のようにコードとして書いているだけで、埋め込んでいない。そこで写すときに、まとめの md（RESULT.md、無ければ report.md、README.md）の末尾に「図（ミラーで追加）」の節を足し、そのディレクトリの png をすべて `![[generated/analysis/<dir>/<path>.png]]`（Vault からのパス）で埋め込む。同じ名前の png がほかのディレクトリにもある（例：`fig_DAG/fig_i7-7700.png`）ので、Vault からのフルパスにした
- 写した md の先頭には「このファイルはミラーです」の注意書きを入れる。時刻は入れない（入れると毎回中身が変わり、Syncthing に変更が流れるため）。中身が同じファイルは書き直さず、元に無くなったファイルは消す

## 2. 比べた案

| 案 | 内容 | 判定 | 理由 |
|---|---|---|---|
| A. Vault にコピー（採用） | スクリプトで `generated/` に実体を写す | ○ | Syncthing の設定も compose.yaml も変えずに済む。Obsidian の検索・リンクの対象にもなる。図の埋め込みを写すときに足せる |
| B. Vault の中にシンボリックリンク | `generated/` などから元を指す | × | Syncthing はリンクの先を同期しないので、Windows に届かない |
| C. Syncthing の同期フォルダを足す | devbox-lab と analysis を別のフォルダにして Windows に同期する | × | syncthing-lab のマウントを足すのに、ホストの compose.yaml を変える必要がある。Windows の Obsidian は Vault の外を見られないので、結局ジャンクションか別の Vault が要る。送受信の設定だと、Windows の変更が Git のリポジトリの作業ツリーに戻ってくる |
| D. Obsidian の設定・プラグインで外のフォルダを見る | 外部フォルダを Vault に足すプラグインなど | × | Windows からはコンテナのファイルが見えない（ファイル共有が無い）ので、どのみち Windows 側に実体が要る |
| E. 別の Vault にする | devbox-lab・analysis だけの Vault を作る | × | 「まとめて見る」にならない。B・C と同じく、同期の問題も残る |

## 3. 試したこと

- まず scratchpad の Vault で2回動かし、2回目に書き直しが起きないこと、埋め込み・一覧・注意書きができることを確かめた
- そのあと実際の Vault に写した。`git status` に出ないこと（`git check-ignore` で除外されていること）を確かめた
- Windows の Obsidian で、`generated/devbox-lab/SYSTEM.md`、`generated/analysis/INDEX.md`、そこから進む `2026-11-11_flow2-dtsmqr-1core/RESULT.md` と末尾の図2枚が表示されることを、ユーザーが確かめた（2026-11-24）

## 4. 気になる点・判断を保留したこと

- スクリプトはいま `analysis/` の下（この作業の置き場所）にある。`tileQR_data/scripts/` に移すか、`sync_generated.py` に入れるかは、司令塔で決める（pickup ではほかのリポジトリを変えないため）
- 自動で動かす仕組みはまだ無い。`/review` や lab-worker の最後に足すかどうかは未定
- `sync_generated.py` のミラーの注意書きに、古いパス `~/research/tileQR_data` が残っている（tileQR_data 側のファイルなので、直していない）
- 画像を拡大するプラグイン（例：Image Toolkit）は入れていない。標準の埋め込みで足りなければ、Windows の Obsidian で入れる（`.obsidian/plugins/` は Git に載る）
