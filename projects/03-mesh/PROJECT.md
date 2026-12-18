# Project 03 — Mesh: gRPC microservices and Kubernetes

> Part of the Middle Go course. Course mission: [MISSION.md](../../MISSION.md).
> Briefing: [lesson 0003](../../lessons/0003-project-mesh.html).
> **Level:** middle · **Time:** 50–60 h · **Prerequisites:** project 01 (HTTP, SQL, Docker, basic tests).
> **Stack:** Go 1.27 · protobuf · gRPC · PostgreSQL 19 · Docker · kind · Helm.

## Application Skeleton

### 1. Overview and Scope

Mesh is a gRPC microservices system with a REST gateway, running on Kubernetes. Three gRPC services (`auth`, `catalog`, `orders`) share one PostgreSQL database (a course simplification — service boundaries are enforced in code, not separate schemas). A `grpc-gateway` REST gateway exposes HTTP endpoints. Clients authenticate via JWT issued by `auth`; `catalog` reads are public while orders require a valid token. Protobuf contracts are versioned with `buf`, and services communicate over gRPC with deadlines, retries (idempotent only), circuit breakers, and OpenTelemetry traces.

The theory supports milestones M0–M6:

- **M0 (contracts):** `proto/`, `buf.yaml`, `buf.gen.yaml`, code generation, health service, `buf lint`/`buf breaking` in CI.
- **M1 (auth service):** register/login, bcrypt/argon2id, JWT, gRPC server with interceptors, validation, error mapping.
- **M2 (catalog + orders):** product CRUD, order creation, cross-service gRPC calls with deadlines, server-streaming `WatchProducts`.
- **M3 (REST gateway):** grpc-gateway with `google.api.http`, gRPC→HTTP error mapping, CORS, OpenAPI from proto.
- **M4 (Kubernetes + Helm):** kind cluster, Deployments/Services, headless service + client-side LB, probes, resources, HPA, PDB, Helm chart.
- **M5 (observability + resilience):** OTel interceptors → Jaeger, Prometheus metrics, retry/circuit breaker/bulkhead, graceful stop.
- **M6 (tests + docs):** integration test gateway→auth→catalog→orders, load test, README, runbook.

Key terms and mental model:

- **Protobuf contracts first:** services agree on a `.proto` file; Go code is generated with `buf generate`; breaking changes are caught by `buf breaking` in CI.
- **gRPC deadlines:** every RPC carries a `context.WithTimeout`; a child deadline must be shorter than the parent budget. `DeadlineExceeded` is not retried.
- **Metadata propagation:** `authorization`, `x-request-id`, `traceparent` flow between services via gRPC metadata / W3C Trace Context so a single request can be traced across `gateway → auth → catalog → orders`.
- **Retry only idempotent calls:** `GetProduct` and `WatchProducts` are safe to retry; `CreateOrder` is not. Retryable codes are `Unavailable` and `Aborted`; `InvalidArgument`, `Unauthenticated`, `DeadlineExceeded` are never retried.
- **Headless service + client-side LB:** catalog is exposed via a headless Service; clients resolve pod IPs directly and round-robin between them (no Envoy/Linkerd mesh in MVP).

### 2. Textual Explanation of How It Works

**Registration and login.** A client calls `auth.v1.AuthService/Login` (unary gRPC) with `{email, password}`. The auth service hashes the password with bcrypt/argon2id, verifies it, issues a JWT with `exp`, `iss`, `aud`, `sub`, and returns `{token}` in a `LoginResponse`. Wrong password → `codes.Unauthenticated` (mapped to HTTP `401` by the gateway).

**Authenticated flow.** The client sends the JWT in `Authorization: Bearer <token>` (gRPC metadata `authorization`). Each service's JWT interceptor verifies signature, algorithm allowlist, `exp`, `iss`, `aud`, and extracts `sub`. Metadata `authorization` and `x-request-id` are propagated to downstream services via `metadata.AppendToOutgoingContext` / `metadata.FromIncomingContext`.

