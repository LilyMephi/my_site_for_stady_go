#!/usr/bin/env python3
"""Build the Russian HTML pages for the projects from PROJECT.ru.md.

Usage:
    python3 scripts/build_theory_ru.py
    python3 scripts/build_theory_ru.py --check

Mirrors scripts/build_theory.py (task, steps, theory, plan pages for all
eight projects) and emits ``*.ru.html`` siblings.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

import markdown

import site_shell as shell

ROOT = Path(__file__).resolve().parents[1]
PROJECTS_DIR = ROOT / "projects"
META_RU = json.loads((ROOT / "projects_meta_ru.json").read_text(encoding="utf-8"))

MARKDOWN_EXTENSIONS = ["fenced_code", "tables", "nl2br"]

PROJECTS = {
    "01-taskflow": {
        "num": "01", "name": "TaskFlow",
        "lesson": "0001-project-taskflow.html",
        "code": "Go · SQL · YAML",
    },
    "02-pulse": {
        "num": "02", "name": "Pulse",
        "lesson": "0002-project-pulse.html",
        "code": "Go · SQL · Kafka",
    },
    "03-mesh": {
        "num": "03", "name": "Mesh",
        "lesson": "0003-project-mesh.html",
        "code": "Go · protobuf · YAML",
    },
    "04-ledger": {
        "num": "04", "name": "Ledger",
        "lesson": "0004-project-ledger.html",
        "code": "Go · SQL · ClickHouse",
    },
    "05-beacon": {
        "num": "05", "name": "Beacon",
        "lesson": "0005-project-beacon.html",
        "code": "Go · pprof · YAML",
    },
    "06-operator": {
        "num": "06", "name": "Operator",
        "lesson": "0006-project-operator.html",
        "code": "Go · YAML · HCL",
    },
    "07-gate": {
        "num": "07", "name": "Gate",
        "lesson": "0007-project-gate.html",
        "code": "Go · TLS · Linux",
    },
    "08-sage": {
        "num": "08", "name": "Sage",
        "lesson": "0008-project-sage.html",
        "code": "Go · SQL · RAG",
    },
}

NAMED_SECTIONS = {
    "Скелет приложения": "1",
    "Бизнес-логика, правила и контракты": "2",
    "Критерии приёмки": "4",
}

SLUG_RE = re.compile(r"[^\w]+", re.UNICODE)


def meta_for(project_dir: str) -> dict:
    data = dict(PROJECTS[project_dir])
    data.update(META_RU[project_dir])
    return data


def render_markdown(md: str) -> str:
    body = markdown.markdown(md, extensions=MARKDOWN_EXTENSIONS)

    def add_ids(match: re.Match) -> str:
        level, text = match.group(1), match.group(2)
        plain = re.sub(r"<[^>]+>", "", text)
        slug = SLUG_RE.sub("-", plain.strip().lower()).strip("-")
        return f'<h{level} id="{slug}">{text}</h{level}>'

    body = re.sub(r"<h([1-6])>(.*?)</h[1-6]>", add_ids, body, flags=re.S)
    return shell.deinline_widths(body)


def toc_from_body(body: str) -> str:
    links = []
    for heading_id, raw in re.findall(r'<h2 id="([^"]+)">(.*?)</h2>', body, re.S):
        label = re.sub(r"<[^>]+>", "", raw)
        label = html.unescape(label)
        label = re.sub(r"\s+", " ", label).strip()
        links.append(f'<a href="#{heading_id}">{html.escape(label)}</a>')
    if not links:
        raise SystemExit("No h2 headings found in rendered Russian theory")
    return "\n      ".join(links)


def buttonize_local_links(rendered: str) -> str:
    return re.sub(
        r'<a href="(?!https?://|mailto:|tel:|#)([^"]+)">',
        r'<a class="button ghost button-inline" href="\1">',
        rendered,
    )


def drop_first_h1(body: str) -> str:
    return re.sub(r"^\s*<h1[^>]*>.*?</h1>\s*", "", body, count=1, flags=re.S)


def split_project_md(md_path: Path) -> dict[str, tuple[str, str]]:
    text = md_path.read_text(encoding="utf-8")
    sections: dict[str, tuple[str, str]] = {}
    chunks = re.split(r"^## (.+)$", text, flags=re.M)
    for i in range(1, len(chunks), 2):
        name = chunks[i].strip()
        body = chunks[i + 1].strip() if i + 1 < len(chunks) else ""
        key = NAMED_SECTIONS.get(name)
        if key == "4":
            sections["4"] = (name, body)
            sections["5"] = (name, body)
        elif key:
            sections[key] = (name, body)
    return sections


def extract_theory(md_path: Path) -> str:
    text = md_path.read_text(encoding="utf-8")
    match = re.search(r"^## Скелет приложения\s*$(.*?)(?:^## |\Z)", text, re.S | re.M)
    section = match.group(1) if match else ""
    section = re.sub(r"^### ", "## ", section, flags=re.M)
    return section.strip()


def extract_dod_section(body: str) -> str:
    match = re.search(r"^### Definition of Done\s*$(.*)", body, re.M | re.S)
    if match:
        return match.group(1).strip()
    return body


def parse_milestones(plan_md: str) -> list[tuple[str, str, int]]:
    return [
        (m.group(1), m.group(2), int(m.group(3)))
        for m in re.finditer(
            r"^### (M\d+)\.\s*(.+?)\s*—\s*(\d+)\s*h\s*$", plan_md, re.M
        )
    ]


def count_plan_tasks(plan_md: str) -> tuple[int, int]:
    dod_match = re.search(r"^### Definition of Done\s*$(.*)", plan_md, re.M | re.S)
    if dod_match:
        milestone_part = plan_md[: dod_match.start()]
        dod_part = dod_match.group(1)
    else:
        milestone_part, dod_part = plan_md, ""
    milestone_tasks = len(re.findall(r"^- \[ \] ", milestone_part, re.M))
    verification = len(
        re.findall(r"^- \[ \] \*\*(?:Verification|Проверка):\*\*", milestone_part, re.M)
    )
    milestone_tasks -= verification
    dod_items = len(re.findall(r"^- \[ \] ", dod_part, re.M))
    return milestone_tasks, dod_items


def project_actions(
    meta: dict,
    current: str,
    primary: str | None = None,
    bottom: bool = False,
) -> str:
    items = [
        ("../../lessons/0000-course-map.html", "Главная"),
        ("theory.html", "Расширенная теория"),
        ("task.html", "Задание"),
        ("steps.html", "Пункты исполнения"),
        ("plan.html", "Полный план"),
        (f'../../lessons/{meta["lesson"]}', "Бриф урока"),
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
        elif label in {"Главная", "Расширенная теория", "Бриф урока"}:
            classes += " ghost"
        current_attr = ' aria-current="page"' if slug == current else ""
        links.append(f'<a class="{classes}"{current_attr} href="{slug}">{label}</a>')
    return '<div class="button-row">\n    ' + "\n    ".join(links) + "\n  </div>"


def project_chain(project_dir: str, meta: dict, current: str) -> tuple[tuple[str, str], tuple[str, str]]:
    keys = list(PROJECTS.keys())
    idx = keys.index(project_dir)
    lesson = f'../../lessons/{meta["lesson"]}'
    if current == "task.html":
        prev = (lesson, f'← Проект {meta["num"]} · Бриф урока')
        nxt = ("theory.html", "Расширенная теория →")
    elif current == "theory.html":
        prev = ("task.html", "← Описание задания")
        nxt = ("steps.html", "Пункты исполнения →")
    elif current == "steps.html":
        prev = ("theory.html", "← Расширенная теория")
        if idx < len(keys) - 1:
            next_meta = meta_for(keys[idx + 1])
            nxt = (
                f'../../lessons/{next_meta["lesson"]}',
                f'Проект {next_meta["num"]} · {next_meta["name"]} →',
            )
        else:
            nxt = ("../../lessons/0009-knowledge-check.html", "Проверка знаний →")
    else:
        prev = ("theory.html", "← Расширенная теория")
        nxt = ("steps.html", "Пункты исполнения →")
    return prev, nxt


def project_pager(project_dir: str, meta: dict, current: str, label: str) -> str:
    prev, nxt = project_chain(project_dir, meta, current)
    return f"""<nav class="lesson-nav" aria-label="Навигация: {html.escape(label, quote=True)}">
    <a class="button" rel="prev" href="{prev[0]}">{html.escape(prev[1])}</a>
    <a class="button next" rel="next" href="{nxt[0]}">{html.escape(nxt[1])}</a>
  </nav>"""


def page_shell(
    page_title: str,
    description: str,
    rel_path: str,
    main_html: str,
    scripts: str = "",
) -> str:
    meta_block = shell.head_meta(page_title, description, rel_path, 2, lang="ru")
    header = shell.header(
        2, active_group="course", lang="ru", current_path=rel_path
    )
    page = f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(page_title)}</title>
{meta_block}
<link rel="stylesheet" href="../../assets/course.css">
<link rel="stylesheet" href="../../assets/highlight.css">
</head>
<body>
{header}

{main_html}
{scripts}
</body>
</html>
"""
    return shell.localize_links(page, rel_path, "ru")


