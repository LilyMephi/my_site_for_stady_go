#!/usr/bin/env python3
"""Check local links and anchors in HTML and Markdown.

Usage:
    python3 scripts/check_links.py

Rules:
- skip external URLs, mailto, tel, javascript, data and pure anchors;
- HTML: check href/src targets and anchors in .html targets;
- HTML: forbid local .md links (the site serves Markdown as text);
- Markdown: check local link targets; skip fenced/inline code.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_PREFIXES = ("http://", "https://", "mailto:", "tel:", "javascript:", "data:", "#")


def is_external(link: str) -> bool:
    return link.startswith(SKIP_PREFIXES)


def split_link(link: str) -> tuple[str, str]:
    if "#" in link:
        raw, frag = link.split("#", 1)
    else:
        raw, frag = link, ""
    raw = raw.split("?")[0]
    return raw, frag


def anchor_ids(path: Path) -> set[str]:
    text = path.read_text(encoding="utf-8", errors="ignore")
    return set(re.findall(r'id="([^"]+)"', text))


def check_target(source: Path, link: str, issues: list[tuple[str, str, str]], *, html: bool) -> None:
    if not link or is_external(link):
        return
    raw, frag = split_link(link)
    target = (source.parent / raw).resolve() if raw else source.resolve()
    if not target.exists():
        issues.append((str(source), link, "missing target"))
        return
    if raw.endswith(".md") and html:
        issues.append((str(source), link, "local .md link from HTML"))
    if frag and target.suffix == ".html":
        if frag not in anchor_ids(target):
            issues.append((str(source), link, "missing anchor"))


def strip_markdown_code(text: str) -> str:
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    text = re.sub(r"`[^`]*`", "", text)
    return text


def check_html(path: Path, issues: list[tuple[str, str, str]]) -> int:
    text = path.read_text(encoding="utf-8", errors="ignore")
    links = re.findall(r'(?:href|src)="([^"]+)"', text)
    for link in links:
        check_target(path, link, issues, html=True)
    return len(links)


def check_markdown(path: Path, issues: list[tuple[str, str, str]]) -> int:
    text = strip_markdown_code(path.read_text(encoding="utf-8", errors="ignore"))
    links = re.findall(r"\[[^\]]*\]\(([^)]+)\)", text)
    for link in links:
        check_target(path, link.strip(), issues, html=False)
    return len(links)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=str(ROOT))
    args = parser.parse_args()
    root = Path(args.root).resolve()

    files = [
        p for p in root.rglob("*")
        if p.is_file() and not any(part.startswith(".") for part in p.relative_to(root).parts)
    ]
    html = sorted(p for p in files if p.suffix.lower() == ".html")
    markdown = sorted(p for p in files if p.suffix.lower() == ".md")

    issues: list[tuple[str, str, str]] = []
    checked = 0
    for path in html:
        checked += check_html(path, issues)
    for path in markdown:
        checked += check_markdown(path, issues)

    if issues:
        for source, link, reason in issues:
            print(f"{source}: {link} — {reason}", file=sys.stderr)
        print(f"\n{len(issues)} issue(s), {checked} link(s) checked", file=sys.stderr)
        return 1

    print(f"OK: {len(html)} HTML, {len(markdown)} Markdown, {checked} local link(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
