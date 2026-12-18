# Schema Design: Types, Constraints, Indexes, Migrations

**Date:** 09.12.2026
**Block:** 2 — DDL
**Course projects:** 01 TaskFlow (schema, migrations), 04 Ledger (money, versioning)
**Goal:** learn to choose types and constraints so that correctness is enforced by the database rather than Go code. After this block you should be able to design a table with audit columns, explain the difference between `timestamptz`/`timestamp` and `numeric`/`float`, and run a migration without locking production.

Version: PostgreSQL 19 — the current stable branch (release 19.0, documentation updated 19.11.2026) [1]. The course runs on 18+, so the APIs used in the examples were verified separately: `uuidv7()` is available in 18 as well [29], and the rule "generated columns are virtual by default" is the same in 18 [30].

## What you need to master (topic map)

- **Types**: `uuid`, `timestamptz` vs `timestamp`, `numeric` vs `float`, `jsonb` vs `json`, arrays, `enum` vs `CHECK` vs lookup table, generated columns, identity vs serial, `text` vs `varchar(n)`.
- **Constraints**: `PRIMARY KEY`, `FOREIGN KEY` + `ON DELETE`, `DEFERRABLE`, `NOT NULL`, `UNIQUE` (and NULL within uniqueness), `CHECK`, `EXCLUDE`; constraint naming.
- **Indexes from constraints**: PK/UNIQUE create a B-tree; FK does **not** create an index.
- **Patterns**: normalization vs denormalization, soft delete + partial unique index, audit columns, optimistic version.
- **Migrations**: forward-only, expand/contract, DDL transactionality, `CREATE INDEX CONCURRENTLY`, `ALTER TABLE` locks, tools goose / golang-migrate / atlas.
- **Go layer**: scanning `uuid`/`timestamptz`/`numeric`/`jsonb`/arrays in pgx/v5, embedding migrations.

## Theory

### 1. `uuid`: generation and storage

Rule: `uuid` is a 128-bit identifier per RFC 9562; PostgreSQL 19 has built-in generators `uuidv4()`/`gen_random_uuid()` (random) and `uuidv7()` (time-ordered) [2][3].

```sql
SELECT gen_random_uuid();   -- v4
SELECT uuidv7();            -- v7, time + randomness
```

What's important to know about history and the ecosystem:

- `gen_random_uuid()` is now a **core** function; the same-named function in `pgcrypto` is marked as "Obsolete, this function internally calls the core function of the same name" [4]. That is, the `pgcrypto` extension is no longer needed for UUIDs.
- The `uuid-ossp` module still provides "additional functions that implement other standard algorithms" [3] — you need it only if for some reason you want v1/v3/v5 generation in the database.
- `uuidv7()` appeared as a standard function; `uuid_extract_timestamp()` can extract the time from v1/v7 [3].

Rule for choosing where to generate:

| Where we generate | Pros | Cons |
|---|---|---|
| In the database (`DEFAULT uuidv7()`) | single source of truth, id is available in `RETURNING` | id is unknown before `INSERT` |
| In the application | id is known in advance (idempotency, retries, batching) | requires discipline: format and version on the client |

Practical consequence for v7: values grow monotonically over time, so inserts go to the right edge of the B-tree rather than into random pages as with v4. This is an impact on index locality, not a documented PostgreSQL guarantee.

### 2. `timestamptz` vs `timestamp`

Rule: for points in time in an application, **always** use `timestamptz`.

What the documentation says:

- `timestamp with time zone` and `timestamp without time zone` both occupy 8 bytes [5];
- for `timestamptz`, input with a zone is converted to UTC; if no zone is specified, the session's `TimeZone` is used; "the value is stored internally as UTC. The originally stated or assumed time zone is not retained and cannot be retrieved later" [5];
- on output, the value is converted from UTC to the session's current `TimeZone` [5];
- for `timestamp without time zone`, any offset specified on input is **silently ignored** [5].

Hence two practical rules:

1. Store UTC (`timestamptz`), and apply the time zone at the boundary: in the API/UI. "The time zone in which the user entered the time" is a separate column (for example `timezone text`), if you really need it, because `timestamptz` does not remember it [5].
2. Do not rely on the server's `TimeZone`: it affects textual output, not the stored value [5]. In the application, fix the zone explicitly (`SET TIME ZONE 'UTC'` on the session or conversion in Go).

In pgx: `time.Time` maps to `date`/`timestamp`/`timestamptz` [22]; for nullable columns use `pgtype.Timestamptz{Time, Valid}` [22]. A separate trap: `pgtype.Timestamp` (without zone) is documented as "Time zone will be ignored when encoding to PostgreSQL" [22] — so mixing up the types is easy and silent.

### 3. `numeric` vs `float` (and why not `money`)

Rule: money and any exact decimal quantities — `numeric`.

