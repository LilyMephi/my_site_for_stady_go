# PostgreSQL: cheat sheet for a Go developer

**Date:** 09.12.2026
**Version:** PostgreSQL 19.0; commands are compatible with 16+.
**How to use:** this is not a replacement for the notes. If a command is unclear, open the corresponding
block file and the "Theory" section.

## 1. Connection and `psql`

```bash
# connection string for local compose.yaml
psql "postgres://course:course@localhost:5432/course?sslmode=disable"

# ~/.pgpass file: chmod 600, format host:port:db:user:password
```

| Command | What it does |
|---|---|
| `\l` | list databases |
| `\c dbname` | connect to a database |
| `\dt` | tables |
| `\d table` | columns, types, indexes, constraints |
| `\d+ table` | same + sizes and storage |
| `\di` | indexes |
| `\dn` | schemas |
| `\df` | functions |
| `\x` | vertical output (handy for wide rows) |
| `\timing` | query execution time |
| `\e` | open the editor for a query |
| `\i file.sql` | run a file |
| `\copy ...` | client-side COPY (the file is available to the client, not the server) |
| `\watch 2` | repeat the last query every 2 seconds |
| `\?` | all meta-commands |
| `\q` | quit |

```sql
-- CSV on the client
\copy users (email, display_name) FROM 'users.csv' WITH (FORMAT csv, HEADER true);
```

## 2. Types: PostgreSQL → Go

| PostgreSQL | Go (pgx/v5) | Rule |
|---|---|---|
| `smallint` / `integer` / `bigint` | `int16` / `int32` / `int64` | Use `int64` in APIs and IDs |
| `numeric(20,2)` | `pgtype.Numeric`, `string` | **Never `float64` for money** |
| `uuid` | `pgtype.UUID`, `[16]byte`, `string` | `google/uuid` — via the `pgx-google-uuid` adapter |
| `timestamptz` | `time.Time` | Always with a zone; stored as UTC |
| `date` | `time.Time` | Time is midnight; the zone depends on the session |
| `jsonb` | `[]byte`, `json.RawMessage`, a struct with `json` tags | Validate the schema in the app or with `CHECK` |
| `text[]` / `int[]` | `[]string` / `[]int32`, `[]int64` | For GIN and `ANY($1)` |
| `bytea` | `[]byte` | Binary data |
| `boolean` | `bool` | — |
| `NULL` | `pgtype.Text`, `pgtype.Int8`, `*T` | Don't confuse `NULL` and the zero value |

```sql
-- UUID: built-in functions, no extension needed
SELECT gen_random_uuid();          -- v4, compatible with older versions
SELECT uuidv4();                   -- v4, PG 18+
SELECT uuidv7();                   -- v7, time-ordered, PG 18+
```

> `uuidv7()` gives better B-tree insert locality than v4. If you generate IDs in the app,
> use UUIDv7 or ULID.

## 3. Queries you need every day

```sql
-- Pagination: OFFSET is expensive on large tables
SELECT id, created_at, amount
FROM transfers
ORDER BY created_at DESC, id DESC
LIMIT 50 OFFSET 10000;             -- reads and discards 10000 rows

-- Keyset (cursor) pagination: O(limit), requires an index on (created_at, id)
SELECT id, created_at, amount
FROM transfers
WHERE (created_at, id) < ($1, $2)  -- cursor of the previous page
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

```sql
-- RETURNING: get generated values without a second SELECT
INSERT INTO users (email, display_name)
VALUES ($1, $2)
RETURNING id, created_at;

UPDATE accounts
SET balance = balance - $1, version = version + 1
WHERE id = $2 AND version = $3
RETURNING balance, version;        -- 0 rows = version conflict
```

```sql
-- Upsert: atomically insert or update
INSERT INTO idempotency_keys (key, user_id, request_hash, status)
VALUES ($1, $2, $3, 'in_progress')
ON CONFLICT (key) DO NOTHING
RETURNING key;                     -- row returned = we claimed the key

-- Claim an expired/failed key
INSERT INTO idempotency_keys (key, user_id, request_hash, status)
VALUES ($1, $2, $3, 'in_progress')
ON CONFLICT (key) DO UPDATE
SET status = 'in_progress',
    request_hash = EXCLUDED.request_hash,
    updated_at = now(),
    expires_at = now() + interval '24 hours'
WHERE idempotency_keys.status = 'failed'
   OR idempotency_keys.expires_at < now()
