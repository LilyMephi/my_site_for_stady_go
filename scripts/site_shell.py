#!/usr/bin/env python3
"""Shared page shell: header, navigation, meta tags and small UI helpers.

The HTML pages are generated from several scripts plus a handful of
hand-written lessons. Keeping the header here means the dropdown navigation
is defined once, not copied into every page.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

SITE_URL = "https://lilymephi.github.io/my_site_for_stady_go"
ROOT = Path(__file__).resolve().parents[1]

PROJECTS = [
    ("01", "TaskFlow", "01-taskflow"),
    ("02", "Pulse", "02-pulse"),
    ("03", "Mesh", "03-mesh"),
    ("04", "Ledger", "04-ledger"),
    ("05", "Beacon", "05-beacon"),
    ("06", "Operator", "06-operator"),
    ("07", "Gate", "07-gate"),
    ("08", "Sage", "08-sage"),
]

COURSE_LINKS = [
    ("route", "Route", "lessons/0000-course-map.html"),
]
COURSE_LINKS += [
    (f"project-{num}", f"{num} {name}", f"lessons/000{int(num)}-project-{project_dir[3:]}.html")
    for num, name, project_dir in PROJECTS
]
COURSE_LINKS += [
    ("tests", "Tests", "lessons/0009-knowledge-check.html"),
    ("qa", "Q&amp;A", "lessons/0010-qa.html"),
]

PG_LINKS = [
    ("postgresql", "Overview", "postgresql/index.html"),
    ("pg-01", "Block 01 · SQL", "postgresql/01-sql-basics.html"),
    ("pg-02", "Block 02 · Schema", "postgresql/02-schema-design.html"),
    ("pg-03", "Block 03 · Transactions", "postgresql/03-transactions-concurrency.html"),
    ("pg-04", "Block 04 · Idempotency", "postgresql/04-idempotency-outbox.html"),
    ("pg-05", "Block 05 · Performance", "postgresql/05-performance-mvcc.html"),
    ("pg-06", "Block 06 · Go", "postgresql/06-go-ecosystem.html"),
    ("pg-practice", "Practice", "postgresql/practice.html"),
    ("pg-cheatsheet", "Cheatsheet", "postgresql/cheatsheet.html"),
    ("pg-resources", "Resources", "postgresql/resources.html"),
    ("pg-test", "Test · 18 questions", "postgresql/test.html"),
]

REFERENCE_LINKS = [
    ("stack", "Stack", "reference/stack-map.html"),
    ("glossary", "Glossary", "reference/glossary.html"),
    ("cheatsheet", "Go cheatsheet", "reference/go-cheatsheet.html"),
    ("guide", "Guide", "reference/site-guide.html"),
    ("market", "Market analysis", "reference/market.html"),
    ("mission", "Mission", "reference/mission.html"),
]

NAV_GROUPS = [
    {"key": "course", "label": "Course", "wide": True, "links": COURSE_LINKS},
    {"key": "postgresql", "label": "PostgreSQL", "wide": True, "links": PG_LINKS},
    {"key": "reference", "label": "Reference", "wide": False, "links": REFERENCE_LINKS},
]

RU_LABELS = {
    "route": "Маршрут",
    "tests": "Тесты",
    "qa": "Q&amp;A",
    "postgresql": "Обзор",
    "pg-practice": "Практика",
    "pg-cheatsheet": "Шпаргалка",
    "pg-resources": "Ресурсы",
    "pg-test": "Тест · 18 вопросов",
    "stack": "Стек",
    "glossary": "Словарь",
    "cheatsheet": "Go-шпаргалка",
    "guide": "Гид",
    "market": "Анализ рынка",
    "mission": "Миссия",
    "pg-01": "Блок 01 · SQL",
    "pg-02": "Блок 02 · Схема",
    "pg-03": "Блок 03 · Транзакции",
    "pg-04": "Блок 04 · Идемпотентность",
    "pg-05": "Блок 05 · Производительность",
    "pg-06": "Блок 06 · Go",
}
RU_GROUP_LABELS = {"course": "Курс", "postgresql": "PostgreSQL", "reference": "Справочники"}


def ru_variant(path: str) -> str:
    """Return the Russian sibling path for a site page."""
    if path.endswith(".ru.html"):
        return path
    if path.endswith(".html"):
        return path[:-5] + ".ru.html"
    if path.endswith(".md"):
        return path[:-3] + ".ru.md"
    return path


def en_variant(path: str) -> str:
    """Return the English sibling path for a site page."""
    if path.endswith(".ru.html"):
        return path[:-8] + ".html"
    if path.endswith(".ru.md"):
        return path[:-6] + ".md"
    return path


def localize_href(href: str, rel_path: str, lang: str) -> str:
    """Point an internal .html/.md link at the sibling language version."""
    if lang != "ru":
        return href
    if not href or href.startswith(("#", "/", "http://", "https://", "mailto:", "tel:", "data:", "javascript:")):
        return href
    target, sep, suffix = href.partition("#")
    query = ""
    if "?" in target:
        target, query = target.split("?", 1)
        query = "?" + query
    if not target.endswith((".html", ".md")):
        return href
    candidate = target if target.endswith((".ru.html", ".ru.md")) else ru_variant(target)
    if target.endswith((".html", ".ru.html")):
        ru_anchor = {
            "plan.ru.html": {
                "acceptance-criteria": "критерии-приёмки",
            }
        }
        if sep:
            page_name = candidate.rsplit("/", 1)[-1]
            suffix = ru_anchor.get(page_name, {}).get(suffix, suffix)
        return candidate + query + sep + suffix
    if target.endswith(".ru.md"):
        return href
    base = Path(rel_path).parent
    resolved = (ROOT / base / candidate).resolve()
    if not resolved.exists():
        return href
    return candidate + query + sep + suffix


LINK_TAG_RE = re.compile(r"<a\b[^>]*>", re.I)


def localize_links(html_text: str, rel_path: str, lang: str) -> str:
    """Rewrite internal links on a Russian page to its Russian sibling pages."""
    if lang != "ru":
        return html_text

    def repl_tag(match: re.Match[str]) -> str:
        tag = match.group(0)
        if "data-lang-switch" in tag:
            return tag

        def repl_attr(attr: re.Match[str]) -> str:
            prefix, href, quote = attr.groups()
            return f'{prefix}{localize_href(href, rel_path, lang)}{quote}'

        return re.sub(
            r'(\bhref=)(["\'])([^"\']+)\2',
            lambda m: f'{m.group(1)}{m.group(2)}{localize_href(m.group(3), rel_path, lang)}{m.group(2)}',
            tag,
        )

    return LINK_TAG_RE.sub(repl_tag, html_text)

TAG_RE = re.compile(r"<[^>]+>")
SPACE_RE = re.compile(r"\s+")


def strip_tags(value: str) -> str:
    """Turn a small HTML fragment into plain text."""
    return SPACE_RE.sub(" ", html.unescape(TAG_RE.sub(" ", value))).strip()


def describe(value: str, limit: int = 160) -> str:
    """Build a meta description from the page lede, without inventing text."""
    text = strip_tags(value)
    if len(text) <= limit:
        return text
    cut = text[: limit + 1].rsplit(" ", 1)[0].rstrip(" ,;:—-")
    return cut + "…"


def _href(depth: int, path: str) -> str:
    return "../" * depth + path


PACKS = {
    "yaml": "yaml",
    "json": "json",
    "dockerfile": "dockerfile",
    "proto": "protobuf",
    "protobuf": "protobuf",
    "ini": "ini",
    "hcl": "ini",
    "toml": "ini",
}


WIDTH_RE = re.compile(r'<col style="width:\s*(\d+)%" ?/?>')


def deinline_widths(rendered: str) -> str:
    """Replace pandoc's inline table-column widths with stable CSS classes."""
    return WIDTH_RE.sub(lambda match: f'<col class="col-{match.group(1)}" />', rendered)


