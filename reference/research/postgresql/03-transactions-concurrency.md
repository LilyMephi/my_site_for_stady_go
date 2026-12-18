# Transactions and Concurrency in PostgreSQL

**Date:** 09.12.2026
**Block:** 3 — Transactions
**Course projects:** 01 TaskFlow, 02 Pulse, 04 Ledger
**Goal:** Learn to write transactions that stay correct under concurrent requests and failures: isolation levels, pessimistic and optimistic locking, handling `40001`/`40P01`, and careful transaction handling in Go via pgx/v5.

> Version: PostgreSQL 19 (`/docs/current`, release 19.11.2026) [1]; examples are compatible with 18+, differences are noted (`transaction_timeout` — 17+). pgx v5.13.0, Go 1.25+ [17].

## What to Learn (Topic Map)

- **ACID and transactions** — WAL/MVCC, `BEGIN`/`COMMIT`/`ROLLBACK`, savepoints, `25P02` (§1–2).
- **Isolation** — RC by default, RR, Serializable, anomaly table (§3).
- **Locking** — 4 `FOR ...` modes, `NOWAIT`, `SKIP LOCKED`, `version` column, retry (§4–5).
- **Deadlocks, advisory locks, long transactions** — `40P01`, lock ordering, bloat, timeouts (§6–8).
- **Go + pgx** — `pgx.Tx`, `defer Rollback`, retry helper, `pgxpool` (§9).

## Theory

### 1. ACID in PostgreSQL: Where Each Letter Lives

ACID is four distinct mechanisms, not one.

| Property | Mechanism | What breaks it |
|---|---|---|
| Atomicity | WAL + MVCC: uncommitted row versions are invisible; on failure everything not in WAL is discarded | `COMMIT` never reached WAL |
| Consistency | Constraints (`CHECK`, `UNIQUE`, `FK`), triggers, types | Application logic outside the DB |
| Isolation | MVCC: each transaction has its own snapshot | The chosen isolation level |
| Durability | WAL is flushed before replying to the client (`synchronous_commit = on`) | `synchronous_commit = off` [9] |

**Atomicity + Durability are WAL.** Data pages are written to disk only after change records have reached the log; on failure the DBMS "rolls forward" (redo) WAL and discards everything not in it [8]. So `COMMIT` is not "write the table" but "flush the WAL record and get an acknowledgment": that is why it is cheap, and one `fsync` covers many small transactions [8].

**Isolation is MVCC, not read locks.** A reader sees a snapshot and does not block a writer; old row versions live as long as at least one transaction might see them, so a long transaction gets in the way of `VACUUM` (§8).

**Durability has a switch.** With `synchronous_commit = off`, the server does not wait for a WAL `fsync`: acknowledgment is faster, but the last transactions may be lost on a server crash (not a client crash) [9]; acceptable for metrics, not for money.

**Remember:** sequences (`serial`, `nextval`) are not transactional — the value is immediately visible to other sessions and is not rolled back on `ROLLBACK` [2]. Gaps in `id` are normal.

### 2. Transaction Control

#### 2.1. Autocommit and Implicit Transactions

Outside a `BEGIN` block, PostgreSQL runs in autocommit mode: **each statement is a separate transaction**, commit happens implicitly at the end of a successful statement, and rollback happens on error [4]. Therefore an `INSERT` followed by an `UPDATE` without `BEGIN` is two independent transactions, and a failure between them leaves the data half-changed.

In Go, autocommit is also the default behavior: `pool.Exec` without `Begin` executes the statement in its own transaction.

#### 2.2. `COMMIT`, `ROLLBACK`, and the Aborted State

```sql
BEGIN;
UPDATE accounts SET balance = balance - 100 WHERE id = 1;
UPDATE accounts SET balance = balance + 100 WHERE id = 2;
COMMIT;
```

