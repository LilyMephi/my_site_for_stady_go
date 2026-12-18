# BOOK_CONTEXT — single source of truth for chapters

> **What this is.** The book's master context. Passed to the neural network before generating or editing any chapter.
> **Priority on conflict:** this file → `docs/STYLE-GUIDE.md` → `GLOSSARY.md` → `MISSION.md` → chapter text.
> **Book structure:** `OUTLINE.md` — table of contents, chapters, subsections, milestones, and time budget.
> **Audit:** `AUDIT_REPORT.md` — gaps in the "chapter → gap → status" scheme; input for editing.
> **Version:** 1.0 · 10.12.2026 · scope: chapters 01–08 and the PostgreSQL section. Changes only together with a date mark.

| Parameter | Value |
|---|---|
| Title | **Middle Go: eight production-like projects** (working title; changed with one edit in this file) |
| Format | 8 chapters = 8 standalone projects + introductory chapter (roadmap) + PostgreSQL section + test and Q&A |
| Audience | Practicing developer with 1–3+ years of C++ (or another language) experience; **not a beginner**; doesn't know Go specifics or Kafka/gRPC/K8s/observability/fintech/RAG |
| Reader's goal | remote Go role (EU/US), portfolio of 8 repositories, and the ability to defend trade-offs in interviews |
| Scope | ~380–460 h of practice; 14–21 h/week; 6–9 month horizon |
| Language | learning text — Russian; code, names, types, commands, commits, artifact READMEs — English |
| Progress unit | milestone M0–M6 with acceptance criteria and a chapter Definition of Done |

---

## 1. Tone of Voice and style rules (Style Guide)

### 1.1. Author's stance and form of address

1. Use the polite form of address ("you"), lowercase, without a name and without "dear reader". The form of address is fixed: the informal singular is not used in any chapter.
2. Maintain the role of **a senior colleague who has already walked the C++ → Go path**: explains the mechanics, shows the cost of a decision, does not judge the reader.
3. Evaluate **decisions and code**, not the person: "cancellation is lost here", not "you misunderstood context".
4. Use "we" only to mean "you and I take a step together", no more than 1–2 times per section. In instructions, use the imperative: "add", "check", "compare".
5. C++ is **a bridge, not the topic**: one analogy per section is allowed (RAII → `defer`, threads → goroutines, virtual methods → interfaces), and always with a note on where the analogy breaks.
6. Do not praise or cheer: "great", "well done", "don't be scared" are forbidden. The reader's confidence grows from working code, not from epithets.

### 1.2. Text density

**Mandatory:**

1. The first sentence of a section answers "why know this" and names **the place in the project** (`§3.2`, `M4`, a concrete file).
2. One paragraph — one idea; at most 6 sentences; average sentence length — up to 25 words. The first sentence of a paragraph is the topic sentence.
3. Every statement is verifiable: code, command, output, a link to a primary source, or a number with measurement conditions.
4. Every decision is accompanied by a **trade-off** in the "pros / cons / when to choose" format.
5. Every error is described as a triad: **cause → symptom (log, metric, test) → how to fix**.
6. A term is defined once — at first use in the chapter; after that use the term as is or refer to `GLOSSARY.md`.
7. Active voice and a concrete subject: "service opens a transaction", not "a transaction is opened".

**Strictly forbidden:**

| Prohibition | Example of bad text |
|---|---|
| Introductions and "lead-ins" | "In the modern world, microservices play a huge role. Before we start, let's figure out…" |
| Philosophy and motivation without action | "Reliability is a philosophy, not a technology" |
| Obvious statements | "HTTP is used to transfer data over a network" |
| Retelling the section title | "In this section we will look at how Kafka works" |
| Evaluations without a number | "fast", "reliable", "heavily loaded" → "p99 = 120 ms at 500 RPS" |
| Bureaucratese and passive voice | "a decision was made to carry out a refactoring" |
| Tool advertising | "powerful and elegant pgx" |
| "best practice" without a source | "per best practices, use a pool" |
| Categorical claims without conditions | "never use OFFSET" → "OFFSET degrades after ~100k rows; for a feed, use keyset" |
| Promises about the future | "later we will see how important this is" |
| Duplicating an explanation | second time — a reference to `§3.4` or `GLOSSARY.md`, not a new paragraph |

**Stop phrases:** "so", "in conclusion", "it's no secret that", "as is known", "just", "obviously", "easy to notice", "it's important to understand", "let's", "in this article", "powerful tool".

### 1.3. Formatting code, commands, paths, and UI

