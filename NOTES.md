# Notes

## User profile

- C++ developer, works in Russia, transitioning to Go.
- Level is **not beginner**: there are pet projects, an understanding of principles, system design and memory.
- Go-specific topics and project topics (GMP, context, Kafka, gRPC, K8s, observability, fintech, RAG) are not yet known.
- Goal — **remote work abroad** (EU/US) in Go; current work in Russia is a bridge.

## User preferences

- Learning in Russian; technical terms and code in English.
- **Large practical projects** are needed, not short exercises.
- Each project must have a file with **theory and an implementation plan** → `PROJECT.md`.
- Material must be based on the market analysis from `go_middle_market.md`.
- **All 8 projects and the listed topics are retained** — drop nothing.

## Working agreements

- Pace: **2–3 hours a day** (14–21 h/week), horizon 6–9 months.
- One project = one repository = one portfolio artifact.
- Before starting a project — a 15-minute briefing (`lessons/*.html`), then implementation according to `PROJECT.md`.
- Since the level is not beginner: M0–M1 of project 01 is covered quickly, but we **do not skip** Go specifics
  (context, errors, interfaces, tests) and acceptance criteria.
- After each milestone — a short code review with the instructor and an entry in `learning-records/`.
- Every project has a quiz for retrieval practice; do not peek at the answers.
- Once every 2 projects — a 45-minute mock interview; closer to the goal — **in English**.
- In parallel — an English track: 30–45 minutes a day on technical English and interviews.

## Documentation decisions (08.12.2026)

- **Language:** learning text — Russian; code, names, terms and commits — English. README and MISSION
  are brought into line; "English by default" removed.
- **Canonical source:** `projects/*/PROJECT.md` §3. `theory.html` — only §3, `plan.html` —
  the whole `PROJECT.md`; both are generated from Markdown.
- **Generation:** `scripts/build_theory.py` (theories, plans, market, mission),
  `scripts/build_glossary.py` (glossary), `scripts/build_progress.py` (milestones),
  `scripts/build_reading_time.py` (reading time).
- **Checks:** `.github/workflows/docs.yml` and `scripts/check_links.py`; local `.md` links
  from HTML are prohibited.
- **Theory:** contract `docs/STYLE-GUIDE.md`; topic map — `docs/CONCEPT-MAP.md`;
  research notes — `reference/research/`; glossary — 60 terms.
- **Status:** P0/P1/P2 closed for the first pass. Next phase — Phase 5:
  a full paragraph-by-paragraph rewrite of the old sections 02–08.

## Open questions

1. What is the current English level (A2 / B1 / B2 / C1) and is there any experience interviewing in English?
2. Target region and time zone: EU, UK, US, Canada? The schedule and job priorities depend on this.
3. Work format: B2B contract, EOR or relocation with a visa? This affects interview preparation and documents.
4. How familiar are SQL, Docker, Linux and networking from C++ experience? This will determine which milestones can be accelerated.
5. Is there a GitHub with pet projects that can be used as a starting point for the portfolio?
