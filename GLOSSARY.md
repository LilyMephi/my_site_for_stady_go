# Go / Backend Glossary

Working glossary of the course. The starter set defines the language; a term is considered learned after the user
has applied it in a project and explained it in their own words. The definitions below are concise, not a textbook.

The canonical source is this file. `reference/glossary.html` is generated from it:
`python3 scripts/build_glossary.py`.

## Go and concurrency

**Goroutine**:
A lightweight execution thread managed by the Go runtime; it starts with a small stack that grows as needed.
_Not to be confused with_: an OS thread — there can be thousands of goroutines per thread.

**GMP model**:
The Go scheduler scheme: G (goroutine), M (machine/OS thread), P (processor/local run queue).
_Not to be confused with_: GOMAXPROCS — that's just the number of P, not the number of goroutines.

**Escape analysis**:
The compiler's decision whether a value can live on the stack or must be moved to the heap.
_Not to be confused with_: manual memory management — Go doesn't have it.

**Context**:
A tree of cancellation, deadlines, and request-scoped values passed as the first argument down the call stack.
_Not to be confused with_: global state; values in context are the exception, not the norm.

**GOMEMLIMIT**:
A soft limit on process memory that hints to the GC when to collect more aggressively.
_Not to be confused with_: a hard cgroups limit; the OOM killer is still possible.

**Goroutine leak**:
A goroutine that is blocked forever on a channel, mutex, or network call and cannot finish.
Caught with `goleak` and the `goroutine` profile.
_Not to be confused with_: a memory leak — the cause may be shared, but the symptom is different.

**Channel**:
A typed communication channel between goroutines. A buffered channel does not block the sender while there is room;
an unbuffered channel synchronizes sender and receiver.
_Not to be confused with_: a task queue — a channel doesn't provide at-least-once and doesn't survive restarts.

**`select`**:
A statement that chooses one of several channel operations. If several are ready, the choice is random;
`default` makes the operation non-blocking; a `nil` channel blocks forever.
_Not to be confused with_: `switch` — `select` waits for communication, not a value.

**`errgroup`**:
The `golang.org/x/sync/errgroup` package: a group of goroutines that propagates the first error and cancels the context
via `WithContext`.
_Not to be confused with_: `sync.WaitGroup` — it has no errors or cancellation.

**`singleflight`**:
The `golang.org/x/sync/singleflight` package: collapses concurrent calls with the same key into one.
_Not to be confused with_: a cache — after the call finishes, the result is not stored.

**Middleware (HTTP)**:
A wrapper `func(http.Handler) http.Handler` that performs a cross-cutting task before or after the handler:
recovery, request ID, logging, auth, rate limit.
_Not to be confused with_: a handler — the handler writes the response, middleware wraps it.

**Mutex**:
`sync.Mutex`/`sync.RWMutex` protects shared state from concurrent access.
_Not to be confused with_: a channel — a mutex protects data, a channel transfers ownership.

**Data race**:
Concurrent access to the same memory where at least one operation is a write, without synchronization.
Caught with `go test -race`.
_Not to be confused with_: a logical race — it may not be a data race, but it breaks an invariant.

## Data and SQL

**N+1 query**:
An anti-pattern where one query produces N additional queries in a loop.
_Not to be confused with_: N+1 in Kafka — there it's about partitions and consumers.

**Isolation level**:
A trade-off between concurrency and strictness of transaction visibility: Read Committed, Repeatable Read, Serializable.
_Not to be confused with_: a lock level — isolation describes observable anomalies, not specific locks.

**MVCC (multiversion concurrency control)**:
A mechanism where readers see a snapshot of the data and don't block writers; old row versions
are removed by `VACUUM`.
_Not to be confused with_: locks — MVCC reduces contention but doesn't eliminate write conflicts.

**WAL (write-ahead log)**:
A write-ahead journal: a change first goes to the log, then to the data files. Provides durability,
replication, and point-in-time recovery.
_Not to be confused with_: binlog — that's a different format/level, though the idea is similar.

**SSI (serializable snapshot isolation)**:
The algorithm PostgreSQL uses to implement `SERIALIZABLE`: it tracks dangerous read/write dependencies
and aborts a transaction with `40001`.
_Not to be confused with_: locking all rows — SSI works optimistically.

