# CONCEPT-MAP: Topics, Concepts, and Theoretical Foundations

**Date:** 08.12.2026
**Phase:** 1 (map of topics and theoretical foundations).
**Purpose:** show where each topic is explained, how deeply, what is a
prerequisite, and where gaps remain.

## 1. Depth Scale

| Score | Meaning |
|---|---|
| 0 | The topic is absent. |
| 1 | Mentioned without explanation. |
| 2 | Basic explanation, sufficient to get started. |
| 3 | Working theory: mechanics, examples, trade-offs, failure modes. |
| 4 | Deep theory: internals, comparisons, sources, edge cases. |

Currently **no topic reaches 4**: this is the honest level of the course. The goal of Phase 5 is to bring
key topics to 4, not to inflate everything.

## 2. Topic Map

### 2.1. Go: Language, Concurrency, Runtime

| Concept | Where Explained | Depth | Prerequisites |
|---|---|---:|---|
| `context`, cancellation, deadlines | 01 §3.2, 3.3 | 3 | basic goroutine |
| `errors`, `%w`, `Is/As/Join` | 01 §3.3 | 3 | interfaces |
| `net/http`, middleware, shutdown | 01 §3.2 | 4 | HTTP |
| `log/slog`, `Handler`, `Record`, `LogValuer` | 01 §3.10 | 4 | interfaces |
| GC, `GOGC`, `GOMEMLIMIT` | 05 §3.4, 3.10 | 3 | memory, allocations |
| Escape analysis, allocations | 05 §3.3 | 3 | pointers |
| GMP, `GOMAXPROCS` | research 01 | 2 | goroutines |
| Channels, `select` | glossary, research 01 | 1 | goroutines |
| `sync`, `atomic`, memory model | research 01 | 2 | concurrency |
| `errgroup`, `singleflight` | glossary | 1 | goroutines |
| Generics | — | 0 | interfaces |

**Gaps:** channels/`select`/`sync` have no dedicated section; generics are not explained.
**Projects:** 01 (basics), 05 (performance).

### 2.2. HTTP/REST and API Reliability

| Concept | Where Explained | Depth | Prerequisites |
|---|---|---:|---|
| Methods, safe/idempotent, status codes | 01 §3.2 | 3 | HTTP |
| Timeouts, shutdown | 01 §3.2 | 3 | `net/http` |
| `ETag`/`If-Match` | 01 §3.2 | 3 | HTTP |
| Idempotency, retry | 01 §3.6 | 3 | HTTP, DB |
| Rate limit | 01 §3.6, 07 §3.5 | 3 | Redis/memory |
| Middleware/recovery, request ID | 01 §3.2 | 4 | `net/http` |
| Graceful shutdown, K8s/Compose budget | 01 §3.2 | 4 | `net/http`, signals |
| JWT, refresh, RBAC, tenant isolation | 01 §3.9 | 4 | HTTP, crypto |
| Docker Compose, GitHub Actions | 01 §3.7 | 3 | Docker, CI |
| HTTP/2, flow control | research 02 | 2 | HTTP |
| SSE/WebSocket | 07 §3.4 | 2 | streaming |
| CORS/CSRF/security headers | research 02, 07 §3.5 | 2 | HTTP |

**Gaps:** HTTP/3/QUIC, CORS/CSRF specifics, Problem Details (RFC 9457) as a contract.
**Projects:** 01 (primary), 07 (proxy).

### 2.3. PostgreSQL, SQL, Transactions

| Concept | Where Explained | Depth | Prerequisites |
|---|---|---:|---|
| Schema, indexes, keyset | 01 §3.4 | 3 | SQL |
| MVCC, VACUUM | 01 §3.4, research 03 | 3 | transactions |
| Isolation RC/RR/Serializable, SSI | 01 §3.4, 04 §3.3 | 3 | MVCC |
| Locks, deadlocks | 04 §3.4, 04 §3.10 | 3 | transactions |
| `EXPLAIN (ANALYZE, BUFFERS)` | 01 §3.4 | 3 | indexes |
| `pgxpool`/`database/sql` pool | 01 §3.4 | 3 | Go, DB |
| Partitioning, replication | — | 0 | DB |
| Logical decoding/CDC | 02 §3.3 | 1 | WAL |

**Gaps:** partitioning, replication, logical decoding, `pg_stat_statements` as practice.
**Projects:** 01, 04; 02/03/05/08 use SQL.

### 2.4. Kafka, Event-Driven, Redis, ClickHouse

| Concept | Where Explained | Depth | Prerequisites |
|---|---|---:|---|
| Log, partitions, offset | 02 §3.1 | 3 | brokers |
| Consumer groups, rebalance | 02 §3.1, 3.9 | 3 | partitions |
| ISR, `acks`, `min.insync.replicas` | 02 §3.9 | 3 | replication |
| Idempotent producer, transactions | 02 §3.9 | 3 | producer/consumer |
| Outbox, `SKIP LOCKED` | 02 §3.3 | 3 | DB, Kafka |
| DLQ, retry, backpressure | 02 §3.4 | 3 | consumer |
| Redis cache/TTL/lock/rate limit | 02 §3.5 | 3 | Redis |
| ClickHouse MergeTree/MV | 02 §3.6 | 3 | OLAP |
| Schema registry | 02 §3.9 | 2 | Avro/Protobuf |
| CDC/Debezium | 02 §3.3 | 1 | WAL |
| Kafka Streams | — | 0 | Kafka |

