# Middle Go — a practical course of 8 projects

A learning workspace for moving from **C++ → Go** and landing **remote work abroad**.
Built from the market analysis [`go_middle_market.md`](./go_middle_market.md) (snapshot 04.12.2026). Current work
in Russia is a bridge and a financial buffer; all 8 projects and topics are retained.

**Live site:** [lilymephi.github.io/my_site_for_stady_go](https://lilymephi.github.io/my_site_for_stady_go/)

The course is available in **English** and **Russian**. English pages keep their canonical
paths (`*.html`); Russian pages live next to them as `*.ru.html` (entry point: `index.ru.html`).
Every page has an `EN` / `RU` switch in the header, and `hreflang` alternates link the pair.
Russian sources: `projects/*/PROJECT.ru.md`; Russian project pages are built by
`scripts/build_theory_ru.py`, direct page translations are normalized by `scripts/build_ru.py`,
and the TaskFlow specification by `scripts/build_tz.py`.

## Quick start

1. Open [`lessons/0000-course-map.html`](./lessons/0000-course-map.html) — route, diagnostics, pace.
2. Read the [mission](./reference/mission.html) — why all of this exists.
3. Start with [`lessons/0001-project-taskflow.html`](./lessons/0001-project-taskflow.html).
4. The project assignment is in [`projects/01-taskflow/task.html`](./projects/01-taskflow/task.html),
   execution items in [`projects/01-taskflow/steps.html`](./projects/01-taskflow/steps.html),
   theory in [`projects/01-taskflow/theory.html`](./projects/01-taskflow/theory.html),
   full plan in [`projects/01-taskflow/plan.html`](./projects/01-taskflow/plan.html).
5. Check yourself with the [test](./lessons/0009-knowledge-check.html) and find answers in
   [Q&A](./lessons/0010-qa.html).
6. If the project topic is PostgreSQL, open the [separate section](./postgresql/index.html):
   six blocks, practice, cheat sheet and test.

## What's on the site

- **Route** — eight projects, diagnostics, progress and a "Continue" button.
- **Briefings** — 15–20 minutes per project: why the market needs it, theory in 10 minutes, a quiz and buttons to the assignment.
- **Assignment** — a separate page per project: description, scope of work and acceptance criteria.
- **Execution items** — a step-by-step checklist M0–M6 with tasks, acceptance criteria and progress.
- **Theory** — separate HTML pages with a table of contents, code highlighting and copy.
- **Test** — 24 questions across all projects with explanations and a result.
- **Q&A** — 34 answers on Go, SQL, Kafka, gRPC, K8s, TLS, RAG and interviews, with search.
- **Guide** — how the site is structured, progress, mobile version and deployment.
- **Reference** — stack map, glossary of terms, Go cheat sheet.
- **PostgreSQL** — [separate section](./postgresql/index.html): 6 blocks, 44 tasks, cheat sheet,
  test and progress by block.

## How the course is structured

```text
lessons/                 # briefings 0000–0008, test 0009, Q&A 0010
projects/NN-name/
  PROJECT.md             # MAIN FILE: theory + architecture + M0–M6 plan
  task.html              # assignment description and acceptance criteria
  steps.html             # execution items M0–M6 with tasks and progress
  theory.html            # §3 theory as a site
  plan.html              # the whole PROJECT.md in HTML: theory + plan + DoD
  README.md              # how to run, status
reference/               # stack, glossary, cheat sheet, guide, market analysis, mission
postgresql/              # separate section: 6 blocks, practice, cheat sheet, test
assets/                  # shared CSS, quiz, progress, highlighting, test, Q&A
scripts/                 # rebuild theories, plans, market and mission
docs/                    # documentation audit and style guide
learning-records/        # what has actually been learned
MISSION.md               # goal and boundaries
RESOURCES.md             # primary sources and communities
GLOSSARY.md              # canonical terms
NOTES.md                 # preferences and open questions
DEPLOY.md                # GitHub Pages and deployment checks
CONTENT-AUDIT.md         # theory and plans audit
```

## Eight projects

| № | Project | What it proves | Time |
|---|---|---|---|
| 01 | [TaskFlow](./lessons/0001-project-taskflow.html) | REST, PostgreSQL, tests, Docker, CI | 50 h |
| 02 | [Pulse](./lessons/0002-project-pulse.html) | Kafka, outbox, Redis, ClickHouse | 48 h |
| 03 | [Mesh](./lessons/0003-project-mesh.html) | gRPC, protobuf, Kubernetes, Helm | 54 h |
| 04 | [Ledger](./lessons/0004-project-ledger.html) | double-entry, isolation, anti-fraud | 56 h |
| 05 | [Beacon](./lessons/0005-project-beacon.html) | pprof, k6, Prometheus, SLO | 50 h |
| 06 | [Operator](./lessons/0006-project-operator.html) | CRD, reconcile, Terraform, GitOps | 54 h |
| 07 | [Gate](./lessons/0007-project-gate.html) | TLS/PKI, mTLS, proxy, Linux | 57 h |
| 08 | [Sage](./lessons/0008-project-sage.html) | RAG, pgvector, hybrid search, eval | 60 h |

Total 429 hours: **6–9 months at 2–3 hours a day** (14–21 h/week), with a parallel English
track and mock interviews.

## Project theory

All theory pages are separate sites with navigation, code highlighting and a "copy code" button:

[01 TaskFlow](./projects/01-taskflow/theory.html) ·
[02 Pulse](./projects/02-pulse/theory.html) ·
[03 Mesh](./projects/03-mesh/theory.html) ·
[04 Ledger](./projects/04-ledger/theory.html) ·
[05 Beacon](./projects/05-beacon/theory.html) ·
[06 Operator](./projects/06-operator/theory.html) ·
[07 Gate](./projects/07-gate/theory.html) ·
[08 Sage](./projects/08-sage/theory.html)

Full `PROJECT.md` in HTML — goal, theory, M0–M6 plan, Definition of Done and questions:

[01 TaskFlow](./projects/01-taskflow/plan.html) ·
[02 Pulse](./projects/02-pulse/plan.html) ·
[03 Mesh](./projects/03-mesh/plan.html) ·
[04 Ledger](./projects/04-ledger/plan.html) ·
[05 Beacon](./projects/05-beacon/plan.html) ·
[06 Operator](./projects/06-operator/plan.html) ·
[07 Gate](./projects/07-gate/plan.html) ·
[08 Sage](./projects/08-sage/plan.html)

Rebuild the HTML pages from Markdown (theories 01–08, plans, market analysis and mission):

```bash
python3 scripts/build_theory.py
```

The separate PostgreSQL section is built from `reference/research/postgresql/`:

```bash
python3 scripts/build_postgresql.py
```

`theory.html` contains only §3, `plan.html` contains the whole `PROJECT.md`. Both files are generated from Markdown;
a check without writing — `python3 scripts/build_theory.py --check`.

The shared header with dropdown menus and meta tags live in `scripts/site_shell.py`. Hand-written lessons
are synchronized with it by the `python3 scripts/apply_site_shell.py` command (check — `--check`).
Search, `sitemap.xml`, `robots.txt` and `404.html` are built from the finished pages:

```bash
python3 scripts/build_site_meta.py          # search-index.json, sitemap, robots, 404
python3 scripts/check_shell.py              # header, skip-link, meta, single h1
```

## PostgreSQL

[PostgreSQL for a Go backend](./postgresql/index.html) — a separate section that deepens the SQL topics
of projects 01, 02, 04, 05 and 08:

- six blocks: SQL, schema, transactions, idempotency, performance and the Go ecosystem;
- 44 tasks in a through-line mini-ledger and a practice tracker;
- a cheat sheet on `psql`, indexes, `EXPLAIN`, SQLSTATE and pgx;
- an 18-question test and progress by block in `localStorage`.

The material is verified against PostgreSQL 19.0; examples are compatible with 18+. The canonical Markdown is
`reference/research/postgresql/`.

## Knowledge check

[Test](./lessons/0009-knowledge-check.html) — 24 questions, three per project. After each answer an
explanation is shown, and at the end — the result and a recommendation. 80%+ — you can move to mock interviews; 60–79% — return
to weak topics; below 60% — reread the theory and retake the test in a day.

[PostgreSQL test](./postgresql/test.html) — 18 questions on six blocks with explanations and a separate
best score.

## Q&A

[Questions and answers](./lessons/0010-qa.html) — 34 short answers on Go, HTTP/PostgreSQL, Kafka, gRPC/K8s,
fintech, observability, TLS, RAG and career. There is search over questions and answers, "Expand all" and
"Collapse all".

## Documentation

- [Documentation index](./docs/INDEX.md) — a single entry point to all documents.
- [Site guide](./reference/site-guide.html) — navigation, progress, tests, mobile version, deployment.
- [Market analysis](./reference/market.html) — HTML version of `go_middle_market.md`, snapshot 04.12.2026.
- [Mission](./reference/mission.html) — HTML version of `MISSION.md`: the course goal and boundaries.
- [DEPLOY.md](./DEPLOY.md) — GitHub Pages, Actions, local server, post-deployment checks.
- [CONTENT-AUDIT.md](./CONTENT-AUDIT.md) — factual corrections and plan checks.
- [DOC-AUDIT.md](./docs/DOC-AUDIT.md) — full theory audit: metrics, gaps, backlog.
- [STYLE-GUIDE.md](./docs/STYLE-GUIDE.md) — theory section contract and language policy.
- [AI-WORKFLOW.md](./docs/AI-WORKFLOW.md) — skills, prompt and verifiable code examples.
- [LITERATURE-PLAN.md](./docs/LITERATURE-PLAN.md) — plan for expanding the theory: topic cards,
  research, embedding and checks.
- [Research notes](./reference/research/index.md) — P1 evidence base: Go, HTTP, PostgreSQL
  and the following tracks.
- [PostgreSQL: learning course](./reference/research/postgresql/README.md) — 6 blocks, Docker practice,
  cheat sheet and verified primary sources.
- [PostgreSQL: HTML section](./postgresql/index.html) — navigation, practice, cheat sheet, test and progress.

## Progress

The route page has an overall progress bar, project statuses and a "Continue" button. In each project —
a checklist of theory and milestones, the next point and a note. Progress is stored in the browser's `localStorage`;
to move it to another device, use **Export/Import** on the route page.

## Content audit

Factual corrections and plan checks: [`CONTENT-AUDIT.md`](./CONTENT-AUDIT.md).

## Principles

- **One project = one portfolio artifact**, not a learning sandbox.
- **Theory only for practice**: first the concept, then a milestone with acceptance criteria.
- **Retrieval practice**: a quiz in every briefing, a mock interview after a project.
- **Language:** learning text — Russian; code, names, terms and commits — English; mock interviews
  are gradually moved to English.
- **Verifiability**: Definition of Done, tests, CI, load test, runbook.
- **Market → project**: every requirement from the analysis is tied to a specific project
  ([stack map](./reference/stack-map.html)).

## Status

The course is designed, projects not started. The site already offers the route, eight briefings, eight theory pages,
a 24-question test, 34-question Q&A and a progress tracker. The first step is diagnostics in the
[route](./lessons/0000-course-map.html#diagnostic) and M0 of project 01.
