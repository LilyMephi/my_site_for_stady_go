# PostgreSQL for Go Backend: Learning Materials

**Date:** 09.12.2026
**Purpose:** a standalone course outline on PostgreSQL for projects 01 (TaskFlow) and 04 (Ledger):
from SQL and schema design to transactions, idempotency, performance, and Go integration.
**PostgreSQL version:** the materials are verified against **PostgreSQL 19.0** documentation (the current stable
release, 19.11.2026). Versions 15–19 are supported; the course and `compose.yaml` use **18+** because the
core APIs (identity columns, `gen_random_uuid()`, `ON CONFLICT`, `SKIP LOCKED`, JSONB, GIN)
are the same in them. Version differences are noted in the text.

## Why this is separate from `03-postgresql.md`

[`../03-postgresql.md`](../03-postgresql.md) is a short evidence base: 5 questions and facts with links.
This folder is **learning material**: explanations, SQL examples, Go code, exercises, checklists, and
a cheat sheet. The files do not duplicate the research note but expand it into practice.

## Folder contents

| File | Block | What's inside |
|---|---|---|
| [01-sql-basics.md](01-sql-basics.md) | 1. SQL | CRUD, NULL, pagination, `RETURNING`, JOIN, CTE, aggregates, window functions |
| [02-schema-design.md](02-schema-design.md) | 2. DDL | types, constraints, indexes for constraints, migrations, alignment with chapter 04 schema |
| [03-transactions-concurrency.md](03-transactions-concurrency.md) | 3. Transactions | ACID, isolation, `FOR UPDATE`, `SKIP LOCKED`, deadlocks |
| [04-idempotency-outbox.md](04-idempotency-outbox.md) | 4. Idempotency | keys, `ON CONFLICT`, outbox, cleanup |
| [05-performance-mvcc.md](05-performance-mvcc.md) | 5. Performance | B-tree/GIN, `EXPLAIN`, MVCC, VACUUM, pool |
| [06-go-ecosystem.md](06-go-ecosystem.md) | 6. Go | pgx/v5, pgxpool, sqlc, goose, `PgError`, context |
| [PRACTICE.md](PRACTICE.md) | All | end-to-end "mini-ledger" project, 30+ exercises and acceptance criteria |
| [CHEATSHEET.md](CHEATSHEET.md) | All | psql, types, plans, error codes, tool commands |
| [RESOURCES.md](RESOURCES.md) | All | verified courses, books, blogs, communities |
| [compose.yaml](compose.yaml) | — | PostgreSQL 18 + `pg_stat_statements` for exercises |
| [init/](init/) | — | training schema and seed data |

## Quick start

```bash
cd reference/research/postgresql
docker compose up -d
docker compose exec db psql -U course -d course
```

If port 5432 is already in use:

```bash
POSTGRES_PORT=55432 docker compose up -d
psql "postgres://course:course@localhost:55432/course?sslmode=disable"
```

Check that everything is up and the extension is available:

```sql
SELECT version();
SELECT count(*) FROM pg_stat_statements;
SELECT * FROM users;
```

> Theoretical examples in the block files use conventional tables (`posts`, `articles`,
> `orders`, `events`) so as not to mix topics. All exercises in [`PRACTICE.md`](PRACTICE.md)
> are designed for the schema in `init/`.

Recreate the database from scratch (deletes data):

```bash
docker compose down -v && docker compose up -d
```

Connecting from Go and other clients:

```text
postgres://course:course@localhost:5432/course?sslmode=disable
```

> `sslmode=disable` is acceptable only for a local container. In projects and staging environments,
> use `sslmode=verify-full` and a certificate.

## Roadmap: 6 weeks at 4–6 hours each

| Week | Block | Practical outcome | Verification |
|---|---|---|---|
| 1 | 1. SQL | 10 queries against the training schema, keyset pagination | `PRACTICE.md`, exercises 1.1–1.10 |
| 2 | 2. DDL | goose migrations, schema with constraints | exercises 2.1–2.6, `goose up/down` |
| 3 | 3. Transactions | money transfer without lost updates, queue using `SKIP LOCKED` | exercises 3.1–3.6, two concurrent `psql` sessions |
| 4 | 4. Idempotency | `POST /transfers` with `Idempotency-Key`, outbox relay | exercises 4.1–4.6, request replay |
| 5 | 5. Performance | `EXPLAIN (ANALYZE, BUFFERS)` before/after an index, 1M rows | exercises 5.1–5.7, measurements |
| 6 | 6. Go | service with pgxpool + sqlc + goose, testcontainers tests | exercises 6.1–6.8, `go test ./...` |

Weekly rule: **try first, read second**. An exercise without an executed query does not count
as done; the checklist at the end of the file is closed only after reproducing the results.

## How to use

1. Open the block file and the "What you need to master" section — that's your map.
2. Run the SQL from the "Examples" section in `psql`, changing the data.
3. Read "Pitfalls" and explain each point out loud.
4. Do the exercises from `PRACTICE.md`.
5. Close the file checklist. If a point cannot be explained without peeking, go back to the section.

## Relation to the eight course projects

- **01 TaskFlow** — blocks 1, 2, 5, 6: CRUD, pagination, migrations, indexes, pgx.
- **02 Pulse** — block 4: outbox, idempotent consumers, Kafka.
- **04 Ledger** — blocks 3, 4: transfers, isolation, `FOR UPDATE`, idempotent debits.
- **05 Beacon** — block 5: `pg_stat_statements`, plans, pool, latency.
- **08 Sage** — block 5: GIN/JSONB and pgvector (vector index is a separate topic).

## Scope boundaries

The materials **do not cover**: replication, logical decoding, backup/PITR, OS and kernel tuning,
sharding, pgvector, PL/pgSQL in depth, cluster administration. That is the next track;
here we cover what a Go developer needs every day.

## Sources

All claims in the files are backed by links to primary sources: official PostgreSQL documentation,
pgx/sqlc/goose/golang-migrate/atlas documentation, and PgBouncer. The full list is in
[RESOURCES.md](RESOURCES.md). If a link and the text disagree, the documentation takes precedence;
verification date — 09.12.2026.