| Element | Rule | Example |
|---|---|---|
| Code block | Always with a language in the fence: `go`, `sql`, `bash`, `yaml`, `proto`, `hcl`, `dockerfile`, `text` | ```` ```go ```` |
| Verifiable example | Full `package main` using only stdlib; first line `// verified: go build` (or `go test`) | `// verified: go test` |
| Fragment with an external package | `pgx`, `kgo`, `grpc`, `controller-runtime` — **do not mark** `verified`, leave as an illustration | — |
| Commands | `bash`-fence, without `$` and without `sudo`, run from the repository root | `docker compose up -d` |
| Paths | In backticks, from the repository root, forward slashes | `internal/task/service.go` |
| Identifiers, types, flags, env | In backticks | `DATABASE_URL`, `-race`, `http.Server` |
| HTTP | Method + path in backticks, codes in backticks | `POST /api/v1/tasks` → `201`, `409` |
| SQL | Keywords lowercase, 4-space indent, names in `snake_case` | `select id from tasks where team_id = $1;` |
| Output and errors | Separate `text`-fence, verbatim | `pq: duplicate key value violates unique constraint` |
| Site UI | Buttons, tabs, pages — in guillemets, no bold | "Continue" button, "Roadmap" page |
| Emphasis | Bold — a term at first definition or the only emphasis in a paragraph, no more than 3 per screen | **keyset pagination** |
| Diagram | ASCII or Mermaid; arrows labeled; at most 10 nodes, otherwise split | — |
| Table | Only for comparison; 4–6 columns; "decision / pros / cons / when to choose" | — |
| Versions | Once in the chapter metadata and in §2.1; in the text — without a number unless the number changes behavior | `golang:1.27`, `postgres:19` |
| Links | Inline to the primary source; at the end — 3–8 annotated; market numbers — only with a link to `go_middle_market.md` (snapshot 04.12.2026) | — |

**Callouts — only these five:** **Remember** · **Common mistake** · **Check yourself** · **In an interview** · **Simplification**.

### 1.4. Chapter skeleton (mandatory)

**Metadata at the start:** level (basics / middle / middle+ / capstone), reading time and practice time separately, prerequisites (which chapters and sections), what it proves (artifact), canonical source.

**Seven sections, in this order:**

| § | Section | Mandatory content |
|---|---|---|
| 1 | Goal and market context | what we build, why the market needs it (numbers with a link), the main win in one sentence |
| 2 | What you will master | table: topic → theory (§) → practice → proof in code |
| 3 | Theory | 6–12 subsections per the §3.x contract |
| 4 | Implementation plan | M0–M6, each with a checklist and **Acceptance** |
| 5 | Definition of Done | verifiable items, not wishes |
| 6 | Self-review and interview questions | 8–10 "why" questions, not "what is" |
| 7 | Sources | 3–8 primary sources with an annotation |

**§3.x subsection contract** (mandatory sequence):

1. **Why know this** — 1–2 sentences, the problem and its place in the project.
2. **Mental model** — an image that lets you predict system behavior.
3. **Mechanics** — steps, states, guarantees, limitations.
4. **Worked example** — input → step → result → check; code, SQL, or a command with expected output.
5. **Failure modes** — what breaks and how it shows up in logs, metrics, tests.
6. **Trade-offs** — table "decision / pros / cons / when to choose".
7. **Check yourself** — 1–3 retrieval questions, without answers in the text.
8. **Sources** — 1–3 links.

**Short variant** (overview topic, 100–150 words): why → mental model → 3–5 key rules → common mistake → source.

**A sequence that is never broken:** theory → practical example → typical mistake → assignment. Assignment = milestone `M*` with acceptance; the mistake sits **next to the solution**, not at the end of the chapter.

### 1.5. Size and rhythm

| Unit | Size |
|---|---|
| Chapter (theory §3) | 2500–4000 words, 6–12 subsections |
| Key §3.x | 250–400 words |
| Overview §3.x | 100–150 words |
| Chapter briefing (lesson) | 15–20 minutes: 3–5 ideas, worked example, 5 quiz questions |
| Milestone | 4–10 h, 3–6 tasks, 1 measurable acceptance |
| Reading time | `words / 200 + 0.5 × code_blocks`, rounded up to 0.1 min; practice counted separately |

### 1.6. Chapter acceptance checklist

