# DOC-AUDIT: theory and documentation of Middle Go

**Date:** 08.12.2026
**Scope:** `projects/*/PROJECT.md` §3, `projects/*/theory.html`, `lessons/*.html`,
`reference/*.html`, top-level `.md` files.
**Method:** inventory, automated checks of links/anchors/HTML/JS, building theories in an isolated
copy, verification of key claims against primary sources, content audit of theory sections.
**Skills:** `research` (primary sources), `research-paper-writing` (readability criteria and
claim-evidence), `karpathy-guidelines` (minimal surgical edits and verifiable criteria).
`teach` from an early version of the audit is absent in the current directory: its role is covered by
[`STYLE-GUIDE.md`](./STYLE-GUIDE.md) and [`AI-WORKFLOW.md`](./AI-WORKFLOW.md).
**Status:** Phase 0 completed. No changes were made to the documentation except for this report.
**Note:** inventory and metrics are a snapshot before P0 fixes. New files (`plan.html`,
`reference/market.html`, `reference/mission.html`, `docs/STYLE-GUIDE.md`) and changes are listed
in `CONTENT-AUDIT.md`.

---

## 1. Executive summary

1. **Theory is a summary, not a complete theory.** 8 projects, 71 sections, **8,187 words**.
   An average section is **115 words**, median — 110, minimum — 39, maximum — 333.
   Theory accounts for ~12% of all documentation; the rest is plans, lessons, market, and references.
2. **Building theories 02–08 is healthy:** `theory.html` files are in sync with `PROJECT.md` §3, and re-running
   `build_theory.py` does not change files (idempotent).
3. **Theory 01 is manual and not covered by the build:** `theory.html` contains text that is not in `PROJECT.md`
   (for example, a Dockerfile example and interview inserts). Two sources of truth diverge.
4. **Critical for the site:** many links lead to `PROJECT.md` and other `.md` files. GitHub Pages serves
   Markdown as text, so the user leaves the styled page for a raw file.
5. **Factual errors/risks:** Go 1.26 is listed as current (as of 08.12.2026 the current version is **1.27.4**);
   `MaxPollRecords` is attributed to franz-go as an option (in franz-go it is the method `PollRecords(ctx, N)`);
   eBPF versions (4.19/5.2) are not confirmed by the `cilium/ebpf` README; pgvector needs clarification of
   0.8.x vs 1.0 behavior.
6. **Glossary diverges:** `GLOSSARY.md` — 23 terms, `reference/glossary.html` — 27;
   another ~26 used terms are not defined (HNSW, BM25, RRF, MVCC, error budget, finalizer,
   webhook, eBPF, prompt injection, recall@k, faithfulness, leader election, SSA, WAL, DLQ, etc.).
7. **No docs-CI:** the workflow only deploys the site; building theories, links, HTML, and Markdown are not checked.
8. **Good foundation:** 0 broken internal links, every page except `index.html` has `h1`,
   `lang`, `viewport`; there are no duplicate `id` values; print CSS is present; JS passes `node --check`.

---

## 2. Scope, method, and scale

### 2.1. What was checked

- All `.md`, `.html`, `.js`, `.css`, `.py`, `.yml` files in the repository (excluding `.git`).
- Internal links and anchors.
- HTML structure: `h1`, `h2`, `h3`, `lang`, `viewport`, duplicate `id`s, images without `alt`.
- Markdown: headings, code fences, tables, duplicate paragraphs.
- Build: `python3 scripts/build_theory.py` in a repository copy, re-run, diff.
- JS: `node --check` for all `assets/*.js`.
- Facts: Go, PostgreSQL, pgvector, franz-go, PostgreSQL FTS, eBPF.
- Content: volume and topic coverage for each project.

### 2.2. Severity scale

| Level | Meaning |
|---|---|
| **Critical** | Breaks learning or the site; fix before rewriting theory. |
| **Major** | Significantly reduces completeness/accuracy; fix in Phase 2/5. |
| **Minor** | Polish, accessibility, convenience; can be done later. |

### 2.3. Topic depth scale

| Score | Meaning |
|---|---|
| 0 | Topic is absent. |
| 1 | Mention without explanation. |
| 2 | Basic explanation, enough to start. |
| 3 | Working theory: mechanics, examples, trade-offs. |
| 4 | Deep theory: internals, failure modes, sources, comparisons. |

**Important:** the matrix below is the auditor's assessment based on the text, not exact science. It is needed to prioritize
research and rewriting.

---

## 3. Baseline metrics

### 3.1. Documentation by category

| Category | Files | Words | ~Reading (200 wpm) | Comment |
|---|---:|---:|---:|---|
| Top-level `.md` files | 8 | 8,519 | 42.6 min | README, MISSION, NOTES, GLOSSARY, RESOURCES, DEPLOY, CONTENT-AUDIT, market |
| Learning records | 2 | 242 | 1.2 min | Short, follow the format |
| `projects/*/PROJECT.md` | 8 | 16,034 | 80.2 min | M0–M6 plans are strong, theory — ~8,187 words |
| `projects/*/README.md` | 8 | 1,327 | 6.6 min | Short, status/launch |
| `lessons/*.html` | 11 | 16,831 | 84.2 min | Briefings, test, Q&A |
| `reference/*.html` | 4 | 4,703 | 23.5 min | Glossary, cheat sheet, stack, guide |
| `projects/*/theory.html` | 8 | 19,307 | 96.5 min | HTML versions of theory; 01 is manual |
| `index.html` | 1 | 44 | 0.2 min | Redirect |

**Total:** ~67,000 words. This is a large course, but theory is the smaller part of it.

### 3.2. Theory by project

| Project | Sections | Theory words | Avg words/section | Sources | Comment |
|---|---:|---:|---:|---:|---|
| 01 TaskFlow | 8 | 1,392 | 174 | 7 | Largest; has a 333-word PostgreSQL section |
| 02 Pulse | 8 | 963 | 120 | 7 | Kafka/outbox/Redis/ClickHouse |
| 03 Mesh | 8 | 914 | 114 | 6 | gRPC/K8s/Helm |
| 04 Ledger | 9 | 1,234 | 137 | 7 | Double-entry/isolation/antifraud |
| 05 Beacon | 9 | 856 | 95 | 8 | pprof/GC/k6/SLO |
| 06 Operator | 9 | 892 | 99 | 7 | reconcile/CRD/Terraform/GitOps |
| 07 Gate | 9 | 925 | 103 | 8 | TLS/PKI/proxy/Linux/eBPF |
| 08 Sage | 11 | 1,011 | 92 | 8 | RAG/pgvector/hybrid/eval |
| **Total** | **71** | **8,187** | **115** | **58** | Median 110; min 39; max 333 |

