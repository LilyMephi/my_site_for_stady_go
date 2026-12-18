# Research: PostgreSQL, MVCC, and transactions

**Date:** 08.12.2026
**Projects:** 01 (basics), 04 (fintech)
**Status:** draft
**Version:** PostgreSQL 19 (19.11.2026); the course uses 16+ for stability.

## Questions

1. How does MVCC let readers avoid blocking writers?
2. How do RC/RR/Serializable differ in PostgreSQL, and which anomalies remain?
3. Which lock modes exist, and when do you use `FOR UPDATE`/`FOR SHARE`/`SKIP LOCKED`?
4. Which indexes exist, and how do you read `EXPLAIN`?
5. How do you do keyset pagination, migrations, and connection pooling?

## Facts

### MVCC

- PostgreSQL uses multiversion concurrency control: readers see a snapshot and don't block
  writers; writers don't block readers. Old row versions are removed by `VACUUM`.
  Source: [PostgreSQL: Concurrency Control](https://www.postgresql.org/docs/current/mvcc.html).
- `VACUUM` is needed to reclaim space and prevent wraparound; bloat is a consequence of long
  transactions and infrequent vacuuming. Source: [Routine Vacuuming](https://www.postgresql.org/docs/current/routine-vacuuming.html).
- Sequences are not transactional: `nextval` is not rolled back. Source: [Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html), Important.

### Isolation

- `Read Committed` is the default level: each statement sees a snapshot at the start of the statement;
  two `SELECT`s in one transaction can see different data.
  Source: [Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html).
- `Repeatable Read` in PostgreSQL sees a snapshot at the start of the transaction and **does not allow phantom reads**,
  but does allow **serialization anomalies** (for example, write skew).
  Source: Transaction Isolation, Table 13.1.
- `Serializable` is implemented via **SSI** (Serializable Snapshot Isolation): it tracks
  read/write dependencies and aborts a transaction with `40001`.
  Source: Transaction Isolation, §13.2.3.
- On `40001`, you must retry the **whole transaction** with a new snapshot; retrying only part of the transaction
  is unsafe. Source: Transaction Isolation, §13.2.2.
- `READ ONLY DEFERRABLE` waits for a safe snapshot; this is the only case where Serializable
  blocks but RR doesn't. Source: Transaction Isolation, §13.2.3.
- SSI uses predicate locks `SIReadLock`, visible in `pg_locks`.
  Source: Transaction Isolation, §13.2.3.

### Locking

- Table lock modes: `ACCESS SHARE`, `ROW SHARE`, `ROW EXCLUSIVE`, `SHARE UPDATE EXCLUSIVE`,
  `SHARE`, `SHARE ROW EXCLUSIVE`, `EXCLUSIVE`, `ACCESS EXCLUSIVE`.
  Source: [Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html).
- Row-level: `FOR UPDATE`, `FOR NO KEY UPDATE`, `FOR SHARE`, `FOR KEY SHARE`; they block
  writers/lockers, but not readers. Source: Explicit Locking, §13.3.2.
- `FOR UPDATE` may write to disk; `FOR NO KEY UPDATE` is weaker and doesn't block `FOR KEY SHARE`.
  Source: Explicit Locking, §13.3.2.
- Deadlocks arise from different lock orders; PostgreSQL itself aborts one transaction.
  The best defense is a consistent lock acquisition order. Source: Explicit Locking, §13.3.4.
- `pg_advisory_xact_lock` is a transactional advisory lock; released on commit/rollback.
  Source: Explicit Locking, §13.3.5.
- `SKIP LOCKED` is for queues; not for money operations that need strict ordering/consistency.

### Indexes and plans

- Index types: B-tree (default), hash, GiST, SP-GiST, GIN, BRIN.
  Source: [Index Types](https://www.postgresql.org/docs/current/indexes-types.html).
- Partial/expression/covering/multicolumn indexes are needed for a specific query; an index slows down
  inserts and takes up space.
- `EXPLAIN (ANALYZE, BUFFERS)` executes the query and shows actual rows, timing, and page reads;
  `EXPLAIN` without `ANALYZE` is the planner's estimate.
  Source: [Using EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html).
- `pg_stat_statements` helps find heavy queries; `auto_explain` logs plans of slow queries.
  Source: [pg_stat_statements](https://www.postgresql.org/docs/current/pgstatstatements.html).

### Pagination, N+1, migrations, pool

- Keyset: `where (created_at, id) < ($1, $2) order by created_at desc, id desc limit $3`;
  `id` is the tiebreaker. OFFSET scans and discards rows.
- N+1: one query for the list + N queries for relations; treated with JOIN, a batch `id = any($1)`, or
  eager loading.
- Migrations: forward only; for incompatible changes use expand/contract; `CREATE INDEX CONCURRENTLY`
  doesn't block writes, but can't run inside a transaction.
- Pool: `database/sql` — `SetMaxOpenConns`, `SetMaxIdleConns`, `SetConnMaxLifetime`, `SetConnMaxIdleTime`;
  `pgxpool` — `MaxConns`, `MinConns`, `MaxConnLifetime`, `MaxConnIdleTime`, `HealthCheckPeriod`.
  Source: [database/sql](https://pkg.go.dev/database/sql#DB), [pgxpool](https://pkg.go.dev/github.com/jackc/pgx/v5/pgxpool#Config).

## Mental models

- **MVCC is snapshots, not locks.** A reader doesn't wait for a writer; but old versions have to be cleaned up.
- **Isolation level is a set of allowed anomalies.** Choose by invariant, not "just in case".
- **Write skew isn't caught by ordinary row locking.** You need Serializable, an anchor row, or a constraint.
- **An index is for a query, not "just in case".** Plan first, then index.
- **Retrying `40001` is part of the protocol, not an error.** Without retry, Serializable is inconvenient.

## Implications for projects

### 01 TaskFlow

- Add an RC/RR/Serializable table with anomalies and explain why RC is enough for TaskFlow.
- Add `ETag`/`If-Match` or `version` for optimistic locking; `409` on conflict.
- Add keyset pagination with a tiebreaker.
- Add `EXPLAIN (ANALYZE, BUFFERS)` as mandatory practice.
- Add the `pgxpool` pool and its parameters.
- Explain N+1 and the batch query.

### 04 Ledger

- Go deeper on SSI, `40001`, retrying the whole transaction, `READ ONLY DEFERRABLE`.
- Add lock modes and acquisition order, `pg_locks`, `deadlock_timeout`.
- Add advisory locks and their limits.
- Explain why `SKIP LOCKED` is not for money.
- Add `23P01` exclusion constraints, `23505`, `40P01`.

## Misconceptions

- "Repeatable Read in PostgreSQL = Serializable." No, RR allows serialization anomalies.
- "Serializable doesn't block, so there will be no errors." No, there will be `40001`, and you need a retry.
- "MVCC eliminates VACUUM." No, old versions must be cleaned up.
- "An index always speeds things up." No, it slows writes and takes up space.
- "OFFSET works fine at depth." No, it scans and discards rows.
- "`FOR UPDATE` is the only way to lock a row." There are `FOR NO KEY UPDATE`, `FOR SHARE`,
  `FOR KEY SHARE`.

## Open questions

- Should the course cover partitioning and logical replication in project 04?
- Which isolation level should be the default for Ledger: RR or Serializable?
- Is `pg_stat_statements` needed in the docker-compose of project 01?

## Sources

- [PostgreSQL: Concurrency Control](https://www.postgresql.org/docs/current/mvcc.html)
- [PostgreSQL: Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
- [PostgreSQL: Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html)
- [PostgreSQL: Index Types](https://www.postgresql.org/docs/current/indexes-types.html)
- [PostgreSQL: Using EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html)
- [PostgreSQL: Routine Vacuuming](https://www.postgresql.org/docs/current/routine-vacuuming.html)
- [PostgreSQL 19 release](https://www.postgresql.org/about/news/postgresql-19-released-3449/)
- [database/sql](https://pkg.go.dev/database/sql)
- [pgxpool](https://pkg.go.dev/github.com/jackc/pgx/v5/pgxpool)
