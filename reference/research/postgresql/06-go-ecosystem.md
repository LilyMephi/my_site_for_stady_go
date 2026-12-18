# Go Ecosystem for PostgreSQL: pgx, sqlc, Migrations, Errors, Tests

**Date:** 09.12.2026
**Block:** 6 — Go Ecosystem
**Course projects:** 01, 04, 05
**Goal:** assemble a working Go stack for accessing PostgreSQL: the `pgx/v5` driver, a pool, code generation via `sqlc`, migrations, SQLSTATE-based error handling, and tests against a real database. A separate goal is to understand where a tool helps and where it starts getting in the way, and not to drag an extra layer into the project.

> Version: PostgreSQL 19 (`/docs/current`, release 19.11.2026); pgx v5.13.0, Go 1.25+ [1].

## What you need to master (topic map)

- **pgx/v5:** why it, `pgx.Conn` vs `pgxpool.Pool`, the `stdlib` adapter, configuration via DSN/`ParseConfig`, TLS, prepared-statement cache modes and their compatibility with PgBouncer.
- **pgxpool:** pool parameters, connection budget, `Acquire`/`Release`/`Ping`/`Stat`, a context per query.
- **Scanning:** `pgx.Rows`, `CollectRows`, `RowToStructByName`, `pgtype` for NULL, `uuid`/`numeric`/`time`, `SendBatch`, `CopyFrom`, `LISTEN`/`NOTIFY`.
- **sqlc:** SQL-first generation, `sqlc.yaml`, `:one/:many/:exec/:copyfrom` annotations, nullable mapping, overrides, limitations, workflow.
- **Query builders:** squirrel and bob — when they are justified.
- **Migrations:** goose, golang-migrate, atlas; forward-only, CI, embed.
- **Errors:** `*pgconn.PgError`, `errors.As`, SQLSTATE, mapping to domain errors, retryable.
- **Context:** passing `context.Context` through, timeouts, cancellation, propagation from HTTP.
- **Observability:** `QueryTracer`, OpenTelemetry, pool metrics, logging.
- **Tests:** testcontainers-go, real DB vs mocks, migrations in tests, transaction-per-test.

## Theory

### 1. Why pgx/v5

pgx is a "pure Go" driver and toolkit for PostgreSQL: a low-level interface that gives access to PostgreSQL-specific features — `LISTEN`/`NOTIFY` and `COPY` — plus an adapter to `database/sql` [1]. The toolkit (`pgtype`, protocol parsing) is also used by third-party projects [1].

Arguments that really matter in practice:

- **Native protocol and binary format.** The extended protocol with prepared-statement caching is the default mode; the text format is used only in `QueryExecModeExec`/`QueryExecModeSimpleProtocol` [1].
- **`COPY` out of the box:** `CopyFrom` can be faster than a series of `INSERT`s starting at just **5 rows** [1].
- **`LISTEN`/`NOTIFY`** via `Conn.WaitForNotification`, which blocks until a notification arrives or the context is canceled [1].
- **Batch queries** (`SendBatch`) — several queries in one round-trip [1].
- **Rich type system** (`pgtype`), including arrays, `jsonb`, `numeric`, `uuid`, and ranges [8].

Choice context: `lib/pq` is in maintenance mode, and pgx has become the default driver for many Go projects — this is explicitly recorded in the sqlc documentation [2].

### 2. pgx.Conn vs pgxpool.Pool vs stdlib

| What | When to use |
|---|---|
| `pgx.Conn` | a single connection: CLI, one-off scripts, a worker that holds `LISTEN` |
| `pgxpool.Pool` | a service with concurrent queries — the **default choice** |
| `stdlib.OpenDB` / `OpenDBFromPool` | you need `database/sql` compatibility (a library, an ORM, `sqlc` with `sql_package: database/sql`) |

`stdlib` is a "compatibility layer from pgx to database/sql"; a connection is opened via `sql.Open("pgx", dsn)`, or `stdlib.OpenDB(pgx.ConnConfig)`, or `stdlib.OpenDBFromPool(pool)` on top of an existing pool [3].

**Trap:** `stdlib.OpenDB` creates **its own** `database/sql` pool, which internally creates pgx connections. If you already have a `pgxpool`, you end up with two pools and double the connection budget. If you need the `database/sql` interface — use `OpenDBFromPool` [3].

### 3. Configuration: DSN, ParseConfig, TLS

`pgx.Connect` and `pgxpool.New` accept both a URL (`postgres://user:pass@host:5432/db?sslmode=verify-full`) and a key=value string; the supported parameters are the same as in `pgconn.ParseConfig` and libpq [1].

