#!/usr/bin/env python3
"""Build the PostgreSQL learning section from reference/research/postgresql.

Usage:
    python3 scripts/build_postgresql.py
    python3 scripts/build_postgresql.py --check

The Markdown files under reference/research/postgresql stay canonical. This
script renders them into a themed HTML section at postgresql/:

- index.html                  — hub with chapter cards, progress and filters;
- 01..06-*.html               — six blocks with sidebar navigation and quiz;
- practice.html               — task tracker over the 30+ exercises;
- cheatsheet.html             — searchable command reference;
- resources.html              — searchable source list;
- test.html                   — 18-question scored knowledge check.

It also copies compose.yaml and init/ so the quick-start links keep working.
"""

from __future__ import annotations

import argparse
import html
import re
import shutil
import subprocess
import sys
from pathlib import Path

import site_shell as shell

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "reference" / "research" / "postgresql"
OUT = ROOT / "postgresql"


BLOCKS = [
    {
        "id": "01",
        "file": "01-sql-basics.md",
        "slug": "01-sql-basics",
        "label": "SQL",
        "projects": ["01", "04"],
        "summary": "CRUD, NULL, keyset pagination, RETURNING, JOIN, CTE, aggregates, and windows.",

        "ideas": ['NULL means "unknown": comparing with it yields NULL.', 'Keyset pagination is cheaper than OFFSET at depth.', 'RETURNING removes the race and a second round-trip.', 'Windows do not collapse rows; GROUP BY does.'],        "tags": ["SELECT", "keyset", "RETURNING", "windows"],
        "quiz": [
            {
                "q": "What does <code>NOT IN (SELECT ...)</code> return if the subquery contains <code>NULL</code>?",
                "correct": "No rows: the condition becomes NULL",
                "wrong": ["All rows", "A syntax error", "Only NULL rows"],
                "why": "Comparing with NULL yields NULL, and WHERE only passes true. Use NOT EXISTS or a positive condition.",
            },
            {
                "q": "Which index is needed for keyset pagination <code>WHERE (created_at, id) &lt; ($1, $2) ORDER BY created_at DESC, id DESC</code>?",
                "correct": "Composite B-tree <code>(created_at, id)</code>",
                "wrong": ["GIN on created_at", "BRIN on id", "Hash on created_at"],
                "why": "Row comparison uses B-tree operators, and the index must repeat the sort order and the id tiebreaker.",
            },
            {
                "q": "Why is <code>INSERT ... RETURNING</code> better than a pair of <code>INSERT</code> + <code>SELECT</code>?",
                "correct": "Returns the rows of this command in one snapshot with no race",
                "wrong": ["Compresses WAL", "Disables triggers", "Does not require a transaction"],
                "why": "RETURNING is a property of atomicity: a second SELECT could see a row already modified by a concurrent transaction.",
            },
        ],
    },
    {
        "id": "02",
        "file": "02-schema-design.md",
        "slug": "02-schema-design",
        "label": "Schema",
        "projects": ["01", "04"],
        "summary": "Types, constraints, indexes derived from constraints, schema patterns, and safe migrations.",

        "ideas": ['timestamptz for points in time, numeric for money.', 'Constraints are a database contract, not a comment.', 'FK does not create an index automatically.', 'Migrations: expand/contract and CONCURRENTLY.'],        "tags": ["DDL", "numeric", "timestamptz", "migrations"],
        "quiz": [
            {
                "q": "Which type should store a point in time in an application?",
                "correct": "<code>timestamptz</code>",
                "wrong": ["<code>timestamp</code> without time zone", "<code>date</code>", "<code>text</code>"],
                "why": "timestamptz stores UTC, and the time zone is applied at the boundary. timestamp without time zone silently ignores the offset.",
            },
            {
                "q": "What should you choose for money in PostgreSQL?",
                "correct": "<code>numeric</code> or <code>bigint</code> in minor units",
                "wrong": ["<code>float8</code>", "<code>real</code>", "<code>money</code> for a portable application"],
                "why": "float loses precision, and money depends on lc_monetary. Exact arithmetic means numeric or integer cents.",
            },
            {
                "q": "What does <code>uuidv7()</code> give compared to v4?",
                "correct": "Time-ordered values fit better at the right edge of the B-tree",
                "wrong": ["Guarantees uniqueness without an index", "Encrypts the identifier", "Replaces the primary key"],
                "why": "v7 includes time and grows monotonically, so inserts are more local. Uniqueness is still ensured by PK/UNIQUE.",
            },
        ],
    },
    {
        "id": "03",
        "file": "03-transactions-concurrency.md",
        "slug": "03-transactions-concurrency",
        "label": "Transactions",
        "projects": ["01", "02", "04"],
        "summary": "ACID, isolation levels, FOR UPDATE, SKIP LOCKED, deadlocks, and advisory locks.",

        "ideas": ['Read Committed is the default; Serializable requires retries.', 'FOR UPDATE protects a row, SKIP LOCKED — a queue.', 'Deadlocks are fixed by lock ordering.', 'A long transaction blocks VACUUM.'],        "tags": ["ACID", "SERIALIZABLE", "deadlock", "SKIP LOCKED"],
        "quiz": [
            {
                "q": "What is the default isolation level in PostgreSQL?",
                "correct": "Read Committed",
                "wrong": ["Repeatable Read", "Serializable", "Read Uncommitted"],
                "why": "PostgreSQL accepts Read Uncommitted syntactically but behaves like Read Committed.",
            },
            {
                "q": "What should you do on SQLSTATE <code>40001</code> in Serializable?",
                "correct": "Retry the whole transaction from a new snapshot with backoff",
                "wrong": ["Continue from a savepoint", "Ignore the error", "Permanently downgrade isolation to RC"],
                "why": "A serialization failure means the transaction was not applied. Retry the entire transaction, not a single query.",
            },
            {
                "q": "Why is <code>SKIP LOCKED</code> not suitable for money transfers?",
                "correct": "It can skip a row already being processed by another worker",
                "wrong": ["It locks the whole table", "It does not work inside a transaction", "It requires Serializable"],
                "why": "SKIP LOCKED is designed for queues. For money, you need a consistent lock on all participating rows.",
            },
        ],
    },
    {
        "id": "04",
        "file": "04-idempotency-outbox.md",
        "slug": "04-idempotency-outbox",
        "label": "Idempotency",
        "projects": ["01", "02", "04"],
        "summary": "Idempotency keys, ON CONFLICT, transactional outbox, relay, and cleanup.",

        "ideas": ['An idempotency key is state, not a flag.', 'ON CONFLICT is atomic; an empty RETURNING means the key is taken.', 'Outbox is written in the same transaction as the business change.', 'The relay uses SKIP LOCKED and retries publication.'],        "tags": ["idempotency", "outbox", "ON CONFLICT", "relay"],
        "quiz": [
            {
                "q": "<code>INSERT ... ON CONFLICT DO NOTHING RETURNING key</code> returned 0 rows. What does that mean?",
                "correct": "The key is already taken: read the existing record",
                "wrong": ["The transaction was rolled back", "The table is empty", "The key is free"],
                "why": 'ON CONFLICT DO NOTHING does not return the conflicting row. An empty RETURNING signals "the key is already ours".',
            },
            {
                "q": "Why is the outbox written in the same transaction as the business change?",
                "correct": "It removes dual write: the event and the change are committed together",
                "wrong": ["It speeds up Kafka", "It replaces the consumer", "It guarantees exactly-once in Kafka"],
                "why": "Outbox does not make delivery exactly-once. It guarantees that the event is not lost and does not diverge from the database.",
            },
            {
                "q": "What should the consumer do on redelivery?",
                "correct": "Check the processed message id in the same transaction",
                "wrong": ["Always crash", "Delete the offset", "Clear the DLQ"],
                "why": "At-least-once means duplicates. An idempotent consumer stores processed ids together with the side effect.",
            },
        ],
    },
    {
        "id": "05",
        "file": "05-performance-mvcc.md",
        "slug": "05-performance-mvcc",
        "label": "Performance",
        "projects": ["01", "04", "05", "08"],
        "summary": "B-tree and GIN, EXPLAIN, statistics, MVCC, VACUUM, bloat, and connection pooling.",

        "ideas": ['An index is built for a query, not "just in case".', 'EXPLAIN ANALYZE shows the actual result, not an estimate.', 'MVCC gives readers a snapshot but creates dead tuples.', 'Pool: MaxConns × instances < max_connections.'],        "tags": ["EXPLAIN", "GIN", "MVCC", "VACUUM", "pgxpool"],
        "quiz": [
            {
                "q": "<code>Seq Scan</code> on a large table with a selective filter — what should you check first?",
                "correct": "Selectivity and the availability of a suitable index",
                "wrong": ["Increase the connection pool", "Disable autovacuum", "Permanently enable <code>enable_seqscan=off</code>"],
                "why": "Start with the plan and statistics. Disabling seqscan is only a diagnostic technique, not a production setting.",
            },
            {
                "q": "What does <code>Buffers: shared read</code> mean in EXPLAIN?",
                "correct": "Pages were read from disk, not from shared buffers",
                "wrong": ["Data was already cached", "The index was not used", "Sorting spilled to disk"],
                "why": "hit means the page was in cache; read means it had to be read from disk. This is a key I/O signal.",
            },
            {
                "q": "Why run <code>ANALYZE</code> after a bulk load?",
                "correct": "Update statistics so the planner estimates rows more accurately",
                "wrong": ["Free disk space", "Rebuild all indexes", "Delete dead tuples"],
                "why": "Without fresh statistics, estimated rows diverge from actual rows and the wrong plan is chosen.",
            },
        ],
    },
    {
        "id": "06",
        "file": "06-go-ecosystem.md",
        "slug": "06-go-ecosystem",
        "label": "Go",
        "projects": ["01", "04", "05"],
        "summary": "pgx/v5, pgxpool, pgtype, sqlc, migrations, SQLSTATE, and integration tests.",

        "ideas": ['pgxpool is the main pool for a service.', 'Errors are inspected by SQLSTATE via errors.As.', 'rows.Close() and rows.Err() are mandatory.', 'sqlc generates code; migrations are applied separately.'],        "tags": ["pgx", "pgxpool", "sqlc", "goose", "testcontainers"],
        "quiz": [
            {
                "q": "How do you get SQLSTATE from a pgx error?",
                "correct": "<code>errors.As(err, &amp;pgErr)</code> and <code>pgErr.Code</code>",
                "wrong": ["Compare <code>err.Error()</code>", "Compare with <code>pgx.ErrNoRows</code>", "Via <code>recover()</code>"],
                "why": "The error code is a structured field <code>*pgconn.PgError</code>. Error text is localized and unstable.",
            },
            {
                "q": "What is mandatory after a successful <code>pool.Query</code>?",
                "correct": "<code>defer rows.Close()</code> and checking <code>rows.Err()</code>",
                "wrong": ["<code>pool.Close()</code>", "<code>tx.Commit()</code>", "<code>runtime.GC()</code>"],
                "why": "Unclosed rows hold a connection, and an iteration error is only visible via rows.Err().",
            },
            {
                "q": "Why should you not hold a transaction during an HTTP call?",
                "correct": "A long transaction holds a connection and locks, and blocks VACUUM",
                "wrong": ["pgx forbids HTTP", "The transaction becomes read-only", "Kafka closes the offset"],
                "why": "An external call inside a transaction stretches locks and increases the risk of timeouts and deadlocks.",
            },
        ],
    },
]

