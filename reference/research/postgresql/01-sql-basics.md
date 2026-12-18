# SQL: CRUD, Queries, Pagination, JOIN, CTE, Window Functions

**Date:** 09.12.2026
**Block:** 1 — SQL
**Course projects:** 01 TaskFlow (CRUD and pagination), 04 Ledger (entry lists)
**Goal:** learn to write predictable queries that do not break on NULL, do not degrade on large tables, and return changed data in a single round-trip. After this block you should be able to justify the choice between `OFFSET` and keyset pagination, explain why `RETURNING` is needed, and read a query plan from the perspective of indexes.

All examples were verified against PostgreSQL 19 documentation — the current stable branch (release 19.0, documentation updated 19.11.2026) [1]. The examples are compatible with 18+; the only feature missing in 18 is `ON CONFLICT DO SELECT`, which is noted separately.

## What you need to master (topic map)

- **CRUD and NULL semantics**: `SELECT/INSERT/UPDATE/DELETE`, `WHERE` operators, `ORDER BY`, three-valued logic, `COALESCE`/`NULLIF`.
- **Pagination**: `LIMIT/OFFSET` and its cost; keyset pagination by cursor `(created_at, id)`; index requirement.
- **`RETURNING`**: for `INSERT/UPDATE/DELETE`, together with `ON CONFLICT` and `UPDATE ... FROM`; why this is not an "optimization" but a way to eliminate a race.
- **JOIN**: `INNER/LEFT/RIGHT/FULL/CROSS`, self join, `LATERAL`, join order, JOIN vs subquery.
- **Subqueries**: scalar, `IN`/`EXISTS`, correlated, derived tables.
- **CTE**: `WITH`, multiple CTEs, data-modifying CTE, materialization rules.
- **Aggregation**: `GROUP BY`, `HAVING`, `FILTER`, `GROUPING SETS/ROLLUP/CUBE`, `DISTINCT` inside an aggregate.
- **Window functions**: `OVER`, `PARTITION BY`, frame, `ROW_NUMBER/RANK/DENSE_RANK`, `LAG/LEAD`, running totals, deduplication.
- **Go layer**: pgx/v5, `QueryRow/Scan`, `CollectRows`, correct Go types.

## Theory

### 1. Logical order of query processing

Rule: read a query in execution order, not in written order. PostgreSQL processes `FROM` → `WHERE` → `GROUP BY` → `HAVING` → window functions → `SELECT` list → `DISTINCT` → `ORDER BY` → `LIMIT/OFFSET` [2][3][4].

Why this matters in practice:

- aliases from `SELECT` cannot be used in `WHERE` (it runs earlier);
- window functions cannot be written in `WHERE`/`HAVING`/`GROUP BY` — they are computed after grouping [2];
- `ORDER BY` can reference an alias or an output column number because sorting happens after the output table is formed [3].

### 2. NULL: the third truth value

Rule: `NULL` means "unknown", not "empty". Any comparison with `NULL` yields `NULL`, and `WHERE` passes only rows where the condition is true (`true`); `false` and `NULL` are discarded [2].

Consequences:

- `NULL = NULL` → `NULL`, so test only with `IS NULL` / `IS NOT NULL`;
- a `CHECK` constraint is considered satisfied if the expression yields `true` **or** `NULL` — that is, `CHECK (price > 0)` does not forbid `NULL` [19];
- `NOT IN (subquery)` breaks if the subquery contains `NULL`: the result becomes `NULL` and no rows are returned. The documentation explicitly warns that beginners fall into the `NOT IN` trap more often and recommends stating the condition positively [7].

Tools:

- `COALESCE(a, b, c)` — the first non-NULL argument; evaluates only the arguments it needs [5];
- `NULLIF(a, b)` — `NULL` if `a = b`; convenient for guarding against division by zero: `total / NULLIF(cnt, 0)` [5];
- `IS DISTINCT FROM` — comparison "like `<>`, but NULL-safe" [7].