def build_plan_page(project_dir: str, meta: dict) -> tuple[Path, str]:
    md_path = PROJECTS_DIR / project_dir / "PROJECT.ru.md"
    md = md_path.read_text(encoding="utf-8")
    body = drop_first_h1(render_markdown(md))
    body = body.replace('href="../../MISSION.md"', 'href="../../reference/mission.html"')
    body = buttonize_local_links(body)
    toc = toc_from_body(body)
    section_count = len(re.findall(r'<h2 id="', body))

    page_title = f"{meta['name']} — проект {meta['num']}: план и теория | Middle Go"
    rel_path = f"projects/{project_dir}/plan.ru.html"
    main_html = f"""<main class="wide" id="main">
  <p class="breadcrumbs"><a class="button ghost button-inline" href="../../lessons/0000-course-map.html">Главная</a><span>/</span><a class="button ghost button-inline" href="../../lessons/{meta['lesson']}">Проект {meta['num']}</a><span>/</span>План и теория</p>
  <p class="kicker">Проект {meta['num']} · план и теория</p>
  <h1>{meta['name']}: план и теория</h1>
  <p class="lede">Полный PROJECT.ru.md: цель, теория, план M0–M6, Definition of Done, вопросы для интервью
  и источники. Кнопки переключают между брифом, заданием, расширенной теорией и пунктами исполнения.</p>
  {project_actions(meta, "plan.html", "steps.html")}

  <div class="meta-grid">
    <div class="meta"><span class="label">Разделы</span><span class="value">{section_count}</span></div>
    <div class="meta"><span class="label">Код</span><span class="value">{meta['code']}</span></div>
    <div class="meta"><span class="label">Уровень</span><span class="value">{meta['level']}</span></div>
    <div class="meta"><span class="label">Артефакт</span><span class="value">{meta['artifact']}</span></div>
  </div>

  <div class="theory-layout">
    <aside class="theory-toc" aria-label="Содержание плана">
      <span class="toc-title">На этой странице</span>
      {toc}
    </aside>

    <div class="theory-content">
{body}
    </div>
  </div>

  {project_pager(project_dir, meta, "plan.html", "план и теория")}
  {project_actions(meta, "plan.html", bottom=True)}
</main>

<footer class="site-footer">
  <p>Middle Go · проект {meta['num']}, план и теория. Канонический исходник: <code>PROJECT.ru.md</code>
  в репозитории.</p>
</footer>"""
    scripts = shell.highlight_scripts(body, 2) + """
<script src="../../assets/progress-data.ru.js" defer></script>
<script src="../../assets/progress.js" defer></script>"""
    out = PROJECTS_DIR / project_dir / "plan.ru.html"
    return out, page_shell(page_title, meta["lede"], rel_path, main_html, scripts)