**Shortest sections (39–64 words):**

- 02 §3.7 "Pipeline observability" — 39
- 06 §3.6 "Helm: packaging the operator" — 39
- 08 §3.10 "Go and Python: boundaries" — 42
- 03 §3.5 "Observability between services" — 45
- 08 §3.9 "Observability and cost" — 45
- 05 §3.8 "Traces and logs" — 47
- 06 §3.8 "GitOps and CI/CD" — 54
- 08 §3.1 "RAG as a pipeline" — 58
- 05 §3.5 "Goroutine leaks" — 60
- 03 §3.7 "Helm and the local cluster" — 62
- 05 §3.9 "Optimization method" — 62
- 07 §3.8 "eBPF: overview and boundaries" — 62
- 06 §3.5 "Webhooks and RBAC" — 64
- 08 §3.2 "Ingestion and parsing" — 64
- 01 §3.7 "Docker and CI" — 73

This is not necessarily bad: overview sections can be short. But for topics that need mechanics
(Kafka ISR, PostgreSQL MVCC, GC, eBPF, RAG eval), 40–60 words is not enough.

### 3.3. HTML/JS baseline

| Check | Result |
|---|---|
| HTML pages | 23 |
| Exactly one `h1` | 22/23; exception — `index.html` (redirect) |
| `lang="ru"` | 23/23 |
| `viewport` | 22/23; missing in `index.html` |
| Duplicate `id`s | 0 |
| Images without `alt` | 0 (no images) |
| Navigation | 7 links on all pages except `index.html` |
| Print CSS | present (`assets/course.css:959`) |
| `:focus`/`:focus-visible` | 5 rules |
| Dark theme | no (not required) |
| JS `node --check` | 6/6 OK |
| `localStorage` | wrapped in `try/catch`; progress schema `version: 1` |
| XSS risk in JS | none explicit: data for `innerHTML` is internal; Q&A search uses `textContent` |

---

## 4. Topic and theory foundation matrix

### 4.1. Topic × project matrix

| Topic | 01 | 02 | 03 | 04 | 05 | 06 | 07 | 08 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Go: language, concurrency, runtime | 3 | 2 | 2 | 2 | 3 | 2 | 2 | 2 |
| HTTP/REST and API reliability | 3 | 2 | 2 | 1 | 2 | 0 | 3 | 2 |
| PostgreSQL, SQL, transactions | 3 | 2 | 1 | 3 | 2 | 0 | 0 | 2 |
| Kafka, event-driven, Redis, ClickHouse | 0 | 3 | 0 | 1 | 0 | 0 | 0 | 1 |
| gRPC/protobuf, Kubernetes, Helm | 0 | 0 | 3 | 0 | 0 | 3 | 0 | 1 |
| Fintech: ledger, isolation, antifraud | 0 | 0 | 0 | 3 | 0 | 0 | 0 | 0 |
| Observability/SRE/performance | 1 | 2 | 2 | 1 | 3 | 1 | 2 | 2 |
| TLS/PKI, networking, Linux, eBPF | 0 | 0 | 1 | 0 | 0 | 1 | 3 | 0 |
| RAG/LLM, vector search, eval | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 3 |
| Learning design: mental models, retrieval | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |

**Conclusion:** no topic reaches 4. Many topics are covered by a single project (Kafka — 02, fintech — 04,
TLS — 07, RAG — 08). This is normal for a course, but it means that "complete theory" must either deepen
the core in each project or explicitly reference a neighboring project.

### 4.2. What is already good

- **Structure:** each project has §1 goal, §2 outcomes, §3 theory, §4 plan M0–M6, §5 DoD,
  §6 questions, §7 sources.
- **Practicality:** theory is tied to milestones and acceptance criteria.
- **Trade-offs:** each project has a decision table and a list of common mistakes.
- **Market:** §1 references `go_middle_market.md`; percentages and vacancy quotes.
- **Sources:** 6–8 per project, mostly primary sources.
- **Language:** Russian text, English terms; this matches `MISSION.md` and `NOTES.md`.

### 4.3. What is missing by topic

#### Go: language, concurrency, runtime

**Present:** context, errors, interfaces, `net/http`, tests, pprof, GC, allocations, goroutine leaks.
**Missing/superficial:**

- GMP scheduler: G/M/P, local queues, work-stealing, `GOMAXPROCS`, locks, syscalls.
- Memory model: happens-before, `sync/atomic`, races, `-race`.
- Channels and `select`: buffering, closing, `nil` channels, `default`, fairness, leaks.
- `sync`: `Mutex`, `RWMutex`, `WaitGroup`, `Once`, `Pool`, `Map`, `Cond`, `atomic` types.
- `context`: `WithCancelCause`, `WithoutCancel`, `AfterFunc`, `Cause`, proper patterns.
- `errgroup`, `singleflight`, `semaphore`, `worker pool`, `fan-in/fan-out`, `pipeline`.
- Generics: type parameters, constraints, when not needed.
- Tests: `t.Cleanup`, `t.Parallel` pitfalls, fuzzing, `testing/synctest`, `httptest`, `testcontainers`.
- Modern runtime: `sync.WaitGroup.Go`, `runtime.AddCleanup`, `unique`, `weak`, Green Tea GC
  (verify status in Go 1.27), `GOMEMLIMIT` + `GOGC`.
- `go.mod`/`go.work`, versioning, `toolchain`, `GOFLAGS`, `govulncheck`.

**Projects:** 01 (basics), 05 (performance), the rest use Go without theory.

#### HTTP/REST and API reliability

**Present:** timeouts, graceful shutdown, middleware, errors/codes, idempotency, rate limit, retry,
keyset pagination, `MaxBytesReader`, `DisallowUnknownFields`.
**Missing/superficial:**

- RFC 9110: safe/idempotent methods, 201/202/204, `Location`, `Retry-After`, `Allow`.
- Caching: `ETag`, `If-None-Match`, `If-Match`, `Cache-Control`, `Vary`.
- Content negotiation, `Accept`, `Content-Type`, JSON:API/Problem Details (RFC 9457).
- HTTP/2 and HTTP/3, multiplexing, flow control, `GOAWAY`, keep-alive.
- SSE and WebSocket: timeouts, backpressure, cancellation, `Flusher`.
- Security: CORS, CSRF, security headers, JWT validation (alg, exp, iss, aud, key rotation),
  bcrypt/argon2id parameters, OWASP API Top 10.
- Connection pool: `MaxConns`, `MaxConnLifetime`, `MaxConnIdleTime`, `HealthCheckPeriod`.
- Observability: RED metrics, traces, `traceparent`, logs with request ID.