- [ ] One `h1`; heading levels not skipped; §3.x numbering continuous.
- [ ] Every §3.x has a mental model, mechanics, an example with expected result, failure modes, trade-offs, and "Check yourself".
- [ ] All terms match §3 of the glossary; synonyms from the blacklist do not occur.
- [ ] No paragraphs longer than 6 sentences; average sentence length < 25 words.
- [ ] Every code block has a language and context; `verified` only where the example actually builds.
- [ ] Versions match §2.1; no conflicting versions in the text.
- [ ] Every number has a source and date; every contentious claim has an "opinion" or "simplification" note.
- [ ] The M0–M6 plan ends with DoD; every milestone is verifiable by a command or test.
- [ ] There is "What's next", "Check yourself", "Sources".
- [ ] The chapter can be read standalone: all external concepts are either defined or referenced.

---

## 2. Tech stack and environment (Tech Stack)

### 2.1. Canonical versions

Rule: **the version lives here**. In a chapter the number is stated once — in the metadata and in this section; in the text the number is needed only where it changes behavior (`40001`, `http.ErrServerClosed`).

| Layer | Tool | Version (canonical) | Role in the book |
|---|---|---|---|
| Language | Go | **1.27** (patch 1.27.x) | all services; routing from 1.22+, `log/slog`, `http.ResponseController` |
| DB | PostgreSQL | **19** (`postgres:19-alpine`), examples compatible with 18+ | OLTP of all chapters, transactions, MVCC |
| Driver | `pgx` + `pgxpool` | **v5.11** | PostgreSQL access, pool, `CopyFrom`, batch |
| Migrations | `goose` | v3.x | forward only, from the repository |
| Broker | Apache Kafka (KRaft) | 4.x | chapters 02, 04, 08 |
| Kafka client | `franz-go` (`kgo`) | v1.x | producer/consumer, transactions, `acks=all` |
| Cache | Redis | 8.x | chapters 02, 04, 07 |
| OLAP | ClickHouse | **26.11 LTS** | chapters 02, 04 |
| RPC | gRPC-Go + protobuf + `buf` | **v1.85** | chapters 03, 06 |
| Orchestration | Kubernetes + `kind` | **v1.37** | one version for chapters 03, 06, 07, 08 |
| Packaging | Helm | **v4.3** | chapters 03, 06, 08; chart `apiVersion: v2` |
| Operators | `controller-runtime` | **v0.25** (pair for Kubernetes 1.37) | chapter 06 |
| IaC | Terraform | **v1.17** | chapter 06 (local cluster + LocalStack S3) |
| GitOps | Argo CD | **v3.6** | chapter 06 |
| Vectors | `pgvector` | **0.8.7** | chapter 08 |
| Metrics | Prometheus + `client_golang` | 3.x / 1.x | chapters 02, 05, 07, 08 |
| Traces | OpenTelemetry Go SDK | 1.x | chapters 03, 05, 07, 08 |
| Load | k6 | **v2.4** | chapters 05, 07, 08 |
| Lint | `golangci-lint` | v2 + `go vet` | all chapters, CI |
| CI | GitHub Actions | — | all chapters |
| Images | `gcr.io/distroless/static-debian12:nonroot` | pin by digest | runtime of all services |
| Local infra | Docker + `docker compose` | Docker 27+, compose v2 | 01–02, 04–05, 07–08 |
| Cloud | LocalStack, free tiers | — | 06 (S3), 08 (LLM API) |
| LLM | OpenAI-compatible HTTP API | interface, not model: `LLM_BASE_URL` + `LLM_MODEL` from env; fallback — local Ollama | chapter 08; the model is not pinned in the text, the contract is pinned |
| Eval scripts | Python | **3.14** | chapter 08, metrics calculation only, not a service |

**Stack verification:** 10.12.2026, GitHub Releases and `go.dev/dl`. The text records major.minor; the patch version lives in `go.mod`, `package.json`, and images.

- `pgx` — latest release **v5.11**; fix mentions of `v5.13.0` in chapters 01 and 08 to v5.11.
- `pgvector` — book canon **0.8.7**; do not take release 1.0 until chapter 08 is separately updated.
- `Helm` — canon **v4**; if a chart from chapter 03 requires Helm 3, this is recorded in the chapter metadata, not in the text.
- The LLM model is not pinned: the interface (`LLM_BASE_URL`, `LLM_MODEL`) and the request price in the chapter report are pinned.

### 2.2. Reader's environment