If the second `UPDATE` fails (for example, `CHECK (balance >= 0)`), the transaction enters the **aborted state**: all commands except `COMMIT` and `ROLLBACK` are rejected, and `COMMIT` behaves like `ROLLBACK` [7]. The client receives `25P02` (`in_failed_sql_transaction`) [10]. The takeaway: after an error you need `ROLLBACK`, not "I'll try one more query".

#### 2.3. Savepoints

There are no nested transactions, but there are savepoints — a point inside a transaction that you can roll back to without losing the whole transaction [5].

```sql
BEGIN;
INSERT INTO transfers (from_account_id, to_account_id, amount) VALUES (1, 2, 100);

SAVEPOINT sp_bonus;
UPDATE accounts SET balance = balance + 10 WHERE id = 2;  -- optional part
ROLLBACK TO SAVEPOINT sp_bonus;                            -- rolled back only this

COMMIT;  -- everything except the bonus was applied
```

- `ROLLBACK TO SAVEPOINT` **does not end** the transaction — it is the only way to leave the aborted state without rolling back everything [7].
- `RELEASE SAVEPOINT` destroys the point while keeping the effect of commands after it; an older savepoint with the same name becomes available again [5].
- Locks acquired after a savepoint are released when rolling back to it [3].

#### 2.4. Status, `READ ONLY`, `DEFERRABLE`

A connection has status `I` (not in a transaction), `T` (in a transaction), or `E` (failed/aborted); in pgx — `conn.PgConn().TxStatus()` [18]. In state `E` it is pointless to send SQL.

`SET TRANSACTION READ ONLY` forbids `INSERT`/`UPDATE`/`DELETE`/`MERGE`, DDL, and `COPY FROM` into non-temporary tables, but this is a "high-level" concept: it does not forbid all writes to disk [6]. `DEFERRABLE` works only with `SERIALIZABLE READ ONLY` — the transaction waits for a safe snapshot at startup and then does not risk getting `40001` [6].

### 3. Isolation Levels

PostgreSQL implements three levels: `READ UNCOMMITTED` behaves like `READ COMMITTED` [2]. The level is set in `BEGIN`/`SET TRANSACTION` and **cannot be changed after the transaction's first query** [6].

#### 3.1. Anomaly Table (Table 13.1)

| Level | Dirty read | Nonrepeatable read | Phantom read | Serialization anomaly |
|---|---|---|---|---|
| Read uncommitted | allowed (not in PG) | possible | possible | possible |
| Read committed (default) | no | **possible** | **possible** | **possible** |
| Repeatable read | no | no | allowed (not in PG) | **possible** |
| Serializable | no | no | no | no |

Source: Table 13.1 [2]. RR in PostgreSQL does not allow phantom reads — this is stronger than the standard, and the standard permits it [2]. What actually hurts in code:

| Anomaly | Essence | RC | RR | Serializable |
|---|---|---|---|---|
| Lost update | two read-modify-write operations overwrote each other | yes | no (at the cost of `40001`) | no |
| Write skew | both transactions read an invariant and both violated it | yes | **yes** | no |
| Phantom | a repeated query returned a different set of rows | yes | no | no |

#### 3.2. Read Committed: Per-Statement Snapshot

Each `SELECT` sees data committed **before the start of that query**; two consecutive `SELECT`s in the same transaction can see different data [2].

`UPDATE`/`DELETE` find rows using a snapshot from the start of the command, but if a row has already been updated by a concurrent transaction, they wait for it to finish, and after its commit **re-read the new version and re-check `WHERE`** [2]. That is why `UPDATE accounts SET balance = balance + 100` does not lose an update, whereas a read-modify-write in the application does.

#### 3.3. Repeatable Read: Per-Transaction Snapshot

The snapshot is taken at the first non-transaction-control statement and lasts until the end of the transaction [2]. If the transaction tries to modify a row that a concurrent transaction changed after the snapshot began, the server aborts it:

```text
ERROR:  could not serialize access due to concurrent update
```

