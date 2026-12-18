# Project 01 — TaskFlow: production-ready REST API

> Part of the Middle Go course. Course mission: [MISSION.md](../../MISSION.md).
> Briefing: [lesson 0001](../../lessons/0001-project-taskflow.html).
> **Level:** Go basics · **Time:** 50 h · **Prerequisites:** experience with C++/another language and pet projects.
> **Stack:** Go 1.27 · PostgreSQL 19 · pgx v5.11 · goose v3.
> We'll refresh Go syntax along the way, and cover Go specifics (context, errors, interfaces, tests) from scratch.

## Application Skeleton

### 1. Overview and Scope

TaskFlow is a production-ready REST API for a team task tracker. The service owns five domain entities: `users`, `teams`, `team_members`, `tasks`, and `comments`. Users register and log in, create or join teams, create tasks, assign team members, add comments, and close tasks. Every request after authentication is scoped by `team_id` carried in the JWT, so teams are tenant-isolated: a user can only see and modify data belonging to their own teams.

The theory supports milestones M0–M6:

- **M0–M1 (skeleton):** Go HTTP server, `pgxpool`, goose migrations, `/healthz` and `/readyz`, structured `slog` logging, graceful shutdown, Docker Compose.
- **M2 (schema + data access):** tables, FKs, indexes, repository methods, testcontainers integration tests.
- **M3 (auth + CRUD):** registration/login, bcrypt/argon2id, JWT, RBAC, tenant isolation, task/comment CRUD, `application/problem+json` errors.
- **M4 (hardening):** idempotency keys, rate limiting, keyset pagination, optimistic locking on `version`, retry with backoff.
- **M5 (tests + CI):** unit, `httptest`, testcontainers, `go test -race`, coverage ≥ 70%, `golangci-lint`, Docker image build.
- **M6 (docs + defense):** OpenAPI 3.1, contract tests, README, runbook.

Key terms and mental model:

- **Tenant isolation:** `team_id` comes only from the JWT; the client may never supply it. A foreign `team_id` or foreign resource `id` returns `404`, never `403`, so existence is hidden.
- **Optimistic locking:** every `tasks` row carries a `version` column; `PATCH /tasks/{id}` requires `If-Match`/`version` and the update is `UPDATE ... WHERE id = $1 AND version = $2 AND team_id = $3`. Zero rows affected means `409` (conflict) or `412` (precondition failed).
- **Idempotency:** `POST /tasks` accepts an `Idempotency-Key` header. The key plus a body hash is reserved in an `idempotency_keys` table before the operation runs; repeating the same key with the same body replays the stored response.
- **Keyset pagination:** `GET /api/v1/tasks?cursor&limit` paginates on `(created_at DESC, id DESC)` so deep pages stay fast.

### 2. Textual Explanation of How It Works

**Registration and login.** A new user sends `POST /api/v1/auth/register` with `{email, password}`. The handler validates the email (unique via `citext`) and password, hashes the password with bcrypt/argon2id, inserts the `users` row, and returns `201`. Login sends `POST /api/v1/auth/login`; the handler looks up the user by email, verifies the password hash, issues a JWT with `exp`, `iss`, `aud`, and `sub` claims (access TTL 15–30 min), and returns `200 {token}`.

**Authenticated flow.** The client sends the JWT in `Authorization: Bearer <token>`. The JWT middleware verifies signature, algorithm allowlist, `exp`, `iss`, and `aud`, extracts `sub` (user id), and sets `team_id` on the request context from the JWT. Every subsequent handler reads `team_id` from context, never from body or query.

**Team and task lifecycle.** After login, the user creates a team (`POST /api/v1/teams`); the creator becomes `owner`. The user creates tasks (`POST /api/v1/tasks`) scoped to their team, optionally with an `Idempotency-Key`. Tasks start in `todo`. A task can move `todo → doing → done`; `done` requires an `assignee_id` that is a member of the task's team. Comments (`POST /api/v1/tasks/{id}/comments`) belong to a task and an author (the JWT user); only team members may read or write them.