- **OS:** Linux or macOS. Windows only via WSL2; there is no separate track.
- **Hardware:** 8 GB RAM minimum, 16 GB recommended (chapters 03 and 06 bring up `kind` + several pods).
- **Required locally:** Go 1.27, Docker + compose v2, `make`, `git`, `curl`, `hey`/`k6`.
- **Per chapter:** `kind` + `kubectl` + `helm` (03, 06), `terraform` (06), `psql` (01, 04, 08), `protoc`/`buf` (03), Python 3.14 (08, eval only).
- **Secrets:** only `.env` from `.env.example` and GitHub Secrets. There are no secrets in the repository or images.
- **Cloud:** not required. Everything runs locally; external services are replaced by LocalStack or a free tier.
- **Entry point:** `cp .env.example .env && docker compose up -d && make migrate-up && make run`. Any chapter where this chain does not work is considered failed.
- **Make targets — unified:** `run`, `test`, `lint`, `migrate-up`, `migrate-down`, `bench`, `kind-up`, `kind-down`.

### 2.3. Naming conventions

| Layer | Rule | Example |
|---|---|---|
| Chapter repository | one word, lowercase, no prefixes | `taskflow`, `pulse`, `ledger` |
| Go module | `github.com/<handle>/<repo>` | `github.com/lilymephi/taskflow` |
| Binary | `cmd/<service>/main.go`; service — one word | `cmd/api`, `cmd/worker`, `cmd/operator` |
| Packages | lowercase, one word, no `util`/`common`/`models` | `internal/task`, `internal/postgres` |
| Go files | `snake_case.go`, test — `_test.go` next to it | `task_repo.go`, `task_repo_test.go` |
| Interfaces | named after the consumer; `-er` only if it's a natural name | `TaskRepo`, `Publisher`, `Clock` |
| Errors | sentinel `Err*`, types `*Error` | `ErrNotFound`, `ValidationError` |
| env | `SCREAMING_SNAKE_CASE` | `DATABASE_URL`, `HTTP_ADDR`, `KAFKA_BROKERS` |
| Tables | `snake_case`, plural | `tasks`, `ledger_transactions` |
| Columns | `snake_case`; FK — `<entity>_id`; time — `timestamptz` | `team_id`, `created_at`, `updated_at` |
| Indexes | `<table>_<cols>_idx` | `tasks_team_created_idx` |
| Migrations | `NNNN_short_name.sql` | `0002_add_outbox.sql` |
| HTTP paths | `/api/v1/<plural>`, identifier in the path, not in the body | `PATCH /api/v1/tasks/{id}` |
| Service endpoints | fixed names | `/healthz`, `/readyz`, `/metrics` |
| JSON | `snake_case` | `{"assignee_id": 7}` |
| Metrics | `<namespace>_<subsystem>_<unit>` | `http_server_requests_total` |
| Branches | `feat/<slug>`, `fix/<slug>`, `chore/<slug>` | `feat/outbox-relay` |
| Commits | English, imperative, lowercase, up to 72 characters, no prefixes | `add outbox relay with skip locked` |
| Docker images | `latest` forbidden; tag = version or digest | `postgres:19-alpine` |

### 2.4. Anti-stack (what does not appear in the book's code)

- ORM (GORM and the like) — only a trade-off line, not working code.
- Frameworks `gin`/`echo`/`fiber`; `chi` is allowed as an alternative with an explanation, default is `ServeMux`.
- `database/sql` as the main path — only a comparison with `pgx` in chapter 01.
- `float` for money; money — `bigint` in minor units.
- `context.Background()` inside a request path.
- `time.Sleep` in tests and `t.Parallel()` without `t.Cleanup`.
- `latest` in images, secrets in YAML, `docker run` as root.
- In-memory rate limit in a multi-pod deployment (except an explicit "simplification").
- Import-substituted stack and GOST cryptography — only an overview in chapter 07.

---

## 3. Cross-cutting glossary (Glossary)

Rule: the spelling in column 2 is the only acceptable one. Synonyms from column 3 must not be used, even once. A new term goes here first, then into the text.

### 3.1. Book structure