This is `40001` (`serialization_failure`) [10]. The documentation prescribes aborting the transaction and **retrying the whole thing**: on the next run the snapshot already includes the other transaction's change [2]. Read-only transactions at RR do not get such errors [2].

The documentation is careful about write skew: an RR snapshot "is not necessarily consistent with any serial execution", so business rules "will probably not work correctly without explicit locking" [2]. Each transaction is individually correct, but together the invariant is violated.

#### 3.4. Serializable: SSI

Serializable = Repeatable Read + tracking of read/write dependencies (Serializable Snapshot Isolation) [2]. There are no additional locks, just monitoring overhead, and if an anomaly is possible one transaction is aborted:

```text
ERROR:  could not serialize access due to read/write dependencies among transactions
```

Also `40001` [2][10]. The mechanism is predicate locks (`SIReadLock` in `pg_locks`), which **do not block** and therefore cannot cause a deadlock [2]. Consequence: data read in a Serializable transaction is valid only after a successful commit [2]. Cost: a sequential scan takes a predicate lock on the whole table and increases the frequency of `40001` [2].

**Remember:** `40001` is a normal "retry" signal. What gets retried is **the whole transaction with a new snapshot**, not an individual statement: a partial retry already sees an inconsistent state.

### 4. Pessimistic Locking

#### 4.1. Four Modes

`SELECT ... FOR <mode>` locks the rows it finds until the end of the transaction [3][11].

| Mode | Blocks | Does not block | Who takes it implicitly |
|---|---|---|---|
| `FOR UPDATE` | `UPDATE`, `DELETE`, all `FOR ...` | regular `SELECT` | `DELETE`; `UPDATE` of key columns |
| `FOR NO KEY UPDATE` | `UPDATE`, `FOR UPDATE/SHARE/NO KEY UPDATE` | `FOR KEY SHARE` | regular `UPDATE` |
| `FOR SHARE` | `UPDATE`, `DELETE`, `FOR UPDATE/NO KEY UPDATE` | `FOR SHARE`, `FOR KEY SHARE` | — |
| `FOR KEY SHARE` | `DELETE`, `UPDATE` of key | other `UPDATE`s | FK checks |

Source: Table 13.3 [3]. Row locks **do not affect reads** — a regular `SELECT` ignores them; they are held until the end of the transaction or until rollback to a savepoint; the number of rows is unlimited, but `FOR UPDATE` may write to disk when marking rows [3]. In RR/Serializable, trying to lock a modified row gives `40001` instead of waiting [3].

#### 4.2. `NOWAIT` and `SKIP LOCKED`

```sql
SELECT * FROM jobs WHERE id = $1 FOR UPDATE NOWAIT;   -- 55P03 instead of waiting
SELECT * FROM jobs WHERE status = 'queued'
ORDER BY run_at, id
FOR UPDATE SKIP LOCKED LIMIT 10;                       -- "first come, first served"
```

`NOWAIT` returns an error if a row cannot be locked immediately (`55P03 lock_not_available`) [11][10]; `SKIP LOCKED` skips such rows. The documentation says plainly about `SKIP LOCKED`: skipping locked rows **gives an inconsistent view of the data**, so it is not for general-purpose work but for reducing contention among multiple consumers of a queue-like table [11].

#### 4.3. Queue with `SKIP LOCKED`

```sql
BEGIN;

WITH claimed AS (
    SELECT id FROM jobs
    WHERE status = 'queued' AND run_at <= now()
    ORDER BY run_at, id
    FOR UPDATE SKIP LOCKED
    LIMIT $1
)
UPDATE jobs j
SET status = 'running', locked_at = now(), attempts = j.attempts + 1
FROM claimed c
WHERE j.id = c.id
RETURNING j.id, j.kind, j.payload;

COMMIT;
```

`FOR UPDATE` in the CTE acquires the rows, `SKIP LOCKED` excludes rows already taken by another worker, and `UPDATE` records the "claim" in the same transaction — two workers will not receive the same row.

