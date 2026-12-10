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

import site_shell as shell

ROOT = Path(__file__).resolve().parents[1]
PROJECTS_DIR = ROOT / "projects"
LESSONS_DIR = ROOT / "lessons"

PROJECTS = {
    "01-taskflow": {
        "num": "01",
        "name": "TaskFlow",
        "lesson": "0001-project-taskflow.html",
        "prev_lesson": "0000-course-map.html",
        "prev_label": "Маршрут курса",
        "next_lesson": "0002-project-pulse.html",
        "next_label": "Проект 02 · Pulse",
        "kicker": "Проект 01 · теория · 25–30 минут",
        "title": "TaskFlow: теория перед кодом",
        "lede": "Полная теория проекта 01: архитектура, HTTP-сервер, ошибки, PostgreSQL, тесты, надёжность, "
                "Docker и CI. Прочитайте перед M0–M2, затем возвращайтесь сюда во время реализации.",
        "sections": "8",
        "code": "Go · SQL · YAML",
        "level": "база Go · C++ friendly",
        "artifact": "теория → M0–M6",
        "summary": [
            "Слои внутрь, интерфейс — у потребителя, DI руками.",
            "Таймауты сервера + context от запроса + graceful shutdown.",
            "Ошибки — значения: sentinel, <code>%w</code>, <code>errors.Is/As</code>, честный HTTP-код.",
            "Индекс под запрос, keyset-пагинация, optimistic locking по <code>version</code>.",
            "Тесты: unit + <code>httptest</code> + testcontainers, обязательно <code>-race</code>.",
            "Идемпотентность, rate limit и раздельные <code>/healthz</code> и <code>/readyz</code>.",
        ],
    },
    "02-pulse": {
        "num": "02",
        "name": "Pulse",
        "lesson": "0002-project-pulse.html",
        "prev_lesson": "0001-project-taskflow.html",
        "prev_label": "Проект 01 · TaskFlow",
        "next_lesson": "0003-project-mesh.html",
        "next_label": "Проект 03 · Mesh",
        "kicker": "Проект 02 · теория · 30–35 минут",
        "title": "Pulse: теория перед кодом",
        "lede": "Полная теория проекта 02: Kafka, партиции, гарантии доставки, outbox, Redis, ClickHouse "
                "и наблюдаемость пайплайна. Прочитайте перед M0–M3.",
        "sections": "8",
        "code": "Go · SQL · Kafka",
        "level": "middle · events",
        "artifact": "теория → M0–M6",
        "summary": [
            "Kafka — лог; порядок только внутри партиции, ключ задаёт партицию.",
            "At-least-once + идемпотентный консьюмер; дедуп в одной транзакции с эффектом.",
            "Outbox + relay <code>SKIP LOCKED</code> убирает dual write.",
            "Offset коммитим после обработки; retry с backoff, DLQ для poison.",
            "Redis: cache-aside, TTL+jitter, singleflight; in-memory rate limit не работает в кластере.",
            "ClickHouse: MergeTree, батчи, <code>ORDER BY</code> под запросы; lag и DLQ — главные метрики.",
        ],
    },
    "03-mesh": {
        "num": "03",
        "name": "Mesh",
        "lesson": "0003-project-mesh.html",
        "prev_lesson": "0002-project-pulse.html",
        "prev_label": "Проект 02 · Pulse",
        "next_lesson": "0004-project-ledger.html",
        "next_label": "Проект 04 · Ledger",
        "kicker": "Проект 03 · теория · 35–40 минут",
        "title": "Mesh: теория перед кодом",
        "lede": "Полная теория проекта 03: protobuf, gRPC, дедлайны, service discovery, Kubernetes, Helm "
                "и отказоустойчивость вызовов. Прочитайте перед M0–M2.",
        "sections": "8",
        "code": "Go · protobuf · YAML",
        "level": "middle · gRPC",
        "artifact": "теория → M0–M6",
        "summary": [
            "Proto: не переиспользовать номера, <code>reserved</code>, добавлять поля; <code>buf breaking</code> в CI.",
            "gRPC: unary/streaming, deadlines, metadata, interceptors.",
            "gRPC + ClusterIP: HTTP/2 закрепляет поток; headless/client-side LB или mesh.",
            "Resilience: timeout, retry только идемпотентных, breaker, load shedding.",
            "K8s: readiness ≠ liveness, resources, HPA, PDB, non-root.",
            "Helm: chart, values, lint/template; GitOps.",
        ],
    },
    "04-ledger": {
        "num": "04",
        "name": "Ledger",
        "lesson": "0004-project-ledger.html",
        "prev_lesson": "0003-project-mesh.html",
        "prev_label": "Проект 03 · Mesh",
        "next_lesson": "0005-project-beacon.html",
        "next_label": "Проект 05 · Beacon",
        "kicker": "Проект 04 · теория · 35–40 минут",
        "title": "Ledger: теория перед кодом",
        "lede": "Полная теория проекта 04: деньги, double-entry, изоляция транзакций, блокировки, "
                "идемпотентность, сверка и антифрод. Прочитайте перед M0–M2.",
        "sections": "9",
        "code": "Go · SQL · ClickHouse",
        "level": "middle+ · fintech",
        "artifact": "теория → M0–M6",
        "summary": [
            "Деньги — <code>int64</code> minor units, не <code>float</code>.",
            "Double-entry: <code>sum(entries)=0</code>, <code>balance=sum(entries)</code>, компенсации.",
            "Изоляция: RC/RR/Serializable; write skew; retry <code>40001</code>.",
            "Блокировки: порядок, <code>FOR UPDATE</code>, advisory, дедлоки.",
            "Идемпотентность: ключ + хеш + unique, в одной транзакции.",
            "Сверка, аудит, антифрод; ClickHouse — аналитика, не истина.",
        ],
    },
    "05-beacon": {
        "num": "05",
        "name": "Beacon",
        "lesson": "0005-project-beacon.html",
        "prev_lesson": "0004-project-ledger.html",
        "prev_label": "Проект 04 · Ledger",
        "next_lesson": "0006-project-operator.html",
        "next_label": "Проект 06 · Operator",
        "kicker": "Проект 05 · теория · 30–35 минут",
        "title": "Beacon: теория перед кодом",
        "lede": "Полная теория проекта 05: бенчмарки, pprof, аллокации, GC, утечки горутин, нагрузочные "
                "тесты, SLO и трейсы. Прочитайте перед M0–M2.",
        "sections": "9",
        "code": "Go · pprof · YAML",
        "level": "middle+ · performance",
        "artifact": "теория → M0–M6",
        "summary": [
            "Baseline → гипотеза → профиль → изменение → измерение.",
            "pprof: CPU/heap/allocs/goroutine/block/mutex.",
            "Аллокации: escape analysis, prealloc, Builder, Pool; GC и <code>GOMEMLIMIT</code>.",
            "Утечки горутин: владелец, cancel, ticker, <code>goleak</code>.",
            "k6: open model, p99, coordinated omission, soak.",
            "SLO/error budget/burn rate; RED/USE; OTel.",
        ],
    },
    "06-operator": {
        "num": "06",
        "name": "Operator",
        "lesson": "0006-project-operator.html",
        "prev_lesson": "0005-project-beacon.html",
        "prev_label": "Проект 05 · Beacon",
        "next_lesson": "0007-project-gate.html",
        "next_label": "Проект 07 · Gate",
        "kicker": "Проект 06 · теория · 35–40 минут",
        "title": "Operator: теория перед кодом",
        "lede": "Полная теория проекта 06: reconcile loop, CRD, controller-runtime, finalizers, webhooks, "
                "Helm, Terraform и GitOps. Прочитайте перед M0–M2.",
        "sections": "9",
        "code": "Go · YAML · HCL",
        "level": "middle+ · platform",
        "artifact": "теория → M0–M6",
        "summary": [
            "Reconcile: level-triggered, идемпотентный, без состояния в памяти.",
            "CRD: схема, <code>status</code>, версии, printer columns.",
            "controller-runtime: manager, cache, client, predicates, leader election.",
            "Finalizers, ownerRefs, conditions, конфликты.",
            "Webhooks/RBAC: least privilege, non-root.",
            "Helm/Terraform/GitOps: state, modules, drift, Argo CD.",
        ],
    },
    "07-gate": {
        "num": "07",
        "name": "Gate",
        "lesson": "0007-project-gate.html",
        "prev_lesson": "0006-project-operator.html",
        "prev_label": "Проект 06 · Operator",
        "next_lesson": "0008-project-sage.html",
        "next_label": "Проект 08 · Sage",
        "kicker": "Проект 07 · теория · 35–40 минут",
        "title": "Gate: теория перед кодом",
        "lede": "Полная теория проекта 07: TLS, PKI, mTLS, crypto/tls, reverse proxy, rate limiting, "
                "hot reload и Linux-эксплуатация. Прочитайте перед M0–M2.",
        "sections": "9",
        "code": "Go · TLS · Linux",
        "level": "middle+ · network",
        "artifact": "теория → M0–M6",
        "summary": [
            "TLS handshake, цепочка, SAN, SNI, ALPN, 0-RTT.",
            "PKI: CA/intermediate/leaf, CSR, rotation, revocation.",
            "<code>crypto/tls</code>: <code>GetCertificate</code>, <code>ClientAuth</code>, "
            "<code>GetConfigForClient</code>; не читать с диска каждый handshake.",
            "ReverseProxy: Rewrite, Transport, timeouts, body limits, XFF.",
            "Rate limit/breaker/pooling; in-memory vs Redis.",
            "Hot reload, Linux tools (<code>ss</code>, <code>tcpdump</code>, <code>strace</code>), eBPF обзор.",
        ],
    },
    "08-sage": {
        "num": "08",
        "name": "Sage",
        "lesson": "0008-project-sage.html",
        "prev_lesson": "0007-project-gate.html",
        "prev_label": "Проект 07 · Gate",
        "next_lesson": "0000-course-map.html",
        "next_label": "Маршрут курса",
        "kicker": "Проект 08 · теория · 40–45 минут",
        "title": "Sage: теория перед кодом",
        "lede": "Полная теория проекта 08: RAG-пайплайн, chunking, эмбеддинги, pgvector, hybrid search, "
                "генерация с цитатами и eval. Прочитайте перед M0–M3.",
        "sections": "11",
        "code": "Go · SQL · RAG",
        "level": "capstone · AI",
        "artifact": "теория → M0–M6",
        "summary": [
            "RAG — пайплайн; качество определяется retrieval.",
            "Ingestion: metadata, идемпотентность, версии.",
            "Chunking: recursive, overlap, parent-child.",
            "Embeddings: batch, cache, normalize, версия модели.",
            "pgvector HNSW; фильтры, recall@k; hybrid + RRF + rerank.",
            "Генерация: citations, refusal, injection; eval: golden set, faithfulness, cost.",
        ],
    },
}