**Data flow end to end.** Client → HTTP handler (validation) → service layer (business rules, transaction) → repository (SQL via `pgxpool`) → PostgreSQL. Writes open a transaction in the service layer; reads use a read-only context. Isolation is Read Committed by default; optimistic locking via `version` handles concurrent updates.

**Health and readiness.** `/healthz` returns `200 {"status":"up"}` when the process is alive and does not touch the DB. `/readyz` returns `200 {"status":"ready"}` only when `pool.Ping(ctx)` succeeds and migrations are applied; otherwise `503`. During shutdown, readiness flips to `false` before the listener stops.

**Graceful shutdown.** On `SIGTERM`/`SIGINT`: mark readiness down, stop accepting new connections, drain in-flight requests (up to 10 s), close `pgxpool`, exit 0. `Close()` is a fallback only if `Shutdown()` exceeds its deadline.

### 3. Implementation Guide

Implement in this order:

1. **M0 scaffold.** `go mod init`, create `cmd/api/main.go`, `internal/`, `migrations/`, `Makefile`, `docker-compose.yml`, `.env.example`, `.gitignore`. Add a CI workflow stub.
2. **M1 HTTP skeleton.** `internal/config/config.go` parses env with defaults and validation. `internal/middleware/` adds recovery, request ID (`X-Request-Id`), structured JSON `slog` logging, body limit. `internal/health/` implements `/healthz` and `/readyz`. Wire pool → router → middleware → handlers by hand in `main.go` (manual DI). Add server timeouts and graceful shutdown.
3. **M2 schema and data access.** Write goose migrations creating `users`, `teams`, `team_members`, `tasks`, `comments` with FKs and `ON DELETE CASCADE`. Add indexes: `(team_id, created_at DESC, id DESC)`, `(team_id, status, created_at DESC, id DESC)`, partial on `assignee_id`. Implement repo methods for task create/get/list/update/delete using `pgxpool`. Run `EXPLAIN (ANALYZE, BUFFERS)` on two key queries and record output in README.
4. **M3 auth and CRUD.** Add registration/login with bcrypt/argon2id and JWT. Add JWT middleware. Implement team/member CRUD, task CRUD, status transitions, assignee checks, comments, and `application/problem+json` (RFC 9457) error bodies.
5. **M4 hardening.** Add `Idempotency-Key` handling on `POST /tasks` (reserve key in DB before the operation). Add rate limiting for login and task creation (`429` + `Retry-After`). Add keyset pagination and filters. Add optimistic locking on `version` (`409`/`412`). Add a retry helper with backoff (4xx not retried). Keep structured logs free of PII; body limit 1 MiB via `MaxBytesReader`.
6. **M5 tests and CI.** Write service unit tests (table-driven), handler tests via `httptest`, integration tests with testcontainers. Run `go test -race -count=1 ./...`; service coverage ≥ 70%. Add `golangci-lint` + `go vet` and Docker image build to CI.
7. **M6 docs and defense.** Write OpenAPI 3.1 for all endpoints; add 5 curl contract tests in CI. Update README with startup, `.env.example`, curl examples, and an architecture diagram. Write a runbook (500, unreachable DB, secret/PII leak).

**Minimal runnable example (M1 server):**

```go
package main

import (
	"context"
	"errors"
	"log/slog"
	"net/http"
	"os"
	"os/signal"
	"syscall"
	"time"
)

func run() error {
	mux := http.NewServeMux()
	mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(http.StatusOK)
		_, _ = w.Write([]byte(`{"status":"up"}`))
	})
	srv := &http.Server{
		Addr:              ":8080",
		Handler:           mux,
		ReadHeaderTimeout: 5 * time.Second,
		ReadTimeout:       10 * time.Second,
		WriteTimeout:      20 * time.Second,
		IdleTimeout:       60 * time.Second,
	}

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()

	errCh := make(chan error, 1)
	go func() {
		if err := srv.ListenAndServe(); err != nil && !errors.Is(err, http.ErrServerClosed) {
			errCh <- err
		}
	}()

	var runErr error
	select {
	case runErr = <-errCh:
		slog.Error("server", "err", runErr)
	case <-ctx.Done():
	}

	shutdownCtx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	_ = srv.Shutdown(shutdownCtx)
	return runErr
}

func main() {
	if err := run(); err != nil {
		os.Exit(1)
	}
}
```

