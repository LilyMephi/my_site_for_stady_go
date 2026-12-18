# Resources for learning PostgreSQL

**Link check date:** 09.12.2026
**Rule:** start with the primary source (documentation, source code, specification), then a book or article.
Links were checked with an HTTP request; some sites (Stack Overflow, certain blogs) may
block automated requests — open them in a browser.

## 1. Official documentation: a map

Start every question here. PostgreSQL documentation is not a reference to skim
but a textbook with examples. The version in the links is `current` (currently 19.0).

| Topic | Document | Why |
|---|---|---|
| SQL basics | [The SQL Language](https://www.postgresql.org/docs/current/tutorial-sql.html) | SELECT, JOIN, aggregates on the training schema |
| Queries | [Queries](https://www.postgresql.org/docs/current/queries.html) | JOIN, subqueries, `WITH`, windows — canonical examples |
| CTE | [WITH Queries](https://www.postgresql.org/docs/current/queries-with.html) | `MATERIALIZED`, data-modifying CTE |
| Windows | [Window Functions](https://www.postgresql.org/docs/current/functions-window.html) | `ROW_NUMBER`, `LAG/LEAD`, frames |
| INSERT | [INSERT](https://www.postgresql.org/docs/current/sql-insert.html) | `RETURNING`, `ON CONFLICT` |
| SELECT | [SELECT](https://www.postgresql.org/docs/current/sql-select.html) | `LIMIT/OFFSET`, `FOR UPDATE`, `SKIP LOCKED` |
| Types | [Data Types](https://www.postgresql.org/docs/current/datatype.html) | UUID, `TIMESTAMPTZ`, `NUMERIC`, JSONB, arrays |
| Constraints | [Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html) | PK, FK, `CHECK`, `UNIQUE`, `EXCLUDE` |
| Identity | [Identity Columns](https://www.postgresql.org/docs/current/ddl-identity-columns.html) | `GENERATED ... AS IDENTITY` instead of `serial` |
| Indexes | [Indexes](https://www.postgresql.org/docs/current/indexes.html) | B-tree, composite, partial, expression |
| Index types | [Index Types](https://www.postgresql.org/docs/current/indexes-types.html) | GIN, GiST, BRIN, hash |
| GIN | [GIN Indexes](https://www.postgresql.org/docs/current/gin.html) | JSONB, arrays, full-text search |
| Transactions | [Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html) | `BEGIN/COMMIT/ROLLBACK/SAVEPOINT` |
| Isolation | [Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html) | RC/RR/Serializable, anomaly table |
| Locking | [Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html) | modes, `FOR UPDATE`, deadlocks, advisory |
| MVCC | [Concurrency Control](https://www.postgresql.org/docs/current/mvcc.html) | row versions, snapshots |
| VACUUM | [Routine Vacuuming](https://www.postgresql.org/docs/current/routine-vacuuming.html) | bloat, autovacuum, wraparound |
| EXPLAIN | [Using EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html) | plans, `ANALYZE`, `BUFFERS` |
| Tuning | [Performance Tips](https://www.postgresql.org/docs/current/performance-tips.html) | what tuning actually changes |
| `pg_stat_statements` | [pg_stat_statements](https://www.postgresql.org/docs/current/pgstatstatements.html) | finding heavy queries |
| `auto_explain` | [auto_explain](https://www.postgresql.org/docs/current/auto-explain.html) | plans of slow queries in the log |
| Errors | [Error Codes](https://www.postgresql.org/docs/current/errcodes-appendix.html) | `23505`, `40001`, `40P01`, `57014` |
| `psql` | [psql](https://www.postgresql.org/docs/current/app-psql.html) | meta-commands, `\copy`, `\watch` |
| Partitioning | [Table Partitioning](https://www.postgresql.org/docs/current/ddl-partitioning.html) | cleaning up old keys/events |
| Monitoring | [Monitoring](https://www.postgresql.org/docs/current/monitoring.html) | `pg_stat_*`, activity, locks |
| Versions and EOL | [Versioning Policy](https://www.postgresql.org/support/versioning/) | how long your version lives |

## 2. SQL practice

| Resource | Level | Why |
|---|---|---|
| [PGExercises](https://pgexercises.com/) | beginner → advanced | 80+ tasks on a single schema: JOIN, aggregates, windows, recursion. The best free trainer specifically for PostgreSQL |
| [SQLBolt](https://sqlbolt.com/) | beginner | interactive SELECT/JOIN basics in one evening |
| [Mode SQL Tutorial](https://mode.com/sql-tutorial/) | beginner → intermediate | analytical queries, windows, `CASE` |
| [Use The Index, Luke](https://use-the-index-luke.com/) | intermediate | indexes and plans independent of the DBMS; read before block 5 |
| [PostgreSQL Tutorial](https://www.postgresqltutorial.com/) | beginner | quick recipes; a secondary source, verify against the official docs |

## 3. Books

| Book | Author, year | Price | Who and why |
|---|---|---|---|
| [PostgreSQL 14 Internals](https://postgrespro.com/community/books/internals) | Egor Rogov, Postgres Pro | free (PDF) | The best explanation of MVCC, locks, indexes, the buffer cache, and the planner. Version 14, but the concepts apply to 15–19. Read after block 3 |
| [The Art of PostgreSQL](https://theartofpostgresql.com/) | Dimitri Fontaine, 2nd ed., 2026 | paid (~$89) | SQL for application developers: window functions, CTE, types, modeling. Covers PostgreSQL 10–18 |
| [SQL Performance Explained](https://use-the-index-luke.com/) | Markus Winand | site free, book paid | Indexes and performance at the level of "why this particular index". The site is enough |
| [Designing Data-Intensive Applications](https://dataintensive.net/) | Martin Kleppmann, 2017 | paid | Chapters 3 and 7 — storage and transactions. Not about PostgreSQL, but about how to think about data |
| [Database Internals](https://www.databass.dev/) | Alex Petrov, 2019 | paid | Optional: B-tree, WAL, MVCC at textbook level |

> Do not use books about a specific old PostgreSQL version (for example, "Up and Running", 3rd ed. 2017)
> as your primary source: migration syntax and identity columns have changed.

## 4. Courses and videos

| Resource | Format | Why |
|---|---|---|
| [CMU 15-445/645: Database Systems](https://15445.courses.cs.cmu.edu/) | lectures + assignments, free | How a DBMS works: pages, buffer pool, indexes, query execution, concurrency. Not PostgreSQL-specific, but covers the "why" |
| [PG Casts](https://www.pgcasts.com/) | short screencasts | Individual PostgreSQL techniques; some materials are free |
| [Postgres.fm](https://postgres.fm/) | podcast | News and practice from PostgreSQL practitioners; trains listening comprehension in English |
| [Postgres Weekly](https://postgresweekly.com/) | newsletter | Once a week: articles, releases, talks. Not a textbook, but keeps you current |

## 5. Articles and blogs

| Resource | Why |
|---|---|
| [Brandur: Implementing Stripe-like Idempotency Keys in Postgres](https://brandur.org/idempotency-keys) | The reference article on idempotency keys: schema, atomic phases, state machine. Read alongside block 4 |
| [Brandur: Transactionally Staged Job Drains in Postgres](https://brandur.org/job-drain) | A job queue in Postgres, `SKIP LOCKED`, relation to the outbox |
| [Brandur: ACID](https://brandur.org/acid) | A short and precise explanation of ACID in practice |
| [microservices.io: Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox.html) | The canonical description of the pattern and its variants |
| [Stripe API: Idempotent requests](https://stripe.com/docs/api/idempotent_requests) | What the `Idempotency-Key` contract looks like in a real API |
| [AWS Builders' Library: Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/) | Why retries are inevitable and how they relate to idempotency |
| [pganalyze Blog](https://pganalyze.com/blog) | Plans, indexes, autovacuum, operations |
| [Crunchy Data Blog](https://www.crunchydata.com/blog) | Practical articles on PostgreSQL and Kubernetes |
| [EDB Blog](https://www.enterprisedb.com/blog) | Vendor materials; useful analyses of the planner and migrations |
| [tapoueh.org](https://tapoueh.org/) | Dimitri Fontaine's blog: SQL, extensions, pgloader |

## 6. Go ecosystem

| Resource | Why |
|---|---|
| [jackc/pgx](https://github.com/jackc/pgx) | The main driver: README, examples, changelog |
| [pgx/v5 API](https://pkg.go.dev/github.com/jackc/pgx/v5) | `Conn`, `Tx`, `Rows`, `Batch`, `CopyFrom` |
| [pgxpool API](https://pkg.go.dev/github.com/jackc/pgx/v5/pgxpool) | `Config`, `Pool`, `Stat` |
| [pgconn API](https://pkg.go.dev/github.com/jackc/pgx/v5/pgconn) | `PgError`, SQLSTATE codes |
| [pgx Wiki](https://github.com/jackc/pgx/wiki) | Recipes: types, `NULL`, batch, COPY |
| [sqlc](https://docs.sqlc.dev/) | Generating type-safe Go from SQL |
| [goose](https://github.com/pressly/goose) | Migrations; a simple CLI and Go API |
| [golang-migrate](https://github.com/golang-migrate/migrate) | Migrations; popular in Kubernetes/CI |
| [Atlas](https://atlasgo.io/docs) | Declarative and versioned migrations, schema linter |
| [squirrel](https://github.com/Masterminds/squirrel) | Query builder with `$1` placeholders |
| [bob](https://github.com/stephenafamo/bob) | Type-safe query builder |
| [testcontainers-go](https://github.com/testcontainers/testcontainers-go) | Real PostgreSQL in tests |
| [PgBouncer: Configuration](https://www.pgbouncer.org/config.html) | `pool_mode`, `default_pool_size`, `max_prepared_statements` |
| [PgBouncer: Features](https://www.pgbouncer.org/features.html) | Limitations of transaction pooling |

## 7. Tools

| Tool | Why |
|---|---|
| [pgAdmin](https://www.pgadmin.org/) | GUI for schemas, plans, and monitoring |
| [DBeaver](https://dbeaver.io/) | Universal GUI, convenient for multiple DBMSs |
| [pgBadger](https://github.com/darold/pgbadger) | PostgreSQL log analysis, slow query reports |
| [explain.dalibo.com](https://explain.dalibo.com/) | Visualization of an `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` plan |
| [usql](https://github.com/xo/usql) | Universal CLI for different DBMSs |

Built-in tools that matter more than any GUI:

```sql
-- Heavy queries (requires pg_stat_statements)
SELECT query, calls, mean_exec_time, total_exec_time, rows
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;

-- Who blocks whom
SELECT pid, wait_event_type, wait_event, state, query
FROM pg_stat_activity
WHERE state <> 'idle';

-- Table and index sizes
SELECT relname, pg_size_pretty(pg_total_relation_size(oid)) AS total
FROM pg_class
WHERE relkind IN ('r', 'i')
ORDER BY pg_total_relation_size(oid) DESC
LIMIT 20;
```

## 8. Communities

| Resource | Why |
|---|---|
| [pgsql-general](https://www.postgresql.org/list/) | Official mailing lists; search the archives by error |
| [PostgreSQL IRC](https://www.postgresql.org/community/irc/) | Quick real-time questions |
| [PostgreSQL Wiki](https://wiki.postgresql.org/wiki/Main_Page) | Recipes, known issues, version plans |
| [Stack Overflow: postgresql](https://stackoverflow.com/questions/tagged/postgresql) | Specific errors; check the answer date and version |
| [r/PostgreSQL](https://www.reddit.com/r/PostgreSQL/) | Discussions and links; quality is inconsistent |

## 9. What to read for each block

| Block | Required | Additional |
|---|---|---|
| 1. SQL | `tutorial-sql`, `queries`, `queries-with`, `functions-window` | PGExercises, SQLBolt |
| 2. DDL | `datatype`, `ddl-constraints`, `ddl-identity-columns` | The Art of PostgreSQL, chapters on types |
| 3. Transactions | `transaction-iso`, `explicit-locking`, `mvcc` | PostgreSQL 14 Internals, chapters on MVCC and locks |
| 4. Idempotency | `sql-insert` (`ON CONFLICT`), brandur.org | microservices.io, Stripe docs |
| 5. Performance | `using-explain`, `indexes*`, `routine-vacuuming` | Use The Index Luke, pganalyze blog |
| 6. Go | pgx/v5 docs, sqlc docs, goose docs | PgBouncer docs, testcontainers-go |
