# Middle Go Documentation Index

**Date:** 08.12.2026
**Purpose:** a single entry point so you don't have to search the repository for documents.

## 1. Quick Start

| Document | Why |
|---|---|
| [README](../README.md) | What this is, quick start, eight projects |
| [Course Map](../lessons/0000-course-map.html) | Diagnostics, progress, project order |
| [Mission](../reference/mission.html) | Goal, success criteria, boundaries |
| [Site Guide](../reference/site-guide.html) | Navigation, progress, mobile version, deployment |

## 2. Theory and Plans

Each project has two HTML layers: `theory.html` — §3 theory, `plan.html` — the entire `PROJECT.md`.

| Project | Theory | Plan and Theory | Canonical Markdown |
|---|---|---|---|
| 01 TaskFlow | [theory](../projects/01-taskflow/theory.html) | [plan](../projects/01-taskflow/plan.html) | [PROJECT.md](../projects/01-taskflow/PROJECT.md) |
| 02 Pulse | [theory](../projects/02-pulse/theory.html) | [plan](../projects/02-pulse/plan.html) | [PROJECT.md](../projects/02-pulse/PROJECT.md) |
| 03 Mesh | [theory](../projects/03-mesh/theory.html) | [plan](../projects/03-mesh/plan.html) | [PROJECT.md](../projects/03-mesh/PROJECT.md) |
| 04 Ledger | [theory](../projects/04-ledger/theory.html) | [plan](../projects/04-ledger/plan.html) | [PROJECT.md](../projects/04-ledger/PROJECT.md) |
| 05 Beacon | [theory](../projects/05-beacon/theory.html) | [plan](../projects/05-beacon/plan.html) | [PROJECT.md](../projects/05-beacon/PROJECT.md) |
| 06 Operator | [theory](../projects/06-operator/theory.html) | [plan](../projects/06-operator/plan.html) | [PROJECT.md](../projects/06-operator/PROJECT.md) |
| 07 Gate | [theory](../projects/07-gate/theory.html) | [plan](../projects/07-gate/plan.html) | [PROJECT.md](../projects/07-gate/PROJECT.md) |
| 08 Sage | [theory](../projects/08-sage/theory.html) | [plan](../projects/08-sage/plan.html) | [PROJECT.md](../projects/08-sage/PROJECT.md) |

## 3. References

| Document | Why |
|---|---|
| [Stack Map](../reference/stack-map.html) | Market demand → project → artifact |
| [Glossary](../reference/glossary.html) | 60 terms with "don't confuse with" notes |
| [Go Cheatsheet](../reference/go-cheatsheet.html) | Syntax and commands for everyday use |
| [PostgreSQL](../postgresql/index.html) | 6 blocks: SQL, schema, transactions, outbox, EXPLAIN, pgx |
| [PostgreSQL Practice](../postgresql/practice.html) | End-to-end mini-ledger, 44 exercises |
| [PostgreSQL Cheatsheet](../postgresql/cheatsheet.html) | psql, indexes, plans, SQLSTATE, pgx |
| [Market Analysis](../reference/market.html) | Vacancies, salary ranges, requirements (snapshot 04.12.2026) |
| [Mission](../reference/mission.html) | Why this course exists and what is out of scope |

## 4. Knowledge Checks

| Document | Why |
|---|---|
| [Quiz](../lessons/0009-knowledge-check.html) | 24 questions with explanations |
| [PostgreSQL Quiz](../postgresql/test.html) | 18 questions across six blocks |
| [Q&A](../lessons/0010-qa.html) | 34 short answers with search |

## 5. Research Notes

P1 evidence base: facts, links, implications for projects, misconceptions.

- [Research Index](../reference/research/index.md)
- [Go/runtime](../reference/research/01-go-runtime.md)
- [HTTP/API](../reference/research/02-http-api.md)
- [PostgreSQL](../reference/research/03-postgresql.md)
- [PostgreSQL: Tutorial Course](../reference/research/postgresql/README.md) — 6 blocks, practice, cheatsheet
- [Kafka](../reference/research/04-kafka-events.md)
- [gRPC/K8s](../reference/research/05-grpc-k8s.md)
- [Fintech](../reference/research/06-fintech-ledger.md)
- [Observability/SRE](../reference/research/07-observability-sre.md)
- [TLS/PKI](../reference/research/08-tls-pki-network.md)
- [RAG/eval](../reference/research/09-rag-llm.md)
- [Learning science/career](../reference/research/10-learning-career.md)

## 6. Meta-Documentation

| Document | Why |
|---|---|
| [AUDIT_REPORT](../AUDIT_REPORT.md) | Unified audit: chapter → gap → status; input for editing |
| [BOOK_CONTEXT](../BOOK_CONTEXT.md) | Single source of truth: style, stack, glossary, architecture |
| [OUTLINE](../OUTLINE.md) | Skeleton and full table of contents of the book |
| [DOC-AUDIT](DOC-AUDIT.md) | Theory audit: metrics, gaps, backlog |
| [CONCEPT-MAP](CONCEPT-MAP.md) | Topics → concepts → depth → gaps → prerequisites |
| [STYLE-GUIDE](STYLE-GUIDE.md) | How to write theory: language, structure, claim-evidence |
| [AI-WORKFLOW](AI-WORKFLOW.md) | Skills, ready-to-use prompt, and the verified examples contract |
| [LITERATURE-PLAN](LITERATURE-PLAN.md) | Plan for expanding theory: topic cards, research, integration, checks |
| [READING-TIME](READING-TIME.md) | Reading time calculated by a single formula |
| [CONTENT-AUDIT](../CONTENT-AUDIT.md) | History of factual corrections |
| [DEPLOY](../DEPLOY.md) | GitHub Pages, Actions, post-deployment checks |
| [RESOURCES](../RESOURCES.md) | Primary sources and communities |
| [GLOSSARY](../GLOSSARY.md) | Canonical list of terms |
| [NOTES](../NOTES.md) | Preferences and open questions |
| [Learning records](../learning-records/0003-doc-architecture.md) | Documentation architecture; 0002 — mission |

## 7. Build and Checks

```bash
python3 scripts/build_theory.py          # theory, plan.html, market.html, mission.html
python3 scripts/build_theory.py --check   # check without writing
python3 scripts/build_postgresql.py       # PostgreSQL HTML section
python3 scripts/build_postgresql.py --check
python3 scripts/build_glossary.py         # reference/glossary.html
python3 scripts/build_glossary.py --check
python3 scripts/build_progress.py         # assets/progress-data.js
python3 scripts/build_progress.py --check
python3 scripts/build_reading_time.py     # docs/READING-TIME.md
python3 scripts/build_reading_time.py --check
python3 scripts/check_links.py            # local links and anchors
python3 scripts/check_lessons.py          # structure of lessons, quiz, Q&A
python3 scripts/check_go_examples.py      # compile and vet verified go examples
node --check assets/*.js
```

CI: `.github/workflows/docs.yml` runs these checks on push/PR.

## 8. How to Update

1. Change the canonical Markdown: `PROJECT.md`, `MISSION.md`, `go_middle_market.md`, `GLOSSARY.md`.
2. Rebuild the HTML: `python3 scripts/build_theory.py && python3 scripts/build_glossary.py`.
3. Check: `python3 scripts/check_links.py`.
4. Update `CONTENT-AUDIT.md` if a fact or structure changed.
5. For a new topic, first add a note in `reference/research/`, then add it to the theory.