REFERENCES = [
    {
        "file": "PRACTICE.md",
        "slug": "practice",
        "label": "Practice",
        "title": "Practice: end-to-end mini-ledger",
        "summary": "44 tasks across all six blocks: from CRUD and keyset to outbox, EXPLAIN, and pgx.",
    },
    {
        "file": "CHEATSHEET.md",
        "slug": "cheatsheet",
        "label": "Cheatsheet",
        "title": "PostgreSQL: cheat sheet for Go developers",
        "summary": "psql, types, keyset, locks, indexes, EXPLAIN, SQLSTATE, pgx, and PgBouncer.",
    },
    {
        "file": "RESOURCES.md",
        "slug": "resources",
        "label": "Resources",
        "title": "Resources for learning PostgreSQL",
        "summary": "Official documentation, practice tools, books, blogs, and Go ecosystem tools.",
    },
]

TOC_TITLES = {
    "01": "SQL",
    "02": "Schema",
    "03": "Transactions",
    "04": "Idempotency",
    "05": "Performance",
    "06": "Go",
}


def run_pandoc(md: str, source: Path) -> str:
    try:
        result = subprocess.run(
            [
                "pandoc",
                "--from=markdown",
                "--to=html5",
                "--no-highlight",
                "--section-divs",
            ],
            input=md,
            text=True,
            capture_output=True,
            check=True,
        )
    except FileNotFoundError:
        raise SystemExit("pandoc is required: install pandoc and re-run")
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f"pandoc failed for {source}:\n{exc.stderr}")

    body = result.stdout
    body = re.sub(
        r'<pre class="([^"]+)"><code>',
        r'<pre class="\1"><code class="language-\1">',
        body,
    )
    body = body.replace("<pre><code>", '<pre><code class="language-plaintext">')
    return shell.deinline_widths(body)