**Projects:** 01 (primary), 07 (proxy), 02/03/05/08 (use HTTP).

#### PostgreSQL, SQL, transactions

**Present:** schema, indexes, `EXPLAIN`, keyset, N+1, transactions, optimistic locking, migrations,
isolation levels, write skew, locks, deadlocks.
**Missing/superficial:**

- MVCC: row versions, `xmin/xmax`, vacuum, bloat, freeze, `pg_stat_activity`.
- Isolation levels: SSI, `SERIALIZABLE`, read-only deferrable, `40001`/`40P01`/`23505`/`23P01`.
- Lock modes: `FOR UPDATE`, `FOR NO KEY UPDATE`, `FOR SHARE`, `FOR KEY SHARE`,
  `NOWAIT`, `SKIP LOCKED`, `pg_locks`, `lock_timeout`, `deadlock_timeout`.
- Indexes: B-tree, GIN, GiST, BRIN, hash, partial, covering, expression, multicolumn, bloom.
- Planner: cost model, statistics, `EXPLAIN (ANALYZE, BUFFERS)`, `pg_stat_statements`, hints.
- Partitioning, replication, logical decoding, PITR, backup/restore.
- Pool: `pgxpool`, `database/sql`, `MaxConns`, `MinConns`, `MaxConnLifetime`, `MaxConnIdleTime`.
- Migrations: expand/contract, zero-downtime, `CREATE INDEX CONCURRENTLY`, locks.
- `COPY`, batch insert, `unnest`, `ON CONFLICT`, `RETURNING`, CTE, window functions.

**Projects:** 01, 04; 02/03/05/08 use SQL.

#### Kafka, event-driven, Redis, ClickHouse

**Present:** log, partitions, offset, consumer groups, rebalance, at-least-once, exactly-once, outbox,
`SKIP LOCKED`, DLQ, backpressure, Redis cache/lock/rate limit, ClickHouse MergeTree/MV.
**Missing/superficial:**

- Replication: leader/follower, ISR, `min.insync.replicas`, `acks=all`, unclean leader election.
- Producer: `enable.idempotence`, `max.in.flight`, retries, delivery timeout, batching, compression.
- Transactions: `transactional.id`, `read_committed`, `sendOffsetsToTransaction`, EOS.
- Rebalance: eager vs cooperative sticky, static membership, `group.instance.id`, session timeout.
- Offset: `auto.offset.reset`, commit sync/async, `__consumer_offsets`, retention.
- Retention/compaction, tombstones, schema registry compatibility, Avro/Protobuf.
- Lag: `kafka-consumer-groups`, Burrow, exporter, per-partition lag, consumer health.
- Outbox: cleanup/partitioning, ordering, relay scaling, CDC/Debezium, inbox.
- Redis: eviction policies, persistence (RDB/AOF), cluster, hot key, cache stampede/penetration/avalanche,
  Redlock caveats, Lua atomicity.
- ClickHouse: `ORDER BY` vs primary key, `ReplacingMergeTree`, `SummingMergeTree`, projections,
  TTL, `FINAL`, async inserts, deduplication, distributed tables.

**Projects:** 02 (primary), 04 (outbox), 08 (Kafka ingest).

#### gRPC/protobuf, Kubernetes, Helm

**Present:** proto3, reserved, optional/oneof/map, wire compatibility, `buf`, unary/streaming, deadlines,
metadata, status codes, interceptors, health, graceful stop, service discovery, headless, retries,
breaker, bulkhead, load shedding, probes, resources, HPA, PDB, Helm, kind.
**Missing/superficial:**

- HTTP/2: frames, streams, flow control, `MaxConcurrentStreams`, `InitialWindowSize`, keepalive,
  `GOAWAY`.
- gRPC limits: `MaxRecvMsgSize`, `MaxSendMsgSize`, `MaxHeaderListSize`, `MaxConnectionIdle`,
  `MaxConnectionAge`.
- Resolver/balancer API: `pick_first`, `round_robin`, `least_request`, `dns:///`, `passthrough`.
- Retry/hedging policy, `WaitForReady`, `grpc.NewClient` vs `Dial`, `WithBlock`, `WithReturnConnectionError`.
- Error details: `status.WithDetails`, `errdetails`, mapping to HTTP, `grpc-gateway`.
- Protobuf: enum compatibility, `reserved` ranges, `Any`, JSON mapping, `buf lint` rules, `buf breaking`.
- Kubernetes: control plane, informers, workqueue, `EndpointSlice`, `NetworkPolicy`, QoS, eviction,
  `topologySpreadConstraints`, affinity/taints, `Gateway API`, RBAC, `PodSecurity`.
- Helm: hooks, CRD install order, `values.schema.json`, dependencies, OCI, `helm diff`, `helmfile`.

**Projects:** 03, 06; 08 (Helm deployment).

#### Fintech: ledger, isolation, antifraud

**Present:** minor units, double-entry, invariants, compensating transactions, isolation, write skew, locks,
idempotency, reconciliation, audit, antifraud, ClickHouse.
**Missing/superficial:**

- ISO 4217 exponents: not all currencies have 2 digits (JPY — 0, KWD — 3); the "kopecks/cents" rule is a simplification.
- `int64` overflow, `math/big`, `numeric`, FX rates and rounding.
- Chart of accounts, account types, normal balance, trial balance, subledger, period close.
- Suspense accounts, chargebacks, refunds, partial captures, holds, settlement.
- PostgreSQL SSI, lock modes, `pg_locks`, `23P01` exclusion constraints, `SERIALIZABLE` retry.
- Concurrent idempotency: two identical keys at once, `ON CONFLICT` race, key TTL.
- Saga/TCC/2PC, outbox/inbox, exactly-once effects, three-way reconciliation.
- AML/KYC, sanctions screening, PCI DSS, PSD2/SCA, fraud model risk, false positives.
- Audit log: tamper-evident, hash chain, retention, GDPR vs financial retention, PII.

**Projects:** 04.

#### Observability/SRE/performance

**Present:** benchmarks, pprof, allocations, escape analysis, GC, `GOMEMLIMIT`, goroutine leaks, k6,
SLO/SLI/error budget, burn rate, RED/USE, Prometheus, OTel, traces/logs.
**Missing/superficial:**

- `testing.B`: `RunParallel`, `SetBytes`, `StopTimer`, `Cleanup`, `-benchtime`, `-count`, `-cpu`.
- pprof: `-diff_base`, `-base`, `-peek`, `-list`, `-weblist`, `-traces`, `-inuse_space` vs `-alloc_space`,
  labels (`pprof.Do`), `runtime/trace`, `go tool trace`, `GODEBUG`.