**Write skew**:
An anomaly where two transactions read overlapping data, write to different rows, and together violate an invariant.
_Not to be confused with_: a lost update — there two transactions write to the same row.

**Idempotency**:
The property of an operation producing the same result when repeated with the same key.
_Not to be confused with_: retry — a retry without idempotency creates duplicates.

**Double-entry ledger**:
Accounting where each transaction produces equal debit and credit, and the sum of all entries per account comes to zero.
_Not to be confused with_: a simple transaction journal without paired entries.

**Outbox**:
A pattern that records an event in the same DB transaction as the business change, followed by publication by a relay process.
_Not to be confused with_: dual write — there the DB and broker are updated separately and can diverge.

**EXPLAIN**:
A PostgreSQL command that shows the query plan. `EXPLAIN (ANALYZE, BUFFERS)` executes the query and shows
actual rows, timing, and page reads.
_Not to be confused with_: cost estimation — a plan without `ANALYZE` is based on statistics, not fact.

**pgx / pgxpool**:
A PostgreSQL driver and connection pool for Go. The main path of the book instead of `database/sql`; provides types,
`CopyFrom`, batch, and a configurable pool.
_Not to be confused with_: `database/sql` — pgx is tied to PostgreSQL, but it's faster and closer to the protocol.

**SQLSTATE**:
A five-character PostgreSQL error code: `23505` — unique_violation, `40P01` — deadlock, `40001` — serialization.
You catch it by code, not by message text.
_Not to be confused with_: error text — text is localized, SQLSTATE is stable.

## Fintech and money

**Minor units**:
An amount in the smallest indivisible unit of a currency: cents, kopecks; `10000` with exponent 2 is 100.00 RUB.
_Not to be confused with_: `float` — minor units are integers and don't lose precision when summed.

**ISO 4217 / exponent**:
The standard for currency codes and the number of decimal places: 2 for RUB/USD, 0 for JPY, 3 for KWD/BHD/TND.

**FX (foreign exchange)**:
Conversion between currencies at an exchange rate; the rate is fixed in the entry, and rounding is performed once.

**Chart of accounts**:
A list of accounts with types asset/liability/equity/revenue/expense and normal balance; it defines what counts
as debit and credit.

**Normal balance**:
The side of an account on which its balance increases: debit for asset/expense, credit for
liability/equity/revenue.

**Trial balance**:
A report where the sums of debit and credit balances of all accounts match; a discrepancy means an error
in the entries.

**Suspense account**:
An account for unresolved amounts: a discrepancy isn't lost but stays pending investigation and doesn't replace a decision.

**Settlement file**:
A provider's settlement file with operations for a period; the source for reconciliation by `provider_ref`, amount, and currency.

**Reconciliation**:
Comparing the ledger with the provider's statement: missing/extra/mismatch; a discrepancy is an incident, not auto-fixing.

**Refund / chargeback / partial capture / hold**:
A return, a disputed return initiated by the payer, a partial capture, and a temporary hold of an amount;
each is a separate ledger transaction referencing the original, not an `UPDATE`.

**Hash chain**:
Each audit record includes the hash of the previous one; tampering after the fact breaks the chain.
_Not to be confused with_: a regular log — there a record can be changed without a trace.

**Tamper-evident**:
A property of a journal where after-the-fact modification is detectable: hash chain, signature, or WORM.

**Fail-open / fail-closed**:
Behavior when a check fails: fail-open lets the operation through, fail-closed blocks it; for money, usually
fail-closed plus a queue for manual review.

**AML / KYC**:
Anti-money laundering and customer due diligence; a separate loop from anti-fraud, with its own rules
and reporting.

**Sanctions screening**:
Checking a counterparty against sanctions lists before an operation; a hit means a block and manual review.

**PCI DSS / PSD2**:
The card data security standard and the EU payment services directive (including SCA); they don't replace
internal anti-fraud.

**Advisory lock**:
A PostgreSQL lock by numeric key: `pg_advisory_xact_lock` is released on commit/rollback,
session-level only explicitly.
_Not to be confused with_: `FOR UPDATE` — an advisory lock is not tied to a table row.

**`SKIP LOCKED`**:
A mode of `SELECT ... FOR UPDATE` that skips already locked rows; suitable for queues,
not for money transfers.

**Idempotency-Key**:
An HTTP header with a retry key; the server stores the key, the body hash, and the saved response so a retry
doesn't create a second transfer.

