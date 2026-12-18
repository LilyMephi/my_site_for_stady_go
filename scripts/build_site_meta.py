#!/usr/bin/env python3
"""Build search-index.json, sitemap.xml, robots.txt and 404.html.

The search index is extracted from the rendered HTML: page title, headings and
short excerpts. No content is invented, and no server is needed.

Usage:
    python3 scripts/build_site_meta.py
    python3 scripts/build_site_meta.py --check
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

import site_shell as shell

ROOT = Path(__file__).resolve().parents[1]
SEARCH_TARGET = ROOT / "search-index.json"
SITEMAP_TARGET = ROOT / "sitemap.xml"
ROBOTS_TARGET = ROOT / "robots.txt"
NOT_FOUND_TARGET = ROOT / "404.html"

SKIP_TAGS = {"nav", "aside", "footer", "header", "script", "style", "form", "button"}
HEADING_TAGS = {"h1", "h2", "h3"}
SPACE_RE = re.compile(r"\s+")


def normalize(value: str) -> str:
    return SPACE_RE.sub(" ", value).strip()


def clip(value: str, limit: int = 220) -> str:
    value = normalize(value)
    if len(value) <= limit:
        return value
    return value[: limit + 1].rsplit(" ", 1)[0].rstrip(" ,;:—-") + "…"


def pages() -> list[str]:
    result = []
    for path in sorted(ROOT.rglob("*.html")):
        if any(part.startswith(".") or part == "_site" for part in path.parts):
            continue
        rel = path.relative_to(ROOT).as_posix()
        if rel == "404.html":
            continue
        result.append(rel)
    return result


class IndexParser(HTMLParser):
    def __init__(self, rel: str) -> None:
        super().__init__(convert_charrefs=True)
        self.rel = rel
        self.title = ""
        self.h1 = ""
        self.lede = ""
        self.records: list[dict] = []
        self.main_depth = 0
        self.skip_depth = 0
        self.in_title = False
        self.in_heading: str | None = None
        self.current: dict | None = None
        self.buffer: list[str] = []
        self.in_lede = False

    def flush(self) -> None:
        if not self.current:
            return
        heading = normalize(self.current["text"])
        excerpt = clip(" ".join(self.buffer))
        if heading:
            anchor = f"#{self.current['id']}" if self.current["id"] else ""
            self.records.append(
                {
                    "u": self.rel + anchor,
                    "t": self.title or self.h1,
                    "h": heading,
                    "x": excerpt,
                }
            )
        self.current = None
        self.buffer = []

    def handle_starttag(self, tag: str, attrs) -> None:
        attr = dict(attrs)
        if tag == "title":
            self.in_title = True
            return
        if tag == "main":
            self.main_depth += 1
            return
        if self.main_depth and tag in SKIP_TAGS:
            self.skip_depth += 1
            return
        if not self.main_depth or self.skip_depth:
            return
        if tag in HEADING_TAGS:
            self.flush()
            self.current = {"level": int(tag[1]), "id": attr.get("id", ""), "text": ""}
            self.in_heading = tag
            return
        if tag == "p" and "lede" in (attr.get("class") or "").split():
            self.in_lede = True
            self.buffer = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self.in_title = False
            return
        if tag in HEADING_TAGS:
            if self.current:
                self.current["text"] = normalize(self.current["text"])
                if tag == "h1" and not self.h1:
                    self.h1 = self.current["text"]
                if tag == "h1":
                    self.current = None
                    self.buffer = []
            self.in_heading = None
            return
        if tag == "p" and self.in_lede:
            self.in_lede = False
            return
        if self.main_depth and tag in SKIP_TAGS:
            self.skip_depth = max(0, self.skip_depth - 1)
            return
        if tag == "main":
            self.flush()
            self.main_depth = max(0, self.main_depth - 1)

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title += data
            return
        if not self.main_depth or self.skip_depth:
            return
        if self.in_heading and self.current:
            self.current["text"] += data
        elif self.in_lede and len(self.lede) < 400:
            self.lede += data
        else:
            self.buffer.append(data)


def parse_page(rel: str) -> list[dict]:
    parser = IndexParser(rel)
    parser.feed((ROOT / rel).read_text(encoding="utf-8"))
    parser.close()
    parser.flush()

    title = normalize(parser.title) or parser.h1 or rel
    page_record = {
        "u": rel,
        "t": title,
        "h": parser.h1 or title,
        "x": clip(parser.lede),
    }
    items = [page_record]
    seen = {(page_record["u"], page_record["h"])}
    for record in parser.records:
        key = (record["u"], record["h"])
        if key in seen or not record["x"]:
            continue
        seen.add(key)
        items.append(record)
    return items


def search_index() -> str:
    items = []
    for rel in pages():
        if rel in {"index.html", "index.ru.html"}:
            continue
        items.extend(parse_page(rel))
    data = {"generated": "scripts/build_site_meta.py", "items": items}
    return json.dumps(data, ensure_ascii=False, indent=1) + "\n"


def sitemap() -> str:
    urls = []
    for rel in pages():
        if rel == "index.ru.html":
            continue
        if rel == "index.html":
            loc = f"{shell.SITE_URL}/"
        else:
            loc = f"{shell.SITE_URL}/{rel}"
        urls.append(f"  <url><loc>{html.escape(loc, quote=True)}</loc></url>")
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(urls)
        + "\n</urlset>\n"
    )


def robots() -> str:
    return (
        "User-agent: *\n"
        "Allow: /\n"
        f"Sitemap: {shell.SITE_URL}/sitemap.xml\n"
    )


def not_found() -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Page not found | Middle Go</title>
{shell.noindex_meta("Page not found | Middle Go", "This page does not exist on the site. Return to the course map or open the PostgreSQL section.")}
<link rel="stylesheet" href="assets/course.css">
</head>
<body>
{shell.header(0)}
<main class="wide" id="main">
  <p class="kicker">404 · page not found</p>
  <h1>Page not found</h1>
  <p class="lede">The link is outdated or there is a typo in the address. Start from the course map — it shows every project,
  theory section and test.</p>
  <div class="progress-actions">
    <a class="button primary" href="lessons/0000-course-map.html">Course map</a>
    <a class="button ghost" href="postgresql/index.html">PostgreSQL</a>
    <a class="button ghost" href="lessons/0010-qa.html">Q&amp;A</a>
  </div>
</main>
<footer class="site-footer">
  <p>Middle Go · course. <a href="lessons/0000-course-map.html">Back to home</a>.</p>
</footer>
</body>
</html>
"""


def outputs() -> dict[Path, str]:
    return {
        SEARCH_TARGET: search_index(),
        SITEMAP_TARGET: sitemap(),
        ROBOTS_TARGET: robots(),
        NOT_FOUND_TARGET: not_found(),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="fail if generated files are stale")
    args = parser.parse_args()

    ok = True
    for path, content in outputs().items():
        rel = path.relative_to(ROOT)
        if args.check:
            current = path.read_text(encoding="utf-8") if path.exists() else ""
            if current != content:
                print(f"STALE: {rel}", file=sys.stderr)
                ok = False
            else:
                print(f"OK: {rel}")
        else:
            path.write_text(content, encoding="utf-8")
            print(f"wrote {rel} ({len(content.splitlines())} lines)")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