| Term | How we write it in the text | Short definition |
|---|---|---|
| Chapter | chapter 03, "chapter" | One project = one chapter. Not "lesson", not "module", not "part". |
| Project | project 03 Mesh | The artifact repository the reader builds. First mention — with number and name. |
| Briefing | briefing | A 15–20 minute lesson before the project: 3–5 ideas, an example, a quiz. Not "lecture". |
| Milestone | milestone M4 | A verifiable stage of the plan, always with a number and acceptance. Not "stage", not "checkpoint", not "sprint". |
| Assignment | assignment | An exercise inside a chapter or milestone. Not "task": a task is the TaskFlow entity (`task`). |
| Acceptance | Acceptance | A measurable acceptance criterion for a milestone: command, response, test. |
| Definition of Done | DoD | A list of conditions under which a chapter is fully closed. |
| Artifact | artifact | A working GitHub repository that can be shown in an interview. |
| Theory | §3, theory | The canonical section of `PROJECT.md`; `theory.html` is its web version. |
| Trade-off | trade-off | A deliberate exchange of one property for another. Not "compromise", not "balance". |
| Failure mode | failure mode | A specific way of failing and its observable symptom. Not "common case". |
| Mental model | mental model | An image that lets you predict system behavior before running it. |
| Self-review | self-review | Self-checking a chapter against questions and a checklist before a mock interview. |
| Runbook | runbook | A step-by-step incident instruction: what to check, what to do, whom to call. |

### 3.2. Project entities

| Term | How we write it in the text | Short definition |
|---|---|---|
| Task | task (`task`) | A unit of work in TaskFlow. In code — `task`, table `tasks`. Not "ticket", not "issue", not "todo". |
| Team | team (`team`) | A group of users and the owner of tasks. In code — `team`. |
| User | user (`user`) | An account with the owner/admin/member role. In code — `user`. |
| Comment | comment (`comment`) | Text attached to a task. In code — `comment`. |
| Event | event (`event`) | A record of a fact in Pulse (`page_view`, `signup`, `purchase`) with `event_id`. Not "message", not "msg". |
| Outbox | outbox | A table of events in the same transaction as the business change; published by a relay process. |
| Relay | relay | A process that picks up the outbox via `FOR UPDATE SKIP LOCKED` and publishes to Kafka. |
| Idempotent consumer | idempotent consumer | A consumer that deduplicates by `event_id` in the same transaction as the business effect. |
| Account | account (`account`) | A Ledger accounting unit with a currency and type. In code — `account`. Not "wallet", not "balance". |
| Entry | entry (`entry`) | One side of a double entry: a debit or credit of an account by an amount. In code — `entry`. |
| Ledger transaction | ledger transaction | A business operation that produces ≥2 entries. In code — `ledger_transaction`. Always distinct from a "DB transaction". |
| DB transaction | DB transaction | An atomicity boundary in PostgreSQL. Never called simply "transaction" next to money. |
| Transfer | transfer (`transfer`) | A business operation between accounts; consists of ledger transactions and entries. |
| Reconciliation | reconciliation | Comparing the internal ledger with an external provider and finding discrepancies. |
| `idempotency_keys` | `idempotency_keys` | A table of idempotency keys with TTL, status, and a stored `response_code`; separate from the permanent `transfers` journal. |
| `ledger_transactions.kind` | `kind` | Ledger transaction type: `transfer`, `refund`, `chargeback`, `capture`, `hold`, `reversal`; link to the source — `ref_tx_id`. |
| Suspense account | suspense | A system account `kind='suspense'` for unresolved amounts during reconciliation; does not replace investigation. |
| AppService | `AppService` | CRD in chapter 06: a description of an application (image, replicas, resources) managed by the operator. |
| Gateway | gateway | TLS-terminating proxy of chapter 07. Not "load balancer", not "ingress". |
| Upstream | upstream | An internal service behind the gateway. |
| Document | document (`document`) | A source file in Sage before chunking. |
| Chunk | chunk | A fragment of a document that is indexed and gets into the model's context. |
| Golden set | golden set | A labeled set of questions with reference answers and `document_id`/`chunk_id` for RAG regression. |

### 3.3. Technical terms