def highlight_scripts(rendered: str, depth: int) -> str:
    """Load highlight.js and only the language packs used on the page."""
    root = "../" * depth
    used = set(re.findall(r'class="language-([A-Za-z0-9_-]+)', rendered))
    packs = sorted({PACKS[lang] for lang in used if lang in PACKS})
    if not used:
        return ""
    lines = [f'<script src="{root}assets/highlight.min.js" defer></script>']
    for pack in packs:
        lines.append(
            f'<script src="{root}assets/highlight-languages/{pack}.min.js" defer></script>'
        )
    lines.append(f'<script src="{root}assets/code.js" defer></script>')
    return "\n".join(lines)


def head_meta(
    title: str,
    description: str,
    rel_path: str,
    depth: int,
    lang: str = "en",
) -> str:
    """SEO/Open Graph block plus the deferred search script.

    ``rel_path`` is relative to the repository root, for example
    ``lessons/0001-project-taskflow.html`` (or its ``.ru.html`` sibling).
    """
    clean_title = strip_tags(title)
    if rel_path in {"", "index.html", "index.ru.html"}:
        canonical = f"{SITE_URL}/"
    else:
        canonical = f"{SITE_URL}/{rel_path.lstrip('/')}"

    en_rel = en_variant(rel_path)
    ru_rel = ru_variant(rel_path)
    en_url = f"{SITE_URL}/{en_rel.lstrip('/')}"
    ru_url = f"{SITE_URL}/{ru_rel.lstrip('/')}"
    desc = describe(description)
    root = "../" * depth
    locale = "ru_RU" if lang == "ru" else "en_US"
    alt_locale = "en_US" if lang == "ru" else "ru_RU"
    lines = [
        "<!-- site-meta -->",
        f'<meta name="description" content="{html.escape(desc, quote=True)}">',
        f'<link rel="canonical" href="{html.escape(canonical, quote=True)}">',
        f'<link rel="alternate" hreflang="ru" href="{html.escape(ru_url, quote=True)}">',
        f'<link rel="alternate" hreflang="en" href="{html.escape(en_url, quote=True)}">',
        f'<link rel="alternate" hreflang="x-default" href="{html.escape(en_url, quote=True)}">',
        '<meta name="color-scheme" content="light dark">',
        '<meta name="theme-color" content="#f6eedb" media="(prefers-color-scheme: light)">',
        '<meta name="theme-color" content="#12110f" media="(prefers-color-scheme: dark)">',
        '<meta property="og:type" content="article">',
        '<meta property="og:site_name" content="Middle Go">',
        f'<meta property="og:title" content="{html.escape(clean_title, quote=True)}">',
        f'<meta property="og:description" content="{html.escape(desc, quote=True)}">',
        f'<meta property="og:url" content="{html.escape(canonical, quote=True)}">',
        f'<meta property="og:locale" content="{locale}">',
        f'<meta property="og:locale:alternate" content="{alt_locale}">',
        '<meta name="twitter:card" content="summary">',
        f'<script src="{root}assets/nav.js" defer></script>',
        f'<script src="{root}assets/search.js" defer data-root="{root}"></script>',
        "<!-- /site-meta -->",
    ]
    return "\n".join(lines)


