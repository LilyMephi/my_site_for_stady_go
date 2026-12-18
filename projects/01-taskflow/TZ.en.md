# TaskFlow — Refined Technical Specification

TaskFlow is a web application for personal task management: a user registers, signs in, and manages their tasks through the site's pages or the JSON API. The backend is written in Go and uses PostgreSQL.

Below, the original TaskFlow draft items are preserved and expanded: for each one, the spec describes exactly what needs to be done, how the site and the Go backend divide responsibilities, and what makes the item complete.

---

## 1. Expanded Original Items

### 1.1. Go HTTP Server, Service Endpoints, and Graceful Shutdown

* **Initial item**: stand up an HTTP server in Go with `/healthz` and `/readyz` endpoints and graceful shutdown on signal.
* **What to implement**:
  * Server on the standard `net/http` (`http.ServeMux`); the address comes from the `HTTP_ADDR` environment variable (default `:8080`).
  * Server timeouts: `ReadHeaderTimeout` 5 seconds, `ReadTimeout` 10 seconds, `WriteTimeout` 10 seconds, `IdleTimeout` 60 seconds, `MaxHeaderBytes` 1 MiB.
  * `GET /healthz` — checks that the process is alive. Always responds `200 OK` with body `OK` and does not touch the database.
  * `GET /readyz` — checks that the application is ready to accept traffic. Calls `Ping` on PostgreSQL with a 2-second timeout via the passed `context.Context`. If the database is reachable — `200 OK` and `OK`; if not — `503 Service Unavailable` and `NOT READY`. Right now the endpoint always returns `200`; this needs to be fixed.
  * Shutdown on `SIGINT`/`SIGTERM`: the server stops accepting new connections and gives active requests up to 10 seconds to finish via `srv.Shutdown(ctx)`. If they don't finish in time, the process exits with an error.
  * Structured logging via `log/slog` in JSON format in production and text format in development. Logs go to `stdout`, without passwords, tokens, or request bodies containing personal data.
  * All database and external operations receive a `context.Context` from the HTTP request, so client cancellation aborts the work.
* **Acceptance criteria**:
  * `make run` starts the server; `curl -i localhost:8080/healthz` returns `200 OK`; `curl -i localhost:8080/readyz` returns `200 OK` when the database is running and `503` when it is stopped.
  * Sending `SIGTERM` during an active request does not cut it off immediately but finishes it within 10 seconds; the logs contain a shutdown message.
  * There is no `log.Fatal` inside request-handling goroutines; a panic in a handler does not crash the process (see item 1.4).

### 1.2. PostgreSQL, Migrations, and the Storage Layer

* **Initial item**: connect PostgreSQL, define tables for users, tasks, and idempotency keys, and build a repository.
* **What to implement**:
  * Connection via `pgxpool` using `DATABASE_URL`. The connection string is mandatory; without it, the application exits at startup with a clear error. The pool is configured with sensible defaults (for example, `MaxConns = 10`) and closed on shutdown.
  * A single data-access layer `Repository` with constructor `New(ctx, dsn) (*Repository, error)`, methods `Ping(ctx)`, `Close()`, and methods for working with users, tasks, and idempotency. Right now `repository.go` only has an unexported `pool` field; there is no constructor or methods.
  * All SQL queries are parameterized, with no concatenation of user strings; all methods accept `context.Context`.
  * Database schema:
    * `users`: `id UUID PRIMARY KEY DEFAULT gen_random_uuid()`, `name TEXT NOT NULL`, `email VARCHAR(255) UNIQUE NOT NULL` (stored in lowercase), `password_hash TEXT NOT NULL`, `created_at TIMESTAMPTZ NOT NULL DEFAULT now()`.
    * `tasks`: `id UUID PRIMARY KEY DEFAULT gen_random_uuid()`, `user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE`, `title TEXT NOT NULL`, `description TEXT NOT NULL DEFAULT ''`, `status TEXT NOT NULL DEFAULT 'todo' CHECK (status IN ('todo','in_progress','done'))`, `created_at`, `updated_at`. Index `(user_id, created_at DESC)` for the task list.
    * `idempotency_keys`: `user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE`, `idempotency_key TEXT NOT NULL`, `request_hash BYTEA NOT NULL`, `status TEXT NOT NULL CHECK (status IN ('in_progress','completed','failed'))`, `response_code INT`, `response_body JSONB`, `created_at TIMESTAMPTZ NOT NULL DEFAULT now()`, `expires_at TIMESTAMPTZ NOT NULL DEFAULT now() + interval '24 hours'`, primary key `(user_id, idempotency_key)`. Index on `expires_at` for cleanup.
  * Migrations live in `migrations/` as numbered pairs of `*.up.sql`/`*.down.sql` and are applied by a separate `make migrate` command (for example, via `golang-migrate/migrate` and `cmd/migrate`). Currently the SQL files live in `cmd/api/postgresql/tables/`, and `tasks.sql` actually creates the `users` table; this needs to be fixed and split into proper migrations.