- `numeric` stores an exact value with the specified precision/scale; "especially recommended for storing monetary amounts and other quantities where exactness is required" [6];
- `real`/`double precision` are inexact IEEE 754: "If you require exact storage and calculations (such as for monetary amounts), use the numeric type instead" [6];
- calculations on `numeric` are noticeably slower than on integers and floats — a deliberate trade of speed for exactness [6];
- `numeric(12,2)` rounds extra fractional digits and fails if the integer part does not fit into `precision - scale` [6]; the maximum explicit precision is 1000, scale is from -1000 to 1000 [6].

About `money`: the type exists, but its fractional precision is determined by `lc_monetary`, and output is locale-dependent, which makes dumps portable only between databases with the same locale; the documentation calls `float8 -> money` conversion not recommended [7]. **Important:** `money` is not declared deprecated in the documentation — the claim "money is officially deprecated" could not be verified (**not verified**). The correct formulation: `money` is not recommended for portable applications; the official recommendation is `numeric` [6][7].

An alternative for money: integer cents (`bigint`). Then `numeric` is not needed at all, arithmetic is exact and fast, and formatting is a presentation concern.

### 4. `jsonb` vs `json`

Rule: use `jsonb` by default; use `json` only if you need the exact original text.

Difference per documentation: `json` stores an exact copy of the input and reparses it on every access; `jsonb` stores a parsed binary format, is slower on input, faster on processing, and **supports indexes**; `jsonb` does not preserve whitespace or key order and drops duplicate keys (the last one wins) [8].

Indexing: a GIN index on `jsonb` supports key existence operators (`?`, `?|`, `?&`), containment (`@>`), and jsonpath (`@?`, `@@`); the alternative `jsonb_path_ops` opclass is smaller and faster for `@>`, but does not support key existence operators [8].

```sql
CREATE INDEX articles_meta_gin ON articles USING GIN (meta);
SELECT id FROM articles WHERE meta @> '{"lang": "ru"}';
```

Discipline: "Although storing large documents is practicable, keep in mind that any update acquires a row-level lock on the whole row" — that is, updating one key rewrites the entire row; the documentation advises keeping documents of a reasonable size [8]. Rule: `jsonb` is for truly schema-less attributes, not a way to avoid designing tables.

### 5. Arrays

Rule: an array is denormalization; use it when elements do not need to be queried individually.

- declared size and number of dimensions are **not checked** — `integer[3][3]` behaves like an unrestricted array [9];
- numbering starts at 1; out-of-bounds access returns `NULL`, not an error [9];
- searching elements: `= ANY(arr)`, overlap `&&` (indexed by GIN) [9];
- a direct documentation recommendation: "Arrays are not sets; searching for specific array elements can be a sign of database misdesign" — a separate table is better [9].

Practice: `text[]` for tags/labels that are fetched "as a whole" is fine. If you need "all articles with tag X" and tag statistics, you need a `tags` table + `article_tags`.

### 6. `enum` vs `CHECK` vs lookup table

| Approach | When to use | Limitations |
|---|---|---|
| `enum` | a closed, stable set (days of the week, gender) | values cannot be deleted and order cannot be changed, only added/renamed [10] |
| `CHECK (col IN (...))` | the set changes by migration but stays "in code" | change = `ALTER TABLE ... DROP/ADD CONSTRAINT` |
| lookup table | data set needs metadata, translations, sorting, FK | +1 join |

Facts about `enum`: a value occupies 4 bytes, comparison order is declaration order, labels are case-sensitive, label length is limited by `NAMEDATALEN` (usually 63 bytes) [10]; you can add a value with `ALTER TYPE ... ADD VALUE`, but you cannot delete an existing one [10].

Course rule: statuses (`draft/published/archived`) — `text` + `CHECK` (easy to change) or `enum` (stricter typing). Reference tables with attributes (`categories`) — a separate table with FK.

### 7. Identity vs serial

Rule: for new tables use `GENERATED ... AS IDENTITY`, not `serial`.

- `serial` is not a type but a "notational convenience": it creates a sequence + `DEFAULT nextval(...)` + `NOT NULL` [6];
- an identity column uses an implicit sequence and is automatically `NOT NULL`, but **does not guarantee uniqueness** — uniqueness is enforced by `PRIMARY KEY`/`UNIQUE` [12];
- `GENERATED ALWAYS` forbids inserting your own value without `OVERRIDING SYSTEM VALUE`; `BY DEFAULT` allows it [12];
- both serial and identity can have "gaps": a sequence value is considered used even if the transaction rolls back [6].

On overflow: `serial` is `integer` (up to 2,147,483,647); if more identifiers are expected over the table's lifetime, use `bigserial`/`bigint` [6]. In practice `bigint` is cheaper than an incident.

### 8. Generated columns

Rule: a computed value that must always be consistent should be a generated column; a value depending on time/randomness should not.

- in PostgreSQL 19 a generated column is **virtual by default** (`VIRTUAL`); to store the value on disk, specify `STORED` [13];
- the generation expression can use only immutable functions, cannot contain subqueries, reference other generated columns, or reference system columns other than `tableoid` [13];
- you cannot write to a generated column directly, but you can specify `DEFAULT` [13].

