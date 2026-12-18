#!/usr/bin/env python3
"""Apply the shared header, meta tags and accessibility hooks to hand-written pages.

Generated pages (projects/*, postgresql/*, reference/glossary|market|mission)
already use scripts/site_shell.py. The remaining lessons and reference pages
are maintained by hand, so this script keeps them in sync.

Usage:
    python3 scripts/apply_site_shell.py
    python3 scripts/apply_site_shell.py --check
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import site_shell as shell

ROOT = Path(__file__).resolve().parents[1]

GENERATED = {
    "404.html",
    "reference/market.html",
    "reference/mission.html",
    "reference/glossary.html",
}

ACTIVE = {
    "lessons/0000-course-map.html": "route",
    "lessons/0009-knowledge-check.html": "tests",
    "lessons/0010-qa.html": "qa",
    "reference/stack-map.html": "stack",
    "reference/go-cheatsheet.html": "cheatsheet",
    "reference/site-guide.html": "guide",
}
for _num, _name, _project_dir in shell.PROJECTS:
    ACTIVE[f"lessons/000{int(_num)}-project-{_project_dir[3:]}.html"] = f"project-{_num}"


def is_generated(rel: str) -> bool:
    if rel in GENERATED:
        return True
    parts = Path(rel).parts
    if parts[0] == "projects" and len(parts) == 3 and parts[2] in {"theory.html", "plan.html", "task.html", "steps.html", "tz.html"}:
        return True
    if parts[0] == "postgresql" and rel.endswith(".html"):
        return True
    return False


def page_files() -> list[str]:
    files = []
    for path in sorted(ROOT.rglob("*.html")):
        parts = path.relative_to(ROOT).parts
        if any(part.startswith(".") or part == "_site" for part in parts):
            continue
        rel = path.relative_to(ROOT).as_posix()
        if rel.endswith(".ru.html") or rel == "index.ru.html":
            continue
        if not is_generated(rel):
            files.append(rel)
    return files


def extract_lede(text: str) -> str:
    match = re.search(r'<p class="lede">(.*?)</p>', text, re.S)
    return match.group(1) if match else ""


def title_of(text: str) -> str:
    match = re.search(r"<title>(.*?)</title>", text, re.S)
    return shell.strip_tags(match.group(1)) if match else "Middle Go"


def replace_meta(text: str, block: str) -> str:
    if "<!-- site-meta -->" in text:
        return re.sub(
            r"<!-- site-meta -->.*?<!-- /site-meta -->",
            lambda _: block,
            text,
            count=1,
            flags=re.S,
        )
    viewport = '<meta name="viewport" content="width=device-width, initial-scale=1">'
    if viewport in text:
        return text.replace(viewport, viewport + "\n" + block, 1)
    return text


def transform(rel: str, text: str) -> str:
    depth = len(Path(rel).parts) - 1
    active = ACTIVE.get(rel)
    active_group = "course" if rel.startswith(("lessons/", "projects/")) else None

    if rel == "lessons/0000-course-map.html":
        text = re.sub(r"\| [^<|]+</title>", "| Middle Go</title>", text, count=1)

    if rel == "index.html":
        description = "Middle Go — course: a route through eight projects, theory, tests, and PostgreSQL."
    else:
        description = extract_lede(text) or title_of(text)

    text = re.sub(r'(<html\b[^>]*\blang=")ru(")', r"\1en\2", text, count=1)

    text = replace_meta(
        text,
        shell.head_meta(title_of(text), description, rel, depth, lang="en"),
    )

    text = re.sub(r'<a class="skip-link"[^>]*>.*?</a>\s*', "", text, count=1, flags=re.S)

    header = re.search(r'<header class="site-header">.*?</header>', text, re.S)
    if header:
        text = (
            text[: header.start()]
            + shell.header(depth, active, active_group, lang="en", current_path=rel)
            + text[header.end() :]
        )

    if "<main id=\"main\"" not in text:
        text = re.sub(r"<main\b", '<main id="main"', text, count=1)

    text = re.sub(
        r'<script src="([^"]+)"(?![^>]*\bdefer\b)',
        r'<script src="\1" defer',
        text,
    )
    return text


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="fail if hand-written pages are stale")
    args = parser.parse_args()

    ok = True
    for rel in page_files():
        path = ROOT / rel
        current = path.read_text(encoding="utf-8")
        expected = transform(rel, current)
        if args.check:
            if current != expected:
                print(f"STALE: {rel}", file=sys.stderr)
                ok = False
            else:
                print(f"OK: {rel}")
        else:
            if current != expected:
                path.write_text(expected, encoding="utf-8")
                print(f"updated {rel}")
            else:
                print(f"unchanged {rel}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