PG_LINKS = {
    "01-taskflow": [
        ("01-sql-basics.html", "SQL и keyset-пагинация"),
        ("02-schema-design.html", "Схема и миграции"),
        ("05-performance-mvcc.html", "Индексы и EXPLAIN"),
        ("06-go-ecosystem.html", "pgx и sqlc"),
        ("practice.html", "Практика"),
    ],
    "02-pulse": [
        ("04-idempotency-outbox.html", "Outbox и ключи идемпотентности"),
        ("03-transactions-concurrency.html", "Транзакции и блокировки"),
        ("practice.html", "Практика"),
    ],
    "04-ledger": [
        ("03-transactions-concurrency.html", "Изоляция и блокировки"),
        ("04-idempotency-outbox.html", "Идемпотентность и outbox"),
        ("02-schema-design.html", "Деньги и схема"),
        ("practice.html", "Практика"),
    ],
    "05-beacon": [
        ("05-performance-mvcc.html", "Планы, индексы и MVCC"),
        ("06-go-ecosystem.html", "pgxpool и наблюдаемость"),
        ("practice.html", "Практика"),
    ],
    "08-sage": [
        ("05-performance-mvcc.html", "GIN, JSONB и планы"),
        ("06-go-ecosystem.html", "pgx и тесты"),
        ("practice.html", "Практика"),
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
    match = re.search(r"^## 3\. Теория\s*$(.*?)^## 4\.", text, re.S | re.M)
    if not match:
        raise SystemExit(f"Could not find '## 3. Теория' in {md_path}")
    section = match.group(1)
    # The web-version note is for Markdown readers; don't render it inside the site.
    section = re.sub(r"^>\s*\*\*Веб-версия.*?\n\n", "", section, flags=re.M | re.S)
    # Promote subsections (### 3.x) to page sections (h2), since §3 itself is the page.
    section = re.sub(r"^### ", "## ", section, flags=re.M)
    return section.strip()


def render_markdown(md: str, md_path: Path) -> str:
    try:
        result = subprocess.run(
            ["pandoc", "--from=markdown", "--to=html5", "--no-highlight"],
            input=md,
            text=True,
            capture_output=True,
            check=True,
        )
    except FileNotFoundError:
        raise SystemExit("pandoc is required: install pandoc and re-run")
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f"pandoc failed for {md_path}:\n{exc.stderr}")

    body = result.stdout
    # Pandoc emits <pre class="go"><code>; highlight.js expects a language-* class.
    body = re.sub(
        r'<pre class="([^"]+)"><code>',
        r'<pre class="\1"><code class="language-\1">',
        body,
    )
    body = body.replace("<pre><code>", '<pre><code class="language-plaintext">')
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
        "## 3. Теория\n\n"
        "> **Веб-версия этого раздела:** [theory.html](./theory.html) — с навигацией, подсветкой кода\n"
        "> и кнопкой «скопировать код». Markdown ниже остаётся каноническим исходником.\n"
    )
    text = text.replace("## 3. Теория\n", note, 1)
    md_path.write_text(text, encoding="utf-8")