RETURNING key;
```

```sql
-- Job queue in PostgreSQL: multiple workers don't take the same row
WITH next_job AS (
    SELECT id
    FROM jobs
    WHERE status = 'queued' AND run_at <= now()
    ORDER BY run_at, id
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
UPDATE jobs j
SET status = 'running', locked_at = now(), locked_by = $1, attempts = attempts + 1
FROM next_job
WHERE j.id = next_job.id
RETURNING j.*;
```

```sql
-- Window function: running total per account
SELECT account_id,
       created_at,
       amount,
       SUM(amount) OVER (
           PARTITION BY account_id
           ORDER BY created_at, id
           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
       ) AS running_balance
FROM ledger_entries
WHERE account_id = $1
ORDER BY created_at, id;
```

## 4. Transactions and locks

```sql
BEGIN;
SET LOCAL statement_timeout = '3s';       -- only until COMMIT/ROLLBACK
SET LOCAL lock_timeout = '1s';

SELECT id FROM accounts WHERE id = ANY($1) ORDER BY id FOR UPDATE;
-- ... checks and UPDATE ...

SAVEPOINT before_audit;
-- ... risky part ...
ROLLBACK TO SAVEPOINT before_audit;       -- roll back part of the transaction
COMMIT;
```

| Level | Snapshot | Allows | When to use |
|---|---|---|---|
| `READ COMMITTED` (default) | per query | nonrepeatable read, phantom, serialization anomaly | Regular CRUD |
| `REPEATABLE READ` | per transaction | serialization anomaly | Reading a consistent slice, reports |
| `SERIALIZABLE` | SSI | nothing; on conflict — `40001` | Money, invariants, complex checks |

```sql
BEGIN ISOLATION LEVEL SERIALIZABLE;
-- on 40001, retry the ENTIRE transaction from the start
COMMIT;
```

| Technique | Syntax | Why |
|---|---|---|
| Pessimistic lock | `SELECT ... FOR UPDATE` | Prevent others from modifying the row |
| Weaker, doesn't block FK | `FOR NO KEY UPDATE` | Updating non-key fields |
| Reader lock | `FOR SHARE` | Prevent modification, allow reads |
| Don't wait | `FOR UPDATE NOWAIT` | Return `55P03` immediately instead of queuing |
| Queue | `FOR UPDATE SKIP LOCKED` | Workers process different rows |
| Optimistic | `UPDATE ... WHERE version = $n` | No lock; 0 rows = retry |
| Advisory | `pg_advisory_xact_lock(key)` | Lock a logical resource |

> `SKIP LOCKED` is for queues, **not** for money transfers: it may skip a row
> that another worker is processing right now.

## 5. Indexes: what to choose

| Query | Index |
|---|---|
| `WHERE id = $1` | B-tree (the PK already exists) |
| `WHERE user_id = $1 ORDER BY created_at DESC` | composite `(user_id, created_at DESC, id DESC)` |
| `WHERE deleted_at IS NULL` | partial `WHERE deleted_at IS NULL` |
| `WHERE lower(email) = $1` | expression `(lower(email))` |
| `WHERE payload @> '{"type":"paid"}'` | GIN `(payload jsonb_path_ops)` |
| `WHERE tags && ARRAY['go','db']` | GIN `(tags)` |
| `WHERE created_at >= $1` on a huge table | BRIN `(created_at)` |
| Equality only | hash (rare; B-tree is usually better) |

```sql
CREATE INDEX CONCURRENTLY transfers_user_created_idx
    ON transfers (from_account_id, created_at DESC, id DESC);

CREATE INDEX CONCURRENTLY users_email_lower_idx
    ON users (lower(email));

CREATE INDEX CONCURRENTLY outbox_unpublished_idx
    ON outbox (created_at, id) WHERE published_at IS NULL;

CREATE INDEX CONCURRENTLY outbox_payload_gin_idx
    ON outbox USING gin (payload jsonb_path_ops);
```

Rules:

- Column order in a composite index: equality first, then range/sort.
- An index on an FK column must be created manually: PostgreSQL does not create it automatically.
- A partial index is smaller and faster if the condition is always present in the query.
- `CREATE INDEX CONCURRENTLY` cannot be run inside a transaction. In goose:
  `-- +goose NO TRANSACTION` at the top of the migration file.
- Extra indexes slow down `INSERT/UPDATE` and take up space. Check `idx_scan`.

## 6. `EXPLAIN`: minimal protocol

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT ...;

-- JSON for visualization at explain.dalibo.com
EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
SELECT ...;
```

What to look at:

1. `Seq Scan` on a large table with a selective filter — a candidate for an index.
2. `rows=` (estimate) vs `actual rows=` — a large discrepancy means stale statistics (`ANALYZE`).
3. `Rows Removed by Filter` — the index does not cover the condition.
4. `Buffers: shared read=` — data is not in cache; `hit=` — from cache.
5. `Nested Loop` with a large `loops` — possible N+1 at the plan level.
6. `Sort` with `external merge Disk` — not enough `work_mem`.

```sql
ANALYZE transfers;                          -- refresh statistics
SET enable_seqscan = off;                   -- diagnostics only!
EXPLAIN (ANALYZE, BUFFERS) SELECT ...;
RESET enable_seqscan;
```

## 7. Error codes handled in Go

| SQLSTATE | Name | Typical reaction |
|---|---|---|
| `23505` | `unique_violation` | Return 409 or read the existing row |
| `23503` | `foreign_key_violation` | 400/409: reference to a nonexistent record |
| `23514` | `check_violation` | 400: invariant violated (e.g. negative balance) |
| `23502` | `not_null_violation` | 400: a required field was not provided |
| `40001` | `serialization_failure` | Retry the whole transaction with backoff |
| `40P01` | `deadlock_detected` | Retry the transaction; fix the lock order |
| `55P03` | `lock_not_available` | 409/503: busy, try later |
| `57014` | `query_canceled` | Timeout/client cancellation; check `context` |
| `25P02` | `in_failed_sql_transaction` | Cannot continue without `ROLLBACK` |
| `42P01` | `undefined_table` | Migration/schema error |
| `42703` | `undefined_column` | Schema or SQL error |
| `53300` | `too_many_connections` | Pool/PgBouncer over capacity |
| `08006` | `connection_failure` | Network/server; reconnect |

```go
var pgErr *pgconn.PgError
if errors.As(err, &pgErr) {
    switch pgErr.Code {
    case "23505":
        // pgErr.ConstraintName helps distinguish users_email_unique from transfers_idempotency_key_unique
    case "40001", "40P01":
        // retryable
    }
}
```

## 8. Diagnostics

```sql
-- Active queries and their age
SELECT pid,
       now() - xact_start AS xact_age,
       state,
       wait_event_type,
       wait_event,
       left(query, 100) AS query
FROM pg_stat_activity
WHERE state <> 'idle'
ORDER BY xact_start;

-- Who blocks whom
SELECT pid, pg_blocking_pids(pid) AS blockers, state, query
FROM pg_stat_activity
WHERE cardinality(pg_blocking_pids(pid)) > 0;

-- Pending locks
SELECT * FROM pg_locks WHERE NOT granted;

-- Dead rows and autovacuum
SELECT relname, n_live_tup, n_dead_tup, last_autovacuum, last_vacuum
FROM pg_stat_user_tables
ORDER BY n_dead_tup DESC
LIMIT 10;

-- Unused indexes
SELECT relname, indexrelname, idx_scan, pg_size_pretty(pg_relation_size(indexrelid)) AS size
FROM pg_stat_user_indexes
WHERE idx_scan = 0
ORDER BY pg_relation_size(indexrelid) DESC;

-- Table size including indexes
SELECT pg_size_pretty(pg_total_relation_size('transfers'));

-- Cache hit ratio (normally > 99% for OLTP)
SELECT round(sum(blks_hit) * 100.0 / nullif(sum(blks_hit + blks_read), 0), 2) AS hit_pct
FROM pg_stat_database;
```

## 9. Go: pgx/v5

```go
func NewPool(ctx context.Context, dsn string) (*pgxpool.Pool, error) {
    cfg, err := pgxpool.ParseConfig(dsn)
    if err != nil {
        return nil, fmt.Errorf("parse dsn: %w", err)
    }
    cfg.MaxConns = 10
    cfg.MinConns = 2
    cfg.MaxConnLifetime = time.Hour
    cfg.MaxConnIdleTime = 30 * time.Minute
    cfg.HealthCheckPeriod = time.Minute
    cfg.MaxConnLifetimeJitter = time.Minute

    pool, err := pgxpool.NewWithConfig(ctx, cfg)
    if err != nil {
        return nil, fmt.Errorf("new pool: %w", err)
    }
    if err := pool.Ping(ctx); err != nil {
        pool.Close()
        return nil, fmt.Errorf("ping: %w", err)
    }
    return pool, nil
}
```

```go
// Transaction: Commit and Rollback are handled by BeginFunc.
err := pgx.BeginFunc(ctx, pool, func(tx pgx.Tx) error {
    if _, err := tx.Exec(ctx, `SET LOCAL statement_timeout = '3s'`); err != nil {
        return err
    }
    var balance pgtype.Numeric
    err := tx.QueryRow(ctx,
        `SELECT balance FROM accounts WHERE id = $1 FOR UPDATE`, fromID,
    ).Scan(&balance)
    if err != nil {
        return err
    }
    _, err = tx.Exec(ctx,
        `UPDATE accounts SET balance = balance - $1, version = version + 1 WHERE id = $2`,
        amount, fromID)
    return err
})
```

```go
// Errors: use errors.As, not string comparison
var pgErr *pgconn.PgError
if errors.As(err, &pgErr) && pgErr.Code == "23505" {
    return ErrDuplicate
}

// Read rows into structs
rows, err := pool.Query(ctx, `SELECT id, email FROM users`)
if err != nil {
    return nil, err
}
defer rows.Close()
users, err := pgx.CollectRows(rows, pgx.RowToStructByName[User])
// after CollectRows, check rows.Err() via err
```

```go
// Bulk insert
rows := [][]any{
    {transferID, accountID, "-100.00"},
    {transferID, otherID, "100.00"},
}
n, err := pool.CopyFrom(ctx,
    pgx.Identifier{"ledger_entries"},
    []string{"transfer_id", "account_id", "amount"},
    pgx.CopyFromRows(rows),
)
```

Rules:

- `context.Context` is the first argument of every DB method. Not `context.Background()` in a repository.
- `rows.Close()` is mandatory; `defer` right after a successful `Query`.
- Do not hold a connection/transaction during an HTTP call or `time.Sleep`.
- `database/sql` + pgx stdlib adds a second pool; don't mix them without a reason.
- Pool: `MaxConns × number of instances < max_connections` with headroom for migrations and admins.

## 10. Tools

```bash
# goose
goose -dir ./migrations postgres "$DATABASE_URL" status
goose -dir ./migrations postgres "$DATABASE_URL" up
goose -dir ./migrations postgres "$DATABASE_URL" down
goose -dir ./migrations create add_users sql

# golang-migrate
migrate -path ./migrations -database "$DATABASE_URL" up
migrate -path ./migrations -database "$DATABASE_URL" down 1
migrate create -ext sql -dir ./migrations -seq add_users

# sqlc
sqlc init
sqlc generate
sqlc vet
sqlc compile

# atlas (check the syntax for your version in the docs)
atlas schema inspect -u "$DATABASE_URL"
atlas migrate apply --url "$DATABASE_URL" --dir "file://migrations"
```

`sqlc.yaml` (minimal, version 2):

```yaml
version: "2"
sql:
  - engine: "postgresql"
    queries: "internal/db/queries"
    schema: "internal/db/migrations"
    gen:
      go:
        package: "db"
        out: "internal/db/gen"
        sql_package: "pgx/v5"
        emit_json_tags: true
        emit_pointers_for_null_types: true
```

## 11. PgBouncer: what breaks

| Mode | When it releases the connection | Limitations |
|---|---|---|
| `session` | after the client disconnects | Maximum compatibility, least savings |
| `transaction` | after `COMMIT/ROLLBACK` | No session state: `SET`, advisory locks, `LISTEN`, temporary tables |
| `statement` | after each query | No multi-statement transactions |

- `default_pool_size = 20` is **server** connections per user/database pair, not client ones.
- `max_client_conn` — client connections.
- Prepared statements in transaction mode: enable `max_prepared_statements` in PgBouncer
  (1.21+) **or** switch pgx to `QueryExecModeExec` / simple protocol.
- `SET` inside a transaction can "leak" to another connection; use `SET LOCAL`.

## 12. Checklist before committing SQL code

- [ ] All parameters are passed via `$1, $2`; there is no concatenation.
- [ ] `context` reaches `Query/Exec/QueryRow`.
- [ ] Queries that may return many rows have a `LIMIT`.
- [ ] For lists — keyset pagination, not `OFFSET` at depth.
- [ ] `INSERT/UPDATE` with `RETURNING` if generated values are needed.
- [ ] `rows affected` is checked for `UPDATE/DELETE`.
- [ ] `defer rows.Close()` and `rows.Err()` check.
- [ ] Errors are parsed by SQLSTATE, not by text.
- [ ] A transaction is not held during network calls.
- [ ] Transactions are disabled for migrations with `CONCURRENTLY`.
- [ ] A new index is justified by a query and verified with `EXPLAIN`.