```sql
CREATE TABLE order_items (
    id       bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    qty      integer NOT NULL CHECK (qty > 0),
    price    numeric(12,2) NOT NULL,
    total    numeric(14,2) GENERATED ALWAYS AS (qty * price) STORED
);
```

### 9. Constraints

**`PRIMARY KEY`** — uniqueness + `NOT NULL`; automatically creates a unique B-tree index; a table can have only one PK [14].

**`UNIQUE`** — also creates a unique B-tree index [14]. Key nuance: by default two `NULL`s are **not considered equal**, so a unique column can contain many `NULL`s; the behavior changes with `UNIQUE NULLS NOT DISTINCT` [14].

```sql
-- allows multiple NULLs, but not multiple identical emails
ALTER TABLE users ADD CONSTRAINT users_email_key UNIQUE (email);

-- forbids more than one NULL in col
CREATE TABLE t (col integer UNIQUE NULLS NOT DISTINCT);
```

**`FOREIGN KEY`** — values must exist in the referenced table; you can reference a PK, `UNIQUE`, or columns of a non-partial unique index [14]. Delete actions:

| Action | Behavior |
|---|---|
| `NO ACTION` (default) | deletion is allowed, but the constraint is checked (can be deferred if deferrable) |
| `RESTRICT` | deletion is forbidden immediately; cannot be deferred |
| `CASCADE` | delete referencing rows |
| `SET NULL` / `SET DEFAULT` | null out/set default in referencing rows |

`RESTRICT` is stricter than `NO ACTION`: the latter allows "fixing" references inside a transaction if the constraint is declared `DEFERRABLE` [14]. `SET NULL`/`SET DEFAULT` do not exempt you from other constraints — the operation fails if the result violates them [14].

The most important practical fact: **an FK does not create an index on the referencing columns** — "the declaration of a foreign key constraint does not automatically create an index on the referencing columns", and the documentation advises indexing them manually because `DELETE`/`UPDATE` on the parent requires scanning the child table [14].

**`DEFERRABLE`.** By default a constraint is `IMMEDIATE` (checked at the end of the statement). `DEFERRABLE INITIALLY DEFERRED` is checked at commit; it can be toggled via `SET CONSTRAINTS` [18]. Only `UNIQUE`, `PRIMARY KEY`, `REFERENCES`, `EXCLUDE` can be deferred; `NOT NULL` and `CHECK` are always checked immediately [18].

```sql
ALTER TABLE articles
  ADD CONSTRAINT articles_author_fk FOREIGN KEY (author_id) REFERENCES users (id)
  DEFERRABLE INITIALLY IMMEDIATE;
```

**`CHECK`.** Satisfied if the expression yields `true` **or** `NULL`; therefore `CHECK (price > 0)` does not forbid `NULL` — `NOT NULL` is needed for that [14]. `CHECK` cannot reference other rows/tables; for cross-row rules use `UNIQUE`/`EXCLUDE`/`FOREIGN KEY` [14]. A `CHECK` referencing a user-defined function breaks the assumption that the expression is immutable when the function changes [14].

**`EXCLUDE`** — a generalization of uniqueness: "no two rows must overlap according to a given operator", for example forbidding overlapping rental intervals; it automatically creates an index of the specified method [14]. For the course it is enough to know that such a tool exists.

**Naming.** Rule: always specify names (`CONSTRAINT <table>_<cols>_<kind>`). Reasons: the name appears in errors, `ALTER TABLE ... DROP CONSTRAINT` references it, and the server reports it in a separate field in the error protocol — an application can distinguish a specific constraint violation without parsing localized text [21][24]. In `pgconn.PgError` there are fields `Code` and `ConstraintName` for this [24], and class 23 codes are `23505` (unique_violation), `23503` (foreign_key_violation), `23514` (check_violation) [21].

### 10. Indexes that appear "on their own" and ones that are missing

- PK and UNIQUE → unique B-tree [14];
- EXCLUDE → index of the specified method [14];
- FK → **nothing** on the child side [14];
- partial unique index → uniqueness only for a subset of rows [15].

Rule: after designing the schema, list all FKs and verify that each has an index covering the join columns in the right order.

### 11. Schema patterns

**Normalization vs denormalization.** Normalize by default: one entity — one table, relationships via FK. Denormalize deliberately when there is a measured read problem (counters, materialized aggregates) — and then think through who updates the copy and when.

**Soft delete.** Instead of `DELETE` — `deleted_at timestamptz`. Then:

- all queries must filter with `WHERE deleted_at IS NULL` (better yet, via a view);
- uniqueness must apply only to live rows, otherwise a deleted record blocks re-creation. The solution is a **partial unique index** [15]:

```sql
CREATE UNIQUE INDEX articles_slug_active_key
    ON articles (slug)
    WHERE deleted_at IS NULL;
```

This is exactly the technique the documentation describes as "unique index over a subset of a table" [15].

**Audit columns.** `created_at`/`updated_at` with `DEFAULT now()`. `now()` is the transaction start time [5], so all rows of one transaction get the same timestamp: this is convenient for consistency, but it is not the "time the row was last modified" in the sense of the physical moment. Update `updated_at` in the application or with a trigger; PostgreSQL has no automatic "on update".