## HTTP and security

**JWT (JSON Web Token)**:
A signed token of three base64url parts: `header.claims.signature`. Replaces a password on repeated
requests; the signature and claims (`exp`, `iss`, `aud`, `kid`) are verified.
_Not to be confused with_: a session — JWT is verified without querying the DB, but is revoked only by `exp`.

**Access token / Refresh token**:
Access is a short-lived JWT for requests; refresh is a long-lived opaque token for obtaining a new
pair, stored in the DB as a hash and rotated on every refresh.
_Not to be confused with_: a session — refresh is stateful, access is stateless.

**Claims**:
JWT payload fields: `sub`, `exp`, `iss`, `aud`, `jti`, `kid`, and application-specific ones (`user_id`, `team_id`, `role`).
_Not to be confused with_: the signature — claims are read without a key, the signature confirms integrity.

**`kid` (key ID)**:
The key identifier in the JWT header; it selects the key during rotation.
_Not to be confused with_: `jti` — `kid` is about the key, `jti` is about the specific token.

**Graceful shutdown**:
Controlled termination: the server stops accepting new connections, drains in-flight
requests, closes pools, and exits with code 0.
_Not to be confused with_: `Close`/`SIGKILL` — those drop connections immediately.

**RBAC (role-based access control)**:
Granting permissions by roles (owner/admin/member) and actions on a resource.
_Not to be confused with_: authentication — RBAC answers "what is allowed", not "who you are".

**Password KDF (bcrypt / argon2id)**:
A slow salted password hash: bcrypt cost 10–12, argon2id m/t/p. Slowness makes offline brute force expensive.
_Not to be confused with_: SHA/MD5 — a fast hash is brute-forced at billions per second.

**ETag / If-Match**:
An HTTP optimistic concurrency mechanism: `ETag` is a "fingerprint" of the resource, `If-Match` sends it back;
the server responds `412` if the fingerprint is stale.
_Not to be confused with_: a `version` field — the same effect, but inside the domain model rather than transport.

**SSE (Server-Sent Events)**:
A one-way stream of events from server to client over a single HTTP connection.
_Not to be confused with_: WebSocket — there the exchange is bidirectional.

**Slowloris**:
A DoS attack: the client sends headers a byte at a time and keeps the connection open; treated with `ReadHeaderTimeout`.
_Not to be confused with_: a normal body read timeout — slowloris attacks the header phase.

## Distributed systems

**Partition**:
An ordered log within a topic; ordering is guaranteed only within a single partition.
_Not to be confused with_: a replica — a replica is a copy of a partition for fault tolerance.

**Consumer group**:
A group of consumers sharing a topic's partitions; a rebalance redistributes partitions when membership changes.
_Not to be confused with_: a subscription — subscribing to a topic doesn't guarantee every consumer gets every message.

**At-least-once**:
A guarantee that a message is delivered at least once; duplicates are possible.
_Not to be confused with_: exactly-once — in practice you more often get effectively-once through an idempotent consumer.

**Exactly-once**:
A guarantee of "exactly one effect" for the whole chain: a Kafka transaction plus an idempotent sink.
_Not to be confused with_: a single-broker setting — exactly-once isn't free and doesn't cover external systems.

**Idempotent consumer**:
A consumer that doesn't create a repeated effect when a message is redelivered: deduplication by
`event_id` in the same transaction as the business change.
_Not to be confused with_: "just a unique index" without a transaction.

**ISR (in-sync replicas)**:
Partitions' replicas that keep up with the leader. With `acks=all`, a write is acknowledged when it has been accepted
by all ISR (subject to `min.insync.replicas`).
_Not to be confused with_: the number of replicas — a replica can be outside the ISR and not participate in acknowledgment.

**Acks**:
Kafka write acknowledgment mode: `0` — don't wait, `1` — wait for the leader, `all` — wait for ISR.
_Not to be confused with_: a processing guarantee — an ack is about writing to the log, not about a business effect.

**Consumer lag**:
The difference between the last offset in a partition and the consumer's committed offset. The main signal of lagging.
_Not to be confused with_: a consumer error — lag grows both with slow processing and when the consumer stops.

**DLQ (dead letter queue)**:
A topic/queue for messages that couldn't be processed after N attempts.
_Not to be confused with_: the main event stream — a DLQ requires an alert and a replay procedure.