**Catalog and orders.** `catalog.v1.CatalogService/GetProduct` returns a product; `WatchProducts` is a server-streaming RPC pushing product updates. `orders.v1.OrdersService/CreateOrder` calls Auth (verify token) and Catalog (verify product exists) over gRPC with deadlines, then creates the order. An order is created only with a valid token and an existing product; if Catalog times out, no order is created (`DeadlineExceeded` is not retried).

**Data flow end to end.** Client → REST gateway (grpc-gateway) → gRPC service → repository (pgxpool) → PostgreSQL. Cross-service calls: `orders → auth`, `orders → catalog`. Writes use a transaction in the service layer; reads use a read-only context. Isolation is Read Committed by default.

**Resilience.** Client-side retries with exponential backoff + jitter (idempotent methods only), circuit breaker per upstream (closed → open → half-open), bulkhead/load shedding (reject with `ResourceExhausted`/`429` under overload), and per-call deadlines less than the parent budget.

**Observability.** OTel interceptors create a span per RPC; `traceparent` (W3C Trace Context) is set by the gateway and propagated via gRPC metadata. Spans export via OTLP to a Collector → Jaeger. Logs are correlated by `trace_id` and `request_id`. Prometheus metrics count RPCs, duration, and errors per service.

**Health and readiness.** Each service runs `grpc.health.v1.Health`; `Check` → `SERVING` when the service and DB are ready, `NOT_SERVING` otherwise. Kubernetes readiness/liveness probes use the gRPC health probe. REST gateway `/healthz` → `200`.

**Graceful shutdown.** On `SIGTERM`/`SIGINT`: `grpc.Server.GracefulStop()` wrapped in a 10 s timeout; waits for active RPCs; closes pools; exit 0. `GracefulStop()` without a timeout is a failure mode (hangs on stuck RPCs).

### 3. Implementation Guide

Implement in this order:

1. **M0 contracts.** `proto/auth/v1/auth.proto`, `proto/catalog/v1/catalog.proto`, `proto/orders/v1/orders.proto`; `buf.yaml`, `buf.gen.yaml`; `buf generate` into `gen/`; health service in each proto; `buf lint` + `buf breaking` in CI (`fetch-depth: 0`).
2. **M1 auth service.** Register/Login with bcrypt/argon2id and JWT. gRPC server with interceptors: recovery, request ID, logging. Validation and error mapping to gRPC codes. Integration tests with `bufconn`.
3. **M2 catalog + orders.** Product CRUD, order creation. Orders calls Catalog and Auth over gRPC with deadlines. Metadata propagation (`authorization`, `x-request-id`). Server-streaming `WatchProducts`.
4. **M3 REST gateway.** grpc-gateway with `google.api.http` annotations (`GET /v1/products/{id}`, `POST /v1/orders`, `POST /v1/auth/login`). Uniform error format, gRPC→HTTP code mapping. CORS, body limit, timeouts. OpenAPI generated from proto.
5. **M4 Kubernetes + Helm.** kind cluster, ingress-nginx, metrics-server. Deployment/Service/ConfigMap/Secret for the three services. Headless Service for catalog + `round_robin`. Probes, resources (requests/limits), HPA, PDB. Helm chart with `values-local.yaml` and `values.schema.json`.
6. **M5 observability + resilience.** OTel interceptors exporting to Collector → Jaeger. Prometheus RPC metrics. Client retry with backoff, circuit breaker, bulkhead/load shedding on the gateway. Health/readiness, graceful stop.
7. **M6 tests + docs.** Integration test "gateway → auth → catalog → orders". Load test 100 RPS, p99 measurement. README: architecture, deployment, grpcurl examples. Runbook: pod CrashLoop, 503, OOM.

**Minimal runnable example (gRPC server with interceptors):**

```go
func run() error {
	lis, err := net.Listen("tcp", ":50051")
	if err != nil {
		return err
	}
	srv := grpc.NewServer(
		grpc.ChainUnaryInterceptor(recovery, requestID, logging, otel),
		grpc.ChainStreamInterceptor(recovery, requestID, logging, otel),
	)
	auth.RegisterAuthServiceServer(srv, &authServer{})
	health.RegisterHealthServer(srv, &healthServer{})
	go func() {
		_ = srv.Serve(lis)
	}()
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	<-ctx.Done()
	stopCh := make(chan struct{})
	go func() { srv.GracefulStop(); close(stopCh) }()
	select {
	case <-stopCh:
	case <-time.After(10 * time.Second):
		srv.Stop()
	}
	return nil
}
```