- `runtime/metrics`, `debug.SetGCPercent`, `debug.SetMemoryLimit`, `GOMEMLIMIT` + `GOGC`,
  Green Tea GC (verify status), `arena`/`unique`/`weak`.
- k6: executors (`ramping-arrival-rate`, `constant-vus`, `shared-iterations`), thresholds, tags,
  `handleSummary`, `xk6`, DNS/TLS/HTTP2.
- Prometheus: histogram buckets, `histogram_quantile` caveats, native histograms, exemplars,
  `rate` vs `irate`, `increase` extrapolation, cardinality, staleness.
- SLO: SLI spec (good events / valid events), error budget policy, multiwindow burn-rate math,
  SLO for dependencies.
- OTel: `TracerProvider`, `BatchSpanProcessor`, `Resource`, semantic conventions, head/tail sampling,
  baggage, log correlation.
- Cost: cardinality, retention, sampling, log volume, trace storage.

**Projects:** 05 (primary), 02/03/07/08 (partially).

#### TLS/PKI, networking, Linux, eBPF

**Present:** TLS 1.3 handshake, certificates, SAN, SNI, ALPN, 0-RTT, mTLS, revocation, `crypto/tls`,
ReverseProxy, rate limit, circuit breaker, hot reload, Linux tools, eBPF overview.
**Missing/superficial:**

- TLS 1.2 vs 1.3: cipher suites, key exchange, forward secrecy, session tickets, 0-RTT replay.
- Certificate Transparency, OCSP stapling, CRL/OCSP, Must-Staple, CAA, ECH.
- `x509`: `VerifyOptions`, `DNSName`, `Intermediates`, `KeyUsages`, `ExtKeyUsage`, `CertPool`.
- `tls.Config`: `MinVersion`, `MaxVersion`, `CipherSuites`, `CurvePreferences`, `NextProtos`,
  `GetCertificate`, `GetConfigForClient`, `VerifyConnection`, `VerifyPeerCertificate`, `ClientAuth`,
  `ClientCAs`, `RootCAs`, `SessionTicketsDisabled`, `KeyLogWriter`.
- PKI: path length, name constraints, policy constraints, key usage, CSR, ACME, cert-manager,
  step-ca, Vault, SPIFFE/SPIRE, HSM/KMS, key storage.
- HTTP/2 settings, `http.Transport` defaults, `MaxIdleConnsPerHost` (default 2), `ForceAttemptHTTP2`,
  `SO_REUSEPORT`, systemd socket activation, `sd_notify`.
- Linux: `ss`, `tcpdump`, `strace`, `perf`, `bpftrace`, `lsof`, `ulimit`, `sysctl`, `conntrack`,
  `TIME_WAIT`, ephemeral ports.
- eBPF: CO-RE/BTF, `bpf2go`, `cilium/ebpf`, maps, ringbuf, verifier, `CAP_BPF`, kernel requirements.
- OWASP API Top 10 specifics, request smuggling, SSRF, header injection, supply chain, `govulncheck`.

**Projects:** 07 (primary), 03/06 (partially).

#### RAG/LLM, vector search, eval

**Present:** RAG pipeline, ingestion, chunking, embeddings, pgvector, HNSW/IVFFlat, cosine/inner product,
hybrid, BM25, RRF, rerank, citations, refusal, prompt injection, golden set, recall@k, MRR,
faithfulness, LLM-as-judge, cost, SSE, Go/Python boundary.
**Missing/superficial:**

- Eval: precision@k, nDCG, MAP, context precision/recall, answer correctness, groundedness,
  answer relevance, toxicity/bias, human eval, inter-annotator agreement, statistical significance.
- LLM-as-judge: bias, calibration, prompt design, pairwise vs pointwise, cost.
- Query: rewriting, HyDE, multi-query, routing, agentic RAG, graph RAG, conversation memory.
- Chunking: semantic, late chunking, contextual retrieval, parent-child, overlap, token budgets.
- BM25: formula, `k1`/`b`, difference from `ts_rank_cd`, when ParadeDB/OpenSearch is needed.
- RRF: formula, `k`, weighted RRF, normalization.
- Rerank: cross-encoder vs bi-encoder, BGE/Cohere, latency/cost, top-N.
- pgvector: 0.8.x vs 1.0, `hnsw.ef_search` default 40, `hnsw.max_scan_tuples` 20k,
  `hnsw.scan_mem_multiplier` 1, `maintenance_work_mem`, `CREATE INDEX CONCURRENTLY`,
  `halfvec`, binary quantization, filters/iterative scan, partial index, partitioning.
- Multi-tenancy/ACL: tenant filters, document-level access, leakage.
- Ingestion: PDF/OCR/tables, parsing, metadata, dedup, versioning, deletion, GDPR.
- Cost/latency: token budgets, caching, batching, provider outages, fallback, rate limits.

**Projects:** 08.

#### Learning design

**Present:** briefings, quiz, retrieval practice, mock interviews, learning records, "Check yourself" at the end
of some pages.
**Missing/superficial:**

- Mental model at the start of each section.
- Worked example: "here is the input, here is the step, here is the result".
- Failure modes: "what breaks if...".
- Per-section retrieval: 1–2 questions after a section.
- Spacing/interleaving: a repetition plan across projects.
- Explicit prerequisites: what you need to know before a section.
- Complexity and time estimate per section.

---

## 5. Findings

### 5.1. Critical

#### C-01. Outdated Go version

**Evidence:** `projects/01-taskflow/PROJECT.md:306-307`, `reference/go-cheatsheet.html:240,264`,
`CONTENT-AUDIT.md:13`.
**Fact:** according to `https://go.dev/doc/devel/release`, Go 1.27.0 was released on 19.08.2026; the current patch version is
**1.27.4 (10.11.2026)**. Go 1.26.11 is also supported, but is not "current".
**Impact:** Dockerfile/CI examples copy an outdated image; the text contradicts the primary source.
**Action:** update `golang:1.26` → `golang:1.27`, `go-version: "1.26"` → `"1.27"`, the text
"as of December 2026, 1.26+ is current" → "1.27.x"; update the entry in `CONTENT-AUDIT.md`; add
a version policy (pin minor, check at every release).

#### C-02. Theory is too thin for the stated goal

**Evidence:** 71 sections, 8,187 words, average section 115 words; 15 sections are shorter than 75 words;
the shortest are 39–64 words (see §3.2).
**Impact:** the user comes for "complete theory" but gets a summary. Mechanics is especially lacking
in topics where you cannot make a decision without it: Kafka ISR/acks, PostgreSQL MVCC/SSI,
Go runtime/GC, eBPF, RAG eval.
**Action:** introduce a "theory section contract": mental model → mechanics → worked example →
failure modes → trade-offs → check-yourself → sources. Target length — 250–400 words for
key sections; 100–150 for overviews. Do not artificially inflate: better fewer sections,
but complete ones.