def rewrite_links(body: str) -> str:
    body = re.sub(r'href="([^"]+)\.md(#[^"]*)?"', r'href="\1.html\2"', body)
    body = re.sub(r'href="README\.html(#[^"]*)?"', r'href="index.html\1"', body)
    return body


def parse_markdown(path: Path) -> tuple[str, dict[str, str], str]:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    title = ""
    if lines and lines[0].startswith("# "):
        title = lines[0][2:].strip()
        lines = lines[1:]

    first_h2 = next((i for i, line in enumerate(lines) if line.startswith("## ")), len(lines))
    intro = lines[:first_h2]
    body_md = "\n".join(lines[first_h2:]).strip()

    meta: dict[str, str] = {}
    current = None
    for raw in intro:
        line = raw.strip()
        match = re.match(r"^\*\*(.+?):\*\*\s*(.*)$", line)
        if match:
            current = match.group(1).strip()
            meta[current] = match.group(2).strip()
        elif not line:
            current = None
        elif line.startswith(">"):
            current = None
        elif current:
            meta[current] += " " + line

    for key, value in list(meta.items()):
        meta[key] = re.sub(r"\s+", " ", value).strip()
    return title, meta, body_md


def toc_from_body(body: str, include_h3: bool = False) -> list[tuple[str, str, int]]:
    items = []
    for anchor, level, raw in re.findall(
        r'<section id="([^"]+)" class="level([23])">\s*<h[23][^>]*>(.*?)</h[23]>',
        body,
        re.S,
    ):
        depth = int(level)
        if depth == 3 and not include_h3:
            continue
        label = re.sub(r"<[^>]+>", "", raw)
        label = html.unescape(label)
        label = re.sub(r"\s+", " ", label).strip()
        items.append((anchor, label, depth))
    return items