```go
cfg, err := pgxpool.ParseConfig(os.Getenv("DATABASE_URL"))
if err != nil {
	return fmt.Errorf("parse dsn: %w", err)
}
// After that, cfg fields can be modified directly (MaxConns, etc.).
```

`ParseConfig` additionally understands pgx-specific parameters: `default_query_exec_mode` (`cache_statement`, `cache_describe`, `describe_exec`, `exec`, `simple_protocol`; default `cache_statement`), `statement_cache_capacity` (512), and `description_cache_capacity` (512) [1].

TLS is configured in the DSN via libpq parameters. `sslmode=verify-ca` verifies the chain up to the root certificate, `verify-full` additionally matches the hostname against the certificate's SAN/CN; `verify-full` is recommended for security-sensitive environments [4]. For production the minimum is `require`, and the norm is `verify-full` with `sslrootcert`.

### 4. Query execution modes and PgBouncer

`ConnConfig.DefaultQueryExecMode` controls how pgx prepares and executes queries; the default is the extended protocol with automatic prepare and caching [1].

| Mode | What it does | Round-trips |
|---|---|---|
| `QueryExecModeCacheStatement` (default) | prepares and caches the statement | 1 after caching |
| `QueryExecModeCacheDescribe` | caches the description (argument/result types) | 1 after caching |
| `QueryExecModeDescribeExec` | describes on every execution, no named statements | 2 |
| `QueryExecModeExec` | types inferred from Go types, text format | 1 |
| `QueryExecModeSimpleProtocol` | simple protocol, client-side interpolation | 1 |

The pgx documentation explicitly describes PgBouncer compatibility: `QueryExecModeCacheStatement` can be used if PgBouncer is configured (`max_prepared_statements`); for older versions or when support is disabled — `QueryExecModeExec`; `QueryExecModeCacheDescribe` and `SimpleProtocol` are also compatible. `QueryExecModeDescribeExec` **must not** be used with transaction pooling, because PgBouncer may hand out a different server connection between describe and execute. SQL-level `PREPARE` is not supported in transaction mode [1].

On the PgBouncer side: `max_prepared_statements` defaults to 200; when set to `0`, support for protocol-level prepared statements in transaction/statement modes is disabled [5]. In the compatibility table, "Protocol-level prepared plans" for transaction pooling is "Yes" with a footnote about a non-zero `max_prepared_statements`, while `PREPARE`/`DEALLOCATE` is "Never" [6].

Practical rule: **either** PgBouncer in transaction mode with `max_prepared_statements > 0` and pgx's default mode, **or** `default_query_exec_mode=exec`. Do not mix "old PgBouncer + cache_statement" — you will get an error like `prepared statement ... does not exist` (the exact wording depends on the version).

### 5. pgxpool: parameters and budget

| Field | Meaning | Default |
|---|---|---|
| `MaxConns` | maximum connections | max(4, `NumCPU()`) |
| `MinConns` | minimum (can temporarily dip) | 0 |
| `MaxConnLifetime` | connection lifetime | 1 hour |
| `MaxConnLifetimeJitter` | spread so connections are not recreated in sync | 0 |
| `MaxConnIdleTime` | idle time before the health check closes it | 30 minutes |
| `HealthCheckPeriod` | health check period for idle connections | 1 minute |

The source of these values is the `pgxpool.Config` documentation [7]. The same source notes: each background attempt to top up `MinConns` has a 60-second timeout, including hooks [7].

Budget: `instances × MaxConns + migrations + admin < max_connections`. With `max_connections=100` and 10 pods, `MaxConns` should be ≤ 8–9. The beginner mistake of setting 100 causes the database to spend time switching processes rather than serving queries.

`Stat()` returns a snapshot: `AcquireCount`, `AcquireDuration`, `AcquiredConns`, `CanceledAcquireCount`, `EmptyAcquireCount`, `EmptyAcquireWaitTime` (v5.7.3+), `IdleConns`, `MaxConns`, `ConstructingConns` [7]. Metrics worth exporting: `AcquiredConns/MaxConns` (utilization), `EmptyAcquireCount` (pool too small), `CanceledAcquireCount` (contexts expiring in the queue).

### 6. Scanning rows

`pgx.Rows` is an iterator; `CollectRows` collects everything into a slice, `RowToStructByName` maps by struct field names (case-insensitively, overridden by the `db` tag), `RowToStructByPos` maps by position, and `RowToStructByNameLax` allows some fields to be absent [1].