**Optimistic locking.** Column `version integer NOT NULL DEFAULT 1`; update via comparison:

```sql
UPDATE articles
SET title = $1, version = version + 1, updated_at = now()
WHERE id = $2 AND version = $3
RETURNING version;
```

Zero rows in `RETURNING` = version conflict (in Go this is `pgx.ErrNoRows`) [22]. This is cheaper than `SELECT ... FOR UPDATE` and does not hold a lock while you "think".

### 12. Migrations

**Forward-only.** Rule: migrations go forward only; down migrations are not executed in production (they are useful locally and in tests). The reason is practical: rolling back a schema almost always loses data, and you cannot "roll back" DDL that has already been applied to data.

**DDL transactionality.** goose runs each migration inside a transaction by default [25]. Therefore anything PostgreSQL forbids in a transaction block breaks a normal migration: `CREATE INDEX CONCURRENTLY` "cannot be performed within a transaction block" [17]. For such files goose has `-- +goose NO TRANSACTION` [25].

**Expand / contract** (a pattern, not a PostgreSQL feature). A safe sequence for "rename/replace a column":

1. *expand*: add a new nullable column. `ADD COLUMN` with a non-volatile `DEFAULT` does not rewrite the table [16].
2. Dual write: the application writes to both the old and the new column.
3. Backfill in batches (outside the schema migration).
4. *contract*: switch reads to the new column, then drop the old one (remember: `DROP COLUMN` does not free space immediately [16]).

**`ALTER TABLE` locks.** By default `ALTER TABLE` acquires `ACCESS EXCLUSIVE` — "An ACCESS EXCLUSIVE lock is acquired unless explicitly noted" [16]; this mode conflicts with everything, including `SELECT` [19]. What mitigates the situation:

- `ADD COLUMN` with a non-volatile default — no rewrite; a volatile default, `STORED` generated, identity — rewrites the whole table [16];
- `ADD CONSTRAINT ... NOT VALID` does not scan the table, then `VALIDATE CONSTRAINT` acquires only `SHARE UPDATE EXCLUSIVE` and does not block writes [16];
- `CREATE INDEX` (without `CONCURRENTLY`) acquires `SHARE`, blocking writes but not reads; `CONCURRENTLY` does not block writes, but does two scans, waits for transactions to finish, and on failure leaves an **INVALID** index [17][19];
- `SET lock_timeout` limits lock waiting: "Abort any statement that waits longer than the specified amount of time while attempting to acquire a lock" [20]. Practice: set `lock_timeout` in the migration session (for example `'3s'`) so you do not build up a queue behind a lock.

Safe migration template:

```sql
SET lock_timeout = '3s';
SET statement_timeout = '30s';

ALTER TABLE articles ADD COLUMN IF NOT EXISTS summary text;
ALTER TABLE articles ADD CONSTRAINT articles_summary_len
    CHECK (char_length(summary) <= 500) NOT VALID;
```

**Tools.**

*goose* [25]:

```bash
go install github.com/pressly/goose/v3/cmd/goose@latest
goose -dir migrations postgres "$DATABASE_URL" status
goose -dir migrations postgres "$DATABASE_URL" up
goose -dir migrations create add_articles sql
```

A migration file uses `-- +goose Up` / `-- +goose Down` annotations; Down is optional, Up is required and must come first [25]. Embedding into a binary:

```go
//go:embed migrations/*.sql
var migrationsFS embed.FS

func Migrate(db *sql.DB) error {
	goose.SetBaseFS(migrationsFS)
	if err := goose.SetDialect("postgres"); err != nil {
		return err
	}
	return goose.Up(db, "migrations")
}
```

`Up(db, "migrations")` — with the directory, because embed preserves the directory structure [25]. For commands outside a transaction — `-- +goose NO TRANSACTION` at the start of the file [25]. In CI, goose recommends running `fix` to convert timestamp versions into sequential ones [25].

*golang-migrate* [26]:

```bash
migrate -source file://migrations -database "$DATABASE_URL" up
migrate -source file://migrations -database "$DATABASE_URL" down 1
```

Files come in pairs: `<version>_<name>.up.sql` and `<version>_<name>.down.sql` [26]. From Go: `migrate.New(...)`, then `m.Up()` or `m.Steps(2)` [26].

*atlas* [27][28]:

```bash
curl -sSf https://atlasgo.sh | sh
atlas migrate diff add_articles \
  --to file://schema.sql \
  --dev-url "docker://postgres/17/dev?search_path=public"
atlas migrate apply --env local
```

Atlas offers two workflows: declarative (diffing the current database state against the desired one) and versioned (the migrations directory as source of truth) [27]. In versioned mode, `migrate diff` generates SQL from `schema.sql`, and `atlas.sum` protects the directory from modification of already applied files [28]. Migration checks (including destructive changes and locks) are embedded in CI [27].

## Alignment with the canonical schema of chapter 04