def sidebar(toc: list[tuple[str, str, int]], active: str | None) -> str:
    chapter_links = []
    for block in BLOCKS:
        cls = ' class="is-active"' if block["id"] == active else ""
        chapter_links.append(
            f'<a href="{block["slug"]}.html"{cls}>Block {block["id"]} · {TOC_TITLES[block["id"]]}</a>'
        )
    chapter_links.append('<a href="practice.html">Practice</a>')
    chapter_links.append('<a href="cheatsheet.html">Cheatsheet</a>')
    chapter_links.append('<a href="resources.html">Resources</a>')
    chapter_links.append('<a href="test.html">Test · 18 questions</a>')

    toc_parts = []
    for anchor, label, depth in toc:
        cls = ' class="is-sub"' if depth == 3 else ""
        toc_parts.append(f'<a href="#{anchor}"{cls}>{html.escape(label)}</a>')
    toc_links = "\n        ".join(toc_parts)
    return f"""<aside class="theory-toc" aria-label="PostgreSQL section contents">
      <span class="toc-title">On this page</span>
      {toc_links}
      <div class="pg-related">
        <span class="toc-title">PostgreSQL blocks</span>
        {" ".join(chapter_links)}
      </div>
    </aside>"""


def header(active: str, prefix: str = "", current_path: str | None = None) -> str:
    if active in {"index", ""}:
        key = "postgresql"
    else:
        key = f"pg-{active}"
    return shell.header(1, key, current_path=current_path)


def footer(text: str) -> str:
    return f"""<footer class="site-footer">
  <p>{text}</p>
</footer>"""


def page_shell(
    title: str,
    body: str,
    active: str,
    scripts: str = "",
    description: str = "",
    rel_path: str = "",
) -> str:
    page_title = f"{title} | Middle Go"
    meta_block = shell.head_meta(page_title, description or title, rel_path, 1, lang="en")
    if '<main id="main"' not in body:
        body = body.replace("<main", '<main id="main"', 1)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(page_title)}</title>
{meta_block}
<link rel="stylesheet" href="../assets/course.css">
<link rel="stylesheet" href="../assets/highlight.css">
</head>
<body>
{header(active, current_path=rel_path)}
{body}
{shell.highlight_scripts(body, 1)}
{scripts}
<script src="../assets/postgresql.js" defer></script>
</body>
</html>
"""



def inline_md(text: str) -> str:
    text = html.escape(text, quote=False)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    return text


def sentence(text: str) -> str:
    text = text.strip()
    if text and text[0].islower():
        text = text[0].upper() + text[1:]
    return text




def rotate_options(options: list[str], index: int) -> list[str]:
    shift = index % len(options)
    return options[shift:] + options[:shift]


def quiz_markup(questions: list[dict]) -> str:
    parts = []
    for n, item in enumerate(questions, 1):
        options = [item["correct"]] + item["wrong"]
        ordered = rotate_options(options, n)
        buttons = "\n          ".join(
            f'<button type="button" data-correct="{"true" if opt == item["correct"] else "false"}">{opt}</button>'
            for opt in ordered
        )
        explanation = html.escape(item["why"], quote=True)
        parts.append(
            f"""<div class="quiz" data-quiz data-explanation="{explanation}">
        <p class="quiz-q"><span class="test-num">{n:02d}</span> {item["q"]}</p>
        <div class="quiz-options">
          {buttons}
        </div>
        <p class="quiz-feedback" aria-live="polite"></p>
      </div>"""
        )
    return "\n      ".join(parts)


def build_chapter(block: dict) -> str:
    path = SRC / block["file"]
    title, meta, body_md = parse_markdown(path)
    body = rewrite_links(run_pandoc(body_md, path))
    toc = toc_from_body(body, include_h3=True)
    if not toc:
        raise SystemExit(f"No h2 sections found in {path}")

    goal = meta.get("Goal", block["summary"])
    date = meta.get("Date", "09.12.2026")
    projects = meta.get("Course projects", ", ".join(block["projects"]))
    quiz = quiz_markup(block["quiz"])

    content = f"""<main class="wide">
  <p class="breadcrumbs"><a href="../lessons/0000-course-map.html">Course</a><span>/</span><a href="index.html">PostgreSQL</a><span>/</span>Block {block["id"]}</p>
  <p class="kicker">PostgreSQL · block {block["id"]} · {block["label"]}</p>
  <h1>{html.escape(title)}</h1>
  <p class="lede">{sentence(inline_md(goal))}</p>

  <div class="meta-grid">
    <div class="meta"><span class="label">Block</span><span class="value">{block["id"]} · {block["label"]}</span></div>
    <div class="meta"><span class="label">Projects</span><span class="value">{html.escape(projects)}</span></div>
    <div class="meta"><span class="label">PG version</span><span class="value">19.0 · examples 18+</span></div>
    <div class="meta"><span class="label">Last verified</span><span class="value">{html.escape(date)}</span></div>
  </div>

  <div class="pg-chapter-banner">
    <div>
      <span class="label">Key ideas of the block</span>
      <ul class="summary-list">
        {"".join(f"<li>{inline_md(item)}</li>" for item in block["ideas"])}
      </ul>
    </div>
    <label class="pg-complete">
      <input type="checkbox" data-pg-block="{block["id"]}">
      <span>Block complete</span>
    </label>
  </div>

  <div class="theory-layout">
    {sidebar(toc, block["id"])}
    <div class="theory-content">
{body}

      <section id="quiz">
        <h2>Test yourself</h2>
        <p class="small">Three questions on the key decisions of the block. An explanation appears after you answer.</p>
        <div class="pg-quiz">
      {quiz}
        </div>
      </section>

      <section id="next">
        <h2>What's next</h2>
        <p>Reinforce the block with practice and check yourself with the test. Exercises are in the <a href="practice.html">end-to-end mini-ledger</a>;
        everyday commands are in the <a href="cheatsheet.html">cheat sheet</a>.</p>
        <div class="project-grid">
          <a class="project-card" href="practice.html">
            <span class="num">Practice</span>
            <h3>Block exercises</h3>
            <p>Query first, then read. The checklist closes once you reproduce it.</p>
          </a>
          <a class="project-card" href="test.html">
            <span class="num">Test</span>
            <h3>18 questions</h3>
            <p>All six blocks, explanations, and an overall result.</p>
          </a>
        </div>
      </section>

      <nav class="lesson-nav" aria-label="Block navigation">
        <a href="{chapter_prev(block)}">← {chapter_prev_label(block)}</a>
        <a class="next" href="{chapter_next(block)}">{chapter_next_label(block)} →</a>
      </nav>
    </div>
  </div>