```go
type User struct {
	ID        int64      `db:"id"`
	Email     string     `db:"email"`
	DeletedAt *time.Time `db:"deleted_at"`
}

func GetUser(ctx context.Context, pool *pgxpool.Pool, id int64) (User, error) {
	rows, err := pool.Query(ctx, `SELECT id, email, deleted_at FROM users WHERE id = $1`, id)
	if err != nil {
		return User{}, err
	}
	defer rows.Close()

	u, err := pgx.CollectExactlyOneRow(rows, pgx.RowToStructByName[User])
	if err != nil {
		return User{}, err
	}
	return u, rows.Err()
}
```

Rules:

- Always `defer rows.Close()` — otherwise the connection will not return to the pool until the result is exhausted.
- Always check `rows.Err()` after the loop: network/cancellation errors arrive there, not in `Scan`.
- `QueryRow(...).Scan()` returns `pgx.ErrNoRows` — that is a normal "not found", not a failure.

### 7. pgtype and NULL

For nullable columns pgx offers `pgtype.*` with a `Valid bool` field: for example, `pgtype.Text{String: "x", Valid: true}` [8]. Alternatives: a pointer (`*string`) for simple cases, and `sql.Null*` when working through `database/sql`.

```go
var bio pgtype.Text
err := pool.QueryRow(ctx, `SELECT bio FROM users WHERE id=$1`, id).Scan(&bio)
if err != nil { return err }
if !bio.Valid {
	// NULL in the database
}
```

For `uuid` — `pgtype.UUID` (16 bytes) or third-party `google/uuid` with an adapter; for `numeric` — `pgtype.Numeric` (not `float64`, otherwise precision is lost on money); for time — `time.Time`/`pgtype.Timestamptz`. `pgtype.Text` implements `database/sql.Scanner`, `TextValuer`, and JSON marshaling [8].

Rule: **money — `numeric` + `pgtype.Numeric` (or `int64` in cents)**, never `float64`.

### 8. Batch, CopyFrom, LISTEN/NOTIFY

`SendBatch` sends a batch of queries in a single round-trip [1]:

```go
b := &pgx.Batch{}
b.Queue(`INSERT INTO audit (actor_id, action) VALUES ($1, $2)`, actorID, "login")
b.Queue(`UPDATE users SET last_seen_at = now() WHERE id = $1`, actorID)

br := pool.SendBatch(ctx, b)
defer br.Close()

for i := 0; i < b.Len(); i++ {
	if _, err := br.Exec(); err != nil {
		return fmt.Errorf("batch item %d: %w", i, err)
	}
}
```

`CopyFrom` is for bulk loading; it is faster than a series of `INSERT`s starting at 5 rows [1]. The data source is `pgx.CopyFromSlice` or a custom implementation of `CopyFromSource` [1].

```go
_, err := pool.CopyFrom(ctx,
	pgx.Identifier{"events"},
	[]string{"id", "kind", "payload"},
	pgx.CopyFromSlice(len(events), func(i int) ([]any, error) {
		return []any{events[i].ID, events[i].Kind, events[i].Payload}, nil
	}),
)
```

`LISTEN/NOTIFY`. Rule: keep `LISTEN` and `WaitForNotification` on a **dedicated** connection (`pgx.Conn`), not on a pool — otherwise you do not control which connection holds the subscription. `NOTIFY` can be sent through the pool. The mechanism itself: `WaitForNotification` blocks until a notification arrives or the context is canceled [1].

```go
conn, err := pgx.Connect(ctx, dsn)
if err != nil { return err }
defer conn.Close(ctx)

if _, err := conn.Exec(ctx, "listen order_events"); err != nil { return err }

n, err := conn.WaitForNotification(ctx) // blocks until a notification arrives or ctx is canceled
if err != nil { return err }
log.Printf("channel=%s payload=%s", n.Channel, n.Payload)
```

### 9. sqlc

sqlc generates typed Go code from SQL: you write the schema and queries, it writes the structs and methods. Configuration is `sqlc.yaml` version 2 [9]:

```yaml
version: "2"
sql:
  - engine: "postgresql"
    schema: "internal/db/schema.sql"
    queries: "internal/db/queries"
    gen:
      go:
        package: "db"
        out: "internal/db"
        sql_package: "pgx/v5"
        emit_json_tags: true
        emit_interface: true
        emit_empty_slices: true
```

`sql_package` is `pgx/v4`, `pgx/v5`, or `database/sql` (the default); `sql_driver` is required if `:copyfrom` is used [9]. pgx/v5 support appeared in sqlc v1.18.0 [2].