def ensure_readme_link(readme_path: Path) -> None:
    text = readme_path.read_text(encoding="utf-8")
    if "[theory.html](./theory.html)" in text:
        return
    line = (
        "- **[theory.html](./theory.html)** — та же теория в виде отдельного сайта: навигация, "
        "подсветка кода, кнопка «скопировать код».\n"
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
    old = f'<a href="../projects/{project_dir}/PROJECT.md#3-теория">PROJECT.md §3</a>'
    new = f'<a href="../projects/{project_dir}/theory.html">веб-версии PROJECT.md §3</a>'
    if old in text:
        lesson_path.write_text(text.replace(old, new), encoding="utf-8")


def strip_web_note(md: str) -> str:
    """Remove the 'see the web version' blockquote from PROJECT.md."""
    return re.sub(r"^>\s*\*\*Веб-версия.*?\n\n", "", md, flags=re.M | re.S)


def drop_first_h1(body: str) -> str:
    """The page shell already provides h1; remove the document title from the body."""
    return re.sub(r"^\s*<h1[^>]*>.*?</h1>\s*", "", body, count=1, flags=re.S)


def build_plan_page(project_dir: str, meta: dict, check: bool = False) -> bool:
    md_path = PROJECTS_DIR / project_dir / "PROJECT.md"
    md = strip_web_note(md_path.read_text(encoding="utf-8"))
    body = drop_first_h1(render_markdown(md, md_path))
    body = re.sub(
        r'Миссия:\s*<a\s+href="\.\./\.\./MISSION\.md">MISSION\.md</a>',
        'Миссия курса: <a href="../../reference/mission.html">цель и границы</a>',
        body,
    )
    body = body.replace('href="../../MISSION.md"', 'href="../../reference/mission.html"')
    toc = toc_from_body(body)

    page_title = f"{meta['name']} — план и теория проекта {meta['num']} | Middle Go"
    meta_block = shell.head_meta(
        page_title, meta["lede"], f"projects/{project_dir}/plan.html", 2
    )
    header = shell.header(2, active_group="course")

    page = f"""<!doctype html>
<html lang="ru">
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
  <p class="breadcrumbs"><a href="../../lessons/0000-course-map.html">Курс</a><span>/</span><a href="../../lessons/{meta['lesson']}">Проект {meta['num']}</a><span>/</span>План и теория</p>
  <p class="kicker">Проект {meta['num']} · план и теория</p>
  <h1>{meta['name']}: план и теория</h1>
  <p class="lede">Полный PROJECT.md: цель, теория, план M0–M6, Definition of Done, вопросы на интервью
  и источники. Короткая версия теории — <a href="theory.html">theory.html</a>; брифинг —
  <a href="../../lessons/{meta['lesson']}">урок {meta['num']}</a>.</p>

  <div class="meta-grid">
    <div class="meta"><span class="label">Разделов</span><span class="value">7</span></div>
    <div class="meta"><span class="label">Код</span><span class="value">{meta['code']}</span></div>
    <div class="meta"><span class="label">Уровень</span><span class="value">{meta['level']}</span></div>
    <div class="meta"><span class="label">Артефакт</span><span class="value">{meta['artifact']}</span></div>
  </div>

  <div class="theory-layout">
    <aside class="theory-toc" aria-label="Содержание плана">
      <span class="toc-title">На этой странице</span>
      {toc}
{pg_related(project_dir)}
    </aside>

    <div class="theory-content">
{body}
    </div>
  </div>

  <nav class="lesson-nav" aria-label="Навигация по проекту">
    <a href="../../lessons/{meta['prev_lesson']}">← {meta['prev_label']}</a>
    <a class="next" href="../../lessons/{meta['next_lesson']}">{meta['next_label']} →</a>
  </nav>
</main>

<footer class="site-footer">
  <p>Middle Go · проект {meta['num']}, план и теория. Канонический исходник: <code>PROJECT.md</code>
  в репозитории; короткая теория: <a href="theory.html">theory.html</a>.</p>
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


MILESTONE_RE = re.compile(r"^### (M\d+)\.\s*(.+?)\s*—\s*(\d+)\s*ч\s*$", re.M)
FACT_RE = re.compile(
    r'<span class="label">(.*?)</span><span class="value">(.*?)</span>', re.S
)


def lesson_facts(lesson_name: str) -> dict[str, str]:
    """Read the Цель/Стек/Темы/Артефакт cards from the hand-written lesson."""
    text = (LESSONS_DIR / lesson_name).read_text(encoding="utf-8")
    facts: dict[str, str] = {}
    for label, value in FACT_RE.findall(text):
        key = html.unescape(re.sub(r"\s+", " ", label)).strip()
        facts[key] = re.sub(r"\s+", " ", value).strip()
    return facts


def split_project_md(md_path: Path) -> dict[str, tuple[str, str]]:
    """Split PROJECT.md into numbered sections: {"1": (title, body), ...}."""
    text = md_path.read_text(encoding="utf-8")
    chunks = re.split(r"^## (\d+)\.\s*(.*)$", text, flags=re.M)
    sections: dict[str, tuple[str, str]] = {}
    for i in range(1, len(chunks), 3):
        sections[chunks[i]] = (chunks[i + 1].strip(), chunks[i + 2].strip())
    if "4" not in sections or "5" not in sections:
        raise SystemExit(f"Could not parse numbered sections in {md_path}")
    return sections


def parse_milestones(plan_md: str) -> list[tuple[str, str, int]]:
    return [
        (match.group(1), match.group(2), int(match.group(3)))
        for match in MILESTONE_RE.finditer(plan_md)
    ]


def project_actions(meta: dict, current: str, primary: str | None = None) -> str:
    """Button row for the pages that belong to one project (current page omitted)."""
    items = [
        ("task.html", "Описание задания"),
        ("steps.html", "Пункты исполнения"),
        ("theory.html", "Теория"),
        ("plan.html", "Полный PROJECT.md"),
    ]
    links = []
    for slug, label in items:
        if slug == current:
            continue
        classes = "button primary" if slug == primary else "button ghost"
        links.append(f'<a class="{classes}" href="{slug}">{label}</a>')
    links.append(
        f'<a class="button ghost" href="../../lessons/{meta["lesson"]}">Бриф урока</a>'
    )
    return '<div class="button-row">\n    ' + "\n    ".join(links) + "\n  </div>"


def aside_actions(meta: dict, current: str, primary: str | None = None) -> str:
    items = [
        ("task.html", "Задание"),
        ("steps.html", "Пункты исполнения"),
        ("theory.html", "Теория"),
        ("plan.html", "PROJECT.md"),
    ]
    links = []
    for slug, label in items:
        if slug == current:
            continue
        classes = "button" + (" primary" if slug == primary else "")
        links.append(f'<a class="{classes}" href="{slug}">{label}</a>')
    return (
        '<div class="aside-actions">\n      '
        + "\n      ".join(links)
        + f'\n      <a class="button ghost" href="../../lessons/{meta["lesson"]}">Бриф урока</a>'
        + "\n      </div>"
    )


def build_task_page(project_dir: str, meta: dict, check: bool = False) -> bool:
    """The assignment description: goal, skills, deliverables and acceptance."""
    md_path = PROJECTS_DIR / project_dir / "PROJECT.md"
    sections = split_project_md(md_path)
    plan_md = sections["4"][1]
    milestones = parse_milestones(plan_md)
    tasks = len(re.findall(r"^- \[ \] ", plan_md, re.M))
    hours = sum(duration for _, _, duration in milestones)

    goal = render_markdown(sections["1"][1], md_path)
    skills = render_markdown(sections["2"][1], md_path)
    dod = render_markdown(sections["5"][1], md_path)

    deliverables = "\n      ".join(
        f'<a class="button" href="steps.html#{mid.lower()}">'
        f'<strong>{mid}</strong> · {name} <span class="button-meta">{duration} ч</span></a>'
        for mid, name, duration in milestones
    )
    ideas = "\n        ".join(f"<li>{item}</li>" for item in meta["summary"])
    facts = lesson_facts(meta["lesson"])
    fact_cards = "\n    ".join(
        f'<div class="meta"><span class="label">{label}</span>'
        f'<span class="value">{facts.get(label, "")}</span></div>'
        for label in ["Цель", "Стек", "Темы", "Артефакт"]
    )
    toc = "\n      ".join(
        [
            '<a href="#goal">Описание проекта</a>',
            '<a href="#skills">Что вы освоите</a>',
            '<a href="#ideas">Ключевые идеи</a>',
            '<a href="#deliverables">Что сдать</a>',
            '<a href="#criteria">Критерии приёмки</a>',
        ]
    )

    page_title = f"{meta['name']} — задание проекта {meta['num']} | Middle Go"
    page_lede = (
        f"Описание проекта {meta['num']} и задание: что нужно сделать, какие навыки он закрепляет, "
        "из чего состоит работа и по каким критериям её примут. Пошаговые задачи — на странице "
        "«Пункты исполнения»."
    )
    meta_block = shell.head_meta(
        page_title, page_lede, f"projects/{project_dir}/task.html", 2
    )
    header = shell.header(2, active_group="course")

    page = f"""<!doctype html>
<html lang="ru">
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
  <p class="breadcrumbs"><a href="../../lessons/0000-course-map.html">Курс</a><span>/</span><a href="../../lessons/{meta['lesson']}">Проект {meta['num']}</a><span>/</span>Задание</p>
  <p class="kicker">Проект {meta['num']} · задание</p>
  <h1>{meta['name']}: задание</h1>
  <p class="lede">{page_lede}</p>
  {project_actions(meta, "task.html", "steps.html")}

  <div class="meta-grid">
    {fact_cards}
  </div>

  <div class="theory-layout">
    <aside class="theory-toc" aria-label="Содержание задания">
      <span class="toc-title">На этой странице</span>
      {toc}
      {aside_actions(meta, "task.html", "steps.html")}
    </aside>

    <div class="theory-content">
      <h2 id="goal">Описание проекта</h2>
{goal}

      <h2 id="skills">Что вы освоите</h2>
{skills}

      <h2 id="ideas">Ключевые идеи</h2>
      <p>Пять–шесть идей, на которых держится проект. Полное объяснение с кодом и trade-offs — в теории.</p>
      <ul class="checklist">
        {ideas}
      </ul>
      <div class="button-row">
        <a class="button primary" href="theory.html">Читать теорию проекта</a>
        <a class="button ghost" href="steps.html">Пункты исполнения</a>
      </div>

      <h2 id="deliverables">Что сдать</h2>
      <p>Работа разбита на {len(milestones)} milestone'ов и {tasks} задач — это примерно {hours} часов.
      У каждого шага свой результат и acceptance-критерий:</p>
      <div class="button-list">
      {deliverables}
      </div>

      <h2 id="criteria">Критерии приёмки</h2>
      <p>Проект принят, когда выполнены все пункты Definition of Done:</p>
{dod}
    </div>
  </div>

  {shell.project_pager(2, project_dir, "task.html", "задания проектов")}
</main>

<footer class="site-footer">
  <p>Middle Go · проект {meta['num']}, задание. Канонический исходник: <code>PROJECT.md</code>;
  пошаговые задачи: <a href="steps.html">steps.html</a>.</p>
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
    tasks = len(re.findall(r"^- \[ \] ", plan_md, re.M))
    hours = sum(duration for _, _, duration in milestones)

    # §4 subsections become page sections; anchors stay short and stable (m0…m6).
    plan_web = re.sub(r"^### ", "## ", plan_md, flags=re.M)
    body = render_markdown(plan_web, md_path)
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
      <h2 id="after">После последнего milestone'а</h2>
      <p>Когда все шаги закрыты, сверьтесь с критериями приёмки, прогоните self-review и покажите
      проект на mock-интервью.</p>
      <div class="button-row">
        <a class="button primary" href="task.html#criteria">Критерии приёмки</a>
        <a class="button" href="plan.html#self-review-и-вопросы-на-интервью">Self-review и вопросы</a>
        <a class="button ghost" href="theory.html">Теория проекта</a>
      </div>"""
    toc = toc_from_body(body)

    page_title = f"{meta['name']} — пункты исполнения проекта {meta['num']} | Middle Go"
    page_lede = (
        f"Пошаговый чек-лист проекта {meta['num']}: {len(milestones)} milestone'ов, {tasks} задач "
        "и acceptance-критерий после каждого шага. Отмечайте прогресс — он сохраняется в браузере."
    )
    meta_block = shell.head_meta(
        page_title, page_lede, f"projects/{project_dir}/steps.html", 2
    )
    header = shell.header(2, active_group="course")

    page = f"""<!doctype html>
<html lang="ru">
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
  <p class="breadcrumbs"><a href="../../lessons/0000-course-map.html">Курс</a><span>/</span><a href="../../lessons/{meta['lesson']}">Проект {meta['num']}</a><span>/</span>Пункты исполнения</p>
  <p class="kicker">Проект {meta['num']} · пункты исполнения</p>
  <h1>{meta['name']}: пункты исполнения</h1>
  <p class="lede">{page_lede}</p>
  {project_actions(meta, "steps.html")}

  <div class="meta-grid">
    <div class="meta"><span class="label">Milestone'ов</span><span class="value">{len(milestones)}</span></div>
    <div class="meta"><span class="label">Задач</span><span class="value">{tasks}</span></div>
    <div class="meta"><span class="label">Объём</span><span class="value">{hours} ч</span></div>
    <div class="meta"><span class="label">Стек</span><span class="value">{meta['code']}</span></div>
  </div>

  <div class="theory-layout">
    <aside class="theory-toc" aria-label="Содержание плана">
      <span class="toc-title">На этой странице</span>
      {toc}
      {aside_actions(meta, "steps.html")}
    </aside>

    <div class="theory-content">
{body}
    </div>
  </div>

  {shell.project_pager(2, project_dir, "steps.html", "пункты исполнения проектов")}
</main>

<footer class="site-footer">
  <p>Middle Go · проект {meta['num']}, пункты исполнения. Канонический исходник: <code>PROJECT.md</code> §4–§5;
  описание задания: <a href="task.html">task.html</a>.</p>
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

    page_title = "Анализ рынка Middle Go: вакансии и требования | Middle Go"
    page_lede = (
        "Вакансии, вилки и требования РФ и зарубежного рынка. Снимок на 04.12.2026: "
        "цифры не обновляются автоматически, ограничения выборки описаны в начале документа."
    )
    meta_block = shell.head_meta(page_title, page_lede, "reference/market.html", 1)
    header = shell.header(1, "market")

    page = f"""<!doctype html>
<html lang="ru">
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
  <p class="breadcrumbs"><a href="../lessons/0000-course-map.html">Курс</a><span>/</span>Анализ рынка</p>
  <p class="kicker">Reference · срез 04.12.2026</p>
  <h1>Анализ рынка Middle Go</h1>
  <p class="lede">Вакансии, вилки и требования РФ и зарубежного рынка. Это снимок на 04.12.2026:
  цифры не обновляются автоматически, ограничения выборки описаны в начале документа.</p>

  <div class="theory-layout">
    <aside class="theory-toc" aria-label="Содержание анализа">
      <span class="toc-title">На этой странице</span>
      {toc}
    </aside>

    <div class="theory-content">
{body}
    </div>
  </div>
</main>

<footer class="site-footer">
  <p>Middle Go · анализ рынка. Канонический исходник: <code>go_middle_market.md</code> в репозитории.
  Срез 04.12.2026.</p>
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
        "Цель перехода C++ → Go, критерии успеха, ограничения и границы курса. "
        "Все решения о темах и порядке проектов сверяются с этим документом."
    )
    meta_block = shell.head_meta(page_title, page_lede, "reference/mission.html", 1)
    header = shell.header(1, "mission")

    page = f"""<!doctype html>
<html lang="ru">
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
  <p class="breadcrumbs"><a href="../lessons/0000-course-map.html">Курс</a><span>/</span>Миссия</p>
  <p class="kicker">Reference · зачем этот курс</p>
  <h1>Mission: Remote Go Developer</h1>
  <p class="lede">Цель перехода C++ → Go, критерии успеха, ограничения и границы курса. Все решения
  о темах и порядке проектов сверяются с этим документом.</p>

  <div class="theory-layout">
    <aside class="theory-toc" aria-label="Содержание миссии">
      <span class="toc-title">На этой странице</span>
      {toc}
    </aside>

    <div class="theory-content">
{body}
    </div>
  </div>
</main>

<footer class="site-footer">
  <p>Middle Go · миссия. Канонический исходник: <code>MISSION.md</code> в репозитории.</p>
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
    body = render_markdown(theory_md, md_path)
    toc = toc_from_body(body)

    summary_items = "".join(f"<li>{item}</li>" for item in meta["summary"])
    meta_grid = f"""
  <div class="meta-grid">
    <div class="meta"><span class="label">Разделов</span><span class="value">{meta['sections']}</span></div>
    <div class="meta"><span class="label">Код</span><span class="value">{meta['code']}</span></div>
    <div class="meta"><span class="label">Уровень</span><span class="value">{meta['level']}</span></div>
    <div class="meta"><span class="label">Артефакт</span><span class="value">{meta['artifact']}</span></div>
  </div>"""

    page_title = f"{meta['name']} — теория проекта {meta['num']} | Middle Go"
    meta_block = shell.head_meta(
        page_title, meta["lede"], f"projects/{project_dir}/theory.html", 2
    )
    header = shell.header(2, active_group="course")
    pager = shell.theory_pager(2, project_dir)

    page = f"""<!doctype html>
<html lang="ru">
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
  <p class="breadcrumbs"><a href="../../lessons/0000-course-map.html">Курс</a><span>/</span><a href="../../lessons/{meta['lesson']}">Проект {meta['num']}</a><span>/</span>Теория</p>
  <p class="kicker">{meta['kicker']}</p>
  <h1>{meta['title']}</h1>
  <p class="lede">{meta['lede']}</p>
{meta_grid}

  <div class="theory-layout">
    <aside class="theory-toc" aria-label="Содержание теории">
      <span class="toc-title">На этой странице</span>
      {toc}
{pg_related(project_dir)}
      <a href="#summary">Конспект</a>
      <a href="#next">Что дальше</a>
    </aside>

    <div class="theory-content">
{body}

      <section id="summary">
        <h2>Конспект в шесть строк</h2>
        <div class="callout tip">
          <span class="callout-title">Запомнить</span>
          <ol class="summary-list">
            {summary_items}
          </ol>
        </div>
      </section>

      <section id="next">
        <h2>Что дальше</h2>
        <p>Теория прочитана — переходите к практике. Не пытайтесь запомнить всё: возвращайтесь в нужный
        раздел, когда milestone требует соответствующего решения.</p>
        <ul>
          <li><a href="../../lessons/{meta['lesson']}">Брифинг проекта {meta['num']}</a> — quiz и критерии готовности.</li>
          <li><a href="plan.html#план-реализации">plan.html §4</a> — план M0–M6 с acceptance-критериями.</li>
          <li><a href="../../reference/go-cheatsheet.html">Go-шпаргалка</a> — синтаксис, который нужен каждый день.</li>
          <li><a href="../../lessons/0009-knowledge-check.html">Проверка знаний</a> — 24 вопроса по всем проектам.</li>
          <li><a href="../../lessons/0010-qa.html">Q&amp;A</a> — короткие ответы на частые вопросы.</li>
          <li><a href="../../reference/glossary.html">Словарь</a> — если встретили незнакомый термин.</li>
        </ul>
        <div class="callout">
          <span class="callout-title">Спросите учителя</span>
          <p>Не поняли раздел или хотите разобрать свой код? Вернитесь в чат и задайте вопрос — разберём
          на вашем примере, а не на абстрактном.</p>
        </div>
      </section>
    </div>
  </div>

  {pager}

  <nav class="lesson-nav" aria-label="Навигация по проекту">
    <a href="../../lessons/{meta['prev_lesson']}">← {meta['prev_label']}</a>
    <a class="next" href="../../lessons/{meta['next_lesson']}">{meta['next_label']} →</a>
  </nav>
</main>

<footer class="site-footer">
  <p>Middle Go · проект {meta['num']}, теория. Канонический исходник: <code>PROJECT.md</code> в репозитории;
  веб-версия: <a href="plan.html">plan.html</a>.</p>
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