</main>

{footer("PostgreSQL for Go backends · block " + block["id"] + ". Canonical source: <code>reference/research/postgresql/" + block["file"] + "</code>.")}"""

    return page_shell(
        f"{block['label']}: block {block['id']}",
        content,
        block["id"],
        '<script src="../assets/quiz.js" defer></script>',
        description=inline_md(goal),
        rel_path=f"postgresql/{block['slug']}.html",
    )


def chapter_prev(block: dict) -> str:
    idx = BLOCKS.index(block)
    if idx == 0:
        return "index.html"
    return f'{BLOCKS[idx - 1]["slug"]}.html'


def chapter_prev_label(block: dict) -> str:
    idx = BLOCKS.index(block)
    if idx == 0:
        return "PostgreSQL section"
    return f'Block {BLOCKS[idx - 1]["id"]} · {TOC_TITLES[BLOCKS[idx - 1]["id"]]}'


def chapter_next(block: dict) -> str:
    idx = BLOCKS.index(block)
    if idx == len(BLOCKS) - 1:
        return "practice.html"
    return f'{BLOCKS[idx + 1]["slug"]}.html'


def chapter_next_label(block: dict) -> str:
    idx = BLOCKS.index(block)
    if idx == len(BLOCKS) - 1:
        return "Practice"
    return f'Block {BLOCKS[idx + 1]["id"]} · {TOC_TITLES[BLOCKS[idx + 1]["id"]]}'


def build_reference(ref: dict) -> str:
    path = SRC / ref["file"]
    title, meta, body_md = parse_markdown(path)
    body = rewrite_links(run_pandoc(body_md, path))
    toc = toc_from_body(body)
    lede = (
        meta.get("Goal")
        or meta.get("Rule")
        or meta.get("How to use")
        or ref["summary"]
    )
    date = meta.get("Date") or meta.get("Link check date") or "09.12.2026"

    toolbar = ""
    if ref["slug"] in {"cheatsheet", "resources"}:
        toolbar = f"""
  <div class="pg-toolbar">
    <label class="pg-search-label">
      <span class="sr-only">Search this section</span>
      <input class="qa-search" type="search" placeholder="Find a command, type, or source…" data-pg-filter-page>
    </label>
    <span class="qa-count" data-pg-filter-count></span>
  </div>
  <p class="qa-empty" data-pg-empty>Nothing found. Try another query.</p>"""

    task_panel = ""
    if ref["slug"] == "practice":
        task_panel = """
  <section class="progress-panel pg-task-panel" data-pg-task-progress>
    <div class="progress-panel-head">
      <div><span class="kicker">Practice tracker</span><h2 data-pg-task-title>0 of 0 tasks</h2></div>
      <span class="progress-percent" data-pg-task-percent>0%</span>
    </div>
    <div class="progress-track"><div class="progress-fill" data-pg-task-fill></div></div>
    <p class="progress-hint">Mark tasks after you get a result and explain it. Progress is stored in this browser.</p>
    <div class="progress-actions"><button class="button ghost" type="button" data-pg-task-reset>Reset practice</button></div>
  </section>"""

    content = f"""<main class="wide">
  <p class="breadcrumbs"><a href="../lessons/0000-course-map.html">Course</a><span>/</span><a href="index.html">PostgreSQL</a><span>/</span>{ref["label"]}</p>
  <p class="kicker">PostgreSQL · {ref["label"]}</p>
  <h1>{html.escape(title)}</h1>
  <p class="lede">{sentence(inline_md(lede))}</p>

  <div class="meta-grid">
    <div class="meta"><span class="label">Type</span><span class="value">{ref["label"]}</span></div>
    <div class="meta"><span class="label">Blocks</span><span class="value">6</span></div>
    <div class="meta"><span class="label">PG version</span><span class="value">19.0 · examples 18+</span></div>
    <div class="meta"><span class="label">Last verified</span><span class="value">{html.escape(date)}</span></div>
  </div>
{task_panel}{toolbar}

  <div class="theory-layout">
    {sidebar(toc, None)}
    <div class="theory-content">
{body}

      <nav class="lesson-nav" aria-label="Section navigation">
        <a href="index.html">← PostgreSQL section</a>
        <a class="next" href="test.html">Test · 18 questions →</a>
      </nav>
    </div>
  </div>