*What it does:* boots an HTTP server with timeouts, handles `/healthz`, and shuts down gracefully on signals.
*Where it belongs:* `cmd/api/main.go`.
*Verify after implementing:* `make compose-up && make migrate-up && make run`; `curl -i localhost:8080/healthz` → `200`.

Production hardening (separate, after the simple version works): add `pgxpool` tuning (`MaxConns=10`, `MinConns=2`, `MaxConnLifetime=1h`, `MaxConnIdleTime=30m`, `HealthCheckPeriod=1m`), `/readyz` DB + migration check, recovery middleware, request ID, JSON logging, body limit.

### 4. Rules, Contracts, and Correctness Requirements

| Rule / contract | What it means | Why it exists | Who enforces it | Violated → | Verification |
|---|---|---|---|---|---|
| Tenant isolation | `team_id` only from JWT; client-supplied `team_id` rejected; foreign `id` → `404` | Prevent cross-team data leaks | Application (service layer) | Data leak / unauthorized access | `GET /api/v1/tasks/{foreign-id}` → `404` |
| Roles | `owner` deletes team + manages members; `admin` manages members + tasks; `member` creates/edits tasks | Least privilege | Application (service layer) | Unauthorized action → `403` | `PATCH /teams/{id}` as member → `403` |
| Task assignee membership | Assignee must be a member of the task's team | Data consistency | Application + DB FK | Invalid assignment → `400`/`422` | Assign non-member → error |
| Task lifecycle | `todo → doing → done`; `done` requires `assignee_id`; cannot create in `done` | Valid state machine | Service | Illegal transition → `409` | Close task without assignee → `409` |
| Optimistic locking | `UPDATE ... WHERE id=$1 AND version=$2 AND team_id=$3`; 0 rows → `409`; stale `If-Match` → `412`; success increments `version` | Lost-update prevention | Repo + service | Concurrent clobber → `409`/`412` | Two concurrent PATCHes → one `409` |
| Idempotency | `Idempotency-Key` reserved in `idempotency_keys` before operation; same key+same body replays response; same key+diff body → `409` | Safe retries | Service + DB unique constraint | Duplicate side effects → `409` | Repeat POST with same key → no duplicate |
| Validation | `title` 1–200 chars; `status` ∈ {todo, doing, done}; email unique (`citext`); error body RFC 9457 `application/problem+json` | Input integrity | Handler + DB CHECK | Bad input → `422` | Empty title → `422` with Problem Details |
| HTTP codes | `401` missing/expired token; `403` role not allowed; `404` no resource/foreign tenant; `409` conflict; `422` validation; `429` rate limit | Consistent API contract | Middleware + handlers | Wrong status → test failure | Status-code assertions in `httptest` |
| Rate limit | Login per IP; task creation per user (JWT sub); exceeded → `429` + `Retry-After` | Abuse protection | Middleware | Over limit → `429` | Burst login attempts → `429` |
| Body limit | 1 MiB via `MaxBytesReader` → `413` | DoS protection | Handler | Oversized body → `413` | POST body > 1 MiB → `413` |
| Timeouts | Server `ReadHeaderTimeout`/`ReadTimeout`/`WriteTimeout`; per-endpoint context timeouts | Bound slow clients | Server + service | Hung connections | Slow client → timeout error |

### 5. Pitfalls, Edge Cases, and Failure Modes