*What it does:* boots a gRPC server with interceptors and shuts down gracefully on signals.
*Where it belongs:* `cmd/auth/main.go`.
*Verify after implementing:* `grpcurl -plaintext localhost:50051 auth.v1.AuthService/Health` → `SERVING`.

### 4. Rules, Contracts, and Correctness Requirements

| Rule / contract | What it means | Why it exists | Who enforces it | Violated → | Verification |
|---|---|---|---|---|---|
| Protobuf contracts | `.proto` files are the source of truth; code generated with `buf generate` | Service compatibility | `buf` + CI | Breaking change → CI fails | `buf breaking` rejects field deletion |
| Deadlines | Every RPC carries `context.WithTimeout`; child < parent | Bound slow calls | Caller + interceptor | Hung RPC | `DeadlineExceeded` returned, not retried |
| Metadata propagation | `authorization`, `x-request-id`, `traceparent` passed between services | Trace + auth end to end | Interceptors | Lost context → 401 / untraceable | Trace spans across 3 services in Jaeger |
| Retry only idempotent | Retry `GetProduct`/`WatchProducts`; codes `Unavailable`/`Aborted`; never `DeadlineExceeded`/`InvalidArgument` | Avoid non-idempotent side effects | Client interceptor | Retry on `CreateOrder` → duplicate order | Retry test: idempotent OK, non-idempotent not |
| Circuit breaker | closed → open → half-open; per upstream | Prevent cascading failure | Client | Upstream failure → hang | Open breaker → `503` fast, not hang |
| Bulkhead / load shed | Separate limits per dependency; reject under overload | Protect the service | Gateway | Dependency overload → cascade | `ResourceExhausted`/`429` under load |
| Error mapping | gRPC code → HTTP: `InvalidArgument`→400, `Unauthenticated`→401, `PermissionDenied`→403, `NotFound`→404, `AlreadyExists`→409, `ResourceExhausted`→429, `Unavailable`→503, `DeadlineExceeded`→504 | Consistent REST contract | Gateway | Wrong status → test failure | `grpcurl`/curl status checks |
| gRPC health | `Check` → `SERVING`/`NOT_SERVING`; K8s probes use it | Liveness/readiness | Each service | Unready pod gets traffic | Probe fails → pod restarted |
| Shared DB boundary | One PostgreSQL; service boundaries in code, not schemas | Course simplification | Code | Cross-service writes → coupling bug | Each service owns its writes |
| Money | `price_cents` int64 minor units, not float | Avoid float rounding | Service | `float64` price → rounding errors | Price stored as int64 cents |

### 5. Pitfalls, Edge Cases, and Failure Modes

- **Breaking proto changes.** Deleting a field or changing a type breaks clients. *Prevention:* `buf breaking` in CI; never reuse field numbers; use `reserved`. *Test:* CI fails on field deletion.
- **Retrying non-idempotent calls.** Retrying `CreateOrder` creates duplicate orders. *Prevention:* retry only idempotent methods; never retry `DeadlineExceeded`. *Test:* retry on non-idempotent → assert no duplicate.
- **Deadline longer than parent.** A child RPC outlives the parent context, wasting work. *Prevention:* child deadline < parent budget. *Test:* parent cancels → child stops.
- **Metadata not propagated.** `authorization` lost between services → `401` downstream or untraceable requests. *Prevention:* `metadata.AppendToOutgoingContext` on every outbound call. *Test:* trace `traceparent` spans across 3 services.
- **Server-streaming cancellation.** Client disconnects mid-`WatchProducts`; server keeps streaming. *Prevention:* check `ctx.Done()` in the stream loop. *Test:* cancel client → server stream ends.
- **gRPC health NOT_SERVING.** K8s removes pod from endpoints; if misconfigured, healthy pods get no traffic. *Prevention:* probes configured correctly; `SERVING` only when DB ready. *Test:* `grpcurl` → `SERVING`; DB down → `NOT_SERVING`.
- **GracefulStop hangs.** `GracefulStop()` waiting on stuck RPCs never returns. *Prevention:* wrap in 10 s timeout; `srv.Stop()` fallback. *Test:* `SIGTERM` during active RPC → exit within deadline.
- **Headless LB imbalance.** round_robin on pod IPs can skew if sessions are sticky. *Prevention:* compare distribution with ClusterIP; note it's best-effort. *Test:* send N requests → roughly even distribution.
- **Float money.** Storing price as `float64` causes rounding errors. *Prevention:* `price_cents` int64. *Test:* assert no `float64` in money paths.
- **No separate DB per service.** Shared DB means a schema change in one service affects others. *Prevention:* code-level boundaries; documented simplification. *Test:* each service queries only its tables.