def header(
    depth: int,
    active_section: str | None = None,
    active_group: str | None = None,
    lang: str = "en",
    current_path: str | None = None,
) -> str:
    """Skip link plus grouped dropdown navigation in the header."""
    root = "../" * depth
    ru = lang == "ru"

    def label(key: str, default: str) -> str:
        return RU_LABELS.get(key, default) if ru else default

    def path_for(path: str) -> str:
        return ru_variant(path) if ru else path

    def group_markup(group: dict) -> str:
        keys = {item[0] for item in group["links"]}
        is_active = active_group == group["key"] or active_section in keys
        trigger_class = "nav-btn nav-trigger" + (" is-active" if is_active else "")
        wide = " is-wide" if group["wide"] else ""
        group_label = RU_GROUP_LABELS.get(group["key"], group["label"]) if ru else group["label"]

        items = []
        for key, link_label, path in group["links"]:
            current = key == active_section
            classes = "nav-btn nav-btn-sm" + (" is-active" if current else "")
            attr = ' aria-current="page"' if current else ""
            text = label(key, link_label)
            items.append(
                f'<a class="{classes}"{attr} href="{root}{path_for(path)}">{text}</a>'
            )

        return f"""      <details class="nav-menu">
        <summary class="{trigger_class}">{group_label} <span class="nav-chev" aria-hidden="true">▾</span></summary>
        <div class="nav-dropdown{wide}">
          {" ".join(items)}
        </div>
      </details>"""

    if current_path:
        if ru:
            switch_href = root + en_variant(current_path)
            switch_text = "EN"
            switch_attrs = ' lang="en" hreflang="en" aria-label="English version"'
        else:
            switch_href = root + ru_variant(current_path)
            switch_text = "RU"
            switch_attrs = ' lang="ru" hreflang="ru" aria-label="Русская версия"'
        switch_link = (
            f'<a class="nav-btn nav-btn-sm lang-switch" href="{switch_href}"'
            f' data-lang-switch{switch_attrs}>{switch_text}</a>'
        )
    else:
        switch_link = ""

    skip = "К содержанию" if ru else "Skip to content"
    brand = "Middle Go · курс" if ru else "Middle Go · course"
    nav_aria = "Основная навигация" if ru else "Main navigation"
    search = "Поиск" if ru else "Search"
    return f"""<a class="skip-link" href="#main">{skip}</a>
<header class="site-header">
  <div class="inner header-main">
    <a class="brand" href="{root}{path_for('lessons/0000-course-map.html')}">{brand}</a>
    <nav class="site-nav" aria-label="{nav_aria}">
      <button class="nav-btn search-open" type="button" data-search-open hidden>{search} <kbd>Ctrl K</kbd></button>
      {switch_link}
{chr(10).join(group_markup(group) for group in NAV_GROUPS)}
    </nav>
  </div>
</header>"""


