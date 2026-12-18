# OUTLINE — book skeleton and full table of contents

> **What this is.** A table of contents and skeleton of the book at the level of sections, chapters, subsections, milestones and artifacts.
> **Related documents:** `BOOK_CONTEXT.md` (rules and stack) → this file (structure) → `projects/NN-*/PROJECT.md` (text).
> **Version:** 1.0 · 10.12.2026. Chapter numbering is sequential and does not change: chapter = project = artifact.

## 1. Passport

| Parameter | Value |
|---|---|
| Title | Middle Go: eight production-like projects |
| Audience | a practicing developer with C++ experience (or another language), not a beginner |
| Format | 1 intro chapter + 8 project chapters + PostgreSQL section + reference + knowledge check |
| Theory volume | ~28–32 thousand words (8 chapters × 2500–4000 + PostgreSQL section) |
| Practice volume | **429 h** in milestones of chapters 01–08; with chapter 00, PostgreSQL and tests — 457–469 h |
| Pace | 2–3 h a day, 14–21 h/week, horizon 6–9 months |
| Artifacts | 8 GitHub repositories, each runs with a single command |
| Language | text — Russian; code, names, commits, artifact READMEs — English |

## 2. Book map

```text
Front matter
└── How to read · diagnostics · pace · conventions

Chapter 00  Course route and diagnostics             (no artifact, 2–3 h)
Chapter 01  TaskFlow   — REST API + PostgreSQL       (50 h)
Chapter 02  Pulse      — Kafka, outbox, Redis, CH    (48 h)
Chapter 03  Mesh       — gRPC, protobuf, K8s, Helm   (54 h)
Chapter 04  Ledger     — double-entry, isolation     (56 h)
Chapter 05  Beacon     — pprof, k6, SLO              (50 h)
Chapter 06  Operator   — CRD, Terraform, GitOps      (54 h)
Chapter 07  Gate       — TLS, mTLS, proxy            (57 h)
Chapter 08  Sage       — RAG, pgvector, eval         (60 h)

Section IX   PostgreSQL for a Go backend              (24–36 h)
Section X    Reference
Section XI   Knowledge check
Appendices   Research notes · learning records · deployment
```

Reading order is numeric. Thematic groups (for navigation, not reading): service foundation (01) → distributed systems (02, 04) → contracts and platform (03, 06) → operations (05, 07) → capstone (08).

## 3. Full table of contents

### 3.0. Front matter

| § | Section | Content |
|---|---|---|
| 0.1 | How to read the book | route, diagnostics, pace 2–3 h/day, the "theory → code → test" rule |
| 0.2 | Who and why | reader profile, remote-abroad goal, what a C++ background gives |
| 0.3 | What is not in the book | frontend, C++/Rust, GOST cryptography, LeetCode marathon |
| 0.4 | Conventions | callouts, the `verified` label, `§` links, versions from `BOOK_CONTEXT.md` §2.1 |
| 0.5 | English track and mock interviews | 30–45 min/day, 45-minute mocks after every two chapters |

### 3.1. Chapter 00 — Course route and diagnostics

**Artifact:** none (entry briefing). **Time:** 2–3 h. **Prerequisites:** none.

| § | Section | Content |
|---|---|---|
| 00.1 | What the market analysis showed | job requirements, snapshot 04.12.2026, what each chapter covers |
| 00.2 | Eight projects | "project / what it proves / time" table |
| 00.3 | How a chapter is structured | metadata, §1–§7, milestones, DoD, quiz |
| 00.4 | Diagnostics | 10 questions on Go, SQL, HTTP, Linux: where to start |
| 00.5 | Pace and progress | 14–21 h/week, progress export/import, the "don't skip DoD" rule |
| 00.6 | First step | M0 of chapter 01: repository, `go mod init`, compose |

### 3.2. Chapter 01 — TaskFlow: production-ready REST API

**Artifact:** `taskflow` (task tracker API). **Time:** 50 h. **Prerequisites:** C++/another language, pet projects. **Proves:** REST + PostgreSQL + tests + Docker + CI.

