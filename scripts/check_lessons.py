#!/usr/bin/env python3
"""Check lesson, test and Q&A structure.

Usage:
    python3 scripts/check_lessons.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LESSONS = ROOT / "lessons"

REQUIRED_IDS = {"why", "learn", "theory", "plan", "quiz", "source"}


def count(text: str, pattern: str) -> int:
    return len(re.findall(pattern, text))


def check_briefing(path: Path, issues: list[str]) -> None:
    text = path.read_text(encoding="utf-8")
    ids = set(re.findall(r'id="([^"]+)"', text))
    missing = REQUIRED_IDS - ids
    if missing:
        issues.append(f"{path.name}: missing sections {sorted(missing)}")
    quizzes = count(text, r"data-quiz")
    if quizzes < 3:
        issues.append(f"{path.name}: expected >=3 quizzes, got {quizzes}")
    if "lesson-nav" not in text:
        issues.append(f"{path.name}: missing lesson-nav")
    if not re.search(r'id="source".*?<a href="https?://', text, re.S):
        issues.append(f"{path.name}: missing primary source link")


def main() -> int:
    issues: list[str] = []
    for path in sorted(LESSONS.glob("000[1-8]-*.html")):
        check_briefing(path, issues)

    test = LESSONS / "0009-knowledge-check.html"
    if test.exists():
        n = count(test.read_text(encoding="utf-8"), r"data-test-question")
        if n != 24:
            issues.append(f"{test.name}: expected 24 questions, got {n}")
    else:
        issues.append("0009-knowledge-check.html: missing")

    qa = LESSONS / "0010-qa.html"
    if qa.exists():
        n = count(qa.read_text(encoding="utf-8"), r'class="qa-item"')
        if n != 34:
            issues.append(f"{qa.name}: expected 34 Q&A items, got {n}")
    else:
        issues.append("0010-qa.html: missing")

    pg_test = ROOT / "postgresql" / "test.html"
    if pg_test.exists():
        n = count(pg_test.read_text(encoding="utf-8"), r"data-test-question")
        if n != 18:
            issues.append(f"{pg_test.name}: expected 18 questions, got {n}")
    else:
        issues.append("postgresql/test.html: missing")

    pg_hub = ROOT / "postgresql" / "index.html"
    if pg_hub.exists():
        n = count(pg_hub.read_text(encoding="utf-8"), r'class="project-card pg-card"')
        if n != 6:
            issues.append(f"{pg_hub.name}: expected 6 block cards, got {n}")
    else:
        issues.append("postgresql/index.html: missing")

    if issues:
        for issue in issues:
            print(issue, file=sys.stderr)
        return 1
    print("OK: 8 briefings, 24 test questions, 34 Q&A items, 18 PostgreSQL questions")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
