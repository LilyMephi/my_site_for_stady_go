# Документация: единый источник, генерация и проверки

**Status:** active
**Evidence:** P0/P1/P2-проходы 08.12.2026; `docs/DOC-AUDIT.md`, `docs/STYLE-GUIDE.md`,
`docs/CONCEPT-MAP.md`.

Документация курса переведена на модель «Markdown — канонический источник, HTML — генерация».
`PROJECT.md` §3 остаётся источником теории; `theory.html` содержит только §3, `plan.html` — весь
документ; `reference/market.html` и `reference/mission.html` генерируются из соответствующих
Markdown. `GLOSSARY.md` — источник словаря, `reference/glossary.html` генерируется. Milestones
для прогресса генерируются из `PROJECT.md` в `assets/progress-data.js`.

**Implications:** правки делаются в Markdown, затем `python3 scripts/build_theory.py`,
`build_glossary.py`, `build_progress.py`, `build_reading_time.py`; проверки — `--check`,
`scripts/check_links.py`, `docs.yml`. Локальные `.md`-ссылки из HTML запрещены: сайт отдаёт Markdown
как текст. Языковая политика: русский учебный текст, английские код/термины/коммиты. Следующая
крупная работа — Phase 5: полный параграфный rewrite старых разделов 02–08.