| Term | How we write it in the text | Short definition |
|---|---|---|
| Goroutine | goroutine (`goroutine`) | A lightweight execution thread managed by the runtime; the stack grows as needed. |
| GMP | GMP model | Scheduler: G — goroutine, M — OS thread, P — local queue. `GOMAXPROCS` — number of P. |
| Context | context | A tree of cancellation, deadlines, and request-scoped values; passed as the first argument. |
| Escape analysis | escape analysis | The compiler's decision whether a value lives on the stack or moves to the heap. |
| Goroutine leak | goroutine leak | A goroutine permanently blocked on a channel, mutex, or network. |
| Data race | data race | Concurrent access to memory without synchronization where at least one operation is a write. |
| `errgroup` | `errgroup` | A group of goroutines with the first error and cancellation via `WithContext`. |
| Idempotency | idempotency | Repeating an operation with the same key does not create a new effect. |
| Keyset pagination | keyset pagination | Pages by `(created_at, id)` instead of `OFFSET`. Not "cursor pagination". |
| N+1 | N+1 query | One query spawns N additional queries in a loop; fixed by a join or batch. |
| MVCC | MVCC | A reader sees a snapshot and does not block a writer; `VACUUM` removes old versions. |
| WAL | WAL | Write-ahead log: durability, replication, point-in-time recovery. |
| Isolation level | isolation level | Read Committed / Repeatable Read / Serializable — a set of observable anomalies. |
| SSI | SSI | Optimistic implementation of `SERIALIZABLE`; a conflict yields `40001`, the transaction is retried in full. |
| Write skew | write skew | Two transactions read overlapping data, write to different rows, and together break an invariant. |
| Write amplification | write amplification | Growth in write volume due to indexes, replicas, or compaction. |
| Partition | partition | An ordered log within a topic; ordering is guaranteed only within a partition. |
| Consumer group | consumer group | A group of consumers sharing a topic's partitions; a rebalance redistributes them. |
| At-least-once | at-least-once | Delivery at least once; duplicates are possible and must be handled. |
| Exactly-once | exactly-once | "Exactly one effect": a Kafka transaction plus an idempotent sink. |
| ISR | ISR | In-sync replicas of a partition; with `acks=all` a write waits for their acknowledgment. |
| Consumer lag | consumer lag | The difference between the last offset and the committed one — the main lag signal. |
| DLQ | DLQ | A queue of messages not processed after N attempts; requires an alert and replay. |
| Backpressure | backpressure | Slowing the producer when the consumer can't keep up. |
| Circuit breaker | circuit breaker | After a series of errors, fail fast, then a trial half-open. |
| SLI / SLO / error budget | SLI, SLO, error budget | Measurement → target for it → allowed share of violations; when the budget burns, releases slow down. |
| Burn rate | burn rate | The rate of error budget consumption relative to the target window. |
| pprof | pprof | Profiler for CPU, heap, goroutine, mutex, block. |
| Span / trace | span, trace | A unit of work and a call tree in OpenTelemetry. |
| CRD | CRD | A Kubernetes API extension: a new resource type with a schema and versions. |
| Reconcile loop | reconcile loop | Controller loop: compare desired with observed and take a step toward convergence. |
| Finalizer | finalizer | A marker that prevents deleting an object until the controller's cleanup. |
| SSA | SSA | Server-side apply: the server stores field ownership and resolves conflicts. |
| GitOps | GitOps | Git is the single source of desired state, an agent syncs the cluster. |
| TLS / SNI | TLS, SNI | Encrypted transport; SNI selects a certificate by hostname during the handshake. |
| mTLS | mTLS | TLS where both sides present and verify certificates. |
| PKI / CA | PKI, CA | Key infrastructure and a certificate authority that signs certificates. |
| RAG | RAG | Generating an answer from knowledge fragments retrieved from an external index. |
| Chunking | chunking | Splitting a document into indexable fragments. |
| HNSW / IVFFlat | HNSW, IVFFlat | pgvector ANN indexes: a graph (fast, expensive) and lists (cheaper, weaker recall). |
| BM25 | BM25 | Lexical ranking by frequency and length; `ts_rank_cd` is not BM25. |
| RRF | RRF | Rank fusion: `Σ 1/(k + rank_i)`, usually `k = 60`. |
| Rerank | rerank | Reordering the top-N candidates with a cross-encoder. |
| Recall@k | recall@k | The share of relevant documents that made it into the top-k. |
| Faithfulness | faithfulness | How well the answer is supported by the retrieved context. |
| Prompt injection | prompt injection | Instructions inside data that override the model's behavior. |
| pgx / pgxpool | `pgx`, `pgxpool` | PostgreSQL driver and connection pool; an alternative to `database/sql`, the book's main path. |
| SQLSTATE | SQLSTATE | A five-character PostgreSQL error code: `23505` — unique_violation, `40P01` — deadlock, `40001` — serialization. |
| FX | FX | Currency conversion at a rate; the rate is fixed in the entry, rounding once. |
| Chart of accounts | chart of accounts | A plan of accounts with asset/liability/equity/revenue/expense types and normal balance. |
| Normal balance | normal balance | The side of an account where the balance grows: debit for asset/expense, credit for liability/equity/revenue. |
| Trial balance | trial balance | A report that debit and credit balances of all accounts are equal. |
| Suspense account | suspense account | An account for unresolved amounts: a discrepancy is visible and not lost. |
| Refund / chargeback / partial capture / hold | refund, chargeback, partial capture, hold | Refund, dispute, partial capture, and hold; each is a separate ledger transaction. |
| Hash chain | hash chain | An audit log where each record hashes the previous one; tampering is detectable. |
| Tamper-evident | tamper-evident | The property of a log to detect retroactive modification. |
| Settlement file | settlement file | A provider statement for a period — the input to reconciliation. |
| Fail-open / fail-closed | fail-closed | Behavior when a check fails: allow or block; for money — fail-closed. |
| AML / KYC | AML, KYC | Anti-money laundering and customer verification; a separate loop from anti-fraud. |
| Sanctions screening | sanctions screening | Checking against sanctions lists before an operation. |
| PCI DSS / PSD2 | PCI DSS, PSD2 | Card data standard and the EU payment services directive. |
| Advisory lock | advisory lock | A PostgreSQL lock by numeric key; `pg_advisory_xact_lock` is released on commit/rollback. |
| `SKIP LOCKED` | `SKIP LOCKED` | `SELECT ... FOR UPDATE` that skips locked rows; for queues, not for money. |
| JWT | JWT | A signed token `header.claims.signature`; replaces the password on subsequent requests. Don't confuse with a session — a JWT is verified without the DB, but revoked only via `exp`. |
| RBAC | RBAC | Permissions by role (owner/admin/member) and actions on a resource. Don't confuse with authentication — RBAC answers "what is allowed". |
| Password KDF | bcrypt, argon2id | A slow salted password hash: bcrypt cost 10–12, argon2id m/t/p. Don't confuse with SHA/MD5 — a fast hash can be brute-forced offline. |
| ETag | `ETag` | A resource "fingerprint" in HTTP; with `If-Match` it gives optimistic concurrency at the transport level. Don't confuse with the `version` field — same effect, but in the domain model. |
| SSE | SSE | Server-Sent Events: a one-way event stream from server to client. Don't confuse with WebSocket — that's two-way. |
| Slowloris | slowloris | A DoS attack by slow header sending; keeps a connection open and consumes descriptors. |
| `slog` | `slog` | Structured logging from stdlib (Go 1.21+); fields instead of strings. |
| Request ID | request ID | A request identifier propagated through logs and the response; ties together records of one request. Don't confuse with trace ID — request ID lives in one service. |
| Testcontainers | testcontainers | Bringing up real dependencies (DB, broker) in a container for integration tests. |
| OpenAPI | OpenAPI | A machine-readable HTTP API specification (endpoints, schemas, codes); generates clients and documentation. |
| Fencing token | fencing token | A monotonic lease version number: a stale worker cannot extend someone else's lease. Don't confuse with Redis-lock — a lock protects a short section, fencing protects a task longer than TTL. |
| DB-lease | DB-lease | Taking a background task with a conditional `UPDATE ... WHERE locked_until < now() RETURNING version` + heartbeat. |
| Cache stampede / penetration / avalanche | stampede, penetration, avalanche | Three cache failures: one hot key (`singleflight`), nonexistent keys (negative cache), mass TTL expiration (jitter). |

