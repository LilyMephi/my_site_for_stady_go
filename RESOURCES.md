# Go / Backend Resources

A curated set of sources for the mission "Middle Go Developer". Rule: **primary source first, article second**.
Everything not marked as "opinion" is verified against official documentation or a book.

## Research notes

- [reference/research/index.md](./reference/research/index.md) — P1 evidence base: facts, links,
  implications for projects, misconceptions. Start verifying a disputed claim here.
- [reference/research/postgresql/README.md](./reference/research/postgresql/README.md) — a PostgreSQL
  learning course for Go: SQL, schema, transactions, idempotency/outbox, performance, pgx/sqlc.
- [postgresql/index.html](./postgresql/index.html) — HTML section of the course with navigation, practice,
  cheat sheet and test.

## Knowledge

### Go: language and idioms

- [The Go Programming Language Specification](https://go.dev/ref/spec)
  The only authority on language semantics. Use for: disputed questions about types, interfaces, channels, `defer`.
- [Effective Go](https://go.dev/doc/effective_go)
  Idiomatic Go from the language team. Use for: style, naming, composition, error handling.
- [Go Blog](https://go.dev/blog/)
  Primary source on language evolution, the scheduler, GC, profiling. Use for: "why it works this way".
- [Go by Example](https://gobyexample.com/)
  Short runnable examples. Use for: a quick syntax refresh before a project.
- [Learn Go with Tests](https://quii.gitbook.io/learn-go-with-tests)
  A TDD approach to the language. Use for: first tests, table-driven, `httptest`.
- [100 Go Mistakes and How to Avoid Them](https://100go.co/)
  A catalog of common mistakes with analysis. Use for: code review of your own code.
- [Go Code Review Comments](https://go.dev/wiki/CodeReviewComments)
  What Go reviewers consider important. Use for: self-review before submitting a project.
- [Uber Go Style Guide](https://github.com/uber-go/guide)
  A practical production-grade style guide. Use for: package structure, errors, concurrency.
- [Google Go Style Guide](https://google.github.io/styleguide/go/)
  Another production standard. Use for: disputed style questions.
- [A Guide to the Go Garbage Collector](https://go.dev/doc/gc-guide)
  Official explanation of GC, `GOGC`, `GOMEMLIMIT`, escape analysis. Use for: project 05 and memory
  questions in interviews.

### Concurrency and internals

- [Go runtime: `proc.go`](https://github.com/golang/go/blob/master/src/runtime/proc.go)
  Source of the G-M-P scheduler. Use for: understanding `GOMAXPROCS`, locks, goroutine migration
  (read together with the comments on `findrunnable` and `schedule`).
- [Go Memory Model](https://go.dev/ref/mem)
  Happens-before and data races. Use for: `sync`, `atomic`, channels, `-race`.
- [Go Blog: Profiling Go Programs](https://go.dev/blog/pprof)
  A practical introduction to pprof. Use for: CPU/heap profiles.
- [Diagnostics](https://go.dev/doc/diagnostics)
  Official map of diagnostic tools. Use for: pprof, trace, GODEBUG, race.
- [Package `runtime/pprof`](https://pkg.go.dev/runtime/pprof)
  Profiling API. Use for: manual and server-side profiling.
- [Package `runtime/trace`](https://pkg.go.dev/runtime/trace)
  Scheduler and goroutine tracing. Use for: latency and blocking.
- [Package `sync`](https://pkg.go.dev/sync)
  `Mutex`, `RWMutex`, `WaitGroup`, `Once`, `Pool`. Use for: synchronization.
- [Package `context`](https://pkg.go.dev/context)
  Canonical semantics of cancellation and deadlines. Use for: HTTP/gRPC/DB.
- [Package `errors`](https://pkg.go.dev/errors)
  `Is`, `As`, `Join`, `Unwrap`. Use for: error hierarchies.

### HTTP, API, testing

- [Package `net/http`](https://pkg.go.dev/net/http)
  Server, client, middleware, timeouts. Use for: REST API and proxy.
- [Package `net/http/httptest`](https://pkg.go.dev/net/http/httptest)
  Test servers and requests. Use for: handler tests without a network.
- [Go 1.22 `ServeMux` patterns](https://go.dev/blog/routing-enhancements)
  Methods and path parameters in the standard router. Use for: routing without a framework.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0)
  API contract. Use for: description and client generation.
- [JSON RFC 8259](https://www.rfc-editor.org/rfc/rfc8259)
  JSON format. Use for: disputed encoding cases.
- [HTTP Semantics RFC 9110](https://www.rfc-editor.org/rfc/rfc9110)
  Methods, codes, idempotency. Use for: correct REST.
- [HTTP Caching RFC 9111](https://www.rfc-editor.org/rfc/rfc9111.html)
  `Cache-Control`, `ETag`, validation. Use for: caching and conditional requests.
- [Problem Details RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html)
  Standard API error format. Use for: a unified error contract.
- [golangci-lint](https://golangci-lint.run/)
  Meta-linter. Use for: CI and local pre-commit.

### SQL and PostgreSQL

- [PostgreSQL Documentation](https://www.postgresql.org/docs/current/)
  Primary source on everything. Use for: SQL, indexes, transactions, replication.
- [PostgreSQL: Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
  Isolation levels and anomalies. Use for: fintech project and concurrency.
- [PostgreSQL: Concurrency Control (MVCC)](https://www.postgresql.org/docs/current/mvcc.html)
  Snapshots, vacuum, SSI. Use for: explaining MVCC and serialization anomalies.
- [PostgreSQL: Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html)
  Table/row locks, deadlocks, advisory locks. Use for: project 04 and concurrent updates.
- [PostgreSQL: Index Types](https://www.postgresql.org/docs/current/indexes-types.html)
  B-tree, GIN, GiST, BRIN. Use for: choosing an index for a query.
- [Use The Index, Luke!](https://use-the-index-luke.com/)
  Indexes and query plans without fluff. Use for: EXPLAIN and optimization.
- [PostgreSQL: EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html)
  Reading plans. Use for: `EXPLAIN (ANALYZE, BUFFERS)`.
- [PostgreSQL: pg_stat_statements](https://www.postgresql.org/docs/current/pgstatstatements.html)
  Finding heavy queries. Use for: SQL profiling.
- [database/sql](https://pkg.go.dev/database/sql)
  Connection pool and settings. Use for: comparison with pgx.
- [pgxpool](https://pkg.go.dev/github.com/jackc/pgx/v5/pgxpool)
  pgx pool. Use for: `MaxConns`, `MaxConnLifetime`, `HealthCheckPeriod`.
- [pgx](https://github.com/jackc/pgx)
  Driver and pool for PostgreSQL. Use for: primary database access.
- [sqlc](https://sqlc.dev/)
  Generating type-safe Go from SQL. Use for: repository layer.
- [goose](https://github.com/pressly/goose)
  Migrations. Use for: schema versioning.
- [Testcontainers for Go](https://golang.testcontainers.org/)
  Real dependencies in tests. Use for: integration tests with Postgres/Kafka.

### Kafka and event-driven

- [Apache Kafka Documentation](https://kafka.apache.org/documentation/)
  Primary source: topics, partitions, consumer groups, guarantees. Use for: theory.
- [Kafka: Design](https://kafka.apache.org/documentation/#design)
  Internal design. Use for: why ordering exists only within a partition.
- [Redpanda Docs](https://docs.redpanda.com/home/)
  A Kafka-compatible broker for local development. Use for: docker-compose without ZooKeeper.
- [franz-go](https://github.com/twmb/franz-go)
  Idiomatic Kafka client. Use for: producer/consumer.
- [Confluent Developer](https://developer.confluent.io/)
  Kafka learning materials. Use for: patterns, schema registry.
- [Designing Data-Intensive Applications](https://dataintensive.net/)
  Kleppmann's book. Use for: consistency, replication, event streams.

### gRPC and protobuf

- [gRPC Documentation](https://grpc.io/docs/)
  Concepts and language guides. Use for: unary/streaming, deadlines, interceptors.
- [Protocol Buffers Language Guide (proto3)](https://protobuf.dev/programming-guides/proto3/)
  Syntax and compatibility rules. Use for: contracts.
- [Buf](https://buf.build/docs/)
  Linting and breaking-change detection for proto. Use for: contract CI.
- [grpc-gateway](https://grpc-ecosystem.github.io/grpc-gateway/)
  REST ↔ gRPC. Use for: external API.
- [gRPC Go: Interceptors](https://grpc.io/docs/guides/interceptors/)
  Middleware for gRPC. Use for: auth, logging, tracing.

### Kubernetes, Docker, IaC

- [Kubernetes Documentation](https://kubernetes.io/docs/)
  Primary source. Use for: Deployment, Service, probes, HPA, RBAC.
- [Kubebuilder Book](https://book.kubebuilder.io/)
  Operators and CRDs. Use for: project 06.
- [controller-runtime](https://pkg.go.dev/sigs.k8s.io/controller-runtime)
  Operator API. Use for: reconciler.
- [Helm Docs](https://helm.sh/docs/)
  Charts and templates. Use for: packaging services.
- [Terraform Docs](https://developer.hashicorp.com/terraform/docs)
  Providers, state, modules. Use for: infrastructure as code.
- [Docker Docs: Multi-stage builds](https://docs.docker.com/build/building/multi-stage/)
  Small images. Use for: Go services.
- [Distroless](https://github.com/GoogleContainerTools/distroless)
  Minimal runtime images. Use for: production Dockerfile.
- [kind](https://kind.sigs.k8s.io/)
  Local Kubernetes in Docker. Use for: practice without the cloud.
- [Argo CD](https://argo-cd.readthedocs.io/)
  GitOps. Use for: CD.

### Observability and SRE

- [Prometheus Documentation](https://prometheus.io/docs/)
  Metrics and PromQL. Use for: instrumentation.
- [OpenTelemetry Docs](https://opentelemetry.io/docs/)
  Traces, metrics, logs. Use for: OTel SDK in Go.
- [Google SRE Book](https://sre.google/books/)
  SLI/SLO, error budget, on-call. Use for: production thinking.
- [Grafana Docs](https://grafana.com/docs/)
  Dashboards. Use for: visualization.
- [k6 Docs](https://k6.io/docs/)
  Load testing. Use for: SLO checks.
- [slog](https://pkg.go.dev/log/slog)
  Structured logs in the stdlib. Use for: logging.
- [OpenTelemetry Go](https://pkg.go.dev/go.opentelemetry.io/otel)
  Tracing API. Use for: spans.

### Redis, ClickHouse, search

- [Redis Documentation](https://redis.io/docs/latest/)
  Data structures, TTL, eviction. Use for: caching and rate limiting.
- [Redis: Distributed Locks](https://redis.io/docs/latest/develop/use/patterns/distributed-locks/)
  Redlock and its limitations. Use for: critical analysis.
- [ClickHouse Documentation](https://clickhouse.com/docs)
  MergeTree, aggregates, materialized views. Use for: analytics.
- [ClickHouse: Vector Search](https://clickhouse.com/docs/en/engines/table-engines/mergetree-family/annindexes)
  ANN indexes. Use for: RAG project.
- [pgvector](https://github.com/pgvector/pgvector)
  Vector search in PostgreSQL. Use for: RAG project.
- [Elasticsearch Guide](https://www.elastic.co/guide/en/elasticsearch/reference/current/index.html)
  Full-text search. Use for: an alternative to ClickHouse.

### Security, TLS, networking

- [Package `crypto/tls`](https://pkg.go.dev/crypto/tls)
  TLS in Go. Use for: mTLS, certificates.
- [Package `crypto/x509`](https://pkg.go.dev/crypto/x509)
  Parsing and verifying certificates. Use for: PKI.
- [Cloudflare Blog: TLS/PKI](https://blog.cloudflare.com/)
  Production TLS practice. Use for: handshake, OCSP, mTLS.
- [Package `net/http/httputil`](https://pkg.go.dev/net/http/httputil#ReverseProxy)
  Reverse proxy from the stdlib. Use for: gateway.
- [cilium/ebpf](https://github.com/cilium/ebpf)
  eBPF in Go. Use for: optional track of project 07.
- [OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x11-t10/)
  API threats. Use for: security review.

### AI / RAG

- [pgvector README](https://github.com/pgvector/pgvector)
  HNSW/IVF, distance operators. Use for: index.
- [OpenAI Cookbook](https://cookbook.openai.com/)
  RAG recipes, embeddings, evaluation. Use for: practice.
- [Anthropic Engineering](https://www.anthropic.com/engineering)
  Articles on context engineering and RAG. Use for: pipeline design.
- [Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks (Lewis et al.)](https://arxiv.org/abs/2005.11401)
  The original RAG paper. Use for: basic theory.
- [RAG Survey (Gao et al., 2023)](https://arxiv.org/abs/2312.10997)
  A systematic survey. Use for: terminology and taxonomy.

### Market and career

- [go_middle_market.md](./go_middle_market.md)
  Local analysis of the Russian/foreign market, snapshot 04.12.2026. Use for: prioritizing topics and salary ranges.
- [Go Developer Survey 2025](https://go.dev/blog/survey2025)
  What Go developers actually use. Use for: stack context.
- [Stack Overflow Developer Survey 2025](https://survey.stackoverflow.co/2025/technology)
  Popularity and "admired" of Go. Use for: motivation and market.

### English and interviews

- [Tech Interview Handbook](https://www.techinterviewhandbook.org/)
  An open guide to technical and behavioral interviews. Use for: answer structure, STAR, preparation
  for interviews in English.
- [Cambridge English: B2 First](https://www.cambridgeenglish.org/exams-and-tests/first/)
  Official description of level B2 and the exam format. Use for: level calibration and speaking criteria.
- [BBC Learning English](https://www.bbc.co.uk/learningenglish/)
  Free listening and vocabulary materials. Use for: daily 20–30 minute practice.
- [System Design Primer](https://github.com/donnemartin/system-design-primer)
  An open system design resource. Use for: mock interviews and explaining trade-offs in English.

## Wisdom (Communities)

- [r/golang](https://www.reddit.com/r/golang/)
  A large moderated community. Use for: code review, idiom questions.
- [Gophers Slack](https://invite.slack.golangbridge.org/)
  The official Go Slack channel. Use for: quick questions and networking.
- [Go Forum](https://forum.golangbridge.org/)
  A forum with an archive of answers. Use for: searching by errors.
- [Stack Overflow: go](https://stackoverflow.com/questions/tagged/go)
  Answer database. Use for: specific compile/runtime errors.
- [CNCF Slack](https://cloud-native.slack.com/)
  Kubernetes, Prometheus, OTel. Invite-only; look for the current link on `cncf.io`.
  Use for: infrastructure questions.
- [r/ExperiencedDevs](https://www.reddit.com/r/ExperiencedDevs/)
  Career and interviews. Use for: discussing levels and offers.
- [ODS / Highload++](https://ods.ai/)
  Russian data and highload conferences. Use for: talks and networking.
- [Golang Moscow / Go SPb meetups](https://www.meetup.com/)
  Local meetups. Use for: live talks and networking.
- [Hacker News: Who is hiring?](https://news.ycombinator.com/)
  International market. Use for: understanding requirements.

## Gaps

- There is no single Russian-language project-based course covering the full production stack; the course is assembled from primary sources.
- There is no public data on Middle Go salary ranges in Russia with a large sample (hh.ru hides 80% of salaries).
- There is no free cloud environment that fully replicates AWS/EKS; we use LocalStack/kind and flag the differences.
- English B2+ is a separate track; the user's goal is remote abroad, so 30–45 minutes a day and
  mock interviews in English are mandatory. A diagnostic level test (CEFR) is needed in the first week.

## Community notes

The user has not yet expressed a preference against communities. If they ask not to participate — record it here
and do not suggest them in future sessions.