The mini-ledger in [`init/01-schema.sql`](init/01-schema.sql) is a simplified model for SQL practice,
not a copy of the `projects/04-ledger/PROJECT.md` schema. Below is the correspondence field by field:
queries can be transferred in both directions without guesswork.

| Chapter 04 | Mini-ledger | Transfer rule |
|---|---|---|
| `accounts.id` | `accounts.id` | surrogate key; in 04 `bigserial`, here identity |
| `accounts.owner_id` | `accounts.user_id` | chapter 04 client → mini-ledger user |
| `accounts.kind` | — | only user accounts in the mini-ledger; `external`/`suspense` are not modeled |
| `accounts.account_type` | — | chart of accounts is outside the mini-ledger scope |
| `accounts.currency char(3)` | `accounts.currency text` + `CHECK (~ '^[A-Z]{3}$')` | the same value |
| `accounts.balance_minor bigint` | `accounts.balance numeric(20,2)` | multiply or divide by 100 (exponent 2); in 04 minor units, here exact decimal |
| `accounts.version` | `accounts.version` | optimistic locking, same semantics |
| `accounts.status` | — | account closure — exercise 2.1 |
| — | `accounts.created_at` | additional mini-ledger column |
| `transfers.id` | `transfers.id` | uuid |
| `transfers.created_at` | `transfers.created_at` | same |
| `transfers.client_id` | `accounts.user_id` via `from_account_id` | client is derived |
| `transfers.provider_ref`, `response` | — | provider integration is outside the mini-ledger |
| `transfers.status`: `pending/posted/settled/failed/reversed` | `pending/completed/failed` | `posted` and `settled` are collapsed into `completed`; `reversed` is not modeled |
| `ledger_transactions.id`, `kind`, `ref_tx_id`, `status` | — | one transfer = one ledger transaction, its role is played by `transfers`; fee/fx/refund/chargeback/reversal are not modeled |
| `entries.tx_id` | `ledger_entries.transfer_id` | FK directly to `transfers`, without an intermediate table |
| `entries.account_id` | `ledger_entries.account_id` | same |
| `entries.id` | `ledger_entries.id` | surrogate key |
| `entries.amount_minor bigint` | `ledger_entries.amount numeric(20,2)` | ×100; sign is preserved |
| `entries.currency` | `accounts.currency` | currency is derived from the account; one currency per account |
| `entries.created_at` | `ledger_entries.created_at` | same |
| `idempotency_keys (client_id, key)` | `idempotency_keys.key` + `user_id` | in 04 a composite key, here a global key plus `user_id` in queries; an alternative is `UNIQUE (user_id, key)` |
| `idempotency_keys.response_code/body` | the same + `response_headers`, `updated_at` | headers and `updated_at` are a mini-ledger extension |
| `idempotency_keys.expires_at` | `expires_at` | TTL only on keys; `transfers` is not cleaned up |
| `transfers.idempotency_key` | `transfers.idempotency_key UNIQUE` | mini-ledger simplification: an alternative to a separate table; TTL does not apply to the journal, the canonical form is `idempotency_keys` |
| `outbox` | `outbox` | the same `aggregate_type`, `aggregate_id`, `event_type`, `payload`, `published_at` |
| `audit_log`, ClickHouse | — | audit and analytics are outside the mini-ledger |

**Invariants.**

- The sum of entries for a transfer is zero — in both models.
- `accounts.balance = sum(entries)` — in chapter 04 with an opening entry; in the mini-ledger `balance` includes
  the opening balance, so `balance - opening = SUM(ledger_entries.amount)`. Exercise 1.6 specifically
  shows why an opening entry is needed rather than a "magical" number in the column.
- In chapter 04, one currency per ledger transaction; in the mini-ledger, one currency per account.

**What is canonical.** For money, states, and audit, chapter 04 is canonical: `bigint` minor units, a separate
`idempotency_keys`, `ledger_transactions` referencing the original operation. The mini-ledger remains
a testing ground for SQL: `numeric`, simple transfers, a single layer of entries. When transferring a query, first
apply the rules from the table, then verify the invariant on the data.

## SQL examples

```sql
-- users: UUID PK, audit columns, optimistic version
CREATE TABLE users (
    id         uuid PRIMARY KEY DEFAULT uuidv7(),
    email      text        NOT NULL,
    name       text        NOT NULL CHECK (char_length(btrim(name)) > 0),
    version    integer     NOT NULL DEFAULT 1,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    deleted_at timestamptz,
    CONSTRAINT users_email_key UNIQUE (email)
);

-- articles: FK with RESTRICT, numeric for money, jsonb, array, partial unique index
CREATE TABLE articles (
    id         uuid PRIMARY KEY DEFAULT uuidv7(),
    author_id  uuid        NOT NULL,
    slug       text        NOT NULL,
    title      text        NOT NULL,
    price      numeric(12,2) NOT NULL,
    status     text        NOT NULL DEFAULT 'draft',
    tags       text[]      NOT NULL DEFAULT '{}',
    meta       jsonb       NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    deleted_at timestamptz,
    CONSTRAINT articles_author_fk FOREIGN KEY (author_id)
        REFERENCES users (id) ON DELETE RESTRICT,
    CONSTRAINT articles_price_nonneg CHECK (price >= 0),
    CONSTRAINT articles_status_valid CHECK (status IN ('draft','published','archived'))
);

-- FK without an index on the child side — add it by hand
CREATE INDEX articles_author_idx ON articles (author_id);

-- slug uniqueness only among live rows (soft delete)
CREATE UNIQUE INDEX articles_slug_active_key ON articles (slug) WHERE deleted_at IS NULL;

-- GIN on jsonb and on the tags array
CREATE INDEX articles_meta_gin ON articles USING GIN (meta);
CREATE INDEX articles_tags_gin ON articles USING GIN (tags);

-- uniqueness with NULL policy
CREATE TABLE invites (
    id    bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email text,
    CONSTRAINT invites_email_key UNIQUE NULLS NOT DISTINCT (email)
);
```