def build_task_page(project_dir: str, meta: dict) -> tuple[Path, str]:
    md_path = PROJECTS_DIR / project_dir / "PROJECT.ru.md"
    sections = split_project_md(md_path)
    plan_md = sections["4"][1]
    milestones = parse_milestones(plan_md)
    tasks, dod_items = count_plan_tasks(plan_md)
    hours = sum(duration for _, _, duration in milestones)

    goal = render_markdown(sections["1"][1])
    skills = render_markdown(sections["2"][1])
    dod_body = sections["5"][1] if "5" in sections else sections["4"][1]
    dod = render_markdown(extract_dod_section(dod_body))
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
    label_map = {"Goal": "Цель", "Stack": "Стек", "Topics": "Темы", "Artifact": "Артефакт"}
    fact_cards = "\n    ".join(
        f'<div class="meta"><span class="label">{label_map[label]}</span>'
        f'<span class="value">{meta["facts"].get(label, "")}</span></div>'
        for label in ["Goal", "Stack", "Topics", "Artifact"]
    )
    toc = "\n      ".join(
        [
            '<a href="#goal">Описание проекта</a>',
            '<a href="#skills">Чему вы научитесь</a>',
            '<a href="#ideas">Ключевые идеи</a>',
            '<a href="#deliverables">Что сдать</a>',
            '<a href="#criteria">Критерии приёмки</a>',
        ]
    )

    page_title = f"{meta['name']} — проект {meta['num']}: задание | Middle Go"
    page_lede = (
        f"Описание и задание проекта {meta['num']}: что построить, какие навыки закрепить, "
        "из чего состоит работа и по каким критериям она принимается. Пошаговые задачи — "
        "на странице «Пункты исполнения»."
    )
    rel_path = f"projects/{project_dir}/task.ru.html"
    main_html = f"""<main class="wide" id="main">
  <p class="breadcrumbs"><a class="button ghost button-inline" href="../../lessons/0000-course-map.html">Главная</a><span>/</span><a class="button ghost button-inline" href="../../lessons/{meta['lesson']}">Проект {meta['num']}</a><span>/</span>Задание</p>
  <p class="kicker">Проект {meta['num']} · задание</p>
  <h1>{meta['name']}: задание</h1>
  <p class="lede">{page_lede}</p>
  {project_actions(meta, "task.html", "theory.html")}

  <div class="meta-grid">
    {fact_cards}
  </div>

  <div class="theory-layout">
    <aside class="theory-toc" aria-label="Содержание задания">
      <span class="toc-title">На этой странице</span>
      {toc}
    </aside>

    <div class="theory-content">
      <h2 id="goal">Описание проекта</h2>
{goal}

      <h2 id="skills">Чему вы научитесь</h2>
{skills}

      <h2 id="ideas">Ключевые идеи</h2>
      <p>Пять-шесть идей, на которых держится проект. Полное объяснение с кодом и компромиссами — в теории.</p>
      <ul class="checklist">
        {ideas}
      </ul>
      <div class="button-row">
        <a class="button primary" href="theory.html">Читать расширенную теорию</a>
        <a class="button ghost" href="steps.html">Пункты исполнения</a>
      </div>

      <h2 id="deliverables">Что сдать</h2>
      <p>Работа разбита на {len(milestones)} вех и {tasks} задач — примерно {hours} часов.
      Definition of Done добавляет {dod_items} критериев приёмки. У каждой вехи свой результат
      и критерий приёмки:</p>
      <div class="button-list">
      {deliverables}
      </div>

      <h2 id="criteria">Критерии приёмки</h2>
      <p>Проект принимается, когда выполнены все пункты Definition of Done:</p>
{dod}
    </div>
  </div>

  {project_pager(project_dir, meta, "task.html", "задание")}
  {project_actions(meta, "task.html", bottom=True)}
</main>

<footer class="site-footer">
  <p>Middle Go · проект {meta['num']}, задание. Канонический исходник: <code>PROJECT.ru.md</code>.</p>
</footer>"""
    scripts = shell.highlight_scripts(goal + skills + dod, 2)
    out = PROJECTS_DIR / project_dir / "task.ru.html"
    return out, page_shell(page_title, page_lede, rel_path, main_html, scripts)