#### C-03. Links to raw Markdown on the site

**Evidence:** `lessons/0001-project-taskflow.html:97`, `lessons/0009-knowledge-check.html:64`, etc.,
`projects/02-pulse/theory.html:356`, footers of `theory.html`.
**Impact:** GitHub Pages serves `.md` as text. The user clicks "PROJECT.md §4" and lands
in a raw file without navigation or highlighting. This breaks "readability on the site".
**Action:** generate `plan.html` (full `PROJECT.md`) or include the plan in `theory.html`;
replace links to `.md` with HTML pages; keep Markdown as the canonical source.
Additionally — a docs-index with links to all HTML pages.

#### C-04. Theory 01 is a second source of truth

**Evidence:** `projects/01-taskflow/theory.html` is manual, 2,958 words; `PROJECT.md` §3 — 1,392 words;
comparison showed manual inserts (Dockerfile example, interview phrases, "Practice").
**Impact:** editing `PROJECT.md` does not update the site; `theory.html` can get ahead or fall behind.
**Action:** migrate 01 to `build_theory.py` with metadata in a separate JSON/front matter and
support for additional blocks; or add `--check` that compares key sections
and fails on divergence. Decide what is canonical: Markdown or HTML.

### 5.2. Major

#### M-01. Glossary diverges and does not cover terms

**Evidence:** `GLOSSARY.md` — 23 terms; `reference/glossary.html` — 27; the HTML has
"Goroutine leak", "Idempotent consumer", "GitOps", "Recall@k", `SLO / SLI / error budget`,
which are absent in the MD. Used in theory without definition: HNSW, IVFFlat, BM25, RRF, MVCC,
error budget, finalizer, webhook, eBPF, prompt injection, recall@k, faithfulness, leader election,
SSA, WAL, DLQ, schema registry, consumer lag, select, errgroup, singleflight, hedged request,
circuit breaker, token bucket, fixed window, sliding window.
**Impact:** terminology is inconsistent; a beginner cannot quickly recover the meaning.
**Action:** make `GLOSSARY.md` canonical, expand it to 60–80 terms, generate
`reference/glossary.html`; add "do not confuse with" and links to projects.

#### M-02. `build_theory.py` stores metadata and mutates sources

**Evidence:** `scripts/build_theory.py:26-203` — hardcoded `summary`, `sections`, `code`,
`level`; `ensure_md_link`, `ensure_readme_link`, `update_lesson_link` modify `.md`/`.html`.
**Impact:** editing theory does not update the "Six-line summary"; the build can unexpectedly
change sources; no `--check`.
**Action:** move metadata to `projects/<id>/theory.meta.json` or front matter; generate
the summary from a Markdown block; make the build read-only; add `--check` for CI.

#### M-03. No docs-CI

**Evidence:** `.github/workflows/pages.yml` only deploys; there is no theory build, lint, link check,
or HTML validation.
**Impact:** stale theory, broken links, and HTML regressions will reach the site.
**Action:** add a workflow: `build_theory.py --check`, markdownlint, link checker,
html-validate, `node --check`.

#### M-04. Contradiction in language policy

**Evidence:** `README.md:119` — "English by default: README, commits, and documentation in English";
in fact the documentation is Russian; `MISSION.md:33` and `NOTES.md:12` say "Russian learning text,
English terms/code".
**Impact:** unclear which language to use for new documents.
**Action:** fix the README principle to "Russian learning text + English code/terms/commits";
record it in the style guide; separately decide the language of code comments.

#### M-05. Factual inaccuracies

| Claim | Where | Primary source | What to do |
|---|---|---|---|
| `MaxPollRecords` is a franz-go option | `projects/02-pulse/PROJECT.md:158` | pkg.go.dev: the method `PollRecords(ctx, maxPollRecords)`, not an option; in Java — `max.poll.records` | Rewrite: "`PollRecords(ctx, N)` limits the batch; in Java — `max.poll.records`" |
| eBPF: 4.19+ for kprobe, 5.2+ for CO-RE/BTF | `projects/07-gate/PROJECT.md:205` | `cilium/ebpf` README: >=4.4 should work; CO-RE depends on BTF | Verify with docs, soften, or give an exact link |
| pgvector ≥0.8: enable `hnsw.iterative_scan` | `projects/08-sage/PROJECT.md:164-166` | pgvector README: 0.8.x — enable; 1.0 — enabled by default; `max_scan_tuples` 20k, `scan_mem_multiplier` 1 | Clarify version behavior and defaults |
| PostgreSQL 16 | `projects/01-taskflow/PROJECT.md:346` | PostgreSQL 19 was released on 19.11.2026 | Establish a policy: pin 16 for stability, test 18/19; or update |
| `ts_rank_cd` is not BM25 | `projects/08-sage/PROJECT.md:172` | PostgreSQL docs: cover density | Keep, add a link |
| Go 1.22 `ServeMux` patterns | `projects/01-taskflow/PROJECT.md:119` | Go 1.22 feature | Keep; distinguish from "current Go version" |
| Terraform 1.10+ `use_lockfile` | `projects/06-operator/PROJECT.md:221-222` | Needs verification against docs | Check in Phase 2, do not change until confirmed |
| HPA in kind requires metrics-server | `projects/03-mesh/PROJECT.md:204`, plan M4 | Kubernetes docs | Verify and add a link |
| `grpc.NewClient` + ClusterIP does not balance | `projects/03-mesh/PROJECT.md:151-165` | gRPC docs | Verify and add a link |

#### M-06. Gaps in fundamental topics

Summary by project (details — §4.3):

- **01:** ETag/If-Match, HTTP caching, 201/202/204, JWT validation, CORS/CSRF, pool sizing,
  observability, migration expand/contract.
- **02:** ISR/acks/idempotent producer/transactions, rebalance protocols, schema registry,
  Redis eviction/persistence, ClickHouse ReplacingMergeTree/projections/TTL.
- **03:** HTTP/2 flow control, gRPC limits, resolver/balancer, retry/hedging policy, error details,
  K8s informers/EndpointSlice/NetworkPolicy/QoS, Helm hooks/CRDs/schema.
- **04:** ISO 4217 exponents, overflow, chart of accounts, suspense/chargebacks, SSI/lock modes,
  idempotency race, saga/TCC, AML/KYC, audit tamper-evidence.
