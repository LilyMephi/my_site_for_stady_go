#!/usr/bin/env python3
"""Build reference/glossary.html from GLOSSARY.md.

Usage:
    python3 scripts/build_glossary.py
    python3 scripts/build_glossary.py --check

GLOSSARY.md is the canonical source. The HTML page keeps the same group
structure, so anchors (#go, #data, #distributed, #infra, #ai) stay stable.
"""

from __future__ import annotations

import argparse
import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "GLOSSARY.md"
TARGET = ROOT / "reference" / "glossary.html"

GROUP_IDS = {
    "Go и конкурентность": "go",
    "Данные и SQL": "data",
    "Распределённые системы": "distributed",
    "Инфраструктура и эксплуатация": "infra",
    "AI / RAG": "ai",
}

PG_TERMS = {
    "N+1 запрос": "01-sql-basics.html",
    "Уровень изоляции (isolation level)": "03-transactions-concurrency.html",
    "MVCC (multiversion concurrency control)": "05-performance-mvcc.html",
    "SSI (serializable snapshot isolation)": "03-transactions-concurrency.html",
    "Write skew": "03-transactions-concurrency.html",
    "Идемпотентность (idempotency)": "04-idempotency-outbox.html",
    "Outbox": "04-idempotency-outbox.html",
    "EXPLAIN": "05-performance-mvcc.html",
}

PAGE = """<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Словарь терминов | Middle Go</title>
<link rel="stylesheet" href="../assets/course.css">
</head>
<body>
<header class="site-header">
  <div class="inner">
    <a class="brand" href="../lessons/0000-course-map.html">Middle Go · курс</a>
    <nav aria-label="Основная навигация">
      <a href="../lessons/0000-course-map.html">Маршрут</a>
      <a href="../lessons/0009-knowledge-check.html">Тесты</a>
      <a href="../lessons/0010-qa.html">Q&amp;A</a>
      <a href="../postgresql/index.html">PostgreSQL</a>
      <a href="stack-map.html">Стек</a>
      <a href="glossary.html">Словарь</a>
      <a href="go-cheatsheet.html">Шпаргалка</a>
      <a href="site-guide.html">Гид</a>
    </nav>
  </div>
</header>

<main class="wide">
  <p class="breadcrumbs"><a href="../lessons/0000-course-map.html">Курс</a><span>/</span>Словарь</p>
  <p class="kicker">Reference · язык курса</p>
  <h1>Словарь терминов</h1>
  <p class="lede">Один термин — одно значение. Этот словарь фиксирует язык курса, чтобы уроки, код и code review
  говорили об одном и том же. Стартовый набор задаёт язык; термин считается освоенным после практики.</p>

  <div class="callout tip">
    <span class="callout-title">Как пользоваться</span>
    <p>Не читайте словарь подряд. Открывайте его, когда встретили термин в проекте, и возвращайтесь к определению
    после того, как применили его в коде. Канонический список для правок — <code>GLOSSARY.md</code> в корне.</p>
  </div>

{groups}
  <p class="small">Вернуться к <a href="../lessons/0000-course-map.html">маршруту курса</a> или к
  <a href="stack-map.html">карте стека</a>.</p>
</main>

<footer class="site-footer">
  <p>Middle Go · практический курс. Страница сгенерирована из <code>GLOSSARY.md</code>;
  пересборка: <code>python3 scripts/build_glossary.py</code>.</p>
</footer>
</body>
</html>
"""


def inline(text: str) -> str:
    """Convert the small subset of inline Markdown used in GLOSSARY.md."""
    text = html.escape(text, quote=False)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\w)_([^_]+)_(?!\w)", r"<em>\1</em>", text)
    return text


def parse_terms(text: str):
    """Yield (group, name, definition, avoid) preserving document order."""
    group = None
    name = None
    body: list[str] = []

    def flush():
        nonlocal name, body
        if name is None:
            return
        raw = "\n".join(body).strip()
        marker = "_Не путать_:"
        if marker in raw:
            definition, avoid = raw.split(marker, 1)
        else:
            definition, avoid = raw, ""
        yield group, name, definition.strip(), avoid.strip()
        name = None
        body = []

    for line in text.splitlines():
        if line.startswith("## "):
            yield from flush()
            group = line[3:].strip()
            continue
        match = re.match(r"^\*\*(.+?)\*\*:\s*$", line)
        if match:
            yield from flush()
            name = match.group(1).strip()
            continue
        if name is not None:
            body.append(line)
    yield from flush()


def split_name(name: str) -> tuple[str, str]:
    """Split 'Горутина (goroutine)' into ('Горутина', 'goroutine')."""
    match = re.match(r"^(.*?)\s*\((.+)\)$", name)
    if match:
        return match.group(1).strip(), match.group(2).strip()
    return name, ""


def render() -> str:
    text = SOURCE.read_text(encoding="utf-8")
    groups: dict[str, list[tuple[str, str, str]]] = {}
    order: list[str] = []
    for group, name, definition, avoid in parse_terms(text):
        if group is None:
            continue
        if group not in groups:
            groups[group] = []
            order.append(group)
        groups[group].append((name, definition, avoid))

    blocks = []
    for group in order:
        gid = GROUP_IDS.get(group, re.sub(r"[^a-z0-9]+", "-", group.lower()).strip("-"))
        cards = []
        for name, definition, avoid in groups[group]:
            ru, en = split_name(name)
            heading = inline(ru)
            if en:
                heading += f' <span class="en">{inline(en)}</span>'
            card = [
                '    <article class="term">',
                f"      <h3>{heading}</h3>",
                f"      <p>{inline(definition)}</p>",
            ]
            slug = PG_TERMS.get(name)
            if slug:
                card.append(
                    f'      <p class="avoid"><a href="../postgresql/{slug}">Раздел PostgreSQL →</a></p>'
                )
            if avoid:
                card.append(f'      <p class="avoid">Не путать: {inline(avoid)}</p>')
            card.append("    </article>")
            cards.append("\n".join(card))
        blocks.append(
            f'  <h2 id="{gid}">{inline(group)}</h2>\n'
            '  <div class="glossary-grid">\n'
            + "\n".join(cards)
            + "\n  </div>"
        )
    return PAGE.format(groups="\n\n".join(blocks))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="fail if the generated page is stale")
    args = parser.parse_args()

    page = render()
    if args.check:
        current = TARGET.read_text(encoding="utf-8") if TARGET.exists() else ""
        if current != page:
            print(f"STALE: {TARGET.relative_to(ROOT)} is not generated from GLOSSARY.md", file=sys.stderr)
            return 1
        print(f"OK: {TARGET.relative_to(ROOT)}")
        return 0

    TARGET.write_text(page, encoding="utf-8")
    print(f"wrote {TARGET.relative_to(ROOT)} ({len(page.splitlines())} lines)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