</main>

{footer("PostgreSQL for Go backends · " + ref["label"] + ". Canonical source: <code>reference/research/postgresql/" + ref["file"] + "</code>.")}"""

    return page_shell(
        ref["title"],
        content,
        ref["slug"],
        description=inline_md(lede),
        rel_path=f"postgresql/{ref['slug']}.html",
    )


def build_hub() -> str:
    cards = []
    for block in BLOCKS:
        projects = " ".join(block["projects"])
        search = html.escape(
            block["label"] + " " + block["summary"] + " " + " ".join(block["tags"]),
            quote=True,
        )
        tags = "".join(f'<span class="tag">{html.escape(tag)}</span>' for tag in block["tags"])
        cards.append(
            f"""<a class="project-card pg-card" href="{block["slug"]}.html" data-projects="{projects}" data-block="{block["id"]}" data-search="{search}">
        <span class="num">Block {block["id"]} · {block["label"]}</span>
        <h3>{TOC_TITLES[block["id"]]}</h3>
        <p>{html.escape(block["summary"])}</p>
        <div class="stack">{tags}</div>
        <div class="card-progress" data-pg-card="{block["id"]}">
          <div class="card-progress-meta"><span class="progress-state todo" data-pg-card-state>Not started</span><span class="card-count" data-pg-card-count>0 / 1</span></div>
          <div class="mini-track"><div class="mini-fill" data-pg-card-fill></div></div>
        </div>
      </a>"""
        )

    ref_cards = []
    for ref in REFERENCES:
        ref_cards.append(
            f"""<a class="guide-card" href="{ref["slug"]}.html">
        <span class="label">{ref["label"]}</span>
        <strong>{html.escape(ref["title"])}</strong>
        <span>{html.escape(ref["summary"])}</span>
      </a>"""
        )

    content = f"""<main class="wide">
  <p class="breadcrumbs"><a href="../lessons/0000-course-map.html">Course</a><span>/</span>PostgreSQL</p>
  <p class="kicker">PostgreSQL · standalone section · 6 blocks</p>
  <h1>PostgreSQL for Go backends</h1>
  <p class="lede">Six blocks from SQL and schema to transactions, idempotency, EXPLAIN, and pgx.
  The material is verified against PostgreSQL 19.0 documentation; examples are compatible with 18+. This deepens
  topics from projects <a href="../lessons/0001-project-taskflow.html">01 TaskFlow</a>,
  <a href="../lessons/0002-project-pulse.html">02 Pulse</a>,
  <a href="../lessons/0004-project-ledger.html">04 Ledger</a>,
  <a href="../lessons/0005-project-beacon.html">05 Beacon</a> and
  <a href="../lessons/0008-project-sage.html">08 Sage</a>.</p>

  <div class="stat-grid">
    <div class="stat"><span class="num">6</span><span class="desc">blocks: SQL → Go</span></div>
    <div class="stat"><span class="num">44</span><span class="desc">practice tasks</span></div>
    <div class="stat"><span class="num">18</span><span class="desc">test questions</span></div>
    <div class="stat"><span class="num">18+</span><span class="desc">PostgreSQL version</span></div>
  </div>

  <section class="progress-panel" id="pg-progress" data-pg-progress>
    <div class="progress-panel-head">
      <div><span class="kicker">Section progress</span><h2 data-pg-title>0 of 6 blocks</h2></div>
      <span class="progress-percent" data-pg-percent>0%</span>
    </div>
    <div class="progress-track"><div class="progress-fill" data-pg-fill></div></div>
    <p class="progress-next" data-pg-next>Start with block 1: SQL and pagination.</p>
    <div class="progress-actions">
      <a class="button primary" data-pg-continue href="01-sql-basics.html">Start</a>
      <a class="button ghost" href="test.html">Take the test</a>
      <button class="button ghost" type="button" data-pg-reset>Reset progress</button>
    </div>
    <p class="progress-hint">The "block complete" marks are stored in this browser. No export is needed: this is a course supplement.</p>
  </section>

  <h2 id="blocks">Six blocks</h2>
  <div class="pg-toolbar">
    <label class="pg-search-label">
      <span class="sr-only">Find a block</span>
      <input class="qa-search" type="search" placeholder="Find a topic: keyset, outbox, EXPLAIN…" data-pg-search>
    </label>
    <div class="pg-filter" data-pg-filter>
      <button type="button" class="is-active" data-filter="all">All</button>
      <button type="button" data-filter="01">01 TaskFlow</button>
      <button type="button" data-filter="02">02 Pulse</button>
      <button type="button" data-filter="04">04 Ledger</button>
      <button type="button" data-filter="05">05 Beacon</button>
      <button type="button" data-filter="08">08 Sage</button>
    </div>
  </div>
  <div class="project-grid pg-chapter-grid" data-pg-cards>
    {"".join(cards)}
  </div>
  <p class="qa-empty" data-pg-empty>Nothing found. Reset the filter or change your query.</p>

  <h2 id="how">How the section works</h2>
  <div class="guide-grid">
    {"".join(ref_cards)}
    <a class="guide-card" href="test.html">
      <span class="label">Check</span>
      <strong>Test: 18 questions</strong>
      <span>Three questions per block, explanations, and an overall result.</span>
    </a>
  </div>

  <h2 id="route">Route: 6 weeks at 4–6 hours each</h2>
  <div class="timeline">
    <div class="step"><strong>Week 1 · SQL</strong> — CRUD, NULL, keyset pagination, JOIN, CTE, and windows.</div>
    <div class="step"><strong>Week 2 · Schema</strong> — types, constraints, indexes, and lock-free migrations.</div>
    <div class="step"><strong>Week 3 · Transactions</strong> — isolation, FOR UPDATE, SKIP LOCKED, deadlocks.</div>
    <div class="step"><strong>Week 4 · Idempotency</strong> — keys, ON CONFLICT, outbox, and relay.</div>
    <div class="step"><strong>Week 5 · Performance</strong> — indexes, EXPLAIN, MVCC, VACUUM, and pooling.</div>
    <div class="step"><strong>Week 6 · Go</strong> — pgxpool, sqlc, goose, SQLSTATE, and testcontainers.</div>
  </div>

  <h2 id="start">Quick start</h2>
  <p>Start PostgreSQL 18 with the learning schema from the repository root:</p>
  <pre><code class="language-bash">cd reference/research/postgresql