| § | Section | Key result |
|---|---|---|
| 1 | Goal and market context | what we build, why the market needs it, the main win |
| 2 | What you will master | topic → theory → practice → proof table |
| 3.1 | Architecture: handler → service → repo | layers, manual DI, interface at the consumer |
| 3.2 | An HTTP server that doesn't fall over | timeouts, codes, `ETag`, routing, shutdown |
| 3.3 | Errors and their HTTP mapping | sentinel / wrap / typed, code table |
| 3.4 | PostgreSQL: schema, indexes, transactions | MVCC, keyset, optimistic locking, pool |
| 3.5 | Testing without illusions | table-driven, `httptest`, testcontainers, `-race` |
| 3.6 | Reliability: shutdown, idempotency, limits | Idempotency-Key, rate limit, retry, health |
| 3.7 | Docker and CI | multi-stage, distroless, GitHub Actions |
| 3.8 | Trade-offs and common mistakes | stdlib vs chi, pgx vs sqlc, offset vs keyset |
| 3.9 | Authentication and authorization | bcrypt/argon2id, JWT (`alg`/`kid`/revocation), RBAC, tenant isolation |
| 3.10 | Config, logs, observability | env validation, `slog` JSON, request ID, PII |
| 4 | M0–M6 plan | 4+6+8+10+8+8+6 h |
| 5 | Definition of Done | `compose up`, `-race`, CI, OpenAPI, runbook |
| 6 | Self-review and questions | 10 "why" questions |
| 7 | Sources | Go spec, net/http, PostgreSQL, pgx, RFC 9110 |
| 8 | What's next | transition to 02: single writer → outbox |

### 3.3. Chapter 02 — Pulse: event-driven pipeline

**Artifact:** `pulse` (event analytics). **Time:** 48 h. **Prerequisites:** chapter 01. **Proves:** Kafka, delivery guarantees, outbox, Redis, ClickHouse.

| § | Section | Key result |
|---|---|---|
| 1–2 | Goal · what you'll master | `page_view` / `signup` / `purchase` stream |
| 3.1 | Kafka: partitions, offset, consumer groups | ordering only within a partition |
| 3.2 | Delivery guarantees and an idempotent consumer | at-least-once + dedup by `event_id` |
| 3.3 | Outbox: remove dual write | relay on `FOR UPDATE SKIP LOCKED` |
| 3.4 | Retry, DLQ and backpressure | retry policy, replay, limits |
| 3.5 | Redis: cache, TTL, lock, rate limit | what to cache and when to invalidate |
| 3.6 | ClickHouse: analytics without OLTP pain | MergeTree, materialized view |
| 3.7 | Pipeline observability | lag, duplicates, stage delay |
| 3.8 | Architecture, trade-offs, mistakes | polling vs CDC, at-least-once vs exactly-once |
| 3.9 | Guarantees, rebalance and transactions | ISR, `acks=all`, idempotent producer |
| 4 | M0–M6 plan | 4+6+6+10+8+8+6 h |
| 5–7 | DoD · self-review · sources | report "no losses and no duplicates" |
| 8 | What's next | transition to 03: async exchange → sync contract and deployment |

### 3.4. Chapter 03 — Mesh: gRPC microservices and Kubernetes

**Artifact:** `mesh` (auth, catalog, orders + REST gateway). **Time:** 54 h. **Prerequisites:** chapters 01–02. **Proves:** protobuf, gRPC, K8s, Helm.