- **05:** advanced `testing.B`, pprof diff/labels, `runtime/trace`, `runtime/metrics`,
  `GOMEMLIMIT`+`GOGC`, modern runtime, k6 executors, histogram caveats, OTel semconv/sampling.
- **06:** informers/workqueue, `observedGeneration`, SSA conflicts, conversion webhook, CEL/admission,
  `envtest`, `MaxConcurrentReconciles`, Helm hooks, Terraform state/modules/drift, Argo CD ApplicationSet.
- **07:** TLS 1.2 vs 1.3, cipher suites, CT/OCSP stapling/ECH, `x509` VerifyOptions, PKI constraints,
  `http.Transport` defaults, `SO_REUSEPORT`, systemd, eBPF CO-RE/bpf2go, OWASP specifics.
- **08:** eval metrics (precision@k, nDCG, context precision/recall), LLM-as-judge bias,
  query rewriting/HyDE, chunking strategies, BM25 formula, RRF, rerank, pgvector tuning/1.0,
  multi-tenancy/ACL, PDF/OCR, cost/latency.

#### M-07. Sources only at the end, without inline citations

**Evidence:** `## 7. Sources` in every `PROJECT.md`; theory has no footnotes/links to specific
claims.
**Impact:** a disputed claim cannot be checked quickly; the reader cannot see what is fact and what is opinion.
**Action:** add inline links for key claims; mark "opinion" and "simplification";
at the end — a list with annotations.

#### M-08. Milestones are duplicated in `progress.js`

**Evidence:** `assets/progress.js:9+` — hardcoded M0–M6; the same steps are in `PROJECT.md` §4.
**Impact:** renaming a milestone in Markdown will not update the progress tracker.
**Action:** generate milestones from a single JSON/Markdown source; or add a check.

#### M-09. Theory has no learning aids

**Evidence:** each project has a "Six-line summary" and "What next", but there is no mental model,
worked example, failure modes, or per-section "Check yourself".
**Impact:** theory reads like a reference, not learning material; retrieval practice is weaker.
**Action:** add a section template and 1–2 questions after each key section.

#### M-10. Reading time and level are specified inconsistently

**Evidence:** kickers in theory.html — 25–45 minutes; text — 5–15 minutes at 200 wpm; `PROJECT.md` —
40–65 hours per project.
**Impact:** the user does not understand what "25 minutes" means — text only, with code, or with practice.
**Action:** define the formula: text/200 + code/examples + practice; state them separately.

### 5.3. Minor

- **m-01.** `index.html` — missing `h1` and `viewport`; it is a redirect, but adding them is better for accessibility/SEO.
- **m-02.** 19 Markdown files contain code fences without a language (especially `DEPLOY.md`, `PROJECT.md`);
  add `bash`, `yaml`, `sql`, `go`, `text`.
- **m-03.** The identical "Web version of this section" block is duplicated in 7 `PROJECT.md` files; it could be
  generated or moved into a template.
- **m-04.** There are no uppercase `TODO/TBD/FIXME`; the matches found are false positives (`todo` in code).
- **m-05.** `<nav>` has no `aria-label`; add "Main navigation".
- **m-06.** There is no dark theme; not required, but `prefers-color-scheme` would improve reading.
- **m-07.** No `404.html`, documentation search, or sitemap/robots; for a static course — nice to have.
- **m-08.** No docs-index: the user does not see a map of all documents and their status.

---

## 6. Fact-check log

| # | Claim | Primary source | Status | Action |
|---|---|---|---|---|
| F-01 | Go 1.27.0 was released on 19.08.2026; 1.27.4 — 10.11.2026 | `go.dev/doc/devel/release` | **Confirmed** | Fix 1.26 → 1.27.x |
| F-02 | PostgreSQL 19 was released on 19.11.2026 | `postgresql.org/about/news/postgresql-19-released-3449/` | **Confirmed** | Establish version policy |
| F-03 | pgvector 0.8.7 is current per README | `github.com/pgvector/pgvector` README | **Confirmed** | Clarify 0.8.x vs 1.0 |
| F-04 | `hnsw.iterative_scan` is needed before 1.0; `max_scan_tuples` 20k; `scan_mem_multiplier` 1 | pgvector README | **Confirmed** | Add defaults and version |
| F-05 | `ts_rank_cd` is cover density, not BM25 | PostgreSQL docs, §12.3.3 | **Confirmed** | Keep, add a link |
| F-06 | franz-go: `PollRecords(ctx, maxPollRecords)` is a method, not an option | pkg.go.dev `kgo` | **Confirmed** | Fix the wording |
| F-07 | eBPF: 4.19+ for kprobe, 5.2+ for CO-RE/BTF | `cilium/ebpf` README | **Not confirmed** | Verify, soften, give a link |
| F-08 | Terraform 1.10+ `use_lockfile` | Terraform docs | **Needs verification** | Phase 2 |
| F-09 | HPA in kind requires metrics-server | Kubernetes docs | **Needs verification** | Phase 2 |
| F-10 | `grpc.NewClient` + ClusterIP does not balance | gRPC docs | **Needs verification** | Phase 2 |
| F-11 | Kafka exactly-once is limited to a transaction | Kafka docs | **Needs verification** | Phase 2 |
| F-12 | Go does not check revocation in the TLS handshake | `crypto/tls` docs | **Needs verification** | Phase 2 |
| F-13 | `net/http` rejects CL+TE | `net/http` docs | **Needs verification** | Phase 2 |
| F-14 | slice growth ≈2×/1.25× | Go runtime source | **Fragile claim** | Mark as "implementation detail" |
| F-15 | `sync.Map` only for a special profile | `sync` docs | **Needs verification** | Phase 2 |

**Rule:** do not silently delete anything unconfirmed — move it to `reference/research/` with
the label "needs verification" and resolve it in Phase 2/5.

---

## 7. Build and site audit

### 7.1. Build

- `python3 scripts/build_theory.py` in a copy of the repository: **successful**, 7 pages (02–08).
- Re-run: **idempotent**, diff is empty.
- Comparison of the original and rebuilt 02–08: **diff is empty** — `theory.html` files are in sync with Markdown.
- 01 is not part of the build; divergences from `PROJECT.md` — see C-04.

### 7.2. GitHub Pages

- `pages.yml` copies `assets`, `lessons`, `projects`, `reference`, `index.html`, `.nojekyll`,
  top-level `.md` files.
- `docs/` is not copied. `reference/research/` will be copied if it appears.
- There is no theory build or check step; the site publishes whatever is committed.
- Markdown is served as text → links to `.md` take users away from the site (C-03).

### 7.3. HTML/accessibility

