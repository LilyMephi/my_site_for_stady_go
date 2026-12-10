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
        "summary": "CRUD, NULL, keyset-пагинация, RETURNING, JOIN, CTE, агрегаты и окна.",

        "ideas": ['NULL — это «неизвестно»: сравнение с ним даёт NULL.', 'Keyset-пагинация дешевле OFFSET на глубине.', 'RETURNING убирает гонку и второй round-trip.', 'Окна не схлопывают строки, GROUP BY — схлопывает.'],        "tags": ["SELECT", "keyset", "RETURNING", "окна"],
        "quiz": [
            {
                "q": "Что вернёт <code>NOT IN (SELECT ...)</code>, если подзапрос содержит <code>NULL</code>?",
                "correct": "Ни одной строки: условие становится NULL",
                "wrong": ["Все строки", "Ошибку синтаксиса", "Только NULL-строки"],
                "why": "Сравнение с NULL даёт NULL, а WHERE пропускает только true. Используйте NOT EXISTS или позитивное условие.",
            },
            {
                "q": "Какой индекс нужен для keyset-пагинации <code>WHERE (created_at, id) &lt; ($1, $2) ORDER BY created_at DESC, id DESC</code>?",
                "correct": "Составной B-tree <code>(created_at, id)</code>",
                "wrong": ["GIN по created_at", "BRIN по id", "Hash по created_at"],
                "why": "Row comparison использует операторы B-tree, а индекс должен повторять порядок сортировки и tiebreaker по id.",
            },
            {
                "q": "Почему <code>INSERT ... RETURNING</code> лучше пары <code>INSERT</code> + <code>SELECT</code>?",
                "correct": "Возвращает строки этой команды в одном snapshot и без гонки",
                "wrong": ["Сжимает WAL", "Отключает триггеры", "Не требует транзакции"],
                "why": "RETURNING — свойство атомарности: второй SELECT мог бы увидеть уже изменённую конкурентом строку.",
            },
        ],
    },
    {
        "id": "02",
        "file": "02-schema-design.md",
        "slug": "02-schema-design",
        "label": "Схема",
        "projects": ["01", "04"],
        "summary": "Типы, ограничения, индексы от ограничений, паттерны схемы и безопасные миграции.",

        "ideas": ['timestamptz — для моментов времени, numeric — для денег.', 'Ограничения — контракт БД, а не комментарий.', 'FK не создаёт индекс автоматически.', 'Миграции — expand/contract и CONCURRENTLY.'],        "tags": ["DDL", "numeric", "timestamptz", "миграции"],
        "quiz": [
            {
                "q": "Какой тип хранить для момента времени в приложении?",
                "correct": "<code>timestamptz</code>",
                "wrong": ["<code>timestamp</code> без зоны", "<code>date</code>", "<code>text</code>"],
                "why": "timestamptz хранит UTC, а часовой пояс применяется на границе. timestamp без зоны молча игнорирует offset.",
            },
            {
                "q": "Что выбрать для денег в PostgreSQL?",
                "correct": "<code>numeric</code> или <code>bigint</code> в минорных единицах",
                "wrong": ["<code>float8</code>", "<code>real</code>", "<code>money</code> для переносимого приложения"],
                "why": "float теряет точность, а money зависит от lc_monetary. Точная арифметика — numeric или целые копейки.",
            },
            {
                "q": "Что даёт <code>uuidv7()</code> по сравнению с v4?",
                "correct": "Time-ordered значения лучше ложатся в правый край B-tree",
                "wrong": ["Гарантирует уникальность без индекса", "Шифрует идентификатор", "Заменяет primary key"],
                "why": "v7 включает время и растёт монотонно, поэтому вставки локальнее. Уникальность всё равно обеспечивает PK/UNIQUE.",
            },
        ],
    },
    {
        "id": "03",
        "file": "03-transactions-concurrency.md",
        "slug": "03-transactions-concurrency",
        "label": "Транзакции",
        "projects": ["01", "02", "04"],
        "summary": "ACID, уровни изоляции, FOR UPDATE, SKIP LOCKED, дедлоки и advisory locks.",

        "ideas": ['Read Committed по умолчанию; Serializable требует retry.', 'FOR UPDATE защищает строку, SKIP LOCKED — очередь.', 'Дедлок лечится порядком блокировок.', 'Долгая транзакция мешает VACUUM.'],        "tags": ["ACID", "SERIALIZABLE", "deadlock", "SKIP LOCKED"],
        "quiz": [
            {
                "q": "Какой уровень изоляции в PostgreSQL по умолчанию?",
                "correct": "Read Committed",
                "wrong": ["Repeatable Read", "Serializable", "Read Uncommitted"],
                "why": "PostgreSQL принимает Read Uncommitted в синтаксисе, но ведёт себя как Read Committed.",
            },
            {
                "q": "Что делать при SQLSTATE <code>40001</code> в Serializable?",
                "correct": "Повторить всю транзакцию с нового снимка и backoff",
                "wrong": ["Продолжить с savepoint", "Игнорировать ошибку", "Навсегда понизить изоляцию до RC"],
                "why": "Serialization failure означает, что транзакция не применена. Повторять нужно целиком, а не отдельный запрос.",
            },
            {
                "q": "Почему <code>SKIP LOCKED</code> не подходит для денежных переводов?",
                "correct": "Он может пропустить строку, которую уже обрабатывает другой воркер",
                "wrong": ["Он блокирует всю таблицу", "Он не работает в транзакции", "Он требует Serializable"],
                "why": "SKIP LOCKED создан для очередей. Для денег нужна согласованная блокировка всех участвующих строк.",
            },
        ],
    },
    {
        "id": "04",
        "file": "04-idempotency-outbox.md",
        "slug": "04-idempotency-outbox",
        "label": "Идемпотентность",
        "projects": ["01", "02", "04"],
        "summary": "Ключи идемпотентности, ON CONFLICT, transactional outbox, релей и очистка.",

        "ideas": ['Ключ идемпотентности — это состояние, а не флаг.', 'ON CONFLICT атомарен; пустой RETURNING — ключ занят.', 'Outbox пишется в той же транзакции, что и бизнес-изменение.', 'Relay использует SKIP LOCKED и повторяет публикацию.'],        "tags": ["idempotency", "outbox", "ON CONFLICT", "relay"],
        "quiz": [
            {
                "q": "<code>INSERT ... ON CONFLICT DO NOTHING RETURNING key</code> вернул 0 строк. Что это значит?",
                "correct": "Ключ уже захвачен: нужно прочитать существующую запись",
                "wrong": ["Транзакция отменена", "Таблица пуста", "Ключ свободен"],
                "why": "ON CONFLICT DO NOTHING не возвращает конфликтующую строку. Пустой RETURNING — сигнал «ключ уже наш».",
            },
            {
                "q": "Зачем outbox пишется в одной транзакции с бизнес-изменением?",
                "correct": "Убирает dual write: событие и изменение фиксируются вместе",
                "wrong": ["Ускоряет Kafka", "Заменяет консьюмера", "Гарантирует exactly-once в Kafka"],
                "why": "Outbox не делает доставку exactly-once. Он гарантирует, что событие не потеряется и не разойдётся с БД.",
            },
            {
                "q": "Что должен сделать консьюмер при повторной доставке?",
                "correct": "Проверить id обработанного сообщения в той же транзакции",
                "wrong": ["Всегда падать", "Удалить offset", "Очистить DLQ"],
                "why": "At-least-once означает дубли. Идемпотентный консьюмер хранит обработанные id вместе с побочным эффектом.",
            },
        ],
    },
    {
        "id": "05",
        "file": "05-performance-mvcc.md",
        "slug": "05-performance-mvcc",
        "label": "Производительность",
        "projects": ["01", "04", "05", "08"],
        "summary": "B-tree и GIN, EXPLAIN, статистика, MVCC, VACUUM, bloat и пулинг соединений.",

        "ideas": ['Индекс строится под запрос, а не «на всякий случай».', 'EXPLAIN ANALYZE показывает факт, а не оценку.', 'MVCC даёт читателям снимок, но плодит dead tuples.', 'Пул: MaxConns × инстансы < max_connections.'],        "tags": ["EXPLAIN", "GIN", "MVCC", "VACUUM", "pgxpool"],
        "quiz": [
            {
                "q": "<code>Seq Scan</code> на большой таблице с сильным фильтром — что проверить первым?",
                "correct": "Селективность и наличие подходящего индекса",
                "wrong": ["Увеличить пул соединений", "Отключить autovacuum", "Навсегда включить <code>enable_seqscan=off</code>"],
                "why": "Сначала план и статистика. Отключение seqscan — только диагностический приём, а не настройка продакшена.",
            },
            {
                "q": "Что означает <code>Buffers: shared read</code> в EXPLAIN?",
                "correct": "Страницы читались с диска, а не из shared buffers",
                "wrong": ["Данные уже в кеше", "Индекс не использован", "Сортировка ушла на диск"],
                "why": "hit — страница была в кеше, read — пришлось читать с диска. Это ключевой сигнал по I/O.",
            },
            {
                "q": "Зачем <code>ANALYZE</code> после массовой загрузки?",
                "correct": "Обновить статистику, чтобы планировщик точнее оценивал строки",
                "wrong": ["Освободить место на диске", "Перестроить все индексы", "Удалить dead tuples"],
                "why": "Без свежей статистики оценки rows расходятся с actual rows, и план выбирается неверно.",
            },
        ],
    },
    {
        "id": "06",
        "file": "06-go-ecosystem.md",
        "slug": "06-go-ecosystem",
        "label": "Go",
        "projects": ["01", "04", "05"],
        "summary": "pgx/v5, pgxpool, pgtype, sqlc, миграции, SQLSTATE и интеграционные тесты.",

        "ideas": ['pgxpool — основной пул для сервиса.', 'Ошибки разбираются по SQLSTATE через errors.As.', 'rows.Close() и rows.Err() обязательны.', 'sqlc генерирует код, миграции катятся отдельно.'],        "tags": ["pgx", "pgxpool", "sqlc", "goose", "testcontainers"],
        "quiz": [
            {
                "q": "Как достать SQLSTATE из ошибки pgx?",
                "correct": "<code>errors.As(err, &amp;pgErr)</code> и <code>pgErr.Code</code>",
                "wrong": ["Сравнить <code>err.Error()</code>", "Сравнить с <code>pgx.ErrNoRows</code>", "Через <code>recover()</code>"],
                "why": "Код ошибки — структурированное поле <code>*pgconn.PgError</code>. Текст ошибки локализуем и нестабилен.",
            },
            {
                "q": "Что обязательно после успешного <code>pool.Query</code>?",
                "correct": "<code>defer rows.Close()</code> и проверка <code>rows.Err()</code>",
                "wrong": ["<code>pool.Close()</code>", "<code>tx.Commit()</code>", "<code>runtime.GC()</code>"],
                "why": "Незакрытые rows держат соединение, а ошибка итерации видна только через rows.Err().",
            },
            {
                "q": "Почему нельзя держать транзакцию во время HTTP-вызова?",
                "correct": "Долгая транзакция держит соединение и блокировки, мешает VACUUM",
                "wrong": ["pgx запрещает HTTP", "Транзакция станет read-only", "Kafka закроет offset"],
                "why": "Внешний вызов внутри транзакции растягивает блокировки и увеличивает риск таймаутов и deadlock.",
            },
        ],
    },
]

