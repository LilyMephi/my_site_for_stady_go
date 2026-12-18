# Practice: end-to-end mini-ledger

**Date:** 09.12.2026
**Database:** PostgreSQL 18+ from [`compose.yaml`](compose.yaml), schema — [`init/01-schema.sql`](init/01-schema.sql).
**Rule:** a task counts as done only if you got the result, explained it, and wrote the
conclusion (1–3 lines) in your study journal. Ready-made answers are intentionally not provided.

## 0. Setup

```bash
cd reference/research/postgresql
docker compose up -d
docker compose exec db psql -U course -d course
```

Check:

```sql
SELECT version();
SELECT count(*) FROM users;          -- 3
SELECT count(*) FROM transfers;      -- 2
```

Reset before an experiment that changes data:

```bash
docker compose down -v && docker compose up -d
```

Two parallel sessions:

```bash
docker compose exec db psql -U course -d course   # session A
docker compose exec db psql -U course -d course   # session B
```

---

## Block 1. SQL (week 1)

### 1.1. CRUD and filtering
Return 20 completed transfers with an amount greater than 50 EUR, newest first. In the output: `id`, `amount`,
`created_at`, sender email. Use JOIN, `WHERE`, `ORDER BY`, `LIMIT`.

### 1.2. Keyset pagination
Build the first page of 5 transfers (sorted by `created_at DESC, id DESC`). Take
`(created_at, id)` of the last row and fetch the second page in a single query with the condition
`(created_at, id) < ($1, $2)`. Make sure the pages do not overlap.

### 1.3. Pagination stability
While you are paging, another session inserts a new transfer with `created_at = now()`. Compare:
what happens with `OFFSET 5` and with the keyset cursor? Write down the difference.

### 1.4. `RETURNING` and data-modifying CTE
In a single query, insert a transfer and two rows into `ledger_entries` (debit and credit), returning
all created rows. Use `WITH ... INSERT ... RETURNING` and `UNION ALL`. Verify that the
sum of the entries for the transfer equals zero.

### 1.5. JOIN vs subquery
Find users without accounts in three ways: `LEFT JOIN ... IS NULL`, `NOT EXISTS`,
`NOT IN`. Explain which option is safe when the subquery contains `NULL`.

### 1.6. Window functions: running balance
For account 1, list the entries and the running balance:
`SUM(amount) OVER (PARTITION BY account_id ORDER BY created_at, id ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)`.
Check the last row against `accounts.balance`, accounting for the opening balance:
`opening_balance = balance - SUM(amount)`. Explain why a real ledger needs a separate
account-opening entry rather than a "magic" initial value.

### 1.7. Deduplication via `ROW_NUMBER`
Return the latest transfer for each sender account. First with `ROW_NUMBER() OVER
(PARTITION BY from_account_id ORDER BY created_at DESC, id DESC)`, then with `DISTINCT ON`.
Compare readability and the query plan.

### 1.8. `LAG`/`LEAD`
For each account, output the interval between consecutive transfers (`created_at - LAG(created_at) ...`).
Find the account with the shortest interval.

### 1.9. Aggregation and `HAVING`
By month, count and sum completed transfers. Keep only months where the sum
is greater than 1,000 EUR. Add each month's share of the total volume using a window function.

### 1.10. The `NOT IN` trap with `NULL`
`transfers.idempotency_key` allows `NULL`. Construct a query that, because of `NULL` in the subquery,
returns an empty result, then rewrite it using `NOT EXISTS` with `IS NOT DISTINCT FROM`.
Explain why the original version "breaks".

**Block criterion:** all 10 queries run, and there are measurements/explanations for 1.2 and 1.3.

---

## Block 2. Schema and migrations (week 2)

### 2.1. Table evolution
Add a `closed_at timestamptz` column to `accounts` and a constraint: a closed account cannot have a
positive balance. Phrase the `CHECK` so that it allows `NULL` in `closed_at`.

### 2.2. Auditing with JSONB
Create an `audit_log` table:
`id bigint identity`, `user_id uuid` (FK), `action text`, `payload jsonb`, `created_at timestamptz`.
Add a GIN index on `payload` and verify that `EXPLAIN` uses it for `payload @> ...`.

