#!/usr/bin/env python3
"""Build the HTML pages for the course from Markdown.

Usage:
    python3 scripts/build_theory.py
    python3 scripts/build_theory.py --check

Requires pandoc (tested with 2.17). The Markdown in PROJECT.md and
go_middle_market.md stays the canonical source. This script renders:

- projects/<id>/theory.html — §3 theory only;
- projects/<id>/plan.html   — full PROJECT.md;
- reference/market.html     — full go_middle_market.md.

All projects use the same generator. Project 01 keeps its Dockerfile example
and interview/practice notes in Markdown, so its theory.html is reproducible.
"""

from __future__ import annotations

import argparse
import html
import re
import subprocess
import sys
from pathlib import Path

import markdown
import site_shell as shell

ROOT = Path(__file__).resolve().parents[1]
PROJECTS_DIR = ROOT / "projects"
LESSONS_DIR = ROOT / "lessons"

NAMED_SECTION_MAP = {
    "Application Skeleton": "1",
    "Business Logic, Rules, and Contracts": "2",
    "Acceptance Criteria": "4",
}

MARKDOWN_EXTENSIONS = ["fenced_code", "tables", "nl2br"]

PROJECTS = {
    "01-taskflow": {
        "num": "01",
        "name": "TaskFlow",
        "lesson": "0001-project-taskflow.html",
        "prev_lesson": "0000-course-map.html",
        "prev_label": "Course route",
        "next_lesson": "0002-project-pulse.html",
        "next_label": "Project 02 · Pulse",
        "kicker": "Project 01 · theory · 25–30 minutes",
        "title": "TaskFlow: theory before code",
        "lede": "Full theory for project 01: architecture, HTTP server, errors, PostgreSQL, tests, reliability, "
                "Docker, and CI. Read before M0–M2, then come back here during implementation.",
        "sections": "8",
        "code": "Go · SQL · YAML",
        "level": "Go basics · C++ friendly",
        "artifact": "theory → M0–M6",
        "summary": [
            "Layers inward, interface at the consumer, manual DI.",
            "Server timeouts + request context + graceful shutdown.",
            "Errors are values: sentinel, <code>%w</code>, <code>errors.Is/As</code>, honest HTTP status.",
            "Index for the query, keyset pagination, optimistic locking on <code>version</code>.",
            "Tests: unit + <code>httptest</code> + testcontainers, always <code>-race</code>.",
            "Idempotency, rate limit, and separate <code>/healthz</code> and <code>/readyz</code>.",
        ],
    },
    "02-pulse": {
        "num": "02",
        "name": "Pulse",
        "lesson": "0002-project-pulse.html",
        "prev_lesson": "0001-project-taskflow.html",
        "prev_label": "Project 01 · TaskFlow",
        "next_lesson": "0003-project-mesh.html",
        "next_label": "Project 03 · Mesh",
        "kicker": "Project 02 · theory · 30–35 minutes",
        "title": "Pulse: theory before code",
        "lede": "Full theory for project 02: Kafka, partitions, delivery guarantees, outbox, Redis, ClickHouse, "
                "and pipeline observability. Read before M0–M3.",
        "sections": "8",
        "code": "Go · SQL · Kafka",
        "level": "middle · events",
        "artifact": "theory → M0–M6",
        "summary": [
            "Kafka is a log; ordering only within a partition, and the key determines the partition.",
            "At-least-once + idempotent consumer; dedup in the same transaction as the effect.",
            "Outbox + relay <code>SKIP LOCKED</code> removes dual write.",
            "Commit the offset after processing; retry with backoff, DLQ for poison.",
            "Redis: cache-aside, TTL+jitter, singleflight; in-memory rate limiting does not work in a cluster.",
            "ClickHouse: MergeTree, batches, <code>ORDER BY</code> for queries; lag and DLQ are the main metrics.",
        ],
    },
    "03-mesh": {
        "num": "03",
        "name": "Mesh",
        "lesson": "0003-project-mesh.html",
        "prev_lesson": "0002-project-pulse.html",
        "prev_label": "Project 02 · Pulse",
        "next_lesson": "0004-project-ledger.html",
        "next_label": "Project 04 · Ledger",
        "kicker": "Project 03 · theory · 35–40 minutes",
        "title": "Mesh: theory before code",
        "lede": "Full theory for project 03: protobuf, gRPC, deadlines, service discovery, Kubernetes, Helm, "
                "and call resilience. Read before M0–M2.",
        "sections": "8",
        "code": "Go · protobuf · YAML",
        "level": "middle · gRPC",
        "artifact": "theory → M0–M6",
        "summary": [
            "Proto: never reuse numbers, <code>reserved</code>, add fields; <code>buf breaking</code> in CI.",
            "gRPC: unary/streaming, deadlines, metadata, interceptors.",
            "gRPC + ClusterIP: HTTP/2 pins the stream; headless/client-side LB or mesh.",
            "Resilience: timeout, retry only idempotent calls, breaker, load shedding.",
            "K8s: readiness ≠ liveness, resources, HPA, PDB, non-root.",
            "Helm: chart, values, lint/template; GitOps.",
        ],
    },
    "04-ledger": {
        "num": "04",
        "name": "Ledger",
        "lesson": "0004-project-ledger.html",
        "prev_lesson": "0003-project-mesh.html",
        "prev_label": "Project 03 · Mesh",
        "next_lesson": "0005-project-beacon.html",
        "next_label": "Project 05 · Beacon",
        "kicker": "Project 04 · theory · 35–40 minutes",
        "title": "Ledger: theory before code",
        "lede": "Full theory for project 04: money, double-entry, transaction isolation, locks, "
                "idempotency, reconciliation, and antifraud. Read before M0–M2.",
        "sections": "9",
        "code": "Go · SQL · ClickHouse",
        "level": "middle+ · fintech",
        "artifact": "theory → M0–M6",
        "summary": [
            "Money is <code>int64</code> minor units, not <code>float</code>.",
            "Double-entry: <code>sum(entries)=0</code>, <code>balance=sum(entries)</code>, compensations.",
            "Isolation: RC/RR/Serializable; write skew; retry <code>40001</code>.",
            "Locks: ordering, <code>FOR UPDATE</code>, advisory, deadlocks.",
            "Idempotency: key + hash + unique, in one transaction.",
            "Reconciliation, audit, antifraud; ClickHouse is analytics, not the source of truth.",
        ],
    },
    "05-beacon": {
        "num": "05",
        "name": "Beacon",
        "lesson": "0005-project-beacon.html",
        "prev_lesson": "0004-project-ledger.html",
        "prev_label": "Project 04 · Ledger",
        "next_lesson": "0006-project-operator.html",
        "next_label": "Project 06 · Operator",
        "kicker": "Project 05 · theory · 30–35 minutes",
        "title": "Beacon: theory before code",
        "lede": "Full theory for project 05: benchmarks, pprof, allocations, GC, goroutine leaks, load "
                "tests, SLOs, and traces. Read before M0–M2.",
        "sections": "9",
        "code": "Go · pprof · YAML",
        "level": "middle+ · performance",
        "artifact": "theory → M0–M6",
        "summary": [
            "Baseline → hypothesis → profile → change → measure.",
            "pprof: CPU/heap/allocs/goroutine/block/mutex.",
            "Allocations: escape analysis, prealloc, Builder, Pool; GC and <code>GOMEMLIMIT</code>.",
            "Goroutine leaks: owner, cancel, ticker, <code>goleak</code>.",
            "k6: open model, p99, coordinated omission, soak.",
            "SLO/error budget/burn rate; RED/USE; OTel.",
        ],
    },
    "06-operator": {
        "num": "06",
        "name": "Operator",
        "lesson": "0006-project-operator.html",
        "prev_lesson": "0005-project-beacon.html",
        "prev_label": "Project 05 · Beacon",
        "next_lesson": "0007-project-gate.html",
        "next_label": "Project 07 · Gate",
        "kicker": "Project 06 · theory · 35–40 minutes",
        "title": "Operator: theory before code",
        "lede": "Full theory for project 06: reconcile loop, CRD, controller-runtime, finalizers, webhooks, "
                "Helm, Terraform, and GitOps. Read before M0–M2.",
        "sections": "9",
        "code": "Go · YAML · HCL",
        "level": "middle+ · platform",
        "artifact": "theory → M0–M6",
        "summary": [
            "Reconcile: level-triggered, idempotent, no in-memory state.",
            "CRD: schema, <code>status</code>, versions, printer columns.",
            "controller-runtime: manager, cache, client, predicates, leader election.",
            "Finalizers, ownerRefs, conditions, conflicts.",
            "Webhooks/RBAC: least privilege, non-root.",
            "Helm/Terraform/GitOps: state, modules, drift, Argo CD.",
        ],
    },
    "07-gate": {
        "num": "07",
        "name": "Gate",
        "lesson": "0007-project-gate.html",
        "prev_lesson": "0006-project-operator.html",
        "prev_label": "Project 06 · Operator",
        "next_lesson": "0008-project-sage.html",
        "next_label": "Project 08 · Sage",
        "kicker": "Project 07 · theory · 35–40 minutes",
        "title": "Gate: theory before code",
        "lede": "Full theory for project 07: TLS, PKI, mTLS, crypto/tls, reverse proxy, rate limiting, "
                "hot reload, and Linux operations. Read before M0–M2.",
        "sections": "9",
        "code": "Go · TLS · Linux",
        "level": "middle+ · network",
        "artifact": "theory → M0–M6",
        "summary": [
            "TLS handshake, chain, SAN, SNI, ALPN, 0-RTT.",
            "PKI: CA/intermediate/leaf, CSR, rotation, revocation.",
            "<code>crypto/tls</code>: <code>GetCertificate</code>, <code>ClientAuth</code>, "
            "<code>GetConfigForClient</code>; do not read from disk on every handshake.",
            "ReverseProxy: Rewrite, Transport, timeouts, body limits, XFF.",
            "Rate limit/breaker/pooling; in-memory vs Redis.",
            "Hot reload, Linux tools (<code>ss</code>, <code>tcpdump</code>, <code>strace</code>), eBPF overview.",
        ],
    },
    "08-sage": {
        "num": "08",
        "name": "Sage",
        "lesson": "0008-project-sage.html",
        "prev_lesson": "0007-project-gate.html",
        "prev_label": "Project 07 · Gate",
        "next_lesson": "0000-course-map.html",
        "next_label": "Course route",
        "kicker": "Project 08 · theory · 40–45 minutes",
        "title": "Sage: theory before code",
        "lede": "Full theory for project 08: RAG pipeline, chunking, embeddings, pgvector, hybrid search, "
                "generation with citations, and eval. Read before M0–M3.",
        "sections": "11",
        "code": "Go · SQL · RAG",
        "level": "capstone · AI",
        "artifact": "theory → M0–M6",
        "summary": [
            "RAG is a pipeline; quality is determined by retrieval.",
            "Ingestion: metadata, idempotency, versions.",
            "Chunking: recursive, overlap, parent-child.",
            "Embeddings: batch, cache, normalize, model version.",
            "pgvector HNSW; filters, recall@k; hybrid + RRF + rerank.",
            "Generation: citations, refusal, injection; eval: golden set, faithfulness, cost.",
        ],
    },
}