### 3. Pagination: `LIMIT/OFFSET` vs keyset

**`LIMIT/OFFSET`.** The documentation records two facts: (a) without `ORDER BY` the order is undefined, and the optimizer takes `LIMIT` into account, so different `LIMIT/OFFSET` values can produce different plans and different row subsets; (b) rows skipped by `OFFSET` are still computed on the server, so a large `OFFSET` is inefficient [4].

Rule: `OFFSET` costs `O(offset)` in rows read and discarded. For an admin page with 20 pages that's fine; for a feed "deeper than 1000 items" it is not.

**Keyset (cursor) pagination.** Instead of a page number, the client sends the position of the last row it saw. A **deterministic total order** is required, so a tiebreaker `id` is added to `created_at`: without it, rows with the same `created_at` may be duplicated and lost between pages.

Exact query (next page "down" in descending order):

```sql
SELECT id, title, created_at
FROM posts
WHERE (created_at, id) < ($1, $2)      -- row comparison
ORDER BY created_at DESC, id DESC
LIMIT $3;
```

Why this works and what is needed for speed:

- `(a, b) < (x, y)` is a row constructor comparison: elements are compared left to right, and comparison stops at the first unequal element [7];
- row comparison is possible only for operators in a B-tree operator class, i.e. `=, <>, <, <=, >, >=` [7] — so a B-tree index is exactly what's needed;
- the index must match the sort order: `CREATE INDEX posts_keyset_idx ON posts (created_at DESC, id DESC);`. B-tree can return data in index order and scan backwards, so an index `(created_at, id)` also works for `ORDER BY created_at DESC, id DESC` [15]; for a composite index, leftmost columns matter — `(created_at, id)` is efficient for a condition on `created_at`, not the other way around [16];
- the benefit is the same as described in the documentation for `ORDER BY ... LIMIT n`: with an index, the first `n` rows are read directly without sorting the entire set [15].

In the application, a composite cursor is encoded into a single opaque string (for example, base64 of `created_at|id`) so the client cannot "tweak" the order and the cursor format can be changed.

### 4. `RETURNING`: one round-trip instead of two

Rule: if you need generated values after a write (`id`, `created_at`, defaults), request them via `RETURNING` rather than issuing a second `SELECT`.

- `INSERT ... RETURNING` is "primarily useful for obtaining values that were supplied by defaults" — this is literally the documentation's recommendation [8];
- only actually affected rows are returned: "Only rows that were successfully inserted, updated, or selected will be returned" [8];
- `UPDATE ... RETURNING` can use columns from tables in `FROM` [9];
- `DELETE ... RETURNING` returns deleted rows [10];
- `ON CONFLICT DO UPDATE` guarantees an atomic "insert or update" outcome even under high concurrency [8] — so `INSERT ... ON CONFLICT ... RETURNING` has no race window, unlike the "`SELECT`, then `INSERT`" pair.

Why this is not just an optimization: a second `SELECT` runs in a different snapshot and/or after a concurrent transaction has modified the row. `RETURNING` returns what **this** command actually wrote — that is a property of atomicity, not performance [8][9].

PostgreSQL 19 introduced `ON CONFLICT DO SELECT` — "idempotent insert / get-or-create" with mandatory `RETURNING` [8]. Useful, but keep in mind that this is a new feature: course projects on 17/18 do not have it.

### 5. JOIN

Rule: the join type is determined by the question "what to do with rows that have no match", not by habit.

| Type | What appears in the result |
|---|---|
| `INNER JOIN` | only pairs satisfying the condition |
| `LEFT JOIN` | all rows from the left table + `NULL` on the right when there is no match |
| `RIGHT JOIN` | mirror of `LEFT` |
| `FULL JOIN` | all rows from both sides, missing values — `NULL` |
| `CROSS JOIN` | Cartesian product `N*M` |