Constraint checks:

```sql
-- fails: 23514 (check_violation)
INSERT INTO articles (author_id, slug, title, price)
VALUES ((SELECT id FROM users LIMIT 1), 'a', 'A', -1);

-- fails: 23503 (foreign_key_violation)
INSERT INTO articles (author_id, slug, title, price)
VALUES (gen_random_uuid(), 'b', 'B', 10);

-- fails: 23505 (unique_violation) on articles_slug_active_key
INSERT INTO articles (author_id, slug, title, price)
VALUES ((SELECT id FROM users LIMIT 1), 'a', 'A2', 10);
```

## Go example (pgx/v5)

Type mappings verified against `pgtype` [22]: `uuid` → `pgtype.UUID{Bytes [16]byte, Valid bool}`, `timestamptz` → `time.Time`/`pgtype.Timestamptz`, `numeric` → `pgtype.Numeric{Int *big.Int, Exp int32, Valid bool}`, arrays are scanned into a Go slice [23], `json`/`jsonb` into a struct via `encoding/json` tags (the `Json` example in the pgtype documentation) [22].

```go
package repo

import (
	"context"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgtype"
)

type Article struct {
	ID        pgtype.UUID    `db:"id"`
	AuthorID  pgtype.UUID    `db:"author_id"`
	Slug      string         `db:"slug"`
	Title     string         `db:"title"`
	Price     pgtype.Numeric `db:"price"`
	Status    string         `db:"status"`
	Tags      []string       `db:"tags"`
	Meta      Meta           `db:"meta"`
	CreatedAt time.Time      `db:"created_at"`
	UpdatedAt time.Time      `db:"updated_at"`
}

// Meta is a regular Go struct: pgx scans jsonb into it via encoding/json.
type Meta struct {
	Lang     string   `json:"lang"`
	Keywords []string `json:"keywords"`
}

const articleColumns = `
	id, author_id, slug, title, price, status, tags, meta, created_at, updated_at`

func GetArticle(ctx context.Context, conn *pgx.Conn, id pgtype.UUID) (Article, error) {
	var a Article
	err := conn.QueryRow(ctx, `
		SELECT `+articleColumns+`
		FROM articles
		WHERE id = $1 AND deleted_at IS NULL`, id,
	).Scan(&a.ID, &a.AuthorID, &a.Slug, &a.Title, &a.Price, &a.Status,
		&a.Tags, &a.Meta, &a.CreatedAt, &a.UpdatedAt)
	return a, err
}

// Publish — optimistic locking: 0 rows => pgx.ErrNoRows.
func Publish(ctx context.Context, conn *pgx.Conn, id pgtype.UUID, version int32) (int32, error) {
	var next int32
	err := conn.QueryRow(ctx, `
		UPDATE articles
		SET status = 'published', version = version + 1, updated_at = now()
		WHERE id = $1 AND version = $2 AND deleted_at IS NULL
		RETURNING version`, id, version,
	).Scan(&next)
	return next, err
}
```

Nuances:

- a UUID from the domain is converted to `pgtype.UUID` via `copy(u.Bytes[:], raw[:])` — the `Bytes` field has fixed length `[16]byte` [22];
- `pgtype.Numeric` is not `float64`: to avoid losing precision, format it on output (the type has `MarshalJSON`) [22] rather than converting to `float64`;
- `[]string` for `text[]` is standard array scanning [23]; for `NULL` arrays use `pgtype.Array[string]` with `Valid` [22];
- `jsonb` into a struct works for reading; for writing, pass the struct as a parameter — the JSON codec is in pgtype [22].

Migrations in `main` (goose, embed — per goose documentation [25]; imports omitted):

```go
//go:embed migrations/*.sql
var migrationsFS embed.FS

func runMigrations(db *sql.DB) error {
	goose.SetBaseFS(migrationsFS)
	if err := goose.SetDialect("postgres"); err != nil {
		return err
	}
	return goose.Up(db, "migrations")
}
```

## Pitfalls