**Schema registry**:
A store of message contracts (Avro/Protobuf/JSON Schema) with compatibility checking.
_Not to be confused with_: API documentation — the registry validates the schema at the boundary, it doesn't describe meaning.

**Backpressure**:
A mechanism for slowing down a producer or sender when a consumer can't keep up with the stream.
_Not to be confused with_: rate limiting — rate limiting restricts input, backpressure signals overload.

**Fencing token**:
A monotonic version number of a lease: each takeover of a task increments it, and a stale executor
cannot renew someone else's lease or write a result on behalf of the old owner.
_Not to be confused with_: a Redis lock — a lock protects a short section, fencing is needed when a task lives longer than the TTL.

**DB-lease**:
Acquiring a background task with a conditional `UPDATE ... WHERE (locked_until IS NULL OR locked_until < now())
RETURNING version` with a periodic heartbeat; the takeover is recorded by version.
_Not to be confused with_: a pessimistic lock for the whole transaction — a lease outlives the transaction and expires on its own.

**Cache stampede / penetration / avalanche**:
Three cache failures: stampede — a surge of misses on a hot key (treated with `singleflight`); penetration —
requests for nonexistent keys (negative cache); avalanche — mass TTL expiration (jitter).
_Not to be confused with_: stampede and avalanche are about different causes of simultaneous load: one key versus all at once.

**Circuit breaker**:
Protection against cascading failure: after a series of errors the breaker opens and returns an error quickly,
then tries half-open.
_Not to be confused with_: retry — retry repeats, a breaker stops attempts.

**Rate limiting**:
Limiting request rate. Token bucket allows bursts; fixed window counts in a fixed window;
sliding window is more accurate but more expensive.
_Not to be confused with_: backpressure — a limit sits at the input rather than reacting to consumer overload.

**Hedged request**:
Duplicating a request after p95 to cover the tail. Only for idempotent operations.
_Not to be confused with_: retry — a hedge is sent in parallel, not after an error.

**Bulkhead**:
Isolating resources per dependency (separate pools, semaphores): a failure of one dependency doesn't consume
everyone else's resources.
_Not to be confused with_: rate limiting — a bulkhead reserves resources, a rate limit restricts input.

**Load shedding**:
Quickly rejecting some requests under overload (`429`/`ResourceExhausted`) instead of letting a queue build up.
_Not to be confused with_: backpressure — shedding drops requests, backpressure slows down the producer.

## gRPC, protobuf and Kubernetes

**buf**:
A protobuf management tool: `buf lint`, `buf breaking`, `buf generate` check style,
contract compatibility, and generate code.
_Not to be confused with_: protoc — buf orchestrates protobuf using protoc plugins under the hood.

**Wire format**:
The binary protobuf encoding: a field is written as a tag "field number + wire type", then a value.
_Not to be confused with_: JSON — the wire format is binary and more compact, but not human-readable.

**Zigzag**:
Encoding signed integers before varint: `0→0, -1→1, 1→2`; keeps the varint short for negatives.
_Not to be confused with_: varint — zigzag transforms the value, varint encodes the already unsigned result.

**grpc-gateway**:
A generator of an HTTP server from `google.api.http` proto annotations: translates a REST request into a gRPC call.
_Not to be confused with_: a manual HTTP handler — the gateway is generated from the contract and doesn't diverge from it.

**traceparent**:
A W3C Trace Context header in the format `version-trace_id-span_id-flags`; carries trace identifiers
between services.
_Not to be confused with_: a request ID — a request ID lives in one service, a trace ID spans the whole system.

**OpenTelemetry (OTel) / Collector**:
An SDK for instrumenting and exporting signals; the Collector is a proxy that receives OTLP and
routes it to backends (Tempo/Jaeger for traces, Prometheus for metrics).
_Not to be confused with_: OTel is not a storage; it's an SDK and a delivery pipeline for signals.

**QoS (Pod)**:
A pod's class Guaranteed/Burstable/BestEffort, determined by requests/limits; decides eviction order.
_Not to be confused with_: network QoS (traffic priority) — that's a different mechanism.

**PDB (PodDisruptionBudget)**:
A limit on the number of pods that can be evicted simultaneously during node maintenance.
_Not to be confused with_: HPA — PDB limits disruption, HPA manages the replica count.