def build_steps_page(project_dir: str, meta: dict) -> tuple[Path, str]:
    md_path = PROJECTS_DIR / project_dir / "PROJECT.ru.md"
    sections = split_project_md(md_path)
    plan_md = sections["4"][1]
    milestones = parse_milestones(plan_md)
    tasks, dod_items = count_plan_tasks(plan_md)
    hours = sum(duration for _, _, duration in milestones)

    plan_web = re.sub(r"^### ", "## ", plan_md, flags=re.M)
    body = render_markdown(plan_web)
    body = re.sub(r"<li>\[ \] ", '<li><input type="checkbox" disabled="" />', body)
    body = re.sub(
        r'<li><input type="checkbox" disabled="" /><strong>(?:Verification|Проверка):</strong>(.*?)</li>',
        r'<p class="acceptance"><strong>Приёмка:</strong>\1</p>',
        body,
        flags=re.S,
    )
    body = re.sub(
        r'<h2 id="[^"]*">(M\d+)\.',
        lambda match: f'<h2 id="{match.group(1).lower()}">{match.group(1)}.',
        body,
    )
    body = body.replace(
        "<p><strong>Приёмка:</strong>",
        '<p class="acceptance"><strong>Приёмка:</strong>',
    )
    body += """
      <h2 id="after">После последней вехи</h2>
      <p>Когда все шаги закрыты, проверьте критерии приёмки, проведите самопроверку и представьте
      проект на мок-интервью.</p>
      <div class="button-row">
        <a class="button primary" href="task.html#criteria">Критерии приёмки</a>
        <a class="button" href="plan.html#критерии-приёмки">Definition of Done</a>
        <a class="button ghost" href="theory.html">Расширенная теория</a>
      </div>"""
    body = buttonize_local_links(body)
    toc = toc_from_body(body)

    page_title = f"{meta['name']} — проект {meta['num']}: пункты исполнения | Middle Go"
    page_lede = (
        f"Пошаговый чек-лист проекта {meta['num']}: {len(milestones)} вех, {tasks} задач, "
        f"критерий приёмки после каждой вехи и {dod_items} пунктов Definition of Done. "
        "Отмечайте прогресс — он сохраняется в браузере."
    )
    rel_path = f"projects/{project_dir}/steps.ru.html"
    main_html = f"""<main class="wide" id="main">
  <p class="breadcrumbs"><a class="button ghost button-inline" href="../../lessons/0000-course-map.html">Главная</a><span>/</span><a class="button ghost button-inline" href="../../lessons/{meta['lesson']}">Проект {meta['num']}</a><span>/</span>Пункты исполнения</p>
  <p class="kicker">Проект {meta['num']} · пункты исполнения</p>
  <h1>{meta['name']}: пункты исполнения</h1>
  <p class="lede">{page_lede}</p>
  {project_actions(meta, "steps.html")}

  <div class="meta-grid">
    <div class="meta"><span class="label">Вехи</span><span class="value">{len(milestones)}</span></div>
    <div class="meta"><span class="label">Задачи</span><span class="value">{tasks}</span></div>
    <div class="meta"><span class="label">Оценка</span><span class="value">{hours} ч</span></div>
    <div class="meta"><span class="label">Стек</span><span class="value">{meta['code']}</span></div>
  </div>

  <div class="theory-layout">
    <aside class="theory-toc" aria-label="Содержание плана">
      <span class="toc-title">На этой странице</span>
      {toc}
    </aside>

    <div class="theory-content">
{body}
    </div>
  </div>

  {project_pager(project_dir, meta, "steps.html", "пункты исполнения")}
  {project_actions(meta, "steps.html", bottom=True)}
</main>

<footer class="site-footer">
  <p>Middle Go · проект {meta['num']}, пункты исполнения. Канонический исходник: <code>PROJECT.ru.md</code> §4–§5.</p>
</footer>"""
    scripts = shell.highlight_scripts(body, 2) + """
<script src="../../assets/progress-data.ru.js" defer></script>
<script src="../../assets/progress.js" defer></script>"""
    out = PROJECTS_DIR / project_dir / "steps.ru.html"
    return out, page_shell(page_title, page_lede, rel_path, main_html, scripts)


