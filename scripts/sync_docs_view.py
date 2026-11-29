#!/usr/bin/env python3
"""
devbox-lab の文書と analysis の md・図を、Obsidian で見るために Vault の generated/ に写す。

  ~/Documents/devbox-lab/*.md                       -> <vault>/generated/devbox-lab/
  ~/Workspace/tileQR_data/analysis/<dir>/**/*.{md,png} -> <vault>/generated/analysis/<dir>/

- 一方向のミラー。Vault 側は編集しない（次の実行で上書きされる）
- 写した md の先頭に「ミラーです」の注意書きを入れる
- 各ディレクトリの「まとめの md」（RESULT.md、無ければ report.md、README.md）の末尾に
  「図（ミラーで追加）」の節を足し、そのディレクトリの png を ![[...]] ですべて埋め込む
  （元の RESULT.md は図をコードで書いているだけで、埋め込んでいないため）
- generated/analysis/INDEX.md に一覧を作る
- 中身が同じファイルは書き直さない（Syncthing に余計な変更を流さないため）。
  元に無くなったファイルは消す
- `/review` と lab-worker の最後に自動で動く（~/.claude/skills/review、~/.claude/agents/lab-worker.md）
- Git には載せない（Vault の .gitignore で generated/devbox-lab/ と generated/analysis/ を除外）

使い方:
    cd ~/Workspace/tileQR_data && uv run python scripts/sync_docs_view.py [vault]
    vault は 引数 > 環境変数 TILEQR_VAULT > ~/Documents/tileQR_research の順で決める
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import shutil
import sys
from pathlib import Path

HOME = Path.home()
DEVBOX_DOCS = HOME / "Documents" / "devbox-lab"
ANALYSIS = Path(__file__).resolve().parents[1] / "analysis"  # tileQR_data/analysis
SUMMARY_NAMES = ["RESULT.md", "report.md", "README.md"]
COPY_SUFFIXES = {".md", ".png"}


def write_if_changed(dst: Path, data: bytes, written: set[Path]) -> None:
    written.add(dst)
    if dst.is_file() and dst.read_bytes() == data:
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(data)


def copy_if_changed(src: Path, dst: Path, written: set[Path]) -> None:
    written.add(dst)
    if dst.is_file() and dst.stat().st_size == src.stat().st_size and dst.read_bytes() == src.read_bytes():
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def header(origin: str) -> str:
    # 時刻は入れない（入れると毎回中身が変わり、Syncthing に変更が流れる）
    return (
        "> [!warning] このファイルはミラーです\n"
        f"> 編集しないでください。元は `{origin}`。\n"
        "> tileQR_data の `scripts/sync_docs_view.py` で写しています。\n\n"
    )


def remove_stale(root: Path, written: set[Path]) -> int:
    n = 0
    if not root.is_dir():
        return 0
    for p in sorted(root.rglob("*"), reverse=True):
        if p.is_file() and p not in written:
            p.unlink()
            n += 1
        elif p.is_dir() and not any(p.iterdir()):
            p.rmdir()
    return n


def sync_devbox(dst_root: Path) -> tuple[int, int]:
    written: set[Path] = set()
    for src in sorted(DEVBOX_DOCS.glob("*.md")):
        text = src.read_text(encoding="utf-8")
        data = (header(f"~/Documents/devbox-lab/{src.name}") + text).encode("utf-8")
        write_if_changed(dst_root / src.name, data, written)
    return len(written), remove_stale(dst_root, written)


def sync_analysis(dst_root: Path, vault: Path) -> tuple[int, int, list[tuple[str, str | None, int]]]:
    written: set[Path] = set()
    index_rows: list[tuple[str, str | None, int]] = []
    for d in sorted(p for p in ANALYSIS.iterdir() if p.is_dir() and not p.name.startswith(".")):
        files = sorted(
            p for p in d.rglob("*")
            if p.is_file() and p.suffix.lower() in COPY_SUFFIXES
            and not any(part.startswith(".") for part in p.relative_to(d).parts)
        )
        if not files:
            continue
        pngs = [p for p in files if p.suffix.lower() == ".png"]
        summary = next((d / n for n in SUMMARY_NAMES if (d / n).is_file()), None)
        for src in files:
            rel = src.relative_to(d)
            dst = dst_root / d.name / rel
            if src.suffix.lower() == ".md":
                text = header(f"tileQR_data/analysis/{d.name}/{rel.as_posix()}") + src.read_text(encoding="utf-8")
                if src == summary and pngs:
                    lines = ["", "", "---", "", "## 図（ミラーで追加）", ""]
                    for png in pngs:
                        vrel = (dst_root / d.name / png.relative_to(d)).relative_to(vault).as_posix()
                        lines += [f"### {png.relative_to(d).as_posix()}", "", f"![[{vrel}]]", ""]
                    text = text.rstrip("\n") + "\n".join(lines)
                write_if_changed(dst, text.encode("utf-8"), written)
            else:
                copy_if_changed(src, dst, written)
        index_rows.append((d.name, summary.name if summary else None, len(pngs)))

    lines = [
        header("tileQR_data/analysis/").rstrip("\n"),
        "",
        "# analysis の一覧（ミラー）",
        "",
        "| ディレクトリ | まとめ | 図 |",
        "|---|---|---|",
    ]
    for name, summ, npng in reversed(index_rows):  # 新しいものを上に
        link = f"[[generated/analysis/{name}/{summ}\\|{summ}]]" if summ else "（なし）"
        lines.append(f"| {name} | {link} | {npng} |")
    write_if_changed(dst_root / "INDEX.md", ("\n".join(lines) + "\n").encode("utf-8"), written)
    return len(written), remove_stale(dst_root, written), index_rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("vault", nargs="?", default=None)
    args = ap.parse_args()
    vault = Path(args.vault or os.environ.get("TILEQR_VAULT") or HOME / "Documents" / "tileQR_research").resolve()
    if not (vault / "generated").is_dir():
        print(f"[ERROR] Vault の generated/ が見つかりません: {vault}")
        return 1
    gen = vault / "generated"
    n1, r1 = sync_devbox(gen / "devbox-lab")
    n2, r2, rows = sync_analysis(gen / "analysis", vault)
    print(f"[OK] devbox-lab: {n1} ファイル（消した古いもの {r1}）")
    print(f"[OK] analysis: {len(rows)} ディレクトリ、{n2} ファイル（消した古いもの {r2}）")
    print(f"     {dt.datetime.now():%Y-%m-%d %H:%M} 同期先: {gen}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