| § | Section | Key result |
|---|---|---|
| 1–2 | Goal · what you'll master | three services and a gateway in `kind` |
| 3.1 | Protobuf: a contract that survives versions | reserved, wire-compatibility, `buf` |
| 3.2 | gRPC: unary, streaming, deadlines, interceptors | deadlines across calls |
| 3.3 | Service discovery and balancing | headless service, resolver, balancer |
| 3.4 | Call fault tolerance | retry budget, breaker, hedging |
| 3.5 | Observability between services | OTel, propagation, per-method metrics |
| 3.6 | Kubernetes: the minimum for production | probes, resources, HPA, PDB |
| 3.7 | Helm and a local cluster | chart, values, `kind` |
| 3.8 | Architecture, trade-offs, mistakes | REST vs gRPC, monorepo vs multi-repo |
| 3.9 | gRPC under load: limits, balancing, errors | HTTP/2 flow control, codes, `MaxConcurrentStreams` |
| 4 | M0–M6 plan | 6+8+10+6+10+8+6 h |
| 5–7 | DoD · self-review · sources | tracing a request from Ingress to the DB |

### 3.5. Chapter 04 — Ledger: fintech core

**Artifact:** `ledger` (accounts, transfers, reconciliation). **Time:** 56 h. **Prerequisites:** chapters 01–02. **Proves:** double-entry, isolation, money idempotency.

| § | Section | Key result |
|---|---|---|
| 1–2 | Goal · what you'll master | accounts, postings, transfers, anti-fraud |
| 3.1 | Money is integers | minor units, ISO 4217, rounding |
| 3.2 | Double-entry: the invariant matters more than the code | debit = credit, convergence to zero |
| 3.3 | Transactions, isolation, anomalies | RC / RR / Serializable, `40001` |
| 3.4 | Locks and deadlocks | lock ordering, `40P01`, retry |
| 3.5 | Idempotency of a money operation | key + body hash + stored response |
| 3.6 | States, compensations, reconciliation | state machine, compensation, discrepancies |
| 3.7 | Anti-fraud | rules, limits, latency budget |
| 3.8 | Analytics and audit | immutable journal, ClickHouse mart |
| 3.9 | Architecture, trade-offs, mistakes | write skew, lost update, serialization failure |
| 3.10 | Money, accounts and reconciliation: what's missing from the notes | chart of accounts, suspense, FX |
| 4 | M0–M6 plan | 6+8+10+8+8+8+8 h |
| 5–7 | DoD · self-review · sources | reconciliation report and no anomalies under load |

### 3.6. Chapter 05 — Beacon: performance and observability

**Artifact:** `beacon` (service from chapter 01 + measurements). **Time:** 50 h. **Prerequisites:** chapter 01. **Proves:** pprof, k6, Prometheus, SLO.

| § | Section | Key result |
|---|---|---|
| 1–2 | Goal · what you'll master | baseline → bottleneck → "before/after" report |
| 3.1 | Benchmarks you can trust | `-benchmem`, `benchstat`, measurement conditions |
| 3.2 | pprof: where it actually hurts | CPU, heap, goroutine, mutex, block |
| 3.3 | Allocations and escape analysis | why a value moved to the heap |
| 3.4 | Data structures and GC | `GOGC`, `GOMEMLIMIT`, object size |
| 3.5 | Goroutine leaks | `goleak`, goroutine profile, cancellation |
| 3.6 | Load testing | k6 scenarios, open vs closed model |
| 3.7 | Metrics, SLO and alerts | SLI, error budget, burn rate |
| 3.8 | Traces and logs | sampling, attributes, cost |
| 3.9 | Optimization method | hypothesis → profile → change → measure |
| 3.10 | SLO and metrics: precise formulations | histogram buckets, quantiles, windows |
| 4 | M0–M6 plan | 5+6+8+10+7+8+6 h |
| 5–7 | DoD · self-review · sources | p99 chart and burn-rate alert |

### 3.7. Chapter 06 — Operator: Kubernetes, Terraform and GitOps

**Artifact:** `operator` (CRD `AppService`). **Time:** 54 h. **Prerequisites:** chapter 03. **Proves:** controller-runtime, IaC, delivery.