### 6. Verification and Acceptance Mapping

| Milestone | Theory section that supports it | Concrete checks |
|---|---|---|
| M0 Contracts | §1 Overview, §3 Implementation (M0), §4 Protobuf contracts | `buf generate` reproducible; CI fails on field deletion; health service in each proto |
| M1 Auth service | §2 Registration/login, §4 Retry/error mapping | `grpcurl` logs in a user; wrong password → `Unauthenticated`; `bufconn` integration tests pass |
| M2 Catalog + Orders | §2 Catalog/orders, §4 Deadlines/metadata | Order only with valid token + existing product; Catalog timeout → no order; metadata propagated |
| M3 REST gateway | §2 Data flow, §4 Error mapping | `curl` creates an order; `404`/`401` match gRPC codes; OpenAPI from proto |
| M4 Kubernetes + Helm | §2 Headless/LB/health, §4 gRPC health | Pods pass readiness; killing a pod doesn't bring down the service; HPA scales under load; `helm lint` passes |
| M5 Observability + resilience | §2 Resilience/observability, §4 Circuit breaker/retry | Jaeger trace across 3 services; Catalog failure → gateway `503` not hang; Prometheus metrics per service |
| M6 Tests + docs | §6 Verification, §8 Additional material | Integration test passes; load test 100 RPS p99; new developer deploys in 15 min |

### 7. Test Coverage and Test Rewrite Requirements

**Test strategy.** Every skeleton component and milestone has corresponding tests. Tests are part of acceptance.

**What to test and why:**

- **Unit tests:** validation, error mapping to gRPC codes, metadata propagation, deadline handling. *Why:* fast, deterministic.
- **`bufconn` tests:** in-process gRPC server for each service without network. *Why:* tests the gRPC contract without a real cluster.
- **Handler/gateway tests:** `httptest` for grpc-gateway; status codes, gRPC→HTTP mapping, OpenAPI. *Why:* proves the HTTP contract.
- **Integration tests:** `bufconn` + real PostgreSQL; full flow gateway→auth→catalog→orders. *Why:* catches cross-service issues.
- **End-to-end tests:** kind cluster + `grpcurl`/`curl` smoke tests. *Why:* verifies deployment.
- **Negative tests:** wrong password (`401`), invalid token (`401`), nonexistent product (`404`), admin-only write without role (`403`), Catalog timeout (no order).
- **Failure scenarios:** Catalog unavailable (circuit breaker → `503`), DB unavailable, graceful stop under load, stuck RPC.
- **Concurrency tests:** parallel RPCs, `-race`, retry under contention.
- **Observability assertions:** Jaeger trace spans across services; `trace_id`/`request_id` in logs; Prometheus metrics exposed.

**Runnable test examples:**

```go
// CreateOrder requires valid token + existing product
func TestCreateOrderRequiresTokenAndProduct(t *testing.T) {
	// no token → Unauthenticated
	_, err := ordersClient.CreateOrder(ctx, &orderspb.CreateOrderRequest{})
	if !status.Error(err, codes.Unauthenticated) {
		t.Fatalf("want Unauthenticated, got %v", err)
	}
	// nonexistent product → InvalidArgument / NotFound
	_, err = ordersClient.CreateOrder(ctx, &orderspb.CreateOrderRequest{Token: validToken, ProductId: "nope"})
	if got := status.Code(err); got != codes.InvalidArgument && got != codes.NotFound {
		t.Fatalf("want InvalidArgument/NotFound, got %v", got)
	}
}
```

