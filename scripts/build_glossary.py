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

import site_shell as shell

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "GLOSSARY.md"
TARGET = ROOT / "reference" / "glossary.html"

GROUP_IDS = {
    "Go and concurrency": "go",
    "Data and SQL": "data",
    "Fintech and money": "fintech",
    "Distributed systems": "distributed",
    "Infrastructure and operations": "infra",
    "AI / RAG": "ai",
}

PG_TERMS = {
    "N+1 query": "01-sql-basics.html",
    "Isolation level": "03-transactions-concurrency.html",
    "MVCC (multiversion concurrency control)": "05-performance-mvcc.html",
    "SSI (serializable snapshot isolation)": "03-transactions-concurrency.html",
    "Write skew": "03-transactions-concurrency.html",
    "Idempotency": "04-idempotency-outbox.html",
    "Outbox": "04-idempotency-outbox.html",
    "EXPLAIN": "05-performance-mvcc.html",
}

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Glossary | Middle Go</title>
{meta_block}
<link rel="stylesheet" href="../assets/course.css">
</head>
<body>
{header}

<main class="wide" id="main">
  <p class="breadcrumbs"><a href="../lessons/0000-course-map.html">Course</a><span>/</span>Glossary</p>
  <p class="kicker">Reference · course language</p>
  <h1>Glossary</h1>
  <p class="lede">One term — one meaning. This glossary fixes the language of the course so lessons, code and code review
  speak about the same things. The starter set defines the language; a term is considered learned after practice.</p>

  <div class="callout tip">
    <span class="callout-title">How to use</span>
    <p>Do not read the glossary from start to finish. Open it when you encounter a term in a project, and return to the definition
    after you have applied it in code. The canonical list for edits is <code>GLOSSARY.md</code> in the repository root.</p>
  </div>

{groups}
  <p class="small">Return to the <a href="../lessons/0000-course-map.html">course route</a> or to the
  <a href="stack-map.html">stack map</a>.</p>
</main>

<footer class="site-footer">
  <p>Middle Go · practical course. This page is generated from <code>GLOSSARY.md</code>;
  rebuild: <code>python3 scripts/build_glossary.py</code>.</p>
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
        marker = "_Not to be confused with_:"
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
    """Split 'Goroutine (goroutine)' into ('Goroutine', 'goroutine')."""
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
                    f'      <p class="avoid"><a href="../postgresql/{slug}">PostgreSQL section →</a></p>'
                )
            if avoid:
                card.append(f'      <p class="avoid">Not to be confused with: {inline(avoid)}</p>')
            card.append("    </article>")
            cards.append("\n".join(card))
        blocks.append(
            f'  <h2 id="{gid}">{inline(group)}</h2>\n'
            '  <div class="glossary-grid">\n'
            + "\n".join(cards)
            + "\n  </div>"
        )
    meta_block = shell.head_meta(
        "Glossary | Middle Go",
        "One term — one meaning. The glossary fixes the language of the course so lessons, code "
        "and code review speak about the same things.",
        "reference/glossary.html",
        1,
    )
    return PAGE.format(
        groups="\n\n".join(blocks),
        header=shell.header(1, "glossary", current_path="reference/glossary.html"),
        meta_block=meta_block,
    )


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