Formally, `CROSS JOIN` is equivalent to `INNER JOIN ... ON TRUE` and equivalent to listing tables separated by commas, but not with three or more tables, because `JOIN` binds tighter than a comma [2].

Key trap: a condition in `ON` applies **before** the join, a condition in `WHERE` applies **after**. For `LEFT JOIN` this yields different results: `ON t1.num = t2.num AND t2.value = 'xxx'` preserves left-table rows, while `WHERE t2.value = 'xxx'` discards them [2].

Self join is the only way to join a table to itself; an alias is required, otherwise the table name is "shadowed" [2]:

```sql
SELECT e.id, e.name, m.name AS manager
FROM employees e
LEFT JOIN employees m ON m.id = e.manager_id;
```

`JOIN` vs subquery: a join almost always gives the planner more freedom (it can reorder joins, use hash/merge join). A subquery in `FROM` is a "black box" with its own optimization boundary if it does not get flattened. Rule: write a join first; use a subquery when you need aggregation before joining.

`LATERAL` — when the right side of `FROM` must see columns from the left. Without `LATERAL`, a subquery in `FROM` is evaluated independently and cannot reference other `FROM` elements [2]. The typical case is "last N events per user":

```sql
SELECT u.id, last_event.id, last_event.created_at
FROM users u
LEFT JOIN LATERAL (
    SELECT e.id, e.created_at
    FROM events e
    WHERE e.user_id = u.id
    ORDER BY e.created_at DESC, e.id DESC
    LIMIT 3
) AS last_event ON true;
```

`LEFT JOIN LATERAL ... ON true` keeps users without events [2].

### 6. Subqueries

- **Scalar subquery** — exactly one row and one column; if there are no rows, the result is `NULL`; more than one row is an error [12].
- **`IN (subquery)`** — "equal to any"; with `NULL` on the left or `NULL` in the result — `NULL`, not `false` [6].
- **`EXISTS (subquery)`** — checks whether rows exist; the subquery usually does not run to completion, and the output list does not matter (you can write `SELECT 1`) [6].
- **Correlated subquery** — references outer columns; they act as constants for the duration of one evaluation [6].
- **Derived table** — a subquery in `FROM`; the standard requires an alias, PostgreSQL allows omitting it, but writing one is good practice [2].

Selection rule: `EXISTS` when you need a fact; `IN` when you need a list of values (and you are sure there is no `NULL`); `JOIN` when you need columns from both tables.

### 7. CTE (`WITH`)

Rule: a CTE is a named intermediate result for readability, not a "temporary table" and not a free abstraction.

**Materialization.** A non-recursive CTE without side effects is flattened into the parent query by default if it is referenced once; with two or more references it is materialized. The behavior can be overridden: `MATERIALIZED` (evaluate separately) and `NOT MATERIALIZED` (merge in, at the risk of double evaluation) [11].

Hence the rule about an "optimization fence": a multiply-referenced CTE **does not allow** the parent's restrictions to be pushed inside — PostgreSQL evaluates it "as written", without discarding rows that the parent will discard anyway [11]. If a CTE hurts the plan, add `NOT MATERIALIZED` (but verify that any function inside will not be evaluated twice) [11].

**Data-modifying CTE.** `INSERT/UPDATE/DELETE/MERGE` are allowed inside `WITH`, but only in a `WITH` attached to a top-level statement. Such a CTE must have `RETURNING`, otherwise it does not form a table and cannot be referenced [11]:

```sql
WITH moved AS (
    DELETE FROM posts
    WHERE author_id = $1
    RETURNING id
)
INSERT INTO audit_log (entity, entity_id, action)
SELECT 'post', id, 'delete' FROM moved
RETURNING entity_id;
```