*Run:* `go test -race -count=1 ./internal/orders/...`

```go
// Metadata propagation test via bufconn
func TestMetadataPropagated(t *testing.T) {
	// call orders with authorization metadata; assert auth+catalog received it
}
```

*Run:* `go test -race -count=1 ./internal/...`

**Test environment:** bufconn for gRPC; testcontainers/kind for Kubernetes tests; PostgreSQL via testcontainers; env vars `AUTH_ADDR`, `CATALOG_ADDR`, `ORDERS_ADDR`, `DATABASE_URL`; deterministic assertions.

**Run commands:**

```bash
make test              # go test -race -count=1 ./...
make test-integration  # go test -race -count=1 -tags=integration ./...
make test-race         # go test -race -count=1 ./...
make cover             # go test -coverprofile=coverage.out ./... && go tool cover -func=coverage.out
```

**Minimum coverage:** service packages ≥ 70%. Coverage proves exercised lines, not correctness — pair with behavior assertions.

### 8. Additional Useful Material

**Checklist before marking a milestone done:**
- [ ] All acceptance items checked off.
- [ ] `buf lint` and `buf breaking` pass in CI.
- [ ] Every RPC has a deadline; retries only for idempotent ones.
- [ ] Jaeger shows an end-to-end trace; Prometheus metrics exposed.
- [ ] Probes separated: readiness ≠ liveness; pod is non-root.

**Debugging tips and tools:**
- `grpcurl -plaintext localhost:50051 <service>/<method>` — call gRPC from CLI.
- `grpcurl -plaintext localhost:50051 grpc.health.v1.Health/Check` — health check.
- `kubectl get pods -n mesh` / `kubectl logs` — pod status and logs.
- `helm template mesh charts/mesh -f values-local.yaml` — verify chart render.
- `jaeger` UI — trace a request across services.
- `go test -race -v` — race detection.

**Production considerations and trade-offs:**
- Shared PostgreSQL simplifies MVP but couples services; separate DBs per service is a later evolution.
- No service mesh (Envoy/Linkerd); headless + client-side LB keeps the MVP simple.
- Manual DI (no framework) keeps dependencies explicit.
- `buf breaking` with `fetch-depth: 0` prevents breaking changes from merging.

**Self-check questions:**
1. What is the source of truth for service contracts?
2. Which gRPC codes are retryable, and which are never retried?
3. How does `traceparent` flow from the gateway through three services?
4. What is the difference between readiness and liveness probes?
5. Why is `GracefulStop()` wrapped in a 10 s timeout?

**Optional extensions:** mTLS (Project 07 Gate), separate database per service, service mesh (Envoy/Linkerd), CRDs (Project 06 Operator), gRPC-web.

**Authoritative sources:** gRPC docs, Protobuf language guide, `buf` documentation, `grpc-gateway` docs, OpenTelemetry semantic conventions, Kubernetes probes docs.

### 9. Deeper Study Topics

- **mTLS and zero-trust networking:** Project 07 (Gate) covers TLS/PKI and mTLS for service-to-service security.
- **Separate database per service + Saga:** true microservice boundaries with distributed transactions.
- **Service mesh (Envoy/Linkerd/istio):** traffic management, mTLS, observability at the infrastructure layer.
- **Kubernetes operators (CRDs):** Project 06 (Operator) covers declarative infrastructure management.
- **Event-driven integration (Kafka):** Project 02 (Pulse) covers async event pipelines as an alternative to synchronous gRPC.
- **Distributed tracing advanced:** sampling strategies, context propagation across message queues.
- **gRPC load balancing advanced:** round_robin vs pick_first vs xDS.

---

## Business Logic, Rules, and Contracts

## Business Logic, Rules, and Contracts

### Domain model, entities, fields, relationships, invariants