- 22/23 pages have exactly one `h1`; `index.html` is the exception.
- No duplicate `id`s, no images without `alt`.
- Navigation is consistent (7 links).
- Print CSS is present; no dark theme.
- `:focus-visible` is present on copy/quiz/progress buttons; there is no global `:focus-visible`.

### 7.4. JS

- `node --check` — 6/6 OK.
- `progress.js`: `localStorage` in `try/catch`, schema `version: 1`, import checks the version;
  `innerHTML` is used with internal data.
- `test.js`: best score in `localStorage`, `innerHTML` with an internal message.
- `qa.js`: search over `textContent`, safe.
- Risk: `progress.js` stores milestones separately from `PROJECT.md` (M-08).

---

## 8. Content quality audit

### 8.1. What works

- Clear project structure: goal → outcomes → theory → plan → DoD → questions → sources.
- Good trade-off tables and lists of common mistakes.
- Practical acceptance criteria in M0–M6.
- Connection to the market and job vacancies.
- Russian language with English terms; consistent style overall.

### 8.2. What hurts readability

- **Density:** many bullets in a row, little connected explanation of "why".
- **Jargon without definitions:** see M-01.
- **No worked example:** code is present, but no "input → step → result → check".
- **No failure modes:** "common mistakes" are at the end of the project, not next to the decision.
- **No per-section retrieval:** quiz only in lessons, not in theory.
- **No inline citations:** sources at the end, not at the claim.
- **Duplication:** "web version" in 7 files; milestones in JS; summary in the build script.
- **Unevenness:** 01 §3.4 — 333 words, 02 §3.7 — 39 words; the reader cannot tell where depth is.

### 8.3. Priorities for rewriting

1. **Go/HTTP/PostgreSQL core** (01–04) — without it, the other projects are unreadable.
2. **Kafka and gRPC/K8s** (02–03) — most in demand on the market.
3. **Fintech and observability** (04–05) — differentiators.
4. **TLS and RAG** (07–08) — niches, but important for a portfolio.
5. **Learning design** — a cross-cutting layer for everything.

---

## 9. Prioritized backlog

### P0 — before rewriting theory

| ID | Action | Files | Phase |
|---|---|---|---|
| P0-01 | Fix Go 1.26 → 1.27.x | `projects/01-taskflow/PROJECT.md`, `reference/go-cheatsheet.html`, `CONTENT-AUDIT.md` | 0/5 |
| P0-02 | Replace links to `.md` with HTML pages (plan.html or include the plan in theory) | `lessons/*.html`, `projects/*/theory.html` | 5/6 |
| P0-03 | Decide the canonical status of theory 01: generator or `--check` | `projects/01-taskflow/theory.html`, `scripts/build_theory.py` | 5 |
| P0-04 | Expand and synchronize the glossary | `GLOSSARY.md`, `reference/glossary.html` | 4 |
| P0-05 | Establish the theory section contract and style guide | `docs/STYLE-GUIDE.md` | 3 |
| P0-06 | Fix the language policy in README | `README.md` | 4 |

**P0 status as of 08.12.2026:** all six items are closed. Go is updated to 1.27.x; theory 01 is converted
to a generator; added `plan.html`, `reference/market.html`, `reference/mission.html`; the glossary is expanded
to 60 terms and generated from `GLOSSARY.md`; created `docs/STYLE-GUIDE.md` and this audit; the README language
policy is fixed. Checks: `build_theory.py --check`, `build_glossary.py --check`,
0 local `.md` links from HTML, 0 broken links/anchors.

**P1 status as of 08.12.2026 (first pass completed):** created
`reference/research/{index,01-go-runtime,02-http-api,03-postgresql,04-kafka-events,05-grpc-k8s,06-fintech-ledger,07-observability-sre,08-tls-pki-network,09-rag-llm}.md`;
theory of project 01 is rewritten per the style guide contract (1,392 → 3,449 words); in projects 02–08 added
deep-dive sections for key gaps. Theory grew from **8,187 to 14,028 words**. Fixed
franz-go `PollRecords`, eBPF versions, and pgvector 0.8 vs 1.0.

**Phase 5 status as of 08.12.2026 (completed):** all 8 projects are fully rewritten:
01, 02, 03, 04, 05, 06, 07, 08. Total theory — **17,563 words**.

**Phase 6 status as of 08.12.2026 (verified):** 8 briefings have the required sections and a primary
source; test — 24 questions; Q&A — 34 answers; references are in place. Added `scripts/check_lessons.py`
and a check in docs-CI.

**Phase 7 status as of 08.12.2026 (completed):** all checks and the smoke test passed; 34 HTML,
43 Markdown, 2,514 local links, 0 errors; theory — **17,563 words**. No commit was made.

**P2 status as of 08.12.2026 (first pass completed):** added `.github/workflows/docs.yml`,
`scripts/check_links.py`, `docs/INDEX.md`; `aria-label` on navigation, global `:focus-visible`,
dark theme `prefers-color-scheme`, `h1`/`viewport` in `index.html`.
Closed code fences (39 blocks), milestone generation (`assets/progress-data.js`), and reading time
(`docs/READING-TIME.md`). Phase 5 remains: full rewrite of old sections 02–08.

### P1 — theory content

| ID | Action | Projects | Phase |
|---|---|---|---|
| P1-01 | Add missing Go/runtime fundamentals | 01, 05, all | 5 |
| P1-02 | Add HTTP semantics, caching, security | 01, 07 | 5 |
| P1-03 | Add PostgreSQL MVCC/SSI/locks/indexes/planner | 01, 04 | 5 |
| P1-04 | Add Kafka ISR/acks/transactions/rebalance | 02 | 5 |
| P1-05 | Add gRPC limits/resolver/retry policy, K8s informers/SSA | 03, 06 | 5 |
| P1-06 | Add fintech details: ISO 4217, overflow, chart of accounts, suspense, chargebacks | 04 | 5 |
| P1-07 | Add observability: SLI spec, burn-rate math, histogram caveats, OTel semconv | 05 | 5 |
| P1-08 | Add TLS/PKI depth: TLS 1.2/1.3, revocation, CT, x509, PKI constraints | 07 | 5 |
| P1-09 | Add RAG eval: precision@k, nDCG, context precision/recall, LLM-judge bias | 08 | 5 |
| P1-10 | Fact-check and fix franz-go/eBPF/pgvector/PostgreSQL | 02, 07, 08, 01 | 2/5 |
| P1-11 | Inline citations and annotated sources | all | 5 |
| P1-12 | Mental model, worked example, failure modes, check-yourself | all | 5 |

### P2 — site and processes