| § | Section | Key result |
|---|---|---|
| 1–2 | Goal · what you'll master | an operator used to manage applications |
| 3.1 | Control loop: reconcile as a way of thinking | desired vs observed |
| 3.2 | CRD: schema, versions, status | validation, conversion, subresource |
| 3.3 | controller-runtime: manager, cache, client | informer, predicates, queue |
| 3.4 | Idempotency, conflicts, finalizers | retry, `409`, cleanup |
| 3.5 | Webhooks and RBAC | validating/mutating, least privilege |
| 3.6 | Helm: packaging the operator | chart, CRD in the chart, values |
| 3.7 | Terraform: infrastructure as code | state, modules, `plan` before `apply` |
| 3.8 | GitOps and CI/CD | Argo CD, drift, promotion |
| 3.9 | Architecture, trade-offs, mistakes | operator vs Helm hooks, IaC vs click-ops |
| 3.10 | controller-runtime and GitOps: operational details | SSA, CEL, envtest, ApplicationSet |
| 4 | M0–M6 plan | 5+7+10+7+10+8+7 h |
| 5–7 | DoD · self-review · sources | idempotent reconcile under test |

### 3.8. Chapter 07 — Gate: TLS/PKI and highload gateway

**Artifact:** `gate` (TLS proxy with mTLS). **Time:** 57 h. **Prerequisites:** chapters 01, 03. **Proves:** TLS, PKI, proxy, Linux operations.

| § | Section | Key result |
|---|---|---|
| 1–2 | Goal · what you'll master | SNI routing and mTLS with your own CA |
| 3.1 | TLS: handshake and certificates | 1.3, SAN, ALPN, chains |
| 3.2 | PKI and mTLS | CA, issuance, revocation, trust store |
| 3.3 | `crypto/tls` in Go | `tls.Config`, verification, client certs |
| 3.4 | Reverse proxy | `ReverseProxy`, hop-by-hop, timeouts, SSE |
| 3.5 | Rate limiting and protection | per-key limits, headers, CORS |
| 3.6 | Fault tolerance and connection pools | keep-alive, breaker, hedging |
| 3.7 | Graceful reload and Linux operations | SIGHUP, `ss`, `strace`, limits |
| 3.8 | eBPF: overview and boundaries | what is visible and what is not |
| 3.9 | Architecture, trade-offs, mistakes | own proxy vs nginx/envoy |
| 3.10 | TLS/PKI: versions, revocation and verification | OCSP, CT, ECH, HSM |
| 4 | M0–M6 plan | 6+8+10+8+8+10+7 h |
| 5–7 | DoD · self-review · sources | load test over mTLS |

### 3.9. Chapter 08 — Sage: RAG service (capstone)

**Artifact:** `sage` (RAG over internal documentation). **Time:** 60 h. **Prerequisites:** chapters 01–07. **Proves:** retrieval, pgvector, eval, cost.

| § | Section | Key result |
|---|---|---|
| 1–2 | Goal · what you'll master | an answer with citations and measurable recall@k |
| 3.1 | RAG as a pipeline, not a prompt | stages, responsibility boundaries |
| 3.2 | Ingestion and parsing | metadata, dedup, ACL |
| 3.3 | Chunking | size, overlap, structure |
| 3.4 | Embeddings | model, dimensionality, distance |
| 3.5 | Vector search in pgvector | HNSW vs IVFFlat, `ef_search` |
| 3.6 | Hybrid search and rerank | BM25 + vector, RRF, cross-encoder |
| 3.7 | Generation, citations, injection | refusal, grounding, injection defense |
| 3.8 | Quality evaluation | recall@k, faithfulness, golden set |
| 3.9 | Observability and cost | stage traces, tokens, request cost |
| 3.10 | Go and Python: boundaries | what the service does, what the eval script does |
| 3.11 | Architecture, trade-offs, mistakes | pgvector vs external index |
| 3.12 | RAG eval: metrics and pitfalls | LLM-as-judge, biases, regression |
| 4 | M0–M6 plan | 6+8+10+10+8+10+8 h |
| 5–7 | DoD · self-review · sources | recall@k on a golden set + cost |

### 3.10. Section IX — PostgreSQL for a Go backend