* **Acceptance criteria**:
  * On an empty database, `make migrate` creates all three tables and indexes; re-running does not break the schema.
  * Registration, task creation, and task reads persist across an application restart.
  * With the database unavailable, `readyz` returns `503`; with an invalid `DATABASE_URL`, the application does not start and logs the reason.
  * Verified by integration tests against the CI test database.

### 1.3. Users, Registration, Sign-In, and JWT Authentication

* **Initial item**: implement users and JWT tokens for sign-in.
* **What to implement**:
  * `POST /api/v1/auth/register`: accepts JSON `{ "name": "...", "email": "...", "password": "..." }`. Validates: name 1–100 characters after `TrimSpace`, email in a valid format and no longer than 255, password 8–72 bytes. Email is normalized to lowercase. The password is stored only as a bcrypt hash (`golang.org/x/crypto/bcrypt`, cost 12). Response `201 Created`: `{ "id": "...", "name": "...", "email": "..." }`; the password hash is never returned.
  * `POST /api/v1/auth/login`: accepts `{ "email": "...", "password": "..." }`. On a match, returns `200` with the JWT and user data. On an invalid email or password — the same `401 Unauthorized` response without hinting whether the user exists. Passwords are never written to logs.
  * JWT: algorithm strictly HS256, secret taken from `JWT_SECRET` (mandatory environment variable, at least 32 bytes; currently `jws.go` has a hardcoded `my_secret_key` — this must be removed). Claims: `user_id` (UUID as a string), `iat`, `exp` (24 hours). Validation checks the signature, expiry, and that the algorithm is exactly HS256; tokens with `alg: none` and other algorithms are rejected. Currently `CreateToken` accepts `int` and `ParseToken` does not check the algorithm — move to UUID and a single validation path.
  * On the site, registration and sign-in go through HTML forms at `/register` and `/login`. After a successful sign-in, the JWT is placed in the `taskflow_token` cookie with the flags `HttpOnly`, `SameSite=Lax`, `Secure` in production, `Path=/`, lifetime 24 hours. `/logout` deletes the cookie. For API clients, the token is passed in the `Authorization: Bearer <token>` header.
  * `GET /api/v1/me` returns the current user based on the token; without a valid token — `401`.
* **Acceptance criteria**:
  * Two accounts cannot be registered with the same email (regardless of case) — the second request gets `409`.
  * Sign-in with a wrong password returns `401`; an expired or forged token gets `401` on protected routes.
  * The database stores a bcrypt hash, not the password; there is no hardcoded secret in the repository.
  * There are tests for registration, sign-in, an expired token, and a token with an unsuitable algorithm.

### 1.4. Middleware: Request ID, Logging, Panic Recovery, and Authentication