**HPA (HorizontalPodAutoscaler)**:
Scales the number of replicas by metrics (CPU out of the box, custom ones via an adapter).
_Not to be confused with_: VPA — VPA changes a pod's requests/limits, HPA changes the number of replicas.

**metrics-server**:
A Kubernetes component that collects pod metrics and serves them via the API; required for CPU-based HPA.
_Not to be confused with_: Prometheus — metrics-server stores only current metrics, without history.

**EndpointSlice**:
A set of slices of addresses behind a Service; a scalable replacement for the single Endpoints object.
_Not to be confused with_: Endpoints — one big object versus a set of slices of roughly 100 addresses each.

**NetworkPolicy**:
L3/L4 pod isolation: rules for which pods can talk to each other.
_Not to be confused with_: a Service — a Service opens access, a NetworkPolicy restricts it.

**bufconn**:
An in-memory listener for gRPC tests: behaves like a network connection but doesn't occupy a port.
_Not to be confused with_: a real port — bufconn doesn't test the network or TLS.

**grpcurl**:
A gRPC CLI client, like `curl` for REST.
_Not to be confused with_: `curl` — curl doesn't understand gRPC/HTTP/2 framing.

## Infrastructure and operations

**SLO / SLI / error budget**:
**SLI** is a measurement (fraction of successful requests), **SLO** is a target for an SLI (99.9% over 30 days),
**error budget** is the allowed error fraction; when the budget burns out, releases slow down.
_Not to be confused with_: an SLA — a legal promise with penalties.

**Reconcile loop**:
A Kubernetes controller loop: compare the desired state with the observed state and take a step toward bringing them closer.
_Not to be confused with_: an event handler — an event handler only triggers reconciliation, it doesn't execute business logic.

**CRD (Custom Resource Definition)**:
A Kubernetes API extension that adds a new resource type with a schema, versions, and a status subresource.
_Not to be confused with_: a ConfigMap — a CRD describes a schema and behavior, not just data.

**Finalizer**:
A marker on a Kubernetes object that prevents its deletion until the controller performs cleanup.
_Not to be confused with_: ownerReference — ownerRef controls garbage collection, a finalizer blocks deletion.

**Webhook**:
A Kubernetes admission hook: validating rejects an object, mutating sets defaults. Requires TLS.
_Not to be confused with_: CRD validation — a webhook is needed for logic that can't be expressed by a schema.

**SSA (server-side apply)**:
A manifest application mechanism where the API server stores field ownership and detects conflicts.
_Not to be confused with_: client-side `kubectl apply` — SSA moves the merge to the server.

**Leader election**:
Choosing one active controller instance to avoid split-brain.
_Not to be confused with_: load balancing — there's one leader, the rest wait.

**mTLS (mutual TLS)**:
TLS where both sides present and verify certificates.
_Not to be confused with_: regular TLS — there the server authenticates, and the client usually doesn't.

**Observability**:
The ability to understand the internal state of a system from its external signals: metrics, logs, and traces.
_Not to be confused with_: monitoring — monitoring answers known questions, observability helps ask new ones.

**Docker Compose**:
A tool for running a multi-container project from `docker-compose.yml`: services, network, volumes,
healthcheck, and startup order.
_Not to be confused with_: a Dockerfile — a Dockerfile builds one image, Compose runs several services.

**Healthcheck**:
A command or HTTP probe by which Compose/Kubernetes knows whether a container is ready to receive traffic.
_Not to be confused with_: `depends_on` without `condition` — it waits only for start, not readiness.

**GitHub Actions workflow**:
A YAML file in `.github/workflows/` that is triggered by an event (`push`, `pull_request`) and consists
of jobs and steps.
_Not to be confused with_: GitOps — a workflow runs CI, GitOps delivers state to the cluster.

**Job / Runner / Step**:
A job is a set of steps on one runner; a runner is the machine that executes a job; a step is a single `uses` or
`run`.
_Not to be confused with_: a workflow — a workflow combines several jobs.

**GitOps**:
A model where Git is the single source of desired state and an agent (Argo CD, Flux) syncs the cluster.
_Not to be confused with_: CI — CI builds and tests, GitOps delivers state.

**eBPF**:
A technology for running programs in the Linux kernel on events (kprobe, tracepoint, XDP) without kernel modules.
_Not to be confused with_: regular profiling — eBPF can change behavior and requires privileges.