Annotations in `queries/*.sql` [10]:

```sql
-- name: GetUser :one
SELECT id, email, created_at FROM users WHERE id = $1;

-- name: ListActiveUsers :many
SELECT id, email FROM users WHERE deleted_at IS NULL ORDER BY id LIMIT $1 OFFSET $2;

-- name: CreateUser :one
INSERT INTO users (email) VALUES ($1) RETURNING id, email, created_at;

-- name: SoftDeleteUser :exec
UPDATE users SET deleted_at = now() WHERE id = $1;
```

| Annotation | What is generated |
|---|---|
| `:exec` | a method returning only `error` |
| `:execresult` / `:execrows` | `sql.Result` / number of affected rows |
| `:one` | one struct (`QueryRowContext`) |
| `:many` | a slice of structs (`QueryContext`) |
| `:copyfrom` | `CopyFrom` (pgx/driver-specific only) [10] |

**Nullable mapping:** for nullable columns, with `sql_package: pgx/v5` sqlc generates `pgtype.*` (for example, `pgtype.Text` for nullable `TEXT`), and for `database/sql` it generates `sql.Null*` [27]. This behavior can be overridden via `overrides` in `sqlc.yaml` (pointers, domain types) [28].

**Limitations.** sqlc does not build dynamic SQL: the number and shape of predicates are fixed. For "optional filters" use `sqlc.narg` (an always-nullable parameter) and SQL that knows how to ignore NULL [11]:

```sql
-- name: SearchUsers :many
SELECT id, email FROM users
WHERE (sqlc.narg('email')::text IS NULL OR email = sqlc.narg('email')::text)
  AND (sqlc.narg('active')::bool IS NULL OR is_active = sqlc.narg('active')::bool);
```

Also: `sqlc.slice` generates a dynamic `IN`, but is **incompatible with prepared statements**, because the placeholder is substituted at execution time [11]. For complex analytical queries with branching, sqlc often falls short — in that case, write raw SQL by hand.

**Workflow:** `sqlc generate` (or `go:generate sqlc generate`) in CI, plus `sqlc vet` and `sqlc verify`; the schema uses the same files that migrations apply [9]. Checking that "generated code has not diverged from SQL" is done by regenerating in CI and running `git diff --exit-code`.

### 10. Query builders: squirrel and bob

**squirrel** is a fluent builder: `sq.Select("*").From("users").Where(sq.Eq{"deleted_at": nil})`. For PostgreSQL you need `PlaceholderFormat(sq.Dollar)`, otherwise `?` placeholders remain and the query fails [12]. The README explicitly marks the project as "complete": bug fixes are accepted, new development is not [12].

**bob** is a "Go SQL Access Toolkit": builder + executor + generation of models/factories/queries from the schema, with an emphasis on "correctness, convenience (not magic), cooperation" [13]. It allows incremental adoption — from raw strings to fully typed queries [13].

When to use what:

- Static queries known at compile time → **sqlc** (the best balance of type safety and simplicity).
- Dynamic filters/sorting, building conditions at runtime → **squirrel** (simple) or **bob** (more type-safe).
- Complex analytics, `EXPLAIN` tuning → **raw SQL** in a constant. Builders add a layer that makes the query plan harder to predict.

### 11. Migrations: goose, golang-migrate, atlas

**goose** is a CLI and library; SQL migrations with `-- +goose up` / `-- +goose down` annotations, Go migrations as functions, support for embedded migrations [14][15]. Important: annotations must not have leading spaces, and complex statements (PL/pgSQL) are wrapped in `-- +goose statementbegin` / `-- +goose statementend` [15].

```bash
goose postgres "$DATABASE_URL" status
goose postgres "$DATABASE_URL" up
goose postgres "$DATABASE_URL" create add_users_index sql
```

In code:

```go
//go:embed migrations/*.sql
var migrationsFS embed.FS

goose.SetBaseFS(migrationsFS)
if err := goose.SetDialect("postgres"); err != nil { return err }
if err := goose.Up(db, "migrations"); err != nil { return err }
```

`SetBaseFS(fs.FS)` and `Up(db *sql.DB, dir string, ...)` are public API [14].

**golang-migrate** is a CLI + library with database and source drivers; for embed there is `source/iofs.New(fsys, path)`, and `migrate.New(sourceURL, databaseURL)` creates an instance with an `Up()` method [16][17].

```bash
migrate -path ./migrations -database "$DATABASE_URL" up
```