- **Lost updates.** Two users PATCH the same task concurrently without `version` → one overwrite is silently lost. *Prevention:* optimistic locking with `version`/`If-Match`; test with concurrent requests and `-race`.
- **Client-supplied `team_id`.** Trusting `team_id` from body/query breaks tenant isolation. *Prevention:* reject client `team_id`; derive only from JWT. *Test:* send `team_id` in body → `400`/`422`.
- **Foreign ID leaking existence.** Returning `403` for a foreign resource tells an attacker the resource exists. *Prevention:* always `404` for foreign tenant. *Test:* `GET /api/v1/teams/{other-team-id}` → `404`.
- **`done` without assignee.** Closing a task with no assignee violates the invariant. *Prevention:* service rejects transition → `409`. *Test:* PATCH status=done with no assignee → `409`.
- **Duplicate task creation on retry.** Network retry of `POST /tasks` without idempotency key creates duplicates. *Prevention:* `Idempotency-Key` reserved in DB before operation. *Test:* repeat POST with same key → one task, replayed `201`.
- **Idempotency key reuse with different body.** Same key, different payload must not silently succeed. *Prevention:* store body hash; mismatch → `409`. *Test:* same key, different body → `409`.
- **Rate limit false positives.** In-memory rate limiters don't work across instances. *Prevention:* note Redis for distributed deploy; per-IP/per-user token bucket for single instance. *Test:* burst → `429` + `Retry-After`.
- **Connection pool exhaustion.** `MaxConns=10` under load; requests queue and time out. *Prevention:* tune pool, add timeouts, monitor `pgxpool` metrics. *Test:* load test with `k6`, watch `pool` stats.
- **Graceful shutdown hangs.** `Shutdown()` exceeding deadline leaves connections open. *Prevention:* 10 s drain deadline; `Close()` fallback. *Test:* send `SIGTERM` during active requests → clean exit within deadline.
- **NULL `assignee_id`.** Nullable FK column; queries must handle NULL. *Prevention:* explicit NULL handling in SQL and Go. *Test:* list tasks with and without assignee.
- **Pagination ties.** Keyset pagination on `(created_at DESC, id DESC)`; equal `created_at` values need `id` as tiebreaker. *Prevention:* always include `id` in the cursor. *Test:* page through many tasks created in the same second.
- **PII in logs.** Logging request bodies or `Authorization` headers leaks secrets. *Prevention:* log method, path, status, duration, request ID only; never body or `Authorization`. *Test:* inspect log output for secrets.

### 6. Verification and Acceptance Mapping

| Milestone | Theory section that supports it | Concrete checks |
|---|---|---|
| M0 Scaffold | §1 Overview, §3 Implementation (M0), §4 Rules | `make compose-up && make migrate-up && make run`; `curl /healthz` → `200`; `go vet ./...` passes |
| M1 HTTP skeleton | §2 Health/readiness/shutdown, §3 Implementation (M1), §4 HTTP codes | `curl /healthz` → `200`; `SIGTERM` drains ≤ 10 s; logs contain request ID; recovery → `500` |
| M2 Schema + data access | §2 Data flow, §3 Implementation (M2), §4 Indexes | Migrations apply from scratch; testcontainers repo test passes; `EXPLAIN (ANALYZE, BUFFERS)` in README |
| M3 Auth + CRUD | §2 Auth flow, §4 Roles/tenant isolation/lifecycle | e2e: register → login → team → task → assign → comment → close; `401` on missing token; `404` on foreign id |
| M4 Hardening | §4 Idempotency/rate limit/optimistic locking | Repeat POST same key → no duplicate; concurrent PATCH → `409`; limit burst → `429` + `Retry-After` |
| M5 Tests + CI | §7 Test Coverage | `go test -race -count=1 ./...`; coverage ≥ 70%; `golangci-lint` + `go vet` in CI; Docker image builds |
| M6 Docs + defense | §6 Verification, §8 Additional material | Fresh clone: `cp .env.example .env && docker compose up -d`; `curl /healthz` → `200`; 5 curl contract tests pass |

### 7. Test Coverage and Test Rewrite Requirements

**Test strategy.** Every skeleton component and milestone has corresponding tests. Tests map to business rules, contracts, milestones, and acceptance criteria — they are part of acceptance, not an afterthought.

**What to test and why (not just which tools):**