**Gaps:** CDC, Kafka Streams, replay/DLQ procedures, schema evolution.
**Projects:** 02 (primary), 04 (outbox), 08 (ingest).

### 2.5. gRPC/protobuf, Kubernetes, Helm, Terraform, GitOps

| Concept | Where Explained | Depth | Prerequisites |
|---|---|---:|---|
| proto3, reserved, compatibility | 03 §3.1 | 3 | IDL |
| gRPC unary/streaming, deadlines | 03 §3.2 | 3 | HTTP/2 |
| Interceptors, health, graceful stop | 03 §3.2 | 3 | gRPC |
| Service discovery, headless, retry | 03 §3.3–3.4, 3.9 | 3 | K8s |
| HTTP/2 limits, resolver/balancer | 03 §3.9 | 3 | gRPC |
| K8s probes, resources, HPA, PDB | 03 §3.6 | 3 | containers |
| EndpointSlice, NetworkPolicy, QoS | 03 §3.9 | 2 | K8s |
| controller-runtime, CRD, finalizers | 06 §3.1–3.4 | 3 | K8s API |
| SSA, conversion, CEL, envtest | 06 §3.10 | 2 | CRD |
| Helm, Terraform, Argo CD | 06 §3.6–3.8, 3.10 | 3 | K8s/IaC |

**Gaps:** conversion webhook practice, CEL, envtest, ApplicationSet, multi-cluster.
**Projects:** 03, 06; 08 (Helm).

### 2.6. Fintech: Ledger, Isolation, Anti-Fraud

| Concept | Where Explained | Depth | Prerequisites |
|---|---|---:|---|
| Money, minor units | 04 §3.1, 3.10 | 3 | types |
| ISO 4217 exponents | 04 §3.10 | 3 | currencies |
| Double-entry, invariants | 04 §3.2 | 3 | DB |
| Isolation, write skew, SSI | 04 §3.3, 3.10 | 3 | PostgreSQL |
| Locks, deadlocks | 04 §3.4, 3.10 | 3 | PostgreSQL |
| Idempotency | 04 §3.5 | 3 | HTTP/DB |
| Reconciliation, compensations | 04 §3.6 | 3 | ledger |
| Anti-fraud | 04 §3.7 | 2 | rules/Redis |
| Chart of accounts, suspense | 04 §3.10 | 2 | accounting |
| AML/KYC, PCI/PSD2 | research 06 | 1 | regulation |

**Gaps:** AML/KYC, PCI/PSD2, FX, chargeback processes.
**Projects:** 04.

### 2.7. Observability, SRE, Performance

| Concept | Where Explained | Depth | Prerequisites |
|---|---|---:|---|
| Benchmarks, `benchstat` | 05 §3.1 | 3 | Go testing |
| pprof, profiles | 05 §3.2 | 3 | runtime |
| Allocations, escape analysis | 05 §3.3 | 3 | memory |
| GC, `GOMEMLIMIT` | 05 §3.4, 3.10 | 3 | runtime |
| Goroutine leaks | 05 §3.5 | 3 | goroutines |
| k6, load testing | 05 §3.6, 3.10 | 3 | HTTP |
| SLI/SLO, error budget | 05 §3.7, 3.10 | 3 | metrics |
| Burn rate | 05 §3.10 | 3 | SLO |
| Prometheus histogram | 05 §3.10 | 3 | metrics |
| OTel, sampling | 05 §3.8, 3.10 | 3 | traces |
| `runtime/metrics`, `runtime/trace` | 05 §3.10 | 2 | runtime |

**Gaps:** native histograms, tail sampling, observability costs.
**Projects:** 05 (primary), 02/03/07/08.

### 2.8. TLS/PKI, Networking, Linux, eBPF

| Concept | Where Explained | Depth | Prerequisites |
|---|---|---:|---|
| TLS 1.3 handshake | 07 §3.1 | 3 | cryptography |
| Certificates, SAN, SNI, ALPN | 07 §3.1 | 3 | TLS |
| mTLS, revocation | 07 §3.2 | 3 | PKI |
| `crypto/tls`, `x509` | 07 §3.3, 3.10 | 3 | Go |
| Reverse proxy, timeouts | 07 §3.4 | 3 | HTTP |
| Rate limit, breaker, pooling | 07 §3.5–3.6 | 3 | HTTP |
| Hot reload, Linux tools | 07 §3.7 | 3 | Linux |
| eBPF | 07 §3.8, 3.10 | 2 | kernel |
| CT/OCSP/ECH, SPIFFE/HSM | 07 §3.10 | 2 | PKI |
| QUIC/HTTP3 | — | 0 | networking |

**Gaps:** QUIC/HTTP3, SPIFFE/SPIRE practice, HSM/KMS.
**Projects:** 07 (primary), 03/06.