1. **`timestamp` instead of `timestamptz`.** Input with an offset silently loses the zone [5], and `pgtype.Timestamp` ignores the zone when encoding [22]. Symptom: "in prod the time is shifted by 3 hours".
2. **`float` for money.** The documentation explicitly advises against it; use `numeric` or integer cents [6].
3. **`money`.** Locale-dependent output and `lc_monetary` break dump portability [7]. There is no official "deprecated" status — do not claim it (**not verified**).
4. **`jsonb` instead of a schema.** Any update of one key locks the whole row [8]; plus FKs and `CHECK` on nested fields are impossible.
5. **`varchar(n)` "just in case".** The limit raises an error when exceeded [11], and there is no performance benefit: "There is no performance difference among these three types" [11]. Use `text` + `CHECK` if you need a semantic limit.
6. **No index on an FK.** `ON DELETE CASCADE`/`RESTRICT` will scan the child table [14].
7. **`serial` overflow.** `serial` is `integer` [6]; for long-lived tables use `bigint`/identity.
8. **Uniqueness and `NULL`.** By default multiple `NULL`s are allowed [14]; if that's not what you want, use `NULLS NOT DISTINCT`.
9. **Soft delete without a partial unique index.** A deleted row keeps `slug`/`email` occupied; a partial unique index solves this [15].
10. **`ALTER TABLE` without `lock_timeout`.** `ACCESS EXCLUSIVE` conflicts even with `SELECT` [19]; the migration will queue and block reads.
11. **`CREATE INDEX CONCURRENTLY` inside a transaction.** Not allowed [17]; on failure an INVALID index remains, which must be dropped and recreated [17].
12. **Time zone "in the application" vs "in the database".** `timestamptz` does not store the original zone [5]. If business logic depends on the user's local time, store the zone in a separate column.
13. **`now()` is the transaction start**, not the moment the statement executes [5]. For "event time", use `clock_timestamp()` deliberately.

## Practice (4–6 exercises)

1. **Types for the task.** Design a `payments` table: UUID PK, amount, currency, status, creation/update time, soft delete. Justify each type in one line: why `uuidv7`, why `numeric(12,2)`, why `timestamptz`, why status is `text + CHECK` rather than `enum`.
2. **Constraints and their names.** For `articles`, add: an FK to `users` with `ON DELETE RESTRICT`, a `CHECK` on `title` length, a `CHECK` on allowed statuses, a partial unique index on `slug` among live rows. All constraints with explicit names. Then trigger each violation and check `SQLSTATE` (23503/23514/23505).
3. **Soft delete.** Implement "delete an article" as `UPDATE ... SET deleted_at = now()`. Prove that after deletion you can create an article with the same `slug`, and that re-creating with the `slug` of a live article fails.
4. **Audit and version.** Add `version` and `updated_at`. Write an `UPDATE` with optimistic locking and handle the "0 rows" case in Go as a conflict (not as a 500).
5. **Safe migration.** Write a migration that adds to `articles` a `summary text` column with `CHECK (char_length(summary) <= 500)`: first `NOT VALID`, then a separate migration with `VALIDATE CONSTRAINT`. Set `lock_timeout` in the first migration. Explain why `VALIDATE` does not block writes.
6. **Tools.** Set up a migrations directory (goose or golang-migrate), embed it in the Go binary, and run `up` on a clean database in CI. In a separate migration, create an index with `CONCURRENTLY`, making sure it is marked as non-transactional.

## Self-check checklist

- [ ] I choose `timestamptz` for points in time and can explain that the zone is not stored.
- [ ] I know that `timestamp` silently ignores the offset on input, and `pgtype.Timestamp` does so when encoding.
- [ ] I use `numeric` (or integer cents) for money and do not use `float`.
- [ ] I know why `money` is not recommended, and I do not call it "officially deprecated".
- [ ] I choose `jsonb` deliberately and remember that updating a key locks the whole row.
- [ ] I know that arrays do not check size and that searching by elements is a sign of denormalization.
- [ ] I know how `enum` is worse/better than `CHECK` and a lookup table, and that enum values cannot be deleted.
- [ ] I use identity columns and `bigint` where growth is possible.
- [ ] I understand that `UNIQUE` by default allows multiple `NULL`s.
- [ ] I know that an FK does not create an index on the child side, and I add it manually.
- [ ] I can enforce uniqueness only for live rows via a partial unique index.
- [ ] I know that `DEFERRABLE` works only for UNIQUE/PK/FK/EXCLUDE.
- [ ] I can name at least three ways to reduce the impact of `ALTER TABLE` (NOT VALID, lock_timeout, CONCURRENTLY/expand-contract).
- [ ] I know that `CREATE INDEX CONCURRENTLY` cannot be run in a transaction and that on failure an INVALID index remains.
- [ ] I can scan `uuid`, `timestamptz`, `numeric`, `jsonb`, and arrays in pgx/v5 without losing precision.
- [ ] I can embed migrations into a binary and run them in CI.

## Sources