- **Unit tests** (service layer): domain logic, validation, state transitions (`todo → doing → done`), error mapping to HTTP status, optimistic-locking outcomes. *Why:* fast, deterministic, covers every branch of business rules.
- **Handler/API tests** with `httptest`: status codes, response schemas, error format (`application/problem+json`), `ETag`, `Location` headers. *Why:* proves the HTTP contract without a running server.
- **Integration tests** with testcontainers (real PostgreSQL): migrations from scratch, repository methods, transactions, FK constraints, indexes. *Why:* catches schema/SQL issues unit tests miss.
- **End-to-end tests:** full workflows (register → login → team → task → assign → comment → close). *Why:* verifies the complete request path end to end.
- **Negative tests:** invalid input, unauthorized access (`403`), forbidden actions, tenant isolation violations (`404` on foreign id), not found, conflicts (`409`), duplicate idempotency keys, rate limits (`429`), body limits (`413`).
- **Boundary and edge cases:** empty values, max sizes, invalid IDs, malformed JSON, NULLs, time/money edge cases (timestamps), pagination boundaries, ordering ties.
- **Failure scenarios:** DB unavailable, timeout, cancellation, retry, duplicate delivery, partial failure, rollback, graceful shutdown.
- **Concurrency tests:** parallel requests, race conditions (`-race`), optimistic/pessimistic locking, idempotency under concurrency.
- **Observability assertions:** logs contain request ID; no PII; health/readiness behavior.

**Runnable test examples:**

```go
// Service unit test: task lifecycle
func TestTaskStatusTransition(t *testing.T) {
	tests := []struct {
		name     string
		from, to string
		assignee *uuid.UUID
		wantErr  bool
	}{
		{"todo → doing", "todo", "doing", nil, false},
		{"doing → done with assignee", "doing", "done", uuidPtr(uuid.New()), false},
		{"done without assignee", "todo", "done", nil, true},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			err := svc.Transition(ctx, taskID, tt.to, tt.assignee)
			if (err != nil) != tt.wantErr {
				t.Fatalf("unexpected error: %v", err)
			}
		})
	}
}
```

*Run:* `go test -race -count=1 ./internal/service/...`

```go
// Handler test: foreign team id → 404
func TestGetForeignTeamReturns404(t *testing.T) {
	rr := httptest.NewRecorder()
	req := httptest.NewRequest(http.MethodGet, "/api/v1/teams/foreign-id", nil)
	req.Header.Set("Authorization", "Bearer "+validToken)
	handler.ServeHTTP(rr, req)
	if rr.Code != http.StatusNotFound {
		t.Fatalf("got %d, want 404", rr.Code)
	}
}
```

*Run:* `go test -race -count=1 ./internal/handler/...`

**Test environment:** Docker/testcontainers for PostgreSQL; env vars `DATABASE_URL`, `POSTGRES_PASSWORD`, `JWT_SECRET`; fixtures loaded in `TestMain`; cleanup via `t.Cleanup`. Make assertions deterministic (fixed timestamps, seeded data, no reliance on wall clock).

**Run commands:**

```bash
make test              # go test -race -count=1 ./...
make test-unit         # go test -race -count=1 ./internal/...
make test-integration  # go test -race -count=1 -tags=integration ./...
make test-race         # go test -race -count=1 ./...
make cover             # go test -coverprofile=coverage.out ./... && go tool cover -func=coverage.out
```

**Minimum coverage:** service packages ≥ 70%. Coverage proves exercised lines, not correctness — pair with behavior assertions.

### 8. Additional Useful Material

**Checklist before marking a milestone done:**
- [ ] All acceptance items checked off.
- [ ] Tests run with `-race` and pass.
- [ ] No PII in logs; no secrets in repo.
- [ ] `go vet ./...` and `golangci-lint` clean.
- [ ] `curl` contract examples verified against a fresh clone.

**Debugging tips and tools:**
- `pg_isready -d "$DATABASE_URL"` — DB reachability.
- `EXPLAIN (ANALYZE, BUFFERS)` — slow query diagnosis.
- `slog` structured logs with request ID — trace a request end to end.
- `docker compose logs` — container output.
- `go test -race -v` — race detection and verbose test output.

