# Research notes: the course's evidence base

**Date:** 08.12.2026
**Status:** Phase 1 (P1), in progress.
**Rule:** primary sources only — specifications, official documentation, source code, RFCs, papers.
Each note records: the question, the fact, the link, implications for projects, misconceptions, and open questions.

The notes are not learning material. They exist to:
1. verify claims before rewriting the theory;
2. preserve "before → after → why";
3. avoid bringing unverified numbers and versions into the course.

## Tracks

| File | Topic | Projects | Status |
|---|---|---|---|
| `01-go-runtime.md` | Go, runtime, GC, memory, context, errors, HTTP, SQL pool | 01, 05 | applied to 01 |
| `02-http-api.md` | HTTP semantics, caching, idempotency, timeouts, security | 01, 07 | applied to 01 |
| `03-postgresql.md` | MVCC, isolation, locks, indexes, EXPLAIN, keyset, migrations | 01, 04 | applied to 01 |
| `04-kafka-events.md` | Kafka, outbox, delivery, rebalance | 02 | applied to 02 |
| `05-grpc-k8s.md` | gRPC, protobuf, Kubernetes, operators | 03, 06 | applied to 03/06 |
| `06-fintech-ledger.md` | Money, double-entry, reconciliation, anti-fraud | 04 | applied to 04 |
| `07-observability-sre.md` | SLO, metrics, traces, pprof, k6 | 05 | applied to 05 |
| `08-tls-pki-network.md` | TLS, PKI, mTLS, proxies, Linux, eBPF | 07 | applied to 07 |
| `09-rag-llm.md` | RAG, pgvector, hybrid search, eval | 08 | applied to 08 |
| `10-learning-career.md` | Retrieval practice, CEFR, interviews | all | applied to lessons/plan |
| `11-auth-jwt.md` | JWT, claims, HS256/RS256, refresh, revocation | 01, 03, 07 | applied to 01 |
| `12-infra-ci.md` | Compose, PostgreSQL in a container, GitHub Actions | 01, 02, 04, 06 | applied to 01 |

## Learning materials

- [`postgresql/`](postgresql/README.md) — a separate lecture course on PostgreSQL for Go backends:
  six blocks (SQL, DDL, transactions, idempotency/outbox, performance/MVCC, Go stack),
  practice on a training schema, a cheatsheet, and verified primary sources. It does not replace the research note
  `03-postgresql.md`, but expands it into exercises.
- [PostgreSQL HTML section](../../postgresql/index.html) — the same program on the site: navigation by
  blocks, a practice tracker, cheatsheet search, and an 18-question test. Built by
  `python3 scripts/build_postgresql.py`.

## How to update

1. Find a primary source (specification, docs, source, RFC).
2. Record the fact and the link; if the fact depends on a version — specify the version and date.
3. Add an implication for a specific project.
4. Mark whether a claim is an opinion or a simplification.
5. Update `RESOURCES.md` and `GLOSSARY.md` if a new term appears.