1. PostgreSQL 19.0 Documentation (title page, version and release date) — https://www.postgresql.org/docs/current/
2. PostgreSQL 19. 8.12. UUID Type (128 bits, RFC 9562, UUID versions) — https://www.postgresql.org/docs/current/datatype-uuid.html
3. PostgreSQL 19. 9.15. UUID Functions (gen_random_uuid, uuidv4, uuidv7, uuid_extract_timestamp, uuid-ossp) — https://www.postgresql.org/docs/current/functions-uuid.html
4. PostgreSQL 19. F.26. pgcrypto (gen_random_uuid marked Obsolete, calls the core function) — https://www.postgresql.org/docs/current/pgcrypto.html
5. PostgreSQL 19. 8.5. Date/Time Types (UTC storage, zone loss, timestamp without time zone, now()) — https://www.postgresql.org/docs/current/datatype-datetime.html
6. PostgreSQL 19. 8.1. Numeric Types (numeric for money, precision/scale, float inexact, serial) — https://www.postgresql.org/docs/current/datatype-numeric.html
7. PostgreSQL 19. 8.2. Monetary Types (lc_monetary, locale-dependent output, float→money not recommended) — https://www.postgresql.org/docs/current/datatype-money.html
8. PostgreSQL 19. 8.14. JSON Types (json vs jsonb, GIN, jsonb_path_ops, row lock) — https://www.postgresql.org/docs/current/datatype-json.html
9. PostgreSQL 19. 8.15. Arrays (sizes not checked, numbering from 1, ANY/&&, "arrays are not sets") — https://www.postgresql.org/docs/current/arrays.html
10. PostgreSQL 19. 8.7. Enumerated Types (order, ALTER TYPE, limitations, 4 bytes) — https://www.postgresql.org/docs/current/datatype-enum.html
11. PostgreSQL 19. 8.3. Character Types (text/varchar/char, no performance difference) — https://www.postgresql.org/docs/current/datatype-character.html
12. PostgreSQL 19. 5.3. Identity Columns (GENERATED ALWAYS/BY DEFAULT, NOT NULL, no uniqueness guarantee) — https://www.postgresql.org/docs/current/ddl-identity-columns.html
13. PostgreSQL 19. 5.4. Generated Columns (VIRTUAL by default, STORED, immutable expressions) — https://www.postgresql.org/docs/current/ddl-generated-columns.html
14. PostgreSQL 19. 5.5. Constraints (PK/UNIQUE/NULLS NOT DISTINCT/FK actions/CHECK/EXCLUDE, no index for FK) — https://www.postgresql.org/docs/current/ddl-constraints.html
15. PostgreSQL 19. 11.8. Partial Indexes (partial unique index for a subset of rows) — https://www.postgresql.org/docs/current/indexes-partial.html
16. PostgreSQL 19. ALTER TABLE (ACCESS EXCLUSIVE by default, table rewrite, NOT VALID/VALIDATE, DROP COLUMN) — https://www.postgresql.org/docs/current/sql-altertable.html
17. PostgreSQL 19. CREATE INDEX (CONCURRENTLY, two scans, INVALID index, prohibited in a transaction) — https://www.postgresql.org/docs/current/sql-createindex.html
18. PostgreSQL 19. SET CONSTRAINTS (DEFERRABLE, which constraint types can be deferred) — https://www.postgresql.org/docs/current/sql-set-constraints.html
19. PostgreSQL 19. 13.3. Explicit Locking (lock modes, ACCESS EXCLUSIVE, SHARE for CREATE INDEX) — https://www.postgresql.org/docs/current/explicit-locking.html
20. PostgreSQL 19. 19.11.1. Statement Behavior (lock_timeout, statement_timeout) — https://www.postgresql.org/docs/current/runtime-config-client.html
21. PostgreSQL 19. Appendix A. PostgreSQL Error Codes (23505, 23503, 23514, 40001) — https://www.postgresql.org/docs/current/errcodes-appendix.html
22. pgtype v5.13.0. Package documentation (UUID/Timestamptz/Numeric/Array, time.Time mapping, Example Json) — https://pkg.go.dev/github.com/jackc/pgx/v5/pgtype
23. pgx v5.13.0. Package documentation (scanning arrays into a Go slice, CollectRows, ErrNoRows) — https://pkg.go.dev/github.com/jackc/pgx/v5
24. pgconn v5.13.0. Package documentation (PgError: Code, ConstraintName) — https://pkg.go.dev/github.com/jackc/pgx/v5/pgconn
25. pressly/goose. README (install, Up/Down annotations, NO TRANSACTION, embed, fix in CI) — https://github.com/pressly/goose
26. golang-migrate/migrate. README (CLI, up/down files, migrate.New/Up/Steps) — https://github.com/golang-migrate/migrate
27. Atlas Documentation (declarative and versioned workflow, installation, CI checks) — https://atlasgo.io/docs
28. Atlas. Introduction to Versioned Migrations (migrate diff, --dev-url, atlas.sum, migrate apply) — https://atlasgo.io/versioned/intro
29. PostgreSQL 18. 9.14. UUID Functions (uuidv4/uuidv7 available in 18) — https://www.postgresql.org/docs/18/functions-uuid.html
30. PostgreSQL 18. 5.4. Generated Columns (VIRTUAL by default in 18) — https://www.postgresql.org/docs/18/ddl-generated-columns.html