* **Initial item**: add middleware for request ID, logging, recover, and the user context.
* **What to implement**:
  * A single set of middleware and application order: `RequestID → Logging → Recover → (Auth for protected routes) → handler`. `Chain` applies them in this order.
  * `RequestID`: takes `X-Request-ID` from the incoming request, or generates a UUID v4 if it is absent; puts the string into `context.Context` under a single private key and returns the `X-Request-ID` header in the response. Currently there are two duplicate middleware functions in the code (`RequestIDnext` and `RequestIDMiddleware`) and different context value types (`string` and `uuid.UUID`) — leave one implementation and one type.
  * `Logging`: writes one structured record per request: `request_id`, method, path, response status, bytes, duration. The status must be recorded after the handler runs (currently duration is measured before calling `next`, and status is commented out). The wrapper around `ResponseWriter` must capture the status code correctly and support standard interfaces (`http.Flusher`) if needed.
  * `Recover`: catches a panic in the handler, logs it with the stack trace and `request_id`, returns `500` in the selected response format (JSON for `/api/*`, an HTML page for the site), without crashing the process or trying to write headers twice.
  * `Auth`: reads the token from `Authorization: Bearer` or the `taskflow_token` cookie, validates it, and stores `user_id` (`uuid.UUID`) in the context via `WithUserID`. If there is no token or it is invalid: for `/api/*` — `401` JSON; for HTML pages — redirect to `/login` preserving the return address. Access via `GetUserID(ctx)`.
  * `CSRF` for HTML forms: for state-changing form requests (create, edit, delete, logout), a CSRF token is checked (double-submit cookie + hidden form field). For the API with `Authorization: Bearer`, no check is required.
* **Acceptance criteria**:
  * Every response includes `X-Request-ID`; if the client supplied its own ID, it is preserved in the response and logs.
  * Logs contain the request status and duration; a panic in a test handler yields `500` and a log entry, and the next request is served normally.
  * Protected routes without a token return `401`/redirect; with a token — `200`; another user cannot access the owner's data.
  * A form without a CSRF token is rejected with `403`.

### 1.5. The Website and User Task CRUD