**Artifact:** a mini-ledger in practice (`accounts`, `ledger_transactions`, `entries`). **Time:** 24–36 h. **Prerequisites:** chapter 01; useful in parallel with 02, 04, 05, 08.

| § | Block | Content |
|---|---|---|
| 9.1 | SQL | queries, joins, aggregates, NULL, types |
| 9.2 | Schema and migrations | normalization, constraints, expand/contract |
| 9.3 | Transactions and concurrency | isolation, locks, anomalies, deadlocks |
| 9.4 | Idempotency and outbox | keys, `ON CONFLICT`, `SKIP LOCKED` |
| 9.5 | Performance and MVCC | indexes, `EXPLAIN (ANALYZE, BUFFERS)`, VACUUM |
| 9.6 | Go ecosystem | `pgx`, pool, batch, `CopyFrom`, SQLSTATE errors |
| 9.7 | Practice | 44 tasks across six blocks, capstone acceptance |
| 9.8 | Cheat sheet | `psql`, types, indexes, plan, SQLSTATE, PgBouncer |
| 9.9 | Test | 18 questions with explanations |

### 3.11. Section X — Reference

| § | Document | Purpose |
|---|---|---|
| 10.1 | Glossary (61 terms) | canonical terms and "don't confuse" |
| 10.2 | Go cheat sheet | syntax, concurrency, commands |
| 10.3 | Stack map | market requirement → chapter → artifact |
| 10.4 | Market analysis | jobs and salary ranges, snapshot 04.12.2026 |
| 10.5 | Mission and boundaries | why the book exists and what it doesn't cover |
| 10.6 | Site guide | navigation, progress, mobile version, deployment |

### 3.12. Section XI — Knowledge check

| § | Document | Content |
|---|---|---|
| 11.1 | Final test | 24 questions, 3 per chapter, with explanations |
| 11.2 | PostgreSQL test | 18 questions across six blocks |
| 11.3 | Q&A | 34 answers: Go, SQL, Kafka, gRPC, K8s, fintech, observability, TLS, RAG, career |
| 11.4 | Mock interviews | 45 minutes after every two chapters; from chapter 05 — in English |

### 3.13. Appendices

| § | Appendix | Content |
|---|---|---|
| A | Research notes | evidence base: Go, HTTP, PostgreSQL, Kafka, K8s, fintech, observability, TLS, RAG, career |
| B | Learning records | what has actually been learned, date, proof |
| C | Deployment and checks | GitHub Pages, Actions, post-publish checks |
| D | Content audit | factual corrections, gaps, backlog |

## 4. Time budget

| Chapter | Theory | Practice (milestones) | Total |
|---|---:|---:|---:|
| 00 Route | 0.5 h | 2 h | 2.5 h |
| 01 TaskFlow | 1.5 h | 50 h | 51.5 h |
| 02 Pulse | 1.5 h | 48 h | 49.5 h |
| 03 Mesh | 1.5 h | 54 h | 55.5 h |
| 04 Ledger | 1.5 h | 56 h | 57.5 h |
| 05 Beacon | 1.5 h | 50 h | 51.5 h |
| 06 Operator | 1.5 h | 54 h | 55.5 h |
| 07 Gate | 1.5 h | 57 h | 58.5 h |
| 08 Sage | 2 h | 60 h | 62 h |
| IX PostgreSQL | 2 h | 22–34 h | 24–36 h |
| X–XI Reference and tests | 3 h | 4 h | 7 h |
| **Total** | **~18 h** | **457–469 h** | **475–487 h** |

Reading time is computed with the formula `words / 200 + 0.5 × code_blocks` and generated by the `scripts/build_reading_time.py` script; the table is `docs/READING-TIME.md`.

## 5. Reading order and routes

```mermaid
graph LR
    G00[00 Route] --> G01[01 TaskFlow]
    G01 --> G02[02 Pulse]
    G02 --> G03[03 Mesh]
    G03 --> G04[04 Ledger]
    G04 --> G05[05 Beacon]
    G05 --> G06[06 Operator]
    G06 --> G07[07 Gate]
    G07 --> G08[08 Sage]
    PG[IX PostgreSQL] -.-> G01
    PG -.-> G04
    PG -.-> G08
```