```go
src, err := iofs.New(migrationsFS, "migrations")
if err != nil { return err }
m, err := migrate.NewWithSourceInstance("iofs", src, dsn)
if err != nil { return err }
if err := m.Up(); err != nil && !errors.Is(err, migrate.ErrNoChange) { return err }
```

**atlas** has two styles. Versioned: `atlas migrate diff <name> --to file://schema.sql --dev-url "docker://postgres/17/dev?search_path=public"`, then `atlas migrate apply`; Atlas creates migration files and `atlas.sum` [18]. Declarative: `atlas schema apply` — you provide the desired state (HCL/SQL/ORM), Atlas compares it with the current state, plans, and applies the changes [19].

| Tool | Pros | Cons |
|---|---|---|
| goose | simple, embed, Go migrations | no automatic diff |
| golang-migrate | mature, many drivers and sources | no diff/lint, less automation |
| atlas | diff, lint, planning, CI | more complex, needs a dev database, some features are Pro-only [19] |

Rules for all tools: **forward-only in production** (down migrations are for local development only), migrations in CI against a clean database, no "manual edits" on the production database, `CONCURRENTLY` for indexes on large tables outside a transaction block.

### 12. Errors: pgconn.PgError and SQLSTATE

`*pgconn.PgError` contains the fields `Severity`, `SeverityUnlocalized`, `Code`, `Message`, `Detail`, `Hint`, `Position`, `InternalPosition`, `InternalQuery`, `Where`, `SchemaName`, `TableName`, `ColumnName`, `DataTypeName`, `ConstraintName`, `File`, `Line`, `Routine`; the `SQLState()` method returns the code [20].

```go
var pgErr *pgconn.PgError
if errors.As(err, &pgErr) {
	switch pgErr.Code {
	case "23505": // unique_violation
		return ErrEmailAlreadyExists
	case "23503": // foreign_key_violation
		return ErrUserNotFound
	case "23514": // check_violation
		return ErrInvalidBalance
	case "40001", "40P01": // serialization_failure, deadlock_detected
		return ErrRetryable
	case "57014": // query_canceled: context, statement_timeout, or manual cancel
		if ctxErr := ctx.Err(); ctxErr != nil {
			return ctxErr
		}
		return ErrQueryCanceled
	}
}
```

Verified codes [21]:

| Code | Name | Class |
|---|---|---|
| `23505` | `unique_violation` | 23 — Integrity Constraint Violation |
| `23503` | `foreign_key_violation` | 23 |
| `23514` | `check_violation` | 23 |
| `40001` | `serialization_failure` | 40 — Transaction Rollback |
| `40P01` | `deadlock_detected` | 40 |
| `57014` | `query_canceled` | 57 — Operator Intervention |
| `42P01` | `undefined_table` | 42 — Syntax Error or Access Rule Violation |

Rules:

- Compare **the code**, not the message text: messages are localized and change between versions.
- `ConstraintName` lets you distinguish two different `23505`s on the same table — use it if there are multiple unique indexes.
- **Retryable:** `40001` and `40P01`. For Serializable the documentation explicitly requires: "Applications using this level must be prepared to retry transactions due to serialization failures" [22]. Retrying `40P01` is standard practice; the specific policy (how many times, with what backoff) is up to the application.
- `57014` is query cancellation; when a `context` expires, this is the expected path, not a bug.
- Domain errors: do the mapping **at the repository boundary**, so that `pgconn` does not leak into business logic.

### 13. context.Context

- The context is passed **everywhere**: `Query`, `QueryRow`, `Exec`, `Begin`, `Acquire`, `Ping`.
- `context.Background()` in the repository layer is almost always a mistake: you lose the HTTP request deadline and cancellation when the client leaves.
- Set a timeout on a specific operation, not on the whole application: `context.WithTimeout(ctx, 2*time.Second)` around the query.
- `SET LOCAL statement_timeout` (or `statement_timeout` on the role) is a server-side safeguard: even if the client "forgot" to cancel, the database will abort the query itself [23].

Pattern: `HTTP handler` → `service` → `repository`, the context stays the same, deadlines only get tighter.

Client-side cancellation leads to server-side query cancellation; the server typically reports this as SQLSTATE `57014` (`query_canceled`) [21]. The exact pgx path upon context cancellation (whether a `PgError` arrives or `context.Canceled` is returned) depends on the execution phase — **not verified experimentally**, so in code check both `errors.Is(err, context.Canceled)` and a `PgError` with code `57014`.

### 14. Observability