**slog**:
A structured logging package from the stdlib (Go 1.21+). Logs are fields (`key=value`), not strings.
_Not to be confused with_: `log` — `slog` provides levels, attributes, and JSON/text handlers.

**`slog.Handler`**:
The record receiver interface: `Enabled`, `Handle`, `WithAttrs`, `WithGroup`.
_Not to be confused with_: `http.Handler` — these are different interfaces.

**`slog.Record` / `slog.Attr`**:
`Record` is one record (time, level, message, `PC`, attributes); `Attr` is a typed key-value
pair.
_Not to be confused with_: a `map` — attributes are ordered and preserve their type.

**`LogValuer`**:
The `LogValue() slog.Value` interface for a custom representation of a value in a log, e.g. redaction.
_Not to be confused with_: `fmt.Stringer` — `slog` calls `LogValue`, not `String`.

**Request ID**:
A request identifier that runs through all logs and is returned to the client; links records of a single request.
_Not to be confused with_: a trace ID — a request ID lives in one service, a trace ID spans the whole system.

**Testcontainers**:
A library that spins up real dependencies (PostgreSQL, Kafka, Redis) in a container for integration tests.
_Not to be confused with_: mocks — Testcontainers catches SQL/protocol errors that a fake repository won't.

**OpenAPI**:
A machine-readable HTTP API specification: paths, request/response schemas, error codes. Generates clients and documentation.
_Not to be confused with_: an implementation — OpenAPI describes the contract, it doesn't dictate its execution.

## AI / RAG

**Embedding**:
A fixed-dimensionality vector encoding the semantics of text; texts close in meaning produce close vectors.
_Not to be confused with_: a token — a token is a unit of splitting, not a vector.

**Chunking**:
Splitting a document into fragments that are indexed and placed into the model's context.
_Not to be confused with_: tokenization — chunking splits the document, tokenization splits text into tokens.

**RAG (Retrieval-Augmented Generation)**:
An approach where a model generates an answer grounded in fragments of knowledge found in an external index.
_Not to be confused with_: fine-tuning — there knowledge is baked into the model's weights rather than inserted into the context.

**HNSW**:
A graph ANN index: a multi-layer graph with parameters `m`, `ef_construction`, `ef_search`.
Fast search, but expensive construction and memory.
_Not to be confused with_: exact search — HNSW trades recall for speed.

**IVFFlat**:
An ANN index that divides vectors into lists and searches the nearest ones. Builds faster and uses less memory,
but usually loses to HNSW on speed-recall.
_Not to be confused with_: HNSW — IVFFlat has training (`lists`), HNSW doesn't.

**BM25**:
A lexical ranking function (term frequency + saturation + document length). In PostgreSQL
`ts_rank_cd` is not BM25 but cover density.
_Not to be confused with_: vector search — BM25 catches exact terms, but not synonyms.

**RRF (Reciprocal Rank Fusion)**:
A way to combine several rankings: `score = Σ 1/(k + rank_i)`, usually `k ≈ 60`.
_Not to be confused with_: score normalization — RRF works with ranks, not absolute scores.

**Rerank**:
The second stage of retrieval: a cross-encoder reorders the top-N candidates. More accurate, but adds latency and cost.
_Not to be confused with_: retrieval — rerank doesn't find new documents, it reorders the ones already found.

**Recall@k**:
The fraction of relevant documents that made it into the top-k. If a question has one gold document, it's hit rate@k.
_Not to be confused with_: precision — recall answers "did we find everything", precision answers "how much of what we found is relevant".

**Faithfulness**:
How well an answer is supported by the retrieved context. Measured by LLM-as-judge or manual annotation.
_Not to be confused with_: answer relevance — an answer can be on topic but not supported by the context.

**Golden set**:
A labeled set of questions with reference answers and `document_id`/`chunk_id` for regression evaluation of RAG.
_Not to be confused with_: a training set — a golden set doesn't train the model, it tests the pipeline.

**Prompt injection**:
An attack where a document or user input contains instructions that override the model's behavior.
_Not to be confused with_: jailbreak — injection arrives through data, not through a direct prompt.

**LLM-as-judge**:
Evaluating answers with another model. Convenient and cheap, but biased; calibrated on manual annotation.
_Not to be confused with_: truth — a judge can be wrong and favor its own style.