PG_LINKS = {
    "01-taskflow": [
        ("01-sql-basics.html", "SQL and keyset pagination"),
        ("02-schema-design.html", "Schema and migrations"),
        ("05-performance-mvcc.html", "Indexes and EXPLAIN"),
        ("06-go-ecosystem.html", "pgx and sqlc"),
        ("practice.html", "Practice"),
    ],
    "02-pulse": [
        ("04-idempotency-outbox.html", "Outbox and idempotency keys"),
        ("03-transactions-concurrency.html", "Transactions and locks"),
        ("practice.html", "Practice"),
    ],
    "04-ledger": [
        ("03-transactions-concurrency.html", "Isolation and locks"),
        ("04-idempotency-outbox.html", "Idempotency and outbox"),
        ("02-schema-design.html", "Money and schema"),
        ("practice.html", "Practice"),
    ],
    "05-beacon": [
        ("05-performance-mvcc.html", "Plans, indexes, and MVCC"),
        ("06-go-ecosystem.html", "pgxpool and observability"),
        ("practice.html", "Practice"),
    ],
    "08-sage": [
        ("05-performance-mvcc.html", "GIN, JSONB, and plans"),
        ("06-go-ecosystem.html", "pgx and tests"),
        ("practice.html", "Practice"),
    ],
}