Two important properties: a data-modifying CTE runs **exactly once and to completion**, regardless of whether the main part reads it; all sub-statements work with the same snapshot and do not see each other's changes — the only channel for passing data is `RETURNING` [11]. So do not try to update the same row twice in one statement: "only one of the modifications takes place", and which one is unpredictable [11].

### 8. Aggregation

Rule: `WHERE` filters rows **before** grouping, `HAVING` filters groups **after** [2].

```sql
SELECT author_id,
       count(*)                                  AS total,
       count(*) FILTER (WHERE views > 100)       AS popular,
       count(DISTINCT date_trunc('day', created_at)) AS active_days
FROM posts
WHERE created_at >= now() - interval '30 days'
GROUP BY author_id
HAVING count(*) >= 5;
```

- `count(*)` counts rows, `count(col)` counts rows where `col IS NOT NULL`; most aggregates ignore `NULL` [12];
- `DISTINCT` inside an aggregate counts unique values [12];
- `FILTER (WHERE ...)` feeds only matching rows into the aggregate — one pass instead of several subqueries [12];
- `GROUPING SETS/ROLLUP/CUBE` compute several aggregation levels in one query; in rows where a column is not part of the grouping set, it is replaced with `NULL` [2] — distinguish such `NULL`s using `GROUPING()` [2].

### 9. Window functions

Rule: a window does not collapse rows (unlike `GROUP BY`), but adds a computed value to each row [13].

```sql
SELECT id, author_id, views,
       row_number() OVER (PARTITION BY author_id ORDER BY views DESC, id) AS rn,
       rank()       OVER (PARTITION BY author_id ORDER BY views DESC)      AS rnk,
       dense_rank() OVER (PARTITION BY author_id ORDER BY views DESC)      AS drnk,
       lag(views)   OVER (PARTITION BY author_id ORDER BY created_at, id)  AS prev_views,
       sum(views)   OVER (PARTITION BY author_id ORDER BY created_at, id
                          ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS running_total
FROM posts;
```

- `row_number()` — 1..N within a partition without ties; `rank()` — with gaps after "equal" rows; `dense_rank()` — without gaps [14];
- "equal" rows (peer group) are determined only by the window's `ORDER BY`, and all ranking functions return the same answer for a peer group [14];
- the default frame is `RANGE UNBOUNDED PRECEDING` (from the start of the partition to the last peer of the current row); without `ORDER BY` the frame is the whole partition [12];
- a running total comes either from the default frame with `ORDER BY` or explicitly via `ROWS BETWEEN ...` [14];
- you cannot filter a window result in `WHERE` — a subquery/CTE is needed [13].

Deduplication is the most common practical case:

```sql
WITH ranked AS (
    SELECT id,
           row_number() OVER (PARTITION BY lower(email) ORDER BY created_at, id) AS rn
    FROM users
)
DELETE FROM users u
USING ranked r
WHERE u.id = r.id AND r.rn > 1;
```

## SQL examples

Schema for all examples (runnable in `psql`):

```sql
CREATE TABLE users (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email      text        NOT NULL UNIQUE,
    name       text        NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE posts (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    author_id  bigint      NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    title      text        NOT NULL,
    body       text        NOT NULL DEFAULT '',
    views      integer     NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX posts_keyset_idx ON posts (created_at DESC, id DESC);
CREATE INDEX posts_author_idx ON posts (author_id, created_at DESC, id DESC);
```

**CRUD.**

```sql
INSERT INTO users (email, name) VALUES ('a@example.com', 'Alice');

UPDATE users SET name = 'Alice A.' WHERE id = 1;

DELETE FROM users WHERE email = 'a@example.com';

SELECT id, email FROM users
WHERE created_at >= now() - interval '7 days'
  AND name ILIKE 'a%'
ORDER BY created_at DESC, id DESC;
```

**NULL semantics.**

```sql
SELECT count(*) FILTER (WHERE name IS NULL)     AS null_names,
       count(*) FILTER (WHERE name IS NOT NULL) AS named
FROM users;

SELECT coalesce(nullif(trim(name), ''), '(no name)') FROM users;
```