def build_theory_page(project_dir: str, meta: dict) -> tuple[Path, str]:
    md_path = PROJECTS_DIR / project_dir / "PROJECT.ru.md"
    theory_md = extract_theory(md_path)
    body = buttonize_local_links(render_markdown(theory_md))
    toc = toc_from_body(body)
    section_count = len(re.findall(r'<h2 id="', body))

    summary_items = "".join(f"<li>{item}</li>" for item in meta["summary"])
    meta_grid = f"""
  <div class="meta-grid">
    <div class="meta"><span class="label">Разделы</span><span class="value">{section_count}</span></div>
    <div class="meta"><span class="label">Код</span><span class="value">{meta['code']}</span></div>
    <div class="meta"><span class="label">Уровень</span><span class="value">{meta['level']}</span></div>
    <div class="meta"><span class="label">Артефакт</span><span class="value">{meta['artifact']}</span></div>
  </div>"""

    page_title = f"{meta['name']} — проект {meta['num']}: теория | Middle Go"
    rel_path = f"projects/{project_dir}/theory.ru.html"
    main_html = f"""<main class="wide" id="main">
  <p class="breadcrumbs"><a class="button ghost button-inline" href="../../lessons/0000-course-map.html">Главная</a><span>/</span><a class="button ghost button-inline" href="../../lessons/{meta['lesson']}">Проект {meta['num']}</a><span>/</span>Теория</p>
  <p class="kicker">{meta['kicker']}</p>
  <h1>{meta['title']}</h1>
  <p class="lede">{meta['lede']}</p>
  {project_actions(meta, "theory.html", "steps.html")}
{meta_grid}

  <div class="theory-layout">
    <aside class="theory-toc" aria-label="Содержание теории">
      <span class="toc-title">На этой странице</span>
      {toc}
      <a href="#summary">Итог</a>
      <a href="#next">Что дальше</a>
    </aside>

    <div class="theory-content">
{body}

      <section id="summary">
        <h2>Итог в шести строках</h2>
        <div class="callout tip">
          <span class="callout-title">Запомнить</span>
          <ol class="summary-list">
            {summary_items}
          </ol>
        </div>
      </section>

      <section id="next">
        <h2>Что дальше</h2>
        <p>Вы прочитали расширенную теорию — переходите к пунктам исполнения. Не пытайтесь запомнить всё:
        возвращайтесь к нужному разделу, когда веха требует этого решения.</p>
        <div class="button-row">
          <a class="button primary" href="steps.html">Пункты исполнения →</a>
          <a class="button" href="task.html">Описание задания</a>
          <a class="button" href="plan.html#критерии-приёмки">План и вехи</a>
          <a class="button ghost" href="../../lessons/{meta['lesson']}">Бриф урока</a>
          <a class="button ghost" href="../../lessons/0009-knowledge-check.html">Проверка знаний (24 вопроса)</a>
          <a class="button ghost" href="../../lessons/0010-qa.html">Q&amp;A</a>
          <a class="button ghost" href="../../reference/go-cheatsheet.html">Go-шпаргалка</a>
          <a class="button ghost" href="../../reference/glossary.html">Словарь терминов</a>
        </div>
        <div class="callout">
          <span class="callout-title">Спросить преподавателя</span>
          <p>Не поняли раздел или хотите разобрать свой код? Вернитесь в чат и задайте вопрос — разберём
          ваш пример, а не абстрактный.</p>
        </div>
      </section>
    </div>
  </div>

  {project_pager(project_dir, meta, "theory.html", "расширенная теория")}
  {project_actions(meta, "theory.html", bottom=True)}
</main>

<footer class="site-footer">
  <p>Middle Go · проект {meta['num']}, теория. Канонический исходник: <code>PROJECT.ru.md</code> в репозитории.</p>
</footer>"""
    scripts = shell.highlight_scripts(body, 2) + """
<script src="../../assets/progress-data.ru.js" defer></script>
<script src="../../assets/progress.js" defer></script>"""
    out = PROJECTS_DIR / project_dir / "theory.ru.html"
    return out, page_shell(page_title, meta["lede"], rel_path, main_html, scripts)


BUILDERS = [build_theory_page, build_plan_page, build_task_page, build_steps_page]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="fail if Russian pages are stale")
    args = parser.parse_args()

    ok = True
    for project_dir in PROJECTS:
        meta = meta_for(project_dir)
        for builder in BUILDERS:
            out_path, content = builder(project_dir, meta)
            if args.check:
                current = out_path.read_text(encoding="utf-8") if out_path.exists() else ""
                if current != content:
                    print(f"STALE: {out_path.relative_to(ROOT)}", file=sys.stderr)
                    ok = False
                else:
                    print(f"OK: {out_path.relative_to(ROOT)}")
            else:
                out_path.write_text(content, encoding="utf-8")
                print(f"wrote {out_path.relative_to(ROOT)} ({len(content.splitlines())} lines)")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
