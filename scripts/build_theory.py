#!/usr/bin/env python3
"""Build the HTML theory pages for projects 02–08 from PROJECT.md §3.

Usage:
    python3 scripts/build_theory.py

Requires pandoc (tested with 2.17). The Markdown in PROJECT.md stays the
canonical source; this script renders it into the course HTML shell and
adds a table of contents, a summary, and links to the lesson/plan.

Project 01 has a hand-written theory.html (it includes an extra Dockerfile
example and a custom intro), so it is intentionally not regenerated here.
"""

from __future__ import annotations

import html
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECTS_DIR = ROOT / "projects"
LESSONS_DIR = ROOT / "lessons"

PROJECTS = {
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
    return body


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


def build_page(project_dir: str, meta: dict) -> None:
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

    page = f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{meta['name']} — теория проекта {meta['num']} | Middle Go</title>
<link rel="stylesheet" href="../../assets/course.css">
<link rel="stylesheet" href="../../assets/highlight.css">
</head>
<body>
<header class="site-header">
  <div class="inner">
    <a class="brand" href="../../lessons/0000-course-map.html">Middle Go · курс</a>
    <nav>
      <a href="../../lessons/0000-course-map.html">Маршрут</a>
      <a href="../../lessons/0009-knowledge-check.html">Тесты</a>
      <a href="../../lessons/0010-qa.html">Q&amp;A</a>
      <a href="../../reference/stack-map.html">Стек</a>
      <a href="../../reference/glossary.html">Словарь</a>
      <a href="../../reference/go-cheatsheet.html">Шпаргалка</a>
      <a href="../../reference/site-guide.html">Гид</a>
    </nav>
  </div>
</header>

<main class="wide">
  <p class="breadcrumbs"><a href="../../lessons/0000-course-map.html">Курс</a><span>/</span><a href="../../lessons/{meta['lesson']}">Проект {meta['num']}</a><span>/</span>Теория</p>
  <p class="kicker">{meta['kicker']}</p>
  <h1>{meta['title']}</h1>
  <p class="lede">{meta['lede']}</p>
{meta_grid}

  <div class="theory-layout">
    <aside class="theory-toc" aria-label="Содержание теории">
      <span class="toc-title">На этой странице</span>
      {toc}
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
          <li><a href="PROJECT.md#4-план-реализации">PROJECT.md §4</a> — план M0–M6 с acceptance-критериями.</li>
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

  <nav class="lesson-nav">
    <a href="../../lessons/{meta['prev_lesson']}">← {meta['prev_label']}</a>
    <a class="next" href="../../lessons/{meta['next_lesson']}">{meta['next_label']} →</a>
  </nav>
</main>

<footer class="site-footer">
  <p>Middle Go · проект {meta['num']}, теория. Канонический исходник: <a href="PROJECT.md#3-теория">PROJECT.md §3</a>.</p>
</footer>
<script src="../../assets/highlight.min.js"></script>
<script src="../../assets/highlight-languages/yaml.min.js"></script>
<script src="../../assets/highlight-languages/json.min.js"></script>
<script src="../../assets/highlight-languages/dockerfile.min.js"></script>
<script src="../../assets/highlight-languages/protobuf.min.js"></script>
<script src="../../assets/highlight-languages/ini.min.js"></script>
<script src="../../assets/code.js"></script>
<script src="../../assets/progress.js"></script>
</body>
</html>
"""

    out_path = PROJECTS_DIR / project_dir / "theory.html"
    out_path.write_text(page, encoding="utf-8")
    print(f"wrote {out_path.relative_to(ROOT)} ({len(page.splitlines())} lines, {len(body.splitlines())} body lines)")

    ensure_md_link(md_path)
    ensure_readme_link(PROJECTS_DIR / project_dir / "README.md")
    update_lesson_link(LESSONS_DIR / meta["lesson"], project_dir)


def main() -> None:
    for project_dir, meta in PROJECTS.items():
        build_page(project_dir, meta)


if __name__ == "__main__":
    main()