---

## 4. End-to-End Project architecture

### 4.1. Essence and business task

The book **does not build a single monolith**. It builds **a portfolio of eight independent production-like services** that share a framework, conventions, and a common line of increasing complexity: from a single HTTP service with PostgreSQL to a RAG platform in Kubernetes. The reader solves the same business task at every maturity level: "a service that starts with one command, holds load, can be explained in an interview, and has measurable proof."

Cross-cutting lines that must not be lost:

1. **Service skeleton** (repository structure, layers, config, logs, tests, Docker, CI) appears in chapter 01 and is reused in 02–08 without changes in approach.
2. **Data.** PostgreSQL is the primary store in all chapters; the schema and its invariants evolve from CRUD (01) to money (04) and vectors (08).
3. **Observability** appears as request ID and `slog` in 01, metrics in 02, traces in 03, SLO in 05, and becomes mandatory in 07–08.
4. **Reliability.** Idempotency is introduced in 01 (Idempotency-Key), deepened in 02 (idempotent consumer), becomes an invariant in 04 (money), and remains in 08 (ingest).
5. **PostgreSQL section** — a practical cross-cutting mini-ledger (`accounts`, `ledger_entries`, `transfers`) with 44 assignments; it links chapters 01, 02, 04, 05, 08. This is a simplified learning schema, not a copy of chapter 04; field correspondence — `reference/research/postgresql/02-schema-design.md#alignment-with-the-canonical-schema-of-chapter-04`.