**Production considerations and trade-offs:**
- In-memory rate limiting works for a single instance; use Redis for a cluster.
- Read Committed is sufficient with optimistic locking; Serializable adds overhead for little gain here.
- `pgxpool` over `database/sql` for PostgreSQL-specific features and performance.
- Manual DI (no framework) keeps dependencies explicit and easy to test.

**Self-check questions:**
1. Where does `team_id` come from on an authenticated request?
2. What HTTP status does a foreign `team_id` return, and why?
3. How does optimistic locking use `version` and `If-Match`?
4. What happens when the same `Idempotency-Key` is sent twice with the same body?
5. What is the difference between `/healthz` and `/readyz`?

**Optional extensions:** OAuth2/OIDC login, real-time notifications (WebSockets), full-text search, file attachments, audit log table.

**Authoritative sources:** RFC 9457 (Problem Details), RFC 7519 (JWT), PostgreSQL docs, `pgx` documentation, Go `net/http` and `context` docs.

### 9. Deeper Study Topics

- **Distributed transactions / Saga pattern:** useful when TaskFlow later calls other services (e.g., notifications) and needs consistency across service boundaries.
- **Event sourcing / outbox pattern:** relevant to Project 02 (Pulse); reliable event publishing alongside DB writes.
- **gRPC and service mesh:** Project 03 (Mesh); inter-service communication with deadlines and retries.
- **Double-entry bookkeeping and Serializable isolation:** Project 04 (Ledger); financial correctness and write-skew prevention.
- **Go performance profiling (pprof, k6):** Project 05 (Beacon); finding allocation and CPU hot paths.
- **Kubernetes operators and CRDs:** Project 06 (Operator); declarative infrastructure management.
- **TLS/PKI and mTLS:** Project 07 (Gate); transport security and zero-trust networking.
- **RAG, embeddings, pgvector:** Project 08 (Sage); AI-backed search over your own data.

## Business Logic, Rules, and Contracts

### Domain model, entities, fields, relationships, invariants

- `users` (id bigserial PK, email citext unique, password_hash text, created_at timestamptz).
- `teams` (id bigserial PK, name text, created_at timestamptz).
- `team_members` (id, user_id → users, team_id → teams on delete cascade, role owner|admin|member, unique(user_id, team_id)).
- `tasks` (id, team_id → teams on delete cascade, title 1–200 chars, description text, status todo|doing|done, assignee_id → users nullable, version bigint default 1, created_at, updated_at).
- `comments` (id, task_id → tasks on delete cascade, author_id → users, body text, created_at).

Invariant: a task's assignee must be a member of the task's team; comment author is the JWT user; team data is tenant-isolated.

### Main workflows and state transitions

- Register → login (JWT) → create/join team → create task → assign member → add comment → close task (done requires assignee).
- Task status transitions: `todo → doing → done`; `done` requires `assignee_id` set.

### Tenant isolation, authentication, authorization, and ownership rules

1. **Tenant isolation.** Every team/task/comment request is scoped by `team_id` from the JWT. `team_id` from body/query is rejected. A foreign `id` returns `404`, not `403` (existence is hidden). Enforced by the application (service layer).
2. **Roles.** `owner` deletes the team and manages members; `admin` manages members and tasks; `member` creates and edits tasks. Enforced by the application.
3. **Membership.** Team creator becomes `owner`. A user can belong to multiple teams. A task assignee must be a member of that team. Enforced by the application + DB FK.
4. **Task lifecycle.** `todo`, `doing`, `done`. Cannot create in `done`; cannot move to `done` without an assignee → `409`. Enforced by the service.
5. **Concurrent update.** `PATCH /tasks/{id}` carries `version` or `If-Match`. `UPDATE ... WHERE id = $1 AND version = $2 AND team_id = $3`; 0 rows → `409`; stale `If-Match` → `412`. Success increments `version`. Enforced by the repo + service (optimistic locking).
6. **Idempotency.** `POST /tasks` accepts `Idempotency-Key`. Same key + same body → stored response replayed (`201`); same key + different body → `409`; concurrent repeat → `409` + `Retry-After`. Key reserved in DB (`idempotency_keys`) before the operation. Enforced by the service + DB unique constraint.
7. **Validation.** `title` 1–200 chars; `description` string (may be empty); `status` ∈ {todo, doing, done}; email unique (citext). Semantic error → `422` `application/problem+json` (RFC 9457). Enforced by the handler + DB CHECK.
8. **Comments.** Belong to a task and an author (JWT user); access limited to team members. Deleting a team cascades to tasks (`on delete cascade`). Enforced by the service + DB FK.
9. **Rate limits.** Login and task creation rate-limited; exceeded → `429` with `Retry-After`. Enforced by middleware.
10. **HTTP codes.** `401` missing/expired token; `403` role not allowed; `404` no resource or foreign tenant; `409` version/idempotency/close-without-assignee; `422` validation; `429` rate limit.