### 2.3. Constraints as a contract
Add `CHECK (amount <= 1000000)` on `transfers.amount`. Try inserting 1,000,001 and
record the SQLSTATE. Repeat for a negative `amount` and for `balance < 0`.

### 2.4. FK behavior
Compare `ON DELETE RESTRICT` and `ON DELETE CASCADE` using the example of deleting a user with accounts.
First try to delete Alice (expect `23503`), then create a test user without
accounts and delete them. Explain why financial domains choose `RESTRICT`.

### 2.5. Migration with goose
Install goose and turn the change from 2.1 into a migration:

```bash
go install github.com/pressly/goose/v3/cmd/goose@latest
mkdir -p migrations
goose -dir ./migrations postgres "postgres://course:course@localhost:5432/course?sslmode=disable" create add_account_closed_at sql
```

Fill in `-- +goose Up` and `-- +goose Down`, run `goose up`, check `\d accounts`,
then run `goose down` and make sure the schema rolled back. For `CREATE INDEX CONCURRENTLY`, add
`-- +goose NO TRANSACTION`.

### 2.6. Expand/contract (bonus)
Rename `users.display_name` to `users.name` without downtime: add the new column, dual-write,
switch reads, drop the old one. Lay out the steps and verify that each step is compatible
with the old version of the application.

**Block criterion:** migrations apply and roll back; constraints actually fire.

---

## Block 3. Transactions and concurrency (week 3)

### 3.1. `FOR UPDATE` in practice
Session A:

```sql
BEGIN;
SELECT id, balance FROM accounts WHERE id = 1 FOR UPDATE;
```

Session B:

```sql
UPDATE accounts SET balance = balance + 10 WHERE id = 1;  -- will hang
```

In a third session, look at `pg_stat_activity` and `pg_blocking_pids`. Finish A with `COMMIT`
and explain what B saw.

### 3.2. Lost update
Repeat the scenario: A and B read a balance of 1000, both subtract 100 via
`UPDATE accounts SET balance = <read value> - 100`. You get 800 instead of 700. Fix it in two
ways: `balance = balance - 100` and optimistic locking via `version`. Compare.

### 3.3. Deadlock
A: `UPDATE accounts ... WHERE id = 1;` then `... WHERE id = 2;`.
B: `UPDATE ... WHERE id = 2;` then `... WHERE id = 1;`.
Wait for `40P01`, find the entry in the log. Fix it: lock accounts in the same order
(`SELECT ... WHERE id = ANY($1) ORDER BY id FOR UPDATE`). Repeat 20 times.

### 3.4. Queue with `SKIP LOCKED`
Insert 10 jobs into `jobs`. Start two workers (two `psql` sessions or two goroutines); each loops
to claim a job with the query from the cheat sheet, "works" for 1 second (`pg_sleep`), and marks it `done`.
Prove that no job is processed twice. Then remove `SKIP LOCKED` and show
that the workers queue up behind each other.

### 3.5. Isolation: RC vs RR
A: `BEGIN ISOLATION LEVEL REPEATABLE READ; SELECT count(*) FROM transfers;`
B: insert a transfer and `COMMIT`.
A: repeat `SELECT count(*)` — the count did not change. Repeat with `READ COMMITTED` — it changed.
Write down which snapshot each transaction sees.

### 3.6. Serializable and retry
Two `SERIALIZABLE` transactions simultaneously check an invariant (for example, the total debits of an account
do not exceed the limit) and insert a ledger entry. Trigger `40001` on at least one. Write a retry loop
with exponential backoff and explain why the whole transaction must be retried, not a single query.

**Block criterion:** lost update, deadlock, and `40001` are reproduced; the fixes work.

---

## Block 4. Idempotency and outbox (week 4)

### 4.1. Design the key table
Explain each column of `idempotency_keys` in [`init/01-schema.sql`](init/01-schema.sql):
why `key` is the PK, what `request_hash`, `status`, `response_body`, and `expires_at` are for. Which fields
are needed for replay, and which for claiming a "stuck" key?

### 4.2. Atomic claim
Insert a key via `ON CONFLICT (key) DO NOTHING RETURNING key`. Run 10 concurrent
clients with the same key. Verify that `RETURNING` returned a row exactly once. Explain
why `SELECT` + `INSERT` without `ON CONFLICT` causes a race.