**Why not for money transfers:** `SKIP LOCKED` breaks ordering (rows are skipped) and gives inconsistent reads [11], while money requires strict ordering and invariant checking. Transfers use `FOR UPDATE` without `SKIP LOCKED` and with sorting by `id` (§6).

### 5. Optimistic Locking

The idea: don't lock a row while "the client is thinking"; instead, check at write time that nobody changed it. In the course schema, `accounts` has a `version bigint` column.

```sql
UPDATE accounts
SET balance = $2, version = version + 1
WHERE id = $1 AND version = $3
RETURNING version;
```

A row came back — the update was applied; 0 rows — someone got there first: re-read, recompute, retry (retry loop) or return `409`.

```go
tag, err := tx.Exec(ctx, `UPDATE accounts SET balance = $2, version = version + 1
    WHERE id = $1 AND version = $3`, id, newBalance, seenVersion)
if err != nil {
    return err
}
if tag.RowsAffected() == 0 {
    return ErrConflict // concurrent modification: retry or 409
}
```

The pessimistic approach is better for short transactions and hot rows, but creates a queue and a risk of deadlock; the optimistic approach is for cases where time passes between reading and writing, but under high contention it causes a retry storm.

### 6. Deadlocks

A deadlock is when two (or more) processes hold locks that each other needs [3].

```sql
-- session 1                                  -- session 2
BEGIN;                                       BEGIN;
UPDATE accounts SET balance = balance + 100 WHERE id = 1;
                                             UPDATE accounts SET balance = balance + 100 WHERE id = 2;
UPDATE accounts SET balance = balance - 100 WHERE id = 2;  -- waits for session 2
                                             UPDATE accounts SET balance = balance - 100 WHERE id = 1;  -- waits for session 1
```

- The deadlock check does not run immediately, but after `deadlock_timeout` (default `1s`), because it is expensive [12].
- Having found a cycle, the server aborts **one** transaction; which one is unpredictable [3].
- The client receives `40P01 deadlock_detected` [10], and the server log contains `deadlock detected` with "who waits for whom".

Prevention: **a single lock order** ("if both transactions updated rows in the same order, there would be no deadlock" [3], in practice `ORDER BY id`); the strictest mode first [3]; short transactions, because waiting for a lock is normally unbounded [3]; retry `40P01` if the order cannot be guaranteed [3].

```sql
-- Correct: accounts are locked in ascending id order
SELECT id, balance FROM accounts WHERE id = ANY($1) ORDER BY id FOR UPDATE;
```

### 7. Advisory Locks

An advisory lock is a lock with application-defined meaning: the server does not check what you are protecting, it only grants a lock by a numeric key [3].

```sql
SELECT pg_advisory_lock(42);        -- session-level, waits
SELECT pg_try_advisory_lock(42);    -- session-level, returns true/false immediately
SELECT pg_advisory_xact_lock(42);   -- transaction-level, until COMMIT/ROLLBACK
SELECT pg_advisory_xact_lock(hashtextextended('outbox-relay', 0));
```

A session-level lock is held until an explicit unlock or the end of the session, **is not released on `ROLLBACK`**, and repeated acquisition stacks — you need the same number of unlocks [3][14]. A transaction-level lock is released automatically at the end of the transaction, with no manual unlock [3][14]; signatures are in Table 9.110 [14].

When to use: migrations, a "single leader" for a background worker, protecting an external resource that has no row in a table. According to the documentation, this is faster than a flag in a table, does not create bloat, and is cleaned up automatically by the server [3]. In queries with `LIMIT`, evaluation order is not guaranteed: extra locks will linger until the end of the session [3].

### 8. Long Transactions

1. **Snapshot bloat.** An open transaction holds the visibility horizon: `VACUUM` cannot remove versions it can still see, and the table with its indexes grows [15].
2. **`idle in transaction`.** The session does nothing but holds a snapshot and possibly locks; even without locks, this gets in the way of vacuum [13].
3. **Lock queue.** While a transaction holds `ACCESS EXCLUSIVE`, everyone else queues up, including `SELECT` [3].