**`RETURNING`.**

```sql
INSERT INTO posts (author_id, title, body)
VALUES (1, 'First post', 'text')
RETURNING id, created_at;

UPDATE posts
SET views = views + 1
WHERE id = 1
RETURNING id, views;
```

**UPSERT with `RETURNING`.**

```sql
INSERT INTO users (email, name)
VALUES ('a@example.com', 'Alice')
ON CONFLICT (email) DO UPDATE
    SET name = EXCLUDED.name
RETURNING id, created_at;
```

**`UPDATE ... FROM ... RETURNING`.**

```sql
UPDATE posts p
SET views = p.views + s.delta
FROM post_stats s
WHERE s.post_id = p.id
  AND s.day = CURRENT_DATE
RETURNING p.id, p.views;
```

Safety rule: `FROM` must produce at most one row per updated row; otherwise which one is applied is undefined [9].

**JOIN: aggregate on the left table.**

```sql
SELECT u.id, u.email, count(p.id) AS posts_count
FROM users u
LEFT JOIN posts p ON p.author_id = u.id
GROUP BY u.id, u.email
ORDER BY posts_count DESC, u.id;
```

Use `count(p.id)`, not `count(*)`, otherwise users without posts get `1` (the `LEFT JOIN` row with `NULL`).

**Subqueries.**

```sql
-- EXISTS: authors who have a post with >1000 views
SELECT u.id, u.email
FROM users u
WHERE EXISTS (
    SELECT 1 FROM posts p WHERE p.author_id = u.id AND p.views > 1000
);

-- Safe replacement for NOT IN
SELECT u.id FROM users u
WHERE NOT EXISTS (SELECT 1 FROM posts p WHERE p.author_id = u.id);
```

**CTE + window + keyset (typical feed output).**

```sql
WITH page AS (
    SELECT p.id, p.title, p.created_at, p.author_id,
           row_number() OVER (ORDER BY p.created_at DESC, p.id DESC) AS rn
    FROM posts p
    WHERE (p.created_at, p.id) < ($1, $2)
    ORDER BY p.created_at DESC, p.id DESC
    LIMIT $3
)
SELECT page.*, u.name AS author_name
FROM page
JOIN users u ON u.id = page.author_id
ORDER BY page.created_at DESC, page.id DESC;
```

**Aggregation with `GROUPING SETS`.**

```sql
SELECT author_id,
       date_trunc('day', created_at) AS day,
       count(*) AS posts,
       grouping(author_id, date_trunc('day', created_at)) AS g
FROM posts
GROUP BY GROUPING SETS ((author_id), (date_trunc('day', created_at)), ())
ORDER BY g, author_id NULLS LAST;
```

## Go example (pgx/v5)

Verified against pgx v5.13.0 documentation (November 2026) [17] and the `pgtype` package [18]. `QueryRow(...).Scan(...)` is the basic way to get one row [17]; check for the "no rows" error via `errors.Is(err, pgx.ErrNoRows)` [17].