def pg_related(project_dir: str) -> str:
    links = PG_LINKS.get(project_dir)
    if not links:
        return ""
    items = "\n        ".join(
        f'<a href="../../postgresql/{slug}">{label}</a>' for slug, label in links
    )
    return f"""
      <div class="pg-related">
        <span class="toc-title">PostgreSQL deep dive</span>
        {items}
      </div>"""


def extract_theory(md_path: Path) -> str:
    text = md_path.read_text(encoding="utf-8")
    match = re.search(r"^## 3\. Theory\s*$(.*?)^## 4\.", text, re.S | re.M)
    if match:
        section = match.group(1)
    else:
        # Fall back to the Application Skeleton section when there is no
        # numbered "3. Theory" section (rewritten PROJECT.md files).
        match = re.search(r"^## Application Skeleton\s*$(.*?)(?:^## |\Z)", text, re.S | re.M)
        section = match.group(1) if match else ""
    # The web-version note is for Markdown readers; don't render it inside the site.
    section = re.sub(r"^>\s*\*\*Web version of this section.*?\n\n", "", section, flags=re.M | re.S)
    # Promote subsections (### 3.x) to page sections (h2), since §3 itself is the page.
    section = re.sub(r"^### ", "## ", section, flags=re.M)
    return section.strip()


SLUG_RE = re.compile(r"[^a-z0-9]+")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+)$", re.M)


def render_markdown(md: str, md_path: Path) -> str:
    """Render Markdown to HTML5 using python-markdown (pandoc not required).

    Adds stable ids to headings (for TOC anchors) and relies on fenced_code
    for ``<pre><code class="language-X">`` blocks that highlight.js consumes.
    """
    body = markdown.markdown(
        md,
        extensions=MARKDOWN_EXTENSIONS,
    )
    # Add stable ids to headings derived from their text.
    def add_ids(html_text: str) -> str:
        def repl(match):
            level, text = match.group(1), match.group(2)
            tag = "h" + level
            plain = re.sub(r"<[^>]+>", "", text)
            slug = SLUG_RE.sub("-", plain.strip().lower()).strip("-")
            return f'<{tag} id="{slug}">{text}</{tag}>'

        return re.sub(r"<h([1-6])>(.*?)</h[1-6]>", repl, html_text, flags=re.S)

    body = add_ids(body)
    return shell.deinline_widths(body)


def toc_from_body(body: str) -> str:
    links = []
    for heading_id, raw in re.findall(r'<h2 id="([^"]+)">(.*?)</h2>', body, re.S):
        label = re.sub(r"<[^>]+>", "", raw)
        label = html.unescape(label)
        label = re.sub(r"\s+", " ", label).strip()
        links.append(f'<a href="#{heading_id}">{html.escape(label)}</a>')
    if not links:
        raise SystemExit("No h2 headings found in rendered theory")
    return "\n      ".join(links)


def ensure_md_link(md_path: Path) -> None:
    text = md_path.read_text(encoding="utf-8")
    if "[theory.html](./theory.html)" in text:
        return
    note = (
        "## 3. Theory\n\n"
        "> **Web version of this section:** [theory.html](./theory.html) — with navigation, code highlighting\n"
        "> and a \"copy code\" button. The Markdown below remains the canonical source.\n"
    )
    text = text.replace("## 3. Theory\n", note, 1)
    md_path.write_text(text, encoding="utf-8")


def ensure_readme_link(readme_path: Path) -> None:
    text = readme_path.read_text(encoding="utf-8")
    if "[theory.html](./theory.html)" in text:
        return
    line = (
        "- **[theory.html](./theory.html)** — the same theory as a standalone site: navigation, "
        "code highlighting, and a \"copy code\" button.\n"
    )
    text = re.sub(
        r"(- \*\*\[PROJECT\.md\]\(\./PROJECT\.md\)\*\*.*?\n)",
        r"\1" + line,
        text,
        count=1,
    )
    readme_path.write_text(text, encoding="utf-8")


def update_lesson_link(lesson_path: Path, project_dir: str) -> None:
    text = lesson_path.read_text(encoding="utf-8")
    pattern = rf'<a href="\.\./projects/{re.escape(project_dir)}/PROJECT\.md#3-[^"]*">PROJECT\.md §3</a>'
    new = f'<a href="../projects/{project_dir}/theory.html">web version of PROJECT.md §3</a>'
    if re.search(pattern, text):
        lesson_path.write_text(re.sub(pattern, lambda _: new, text, count=1), encoding="utf-8")


def strip_web_note(md: str) -> str:
    """Remove the 'see the web version' blockquote from PROJECT.md."""
    return re.sub(r"^>\s*\*\*Web version of this section.*?\n\n", "", md, flags=re.M | re.S)


def drop_first_h1(body: str) -> str:
    """The page shell already provides h1; remove the document title from the body."""
    return re.sub(r"^\s*<h1[^>]*>.*?</h1>\s*", "", body, count=1, flags=re.S)


def buttonize_local_links(rendered: str) -> str:
    """Render local content links as button-style controls."""
    return re.sub(
        r'<a href="(?!https?://|mailto:|tel:|#)([^"]+)">',
        r'<a class="button ghost button-inline" href="\1">',
        rendered,
    )