pgx supports tracing via `ConnConfig.Tracer`; for combining several tracers there is `multitracer` [1]. Interfaces: `QueryTracer` (`TraceQueryStart`/`TraceQueryEnd`), `ConnectTracer`, `PrepareTracer`, `BatchTracer`, `CopyFromTracer` [1].

```go
type otelTracer struct{ tracer trace.Tracer }

func (t *otelTracer) TraceQueryStart(ctx context.Context, _ *pgx.Conn, data pgx.TraceQueryStartData) context.Context {
	ctx, span := t.tracer.Start(ctx, "pgx.query")
	span.SetAttributes(attribute.String("db.statement", data.SQL))
	return ctx
}

func (t *otelTracer) TraceQueryEnd(ctx context.Context, _ *pgx.Conn, data pgx.TraceQueryEndData) {
	span := trace.SpanFromContext(ctx)
	if data.Err != nil {
		span.RecordError(data.Err)
	}
	span.End()
}

cfg.ConnConfig.Tracer = &otelTracer{tracer: tp.Tracer("pgx")}
```

`TraceQueryStart` receives `TraceQueryStartData` (SQL, args) and returns the context that will be passed to `TraceQueryEnd` [1].

Metrics: `pool.Stat()` — utilization, waiting, cancellations [7]. Logs: `tracelog` from pgx for structured query logging (in production — with levels and sampling, not `debug` for every query).

### 15. Testing

**testcontainers-go** starts a real Postgres in Docker: `postgres.Run(ctx, "postgres:17-alpine", postgres.WithDatabase("test"), ...)`, then `ConnectionString(ctx)` [24]. The module also supports `WithInitScripts` for initial SQL [24].

```go
func setupDB(t *testing.T) *pgxpool.Pool {
	t.Helper()
	ctx := context.Background()

	ctr, err := postgres.Run(ctx, "postgres:17-alpine",
		postgres.WithDatabase("app_test"),
		postgres.WithUsername("app"),
		postgres.WithPassword("secret"),
		postgres.BasicWaitStrategies(),
	)
	if err != nil { t.Fatal(err) }
	t.Cleanup(func() { _ = ctr.Terminate(ctx) })

	dsn, err := ctr.ConnectionString(ctx, "sslmode=disable")
	if err != nil { t.Fatal(err) }

	pool, err := pgxpool.New(ctx, dsn)
	if err != nil { t.Fatal(err) }
	t.Cleanup(pool.Close)
	return pool
}
```

Strategies:

- **A real DB** is mandatory for SQL: types, constraints, `RETURNING`, `ON CONFLICT`, the query plan. Mocks do not verify any of that.
- **Transaction-per-test:** `tx, _ := pool.Begin(ctx)`, work through `tx`, and `Rollback` at the end — the database stays clean without `TRUNCATE`.
- **Migrations in tests:** apply the same migrations as in production (goose/atlas), otherwise the tests check a different schema.
- **pgxmock** is a mock driver for verifying interactions; it does not validate SQL or types, so it suits unit tests of a layer but does not replace integration tests [25].

## SQL examples

```sql
-- Schema for the examples.
CREATE TABLE users (
    id         bigserial PRIMARY KEY,
    email      text NOT NULL,
    bio        text,
    is_active  boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    deleted_at timestamptz
);

CREATE UNIQUE INDEX users_email_uniq ON users (lower(email)) WHERE deleted_at IS NULL;

-- UPSERT: a typical scenario that is easy to verify in a test.
INSERT INTO users (email, bio) VALUES ($1, $2)
ON CONFLICT (lower(email)) WHERE deleted_at IS NULL
DO UPDATE SET bio = EXCLUDED.bio
RETURNING id;
```

```sql
-- Diagnostics from code/psql: what actually ran.
EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
SELECT id, email FROM users WHERE lower(email) = $1;
```

## Go example (pgx/v5)