```go
package repo

import (
	"context"
	"errors"
	"fmt"
	"time"

	"github.com/jackc/pgx/v5"
)

type Post struct {
	ID        int64     `db:"id"`
	AuthorID  int64     `db:"author_id"`
	Title     string    `db:"title"`
	CreatedAt time.Time `db:"created_at"`
}

// Cursor is the position of the last returned row. We send it to the client in base64.
type Cursor struct {
	CreatedAt time.Time
	ID        int64
}

// CreatePost uses RETURNING: id and created_at come from the same command,
// with no second SELECT and no race window.
func CreatePost(ctx context.Context, conn *pgx.Conn, authorID int64, title, body string) (Post, error) {
	var p Post
	err := conn.QueryRow(ctx, `
		INSERT INTO posts (author_id, title, body)
		VALUES ($1, $2, $3)
		RETURNING id, author_id, title, created_at`,
		authorID, title, body,
	).Scan(&p.ID, &p.AuthorID, &p.Title, &p.CreatedAt)
	if err != nil {
		return Post{}, fmt.Errorf("insert post: %w", err)
	}
	return p, nil
}

// ListPosts is keyset pagination. cur == nil means the first page.
func ListPosts(ctx context.Context, conn *pgx.Conn, cur *Cursor, limit int) ([]Post, *Cursor, error) {
	const firstPage = `
		SELECT id, author_id, title, created_at
		FROM posts
		ORDER BY created_at DESC, id DESC
		LIMIT $1`
	const nextPage = `
		SELECT id, author_id, title, created_at
		FROM posts
		WHERE (created_at, id) < ($1, $2)
		ORDER BY created_at DESC, id DESC
		LIMIT $3`

	var (
		rows pgx.Rows
		err  error
	)
	if cur == nil {
		rows, err = conn.Query(ctx, firstPage, limit)
	} else {
		rows, err = conn.Query(ctx, nextPage, cur.CreatedAt, cur.ID, limit)
	}
	if err != nil {
		return nil, nil, fmt.Errorf("query posts: %w", err)
	}
	defer rows.Close()

	posts, err := pgx.CollectRows(rows, pgx.RowToStructByName[Post])
	if err != nil {
		return nil, nil, fmt.Errorf("collect posts: %w", err)
	}

	var next *Cursor
	if len(posts) == limit {
		last := posts[len(posts)-1]
		next = &Cursor{CreatedAt: last.CreatedAt, ID: last.ID}
	}
	return posts, next, nil
}

// UpsertUser is an atomic upsert; RETURNING returns the final row state.
func UpsertUser(ctx context.Context, conn *pgx.Conn, email, name string) (int64, time.Time, error) {
	var (
		id        int64
		createdAt time.Time
	)
	err := conn.QueryRow(ctx, `
		INSERT INTO users (email, name)
		VALUES ($1, $2)
		ON CONFLICT (email) DO UPDATE SET name = EXCLUDED.name
		RETURNING id, created_at`,
		email, name,
	).Scan(&id, &createdAt)
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return 0, time.Time{}, fmt.Errorf("upsert returned no row")
		}
		return 0, time.Time{}, fmt.Errorf("upsert user: %w", err)
	}
	return id, createdAt, nil
}
```

Type notes:

- `timestamptz` ↔ `time.Time` is the standard mapping in `pgtype` (along with `date` and `timestamp`) [18];
- for nullable columns, use `pgtype.*` (`pgtype.Timestamptz`, `pgtype.Text`, `pgtype.Int8`): they have a `Valid` field [18];
- `pgx.CollectRows` + `pgx.RowToStructByName` collect rows into a struct using `db` tags [17];
- in a real application, use a pool instead of `*pgx.Conn`: `pgxpool.New` accepts the same connection string [17].

## Pitfalls