def build_plan_page(project_dir: str, meta: dict, check: bool = False) -> bool:
    md_path = PROJECTS_DIR / project_dir / "PROJECT.md"
    md = strip_web_note(md_path.read_text(encoding="utf-8"))
    body = drop_first_h1(render_markdown(md, md_path))
    body = re.sub(
        r'Course mission:\s*<a\s+href="\.\./\.\./MISSION\.md">MISSION\.md</a>',
        'Course mission: <a href="../../reference/mission.html">goal and boundaries</a>',
        body,
    )
    body = body.replace('href="../../MISSION.md"', 'href="../../reference/mission.html"')
    body = buttonize_local_links(body)
    toc = toc_from_body(body)
    section_count = len(re.findall(r'<h2 id="', body))

    page_title = f"{meta['name']} — project {meta['num']} plan and theory | Middle Go"
    meta_block = shell.head_meta(
        page_title, meta["lede"], f"projects/{project_dir}/plan.html", 2, lang="en"
    )
    header = shell.header(
        2, active_group="course", current_path=f"projects/{project_dir}/plan.html"
    )

    page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{page_title}</title>
{meta_block}
<link rel="stylesheet" href="../../assets/course.css">
<link rel="stylesheet" href="../../assets/highlight.css">
</head>
<body>
{header}

<main class="wide" id="main">
  <p class="breadcrumbs"><a class="button ghost button-inline" href="../../lessons/0000-course-map.html">Home</a><span>/</span><a class="button ghost button-inline" href="../../lessons/{meta['lesson']}">Project {meta['num']}</a><span>/</span>Plan and theory</p>
  <p class="kicker">Project {meta['num']} · plan and theory</p>
  <h1>{meta['name']}: plan and theory</h1>
  <p class="lede">Full PROJECT.md: goal, theory, M0–M6 plan, Definition of Done, interview questions
  and sources. Use the buttons to switch between the briefing, assignment, extended theory, and execution steps.</p>
  {project_actions(meta, "plan.html", "steps.html")}

  <div class="meta-grid">
    <div class="meta"><span class="label">Sections</span><span class="value">{section_count}</span></div>
    <div class="meta"><span class="label">Code</span><span class="value">{meta['code']}</span></div>
    <div class="meta"><span class="label">Level</span><span class="value">{meta['level']}</span></div>
    <div class="meta"><span class="label">Artifact</span><span class="value">{meta['artifact']}</span></div>
  </div>

  <div class="theory-layout">
    <aside class="theory-toc" aria-label="Plan contents">
      <span class="toc-title">On this page</span>
      {toc}
    </aside>

    <div class="theory-content">
{body}
    </div>
  </div>

  {project_pager(project_dir, meta, "plan.html", "plan and theory")}
  {project_actions(meta, "plan.html", bottom=True)}
</main>

<footer class="site-footer">
  <p>Middle Go · project {meta['num']}, plan and theory. Canonical source: <code>PROJECT.md</code>
  in the repository.</p>