### 4.3. Replay and payload conflict
For a completed key, return the stored `response_code` and `response_body`. For the same key
with a different `request_hash`, return 409. For `in_progress` — 409/`Retry-After`. Describe the three branches
in one pseudocode block.

### 4.4. `POST /transfers` contract
Design the handler:
- the `Idempotency-Key` header is required;
- the key is bound to `user_id`;
- the business record and the key are committed in **one** transaction;
- the response is stored before `COMMIT`;
- a crash after `COMMIT` but before the response to the client does not create a second transfer.

Draw a sequence of 6–8 steps and mark the failure points.

### 4.5. Outbox relay
In the same transaction as the transfer, insert an event into `outbox`. Write a worker:
`SELECT ... FOR UPDATE SKIP LOCKED LIMIT 10` → send to the "broker" (stub/log) → mark
`published_at`. Kill the worker between sending and marking. Prove that the event will be sent
again, and add deduplication on the consumer side.

Problem: the current schema does not distinguish "claimed" from "sent". Add via migration
`locked_at`, `locked_by`, `last_error` and implement returning stuck events to work.

### 4.6. Cleanup
Delete expired keys in batches of 1,000 without locking the table for long. Measure `n_dead_tup` before and
after. Compare with `DELETE` of all rows in a single query. Describe when partitioning
`outbox`/`idempotency_keys` by month is better.

**Block criterion:** 10 concurrent requests with the same key create one transfer; the outbox
survives a worker crash.

---

## Block 5. Performance (week 5)

### 5.0. Data
Load 100,000 users, 100,000 accounts, and 1,000,000 transfers:

```sql
INSERT INTO users (email, display_name)
SELECT 'user' || g || '@example.com', 'User ' || g
FROM generate_series(1, 100000) AS g;

INSERT INTO accounts (user_id, currency, balance)
SELECT id, 'EUR', 1000.00
FROM users
WHERE email LIKE 'user%@example.com';

INSERT INTO transfers (from_account_id, to_account_id, amount, status, created_at)
SELECT 1 + (g % c),
       1 + ((g + 1) % c),
       round((random() * 100)::numeric, 2) + 0.01,
       'completed',
       now() - (random() * interval '365 days')
FROM (SELECT count(*)::int AS c FROM accounts) n,
     generate_series(1, 1000000) AS g;

ANALYZE;
```

### 5.1. OFFSET vs keyset
Enable `\timing`. First create an index matching the global order:

```sql
CREATE INDEX CONCURRENTLY transfers_created_idx
    ON transfers (created_at DESC, id DESC);
```

Compare:
`SELECT ... ORDER BY created_at DESC, id DESC LIMIT 50 OFFSET 500000` and the keyset query with a cursor
at that position. Capture `EXPLAIN (ANALYZE, BUFFERS)` for both. Explain the difference in `Buffers`.

### 5.2. Column order in a composite index
For the query `WHERE from_account_id = $1 ORDER BY created_at DESC, id DESC LIMIT 50`, compare
the indexes `(from_account_id, created_at DESC, id DESC)` and `(created_at DESC, id DESC, from_account_id)`.
Drop the second one after the experiment. What is the plan for each?

### 5.3. Partial index
Create `CREATE INDEX CONCURRENTLY ... ON transfers (created_at) WHERE status = 'pending'`.
Compare its size with a full index on `created_at`. Verify that the plan uses the partial index
only when the condition `status = 'pending'` is present.

### 5.4. GIN on JSONB
Create a GIN index `ON outbox USING gin (payload jsonb_path_ops)`. Compare
`EXPLAIN (ANALYZE, BUFFERS)` for `payload @> '{"currency":"EUR"}'` with and without the index
(`DROP INDEX` / `SET enable_seqscan = off`). When does GIN lose to a seq scan?

### 5.5. Bloat and VACUUM
Open a transaction and update 100,000 rows without committing. In another session, watch
`n_dead_tup` and the table size. Run `VACUUM` and compare the file size. Then `VACUUM FULL`
(it takes an `ACCESS EXCLUSIVE` lock) and explain why it is avoided in production.

### 5.6. `pg_stat_statements`
Reset statistics, run 10 different queries several times each, find the top by
`total_exec_time`. Compare with the top by `mean_exec_time`. Why are these different lists?

### 5.7. Pool size
An application in 4 pods, `MaxConns = 25`, `max_connections = 100`. What happens during a deploy?
Propose a configuration with PgBouncer and headroom for migrations/admins. Calculate server connections.