1. **`NOT IN` + `NULL`.** If the subquery returns at least one `NULL`, `NOT IN` returns `NULL` (not `true`), and you get an empty result [7]. Remedy: `NOT EXISTS` or `NOT IN (...) WHERE col IS NOT NULL`.
2. **`ORDER BY` without a tiebreaker.** Equal `created_at` values yield undefined order → rows are duplicated/lost at page boundaries. Documentation: order is guaranteed only with an explicit `ORDER BY` [3], and `LIMIT/OFFSET` without it gives an "unpredictable subset" [4]. Always `ORDER BY created_at DESC, id DESC`.
3. **Deep `OFFSET`.** Skipped rows are still computed [4]. Check: `EXPLAIN (ANALYZE, BUFFERS)` will show large `rows removed by filter`/reads.
4. **`count(*)` vs `count(col)`.** `count(*)` counts rows, `count(col)` ignores `NULL` [12]. Classic mistake in `LEFT JOIN`: you need `count(p.id)`.
5. **Implicit type casts.** Automatic casting is performed only for casts marked as implicitly allowed; others require an explicit `::type` [12]. Practice: pass parameters with the same type as the column; `WHERE id = $1` with `$1` of type `text` is a source of errors and "unused" indexes.
6. **Condition in `WHERE` instead of `ON` for `LEFT JOIN`.** Turns an outer join into an inner join [2].
7. **CTE as an "optimization fence".** A multiply-referenced CTE is materialized and does not receive the parent's restrictions [11]; at the same time, `NOT MATERIALIZED` can double evaluation of an expensive function [11].
8. **Two modifications of the same row in one statement.** In a data-modifying CTE the result is unpredictable [11].
9. **Window in `WHERE`.** Not allowed — wrap it in a subquery/CTE [13].
10. **N+1.** This is an architectural mistake, not a PostgreSQL property: 1 query for the list + N queries for related entities. Remedy: `JOIN`, `LATERAL`, or one query with `= ANY($1)` for a set of ids (`IN ($1)` compares against the array as a whole, not its elements) [17].
11. **`OFFSET` as a "page number" in an API.** When rows are inserted between requests, pages "shift": the user sees duplicates. A keyset cursor eliminates this problem by construction.

## Practice (4–6 exercises)

1. **NULL audit.** The `users` table has `name text` and `email text`. Write a single query that returns: total users, users with a `NULL` name, users with an empty name (`''` after `trim`), and the number of unique email domains. Use `FILTER` and `count(DISTINCT ...)`, without subqueries.
2. **Keyset pagination.** For `posts`, create an index and write three queries: first page, next page by cursor, previous page (in reverse). Justify why the index `(created_at DESC, id DESC)` works for all three, and check `EXPLAIN` — it should be an `Index Scan` without `Sort`.
3. **`RETURNING` instead of a second `SELECT`.** Implement the operation "create a post and return it with `id`, `created_at`, `author_id`" in one SQL statement. Then implement "like a post" so that the new counter is returned and there are no lost updates: `UPDATE posts SET views = views + 1 WHERE id = $1 RETURNING views`.
4. **Author report.** One query: for each author — the number of posts in the last 30 days, the number of "popular" posts (views > 100), the earliest and latest post. Restrict output to authors with ≥ 3 posts (`HAVING`) and sort by post count.
5. **Deduplication.** `users` has duplicates by `lower(email)`. Write a data-modifying CTE that deletes all duplicates while keeping the oldest row (by `created_at`, then `id`), and returns the list of deleted `id`s.
6. **Window analytics.** For each post, output its position in the author's feed (`row_number`), the difference in views from the previous post by the same author (`lag`), and the running total of views per author in chronological order. Restrict the window with an explicit frame.

## Self-check checklist

- [ ] I can explain why `WHERE` cannot see aliases from `SELECT`, and where window functions are computed.
- [ ] I know that `NULL = NULL` is not true, and I test for NULL only via `IS NULL`/`COALESCE`/`IS DISTINCT FROM`.
- [ ] I understand why `NOT IN` with a subquery is dangerous, and I can rewrite it as `NOT EXISTS`.
- [ ] I can name two facts from the documentation about `OFFSET`: order is not guaranteed without `ORDER BY`, and skipped rows are still computed.
- [ ] I write a keyset query using row comparison and know it requires a B-tree index matching `ORDER BY`.
- [ ] I add `id` as a tiebreaker to every sort that participates in pagination.
- [ ] I use `RETURNING` for `INSERT/UPDATE/DELETE` and can explain why it eliminates a race, not just a round-trip.
- [ ] I know that `ON CONFLICT DO UPDATE` is atomic even under concurrency.
- [ ] I can distinguish the behavior of a condition in `ON` vs in `WHERE` for `LEFT JOIN`.
- [ ] I can write `LEFT JOIN LATERAL ... ON true` for "top-N per group".
- [ ] I know CTE materialization rules and when `NOT MATERIALIZED` helps and when it hurts.
- [ ] I understand the difference between `count(*)` / `count(col)` / `count(DISTINCT col)`.
- [ ] I can deduplicate rows via `row_number()` in a CTE and delete the extras.
- [ ] I can scan rows into a Go struct via `pgx.CollectRows` + `RowToStructByName` and handle `pgx.ErrNoRows`.