Culprits are looked up in `pg_stat_activity` by `now() - xact_start` [16].

| Parameter | What it limits | Typical value |
|---|---|---|
| `statement_timeout` | one statement | 5–30 s |
| `lock_timeout` | waiting for one lock | 1–3 s |
| `idle_in_transaction_session_timeout` | idle time inside a transaction | 10–60 s |
| `transaction_timeout` (17+) | the whole transaction | 30–120 s |

`SET LOCAL statement_timeout = '5s'` and `SET LOCAL lock_timeout = '2s'` last until the end of the transaction — convenient for request-scoped limits. Setting `lock_timeout` larger than `statement_timeout` makes no sense: the first one will fire [13].

## SQL Examples

**Reproducing `40001` under Repeatable Read.** Session 1 takes a snapshot:

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT balance FROM accounts WHERE id = 1;   -- 1000.00
```

Session 2 changes the row and commits:

```sql
UPDATE accounts SET balance = balance + 1 WHERE id = 1;
COMMIT;
```

Session 1 tries to change the same row:

```sql
UPDATE accounts SET balance = balance + 1 WHERE id = 1;
```

```text
ERROR:  could not serialize access due to concurrent update
```

The transaction is in state `E`: all that remains is `ROLLBACK` and a retry with a new snapshot [2][7].

**Deadlock.** The sessions lock rows in opposite order (`1→2` and `2→1`); after ~`deadlock_timeout` one gets:

```text
ERROR:  deadlock detected
DETAIL:  Process 4242 waits for ShareLock on transaction 4243; blocked by process 4243.
        Process 4243 waits for ShareLock on transaction 4242; blocked by process 4242.
HINT:  See server log for query details.
```

**Lock diagnostics** during an incident:

```sql
SELECT pid, locktype, mode, granted, relation::regclass
FROM pg_locks WHERE NOT granted;
```

**"Single leader":** `SELECT pg_try_advisory_lock(hashtextextended('outbox-relay', 0));` returns `true` to the first instance and `false` to the second. The lock is session-level — don't forget `pg_advisory_unlock` on graceful shutdown [14].

## Go Example (pgx/v5)

### 9.1. Basic Pattern: `defer` + `ErrTxClosed`

```go
func debit(ctx context.Context, pool *pgxpool.Pool, accountID, amount int64) error {
	tx, err := pool.Begin(ctx)
	if err != nil {
		return err
	}
	// After a successful Commit this returns pgx.ErrTxClosed — expected.
	defer func() { _ = tx.Rollback(ctx) }()

	if _, err := tx.Exec(ctx,
		`UPDATE accounts SET balance = balance - $2 WHERE id = $1`, accountID, amount); err != nil {
		return err
	}
	return tx.Commit(ctx)
}
```

- `Rollback` returns an error for which `errors.Is(err, pgx.ErrTxClosed)` is true if the transaction is already closed, "but otherwise it is safe to call multiple times" — so `defer tx.Rollback` is safe after `Commit` [18][17]. You cannot ignore all errors: the rest indicate a connection problem, and `pgx.ErrTxCommitRollback` from `Commit` signals an earlier swallowed error [18].

Instead of manual `defer` there is `pgx.BeginFunc`/`pgx.BeginTxFunc`: they open a transaction, call the function, commit on `nil`, and roll back on error, ignoring `ErrTxClosed` [18][17]; the context there is used only for `BEGIN`/`COMMIT`/`ROLLBACK` and "does not affect the execution of `fn`" [18].

### 9.2. Serializable Transfer with Retry

```go
func isRetryable(err error) bool {
	var pgErr *pgconn.PgError
	if !errors.As(err, &pgErr) {
		return false
	}
	return pgErr.Code == "40001" || pgErr.Code == "40P01"
}