docker compose up -d
docker compose exec db psql -U course -d course</code></pre>
  <p>If port 5432 is taken, set another one:</p>
  <pre><code class="language-bash">POSTGRES_PORT=55432 docker compose up -d
psql "postgres://course:course@localhost:55432/course?sslmode=disable"</code></pre>
  <p class="small">The files <a href="compose.yaml">compose.yaml</a> and
  <a href="init/01-schema.sql">init/01-schema.sql</a> are copied into the section for download.
  <code>sslmode=disable</code> is acceptable only for a local container.</p>

  <h2 id="projects">Connection to course projects</h2>
  <table>
    <thead><tr><th>Project</th><th>Blocks</th><th>What it reinforces</th></tr></thead>
    <tbody>
      <tr><td><a href="../lessons/0001-project-taskflow.html">01 TaskFlow</a></td><td>1, 2, 5, 6</td><td>CRUD, pagination, migrations, indexes, pgx</td></tr>
      <tr><td><a href="../lessons/0002-project-pulse.html">02 Pulse</a></td><td>4</td><td>outbox, idempotent consumers, Kafka</td></tr>
      <tr><td><a href="../lessons/0004-project-ledger.html">04 Ledger</a></td><td>3, 4</td><td>transfers, isolation, FOR UPDATE, idempotency</td></tr>
      <tr><td><a href="../lessons/0005-project-beacon.html">05 Beacon</a></td><td>5</td><td>pg_stat_statements, plans, pooling, latency</td></tr>
      <tr><td><a href="../lessons/0008-project-sage.html">08 Sage</a></td><td>5</td><td>GIN, JSONB; pgvector is a separate topic</td></tr>
    </tbody>
  </table>

  <h2 id="limits">Scope limits</h2>
  <p>The section does not cover replication, logical decoding, backup/PITR, OS and kernel tuning,
  sharding, pgvector, PL/pgSQL in depth, or cluster administration. That is the next track;
  here we cover what a Go developer needs every day.</p>

  <div class="callout">
    <span class="callout-title">Canonical source</span>
    <p>The Markdown files live in <code>reference/research/postgresql/</code>. HTML pages are built
    with <code>python3 scripts/build_postgresql.py</code>; if the documentation and the text disagree,
    the official PostgreSQL documentation takes precedence.</p>
  </div>

  <nav class="lesson-nav" aria-label="Section navigation">
    <a href="../lessons/0000-course-map.html">← Course map</a>
    <a class="next" href="01-sql-basics.html">Block 1 · SQL →</a>
  </nav>
</main>