### 2.9. RAG/LLM, Vector Search, Eval

| Concept | Where Explained | Depth | Prerequisites |
|---|---|---:|---|
| RAG pipeline | 08 §3.1 | 3 | LLM/search |
| Ingestion, metadata | 08 §3.2 | 3 | parsing |
| Chunking | 08 §3.3 | 3 | text |
| Embeddings, distance | 08 §3.4 | 3 | vectors |
| pgvector, HNSW/IVFFlat | 08 §3.5 | 3 | PostgreSQL |
| Hybrid, BM25, RRF | 08 §3.6, 3.12 | 3 | search |
| Rerank | 08 §3.6, 3.12 | 3 | models |
| Citations, refusal, injection | 08 §3.7, 3.12 | 3 | LLM |
| Eval, recall/precision/nDCG | 08 §3.8, 3.12 | 3 | metrics |
| Multi-tenancy/ACL | 08 §3.12 | 2 | pgvector |
| Agentic/graph RAG | — | 0 | RAG |

**Gaps:** agentic/graph RAG, multi-tenancy practice, human eval.
**Projects:** 08.

### 2.10. Learning Science and Career

| Concept | Where Explained | Depth | Prerequisites |
|---|---|---:|---|
| Retrieval practice | lessons, quiz, `docs/STYLE-GUIDE` | 2 | — |
| Spacing/interleaving | lessons, plan | 1 | retrieval |
| ZPD | `teach`, notes | 1 | — |
| CEFR/English | `RESOURCES`, lessons | 2 | — |
| Mock interviews | plan, lessons | 2 | projects |
| STAR/system design | `RESOURCES`, research 10 | 2 | — |

**Gaps:** explicit spaced-repetition schedule, mock interview rubric, week-by-week English track.
**Projects:** all.

## 3. Topic × Project Matrix

| Topic | 01 | 02 | 03 | 04 | 05 | 06 | 07 | 08 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Go/runtime | 3 | 2 | 2 | 2 | 3 | 2 | 2 | 2 |
| HTTP/API | 3 | 2 | 2 | 1 | 2 | 0 | 3 | 2 |
| PostgreSQL | 3 | 2 | 1 | 3 | 2 | 0 | 0 | 2 |
| Kafka/events | 0 | 3 | 0 | 1 | 0 | 0 | 0 | 1 |
| gRPC/K8s | 0 | 0 | 3 | 0 | 0 | 3 | 0 | 1 |
| Fintech | 0 | 0 | 0 | 3 | 0 | 0 | 0 | 0 |
| Observability | 1 | 2 | 2 | 1 | 3 | 1 | 2 | 2 |
| TLS/PKI | 0 | 0 | 1 | 0 | 0 | 1 | 3 | 0 |
| RAG/LLM | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 3 |
| Learning design | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |

## 4. Gap Matrix

| Type | Where | What to Do |
|---|---|---|
| **Missing** | Generics, partitioning/replication, Kafka Streams, QUIC/HTTP3, agentic/graph RAG | Phase 5: add an overview or explicitly mark as out of scope. |
| **Shallow** | Channels/`select`/`sync`, CDC, AML/KYC, native histograms, SPIFFE/HSM, multi-tenancy | Phase 5: add mechanics and failure modes. |
| **Duplicated** | Outbox (02/04), idempotency (01/04), SLO (05/07) | Keep one canonical section + links. |
| **Contradictory** | None apparent after P0/P1; eBPF/franz-go/pgvector fixed | Check during every research pass. |

## 5. Prerequisites

```text
01 TaskFlow
 ├── 02 Pulse        (HTTP, DB, tests)
 ├── 03 Mesh         (HTTP, DB, Docker)
 │    └── 06 Operator (K8s, gRPC, CI)
 │         └── 07 Gate (TLS, proxy, Linux)
 ├── 04 Ledger       (DB, transactions)
 │    └── 08 Sage    (DB, Kafka, observability)
 └── 05 Beacon       (Go, HTTP, DB)
      └── 07/08      (profiling, SLO)
```

## 6. Phase 5 Priorities

1. **01 TaskFlow** — ✅ rewritten.
2. **02 Pulse** — ✅ rewritten (§3.1–3.9).
3. **03 Mesh** — ✅ rewritten (§3.1–3.9).
4. **04 Ledger** — ✅ rewritten (§3.1–3.10).
5. **05 Beacon** — ✅ rewritten (§3.1–3.10).
6. **06 Operator** — ✅ rewritten (§3.1–3.10).
7. **07 Gate** — ✅ rewritten (§3.1–3.10).
8. **08 Sage** — ✅ rewritten (§3.1–3.12).

**Phase 5 is complete.** Next is Phase 6: lessons, references, quiz, and Q&A.

## 7. Topic Readiness Criterion

A topic is considered complete if its section contains:

- mental model;
- mechanics;
- worked example;
- failure modes;
- trade-offs;
- "Check Yourself";
- 1–3 primary sources.

Currently this is fulfilled for project 01 and for the new deep-dive sections of 02–08. For the old sections
of 02–08, this is a Phase 5 task.