```go
package store

import (
	"context"
	"errors"
	"fmt"
	"time"

	"github.com/jackc/pgx/v5/pgconn"
	"github.com/jackc/pgx/v5/pgxpool"
)

var (
	ErrNotFound      = errors.New("not found")
	ErrEmailConflict = errors.New("email already exists")
	ErrRetryable     = errors.New("retryable transaction error")
	ErrQueryCanceled = errors.New("query canceled")
)

type Store struct{ pool *pgxpool.Pool }

func New(ctx context.Context, dsn string, maxConns int32) (*Store, error) {
	cfg, err := pgxpool.ParseConfig(dsn)
	if err != nil {
		return nil, fmt.Errorf("parse dsn: %w", err)
	}
	cfg.MaxConns = maxConns
	cfg.MinConns = 1
	cfg.MaxConnLifetime = 30 * time.Minute
	cfg.MaxConnLifetimeJitter = 3 * time.Minute
	cfg.MaxConnIdleTime = 5 * time.Minute
	cfg.HealthCheckPeriod = time.Minute

	pool, err := pgxpool.NewWithConfig(ctx, cfg)
	if err != nil {
		return nil, fmt.Errorf("new pool: %w", err)
	}
	if err := pool.Ping(ctx); err != nil {
		pool.Close()
		return nil, fmt.Errorf("ping: %w", err)
	}
	return &Store{pool: pool}, nil
}

func (s *Store) Close() { s.pool.Close() }

func (s *Store) CreateUser(ctx context.Context, email, bio string) (int64, error) {
	ctx, cancel := context.WithTimeout(ctx, 3*time.Second)
	defer cancel()

	const q = `INSERT INTO users (email, bio) VALUES ($1, $2) RETURNING id`

	var id int64
	err := s.pool.QueryRow(ctx, q, email, bio).Scan(&id)
	if err != nil {
		var pgErr *pgconn.PgError
		if errors.As(err, &pgErr) {
			switch pgErr.Code {
			case "23505":
				return 0, ErrEmailConflict
			case "40001", "40P01":
				return 0, ErrRetryable
			}
		}
		return 0, fmt.Errorf("insert user: %w", err)
	}
	return id, nil
}
```

## Pitfalls

1. **SQL concatenation.** `"WHERE id = " + r.URL.Query().Get("id")` is SQL injection. Use only `$1..$n` parameters; dynamic identifiers — through an allowlist, not `fmt.Sprintf`.
2. **Ignoring `rows.Err()` and `Close()`.** A network error arrives in `Err()`, and unclosed rows hold a pool connection.
3. **No `Ping` at startup.** The application "starts successfully" and fails on the first query; the health check should verify the DB.
4. **Wrong pool size.** `MaxConns=100` × 20 pods = 2000 connections with `max_connections=100`; you get `too many clients already`.
5. **Using rows after `Close`.** `rows` is a stream; after closing, the data is unavailable and `Scan` returns an error.
6. **Double pool.** `stdlib.OpenDB` alongside `pgxpool` — two independent pools [3].
7. **Prepared statements + PgBouncer.** `cache_statement` with transaction pooling without `max_prepared_statements` produces "prepared statement does not exist" errors [1][5].
8. **Huge `IN` lists.** `IN ($1,...,$10000)` hits the protocol's parameter-count limit and degrades the plan; for large sets use `= ANY($1::bigint[])` or a temp table + join.
9. **No context.** A query with no deadline hangs forever, holds a connection and a transaction, and blocks vacuum.
10. **`SELECT *` + `RowToStructByName`.** You add a column to the table — and the struct stops matching; list columns explicitly.

## Practice (4–6 exercises)

1. **Driver and pool.** Start Postgres in Docker, connect via `pgxpool`, and print `pool.Stat()` under a load of 100 goroutines at 50 ms each. Explain why `EmptyAcquireWaitTime` grows.
2. **PgBouncer.** Put PgBouncer in transaction mode in front of the database. Reproduce the error with `cache_statement` when `max_prepared_statements=0`, then fix it in two ways (enable the parameter / switch to `exec`).
3. **sqlc.** Describe the `users`/`orders` schema, generate code with `sql_package: pgx/v5`, and add `:one`, `:many`, `:exec`, `:copyfrom`. Check which types were generated for nullable columns and configure `overrides`.
4. **Errors.** Write a table test: duplicate insert (`23505`), FK violation (`23503`), `CHECK` (`23514`), context cancellation (`57014`/`context.Canceled`). Make sure the mapping to domain errors happens in one place.
5. **Migrations.** Create a migration with `CREATE INDEX CONCURRENTLY` for goose and for atlas. Explain why `CONCURRENTLY` needs a special mode (outside a transaction).
6. **Tests.** Set up testcontainers-go following the module guide [26], apply migrations, and write a test with transaction-per-test and a rollback check. Compare it with a test using pgxmock: what exactly did you lose.

## Self-check checklist