REFERENCES = [
    {
        "file": "PRACTICE.md",
        "slug": "practice",
        "label": "Практика",
        "title": "Практика: сквозной мини-ledger",
        "summary": "44 задания по всем шести блокам: от CRUD и keyset до outbox, EXPLAIN и pgx.",
    },
    {
        "file": "CHEATSHEET.md",
        "slug": "cheatsheet",
        "label": "Шпаргалка",
        "title": "PostgreSQL: шпаргалка для Go-разработчика",
        "summary": "psql, типы, keyset, блокировки, индексы, EXPLAIN, SQLSTATE, pgx и PgBouncer.",
    },
    {
        "file": "RESOURCES.md",
        "slug": "resources",
        "label": "Ресурсы",
        "title": "Ресурсы для изучения PostgreSQL",
        "summary": "Официальная документация, тренажёры, книги, блоги и инструменты Go-экосистемы.",
    },
]

TOC_TITLES = {
    "01": "SQL",
    "02": "Схема",
    "03": "Транзакции",
    "04": "Идемпотентность",
    "05": "Производительность",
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
            f'<a href="{block["slug"]}.html"{cls}>Блок {block["id"]} · {TOC_TITLES[block["id"]]}</a>'
        )
    chapter_links.append('<a href="practice.html">Практика</a>')
    chapter_links.append('<a href="cheatsheet.html">Шпаргалка</a>')
    chapter_links.append('<a href="resources.html">Ресурсы</a>')
    chapter_links.append('<a href="test.html">Тест · 18 вопросов</a>')

    toc_parts = []
    for anchor, label, depth in toc:
        cls = ' class="is-sub"' if depth == 3 else ""
        toc_parts.append(f'<a href="#{anchor}"{cls}>{html.escape(label)}</a>')
    toc_links = "\n        ".join(toc_parts)
    return f"""<aside class="theory-toc" aria-label="Содержание раздела PostgreSQL">
      <span class="toc-title">На этой странице</span>
      {toc_links}
      <div class="pg-related">
        <span class="toc-title">Блоки PostgreSQL</span>
        {" ".join(chapter_links)}
      </div>
    </aside>"""