### API, database, event, and messaging contracts

**HTTP (REST):**

| Method | Path | Body | Success | Errors |
|---|---|---|---|---|
| `POST` | `/api/v1/auth/register` | `{email, password}` | `201` User | `400/409/422` |
| `POST` | `/api/v1/auth/login` | `{email, password}` | `200` `{token}` | `401/422/429` |
| `POST` | `/api/v1/teams` | `{name}` | `201` Team | `401/422/429` |
| `GET` | `/api/v1/teams/{id}` | — | `200` Team | `401/404` |
| `POST` | `/api/v1/teams/{id}/members` | `{user_id, role}` | `201` Member | `401/403/404/422` |
| `POST` | `/api/v1/tasks` | `{title, description?, status?}` + `Idempotency-Key` | `201` Task + `Location` | `401/409/422/429` |
| `GET` | `/api/v1/tasks?cursor&limit` | — | `200` `{items, next_cursor}` | `401` |
| `PATCH` | `/api/v1/tasks/{id}` | `{title?, status?, version?}` + `If-Match` | `200` Task + `ETag` | `401/403/404/409/412/422` |
| `POST` | `/api/v1/tasks/{id}/comments` | `{body}` | `201` Comment | `401/403/404/422` |

Error body: RFC 9457 Problem Details `{type, title, status, detail, instance}`.

**Pagination, filtering, ordering, limits:** keyset pagination on `(created_at desc, id desc)`; `limit` default 20, max 100; body limit 1 MiB; `MaxBytesReader` → `413`.

**Transaction boundaries:** write operations open a transaction in the service layer; reads use a read-only context. Isolation: Read Committed (default); optimistic locking via `version`.

### Idempotency rules, retries, timeouts, rate limits

- Idempotency key stored with body hash + response code/body; TTL 24 h.
- Retry only idempotent methods; no retry on 4xx.
- Per-endpoint timeouts via request context; `ReadHeaderTimeout`/`ReadTimeout`/`WriteTimeout` bound slow clients.
- Rate limit: token bucket per IP for login, per user (JWT sub) for task creation.

### Money, time, and precision rules

Not applicable (no money). Timestamps use `timestamptz`; `created_at`/`updated_at` default `now()`.

### Explicit out-of-scope items and non-goals

- No UI / frontend; API only.
- No gRPC, no Kafka, no Redis, no ClickHouse (those belong to later projects).
- No OAuth / social login; email/password only.
- No file attachments, no real-time notifications, no search.

---

## Acceptance Criteria

### M0. Scaffold and environment — 4 h

- [ ] `go mod init github.com/<user>/taskflow`; `cmd/api/main.go`, `internal/`, `migrations/` exist.
- [ ] `Makefile` targets `run`, `test`, `lint`, `migrate-up`, `compose-up`, `compose-down`.
- [ ] `docker-compose.yml` starts `postgres:19-alpine`; `make compose-up` brings it up.
- [ ] `.env.example` lists all variables; `.env` is in `.gitignore`.
- [ ] `go vet ./...` passes; CI workflow stub is green on `push`/`pull_request`.
- [ ] **Verification:** `make compose-up && make migrate-up && make run`; `curl -i localhost:8080/healthz` → `200`.

### M1. HTTP skeleton — 6 h