| Route | Composition | When to choose |
|---|---|---|
| Full | 00 → 01 → 02 → 03 → 04 → 05 → 06 → 07 → 08 + IX | remote abroad goal, 6–9 months |
| Core in 3 months | 00 → 01 → IX → 04 → 05 | fast entry to middle-level interviews |
| Platform | 00 → 01 → 03 → 06 → 07 | infrastructure and platform roles |
| Capstone | 00 → 01 → 02 → 08 (with returns to 04, 05) | AI/LLM direction |

## 6. Traceability "market requirement → chapter → artifact"

| Requirement | Chapter | Proof artifact |
|---|---|---|
| Go, `net/http`, tests | 01 | API with tests and CI |
| PostgreSQL, transactions | 01, 04, IX | schema, `EXPLAIN`, reconciliation report |
| Kafka, event-driven | 02 | pipeline without losses or duplicates |
| Docker, CI/CD | 01, 06 | image + green workflow |
| gRPC, protobuf | 03 | contract + gateway |
| Kubernetes, Helm | 03, 06 | three services in `kind`, chart |
| Terraform, GitOps | 06 | IaC + Argo CD |
| Observability, SLO | 05 | p99 chart, burn-rate alert |
| Fintech, anti-fraud | 04 | ledger and reconciliation |
| TLS, PKI, proxy | 07 | mTLS gateway |
| RAG, vector search | 08 | recall@k on a golden set |

## 7. Book file structure

```text
BOOK_CONTEXT.md              # rules, stack, glossary, architecture (source of truth)
OUTLINE.md                   # this file: skeleton and table of contents
MISSION.md                   # goal and boundaries
GLOSSARY.md                  # canonical terms
docs/STYLE-GUIDE.md          # theory section contract
docs/CONCEPT-MAP.md          # topic map and depth
docs/INDEX.md                # documentation entry point
chapters/00-route/           # front matter and chapter 00
chapters/NN-slug/            # chapter: text.md, assets/, quiz.md
projects/NN-slug/PROJECT.md  # canonical chapter text (theory + plan)
lessons/NNNN-*.html          # briefings and tests
reference/                   # reference, stack map, research notes
postgresql/                  # section IX
scripts/                     # HTML build, glossary, reading time, link checks
```

Rule: `PROJECT.md` is the canonical Markdown of the chapter; `theory.html` and `plan.html` are generated. Edits go into Markdown, HTML is rebuilt.

## 8. Readiness status

| Block | Theory | Plan | HTML | Quiz | Audit |
|---|---|---|---|---|---|
| 00 Route | ✅ | — | ✅ | — | ✅ |
| 01 TaskFlow | ✅ | ✅ | ✅ | ✅ | ✅ |
| 02 Pulse | ✅ | ✅ | ✅ | ✅ | ✅ |
| 03 Mesh | ✅ | ✅ | ✅ | ✅ | ✅ |
| 04 Ledger | ✅ | ✅ | ✅ | ✅ | ✅ |
| 05 Beacon | ✅ | ✅ | ✅ | ✅ | ✅ |
| 06 Operator | ✅ | ✅ | ✅ | ✅ | ✅ |
| 07 Gate | ✅ | ✅ | ✅ | ✅ | ✅ |
| 08 Sage | ✅ | ✅ | ✅ | ✅ | ✅ |
| IX PostgreSQL | ✅ | — | ✅ | ✅ | ✅ |
| X Reference | ✅ | — | ✅ | — | ✅ |
| XI Tests and Q&A | ✅ | — | ✅ | ✅ | ✅ |

Open book tasks: unify the stack version per `BOOK_CONTEXT.md` §2.1 (pgx, Helm, Argo CD, k6, ClickHouse), fix links to `pgx v5.13.0`, review chapters 02–08 for compliance with the §3.x contract.