## Sources

1. PostgreSQL 19.0 Documentation (title page, version and release date) — https://www.postgresql.org/docs/current/
2. PostgreSQL 19. 7.2. Table Expressions (FROM, JOIN, WHERE, GROUP BY/HAVING, GROUPING SETS, order of window functions) — https://www.postgresql.org/docs/current/queries-table-expressions.html
3. PostgreSQL 19. 7.5. Sorting Rows (ORDER BY) — https://www.postgresql.org/docs/current/queries-order.html
4. PostgreSQL 19. 7.6. LIMIT and OFFSET — https://www.postgresql.org/docs/current/queries-limit.html
5. PostgreSQL 19. 9.19. Conditional Expressions (CASE, COALESCE, NULLIF) — https://www.postgresql.org/docs/current/functions-conditional.html
6. PostgreSQL 19. 9.25. Subquery Expressions (EXISTS, IN, NOT IN, ANY, ALL) — https://www.postgresql.org/docs/current/functions-subquery.html
7. PostgreSQL 19. 9.26. Row and Array Comparisons (IN/NOT IN with NULL, row constructor comparison) — https://www.postgresql.org/docs/current/functions-comparisons.html
8. PostgreSQL 19. INSERT (RETURNING, ON CONFLICT, DO SELECT, upsert atomicity) — https://www.postgresql.org/docs/current/sql-insert.html
9. PostgreSQL 19. UPDATE (FROM, RETURNING, ambiguity with multiple matches) — https://www.postgresql.org/docs/current/sql-update.html
10. PostgreSQL 19. DELETE (USING, RETURNING) — https://www.postgresql.org/docs/current/sql-delete.html
11. PostgreSQL 19. 7.8. WITH Queries (CTE, materialization, data-modifying CTE) — https://www.postgresql.org/docs/current/queries-with.html
12. PostgreSQL 19. 4.2. Value Expressions (aggregates, FILTER, DISTINCT, windows, scalar subqueries, casts) — https://www.postgresql.org/docs/current/sql-expressions.html
13. PostgreSQL 19. 3.5. Window Functions (introduction, frame, filtering via subquery) — https://www.postgresql.org/docs/current/tutorial-window.html
14. PostgreSQL 19. 9.23. Window Functions (row_number, rank, dense_rank, lag/lead, peers) — https://www.postgresql.org/docs/current/functions-window.html
15. PostgreSQL 19. 11.4. Indexes and ORDER BY (B-tree, backward scan, ORDER BY + LIMIT) — https://www.postgresql.org/docs/current/indexes-ordering.html
16. PostgreSQL 19. 11.3. Multicolumn Indexes (leftmost columns, composite indexes) — https://www.postgresql.org/docs/current/indexes-multicolumn.html
17. pgx v5.13.0. Package documentation (QueryRow/Scan, CollectRows, RowToStructByName, ErrNoRows, `= ANY($1)`, pgxpool.New) — https://pkg.go.dev/github.com/jackc/pgx/v5
18. pgtype v5.13.0. Package documentation (mapping time.Time ↔ date/timestamp/timestamptz, Timestamptz, Valid) — https://pkg.go.dev/github.com/jackc/pgx/v5/pgtype
19. PostgreSQL 19. 5.5. Constraints (CHECK satisfied on true or NULL) — https://www.postgresql.org/docs/current/ddl-constraints.html