{footer("PostgreSQL for Go backends · standalone course section. Verified version: 09.12.2026.")}"""

    return page_shell(
        "PostgreSQL for Go backends",
        content,
        "index",
        description=(
            "Six blocks from SQL and schema to transactions, idempotency, EXPLAIN, and pgx. "
            "Practice, cheat sheet, and test for Go backends."
        ),
        rel_path="postgresql/index.html",
    )


def build_test() -> str:
    sections = []
    number = 0
    for block in BLOCKS:
        number_start = number + 1
        questions = []
        for item in block["quiz"]:
            number += 1
            options = rotate_options([item["correct"]] + item["wrong"], number)
            buttons = "\n          ".join(
                f'<button type="button" data-correct="{"true" if opt == item["correct"] else "false"}">{opt}</button>'
                for opt in options
            )
            explanation = html.escape(item["why"], quote=True)
            questions.append(
                f"""<div class="quiz test-question" data-test-question data-explanation="{explanation}">
        <p class="quiz-q"><span class="test-num">{number:02d}</span> {item["q"]}</p>
        <div class="quiz-options">
          {buttons}
        </div>
        <p class="quiz-feedback" aria-live="polite"></p>
      </div>"""
            )
        sections.append(
            f"""<section class="test-section" id="block-{block["id"]}">
      <h2>Block {block["id"]} · {TOC_TITLES[block["id"]]}</h2>
      <p class="small">Topic: <a href="{block["slug"]}.html">{html.escape(block["summary"])}</a></p>
      {"".join(questions)}
    </section>"""
        )

    content = f"""<main>
  <p class="breadcrumbs"><a href="../lessons/0000-course-map.html">Course</a><span>/</span><a href="index.html">PostgreSQL</a><span>/</span>Test</p>
  <p class="kicker">PostgreSQL · 18 questions · 6 blocks</p>
  <h1>PostgreSQL test</h1>
  <p class="lede">Three questions for each block. Answer without hints: this is retrieval practice, not an exam.
  An explanation appears after each answer, and an overall result at the end.</p>

  <div class="callout tip">
    <span class="callout-title">How to use</span>
    <p>Answer all questions first, then review your mistakes using the links to the blocks. 80% and above is
    a solid foundation; 60–79% — revisit weak topics; below 60% — re-read the summary and retake
    the test the next day.</p>
  </div>

  <div class="test-status" aria-live="polite">
    <div class="test-status-grid">
      <div class="test-stat"><span class="label">Answered</span><strong data-test-answered>0 / 18</strong></div>
      <div class="test-stat"><span class="label">Correct</span><strong data-test-correct>0</strong></div>
      <div class="test-stat"><span class="label">Score</span><strong data-test-percent>0%</strong></div>
      <span class="small" data-test-best>Best result: —</span>
      <button class="button ghost" type="button" data-test-reset>Retake</button>
    </div>
    <div class="progress-track"><div class="progress-fill" data-test-fill></div></div>
  </div>

  <nav class="jump-nav" aria-label="Jump to block">
    {" ".join(f'<a href="#block-{b["id"]}">Block {b["id"]} · {TOC_TITLES[b["id"]]}</a>' for b in BLOCKS)}
  </nav>

  <div data-test data-test-key="middle-go-pg-test-best-v1">
    {"".join(sections)}
  </div>

  <div class="test-result" data-test-result hidden></div>

  <nav class="lesson-nav" aria-label="Section navigation">
    <a href="index.html">← PostgreSQL section</a>
    <a class="next" href="cheatsheet.html">Cheatsheet →</a>
  </nav>
</main>

{footer("PostgreSQL for Go backends · 18-question test. Verified version: 09.12.2026.")}"""

    return page_shell(
        "PostgreSQL test",
        content,
        "test",
        '<script src="../assets/test.js" defer></script>',
        description=(
            "Three questions for each PostgreSQL block. Answers without hints, explanations "
            "after answering, and an overall result."
        ),
        rel_path="postgresql/test.html",
    )


def build() -> dict[Path, str]:
    pages: dict[Path, str] = {}
    pages[OUT / "index.html"] = build_hub()
    for block in BLOCKS:
        pages[OUT / f"{block['slug']}.html"] = build_chapter(block)
    for ref in REFERENCES:
        pages[OUT / f"{ref['slug']}.html"] = build_reference(ref)
    pages[OUT / "test.html"] = build_test()
    return pages


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="fail if generated pages are stale")
    args = parser.parse_args()

    pages = build()
    ok = True
    for path, content in pages.items():
        if args.check:
            current = path.read_text(encoding="utf-8") if path.exists() else ""
            if current != content:
                print(f"STALE: {path.relative_to(ROOT)}", file=sys.stderr)
                ok = False
            else:
                print(f"OK: {path.relative_to(ROOT)}")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            print(f"wrote {path.relative_to(ROOT)} ({len(content.splitlines())} lines)")

    if not args.check:
        shutil.copy2(SRC / "compose.yaml", OUT / "compose.yaml")
        if (SRC / "init").exists():
            shutil.copytree(SRC / "init", OUT / "init", dirs_exist_ok=True)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
