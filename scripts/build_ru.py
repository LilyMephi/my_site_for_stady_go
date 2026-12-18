#!/usr/bin/env python3
"""Normalize translated Russian HTML pages and rebuild their shared shell.

The direct translations live in ``*.ru.html`` next to the English pages.
This script replaces the copied English header/meta block with the Russian
shared shell, adds ``lang="ru"``, rewrites internal links to sibling
``*.ru.html`` pages and validates that the main landmark is present.

Usage:
    python3 scripts/build_ru.py
    python3 scripts/build_ru.py --check
"""

from __future__ import annotations

import argparse
import html
import re
import sys
from pathlib import Path

import site_shell as shell

ROOT = Path(__file__).resolve().parents[1]
TITLE_RE = re.compile(r"<title>(.*?)</title>", re.S)
LEDE_RE = re.compile(r'<p class="lede">(.*?)</p>', re.S)
META_RE = re.compile(r"<!-- site-meta -->.*?<!-- /site-meta -->", re.S)
HEAD_RE = re.compile(
    r'<a class="skip-link"[^>]*>.*?</a>\s*<header class="site-header">.*?</header>',
    re.S,
)
MAIN_RE = re.compile(r"<main\b([^>]*)>", re.S)


def direct_pages() -> list[Path]:
    files: list[Path] = []
    for folder in ("lessons", "reference", "postgresql"):
        files.extend(sorted((ROOT / folder).glob("*.ru.html")))
    return files


def active_for(rel_en: str) -> tuple[str | None, str | None]:
    for group in shell.NAV_GROUPS:
        for key, _label, path in group["links"]:
            if path == rel_en:
                return key, group["key"]
    return None, None


def normalize(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    rel_path = path.relative_to(ROOT).as_posix()
    depth = len(path.relative_to(ROOT).parts) - 1
    rel_en = shell.en_variant(rel_path)

    title_match = TITLE_RE.search(text)
    title = shell.strip_tags(title_match.group(1)) if title_match else "Middle Go"
    lede_match = LEDE_RE.search(text)
    description = lede_match.group(1) if lede_match else title

    active_section, active_group = active_for(rel_en)
    text = re.sub(
        r"<html\b[^>]*>",
        '<html lang="ru">',
        text,
        count=1,
    )
    text = META_RE.sub(
        lambda _: shell.head_meta(
            title,
            description,
            rel_path,
            depth,
            lang="ru",
        ),
        text,
        count=1,
    )
    header = shell.header(
        depth,
        active_section,
        active_group,
        lang="ru",
        current_path=rel_path,
    )
    if HEAD_RE.search(text):
        text = HEAD_RE.sub(lambda _: header, text, count=1)
    else:
        raise SystemExit(f"{rel_path}: header block not found")

    def ensure_main_id(match: re.Match) -> str:
        attrs = match.group(1)
        if 'id="main"' in attrs:
            return match.group(0)
        return f'<main id="main"{attrs}>'

    text = MAIN_RE.sub(ensure_main_id, text, count=1)
    text = text.replace("assets/progress-data.js", "assets/progress-data.ru.js")
    text = shell.localize_links(text, rel_path, "ru")
    return text


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="fail if Russian pages are stale")
    args = parser.parse_args()
    ok = True
    pages = direct_pages()
    for path in pages:
        expected = normalize(path)
        current = path.read_text(encoding="utf-8")
        if args.check:
            if current != expected:
                print(f"STALE: {path.relative_to(ROOT)}", file=sys.stderr)
                ok = False
            else:
                print(f"OK: {path.relative_to(ROOT)}")
        else:
            if current != expected:
                path.write_text(expected, encoding="utf-8")
                print(f"normalized {path.relative_to(ROOT)}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