</footer>
{shell.highlight_scripts(body, 2)}
<script src="../../assets/progress-data.js" defer></script>
<script src="../../assets/progress.js" defer></script>
</body>
</html>
"""

    out_path = PROJECTS_DIR / project_dir / "plan.html"
    if check:
        current = out_path.read_text(encoding="utf-8") if out_path.exists() else ""
        if current != page:
            print(f"STALE: {out_path.relative_to(ROOT)}", file=sys.stderr)
            return False
        print(f"OK: {out_path.relative_to(ROOT)}")
        return True

    out_path.write_text(page, encoding="utf-8")
    print(f"wrote {out_path.relative_to(ROOT)} ({len(page.splitlines())} lines)")
    return True


MILESTONE_RE = re.compile(r"^### (M\d+)\.\s*(.+?)\s*—\s*(\d+)\s*h\s*$", re.M)
FACT_RE = re.compile(
    r'<span class="label">(.*?)</span><span class="value">(.*?)</span>', re.S
)


def lesson_facts(lesson_name: str) -> dict[str, str]:
    """Read the Goal/Stack/Topics/Artifact cards from the hand-written lesson."""
    text = (LESSONS_DIR / lesson_name).read_text(encoding="utf-8")
    facts: dict[str, str] = {}
    for label, value in FACT_RE.findall(text):
        key = html.unescape(re.sub(r"\s+", " ", label)).strip()
        facts[key] = re.sub(r"\s+", " ", value).strip()
    return facts


def split_project_md(md_path: Path) -> dict[str, tuple[str, str]]:
    """Split PROJECT.md into sections.

    Supports both numbered sections (``## 1. Title``) and the three named
    sections required by the rewrite prompt
    (``## Application Skeleton`` / ``## Business Logic, Rules, and Contracts`` /
    ``## Acceptance Criteria``). Named sections are mapped to the numeric keys
    the task/steps builders expect:
      "1" -> Application Skeleton   (goal / description)
      "2" -> Business Logic...      (skills / what you learn)
      "4" -> Acceptance Criteria    (plan / milestones)
      "5" -> Acceptance Criteria    (Definition of Done, extracted below)
    """
    text = md_path.read_text(encoding="utf-8")
    sections: dict[str, tuple[str, str]] = {}

    # Try numbered sections first (legacy format).
    chunks = re.split(r"^## (\d+)\.\s*(.*)$", text, flags=re.M)
    if len(chunks) > 3:
        for i in range(1, len(chunks), 3):
            sections[chunks[i]] = (chunks[i + 1].strip(), chunks[i + 2].strip())
        if "4" in sections or "5" in sections:
            return sections

    # Fall back to named sections.
    chunks = re.split(r"^## (.+)$", text, flags=re.M)
    # Pattern: [text_before, name1, body1, name2, body2, ...]
    for i in range(1, len(chunks), 2):
        name = chunks[i].strip()
        body = chunks[i + 1].strip() if i + 1 < len(chunks) else ""
        key = NAMED_SECTION_MAP.get(name)
        if key == "4":
            # Acceptance Criteria feeds both plan/milestones ("4") and DoD ("5").
            sections["4"] = (name, body)
            sections["5"] = (name, body)
        elif key:
            sections[key] = (name, body)
    return sections


def extract_dod_section(body: str) -> str:
    """Return only the ``### Definition of Done`` part of an Acceptance Criteria body."""
    match = re.search(r"^### Definition of Done\s*$(.*)", body, re.M | re.S)
    if match:
        return match.group(1).strip()
    return body


def parse_milestones(plan_md: str) -> list[tuple[str, str, int]]:
    return [
        (match.group(1), match.group(2), int(match.group(3)))
        for match in MILESTONE_RE.finditer(plan_md)
    ]


def count_plan_tasks(plan_md: str) -> tuple[int, int]:
    """Count milestone tasks (without Verification lines) and DoD criteria."""
    dod_match = re.search(r"^### Definition of Done\s*$(.*)", plan_md, re.M | re.S)
    if dod_match:
        milestone_part = plan_md[: dod_match.start()]
        dod_part = dod_match.group(1)
    else:
        milestone_part, dod_part = plan_md, ""
    milestone_tasks = len(re.findall(r"^- \[ \] ", milestone_part, re.M))
    verification = len(re.findall(r"^- \[ \] \*\*Verification:\*\*", milestone_part, re.M))
    milestone_tasks -= verification
    dod_items = len(re.findall(r"^- \[ \] ", dod_part, re.M))
    return milestone_tasks, dod_items


def project_actions(
    meta: dict,
    current: str,
    primary: str | None = None,
    bottom: bool = False,
) -> str:
    """Consistent button navigation for one project page."""
    items = [
        ("../../lessons/0000-course-map.html", "Home"),
        ("theory.html", "Extended theory"),
        ("task.html", "Task"),
        ("steps.html", "Execution steps"),
        ("plan.html", "Full plan"),
        (f'../../lessons/{meta["lesson"]}', "Lesson brief"),
    ]
    if bottom:
        items = [item for item in items if item[0] != "steps.html"] + [
            item for item in items if item[0] == "steps.html"
        ]
    if bottom and current != "steps.html":
        primary = "steps.html"
    links = []
    for slug, label in items:
        if slug == current and current != "theory.html":
            continue
        classes = "button"
        if slug == current or (primary and slug == primary and current != "theory.html"):
            classes += " primary"
        elif label in {"Home", "Extended theory", "Lesson brief"}:
            classes += " ghost"
        current_attr = ' aria-current="page"' if slug == current else ""
        links.append(f'<a class="{classes}"{current_attr} href="{slug}">{label}</a>')
    return '<div class="button-row">\n    ' + "\n    ".join(links) + "\n  </div>"


def project_chain(project_dir: str, meta: dict, current: str) -> tuple[tuple[str, str], tuple[str, str]]:
    """Previous and next page in the sequential project route."""
    keys = list(PROJECTS.keys())
    idx = keys.index(project_dir)
    lesson = f'../../lessons/{meta["lesson"]}'
    if current == "task.html":
        prev = (lesson, f'← Project {meta["num"]} · Lesson brief')
        nxt = ("theory.html", "Extended theory →")
    elif current == "theory.html":
        prev = ("task.html", "← Task description")
        nxt = ("steps.html", "Execution steps →")
    elif current == "steps.html":
        prev = ("theory.html", "← Extended theory")
        if idx < len(keys) - 1:
            next_meta = PROJECTS[keys[idx + 1]]
            nxt = (
                f'../../lessons/{next_meta["lesson"]}',
                f'Project {next_meta["num"]} · {next_meta["name"]} →',
            )
        else:
            nxt = ("../../lessons/0009-knowledge-check.html", "Knowledge check →")
    else:
        prev = ("theory.html", "← Extended theory")
        nxt = ("steps.html", "Execution steps →")
    return prev, nxt


def project_pager(project_dir: str, meta: dict, current: str, label: str) -> str:
    prev, nxt = project_chain(project_dir, meta, current)
    return f"""<nav class="lesson-nav" aria-label="Navigation: {html.escape(label, quote=True)}">
    <a class="button" rel="prev" href="{prev[0]}">{html.escape(prev[1])}</a>
    <a class="button next" rel="next" href="{nxt[0]}">{html.escape(nxt[1])}</a>
  </nav>"""


def build_task_page(project_dir: str, meta: dict, check: bool = False) -> bool:
    """The assignment description: goal, skills, deliverables and acceptance."""
    md_path = PROJECTS_DIR / project_dir / "PROJECT.md"
    sections = split_project_md(md_path)
    plan_md = sections["4"][1]
    milestones = parse_milestones(plan_md)
    tasks, dod_items = count_plan_tasks(plan_md)
    hours = sum(duration for _, _, duration in milestones)

    goal = render_markdown(sections["1"][1], md_path)
    skills = render_markdown(sections["2"][1], md_path)
    dod_body = sections["5"][1] if "5" in sections else sections["4"][1]
    dod = render_markdown(extract_dod_section(dod_body), md_path)
    dod = re.sub(r"<li>\[ \] ", "<li>", dod)
    goal = buttonize_local_links(goal)
    skills = buttonize_local_links(skills)
    dod = buttonize_local_links(dod)

    deliverables = "\n      ".join(
        f'<a class="button" href="steps.html#{mid.lower()}">'
        f'<strong>{mid}</strong> · {name} <span class="button-meta">{duration} h</span></a>'
        for mid, name, duration in milestones
    )
    ideas = "\n        ".join(f"<li>{item}</li>" for item in meta["summary"])
    facts = lesson_facts(meta["lesson"])
    fact_cards = "\n    ".join(
        f'<div class="meta"><span class="label">{label}</span>'
        f'<span class="value">{facts.get(label, "")}</span></div>'
        for label in ["Goal", "Stack", "Topics", "Artifact"]
    )
    toc = "\n      ".join(
        [
            '<a href="#goal">Project description</a>',
            '<a href="#skills">What you will learn</a>',
            '<a href="#ideas">Key ideas</a>',
            '<a href="#deliverables">What to deliver</a>',
            '<a href="#criteria">Acceptance criteria</a>',
        ]
    )

    page_title = f"{meta['name']} — project {meta['num']} assignment | Middle Go"
    page_lede = (
        f"Project {meta['num']} description and assignment: what to build, which skills it reinforces, "
        "what the work consists of, and the criteria it will be accepted by. Step-by-step tasks are on the "
        "\"Execution steps\" page."
    )
    meta_block = shell.head_meta(
        page_title, page_lede, f"projects/{project_dir}/task.html", 2, lang="en"
    )
    header = shell.header(
        2, active_group="course", current_path=f"projects/{project_dir}/task.html"
    )

    page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{page_title}</title>
{meta_block}
<link rel="stylesheet" href="../../assets/course.css">
<link rel="stylesheet" href="../../assets/highlight.css">
</head>
<body>
{header}

<main class="wide" id="main">
  <p class="breadcrumbs"><a class="button ghost button-inline" href="../../lessons/0000-course-map.html">Home</a><span>/</span><a class="button ghost button-inline" href="../../lessons/{meta['lesson']}">Project {meta['num']}</a><span>/</span>Assignment</p>
  <p class="kicker">Project {meta['num']} · assignment</p>
  <h1>{meta['name']}: assignment</h1>
  <p class="lede">{page_lede}</p>
  {project_actions(meta, "task.html", "theory.html")}

  <div class="meta-grid">
    {fact_cards}
  </div>

  <div class="theory-layout">
    <aside class="theory-toc" aria-label="Assignment contents">
      <span class="toc-title">On this page</span>
      {toc}
    </aside>

    <div class="theory-content">
      <h2 id="goal">Project description</h2>
{goal}

      <h2 id="skills">What you will learn</h2>
{skills}

      <h2 id="ideas">Key ideas</h2>
      <p>Five or six ideas the project rests on. Full explanation with code and trade-offs is in the theory.</p>
      <ul class="checklist">
        {ideas}
      </ul>
      <div class="button-row">
        <a class="button primary" href="theory.html">Read extended theory</a>
        <a class="button ghost" href="steps.html">Execution steps</a>
      </div>

      <h2 id="deliverables">What to deliver</h2>
      <p>The work is split into {len(milestones)} milestones and {tasks} tasks — about {hours} hours.
      The Definition of Done adds {dod_items} acceptance criteria. Each milestone has its own deliverable
      and acceptance criterion:</p>
      <div class="button-list">
      {deliverables}
      </div>

      <h2 id="criteria">Acceptance criteria</h2>
      <p>The project is accepted when every item of the Definition of Done is complete:</p>
{dod}
    </div>
  </div>

  {project_pager(project_dir, meta, "task.html", "assignment")}
  {project_actions(meta, "task.html", bottom=True)}
</main>

<footer class="site-footer">
  <p>Middle Go · project {meta['num']}, assignment. Canonical source: <code>PROJECT.md</code>.</p>
</footer>
{shell.highlight_scripts(goal + skills + dod, 2)}
</body>
</html>
"""

    out_path = PROJECTS_DIR / project_dir / "task.html"
    if check:
        current = out_path.read_text(encoding="utf-8") if out_path.exists() else ""
        if current != page:
            print(f"STALE: {out_path.relative_to(ROOT)}", file=sys.stderr)
            return False
        print(f"OK: {out_path.relative_to(ROOT)}")
        return True

    out_path.write_text(page, encoding="utf-8")
    print(f"wrote {out_path.relative_to(ROOT)} ({len(page.splitlines())} lines)")
    return True


def build_steps_page(project_dir: str, meta: dict, check: bool = False) -> bool:
    """The execution checklist: PROJECT.md §4 milestones with acceptance."""
    md_path = PROJECTS_DIR / project_dir / "PROJECT.md"
    sections = split_project_md(md_path)
    plan_md = sections["4"][1]
    milestones = parse_milestones(plan_md)
    tasks, dod_items = count_plan_tasks(plan_md)
    hours = sum(duration for _, _, duration in milestones)

    # §4 subsections become page sections; anchors stay short and stable (m0…m6).
    plan_web = re.sub(r"^### ", "## ", plan_md, flags=re.M)
    body = render_markdown(plan_web, md_path)
    # python-markdown has no tasklist extension; render markdown "[ ]" items as
    # disabled checkboxes so the checklist is interactive in the browser.
    body = re.sub(r"<li>\[ \] ", '<li><input type="checkbox" disabled="" />', body)
    # Convert each milestone's trailing "[ ] Verification: ..." item into an
    # acceptance paragraph, matching the original steps.html structure.
    body = re.sub(
        r'<li><input type="checkbox" disabled="" /><strong>Verification:</strong>(.*?)</li>',
        r'<p class="acceptance"><strong>Acceptance:</strong>\1</p>',
        body,
        flags=re.S,
    )
    body = re.sub(
        r'<h2 id="[^"]*">(M\d+)\.',
        lambda match: f'<h2 id="{match.group(1).lower()}">{match.group(1)}.',
        body,
    )
    body = body.replace(
        "<p><strong>Acceptance:</strong>",
        '<p class="acceptance"><strong>Acceptance:</strong>',
    )
    body += f"""
      <h2 id="after">After the last milestone</h2>
      <p>When all steps are closed, check the acceptance criteria, run a self-review, and present
      the project in a mock interview.</p>
      <div class="button-row">
        <a class="button primary" href="task.html#criteria">Acceptance criteria</a>
        <a class="button" href="plan.html#acceptance-criteria">Definition of Done</a>
        <a class="button ghost" href="theory.html">Extended theory</a>
      </div>"""
    body = buttonize_local_links(body)
    toc = toc_from_body(body)

    page_title = f"{meta['name']} — project {meta['num']} execution steps | Middle Go"
    page_lede = (
        f"Step-by-step checklist for project {meta['num']}: {len(milestones)} milestones, {tasks} tasks, "
        f"an acceptance criterion after each milestone, and {dod_items} Definition of Done items. "
        "Mark your progress — it is saved in your browser."
    )
    meta_block = shell.head_meta(
        page_title, page_lede, f"projects/{project_dir}/steps.html", 2, lang="en"
    )
    header = shell.header(
        2, active_group="course", current_path=f"projects/{project_dir}/steps.html"
    )

    page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{page_title}</title>
{meta_block}
<link rel="stylesheet" href="../../assets/course.css">
<link rel="stylesheet" href="../../assets/highlight.css">
</head>
<body>
{header}

<main class="wide" id="main">
  <p class="breadcrumbs"><a class="button ghost button-inline" href="../../lessons/0000-course-map.html">Home</a><span>/</span><a class="button ghost button-inline" href="../../lessons/{meta['lesson']}">Project {meta['num']}</a><span>/</span>Execution steps</p>
  <p class="kicker">Project {meta['num']} · execution steps</p>
  <h1>{meta['name']}: execution steps</h1>
  <p class="lede">{page_lede}</p>
  {project_actions(meta, "steps.html")}

  <div class="meta-grid">
    <div class="meta"><span class="label">Milestones</span><span class="value">{len(milestones)}</span></div>
    <div class="meta"><span class="label">Tasks</span><span class="value">{tasks}</span></div>
    <div class="meta"><span class="label">Estimate</span><span class="value">{hours} h</span></div>
    <div class="meta"><span class="label">Stack</span><span class="value">{meta['code']}</span></div>
  </div>

  <div class="theory-layout">
    <aside class="theory-toc" aria-label="Plan contents">
      <span class="toc-title">On this page</span>
      {toc}
    </aside>

    <div class="theory-content">
{body}
    </div>
  </div>

  {project_pager(project_dir, meta, "steps.html", "execution steps")}
  {project_actions(meta, "steps.html", bottom=True)}
</main>

<footer class="site-footer">
  <p>Middle Go · project {meta['num']}, execution steps. Canonical source: <code>PROJECT.md</code> §4–§5.</p>
</footer>
{shell.highlight_scripts(body, 2)}
<script src="../../assets/progress-data.js" defer></script>
<script src="../../assets/progress.js" defer></script>
</body>
</html>
"""

    out_path = PROJECTS_DIR / project_dir / "steps.html"
    if check:
        current = out_path.read_text(encoding="utf-8") if out_path.exists() else ""
        if current != page:
            print(f"STALE: {out_path.relative_to(ROOT)}", file=sys.stderr)
            return False
        print(f"OK: {out_path.relative_to(ROOT)}")
        return True

    out_path.write_text(page, encoding="utf-8")
    print(f"wrote {out_path.relative_to(ROOT)} ({len(page.splitlines())} lines)")
    return True


def build_market_page(check: bool = False) -> bool:
    md_path = ROOT / "go_middle_market.md"
    body = drop_first_h1(render_markdown(md_path.read_text(encoding="utf-8"), md_path))
    toc = toc_from_body(body)

    page_title = "Middle Go market analysis: jobs and requirements | Middle Go"
    page_lede = (
        "Jobs, salary ranges, and requirements in the Russian and international markets. Snapshot as of 04.12.2026: "
        "the numbers are not updated automatically, and sampling limitations are described at the start of the document."
    )
    meta_block = shell.head_meta(
        page_title, page_lede, "reference/market.html", 1, lang="en"
    )
    header = shell.header(1, "market", current_path="reference/market.html")

    page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{page_title}</title>
{meta_block}
<link rel="stylesheet" href="../assets/course.css">
<link rel="stylesheet" href="../assets/highlight.css">
</head>
<body>
{header}

<main class="wide" id="main">
  <p class="breadcrumbs"><a href="../lessons/0000-course-map.html">Course</a><span>/</span>Market analysis</p>
  <p class="kicker">Reference · snapshot 04.12.2026</p>
  <h1>Middle Go market analysis</h1>
  <p class="lede">Jobs, salary ranges, and requirements in the Russian and international markets. This is a snapshot as of 04.12.2026:
  the numbers are not updated automatically, and sampling limitations are described at the start of the document.</p>

  <div class="theory-layout">
    <aside class="theory-toc" aria-label="Analysis contents">
      <span class="toc-title">On this page</span>
      {toc}
    </aside>

    <div class="theory-content">
{body}
    </div>
  </div>
</main>

<footer class="site-footer">
  <p>Middle Go · market analysis. Canonical source: <code>go_middle_market.md</code> in the repository.
  Snapshot 04.12.2026.</p>
</footer>
{shell.highlight_scripts(body, 1)}
</body>
</html>
"""

    out_path = ROOT / "reference" / "market.html"
    if check:
        current = out_path.read_text(encoding="utf-8") if out_path.exists() else ""
        if current != page:
            print(f"STALE: {out_path.relative_to(ROOT)}", file=sys.stderr)
            return False
        print(f"OK: {out_path.relative_to(ROOT)}")
        return True

    out_path.write_text(page, encoding="utf-8")
    print(f"wrote {out_path.relative_to(ROOT)} ({len(page.splitlines())} lines)")
    return True


def build_mission_page(check: bool = False) -> bool:
    md_path = ROOT / "MISSION.md"
    body = drop_first_h1(render_markdown(md_path.read_text(encoding="utf-8"), md_path))
    toc = toc_from_body(body)

    page_title = "Mission: Remote Go Developer | Middle Go"
    page_lede = (
        "The goal of the C++ → Go transition, success criteria, constraints, and course boundaries. "
        "All decisions about topics and project order are checked against this document."
    )
    meta_block = shell.head_meta(
        page_title, page_lede, "reference/mission.html", 1, lang="en"
    )
    header = shell.header(1, "mission", current_path="reference/mission.html")

    page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{page_title}</title>
{meta_block}
<link rel="stylesheet" href="../assets/course.css">
<link rel="stylesheet" href="../assets/highlight.css">
</head>
<body>
{header}

<main class="wide" id="main">
  <p class="breadcrumbs"><a href="../lessons/0000-course-map.html">Course</a><span>/</span>Mission</p>
  <p class="kicker">Reference · why this course exists</p>
  <h1>Mission: Remote Go Developer</h1>
  <p class="lede">The goal of the C++ → Go transition, success criteria, constraints, and course boundaries. All decisions
  about topics and project order are checked against this document.</p>

  <div class="theory-layout">
    <aside class="theory-toc" aria-label="Mission contents">
      <span class="toc-title">On this page</span>
      {toc}
    </aside>

    <div class="theory-content">
{body}
    </div>
  </div>
</main>

<footer class="site-footer">
  <p>Middle Go · mission. Canonical source: <code>MISSION.md</code> in the repository.</p>
</footer>
{shell.highlight_scripts(body, 1)}
</body>
</html>
"""

    out_path = ROOT / "reference" / "mission.html"
    if check:
        current = out_path.read_text(encoding="utf-8") if out_path.exists() else ""
        if current != page:
            print(f"STALE: {out_path.relative_to(ROOT)}", file=sys.stderr)
            return False
        print(f"OK: {out_path.relative_to(ROOT)}")
        return True

    out_path.write_text(page, encoding="utf-8")
    print(f"wrote {out_path.relative_to(ROOT)} ({len(page.splitlines())} lines)")
    return True


def build_page(project_dir: str, meta: dict, check: bool = False) -> bool:
    md_path = PROJECTS_DIR / project_dir / "PROJECT.md"
    theory_md = extract_theory(md_path)
    body = buttonize_local_links(render_markdown(theory_md, md_path))
    toc = toc_from_body(body)
    section_count = len(re.findall(r'<h2 id="', body))

    summary_items = "".join(f"<li>{item}</li>" for item in meta["summary"])
    meta_grid = f"""
  <div class="meta-grid">
    <div class="meta"><span class="label">Sections</span><span class="value">{section_count}</span></div>
    <div class="meta"><span class="label">Code</span><span class="value">{meta['code']}</span></div>
    <div class="meta"><span class="label">Level</span><span class="value">{meta['level']}</span></div>
    <div class="meta"><span class="label">Artifact</span><span class="value">{meta['artifact']}</span></div>
  </div>"""

    page_title = f"{meta['name']} — project {meta['num']} theory | Middle Go"
    meta_block = shell.head_meta(
        page_title, meta["lede"], f"projects/{project_dir}/theory.html", 2, lang="en"
    )
    header = shell.header(
        2, active_group="course", current_path=f"projects/{project_dir}/theory.html"
    )

    page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{page_title}</title>
{meta_block}
<link rel="stylesheet" href="../../assets/course.css">
<link rel="stylesheet" href="../../assets/highlight.css">
</head>
<body>
{header}

<main class="wide" id="main">
  <p class="breadcrumbs"><a class="button ghost button-inline" href="../../lessons/0000-course-map.html">Home</a><span>/</span><a class="button ghost button-inline" href="../../lessons/{meta['lesson']}">Project {meta['num']}</a><span>/</span>Theory</p>
  <p class="kicker">{meta['kicker']}</p>
  <h1>{meta['title']}</h1>
  <p class="lede">{meta['lede']}</p>
  {project_actions(meta, "theory.html", "steps.html")}
{meta_grid}

  <div class="theory-layout">
    <aside class="theory-toc" aria-label="Theory contents">
      <span class="toc-title">On this page</span>
      {toc}
      <a href="#summary">Summary</a>
      <a href="#next">What's next</a>
    </aside>

    <div class="theory-content">
{body}

      <section id="summary">
        <h2>Six-line summary</h2>
        <div class="callout tip">
          <span class="callout-title">Remember</span>
          <ol class="summary-list">
            {summary_items}
          </ol>
        </div>
      </section>

      <section id="next">
        <h2>What's next</h2>
        <p>You have read the extended theory — move on to the execution steps. Do not try to memorize everything:
        return to the relevant section when a milestone requires that decision.</p>
        <div class="button-row">
          <a class="button primary" href="steps.html">Execution steps →</a>
          <a class="button" href="task.html">Task description</a>
          <a class="button" href="plan.html#acceptance-criteria">Plan and milestones</a>
          <a class="button ghost" href="../../lessons/{meta['lesson']}">Lesson brief</a>
          <a class="button ghost" href="../../lessons/0009-knowledge-check.html">Knowledge check (24 questions)</a>
          <a class="button ghost" href="../../lessons/0010-qa.html">Q&amp;A</a>
          <a class="button ghost" href="../../reference/go-cheatsheet.html">Go cheatsheet</a>
          <a class="button ghost" href="../../reference/glossary.html">Glossary</a>
        </div>
        <div class="callout">
          <span class="callout-title">Ask the teacher</span>
          <p>Did not understand a section or want to go through your code? Return to the chat and ask a question — we will work through
          your example, not an abstract one.</p>
        </div>
      </section>
    </div>
  </div>

  {project_pager(project_dir, meta, "theory.html", "extended theory")}
  {project_actions(meta, "theory.html", bottom=True)}
</main>

<footer class="site-footer">
  <p>Middle Go · project {meta['num']}, theory. Canonical source: <code>PROJECT.md</code> in the repository.</p>
</footer>
{shell.highlight_scripts(body, 2)}
<script src="../../assets/progress-data.js" defer></script>
<script src="../../assets/progress.js" defer></script>
</body>
</html>
"""

    out_path = PROJECTS_DIR / project_dir / "theory.html"
    if check:
        current = out_path.read_text(encoding="utf-8") if out_path.exists() else ""
        if current != page:
            print(f"STALE: {out_path.relative_to(ROOT)}", file=sys.stderr)
            return False
        print(f"OK: {out_path.relative_to(ROOT)}")
        return True

    out_path.write_text(page, encoding="utf-8")
    print(f"wrote {out_path.relative_to(ROOT)} ({len(page.splitlines())} lines, {len(body.splitlines())} body lines)")

    ensure_md_link(md_path)
    ensure_readme_link(PROJECTS_DIR / project_dir / "README.md")
    update_lesson_link(LESSONS_DIR / meta["lesson"], project_dir)
    return True


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="fail if generated theory pages are stale")
    args = parser.parse_args()

    ok = True
    for project_dir, meta in PROJECTS.items():
        ok = build_page(project_dir, meta, check=args.check) and ok
        ok = build_plan_page(project_dir, meta, check=args.check) and ok
        ok = build_task_page(project_dir, meta, check=args.check) and ok
        ok = build_steps_page(project_dir, meta, check=args.check) and ok
    ok = build_market_page(check=args.check) and ok
    ok = build_mission_page(check=args.check) and ok
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