- **auth:** users (id, email, password_hash), sessions/tokens (JWT).
- **catalog:** products (id, name, price_cents int64 minor units, tags, description, created_at).
- **orders:** orders (id, user_id, status pending|paid|failed|cancelled, total_cents, created_at), order_items.
- Invariant: an order is created only with a valid token and an existing product; total = sum of items.

### Main workflows and state transitions

- Register/Login → JWT → browse catalog (`WatchProducts` server streaming) → create order (calls Auth + Catalog over gRPC with deadlines) → order `pending` → payment → `paid` or `failed`.

### Tenant isolation, authentication, authorization, and ownership rules

- **Authentication:** JWT (bcrypt/argon2id password) issued by `auth`; `authorization` metadata propagated to `catalog`/`orders`.
- **Authorization:** orders require a valid token; catalog reads are public; writes (admin) require role.
- **Ownership:** a user sees only their own orders.
- Metadata: `authorization`, `x-request-id` passed via `metadata.AppendToOutgoingContext`/`FromIncomingContext`.

### Validation rules and edge cases

- Product `id` required → `codes.InvalidArgument`; missing product → `codes.NotFound`.
- Order creation with invalid token → `codes.Unauthenticated`; with nonexistent product → `codes.InvalidArgument`/`NotFound`.
- When Catalog times out → no order is created (`codes.DeadlineExceeded` not retried).

### API, database, event, and messaging contracts

**gRPC (proto3):**

| Service | RPC | Request | Response | Mode |
|---|---|---|---|---|
| `auth.v1.AuthService` | `Login` | `LoginRequest` | `LoginResponse {token}` | unary |
| `auth.v1.AuthService` | `Register` | `RegisterRequest` | `RegisterResponse {user}` | unary |
| `catalog.v1.CatalogService` | `GetProduct` | `GetProductRequest {id}` | `Product` | unary |
| `catalog.v1.CatalogService` | `WatchProducts` | `WatchProductsRequest` | `stream Product` | server streaming |
| `orders.v1.OrdersService` | `CreateOrder` | `CreateOrderRequest` | `Order` | unary |

**REST (grpc-gateway):** `GET /v1/products/{id}`, `POST /v1/orders`, `POST /v1/auth/login`.

**gRPC → HTTP code mapping:** `InvalidArgument`→400, `Unauthenticated`→401, `PermissionDenied`→403, `NotFound`→404, `AlreadyExists`→409, `ResourceExhausted`→429, `Unavailable`→503, `DeadlineExceeded`→504, else→500.

**Error details:** `status.WithDetails` + `errdetails.BadRequest`/`RetryInfo`/`ErrorInfo` for machine-readable details.

### Deadline, metadata, and interceptor contracts

- Every RPC carries a deadline (`context.WithTimeout`); parent timeout > child timeout.
- Metadata (`authorization`, `x-request-id`, `traceparent`) propagated between services.
- Interceptors: recovery, request ID, logging, OTel (traces). Chained via `ChainUnaryInterceptor`/`ChainStreamInterceptor`.

### Idempotency rules, retries, timeouts, rate limits

- **Retries:** only idempotent methods (GetProduct, WatchProducts); retryable codes `Unavailable`, `Aborted`; `DeadlineExceeded` not retried; `InvalidArgument` never retried. Exponential backoff + jitter within the ctx budget.
- **Circuit breaker:** closed → open → half-open; per upstream.
- **Bulkhead/load shedding:** separate limits per dependency; under overload reject (`ResourceExhausted`/`429`).
- **Hedged requests:** discussed, not enabled by default (idempotent only).
- **Timeouts:** per-call deadline less than parent budget; `grpc-timeout` header.

### Transaction boundaries, locking, isolation level, consistency

- Shared PostgreSQL (course simplification): service boundaries in code, not separate schemas.
- Read Committed default; no distributed transactions across services (each service owns its writes).

### Observability contracts

- **traceparent** (W3C Trace Context): `version-trace_id-span_id-flags`; set by the first service, propagated via gRPC metadata `traceparent` / HTTP header.
- OTel interceptors create a span per RPC; export via OTLP to Collector → Jaeger.
- Logs correlated by `trace_id` and `request_id` in every record.