**Block criterion:** before/after measurements, plans with `Buffers`, and explanations of index choices.

---

## Block 6. Go service (week 6)

### 6.1. Pool
Create `internal/db/pool.go` with `pgxpool.ParseConfig`, limits, `Ping` at startup, and `Close`
in `main`. Configure `MaxConnLifetime`, `MaxConnIdleTime`, `HealthCheckPeriod`.

### 6.2. Repository
Implement:
- `GetAccount(ctx, id) (Account, error)`;
- `ListTransfers(ctx, accountID, cursor, limit) ([]Transfer, error)` — keyset;
- `CreateTransfer(ctx, input) (Transfer, error)`.

Requirements: `context` everywhere, `pgx.CollectRows`/`RowToStructByName`, checking `rows.Err()`,
no SQL concatenation.

### 6.3. Transaction and errors
Transfer: lock the two accounts in `id` order, check the balance, update, insert the transfer,
two entries, and the outbox — in one transaction. Handle `23505`, `23514`, `40001`, `40P01`
via `errors.As(*pgconn.PgError)`. For `40001`/`40P01`, retry the whole transaction
(3 attempts, jitter).

### 6.4. sqlc
Describe 3 queries in `queries/*.sql` (`:one`, `:many`, `:execrows`) and generate the code.
Compare with hand-written pgx: what became safer, what did you lose (dynamic filters?).

### 6.5. Migrations
Connect goose (or golang-migrate) to the service: `embed.FS`, run at startup in dev and as a separate
command in CI. Verify that the service does not start on a "half-schema".

### 6.6. Integration test
Spin up PostgreSQL with `testcontainers-go/modules/postgres`, apply migrations, run the
transfer scenario. The test must:
- send two identical requests with the same `Idempotency-Key` in parallel;
- verify that exactly one transfer is created;
- verify balances afterward;
- verify that the outbox contains one event.

### 6.7. Timeouts and cancellation
Wrap the handler in `context.WithTimeout(2*time.Second)`. Execute `pg_sleep(5)` via the API and
verify that the request is canceled, the connection returns to the pool, and the client gets 504/499.
Compare `57014` and `08006` in the logs.

### 6.8. Load (bonus)
`k6` or `hey`: 50 RPS on `GET /transfers`, 10 RPS on `POST /transfers` with different keys.
Capture p95/p99, `pg_stat_statements`, `pg_stat_activity`. Find the first bottleneck.

**Block criterion:** `go test ./...` is green, the idempotency test is reproducible, retry works.

---

## Capstone acceptance

- [ ] `docker compose down -v && docker compose up -d` brings up the schema with no manual steps.
- [ ] Migrations apply from scratch and roll back; CI has a check.
- [ ] `POST /transfers` is idempotent: 10 concurrent retries — one transfer.
- [ ] Retry with a different payload and the same key — 409.
- [ ] Outbox: the event is not lost on a worker crash; the consumer deduplicates.
- [ ] Keyset pagination on 1M rows does not degrade; `EXPLAIN` shows Index Scan.
- [ ] No unexplained `Seq Scan` on a large table in a hot query.
- [ ] `pg_stat_statements` shows no queries with inexplicably high `total_exec_time`.
- [ ] All queries accept `context`; a client timeout cancels the query.
- [ ] The pool is configured; the connection count is calculated and recorded in the README.
- [ ] `go vet ./...`, `go test ./...`, `sqlc vet` pass.

## Self-check rubric

| Criterion | 0 | 1 | 2 |
|---|---|---|---|
| SQL | queries do not run | they run, but without plan explanation | correct, with indexes and plan |
| Schema | no constraints | constraints exist but are untested | constraints and migrations verified by rollback |
| Transactions | lost update reproduced in code | fixed, but without retry | lock order, retry, tests |
| Idempotency | the key is useless | the key exists, but the race remains | atomic claim, replay, 409 |
| Performance | no measurements | measurements exist, conclusions are shallow | before/after, `Buffers`, justified choice |
| Go | code compiles | tests exist, but without a DB | testcontainers, context, errors, pool |

**16–18** — ready for a PostgreSQL mock interview. **10–15** — review the weak blocks.
**Less than 10** — go back to the theory and repeat the practice a day later.