def header(active: str, prefix: str = "") -> str:
    if active in {"index", ""}:
        key = "postgresql"
    else:
        key = f"pg-{active}"
    return shell.header(1, key)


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
    meta_block = shell.head_meta(page_title, description or title, rel_path, 1)
    if '<main id="main"' not in body:
        body = body.replace("<main", '<main id="main"', 1)
    return f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(page_title)}</title>
{meta_block}
<link rel="stylesheet" href="../assets/course.css">
<link rel="stylesheet" href="../assets/highlight.css">
</head>
<body>
{header(active)}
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

    goal = meta.get("Цель", block["summary"])
    date = meta.get("Дата", "09.12.2026")
    projects = meta.get("Проекты курса", ", ".join(block["projects"]))
    quiz = quiz_markup(block["quiz"])

    content = f"""<main class="wide">
  <p class="breadcrumbs"><a href="../lessons/0000-course-map.html">Курс</a><span>/</span><a href="index.html">PostgreSQL</a><span>/</span>Блок {block["id"]}</p>
  <p class="kicker">PostgreSQL · блок {block["id"]} · {block["label"]}</p>
  <h1>{html.escape(title)}</h1>
  <p class="lede">{sentence(inline_md(goal))}</p>

  <div class="meta-grid">
    <div class="meta"><span class="label">Блок</span><span class="value">{block["id"]} · {block["label"]}</span></div>
    <div class="meta"><span class="label">Проекты</span><span class="value">{html.escape(projects)}</span></div>
    <div class="meta"><span class="label">Версия PG</span><span class="value">19.0 · примеры 18+</span></div>
    <div class="meta"><span class="label">Дата сверки</span><span class="value">{html.escape(date)}</span></div>
  </div>

  <div class="pg-chapter-banner">
    <div>
      <span class="label">Ключевые идеи блока</span>
      <ul class="summary-list">
        {"".join(f"<li>{inline_md(item)}</li>" for item in block["ideas"])}
      </ul>
    </div>
    <label class="pg-complete">
      <input type="checkbox" data-pg-block="{block["id"]}">
      <span>Блок пройден</span>
    </label>
  </div>

  <div class="theory-layout">
    {sidebar(toc, block["id"])}
    <div class="theory-content">
{body}

      <section id="quiz">
        <h2>Проверь себя</h2>
        <p class="small">Три вопроса на ключевые решения блока. После ответа появится объяснение.</p>
        <div class="pg-quiz">
      {quiz}
        </div>
      </section>

      <section id="next">
        <h2>Что дальше</h2>
        <p>Закрепите блок практикой и проверьте себя тестом. Задания — в <a href="practice.html">сквозном мини-ledger</a>;
        команды на каждый день — в <a href="cheatsheet.html">шпаргалке</a>.</p>
        <div class="project-grid">
          <a class="project-card" href="practice.html">
            <span class="num">Практика</span>
            <h3>Задания блока</h3>
            <p>Сначала запрос, потом чтение. Чек-лист закрывается после воспроизведения.</p>
          </a>
          <a class="project-card" href="test.html">
            <span class="num">Тест</span>
            <h3>18 вопросов</h3>
            <p>Все шесть блоков, объяснения и общий результат.</p>
          </a>
        </div>
      </section>

      <nav class="lesson-nav" aria-label="Навигация по блокам">
        <a href="{chapter_prev(block)}">← {chapter_prev_label(block)}</a>
        <a class="next" href="{chapter_next(block)}">{chapter_next_label(block)} →</a>
      </nav>
    </div>
  </div>
</main>

{footer("PostgreSQL для Go-бэкенда · блок " + block["id"] + ". Канонический исходник: <code>reference/research/postgresql/" + block["file"] + "</code>.")}"""

    return page_shell(
        f"{block['label']}: блок {block['id']}",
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
        return "Раздел PostgreSQL"
    return f'Блок {BLOCKS[idx - 1]["id"]} · {TOC_TITLES[BLOCKS[idx - 1]["id"]]}'


def chapter_next(block: dict) -> str:
    idx = BLOCKS.index(block)
    if idx == len(BLOCKS) - 1:
        return "practice.html"
    return f'{BLOCKS[idx + 1]["slug"]}.html'


def chapter_next_label(block: dict) -> str:
    idx = BLOCKS.index(block)
    if idx == len(BLOCKS) - 1:
        return "Практика"
    return f'Блок {BLOCKS[idx + 1]["id"]} · {TOC_TITLES[BLOCKS[idx + 1]["id"]]}'


def build_reference(ref: dict) -> str:
    path = SRC / ref["file"]
    title, meta, body_md = parse_markdown(path)
    body = rewrite_links(run_pandoc(body_md, path))
    toc = toc_from_body(body)
    lede = (
        meta.get("Цель")
        or meta.get("Правило")
        or meta.get("Как пользоваться")
        or ref["summary"]
    )
    date = meta.get("Дата") or meta.get("Дата проверки ссылок") or "09.12.2026"

    toolbar = ""
    if ref["slug"] in {"cheatsheet", "resources"}:
        toolbar = f"""
  <div class="pg-toolbar">
    <label class="pg-search-label">
      <span class="sr-only">Поиск по разделу</span>
      <input class="qa-search" type="search" placeholder="Найти команду, тип или источник…" data-pg-filter-page>
    </label>
    <span class="qa-count" data-pg-filter-count></span>
  </div>
  <p class="qa-empty" data-pg-empty>Ничего не найдено. Попробуйте другой запрос.</p>"""

    task_panel = ""
    if ref["slug"] == "practice":
        task_panel = """
  <section class="progress-panel pg-task-panel" data-pg-task-progress>
    <div class="progress-panel-head">
      <div><span class="kicker">Трекер практики</span><h2 data-pg-task-title>0 из 0 заданий</h2></div>
      <span class="progress-percent" data-pg-task-percent>0%</span>
    </div>
    <div class="progress-track"><div class="progress-fill" data-pg-task-fill></div></div>
    <p class="progress-hint">Отмечайте задания после того, как получили результат и объяснили его. Прогресс хранится в этом браузере.</p>
    <div class="progress-actions"><button class="button ghost" type="button" data-pg-task-reset>Сбросить практику</button></div>
  </section>"""

    content = f"""<main class="wide">
  <p class="breadcrumbs"><a href="../lessons/0000-course-map.html">Курс</a><span>/</span><a href="index.html">PostgreSQL</a><span>/</span>{ref["label"]}</p>
  <p class="kicker">PostgreSQL · {ref["label"]}</p>
  <h1>{html.escape(title)}</h1>
  <p class="lede">{sentence(inline_md(lede))}</p>

  <div class="meta-grid">
    <div class="meta"><span class="label">Тип</span><span class="value">{ref["label"]}</span></div>
    <div class="meta"><span class="label">Блоков</span><span class="value">6</span></div>
    <div class="meta"><span class="label">Версия PG</span><span class="value">19.0 · примеры 18+</span></div>
    <div class="meta"><span class="label">Дата сверки</span><span class="value">{html.escape(date)}</span></div>
  </div>
{task_panel}{toolbar}

  <div class="theory-layout">
    {sidebar(toc, None)}
    <div class="theory-content">
{body}

      <nav class="lesson-nav" aria-label="Навигация по разделу">
        <a href="index.html">← Раздел PostgreSQL</a>
        <a class="next" href="test.html">Тест · 18 вопросов →</a>
      </nav>
    </div>
  </div>
</main>

{footer("PostgreSQL для Go-бэкенда · " + ref["label"] + ". Канонический исходник: <code>reference/research/postgresql/" + ref["file"] + "</code>.")}"""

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
        <span class="num">Блок {block["id"]} · {block["label"]}</span>
        <h3>{TOC_TITLES[block["id"]]}</h3>
        <p>{html.escape(block["summary"])}</p>
        <div class="stack">{tags}</div>
        <div class="card-progress" data-pg-card="{block["id"]}">
          <div class="card-progress-meta"><span class="progress-state todo" data-pg-card-state>Не начат</span><span class="card-count" data-pg-card-count>0 / 1</span></div>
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
  <p class="breadcrumbs"><a href="../lessons/0000-course-map.html">Курс</a><span>/</span>PostgreSQL</p>
  <p class="kicker">PostgreSQL · отдельный раздел · 6 блоков</p>
  <h1>PostgreSQL для Go-бэкенда</h1>
  <p class="lede">Шесть блоков от SQL и схемы до транзакций, идемпотентности, EXPLAIN и pgx.
  Материал сверен с документацией PostgreSQL 19.0; примеры совместимы с 18+. Это углубление
  тем из проектов <a href="../lessons/0001-project-taskflow.html">01 TaskFlow</a>,
  <a href="../lessons/0002-project-pulse.html">02 Pulse</a>,
  <a href="../lessons/0004-project-ledger.html">04 Ledger</a>,
  <a href="../lessons/0005-project-beacon.html">05 Beacon</a> и
  <a href="../lessons/0008-project-sage.html">08 Sage</a>.</p>

  <div class="stat-grid">
    <div class="stat"><span class="num">6</span><span class="desc">блоков: SQL → Go</span></div>
    <div class="stat"><span class="num">44</span><span class="desc">задания в практике</span></div>
    <div class="stat"><span class="num">18</span><span class="desc">вопросов в тесте</span></div>
    <div class="stat"><span class="num">18+</span><span class="desc">версия PostgreSQL</span></div>
  </div>

  <section class="progress-panel" id="pg-progress" data-pg-progress>
    <div class="progress-panel-head">
      <div><span class="kicker">Прогресс раздела</span><h2 data-pg-title>0 из 6 блоков</h2></div>
      <span class="progress-percent" data-pg-percent>0%</span>
    </div>
    <div class="progress-track"><div class="progress-fill" data-pg-fill></div></div>
    <p class="progress-next" data-pg-next>Начните с блока 1: SQL и пагинация.</p>
    <div class="progress-actions">
      <a class="button primary" data-pg-continue href="01-sql-basics.html">Начать</a>
      <a class="button ghost" href="test.html">Пройти тест</a>
      <button class="button ghost" type="button" data-pg-reset>Сбросить прогресс</button>
    </div>
    <p class="progress-hint">Отметки «блок пройден» хранятся в этом браузере. Экспорт не нужен: это дополнение к курсу.</p>
  </section>

  <h2 id="blocks">Шесть блоков</h2>
  <div class="pg-toolbar">
    <label class="pg-search-label">
      <span class="sr-only">Найти блок</span>
      <input class="qa-search" type="search" placeholder="Найти тему: keyset, outbox, EXPLAIN…" data-pg-search>
    </label>
    <div class="pg-filter" data-pg-filter>
      <button type="button" class="is-active" data-filter="all">Все</button>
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
  <p class="qa-empty" data-pg-empty>Ничего не найдено. Сбросьте фильтр или измените запрос.</p>

  <h2 id="how">Как устроен раздел</h2>
  <div class="guide-grid">
    {"".join(ref_cards)}
    <a class="guide-card" href="test.html">
      <span class="label">Проверка</span>
      <strong>Тест: 18 вопросов</strong>
      <span>Три вопроса на блок, объяснения и общий результат.</span>
    </a>
  </div>

  <h2 id="route">Маршрут: 6 недель по 4–6 часов</h2>
  <div class="timeline">
    <div class="step"><strong>Неделя 1 · SQL</strong> — CRUD, NULL, keyset-пагинация, JOIN, CTE и окна.</div>
    <div class="step"><strong>Неделя 2 · Схема</strong> — типы, ограничения, индексы и миграции без блокировок.</div>
    <div class="step"><strong>Неделя 3 · Транзакции</strong> — изоляция, FOR UPDATE, SKIP LOCKED, дедлоки.</div>
    <div class="step"><strong>Неделя 4 · Идемпотентность</strong> — ключи, ON CONFLICT, outbox и релей.</div>
    <div class="step"><strong>Неделя 5 · Производительность</strong> — индексы, EXPLAIN, MVCC, VACUUM и пул.</div>
    <div class="step"><strong>Неделя 6 · Go</strong> — pgxpool, sqlc, goose, SQLSTATE и testcontainers.</div>
  </div>

  <h2 id="start">Быстрый старт</h2>
  <p>Поднимите PostgreSQL 18 с учебной схемой из корня репозитория:</p>
  <pre><code class="language-bash">cd reference/research/postgresql
docker compose up -d
docker compose exec db psql -U course -d course</code></pre>
  <p>Если порт 5432 занят, задайте другой:</p>
  <pre><code class="language-bash">POSTGRES_PORT=55432 docker compose up -d
psql "postgres://course:course@localhost:55432/course?sslmode=disable"</code></pre>
  <p class="small">Файлы <a href="compose.yaml">compose.yaml</a> и
  <a href="init/01-schema.sql">init/01-schema.sql</a> скопированы в раздел для скачивания.
  <code>sslmode=disable</code> допустим только для локального контейнера.</p>

  <h2 id="projects">Связь с проектами курса</h2>
  <table>
    <thead><tr><th>Проект</th><th>Блоки</th><th>Что закрепляется</th></tr></thead>
    <tbody>
      <tr><td><a href="../lessons/0001-project-taskflow.html">01 TaskFlow</a></td><td>1, 2, 5, 6</td><td>CRUD, пагинация, миграции, индексы, pgx</td></tr>
      <tr><td><a href="../lessons/0002-project-pulse.html">02 Pulse</a></td><td>4</td><td>outbox, идемпотентные консьюмеры, Kafka</td></tr>
      <tr><td><a href="../lessons/0004-project-ledger.html">04 Ledger</a></td><td>3, 4</td><td>переводы, изоляция, FOR UPDATE, идемпотентность</td></tr>
      <tr><td><a href="../lessons/0005-project-beacon.html">05 Beacon</a></td><td>5</td><td>pg_stat_statements, планы, пул, latency</td></tr>
      <tr><td><a href="../lessons/0008-project-sage.html">08 Sage</a></td><td>5</td><td>GIN, JSONB; pgvector — отдельная тема</td></tr>
    </tbody>
  </table>

  <h2 id="limits">Границы</h2>
  <p>Раздел не покрывает репликацию, logical decoding, backup/PITR, настройку ОС и ядра,
  шардирование, pgvector, PL/pgSQL в глубину и администрирование кластера. Это следующий трек;
  здесь — то, что нужно Go-разработчику каждый день.</p>

  <div class="callout">
    <span class="callout-title">Канонический источник</span>
    <p>Markdown-файлы лежат в <code>reference/research/postgresql/</code>. HTML-страницы собираются
    командой <code>python3 scripts/build_postgresql.py</code>; если документация и текст расходятся,
    приоритет у официальной документации PostgreSQL.</p>
  </div>

  <nav class="lesson-nav" aria-label="Навигация по разделу">
    <a href="../lessons/0000-course-map.html">← Маршрут курса</a>
    <a class="next" href="01-sql-basics.html">Блок 1 · SQL →</a>
  </nav>
</main>

{footer("PostgreSQL для Go-бэкенда · отдельный раздел курса. Версия сверки: 09.12.2026.")}"""

    return page_shell(
        "PostgreSQL для Go-бэкенда",
        content,
        "index",
        description=(
            "Шесть блоков от SQL и схемы до транзакций, идемпотентности, EXPLAIN и pgx. "
            "Практика, шпаргалка и тест для Go-бэкенда."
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
      <h2>Блок {block["id"]} · {TOC_TITLES[block["id"]]}</h2>
      <p class="small">Тема: <a href="{block["slug"]}.html">{html.escape(block["summary"])}</a></p>
      {"".join(questions)}
    </section>"""
        )

    content = f"""<main>
  <p class="breadcrumbs"><a href="../lessons/0000-course-map.html">Курс</a><span>/</span><a href="index.html">PostgreSQL</a><span>/</span>Тест</p>
  <p class="kicker">PostgreSQL · 18 вопросов · 6 блоков</p>
  <h1>Тест по PostgreSQL</h1>
  <p class="lede">Три вопроса на каждый блок. Отвечайте без подсказок: это retrieval practice, а не экзамен.
  После ответа появится объяснение, в конце — общий результат.</p>

  <div class="callout tip">
    <span class="callout-title">Как пользоваться</span>
    <p>Сначала ответьте на все вопросы, затем разберите ошибки по ссылкам на блоки. 80% и выше —
    уверенная база; 60–79% — вернитесь к слабым темам; ниже 60% — перечитайте конспект и повторите
    тест через день.</p>
  </div>

  <div class="test-status" aria-live="polite">
    <div class="test-status-grid">
      <div class="test-stat"><span class="label">Отвечено</span><strong data-test-answered>0 / 18</strong></div>
      <div class="test-stat"><span class="label">Правильно</span><strong data-test-correct>0</strong></div>
      <div class="test-stat"><span class="label">Результат</span><strong data-test-percent>0%</strong></div>
      <span class="small" data-test-best>Лучший результат: —</span>
      <button class="button ghost" type="button" data-test-reset>Пройти заново</button>
    </div>
    <div class="progress-track"><div class="progress-fill" data-test-fill></div></div>
  </div>

  <nav class="jump-nav" aria-label="Перейти к блоку">
    {" ".join(f'<a href="#block-{b["id"]}">Блок {b["id"]} · {TOC_TITLES[b["id"]]}</a>' for b in BLOCKS)}
  </nav>

  <div data-test data-test-key="middle-go-pg-test-best-v1">
    {"".join(sections)}
  </div>

  <div class="test-result" data-test-result hidden></div>

  <nav class="lesson-nav" aria-label="Навигация по разделу">
    <a href="index.html">← Раздел PostgreSQL</a>
    <a class="next" href="cheatsheet.html">Шпаргалка →</a>
  </nav>
</main>

{footer("PostgreSQL для Go-бэкенда · тест из 18 вопросов. Версия сверки: 09.12.2026.")}"""

    return page_shell(
        "Тест по PostgreSQL",
        content,
        "test",
        '<script src="../assets/test.js" defer></script>',
        description=(
            "Три вопроса на каждый блок PostgreSQL. Ответы без подсказок, объяснения "
            "после ответа и общий результат."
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