### Money, time, and precision rules

- Money: `price_cents` in minor units (int64), not float. Currency ISO 4217.

### Explicit out-of-scope items and non-goals

- No Kafka, no Redis, no ClickHouse (those belong to Pulse/Ledger).
- No separate database per service in MVP (shared DB simplification).
- No service mesh (Envoy/Linkerd); headless + client-side LB instead.
- No CRDs (those belong to Operator project).
- No mTLS (belongs to Gate); JWT only.

---

## Acceptance Criteria

### M0. Contracts — 6 h

- [ ] `buf.yaml`, `buf.gen.yaml`, `proto/` structure (`auth.v1`, `catalog.v1`, `orders.v1`).
- [ ] Go code generation; `buf lint`, `buf breaking` in CI (`fetch-depth: 0`).
- [ ] Health service in each proto.
- [ ] **Verification:** `buf generate` is reproducible; CI fails when a field is deleted.

### M1. Auth service — 8 h

- [ ] Register/Login, bcrypt/argon2id, JWT.
- [ ] gRPC server with interceptors: recovery, request ID, logging.
- [ ] Validation, error mapping to gRPC codes.
- [ ] Integration tests with bufconn.
- [ ] **Verification:** `grpcurl` logs in a user; wrong password → `Unauthenticated`.

### M2. Catalog and Orders — 10 h

- [ ] Product CRUD, order creation.
- [ ] Orders calls Catalog and Auth over gRPC with deadlines.
- [ ] Metadata: `authorization`, `x-request-id`.
- [ ] Server streaming `WatchProducts`.
- [ ] **Verification:** an order is created only with a valid token and an existing product; when Catalog times out, no order is created.

### M3. REST gateway — 6 h

- [ ] grpc-gateway with `google.api.http` annotations.
- [ ] Uniform error format, gRPC → HTTP mapping.
- [ ] CORS, body limit, timeouts.
- [ ] OpenAPI from proto.
- [ ] **Verification:** `curl` creates an order; `404` and `401` correspond to gRPC codes.

### M4. Kubernetes + Helm — 10 h

- [ ] kind cluster, ingress-nginx, metrics-server.
- [ ] Deployment/Service/ConfigMap/Secret for the three services.
- [ ] Headless Service for catalog + `round_robin`; compare distribution with ClusterIP.
- [ ] Probes, resources (requests/limits), HPA, PDB.
- [ ] Makefile: `kind-up`, `deploy`, `undeploy`.
- [ ] Helm chart with `values-local.yaml`; `values.schema.json`.
- [ ] `helm upgrade --install` and smoke test.
- [ ] **Verification:** pods pass readiness; killing a pod does not bring down the service; HPA scales under load.

### M5. Observability and resilience — 8 h

- [ ] OTel interceptors, export to Collector/Jaeger.
- [ ] Prometheus RPC metrics.
- [ ] Retry with backoff, circuit breaker on the client.
- [ ] Bulkhead/load shedding on the gateway; hedged requests — discuss, do not enable.
- [ ] Health/readiness, graceful stop.
- [ ] **Verification:** Jaeger shows a trace from the gateway through three services; when Catalog fails, the gateway returns `503` instead of hanging.

### M6. Tests and documentation — 6 h

- [ ] Integration test "gateway → auth → catalog → orders".
- [ ] Load test 100 RPS, p99 measurement.
- [ ] README: architecture, deployment, grpcurl examples.
- [ ] Runbook: pod CrashLoop, 503, OOM.
- [ ] Mock interview.
- [ ] **Verification:** a new developer deploys following the README in 15 minutes.

### Definition of Done

- [ ] `make kind-up && make deploy` brings up all services.
- [ ] `buf breaking` and the linter in CI; contracts are versioned.
- [ ] Every RPC has a deadline; retries only for idempotent ones.
- [ ] Probes are separated: readiness ≠ liveness.
- [ ] Jaeger shows an end-to-end trace; Prometheus — per-service metrics.
- [ ] Secrets are not in git; the pod runs as non-root.
- [ ] The Helm chart passes `helm lint` and `helm template`.