- [ ] I can explain why pgx rather than `lib/pq`, and what the binary protocol provides.
- [ ] I know the difference between `pgx.Conn` / `pgxpool.Pool` / `stdlib` and the double-pool trap.
- [ ] I configure the pool deliberately and calculate the connection budget for N instances.
- [ ] I can list the 5 `QueryExecMode` modes and know which are compatible with PgBouncer.
- [ ] I understand the role of `max_prepared_statements` in transaction mode.
- [ ] I scan rows via `CollectRows`/`RowToStructByName` and do not forget `rows.Err()`.
- [ ] I can tell `pgtype.Text` from `*string` and do not store money in `float64`.
- [ ] I know when `CopyFrom` and `SendBatch` provide a benefit.
- [ ] I can write `sqlc.yaml`, annotations, and know where sqlc is powerless.
- [ ] I choose deliberately between sqlc, squirrel/bob, and raw SQL.
- [ ] I write forward-only migrations with embed and run them in CI.
- [ ] I parse `*pgconn.PgError` by code and `ConstraintName`, and map to domain errors.
- [ ] I classify `40001`/`40P01` as retryable.
- [ ] I pass the context from HTTP down to the query and set timeouts.
- [ ] I wire up `QueryTracer` and pool metrics.
- [ ] I test against a real database via testcontainers, not just mocks.

## Sources

1. pgx v5 — README and overview (LISTEN/NOTIFY, COPY, database/sql adapter). https://pkg.go.dev/github.com/jackc/pgx/v5
2. sqlc Documentation — Using Go and pgx. https://docs.sqlc.dev/en/latest/guides/using-go-and-pgx.html
3. pgx v5 — stdlib package documentation. https://pkg.go.dev/github.com/jackc/pgx/v5/stdlib
4. PostgreSQL 19 Documentation — SSL Support (sslmode). https://www.postgresql.org/docs/current/libpq-ssl.html
5. PgBouncer Documentation — Configuration (max_prepared_statements, pool modes). https://www.pgbouncer.org/config.html
6. PgBouncer Documentation — Features (SQL feature map). https://www.pgbouncer.org/features.html
7. pgx v5 — pgxpool package documentation (Config, Stat). https://pkg.go.dev/github.com/jackc/pgx/v5/pgxpool
8. pgx v5 — pgtype package documentation. https://pkg.go.dev/github.com/jackc/pgx/v5/pgtype
9. sqlc Documentation — Configuration (sqlc.yaml v2). https://docs.sqlc.dev/en/latest/reference/config.html
10. sqlc Documentation — Query annotations. https://docs.sqlc.dev/en/latest/reference/query-annotations.html
11. sqlc Documentation — Macros (sqlc.narg, sqlc.slice). https://docs.sqlc.dev/en/latest/reference/macros.html
12. Masterminds/squirrel — README (PlaceholderFormat, Dollar). https://github.com/Masterminds/squirrel
13. stephenafamo/bob — README. https://github.com/stephenafamo/bob
14. pressly/goose v3 — package documentation (SetBaseFS, Up). https://pkg.go.dev/github.com/pressly/goose/v3
15. pressly/goose — documentation: annotations. https://pressly.github.io/goose/documentation/annotations/
16. golang-migrate/migrate v4 — package documentation. https://pkg.go.dev/github.com/golang-migrate/migrate/v4
17. golang-migrate — source/iofs package. https://pkg.go.dev/github.com/golang-migrate/migrate/v4/source/iofs
18. Atlas Documentation — Versioned Migrations (migrate diff). https://atlasgo.io/versioned/intro
19. Atlas Documentation — Declarative schema apply. https://atlasgo.io/declarative/apply
20. pgx v5 — pgconn package documentation (PgError). https://pkg.go.dev/github.com/jackc/pgx/v5/pgconn
21. PostgreSQL 19 Documentation — Appendix A. PostgreSQL Error Codes. https://www.postgresql.org/docs/current/errcodes-appendix.html
22. PostgreSQL 19 Documentation — Transaction Isolation (retry on serialization failure). https://www.postgresql.org/docs/current/transaction-iso.html
23. PostgreSQL 19 Documentation — Client Connection Defaults (statement_timeout). https://www.postgresql.org/docs/current/runtime-config-client.html
24. Testcontainers for Go — Postgres module, package reference (Run, ConnectionString, WithInitScripts). https://pkg.go.dev/github.com/testcontainers/testcontainers-go/modules/postgres
25. pashagolub/pgxmock — README. https://github.com/pashagolub/pgxmock
26. Testcontainers for Go — Postgres module, guide. https://golang.testcontainers.org/modules/postgres/
27. sqlc Documentation — Datatypes (nullable mapping, pgtype). https://docs.sqlc.dev/en/latest/reference/datatypes.html
28. sqlc Documentation — Overriding types. https://docs.sqlc.dev/en/latest/howto/overrides.html