def theory_pager(depth: int, project_dir: str) -> str:
    """Previous/next theory links for theory pages."""
    root = "../" * depth
    keys = [item[2] for item in PROJECTS]
    idx = keys.index(project_dir)
    parts = []
    if idx > 0:
        num, name, prev_dir = PROJECTS[idx - 1]
        parts.append(
            f'<a class="nav-btn" rel="prev" href="{root}projects/{prev_dir}/theory.html">'
            f'← {num} {name}</a>'
        )
    else:
        parts.append('<span class="nav-btn is-disabled" aria-hidden="true">←</span>')
    if idx < len(PROJECTS) - 1:
        num, name, next_dir = PROJECTS[idx + 1]
        parts.append(
            f'<a class="nav-btn" rel="next" href="{root}projects/{next_dir}/theory.html">'
            f'{num} {name} →</a>'
        )
    else:
        parts.append('<span class="nav-btn is-disabled" aria-hidden="true">→</span>')
    return f"""<nav class="theory-pager" aria-label="Theory navigation">
    {" ".join(parts)}
  </nav>"""


def project_pager(depth: int, project_dir: str, filename: str, label: str) -> str:
    """Previous/next links for a per-project page that exists for all projects.

    ``filename`` is the page name shared by every project (``task.html``,
    ``steps.html``, ``theory.html``); ``label`` is the accessible prefix.
    """
    root = "../" * depth
    keys = [item[2] for item in PROJECTS]
    idx = keys.index(project_dir)
    parts = []
    if idx > 0:
        num, name, prev_dir = PROJECTS[idx - 1]
        parts.append(
            f'<a class="button" rel="prev" href="{root}projects/{prev_dir}/{filename}">'
            f'← {num} {name}</a>'
        )
    else:
        parts.append('<span class="button is-disabled" aria-hidden="true">←</span>')
    if idx < len(PROJECTS) - 1:
        num, name, next_dir = PROJECTS[idx + 1]
        parts.append(
            f'<a class="button" rel="next" href="{root}projects/{next_dir}/{filename}">'
            f'{num} {name} →</a>'
        )
    else:
        parts.append('<span class="button is-disabled" aria-hidden="true">→</span>')
    return f"""<nav class="lesson-nav" aria-label="Navigation: {html.escape(label, quote=True)}">
    {" ".join(parts)}
  </nav>"""


def noindex_meta(title: str, description: str) -> str:
    """Meta block for 404: canonical is meaningless, indexing is not wanted."""
    clean_title = strip_tags(title)
    desc = describe(description)
    return "\n".join(
        [
            "<!-- site-meta -->",
            f'<meta name="description" content="{html.escape(desc, quote=True)}">',
            '<meta name="robots" content="noindex">',
            '<meta name="color-scheme" content="light dark">',
            '<meta name="theme-color" content="#f6eedb" media="(prefers-color-scheme: light)">',
            '<meta name="theme-color" content="#12110f" media="(prefers-color-scheme: dark)">',
            f'<meta property="og:title" content="{html.escape(clean_title, quote=True)}">',
            f'<meta property="og:description" content="{html.escape(desc, quote=True)}">',
            '<meta property="og:locale" content="en_US">',
            '<script src="assets/nav.js" defer></script>',
            '<script src="assets/search.js" defer data-root=""></script>',
            "<!-- /site-meta -->",
        ]
    )