- [ ] Config from env (`HTTP_ADDR`, `DATABASE_URL`, `JWT_SECRET`, `LOG_LEVEL`).
- [ ] `slog` JSON logging with request ID middleware.
- [ ] Router with `/healthz` → `200` and `/readyz` → `200` (stub until M2).
- [ ] Server timeouts + graceful shutdown on `SIGTERM` (drain ≤ 10 s).
- [ ] Recovery middleware returns `500` without internals on panic.
- [ ] **Verification:** `/healthz` returns `200`; `SIGTERM` shuts down cleanly; logs contain a request ID; shutdown test passes.

### M2. Schema and data access — 8 h

- [ ] Migrations: `users`, `teams`, `team_members`, `tasks`, `comments` with FKs and `on delete cascade`.
- [ ] `pgxpool` with `MaxConns/MinConns/MaxConnLifetime/MaxConnIdleTime/HealthCheckPeriod`.
- [ ] Repo methods: task create/get/list/update/delete.
- [ ] Integration test with testcontainers (migrations from scratch + repo methods).
- [ ] Indexes: `(team_id, created_at desc, id desc)`, `(team_id, status, created_at desc, id desc)`, partial on `assignee_id`.
- [ ] `EXPLAIN (ANALYZE, BUFFERS)` for two queries, output in README.
- [ ] **Verification:** migrations apply from scratch; testcontainers integration test passes.

### M3. Authentication and CRUD — 10 h

- [ ] Registration/login, bcrypt/argon2id, JWT (access TTL 15–30 min).
- [ ] JWT middleware verifies `exp`, `iss`/`aud`, signature, `alg` allowlist.
- [ ] RBAC + tenant isolation: `team_id` only from JWT; foreign `id` → `404`.
- [ ] Team/member CRUD; creator → `owner`.
- [ ] Task CRUD, status changes, assignee must be a team member.
- [ ] Task comments; validation; `application/problem+json` error format.
- [ ] **Verification:** e2e test: register → login → create team → task → assign → comment → close.

### M4. Production hardening — 8 h

- [ ] `Idempotency-Key` on `POST /tasks` (reserve key in DB before operation).
- [ ] Rate limit: login and task creation → `429` + `Retry-After`.
- [ ] Keyset pagination and filters.
- [ ] Optimistic task locking on `version` → `409`/`412`.
- [ ] Retry helper with backoff; 4xx not retried.
- [ ] Structured logs without PII; request body limit 1 MiB.
- [ ] **Verification:** repeated POST with same key → no duplicate; concurrent update → `409`; limit → `429` with `Retry-After`.

### M5. Tests and CI — 8 h

- [ ] Service unit tests (table-driven).
- [ ] Handler tests via `httptest`.
- [ ] Integration tests with testcontainers.
- [ ] `go test -race -count=1 ./...`; service coverage ≥ 70%.
- [ ] `golangci-lint` + `go vet` in CI; Docker image build in CI.
- [ ] **Verification:** CI green on a fresh clone; tests do not depend on a local DB.

### M6. Documentation and defense — 6 h

- [ ] OpenAPI 3.1 for all endpoints; contract test (5 curl examples) in CI.
- [ ] README: startup, `.env.example`, curl examples, architecture diagram.
- [ ] Runbook: 500, unreachable DB, secret/PII leak.
- [ ] Task list benchmark results in README.
- [ ] Self-review + 45-minute mock interview.
- [ ] **Verification:** fresh clone: `cp .env.example .env && docker compose up -d`; `curl -i localhost:8080/healthz` → `200`.

### Definition of Done

- [ ] `docker compose up` brings up API + DB; migrations applied automatically.
- [ ] All tests pass with `-race`; CI green.
- [ ] No secrets in repo; `.env.example` documents variables.
- [ ] OpenAPI matches implementation; contract test runs in CI.
- [ ] README has architecture diagram + 5 curl examples.
- [ ] Structured logs with request ID; `500` does not reveal internals.
- [ ] Tests for graceful shutdown and idempotency exist.
- [ ] 5-minute demo: create team → task → comment → close task.
