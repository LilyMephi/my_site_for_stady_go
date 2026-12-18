#!/usr/bin/env python3
"""Build the bilingual TaskFlow technical specification pages.

Sources:
    projects/01-taskflow/TZ.md     -> projects/01-taskflow/tz.ru.html  (ru)
    projects/01-taskflow/TZ.en.md  -> projects/01-taskflow/tz.html     (en)

Usage:
    python3 scripts/build_tz.py
    python3 scripts/build_tz.py --check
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
PROJECT_DIR = ROOT / "projects" / "01-taskflow"
DEPTH = 2

H1_RE = re.compile(r"^<h1[^>]*>.*?</h1>\s*", re.S)
WIDTH_RE = re.compile(r'<col style="width:\s*(\d+)%" ?/?>')
HEADING_RE = re.compile(
    r'<h([23])\b[^>]*\bid="([^"]+)"[^>]*>(.*?)</h\1>',
    re.S,
)
TAG_RE = re.compile(r"<[^>]+>")


def render_markdown(source: Path) -> str:
    try:
        result = subprocess.run(
            ["pandoc", "--from=markdown", "--to=html5"],
            input=source.read_text(encoding="utf-8"),
            text=True,
            capture_output=True,
            check=True,
        )
    except FileNotFoundError:
        raise SystemExit("pandoc is required: install pandoc and re-run")
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f"pandoc failed for {source}:\n{exc.stderr}")
    body = H1_RE.sub("", result.stdout, count=1).strip()
    return WIDTH_RE.sub(
        lambda match: f'<col class="col-{match.group(1)}" />', body
    )


def table_of_contents(body: str) -> str:
    lines = []
    for match in HEADING_RE.finditer(body):
        level, anchor, inner = match.groups()
        text = html.unescape(TAG_RE.sub("", inner))
        text = " ".join(text.split())
        if level == "2":
            lines.append(f'      <a href="#{anchor}">{html.escape(text)}</a>')
        else:
            lines.append(
                f'      <a class="toc-sub" href="#{anchor}">{html.escape(text)}</a>'
            )
    return "\n".join(lines)


def build_page(lang: str, body: str) -> str:
    toc = table_of_contents(body)
    if lang == "ru":
        title_tag = "TaskFlow — уточнённое техническое задание | Middle Go"
        lede = (
            "Уточнённое техническое задание TaskFlow: HTTP-сервер на Go, PostgreSQL и миграции, "
            "JWT-аутентификация, middleware, сайт и JSON API задач, идемпотентность, "
            "конфигурация, Docker Compose и CI."
        )
        page = "tz.ru.html"
        rel_path = f"projects/01-taskflow/{page}"
        breadcrumbs = (
            '<a href="../../lessons/0000-course-map.html">Курс</a><span>/</span>'
            '<a href="../../lessons/0001-project-taskflow.html">Проект 01</a>'
            "<span>/</span>Техническое задание"
        )
        kicker = "Проект 01 · техническое задание"
        h1 = "TaskFlow: уточнённое техническое задание"
        buttons = """    <a class="button primary" href="task.html">Описание задания</a>
    <a class="button ghost" href="steps.html">Пункты исполнения</a>
    <a class="button ghost" href="theory.html">Теория</a>
    <a class="button ghost" href="plan.html">Полный PROJECT.md</a>
    <a class="button ghost" href="../../lessons/0001-project-taskflow.html">Бриф урока</a>"""
        meta_grid = """    <div class="meta"><span class="label">Пунктов ТЗ</span><span class="value">8</span></div>
    <div class="meta"><span class="label">Сценариев</span><span class="value">15</span></div>
    <div class="meta"><span class="label">Стек</span><span class="value">Go · PostgreSQL · HTML</span></div>
    <div class="meta"><span class="label">Артефакт</span><span class="value">Сайт + JSON API</span></div>"""
        toc_label = "Содержание технического задания"
        toc_title = "На этой странице"
        aside_actions = """      <a class="button primary" href="task.html">Задание</a>
      <a class="button" href="steps.html">Пункты исполнения</a>
      <a class="button" href="theory.html">Теория</a>
      <a class="button" href="plan.html">PROJECT.md</a>
      <a class="button ghost" href="../../lessons/0001-project-taskflow.html">Бриф урока</a>"""
        pager = """    <a href="task.html">← Описание задания</a>
    <a class="next" href="steps.html">Пункты исполнения →</a>"""
        pager_label = "Документы проекта"
        footer = (
            "  <p>Middle Go · проект 01, техническое задание. Канонический исходник: "
            '<code>TZ.md</code>; описание задания: <a href="task.html">task.html</a>.</p>'
        )
    else:
        title_tag = "TaskFlow — refined technical specification | Middle Go"
        lede = (
            "TaskFlow refined technical specification: Go HTTP server, PostgreSQL and migrations, "
            "JWT authentication, middleware, site and task JSON API, idempotency, configuration, "
            "Docker Compose, and CI."
        )
        page = "tz.html"
        rel_path = f"projects/01-taskflow/{page}"
        breadcrumbs = (
            '<a href="../../lessons/0000-course-map.html">Course</a><span>/</span>'
            '<a href="../../lessons/0001-project-taskflow.html">Project 01</a>'
            "<span>/</span>Technical specification"
        )
        kicker = "Project 01 · technical specification"
        h1 = "TaskFlow: refined technical specification"
        buttons = """    <a class="button primary" href="task.html">Assignment</a>
    <a class="button ghost" href="steps.html">Execution steps</a>
    <a class="button ghost" href="theory.html">Theory</a>
    <a class="button ghost" href="plan.html">Full PROJECT.md</a>
    <a class="button ghost" href="../../lessons/0001-project-taskflow.html">Lesson brief</a>"""
        meta_grid = """    <div class="meta"><span class="label">Spec items</span><span class="value">8</span></div>
    <div class="meta"><span class="label">Scenarios</span><span class="value">15</span></div>
    <div class="meta"><span class="label">Stack</span><span class="value">Go · PostgreSQL · HTML</span></div>
    <div class="meta"><span class="label">Artifact</span><span class="value">Site + JSON API</span></div>"""
        toc_label = "Technical specification contents"
        toc_title = "On this page"
        aside_actions = """      <a class="button primary" href="task.html">Assignment</a>
      <a class="button" href="steps.html">Execution steps</a>
      <a class="button" href="theory.html">Theory</a>
      <a class="button" href="plan.html">PROJECT.md</a>
      <a class="button ghost" href="../../lessons/0001-project-taskflow.html">Lesson brief</a>"""
        pager = """    <a href="task.html">← Assignment</a>
    <a class="next" href="steps.html">Execution steps →</a>"""
        pager_label = "Project documents"
        footer = (
            "  <p>Middle Go · project 01, technical specification. Canonical source: "
            '<code>TZ.en.md</code>; assignment: <a href="task.html">task.html</a>.</p>'
        )

    meta = shell.head_meta(title_tag, lede, rel_path, DEPTH, lang=lang)
    header = shell.header(
        DEPTH,
        "project-01",
        "course",
        lang=lang,
        current_path=rel_path,
    )
    page_html = f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title_tag)}</title>
{meta}
<link rel="stylesheet" href="../../assets/course.css">
<link rel="stylesheet" href="../../assets/highlight.css">
</head>
<body>
{header}

<main class="wide" id="main">
  <p class="breadcrumbs">{breadcrumbs}</p>
  <p class="kicker">{kicker}</p>
  <h1>{h1}</h1>
  <p class="lede">{html.escape(lede)}</p>
  <div class="button-row">
{buttons}
  </div>

  <div class="meta-grid">
{meta_grid}
  </div>

  <div class="theory-layout">
    <aside class="theory-toc" aria-label="{toc_label}">
      <span class="toc-title">{toc_title}</span>
{toc}
      <div class="aside-actions">
{aside_actions}
      </div>
    </aside>

    <div class="theory-content">
{body}
    </div>
  </div>

  <nav class="lesson-nav" aria-label="{pager_label}">
{pager}
  </nav>
</main>

<footer class="site-footer">
{footer}
</footer>

</body>
</html>
"""
    return shell.localize_links(page_html, rel_path, lang)


PAGES = [
    ("ru", PROJECT_DIR / "TZ.md", PROJECT_DIR / "tz.ru.html"),
    ("en", PROJECT_DIR / "TZ.en.md", PROJECT_DIR / "tz.html"),
]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--check", action="store_true", help="fail if generated pages are stale"
    )
    args = parser.parse_args()

    ok = True
    for lang, source, target in PAGES:
        expected = build_page(lang, render_markdown(source))
        if args.check:
            current = target.read_text(encoding="utf-8") if target.exists() else ""
            if current != expected:
                print(f"STALE: {target.relative_to(ROOT)}", file=sys.stderr)
                ok = False
            else:
                print(f"OK: {target.relative_to(ROOT)}")
        else:
            target.write_text(expected, encoding="utf-8")
            print(f"built {target.relative_to(ROOT)}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
