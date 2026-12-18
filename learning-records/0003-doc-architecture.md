# Documentation: single source, generation and checks

**Status:** active
**Evidence:** P0/P1/P2 passes 08.12.2026; `docs/DOC-AUDIT.md`, `docs/STYLE-GUIDE.md`,
`docs/CONCEPT-MAP.md`.

The course documentation has moved to the "Markdown is the canonical source, HTML is generated" model.
`PROJECT.md` §3 remains the source of theory; `theory.html` contains only §3, `plan.html` — the whole
document; `reference/market.html` and `reference/mission.html` are generated from the corresponding
Markdown. `GLOSSARY.md` is the source of the glossary, `reference/glossary.html` is generated. Milestones
for progress are generated from `PROJECT.md` into `assets/progress-data.js`.

**Implications:** edits are made in Markdown, then `python3 scripts/build_theory.py`,
`build_glossary.py`, `build_progress.py`, `build_reading_time.py`; checks — `--check`,
`scripts/check_links.py`, `docs.yml`. Local `.md` links from HTML are prohibited: the site serves Markdown
as text. Language policy: Russian learning text, English code/terms/commits. The next
major work — Phase 5: a full paragraph-by-paragraph rewrite of the old sections 02–08.