func transfer(ctx context.Context, pool *pgxpool.Pool, from, to, amount int64) error {
	const attempts = 5
	var lastErr error

	for i := 0; i < attempts; i++ {
		err := pgx.BeginTxFunc(ctx, pool,
			pgx.TxOptions{IsoLevel: pgx.Serializable},
			func(tx pgx.Tx) error {
				// Same lock order for all transfers — prevents 40P01.
				for _, id := range []int64{min(from, to), max(from, to)} {
					var lockedID int64
					if err := tx.QueryRow(ctx,
						`SELECT id FROM accounts WHERE id = $1 FOR UPDATE`,
						id).Scan(&lockedID); err != nil {
						return err
					}
				}
				if _, err := tx.Exec(ctx,
					`UPDATE accounts SET balance = balance - $1 WHERE id = $2`, amount, from); err != nil {
					return err
				}
				if _, err := tx.Exec(ctx,
					`UPDATE accounts SET balance = balance + $1 WHERE id = $2`, amount, to); err != nil {
					return err
				}
				// Further in the same transaction — transfers and ledger_entries.
				return nil
			})
		if err == nil {
			return nil
		}
		if !isRetryable(err) {
			return err
		}
		lastErr = err

		select {
		case <-ctx.Done():
			return ctx.Err()
		case <-time.After(time.Duration(1<<i) * 50 * time.Millisecond):
		}
	}
	return fmt.Errorf("transfer: %d attempts exhausted: %w", attempts, lastErr)
}
```

Rules without which the code is useless:

1. **The whole** function `fn` is retried, not an individual `UPDATE`: a new snapshot is needed [2].
2. Inside `fn` there must be no external side effects (HTTP, email): a retry will execute them twice.
3. `errors.As` is needed because pgx wraps errors; message text is localized, codes are stable [20].

### 9.3. Worker with `SKIP LOCKED`

```go
func claimBatch(ctx context.Context, pool *pgxpool.Pool, n int) ([]Job, error) {
	var jobs []Job

	err := pgx.BeginFunc(ctx, pool, func(tx pgx.Tx) error {
		rows, err := tx.Query(ctx, `
			WITH claimed AS (
			    SELECT id FROM jobs
			    WHERE status = 'queued' AND run_at <= now()
			    ORDER BY run_at, id
			    FOR UPDATE SKIP LOCKED
			    LIMIT $1
			)
			UPDATE jobs j
			SET status = 'running', locked_at = now(), attempts = j.attempts + 1
			FROM claimed c
			WHERE j.id = c.id
			RETURNING j.id, j.kind, j.payload`, n)
		if err != nil {
			return err
		}
		defer rows.Close()

		for rows.Next() {
			var j Job
			if err := rows.Scan(&j.ID, &j.Kind, &j.Payload); err != nil {
				return err
			}
			jobs = append(jobs, j)
		}
		return rows.Err()
	})
	return jobs, err
}
```

The transaction ends immediately after the "claim": the work happens outside the transaction, otherwise you get a long transaction (§8) and `idle in transaction` while the worker talks to the network.

### 9.4. `pgxpool` and Concurrency

`*pgx.Conn` is **not** thread-safe — you need `pgxpool` [17]; `pgxpool.Pool` has `Begin`/`BeginTx` and works with `pgx.BeginFunc`/`BeginTxFunc` [19][18]. `pgx.Tx` is bound to one connection: you cannot pass it to goroutines. A context in pgx **does not** roll back a transaction on cancellation: "unlike `database/sql`, the context only affects the begin command; there is no automatic rollback when the context is canceled" [18]. A canceled context leaves the transaction open until you call `Rollback` (or until `idle_in_transaction_session_timeout` fires).

## Pitfalls

1. **Retrying only part of a transaction.** After `40001` you need a new snapshot and a retry of the whole operation, otherwise the decision is made on inconsistent data [2].
2. **A transaction during an HTTP call.** While an external request is in flight, locks and the snapshot are held; on a service timeout the transaction hangs for minutes. Gather data → close → call → open a new one.
3. **A goroutine per transaction.** `pgx.Tx` is a single connection; parallel `Exec` calls will race on the protocol.
4. **Forgetting `RowsAffected()`.** An `UPDATE ... WHERE version = $1` without checking the row count turns a conflict into a "silent success".
5. **Different lock order.** The most common cause of `40P01`; fixed with `ORDER BY id` [3].
6. **`SKIP LOCKED` instead of FIFO.** Order is not guaranteed, reads are inconsistent [11]; for strict sequencing you need a single consumer or explicit numbering.
7. **`FOR UPDATE` without an index.** All scanned rows are locked, not just matching ones: thousands of locks and deadlocks.
8. **`SET TRANSACTION` after a query.** The isolation level can no longer be changed — you get a warning and the previous level [6].
9. **`COMMIT` in the aborted state.** It does not save the transaction, it rolls it back [7]; the application must recognize this.
10. **`synchronous_commit = off` "for speed".** This gives up durability of the last transactions [9]; unacceptable for payments.

## Practice (4–6 tasks)

1. **Savepoint scenario.** Perform a transfer, then try to credit a bonus that violates `CHECK (balance >= 0)`. Roll back to the savepoint and finish the transaction successfully. *Check:* `ledger_entries` has two rows for the transfer and no bonus row.
2. **Reproduce `40001`.** Using two sessions at `REPEATABLE READ`, update one row, record the error text and SQLSTATE; repeat at `READ COMMITTED` and explain the difference. *Check:* two different outcomes and an explanation via "snapshot per transaction" vs "snapshot per statement".
3. **Queue with `SKIP LOCKED`.** Run two workers on `jobs`; make sure no job is issued twice and the second worker does not wait for the first. *Check:* no two `running` rows on the same `id`, `attempts` matches the number of claims.
4. **Optimistic locking.** Implement `UPDATE ... WHERE version = $2 RETURNING version` with handling for `0 rows` and simulate two concurrent clients. *Check:* exactly one conflict in the log, the balance changed once.
5. **Deadlock on demand.** Build two transactions with opposite lock order, get `40P01`, then rewrite with `ORDER BY id` and run it 10 times. *Check:* before the fix — an error within `deadlock_timeout`; after — 10/10 successful runs.
6. **Timeouts.** With `lock_timeout = '1s'`, lock a row in one session and update it in another; explain why `statement_timeout` would not have fired here. *Check:* error `55P03`, wait ≈ 1 s.

## Self-Check Checklist

- [ ] I can explain why `COMMIT` is cheap and what exactly is flushed to disk [8].
- [ ] I can name the default level and that it gives a snapshot per statement [2].
- [ ] I know the SQLSTATEs for `40001`, `40P01`, `25P02`, `55P03` [10].
- [ ] I can name the four row lock modes and who takes them implicitly [3].
- [ ] I can explain why `SKIP LOCKED` is not suitable for money [11].
- [ ] I can explain why the server resolves deadlocks and how to prevent them [3].
- [ ] I remember that `pg_advisory_lock` is not released on `ROLLBACK` [3].
- [ ] I write `defer tx.Rollback(ctx)` and can explain the role of `pgx.ErrTxClosed` [18].
- [ ] I retry `40001`/`40P01` in full, with a new snapshot and backoff.

## Sources

1. PostgreSQL 19, Chapter 13 "Concurrency Control" — https://www.postgresql.org/docs/current/mvcc.html — where MVCC and locking sit in the architecture.
2. PostgreSQL 19, §13.2 "Transaction Isolation" (Table 13.1, §13.2.1–13.2.3) — https://www.postgresql.org/docs/current/transaction-iso.html — levels, anomalies, SSI, `40001`, non-transactional sequences.
3. PostgreSQL 19, §13.3 "Explicit Locking" — https://www.postgresql.org/docs/current/explicit-locking.html — lock modes, deadlocks, advisory locks, release on rollback to a savepoint.
4. PostgreSQL 19, `BEGIN` — https://www.postgresql.org/docs/current/sql-begin.html — autocommit and an implicit transaction per statement.
5. PostgreSQL 19, `SAVEPOINT`, `ROLLBACK TO`, `RELEASE` — https://www.postgresql.org/docs/current/sql-savepoint.html , https://www.postgresql.org/docs/current/sql-rollback-to.html , https://www.postgresql.org/docs/current/sql-release-savepoint.html — nesting and same-named savepoints.
6. PostgreSQL 19, `SET TRANSACTION` — https://www.postgresql.org/docs/current/sql-set-transaction.html — `READ ONLY`, `DEFERRABLE`, prohibition on changing the level after the first query.
7. PostgreSQL 19, Tutorial §3.4 "Transactions" — https://www.postgresql.org/docs/current/tutorial-transactions.html — the aborted state and `ROLLBACK TO` as a way out of it.
8. PostgreSQL 19, §28.3 "Write-Ahead Logging" — https://www.postgresql.org/docs/current/wal-intro.html — WAL, redo, the cost of a commit.
9. PostgreSQL 19, §28.4 "Asynchronous Commit" — https://www.postgresql.org/docs/current/wal-async-commit.html — `synchronous_commit` and losing the last transactions.
10. PostgreSQL 19, Appendix A "Error Codes" — https://www.postgresql.org/docs/current/errcodes-appendix.html — `40001`, `40P01`, `25P02`, `55P03`.
11. PostgreSQL 19, `SELECT`, "The Locking Clause" — https://www.postgresql.org/docs/current/sql-select.html#SQL-FOR-UPDATE-SHARE — `NOWAIT`, `SKIP LOCKED`, the warning about inconsistent reads.
12. PostgreSQL 19, §19.12 "Lock Management" — https://www.postgresql.org/docs/current/runtime-config-locks.html — `deadlock_timeout`, `log_lock_waits`.
13. PostgreSQL 19, §19.11.1 "Statement Behavior" — https://www.postgresql.org/docs/current/runtime-config-client.html — `statement_timeout`, `transaction_timeout`, `lock_timeout`, `idle_in_transaction_session_timeout`.
14. PostgreSQL 19, §9.29.10 "Advisory Lock Functions" (Table 9.110) — https://www.postgresql.org/docs/current/functions-admin.html#FUNCTIONS-ADVISORY-LOCKS — `pg_advisory_lock*` signatures.
15. PostgreSQL 19, §24.1 "Routine Vacuuming" — https://www.postgresql.org/docs/current/routine-vacuuming.html — why an open transaction blocks vacuum.
16. PostgreSQL 19, `pg_stat_activity` — https://www.postgresql.org/docs/current/monitoring-stats.html#MONITORING-PG-STAT-ACTIVITY-VIEW — diagnosing `idle in transaction` and long transactions.
17. pgx v5.13.0, package docs — https://pkg.go.dev/github.com/jackc/pgx/v5 — `Begin`/`BeginTx`, `BeginFunc`/`BeginTxFunc`, `Tx`, savepoint nesting, `pgxpool` thread safety.
18. pgx v5.13.0, `tx.go` — https://github.com/jackc/pgx/blob/v5.13.0/tx.go — `ErrTxClosed`, `ErrTxCommitRollback`, semantics of `Commit`/`Rollback`, "context only affects the begin command".
19. pgx v5.13.0, `pgxpool` — https://pkg.go.dev/github.com/jackc/pgx/v5/pgxpool — `Pool.Begin`, `Pool.BeginTx`.
20. pgx v5.13.0, `pgconn.PgError` — https://pkg.go.dev/github.com/jackc/pgx/v5/pgconn#PgError — the `Code` field (SQLSTATE); Go stdlib `errors.As` — https://pkg.go.dev/errors#As — extracting `*pgconn.PgError` from a wrapped error.
