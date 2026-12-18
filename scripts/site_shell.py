#!/usr/bin/env python3
"""Shared page shell: header, navigation, meta tags and small UI helpers.

The HTML pages are generated from several scripts plus a handful of
hand-written lessons. Keeping the header here means the dropdown navigation
is defined once, not copied into every page.
"""

from __future__ import annotations

import html
import re

SITE_URL = "https://lilymephi.github.io/my_site_for_stady_go"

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


def head_meta(title: str, description: str, rel_path: str, depth: int) -> str:
    """SEO/Open Graph block plus the deferred search script.

    ``rel_path`` is relative to the repository root, for example
    ``lessons/0001-project-taskflow.html``.
    """
    clean_title = strip_tags(title)
    if rel_path in {"", "index.html"}:
        canonical = f"{SITE_URL}/"
    else:
        canonical = f"{SITE_URL}/{rel_path.lstrip('/')}"
    desc = describe(description)
    root = "../" * depth
    lines = [
        "<!-- site-meta -->",
        f'<meta name="description" content="{html.escape(desc, quote=True)}">',
        f'<link rel="canonical" href="{html.escape(canonical, quote=True)}">',
        '<meta name="color-scheme" content="light dark">',
        '<meta name="theme-color" content="#f6eedb" media="(prefers-color-scheme: light)">',
        '<meta name="theme-color" content="#12110f" media="(prefers-color-scheme: dark)">',
        '<meta property="og:type" content="article">',
        '<meta property="og:site_name" content="Middle Go">',
        f'<meta property="og:title" content="{html.escape(clean_title, quote=True)}">',
        f'<meta property="og:description" content="{html.escape(desc, quote=True)}">',
        f'<meta property="og:url" content="{html.escape(canonical, quote=True)}">',
        '<meta property="og:locale" content="en_US">',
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
) -> str:
    """Skip link plus grouped dropdown navigation in the header."""
    root = "../" * depth

    def group_markup(group: dict) -> str:
        keys = {item[0] for item in group["links"]}
        is_active = active_group == group["key"] or active_section in keys
        trigger_class = "nav-btn nav-trigger" + (" is-active" if is_active else "")
        wide = " is-wide" if group["wide"] else ""

        items = []
        for key, label, path in group["links"]:
            current = key == active_section
            classes = "nav-btn nav-btn-sm" + (" is-active" if current else "")
            attr = ' aria-current="page"' if current else ""
            items.append(
                f'<a class="{classes}"{attr} href="{root}{path}">{label}</a>'
            )

        return f"""      <details class="nav-menu">
        <summary class="{trigger_class}">{group['label']} <span class="nav-chev" aria-hidden="true">▾</span></summary>
        <div class="nav-dropdown{wide}">
          {" ".join(items)}
        </div>
      </details>"""

    return f"""<a class="skip-link" href="#main">Skip to content</a>
<header class="site-header">
  <div class="inner header-main">
    <a class="brand" href="{root}lessons/0000-course-map.html">Middle Go · course</a>
    <nav class="site-nav" aria-label="Main navigation">
      <button class="nav-btn search-open" type="button" data-search-open hidden>Search <kbd>Ctrl K</kbd></button>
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