| ID | Action | Files | Phase |
|---|---|---|---|
| P2-01 | Docs-CI: build --check, markdownlint, link check, html-validate | `.github/workflows/` | 7 |
| P2-02 | Docs-index / documentation search | `docs/`, `reference/` | 6 |
| P2-03 | Fix `index.html` (h1, viewport) | `index.html` | 6 |
| P2-04 | Code fence languages | 19 `.md` | 5 |
| P2-05 | `aria-label` for nav, global `:focus-visible` | HTML/CSS | 6 |
| P2-06 | Dark theme | `assets/course.css` | 6 |
| P2-07 | Generate milestones from a single source | `assets/progress.js` | 6 |
| P2-08 | Reading time/level using a single formula | theory/lessons | 6 |

---

## 10. Phase 0 acceptance

- [x] Inventory of all files.
- [x] Check internal links and anchors (0 broken).
- [x] HTML/JS check (h1/lang/viewport/duplicate id/`node --check`).
- [x] Theory build in an isolated copy; idempotency.
- [x] Verification of key facts against primary sources.
- [x] Topic and depth matrix.
- [x] Prioritized P0/P1/P2 backlog.
- [x] Report `docs/DOC-AUDIT.md`.

**What next (Phase 1):**

1. `docs/CONCEPT-MAP.md` — full map of concepts and prerequisites.
2. `docs/STYLE-GUIDE.md` — theory section contract and language.
3. `reference/research/` — 10 research files, starting with Go, HTTP, PostgreSQL.
4. After the first three research files — a pilot update of theory 01 and rebuild of `theory.html`.

---

## Appendix A. Document inventory

| File | Type | Words | ~Min | Status |
|---|---|---:|---:|---|
| `CONTENT-AUDIT.md` | Top-level | 767 | 3.8 | manual |
| `DEPLOY.md` | Top-level | 1069 | 5.3 | manual |
| `GLOSSARY.md` | Top-level | 676 | 3.4 | manual |
| `MISSION.md` | Top-level | 470 | 2.4 | manual |
| `NOTES.md` | Top-level | 298 | 1.5 | manual |
| `README.md` | Top-level | 841 | 4.2 | manual |
| `RESOURCES.md` | Top-level | 1783 | 8.9 | manual |
| `go_middle_market.md` | Top-level | 2615 | 13.1 | manual |
| `index.html` | Index | 44 | 0.2 | redirect |
| `learning-records/0001-starting-point.md` | Learning | 103 | 0.5 | manual |
| `learning-records/0002-mission-clarified.md` | Learning | 139 | 0.7 | manual |
| `projects/01-taskflow/PROJECT.md` | PROJECT.md | 2470 | 12.3 | canonical |
| `projects/02-pulse/PROJECT.md` | PROJECT.md | 1968 | 9.8 | canonical |
| `projects/03-mesh/PROJECT.md` | PROJECT.md | 1879 | 9.4 | canonical |
| `projects/04-ledger/PROJECT.md` | PROJECT.md | 2195 | 11.0 | canonical |
| `projects/05-beacon/PROJECT.md` | PROJECT.md | 1805 | 9.0 | canonical |
| `projects/06-operator/PROJECT.md` | PROJECT.md | 1843 | 9.2 | canonical |
| `projects/07-gate/PROJECT.md` | PROJECT.md | 1930 | 9.7 | canonical |
| `projects/08-sage/PROJECT.md` | PROJECT.md | 1944 | 9.7 | canonical |
| `projects/01-taskflow/README.md` | Project README | 167 | 0.8 | manual |
| `projects/02-pulse/README.md` | Project README | 173 | 0.9 | manual |
| `projects/03-mesh/README.md` | Project README | 157 | 0.8 | manual |
| `projects/04-ledger/README.md` | Project README | 161 | 0.8 | manual |
| `projects/05-beacon/README.md` | Project README | 164 | 0.8 | manual |
| `projects/06-operator/README.md` | Project README | 176 | 0.9 | manual |
| `projects/07-gate/README.md` | Project README | 170 | 0.8 | manual |
| `projects/08-sage/README.md` | Project README | 159 | 0.8 | manual |
| `lessons/0000-course-map.html` | Lesson | 2142 | 10.7 | manual |
| `lessons/0001-project-taskflow.html` | Lesson | 1336 | 6.7 | manual |
| `lessons/0002-project-pulse.html` | Lesson | 1149 | 5.7 | manual |
| `lessons/0003-project-mesh.html` | Lesson | 1153 | 5.8 | manual |
| `lessons/0004-project-ledger.html` | Lesson | 1161 | 5.8 | manual |
| `lessons/0005-project-beacon.html` | Lesson | 1136 | 5.7 | manual |
| `lessons/0006-project-operator.html` | Lesson | 1102 | 5.5 | manual |
| `lessons/0007-project-gate.html` | Lesson | 1148 | 5.7 | manual |
| `lessons/0008-project-sage.html` | Lesson | 1141 | 5.7 | manual |
| `lessons/0009-knowledge-check.html` | Lesson | 3043 | 15.2 | manual |
| `lessons/0010-qa.html` | Lesson | 2320 | 11.6 | manual |
| `reference/glossary.html` | Reference | 1455 | 7.3 | manual |
| `reference/go-cheatsheet.html` | Reference | 1256 | 6.3 | manual |
| `reference/site-guide.html` | Reference | 924 | 4.6 | manual |
| `reference/stack-map.html` | Reference | 1068 | 5.3 | manual |
| `projects/01-taskflow/theory.html` | Theory | 2958 | 14.8 | manual |
| `projects/02-pulse/theory.html` | Theory | 2306 | 11.5 | generated |
| `projects/03-mesh/theory.html` | Theory | 2296 | 11.5 | generated |
| `projects/04-ledger/theory.html` | Theory | 2706 | 13.5 | generated |
| `projects/05-beacon/theory.html` | Theory | 2190 | 10.9 | generated |
| `projects/06-operator/theory.html` | Theory | 2184 | 10.9 | generated |
| `projects/07-gate/theory.html` | Theory | 2283 | 11.4 | generated |
| `projects/08-sage/theory.html` | Theory | 2384 | 11.9 | generated |

---

## Appendix B. Commands for reproduction

```bash
# links/anchors/HTML/JS
python3 - <<'PY'
# see the script from Phase 0; checks href/src, id, h1, lang, viewport
PY
node --check assets/*.js

# build theories in a copy
tar -C . --exclude=.git -cf - . | tar -C /tmp/opencode/audit-repo -xf -
cd /tmp/opencode/audit-repo && python3 scripts/build_theory.py
# re-run and diff — idempotency check
```

**Limitations:** external links were checked selectively, not all; facts marked "needs verification"
are not considered confirmed; the depth matrix is an expert assessment, not a measurement.