**Reading rule:** each chapter is self-contained. Dependencies in §4.4 are knowledge prerequisites, not mandatory code from the previous chapter. If a chapter requires an artifact, it says so explicitly ("take the service from chapter 01").

### 4.2. Architecture diagram

```mermaid
graph TD
    CORE["01 TaskFlow<br/>HTTP · PostgreSQL · tests · CI"]
    PULSE["02 Pulse<br/>Kafka · outbox · Redis · ClickHouse"]
    MESH["03 Mesh<br/>gRPC · K8s · Helm"]
    LEDGER["04 Ledger<br/>double-entry · isolation · fraud"]
    BEACON["05 Beacon<br/>pprof · k6 · SLO"]
    OPER["06 Operator<br/>CRD · Terraform · GitOps"]
    GATE["07 Gate<br/>TLS · mTLS · proxy"]
    SAGE["08 Sage<br/>RAG · pgvector · eval"]
    PG["PostgreSQL section<br/>6 blocks · mini-ledger"]

    CORE --> PULSE
    CORE --> MESH
    CORE --> LEDGER
    CORE --> BEACON
    MESH --> OPER
    MESH --> GATE
    BEACON --> GATE
    PULSE --> SAGE
    LEDGER --> SAGE
    BEACON --> SAGE
    PG -.-> CORE
    PG -.-> LEDGER
    PG -.-> SAGE
```

Typical flow of one service (common to all chapters):

```text
client → middleware → handler → service → repo → PostgreSQL
                                  │
                                  ├── outbox → relay → Kafka → consumer → ClickHouse
                                  └── metrics / traces / logs → Prometheus / OTel
```

Standard chapter repository skeleton:

```text
cmd/api/main.go          # dependency graph assembly, signals, shutdown
internal/<domain>/       # types, invariants, service, consumer interfaces
internal/postgres/       # pgx repo, row mapping
internal/http/           # handler, middleware, error mapping
migrations/              # goose, forward only
deploy/                  # Dockerfile, compose, Helm chart, manifests
Makefile                 # run, test, lint, migrate-up, bench
.env.example             # all variables without secret values
```

### 4.3. Step-by-step evolution across chapters

| Chapter | Project | What is added to the common core | New component | Proof |
|---|---|---|---|---|
| 01 | TaskFlow | skeleton, layers, `pgx`, migrations, tests, Docker, CI, idempotency | PostgreSQL | `docker compose up` + green CI + OpenAPI |
| 02 | Pulse | events, delivery guarantees, cache, analytics | Kafka, outbox + relay, Redis, ClickHouse | report "no losses or duplicates", consumer lag = 0 |
| 03 | Mesh | contracts, deadlines, metadata, deployment | gRPC, protobuf, Kubernetes, Helm | three services in `kind`, end-to-end request tracing |
| 04 | Ledger | invariants, isolation, money operations, audit | double-entry, SSI, anti-fraud | reconciliation report, no write skew under load |
| 05 | Beacon | measurement and optimization | pprof, k6, Prometheus, OTel, SLO | p99 before/after chart and burn-rate alert |
| 06 | Operator | platform automation | CRD `AppService`, controller-runtime, Terraform, Argo CD | operator idempotently drives the cluster to desired state |
| 07 | Gate | network, security, operations | own CA, mTLS, reverse proxy, hot reload | gateway with mTLS and load test |
| 08 | Sage | data + models + cost | ingestion, chunking, pgvector, hybrid search, eval | recall@k on golden set, stage traces, request cost |

### 4.4. Cross-cutting project conventions

- **One project = one repository = one artifact.** There is no shared monorepo; conventions and skeleton are reused, not code.
- **Config** — from env only, with `.env.example`; defaults are allowed only for local runs.
- **Errors** — values: sentinel → wrap `%w` → typed; transport mapping lives at the handler boundary.
- **Transactions** are opened by the service, not the handler or repo.
- **Interface** is declared by the consumer, in its own package.
- **Idempotency** exists for every operation the client may retry.
- **Time** — `timestamptz`, in code `time.Time` in UTC; money — integer minor units.
- **Secrets** — only env/Secrets; no PII, tokens, or request bodies in logs.
- **Versions** — from §2.1; a version mismatch between chapters is a book error.

### 4.5. Book boundaries

Not included: frontend and mobile development, C++/Rust as separate tracks, GOST cryptography and import-substituted OSes (overview only in 07), LeetCode marathon and certifications, "Go from zero without code". The English track and mock interviews run in parallel but are not chapters.
