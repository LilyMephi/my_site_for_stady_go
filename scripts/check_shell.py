#!/usr/bin/env python3
"""Check the shared page shell on every HTML page.

Fails when a page lost its nav, skip link, main landmark, meta description,
canonical URL or has more than one h1. This replaces a heavyweight HTML
validator in CI and keeps the P0/P1 guarantees.

Usage:
    python3 scripts/check_shell.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def pages() -> list[Path]:
    result = []
    for path in sorted(ROOT.rglob("*.html")):
        if any(part.startswith(".") or part == "_site" for part in path.parts):
            continue
        result.append(path)
    return result


def main() -> int:
    errors: list[str] = []
    for path in pages():
        rel = path.relative_to(ROOT).as_posix()
        text = path.read_text(encoding="utf-8")
        if rel in {"index.html", "index.ru.html"}:
            # Redirect stubs: only the redirect/meta shell is required.
            if 'http-equiv="refresh"' not in text and "window.location.replace" not in text:
                errors.append(f"{rel}: redirect stub lost its redirect")
            continue

        checks = {
            "doctype": text.lstrip().lower().startswith("<!doctype html>"),
            "lang": any(f'<html lang="{lang}">' in text for lang in {"en", "ru"}),
            "title": text.count("<title>") == 1,
            "description": 'name="description"' in text,
            "viewport": "width=device-width" in text,
            "h1": len(re.findall(r"<h1[ >]", text)) == 1,
            "skip-link": '<a class="skip-link" href="#main">' in text,
            "main": re.search(r"<main\b[^>]*\bid=\"main\"", text) is not None,
            "header": text.count('<header class="site-header">') == 1,
            "dropdowns": text.count('<details class="nav-menu">') == 3,
            "no-theory-bar": "header-theory" not in text,
            "no-duplicate-class": re.search(r'class="[^"]*"\s+class=', text) is None,
        }
        if rel == "404.html":
            checks["noindex"] = 'name="robots" content="noindex"' in text
        else:
            checks["canonical"] = 'rel="canonical"' in text

        for name, passed in checks.items():
            if not passed:
                errors.append(f"{rel}: {name}")

    if errors:
        for error in errors:
            print(f"FAIL: {error}", file=sys.stderr)
        return 1
    print(f"OK: {len(pages())} pages")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
