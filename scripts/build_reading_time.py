#!/usr/bin/env python3
"""Build docs/READING-TIME.md from Markdown files.

Formula: minutes = words / 200 + 0.5 * code_blocks, rounded up.
Usage:
    python3 scripts/build_reading_time.py
    python3 scripts/build_reading_time.py --check
"""

from __future__ import annotations

import argparse
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "docs" / "READING-TIME.md"
WORD_RE = re.compile(r"[A-Za-zА-Яа-яЁё0-9_]+")


def measure(path: Path) -> tuple[int, int, float]:
    text = path.read_text(encoding="utf-8", errors="ignore")
    words = len(WORD_RE.findall(text))
    code_blocks = len(re.findall(r"^```", text, re.M)) // 2
    minutes = math.ceil((words / 200 + code_blocks * 0.5) * 10) / 10
    return words, code_blocks, minutes


def render() -> str:
    rows = []
    for path in sorted(ROOT.rglob("*.md")):
        if ".git" in path.parts or path == TARGET:
            continue
        words, code_blocks, minutes = measure(path)
        rows.append((str(path.relative_to(ROOT)), words, code_blocks, minutes))
    rows.sort()

    lines = [
        "# Время чтения",
        "",
        "Формула: `words / 200 + 0.5 * code_blocks`, округление вверх до 0,1 мин.",
        "Это оценка только чтения; практика и milestone'ы считаются отдельно.",
        "",
        "| Документ | Слов | Блоков кода | ~Мин |",
        "|---|---:|---:|---:|",
    ]
    for path, words, code_blocks, minutes in rows:
        lines.append(f"| `{path}` | {words} | {code_blocks} | {minutes} |")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="fail if READING-TIME.md is stale")
    args = parser.parse_args()

    page = render()
    if args.check:
        current = TARGET.read_text(encoding="utf-8") if TARGET.exists() else ""
        if current != page:
            print(f"STALE: {TARGET.relative_to(ROOT)}", file=sys.stderr)
            return 1
        print(f"OK: {TARGET.relative_to(ROOT)}")
        return 0

    TARGET.write_text(page, encoding="utf-8")
    print(f"wrote {TARGET.relative_to(ROOT)} ({len(page.splitlines())} lines)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