* **Initial item**: build the site and the ability to create, view, edit, and delete tasks.
* **What to implement**:
  * Tasks belong to a user. Every operation is performed only on the current user's tasks; an attempt to open/edit/delete someone else's task returns `404` (we do not reveal the existence of another user's record).
  * Task fields: `id`, `title` (required, 1–200 characters after `TrimSpace`), `description` (0–5000 characters, empty by default), `status` (`todo` — default, `in_progress`, `done`), `created_at`, `updated_at`. Times are in UTC, RFC3339 format in JSON.
  * Site pages (server-side rendering via `html/template`, templates in `web/templates`, static files in `web/static`):
    * `/register`, `/login` — registration and sign-in forms with validation errors shown next to the fields.
    * `/tasks` — the current user's task list with a status filter and pagination; an empty list is accompanied by clear text. Links "Create", "Edit", "Delete".
    * `/tasks/new` — task creation form.
    * `/tasks/{id}` — task card and edit form, delete button (deletion via a POST form with a CSRF token).
    * User input in templates is escaped automatically; `template.HTML` must not be used for user data.
  * JSON API under `/api/v1`:
    * `GET /api/v1/tasks?status=&limit=&offset=` — lists the user's tasks. `limit` defaults to 20, maximum 100; `offset` ≥ 0; unknown `status` or invalid numbers — `400`. Response `{ "items": [...], "total": 42, "limit": 20, "offset": 0 }`; empty list — `"items": []`, not `null`.
    * `POST /api/v1/tasks` — create; body `{ "title": "...", "description": "...", "status": "todo" }`. Response `201` with the task and the `Location: /api/v1/tasks/{id}` header.
    * `GET /api/v1/tasks/{id}` — `200` or `404`.
    * `PATCH /api/v1/tasks/{id}` — partial update of the supplied fields; updates `updated_at`; an invalid status value or empty title — `400`.
    * `DELETE /api/v1/tasks/{id}` — `204 No Content` or `404`.
  * The API error format is uniform: `{ "error": { "code": "VALIDATION_ERROR", "message": "human-readable description", "fields": { "title": "..." } } }`. Error codes: `VALIDATION_ERROR` (400), `UNAUTHORIZED` (401), `FORBIDDEN` (403, CSRF), `NOT_FOUND` (404), `CONFLICT` (409), `IDEMPOTENCY_IN_PROGRESS` (409), `IDEMPOTENCY_KEY_CONFLICT` (422), `INTERNAL_ERROR` (500).
  * For HTML pages, errors are shown in the interface rather than returned as raw JSON. All forms work without mandatory JavaScript; JS may only be a progressive enhancement.
* **Acceptance criteria**:
  * Two users cannot see or modify/delete each other's tasks (verified by tests).
  * Through a browser, a user can register, sign in, create, edit, filter, and delete a task; data persists after a page reload.
  * Input like `<script>alert(1)</script>` is displayed as text; the API returns the correct statuses and error format for all listed edge cases.
  * `limit=1000` is rejected, `offset=-1` is rejected, an empty list returns `[]`.

### 1.6. Idempotency of State-Changing Requests

* **Initial item**: add idempotency keys so that a repeated request does not create duplicates.
* **What to implement**:
  * The client may send the `Idempotency-Key` header (a string of 8–128 characters; letters, digits, `-`, `_` are allowed). For `POST /api/v1/tasks` the key is mandatory; for `PATCH`/`DELETE` it is supported if provided. The task creation HTML form contains a server-generated hidden key so that a double form submission does not create two tasks.
  * The key is unique within a user: `(user_id, idempotency_key)`. The request hash `request_hash` is SHA-256 of the canonical representation of the request method, path, and body, to distinguish a retry of the same request from a different request with the same key.
  * Algorithm in a transaction:
    1. If there is no record for the user's key — insert a record with status `in_progress`, execute the business operation, store the response code and body, set status `completed`.
    2. If a record exists and its status is `completed`: if the hash matches, return the stored response code and body with the `Idempotent-Replayed: true` header; if the hash differs — `422 IDEMPOTENCY_KEY_CONFLICT`.
    3. If a record exists and its status is `in_progress`: return `409 IDEMPOTENCY_IN_PROGRESS` (a concurrent request with the same key is still running).
    4. If processing fails with a `5xx`, set status `failed` and release the key for retry; `2xx` and `4xx` responses are cached as `completed` so that a retry gives the same result.
    5. Records older than `expires_at` (24 hours) are treated as absent and may be reused; a background collector deletes expired records once an hour.
  * Currently `AcquireKey` uses a nonexistent `uuid` import, doesn't match the SQL column names (`idempotency_key` vs `key`, `user_id bigint` vs UUID), and there are no methods to complete/release a key or clean up. All of this must be brought in line with the described schema; acquiring a key must be atomic under concurrent requests.
* **Acceptance criteria**:
  * Two identical `POST /api/v1/tasks` requests with the same `Idempotency-Key` create one task; the second returns the same `id` and `201` with `Idempotent-Replayed: true`.
  * The same key with a different body returns `422`; concurrent requests with the same key do not create duplicates (verified with the race detector, `go test -race`).
  * Two different users can use the same key independently.
  * A record with status `failed` does not block a retry; expired keys are deleted by a background task that shuts down correctly when the application exits.

### 1.7. Configuration, Secrets, Docker Compose, and Run Documentation

* **Initial item**: set up the environment, Docker Compose for PostgreSQL, and run instructions.
* **What to implement**:
  * Configuration comes only from environment variables: mandatory `DATABASE_URL` and `JWT_SECRET`; optional `HTTP_ADDR` (default `:8080`), `APP_ENV` (`development`/`production`, default `development`), `COOKIE_SECURE` (default `false` in development and `true` in production). If mandatory variables are missing or `JWT_SECRET` is too short, the application fails at startup with a clear message.
  * The `.env` file with real secrets must not be in git (currently it is committed with `JWT_SECRET`). Add `.env` to `.gitignore`, create `.env.example` with empty/test values, remove `.env` from the index, and replace the compromised secret.
  * `docker-compose.yml`: service `postgres` on `postgres:16-alpine`, healthcheck `pg_isready`, a named volume for data, port mapping from `POSTGRES_PORT` (default 5432), database parameters from environment variables. Default passwords are acceptable only for local development.
  * The README contains up-to-date steps: copy `.env.example` to `.env`, start the database, apply migrations, run the application, check `healthz`/`readyz`; separately — how to run tests and the build.
* **Acceptance criteria**:
  * `git grep "my_secret_key"` and a search for secrets in tracked files find nothing; `.env` is absent from the git index.
  * On a clean machine, following the README instructions brings the application up and it responds to `/healthz`.
  * Without `DATABASE_URL` or `JWT_SECRET`, the application exits with a non-zero code and a message stating which parameter is missing.

### 1.8. Build, Tests, Linter, and CI

* **Initial item**: set up the Makefile and CI for build, tests, and lint.
* **What to implement**:
  * `Makefile`: targets `build` (a static `CGO_ENABLED=0` binary in `bin/taskflow` with a version via `-ldflags`), `run`, `test` (`go test -race -v ./...`), `lint` (`go vet ./...` and `golangci-lint run` if installed), `migrate`, `clean`, `help`, plus `all = lint test build`.
  * Tests: unit tests for validation, JWT, middleware, and idempotency; integration tests for the repository and HTTP handlers against PostgreSQL from `DATABASE_URL`. An external database is mandatory in tests — CI brings one up; when `DATABASE_URL` is absent, integration tests are explicitly skipped rather than silently failing.
  * GitHub Actions (`.github/workflows/ci.yml`): on `push`/`pull_request` to `main`/`master`, two jobs — `lint` with `golangci-lint` and `test-and-build` with a PostgreSQL 16 service, environment variables `DATABASE_URL=postgres://postgres:postgres@localhost:5432/app_db_test?sslmode=disable` and a test `JWT_SECRET`, applying migrations, `make test`, and `make build`.
  * Rename the Go module from `module example.com/m` to a meaningful project path (for example, `taskflow` or the repository path) so that imports are not temporary. The Go version in `go.mod` must be supported in CI and the local environment.
* **Acceptance criteria**:
  * `make all` passes locally without errors; `make test` actually runs tests with `-race` (rather than reporting `no test files`).
  * Both CI jobs are green; if lint or a test fails, the build is marked as failed.
  * The built binary starts and responds to `/healthz`; `make clean` removes `bin/`.

---

## 2. Business Logic (Scenario Table)

| # | Scenario / User Action | What the System Does (Go Backend and Site) | Result / Response | What Happens on Error (Edge Cases) |
|---|---|---|---|---|
| 1 | Opens `/register` and submits the registration form | The site shows the form; the Go handler validates name, email, and password, normalizes the email, hashes the password with bcrypt, and saves the user via the repository | `201` in the API / redirect to `/login` or `/tasks` on the site | Empty name, invalid email, password < 8 characters — `400` and field-level errors; email already taken — `409`, the form shows a message and the entered data is preserved |
| 2 | Signs in via `/login` or `POST /api/v1/auth/login` | Looks up the user by normalized email, compares the bcrypt hash, issues an HS256 JWT for 24 hours | Site: sets an HttpOnly cookie and redirects to `/tasks`; API: `200` with the token and user data | Invalid email or password — the same `401` without revealing the reason; empty fields — `400`; no `JWT_SECRET` — the application does not start |
| 3 | Clicks "Sign out" | The Go handler deletes the `taskflow_token` cookie (with CSRF verification) | Redirect to `/login`, cookie cleared | No token — still redirect to `/login` (idempotent sign-out) |
| 4 | Opens `/tasks` or `GET /api/v1/tasks` | Validates the JWT, takes `user_id` from the context, queries only that user's tasks with filtering and pagination | HTML task list or JSON `{items, total, limit, offset}` | Missing/expired token — `401` for the API or redirect to `/login` for the site; invalid `status`/`limit`/`offset` — `400`; no tasks — empty list `[]` and a hint on the site |
| 5 | Creates a task from the site or via `POST /api/v1/tasks` | Checks CSRF (for the form), fields, and the idempotency key, acquires the key in the database, creates the task for `user_id`, stores the response under the key | `201`, the task with `id` and `Location`; the form redirects to the list/card; a retry with the same key returns the stored response | Empty/too long title, description > 5000, invalid status — `400`; missing idempotency key in the API — `400`; same key with a different body — `422`; key still in progress — `409`; database error — `500`, the key is released for retry |
| 6 | Opens `/tasks/{id}` or `GET /api/v1/tasks/{id}` | Looks up the task by `id` and the current user's `user_id` | `200`, the task card/JSON | Task not found or owned by another user — `404`; invalid UUID — `400`; no token — `401` |
| 7 | Edits a task via the form or `PATCH /api/v1/tasks/{id}` | Checks CSRF/token, task ownership, validates the supplied fields, updates the record and `updated_at`; if `Idempotency-Key` is present, repeats the logic from scenario 5 | `200` with the updated task / redirect to the task card | Someone else's or a nonexistent task — `404`; invalid fields — `400`; idempotency-key conflict — `422` |
| 8 | Deletes a task with the button or via `DELETE /api/v1/tasks/{id}` | Checks CSRF/token and ownership, deletes the task; if an idempotency key is provided, caches the response | `204` in the API / redirect to `/tasks` on the site | Someone else's or already deleted task — `404`; a retry with the same idempotency key returns the stored result |
| 9 | Accesses a protected URL without a token / with an expired or forged token | `Auth` middleware finds no valid JWT or rejects the signature/expiry/algorithm | `/api/*` — `401 UNAUTHORIZED`; HTML — redirect to `/login` | The `alg: none` header, a different signing scheme, an expired `exp`, or a garbage string — all treated as an invalid token |
| 10 | Submits a form without a CSRF token or with someone else's token | CSRF middleware compares the cookie and the hidden form field | `403 FORBIDDEN` | Token missing/mismatched — the operation is not performed, a clear error is shown |
| 11 | Sends malformed JSON or unknown fields to the API | The handler limits the body size (for example, 1 MiB), decodes the JSON, and validates the fields | `400 VALIDATION_ERROR` with a description | Broken JSON, extra/unknown fields, body over the limit — `400`; unsupported `Content-Type` — `415` |
| 12 | A panic occurs in a handler or a database error happens | `Recover` catches the panic and logs the stack with `request_id`; database errors are logged without leaking details to the client | `500 INTERNAL_ERROR` (or an HTML error page) | The server keeps running; headers are not written twice; the idempotency key is marked `failed` on `5xx` |
| 13 | Readiness check with the database unavailable | `/readyz` calls `Ping` on PostgreSQL with a 2-second timeout | `503 NOT READY` | When the database recovers, the next request gets `200 OK` again; `/healthz` is always `200` as long as the process is alive |
| 14 | A request arrives with or without `X-Request-ID` | `RequestID` middleware preserves the incoming ID or generates a UUID, puts it in the context, and returns it in the response; the log contains the same ID | A response with the `X-Request-ID` header | An empty or overly long header is replaced with a generated UUID |
| 15 | The service shuts down (deploy, `SIGTERM`) | The server stops accepting connections, waits up to 10 seconds for active requests, stops the background key cleanup, and closes the database pool | Clean process exit with code 0 | If requests do not finish within 10 seconds — forced termination with an error in the log |

---

## 3. Core Methods and Component Interaction

### 3.1. System Components

The system is divided into four main parts:

1. **User's browser (the site).** Displays the HTML pages served by the Go server: registration/sign-in forms and task pages. The user fills in forms and submits them to the server. JavaScript is not required; the browser only stores the HttpOnly token cookie, which the page code itself cannot read.
2. **Go HTTP server.** Accepts all requests. First they pass through the middleware chain: assigns `request_id`, writes the log, catches panics, and checks the token and CSRF when needed. Then the router picks a handler: for site pages it renders an HTML template; for `/api/*` it reads and returns JSON.
3. **Business logic layer (services).** Enforces the rules: field validity, user permissions on a task, password hashing and verification, JWT issuance and validation, operation idempotency. It knows nothing about HTTP status codes or HTML — it accepts ordinary Go values and `context.Context`, and returns a result or a typed error.
4. **Storage layer and PostgreSQL.** The repository executes parameterized SQL queries via `pgxpool`. The database stores users, tasks, and idempotency keys. A separate background goroutine periodically deletes expired idempotency keys.

Request flow using API task creation as an example:

`browser/client → HTTP server → RequestID → Logging → Recover → Auth → CreateTask handler → task service → repository → PostgreSQL → JSON response → log entry`

The site uses the same services and repository: the HTML form handler calls the same task creation method, but renders a page and redirects instead of returning JSON. This way, business rules are not duplicated between the site and the API.

### 3.2. Key Methods and Endpoints

#### HTTP Endpoints

| Method and Path | Purpose | Input | Output |
|---|---|---|---|
| `GET /healthz` | Checks that the process is alive | — | `200 OK`, body `OK` |
| `GET /readyz` | Checks database availability | — | `200 OK` or `503 Service Unavailable` |
| `POST /api/v1/auth/register` | User registration | JSON: `name`, `email`, `password` | `201` with `id`, `name`, `email`; errors `400`/`409` |
| `POST /api/v1/auth/login` | Sign-in and JWT issuance | JSON: `email`, `password` | `200` with `token` and the user; `401` on invalid credentials |
| `GET /api/v1/me` | Current user | Bearer token | `200` with user data; `401` |
| `GET /api/v1/tasks` | User's task list | Token, query `status`, `limit`, `offset` | `200` with the list, `total`, `limit`, `offset` |
| `POST /api/v1/tasks` | Create a task | Token, `Idempotency-Key`, task JSON | `201`, `Location` header, task body |
| `GET /api/v1/tasks/{id}` | Get a task | Token, task UUID | `200` with the task; `404` |
| `PATCH /api/v1/tasks/{id}` | Partially update a task | Token, UUID, JSON with the changed fields | `200` with the task; errors `400`/`404`/`422` |
| `DELETE /api/v1/tasks/{id}` | Delete a task | Token, task UUID | `204`; `404` |
| `GET /register`, `POST /register` | Site registration page and handler | HTML form | HTML with errors or a redirect |
| `GET /login`, `POST /login` | Site sign-in page and handler | HTML form | Cookie + redirect to `/tasks` or HTML with an error |
| `POST /logout` | Sign-out | Cookie and CSRF token | Clears the cookie, redirects to `/login` |
| `GET /tasks`, `GET /tasks/new`, `POST /tasks`, `GET /tasks/{id}`, `POST /tasks/{id}`, `POST /tasks/{id}/delete` | Pages for listing, creating, viewing, editing, and deleting tasks | Cookie, HTML forms, CSRF token | HTML pages and redirects |

#### Internal Methods

| Component | Method | Purpose | Input → Output |
|---|---|---|---|
| `connection` (HTTP) | `Chain(h http.Handler, mw ...Middleware) http.Handler` | Assembles middleware in the correct order around the router | Router and middleware list → wrapped handler |
| `connection` | `RequestIDMiddleware`, `LoggingMiddleware`, `Recover`, `AuthMiddleware` | Per-request infrastructure: ID, logging, panic protection, token validation | `http.Handler` → `http.Handler` |
| `connection` | `WithUserID(ctx, id)`, `GetUserID(ctx)` | Passes the user ID from middleware to the handler and repository | Context and `uuid.UUID` → context / `uuid.UUID` and a presence flag |
| `connection` (JWT) | `CreateToken(userID uuid.UUID) (string, error)` | Issues a signed token for 24 hours | User UUID → JWT string |
| `connection` (JWT) | `ValidateToken(tokenString string) (Claims, error)` | Verifies the HS256 signature and expiry and extracts `user_id` | JWT string → claims with `user_id` or an error |
| User service | `Register(ctx, name, email, password)` | Validates the data, checks email uniqueness, hashes the password, and creates the user | Form data → created user |
| User service | `Authenticate(ctx, email, password)` | Finds the user and compares the bcrypt hash | Email and password → user or an `invalid credentials` error |
| Task service | `ListTasks(ctx, userID, filter)` | Returns a page of tasks for that user only | `userID`, filter → task list and total count |
| Task service | `CreateTask(ctx, userID, input, idempotencyKey)` | Validates the fields and performs the operation with the idempotency key | `userID`, task fields, key → task and a replay flag |
| Task service | `GetTask`, `UpdateTask`, `DeleteTask` | Check ownership and perform the operation on the task | `userID`, `taskID`, data → task / empty result / "not found" error |
| Repository | `New(ctx, dsn)`, `Ping(ctx)`, `Close()` | Creates the connection pool, checks database availability, and closes it on shutdown | Connection string → repository |
| Repository | `CreateUser`, `GetUserByEmail`, `GetUserByID` | Reading and writing users | User data / email / UUID → record or error |
| Repository | `ListTasks`, `CreateTask`, `GetTask`, `UpdateTask`, `DeleteTask` | SQL operations on tasks filtered by `user_id` | Query parameters → rows/tasks |
| Repository | `AcquireIdempotencyKey`, `CompleteIdempotencyKey`, `FailIdempotencyKey`, `CleanupExpiredIdempotencyKeys` | Atomically acquires a key, stores the result, releases it on `5xx`, and deletes expired records | Key, user, hash, response body → record/status |
| Migration command | `cmd/migrate` | Applies and rolls back SQL migrations from `migrations/` | `DATABASE_URL` → updated database schema |

### 3.3. Concepts and Operating Mechanisms

* **Authentication and JWT.** A JWT is a signed string in which the server records `user_id` and an expiry time. The signature with the `JWT_SECRET` secret prevents the client from forging the contents. For the site, the token is stored in an HttpOnly cookie: JavaScript cannot see it, which makes token theft via XSS harder. For the API, the client adds the `Authorization: Bearer <token>` header itself. On every protected request, the middleware verifies the signature, expiry, and algorithm and puts `user_id` into `context.Context`.
* **Request context (`context.Context`).** It is a "backpack" of data and a cancellation signal passed from the HTTP request through middleware, handler, service, and repository. If the user closes the tab or a timeout expires, the context is canceled, and an unfinished SQL query is aborted instead of wasting resources. The context also carries `request_id` and `user_id`.
* **Form and API validation.** Validation is performed on the server — client-side checks cannot be trusted. Simple rules are defined for fields (length, email format, allowed statuses), and errors are returned in a uniform format with the offending field identified. Unknown JSON fields and oversized bodies are rejected. On the site, the same errors are shown next to the form fields, and the entered values are preserved.
* **Uniform error format.** A handler does not send database error text or a panic stack to the client. It converts an internal error into a clear code (`VALIDATION_ERROR`, `NOT_FOUND`, `INTERNAL_ERROR`, etc.) and HTTP status, and writes the details to the log with `request_id`. Using that ID, you can find the log entry when investigating an issue.
* **Idempotency.** An idempotency key is an "attempt number" that the client sends with a state-changing request. The server remembers the result of the first execution under that key and, for a repeated request with the same body, returns the stored response without executing the operation a second time. If the body is different, that is a `422` error; if the first request is still running — `409`. This protects against duplicate task creation on a repeated form submission or a network retry.
* **Sessions and CSRF.** There is no separate session store: the sign-in state is a signed JWT in a cookie. To prevent a third-party site from submitting a form on the user's behalf (CSRF), each form contains a hidden token matching a separate cookie; the server checks that they match before state-changing actions. The API with a Bearer token does not need CSRF because the browser does not attach such a header automatically.
* **Site rendering.** The Go server itself fills HTML templates with data from the database and serves the finished page. `html/template` escapes user strings automatically, so an injected `<script>` will not execute in the browser. This is simpler for the user (it works without JavaScript) and does not require a separate frontend application.
* **Logging and observability.** Every request receives a `request_id` (incoming or generated) and lands in the log as a single record with method, path, status, duration, and ID. A panic is logged with a stack trace. Secrets, passwords, and tokens never appear in logs.
* **Graceful shutdown and background cleanup.** On receiving a termination signal, the server first stops accepting new requests and waits for current ones, then cancels the context of background tasks (idempotency key cleanup) and closes the database connection pool. This way, a deploy does not cut off user requests mid-flight.
* **Migrations.** Database schema changes are stored as numbered SQL files and applied in order. This makes it possible to deploy the same schema on a local machine, in tests, and in CI, and to roll back changes when needed.

---

## 4. Questions and Clarifications

1. Are email verification, password recovery, and roles (for example, an administrator) needed, or is simple email/password registration as described above sufficient?
2. Which task fields are needed in the first version: only `title`, `description`, `status`, or also priority, due date, tags, attachments, and sharing? Are soft deletion and change history needed?
3. Should the site interface be built with server-side Go templates without mandatory JavaScript, or is a separate SPA/React application planned that will work only through the JSON API?
4. Is a refresh token needed, or is a single 24-hour JWT with re-login after expiry sufficient? Is it acceptable to store the site's JWT in an HttpOnly cookie and use a Bearer token for the API?
5. Should the idempotency key be mandatory for `POST /api/v1/tasks` and supported when provided for `PATCH`/`DELETE`? Or must it be mandatory for all state-changing API methods?
6. We store idempotency keys for 24 hours and physically delete tasks — does that work, or are different retention periods / soft deletion needed?
7. Are metrics (Prometheus) or tracing needed, or only structured logs? Is importing tasks from external sources or integration with other services required?
8. What language should the site interface be in (Russian, English, both), and is localization of error messages needed?
