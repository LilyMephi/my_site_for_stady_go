# PostgreSQL Performance: Indexes, EXPLAIN, MVCC, VACUUM, and Pooling

**Date:** 09.12.2026
**Block:** 5 — Performance and MVCC
**Course projects:** 01, 04, 05
**Goal:** learn to design indexes deliberately and read a query plan, understand what each row written by `CREATE INDEX` costs on writes, and explain why in PostgreSQL "readers do not block writers" yet tables still bloat. A separate goal is to stop treating connection-pool growth as a performance fix.

> Version: PostgreSQL 19 (`/docs/current`, release 19.11.2026); examples are compatible with 16+, with 17/18+ features noted separately. pgx v5.13.0.

## What you need to master (topic map)

- **Indexes:** B-tree structure (pages, leaf/internal, ordering), composite indexes and leftmost prefix, equality/range/sort, selectivity, `INCLUDE` and index-only scan, partial and expression indexes, unique, GIN for JSONB/arrays/FTS, GiST/BRIN/hash — when to use which.
- **Cost of indexes:** write amplification, bloat, unused and duplicate indexes, an index on an FK column.
- **EXPLAIN:** `EXPLAIN` vs `EXPLAIN ANALYZE`, `BUFFERS`, `FORMAT JSON`, reading bottom-up, node types, `rows`/`width`/`cost`, `actual time/rows/loops`, `Rows Removed by Filter`, misestimation.
- **Statistics:** `ANALYZE`, `pg_class.reltuples/relpages`, `default_statistics_target`, extended statistics.
- **Seq Scan:** when it is legitimate, when it is not, diagnostics via `enable_seqscan`.
- **Finding slow queries:** `pg_stat_statements`, `auto_explain`, `log_min_duration_statement`.
- **MVCC:** `xmin`/`xmax`/`ctid`, snapshots, dead tuples, HOT, visibility map.
- **VACUUM:** plain vs `VACUUM FULL`, autovacuum thresholds, causes of bloat, wraparound, `age(datfrozenxid)`.
- **Maintenance:** fillfactor, `REINDEX CONCURRENTLY`, pg_repack.
- **Connections:** process-per-connection, connection cost, PgBouncer modes, pool size, `pgxpool`.

## Theory

### 1. B-tree: what an index is made of

A B-tree in PostgreSQL is a multi-level tree where **each level is a doubly linked list of pages**. At the start of the first segment file there is one metapage; all other pages are either leaf or internal. Leaf pages contain pointers to table rows, internal pages point to the next level. Typically **more than 99% of pages are leaf** [2].

Indexes speed up reads but add overhead to the system as a whole, so they should be used deliberately [1].

A page is 8 KB; inside it are item pointers and the tuples themselves [21]. An index entry is a key + `ctid` (the physical address of the row version in the heap) [2][22]. This yields two inevitable conclusions:

- An index lookup is a descent down the tree followed by reading a heap page (unless it is an index-only scan).
- A single logical `UPDATE` produces a new row version and therefore a new entry in every index on the table [2].

When a leaf page overflows, a split occurs and it "cascades upward"; if the root has no room to insert a downlink, a new root is created [2]. Splits are the source of fragmentation and part of the reason indexes "bloat".

### 2. Composite index: column order decides

The rule is documented literally: a multicolumn B-tree can be used with conditions on any subset of its columns, but **it is most efficient with constraints on the leading (leftmost) columns**. The exact wording: equalities on leading columns plus any inequality on the first column that lacks an equality are always used to narrow the portion of the index scanned. Conditions on columns to the right of that point are checked in the index (so they save table fetches), but **they are not required to reduce the amount of index scanned** [3].

Practical consequences:

| Index | `WHERE a=$1` | `WHERE a=$1 AND b=$2` | `WHERE b=$2` |
|---|---|---|---|
| `(a, b)` | used | used maximally | not used (except skip scan) |
| `(b, a)` | not used | used maximally | used |

PostgreSQL 18+ introduced **skip scan**: the planner can apply a constraint on a right-hand column by generating an internal equality on the left column and skipping "empty" portions of the index; this works only when the left column has few distinct values and the planner expects the skipping to pay off [3]. You should not rely on it as a substitute for the correct column order.

Limit: up to **32 columns, including `INCLUDE`** [3].

Design rule: put the column that always has an equality first; put the column used for a range or sorting last.

### 3. Equality, range, and sorting

A B-tree operator class must provide `<`, `<=`, `=`, `>=`, `>` [2]. Therefore B-tree is the only index type that can return rows **in sorted order**: other types return rows in an unspecified order [37]. The planner chooses between "scan the index in the required order" and "scan the table and sort"; for a query reading a large fraction of the table, an explicit sort is often faster because the read is sequential. Indexes are more useful when you need to fetch **few rows**; a special case is `ORDER BY ... LIMIT n`, where an index lets you avoid processing all the data [37].

Hence a typical mistake: an index on `(created_at)` does not help with `WHERE tenant_id=$1 ORDER BY created_at DESC LIMIT 20` — you need `(tenant_id, created_at DESC)`, otherwise the planner will sort the entire tenant's data.

### 4. Selectivity

If a value occurs in "more than a few percent" of rows, an index for looking it up is generally not used — so such values usually are not worth indexing [5]. The planner minimizes **cost**, not "uses an index" [13].

Practical guidelines (empirical, not a quote): up to ~1–5% of rows — the index is almost always used; 10–20% — depends on correlation and `correlation` in the statistics; more than that — Seq Scan is cheaper.

### 5. Covering index, INCLUDE, and index-only scan

`CREATE INDEX ... INCLUDE (col)` adds columns that are stored only in leaf pages and do not participate in searching or sorting [12]. This lets you cover a query without touching the heap.

Index-only scan works like this: after finding a candidate in the index, the executor checks the visibility map bit for the corresponding heap page; if the bit is set, the row is considered visible and the heap is not read; if not, the heap page is visited anyway and there is no gain [6].

The visibility map stores **two bits per heap page**: "all-visible" (the page contains no tuples requiring vacuum; used by index-only scan) and "all-frozen" [24]. The bit is set by vacuum, not by `INSERT`. Hence the rule: **after a bulk load, index-only scan will not work until VACUUM runs** [6][24]. To check: `EXPLAIN (ANALYZE, BUFFERS)` and the `Heap Fetches:` line on `Index Only Scan` — if it is comparable to the number of rows, the VM is not in good shape.

### 6. Partial and expression indexes

A partial index contains entries only for rows that satisfy a predicate [5]. The main motivation cited in the documentation is to avoid indexing frequent values: the index becomes smaller, lookups in it are faster, and UPDATEs are cheaper because the index is not always updated [5].

```sql
CREATE INDEX orders_active_created_idx
    ON orders (tenant_id, created_at DESC)
    WHERE deleted_at IS NULL;
```

Important: the planner will use such an index only if the query predicate **logically implies** the index predicate. A query without `WHERE deleted_at IS NULL` will not see it.

An expression index indexes the result of an expression; the classic example is case-insensitive search via `lower(col1)`, and a query can use the index only if the expression in the query matches the expression in the index [4]. The cost: expressions are recomputed on every insert and every non-HOT update; on lookup they are not recomputed because they are already stored in the index [4]. `UNIQUE` on an expression lets you enforce a constraint that cannot be expressed with a regular unique constraint (for example, case-insensitive uniqueness) [4].

### 7. Unique indexes

A unique constraint is implemented by a unique B-tree index that is created automatically [38]. By default, `NULL`s are considered distinct; `NULLS NOT DISTINCT` changes this behavior [12]. A unique index is not an "optimization" but an integrity guarantee; it also provides fast point lookups.

### 8. GIN: JSONB, arrays, full-text

GIN stores pairs `(key, posting list)`, where the posting list is a set of row IDs in which the key occurs; each key is stored once, so the index is compact for frequently repeated keys [7].

Built-in operator classes [7]:

| Operator class | Indexed operators |
|---|---|
| `array_ops` | `&&`, `@>`, `<@`, `=` |
| `jsonb_ops` (default for `jsonb`) | `@>`, `@?`, `@@`, `?`, `?\|`, `?&` |
| `jsonb_path_ops` | `@>`, `@?`, `@@` — fewer operators, but faster [7] |
| `tsvector_ops` | `@@` |

The semantics of `@>` is containment: one `jsonb` document is contained in another; array element order and duplicates do not matter [8]. Therefore "lookup by field" is written as `doc @> '{"status":"paid"}'`, not via `->>`.

```sql
CREATE INDEX events_payload_gin ON events USING gin (payload jsonb_path_ops);
SELECT id FROM events WHERE payload @> '{"type":"order.created"}';
```

The limitation of `jsonb_path_ops` is that it does not support `?`/`?|`/`?&` (key existence checks) [7]; if you need those operators, use `jsonb_ops`.

GIN is more expensive on writes than B-tree: updating a posting list means work across several keys rather than a single entry. The documentation specifically warns about the pending list mechanism: it speeds up updates, but when the list grows too large an immediate cleanup occurs and such a write becomes many times slower; the behavior is controlled by the `fastupdate` parameter [7].

### 9. GiST, BRIN, hash — when to use which

- **GiST** is a "template" for a balanced tree for arbitrary indexing schemes (R-tree and others); it is used for geometry, ranges, and trigrams [9]. Use it when you need "intersection/proximity" search rather than equality.
- **BRIN** is for very large tables where the column **correlates with physical storage location** (for example, order arrival time, ZIP codes). It stores summaries per block range of pages; scans are "lossy": the executor rechecks tuples. The index is tiny, but it helps only with correlation and range queries; the range size is set by `pages_per_range` [10].
- **hash** stores only a 4-byte hash, not the value; scans are lossy, only equality is supported; it can be significantly smaller than B-tree on long values (UUID, URL) and faster on very large tables thanks to direct access to bucket pages [11]. It is useless for ranges and sorting.

### 10. Cost of indexes

An index is not a free read optimization but a **write tax**:

- Every `INSERT` adds an entry to each index.
- An `UPDATE` that changes an indexed column **forfeits HOT optimization** and requires a new entry in every index on the table — including those that "logically did not change" [2][23].
- Many indexes → more pages → worse cache → more I/O.

Checking for unused indexes:

```sql
SELECT relname AS table, indexrelname AS index, idx_scan, pg_size_pretty(pg_relation_size(indexrelid)) AS size
FROM pg_stat_user_indexes
WHERE idx_scan = 0
ORDER BY pg_relation_size(indexrelid) DESC;
```

`idx_scan` is the number of index scans initiated [28]. Be careful: counters are cumulative, so "zero" may mean either "the index is not needed" or "there has not been any load yet"; also, "zero scans" on an index backing a `UNIQUE` constraint does not mean it can be dropped.

**Duplicate indexes.** `(a)` and `(a, b)` — the second covers the first one's queries (leftmost prefix) [3], so `(a)` is usually redundant. `UNIQUE (email)` and `INDEX (email)` are also duplicates.

**Index on an FK column.** In PostgreSQL a foreign key does not automatically create an index on the referencing side (an index is created only for `UNIQUE`/`PRIMARY KEY` [38]). On `DELETE`/`UPDATE` of a parent row, the FK check searches for child rows — without an index, that is a Seq Scan of the child table. This is a design rule with an obvious rationale, not a quote from the documentation.

### 11. EXPLAIN: how to read a plan

A plan is a tree of nodes; the bottom level consists of scan nodes, with join/sort/aggregate above [13]. You should read it **bottom-up**: first what actually reads the data, then what it does with it.

Line format: `(cost=startup..total rows=N width=W)` — estimated cost to return the first row, estimated total cost, estimated row count, and average row width in bytes [13]. The planner minimizes the top node's `total cost` [13].

`EXPLAIN` **does not execute** the query; `EXPLAIN ANALYZE` executes it and adds `actual time`, `actual rows`, `loops` [13]. `loops` is how many times the node was executed; `actual rows` and `actual time` are **averages per loop**, so when `loops > 1` you need to multiply them to get the total amount of work.

`BUFFERS` shows how many blocks the node (and all its descendants) took from cache (`hit`), read from disk (`read`), dirtied (`dirtied`), and wrote (`written`); `ANALYZE` enables `BUFFERS` implicitly, and it can be disabled via `BUFFERS OFF` [13]. This is the main tool for distinguishing "slow to compute" from "slow to read".

`FORMAT JSON` (as well as XML/YAML) produces machine-readable output for tools [13].

Node types you should recognize without a hint:

| Node | Meaning |
|---|---|
| `Seq Scan` | sequential read of the whole table |
| `Index Scan` | descent through the index + heap read by `ctid` |
| `Index Only Scan` | everything needed is in the index; the heap is read only if the VM bit is not set [6] |
| `Bitmap Index Scan` + `Bitmap Heap Scan` | first build a bitmap from the index, then read the heap in physical order |
| `Nested Loop` | for each outer row, look up in the inner side |
| `Hash Join` | hash table on one side, probe on the other |
| `Merge Join` | both sides sorted, merge |
| `Sort` | sorting (the plan text includes `Sort Method` and memory) |
| `Aggregate` / `GroupAggregate` | aggregation |
| `Gather` | collection of results from parallel workers [39] |

`Rows Removed by Filter: N` is how many rows the node read and discarded after checking the condition. It indicates one of two problems: either the index does not cover the condition, or the row-count estimate is far too low [13].

### 12. Estimates, statistics, and ANALYZE

`reltuples` and `relpages` in `pg_class` are deliberately not updated "on the fly" and are usually approximate; they are updated by `VACUUM`, `ANALYZE`, and some DDL such as `CREATE INDEX` [15]. The planner scales these values to the current file size [15].

`ANALYZE` collects histograms and most-common-value lists from a sample; the sample size is controlled by `default_statistics_target` (default 100 entries) [15]. The larger the target, the more accurate the estimates and the more expensive `ANALYZE` is [15]. You need to run it after a bulk load or a large data migration, otherwise the planner will work with stale `reltuples`/`relpages` [16].

The main cause of "strange" plans is **column correlation**. By default the planner assumes conditions are independent; ordinary statistics cannot see a relationship between columns. For this there are extended statistics: `CREATE STATISTICS` creates an object, and `ANALYZE` collects the data [15]:

```sql
CREATE STATISTICS orders_tenant_status (dependencies, ndistinct)
    ON tenant_id, status FROM orders;
ANALYZE orders;
```

A sign of misestimation: `rows=1` in the estimate and `actual rows=250000` in ANALYZE, or `Rows Removed by Filter` in the hundreds of thousands.

### 13. Seq Scan on a large table

Legitimate cases:

- No `WHERE` — reading everything is cheaper than index + heap [13].
- A large fraction of rows is needed; indexes are useful when there are few rows [37].
- The index does not match by type/expression (for example, `LIKE '%x%'` or a function applied to a column without an expression index).
- The table is small: a few pages are read in a single I/O, and an index would only add work.

Illegitimate case: a point/range query on a selective column for which an index exists but is not used — usually this is misestimation, a type or operator-class mismatch (for example, a `citext` column compared as `text`), a function applied to the column, or stale statistics.

Diagnostics (session only, only to test a hypothesis):

```sql
BEGIN;
SET LOCAL enable_seqscan = off;
EXPLAIN (ANALYZE, BUFFERS) SELECT ...;
ROLLBACK;
```

`enable_seqscan = off` **does not forbid** Seq Scan completely — the documentation says plainly that they cannot be suppressed, only "discouraged" when an alternative exists [14]. Also, the plan cost becomes distorted, so make decisions based on `actual time` and `BUFFERS`, not on the fact that "the index appeared".

### 14. How to find slow queries

**`pg_stat_statements`** is a module that must be added to `shared_preload_libraries` (requires a restart) and enabled via `CREATE EXTENSION` in each database; it aggregates statistics by normalized queries [17].

```sql
SELECT queryid, calls,
       round(total_exec_time::numeric, 1) AS total_ms,
       round(mean_exec_time::numeric, 2)  AS mean_ms,
       rows,
       shared_blks_hit, shared_blks_read
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
```

`calls` is the number of executions, `total_exec_time`/`mean_exec_time` are total/average execution time in milliseconds, `rows` is the total number of rows affected/returned, and `shared_blks_hit`/`shared_blks_read` are hits and reads from the buffer cache [17].

**`auto_explain`** logs plans of slow statements; it is loaded via `LOAD 'auto_explain'` (as superuser) or via `session_preload_libraries`/`shared_preload_libraries`. The threshold is set by `auto_explain.log_min_duration` (default `-1` — disabled), and `log_analyze` enables a full `EXPLAIN ANALYZE` [18]. An important warning from the documentation: with `log_analyze`, per-node timing is collected for **all** queries, not just slow ones, which can severely hurt performance; this is partially mitigated by disabling `log_timing` [18].

**`log_min_duration_statement`** is the server threshold for logging the duration of completed statements (`-1` by default = disabled; `0` = log all) [19]. It is cheaper than `auto_explain`, but gives no plan.

Working order: `pg_stat_statements` → pick the top by `total_exec_time` → capture `EXPLAIN (ANALYZE, BUFFERS)` with representative parameters → if needed, enable `auto_explain` for a short time.

### 15. MVCC: why readers do not block writers

PostgreSQL's MVCC model provides the main guarantee: locks taken for reading do not conflict with locks for writing, so **a read never blocks a write, and a write never blocks a read**, and this holds even at the Serializable Snapshot Isolation level [20].

The mechanics live in the tuple header: `t_xmin` (XID of the inserting transaction), `t_xmax` (XID of the deleting transaction), `t_ctid` (the current TID of this or a newer version) [21]. To users they are visible as the system columns `xmin`, `xmax`, `ctid`; `ctid` is the physical location of a row version in the table [22].

Consequences to remember in code:

- `UPDATE` does not modify a row in place: it writes a new version and marks the old one as deleted. So an `UPDATE` is effectively `INSERT`+`DELETE` in terms of volume.
- Old versions become "dead tuples" and occupy space until vacuum removes them.
- `ctid` is **unstable**: it changes after `UPDATE`. You cannot use it as an identifier.

**HOT updates** are an optimization that kicks in under two conditions: the update does not change any indexed columns (BRIN indexes are an exception), and the page has free space for the new version. Then no new index entries are created, and old versions can be removed during ordinary `SELECT`s without waiting for vacuum [23].

To make HOT happen more often, set `fillfactor < 100` on the table: `INSERT` packs pages only up to the specified percentage, reserving the rest for updates on the same page; for tables that are never updated, full packing is better [30].

### 16. VACUUM: why, when, and why it falls behind

VACUUM is needed for four reasons: to reclaim/reuse space from updated and deleted rows,
to update the visibility map (speeding up index-only scans), to protect against wraparound, and — in the form
`VACUUM ANALYZE` or via autovacuum analyze — to refresh planner statistics [25].

Two forms [25][26]:

- **`VACUUM`** (plain) — runs concurrently with production; `SELECT`/`INSERT`/`UPDATE`/`DELETE` continue to work, only table definition changes are forbidden.
- **`VACUUM FULL`** — rewrites the table, requires an **`ACCESS EXCLUSIVE`** lock, i.e. fully blocks the table; it is used as an exception, not as a regular procedure.

Autovacuum triggers vacuum when the number of updated/deleted tuples exceeds a threshold:

```
vacuum threshold = autovacuum_vacuum_threshold + autovacuum_vacuum_scale_factor * reltuples
```

By default `autovacuum_vacuum_threshold = 50` and `autovacuum_vacuum_scale_factor = 0.2` (20% of the table) [27][25]. For a table of 100 million rows, that means 20 million dead rows before it even starts — often unacceptable, so for large tables `scale_factor` is lowered at the table level:

```sql
ALTER TABLE events SET (autovacuum_vacuum_scale_factor = 0.02,
                        autovacuum_vacuum_threshold = 5000);
```

**Why vacuum cannot remove dead rows.** It is not allowed to delete a version that could still be seen by even one old snapshot. When discussing wraparound, the documentation explicitly lists what to look for: old prepared transactions in `pg_prepared_xacts` (`age(transactionid)`), long-running open transactions in `pg_stat_activity` (`age(backend_xid)`/`age(backend_xmin)`), and old replication slots in `pg_replication_slots` (`age(xmin)`/`age(catalog_xmin)`) [25]. All three must be eliminated — commit/rollback, terminate the backend, drop the slot [25].

In application terms this means `idle in transaction` is not "almost nothing" but a blocker of cleanup. The `idle in transaction` state is defined as "the backend is in a transaction but not executing a query" [28]. The cause is `BEGIN` without `COMMIT`/`ROLLBACK`, a `database/sql` transaction forgotten in an error branch, or an application that "held a transaction while doing an HTTP call".

**Wraparound.** XID is a 32-bit counter; to keep old data from "getting lost" on overflow, old versions must be frozen. Age is tracked via table `relfrozenxid` and database `datfrozenxid` [25]:

```sql
SELECT datname, age(datfrozenxid) AS xid_age
FROM pg_database
ORDER BY xid_age DESC;
```

`age` is the number of transactions from the cutoff XID to the present [25]. As the limit approaches, the server stops issuing new XIDs: "database is not accepting commands that assign new transaction IDs to avoid wraparound data loss" — already-started transactions may continue, but new ones are read-only [25]. This is not a hypothetical scenario: that is precisely why monitoring `age(datfrozenxid)` is mandatory.

### 17. Bloat, REINDEX CONCURRENTLY, pg_repack

Causes of table bloat: bulk `UPDATE`/`DELETE`, autovacuum with too high a `scale_factor`, long transactions and slots (see above), `idle in transaction`.

Index bloat is treated with `REINDEX`; `REINDEX CONCURRENTLY` rebuilds an index without blocking writes [29]. It creates a temporary copy of the index (`_ccnew`), so it needs extra space and I/O, and for partitioned tables and indexes it cannot be run inside a transaction block [29].

`pg_repack` is an external tool that rewrites a table with minimal locking [36]; it is not part of core and must be installed separately.

### 18. Connections and pooling

PostgreSQL **spawns a separate process per connection**: the `postgres` server forks a new process, and the client then talks to that process [35]. `max_connections` limits the number of concurrent connections, and allocated resources — including shared memory — directly depend on it; the value can only be set at server start [33].

Hence: a connection is an expensive object (a process, memory, backend structures), and "let's allow 500 connections" is not a strategy.

**PgBouncer** holds client connections and reuses server connections. Modes [31][32]:

| Mode | When the server connection returns to the pool | What breaks |
|---|---|---|
| `session` (default) | after the client disconnects | nothing; all PostgreSQL features are supported [32] |
| `transaction` | after the transaction ends | `SET`/`RESET`, `LISTEN`, session advisory locks, `WITH HOLD` cursors, `PREPARE`/`DEALLOCATE`, `PRESERVE ROWS` temp tables — "Never" [32] |
| `statement` | after the statement | additionally, multi-statement transactions are forbidden [31] |

Defaults: `pool_mode = session`, `default_pool_size = 20` (server connections per user/database pair), `max_client_conn = 100` [31].

An important 2026 nuance: `max_prepared_statements` (default **200**) lets PgBouncer track protocol-level prepared statements in transaction/statement modes; setting it to `0` disables support [31]. In the compatibility table, "Protocol-level prepared plans" for transaction pooling is marked "Yes" with a footnote: `max_prepared_statements` must be set to a non-zero value [32]. SQL-level `PREPARE`/`DEALLOCATE` are still not supported [31][32].

**Why the pool should be small.** Each server connection is a process and memory [35][33]; with a large pool, contention for CPU and the buffer cache grows, while queue wait time remains anyway. The practical rule "pool = number of cores × 2–4" is empirical and **not verified** against primary sources; the safe part of the claim is that the total number of connections should be below `max_connections` with headroom.

### 19. pgxpool: parameters and arithmetic

`pgxpool.Config` (created via `ParseConfig`, fields modified directly) [34]:

| Field | Meaning | Default |
|---|---|---|
| `MaxConns` | maximum pool size | max(4, `runtime.NumCPU()`) |
| `MinConns` | minimum size | 0 |
| `MaxConnLifetime` | connection lifetime since creation | 1 hour |
| `MaxConnLifetimeJitter` | random spread added to `MaxConnLifetime` so connections are not recreated simultaneously | 0 |
| `MaxConnIdleTime` | how long a connection may be idle before a health check closes it | 30 minutes |
| `HealthCheckPeriod` | health check period for idle connections | 1 minute |

`MinConns` does not guarantee the pool never drops below it: after a connection closes, the pool can fall below the minimum until the health check creates new ones [34].

Arithmetic you should be able to do in an interview:

```
server_connections ≈ instances × MaxConns + migrations + admin/monitoring
server_connections < max_connections - superuser_reserved_connections
```

If 8 application pods with `MaxConns=25` connect directly to Postgres, that is 200 connections, already comparable to the default `max_connections=100` [33]. With PgBouncer in transaction mode, the application's `MaxConns` can be small (5–10), while server connections are `default_pool_size × number of pairs` [31]. Regardless of the pool, server-side `statement_timeout` remains the last safeguard against queries without deadlines [40].

## SQL examples

```sql
-- 1. An index for a specific query: equality → range → sorting.
CREATE INDEX CONCURRENTLY orders_tenant_created_idx
    ON orders (tenant_id, created_at DESC)
    INCLUDE (total)
    WHERE deleted_at IS NULL;

-- 2. Expression + partial: case-insensitive lookup only for live users.
CREATE UNIQUE INDEX users_email_lower_uniq
    ON users (lower(email))
    WHERE deleted_at IS NULL;

-- 3. GIN for JSONB.
CREATE INDEX events_payload_gin ON events USING gin (payload jsonb_path_ops);

-- 4. GIN for a tags array.
CREATE INDEX posts_tags_gin ON posts USING gin (tags);

-- 5. BRIN for a time-correlated column in a huge table.
CREATE INDEX metrics_ts_brin ON metrics USING brin (ts) WITH (pages_per_range = 64);
```

```sql
-- 6. Maintenance: plain VACUUM with statistics update.
VACUUM (ANALYZE, VERBOSE) orders;

-- Autovacuum threshold for a large table and index rebuild without blocking writes.
ALTER TABLE events SET (autovacuum_vacuum_scale_factor = 0.02);
REINDEX INDEX CONCURRENTLY events_payload_gin;
```

```sql
-- Plan: read bottom-up, compare actual rows vs rows and check Buffers.
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, total, created_at
FROM orders
WHERE tenant_id = 42 AND deleted_at IS NULL
ORDER BY created_at DESC
LIMIT 20;
```

A typical "bad" output (numbers are illustrative) — here the index is built on `(tenant_id, created_at)` **without** the `deleted_at IS NULL` predicate:

```
Limit  (cost=0.43..812.10 rows=20 width=32) (actual time=0.050..95.221 rows=20 loops=1)
  ->  Index Scan using orders_tenant_idx on orders
        (cost=0.43..40521.00 rows=1000 width=32) (actual time=0.047..95.210 rows=20 loops=1)
        Filter: (deleted_at IS NULL)
        Rows Removed by Filter: 48000
        Buffers: shared hit=120 read=3980
```

What this shows: `Rows Removed by Filter: 48000` with a final `rows=20` means the predicate filters out almost everything — most rows are soft-deleted, but the index still pulls them from the heap. The estimate `rows=1000` versus the actual 20 says the planner has a poor idea of the selectivity of `deleted_at IS NULL`. The fix is a partial index `WHERE deleted_at IS NULL` (see §6) and/or `ANALYZE`. `Buffers: read=3980` means reads from disk, not from cache.

```sql
-- Who is holding an old snapshot and blocking vacuum.
SELECT pid, state, xact_start, now() - xact_start AS tx_age, left(query, 60)
FROM pg_stat_activity
WHERE state <> 'idle'
ORDER BY xact_start
LIMIT 10;

-- Freeze age.
SELECT datname, age(datfrozenxid) FROM pg_database ORDER BY 2 DESC;

-- Table and index sizes.
SELECT relname,
       pg_size_pretty(pg_total_relation_size(oid)) AS total,
       pg_size_pretty(pg_indexes_size(oid))        AS indexes
FROM pg_class WHERE relkind = 'r'
ORDER BY pg_total_relation_size(oid) DESC LIMIT 10;
```

## Go example (pgx/v5)

```go
package postgres

import (
	"context"
	"fmt"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
)

type Config struct {
	DSN             string
	MaxConns        int32
	MinConns        int32
	MaxConnLifetime time.Duration
	MaxConnIdleTime time.Duration
}

// NewPool builds the pool and verifies that the database actually responds.
func NewPool(ctx context.Context, cfg Config, appInstances int32) (*pgxpool.Pool, error) {
	pc, err := pgxpool.ParseConfig(cfg.DSN)
	if err != nil {
		return nil, fmt.Errorf("parse dsn: %w", err)
	}

	pc.MaxConns = cfg.MaxConns
	pc.MinConns = cfg.MinConns
	pc.MaxConnLifetime = cfg.MaxConnLifetime
	// Jitter so that all connections are not recreated in the same second.
	pc.MaxConnLifetimeJitter = cfg.MaxConnLifetime / 10
	pc.MaxConnIdleTime = cfg.MaxConnIdleTime
	pc.HealthCheckPeriod = time.Minute

	// Arithmetic: instances * MaxConns must be well below max_connections.
	if total := appInstances * pc.MaxConns; total > 80 {
		return nil, fmt.Errorf("pool budget too high: %d connections", total)
	}

	pool, err := pgxpool.NewWithConfig(ctx, pc)
	if err != nil {
		return nil, fmt.Errorf("create pool: %w", err)
	}

	// Without Ping, the application will only learn about an unavailable database on the first query.
	pingCtx, cancel := context.WithTimeout(ctx, 3*time.Second)
	defer cancel()
	if err := pool.Ping(pingCtx); err != nil {
		pool.Close()
		return nil, fmt.Errorf("ping: %w", err)
	}
	return pool, nil
}

// ListOrders — note: the context comes from the caller and is wrapped with a deadline.
func ListOrders(ctx context.Context, pool *pgxpool.Pool, tenantID int64, limit int32) ([]Order, error) {
	ctx, cancel := context.WithTimeout(ctx, 2*time.Second)
	defer cancel()

	const q = `
		SELECT id, total, created_at
		FROM orders
		WHERE tenant_id = $1 AND deleted_at IS NULL
		ORDER BY created_at DESC
		LIMIT $2`

	rows, err := pool.Query(ctx, q, tenantID, limit)
	if err != nil {
		return nil, fmt.Errorf("query orders: %w", err)
	}
	defer rows.Close()

	orders, err := pgx.CollectRows(rows, pgx.RowToStructByPos[Order])
	if err != nil {
		return nil, fmt.Errorf("collect orders: %w", err)
	}
	if err := rows.Err(); err != nil {
		return nil, fmt.Errorf("rows: %w", err)
	}
	return orders, nil
}

type Order struct {
	ID        int64
	Total     int64
	CreatedAt time.Time
}

// PoolStats is worth exposing as metrics: waiting in Acquire is an early sign of degradation.
func PoolStats(pool *pgxpool.Pool) (acquired, idle, max int32) {
	s := pool.Stat()
	return s.AcquiredConns(), s.IdleConns(), s.MaxConns()
}

var ErrNoRows = pgx.ErrNoRows
```

`AcquiredConns()`, `IdleConns()`, `MaxConns()`, `AcquireCount()`, `EmptyAcquireCount()` are methods on the pool statistics snapshot [34]. `EmptyAcquireWaitTime()` appeared in v5.7.3 and shows the total wait time due to an empty pool [34].

## Pitfalls

1. **OFFSET pagination.** `OFFSET 100000 LIMIT 20` forces the server to read and discard 100000 rows. Keyset pagination on `(created_at, id)` uses an index and costs the same on any page.
2. **No index on an FK column.** Deleting a parent turns into a Seq Scan of the child table; in production this looks like "deleting a single record took 4 seconds".
3. **A function on an indexed column.** `WHERE lower(email) = $1` does not use an index on `email`; you need an expression index with exactly the same expression [4].
4. **`LIKE '%x%'`** cannot use a regular B-tree: you need a trigram GIN or GiST index from the `pg_trgm` extension [42].
5. **`SELECT *`** breaks index-only scan and pulls TOAST columns; in addition, `ALTER TABLE` changes the number of columns, which breaks cached plans [41].
6. **Over-indexing.** Every extra index slows writes and increases bloat; an `UPDATE` touching an indexed column loses HOT [23].
7. **Long transactions from Go.** A transaction held open during an HTTP call keeps a snapshot and blocks vacuum [25]; it also holds a pool connection.
8. **Connection leaks.** `pool.Acquire` without `Release`, `rows` without `Close`, `tx` without `Rollback` — the pool is exhausted and the application hangs on `Acquire` with no error.
9. **`VACUUM FULL` "to tidy up".** It locks the table `ACCESS EXCLUSIVE` [25]; in production that is an outage.
10. **Believing in `enable_seqscan=off`.** It does not forbid Seq Scan, it distorts cost [14]; you must not make decisions based on it.

## Practice (4–6 exercises)

1. **Read a plan.** Take a table with 1–5 million rows (generate it with `generate_series`). Build a query with `WHERE a=$1 AND b BETWEEN ... ORDER BY c LIMIT 20`. Capture `EXPLAIN (ANALYZE, BUFFERS)` before any index, after `(a)`, after `(a,b)`, and after `(a,b,c)`. Explain the difference in `Buffers` and `actual rows`.
2. **Index-only scan.** Create `(tenant_id) INCLUDE (total)`, run the query, and look at `Heap Fetches`. Then run `VACUUM` on the table and compare. Explain the role of the visibility map [6][24].
3. **Partial index.** For a table with `deleted_at`, compare the size and plan of a full index and a partial one `WHERE deleted_at IS NULL`. Verify that a query without the predicate does not use the partial index.
4. **Find misestimation.** Create two correlated columns (`city`, `region`), gather statistics, and find a query whose estimate differs from the actual by a factor of 100. Add `CREATE STATISTICS ... (dependencies)` and repeat `ANALYZE` [15].
5. **Bloat and vacuum.** In a loop, make 100k `UPDATE`s of the same row in an open transaction; in parallel, check `pg_stat_activity` and the growth of the table size. Close the transaction, wait for autovacuum, and check `pg_stat_user_tables.n_dead_tup`.
6. **Pool.** Configure `pgxpool` with `MaxConns=5` and run 200 concurrent queries of 200 ms each. Capture `pool.Stat()` and explain why throughput does not grow when `MaxConns` is raised to 200.

## Self-check checklist

- [ ] I can draw a B-tree page and explain what `ctid` is and why index-only scan depends on the visibility map.
- [ ] I can explain leftmost prefix and list which queries `(a,b,c)` serves and which it does not.
- [ ] I know when `INCLUDE` helps and when it is just "the index got fatter".
- [ ] I can tell a partial index from an expression index and know the applicability condition of each.
- [ ] I can choose between B-tree, GIN, GiST, BRIN, and hash without hints.
- [ ] I read `EXPLAIN (ANALYZE, BUFFERS)` bottom-up and spot misestimation from `actual rows` vs `rows`.
- [ ] I can explain why the estimated `rows` with `loops > 1` cannot be compared directly to `actual rows`.
- [ ] I know why `ANALYZE` is needed after a bulk load and when extended statistics are needed.
- [ ] I can explain MVCC through `xmin`/`xmax`/`ctid` and why readers do not block writers.
- [ ] I can name three reasons why vacuum does not delete dead rows and where to look for them.
- [ ] I know the autovacuum threshold formula and why 20% on a large table is bad.
- [ ] I understand what `age(datfrozenxid)` is and why wraparound is dangerous.
- [ ] I can distinguish `VACUUM` from `VACUUM FULL` by their locks.
- [ ] I can explain why process-per-connection makes large pools harmful.
- [ ] I know the limitations of PgBouncer's transaction mode and the role of `max_prepared_statements`.
- [ ] I can calculate the connection budget: instances × MaxConns + service connections < `max_connections`.

## Sources

1. PostgreSQL 19 Documentation — Indexes: Introduction. https://www.postgresql.org/docs/current/indexes-intro.html
2. PostgreSQL 19 Documentation — B-Tree Indexes (Implementation, structure). https://www.postgresql.org/docs/current/btree.html
3. PostgreSQL 19 Documentation — Multicolumn Indexes. https://www.postgresql.org/docs/current/indexes-multicolumn.html
4. PostgreSQL 19 Documentation — Indexes on Expressions. https://www.postgresql.org/docs/current/indexes-expressional.html
5. PostgreSQL 19 Documentation — Partial Indexes. https://www.postgresql.org/docs/current/indexes-partial.html
6. PostgreSQL 19 Documentation — Index-Only Scans and Covering Indexes. https://www.postgresql.org/docs/current/indexes-index-only-scans.html
7. PostgreSQL 19 Documentation — GIN Indexes. https://www.postgresql.org/docs/current/gin.html
8. PostgreSQL 19 Documentation — JSON Types (containment). https://www.postgresql.org/docs/current/datatype-json.html
9. PostgreSQL 19 Documentation — GiST Indexes. https://www.postgresql.org/docs/current/gist.html
10. PostgreSQL 19 Documentation — BRIN Indexes. https://www.postgresql.org/docs/current/brin.html
11. PostgreSQL 19 Documentation — Hash Indexes. https://www.postgresql.org/docs/current/hash-index.html
12. PostgreSQL 19 Documentation — CREATE INDEX. https://www.postgresql.org/docs/current/sql-createindex.html
13. PostgreSQL 19 Documentation — Using EXPLAIN. https://www.postgresql.org/docs/current/using-explain.html
14. PostgreSQL 19 Documentation — Query Planning (enable_seqscan). https://www.postgresql.org/docs/current/runtime-config-query.html
15. PostgreSQL 19 Documentation — Statistics Used by the Planner. https://www.postgresql.org/docs/current/planner-stats.html
16. PostgreSQL 19 Documentation — ANALYZE. https://www.postgresql.org/docs/current/sql-analyze.html
17. PostgreSQL 19 Documentation — pg_stat_statements. https://www.postgresql.org/docs/current/pgstatstatements.html
18. PostgreSQL 19 Documentation — auto_explain. https://www.postgresql.org/docs/current/auto-explain.html
19. PostgreSQL 19 Documentation — Error Reporting and Logging (log_min_duration_statement). https://www.postgresql.org/docs/current/runtime-config-logging.html
20. PostgreSQL 19 Documentation — Concurrency Control: Introduction (MVCC). https://www.postgresql.org/docs/current/mvcc-intro.html
21. PostgreSQL 19 Documentation — Database Page Layout (tuple header). https://www.postgresql.org/docs/current/storage-page-layout.html
22. PostgreSQL 19 Documentation — System Columns. https://www.postgresql.org/docs/current/ddl-system-columns.html
23. PostgreSQL 19 Documentation — Heap-Only Tuples (HOT). https://www.postgresql.org/docs/current/storage-hot.html
24. PostgreSQL 19 Documentation — Visibility Map. https://www.postgresql.org/docs/current/storage-vm.html
25. PostgreSQL 19 Documentation — Routine Vacuuming. https://www.postgresql.org/docs/current/routine-vacuuming.html
26. PostgreSQL 19 Documentation — VACUUM. https://www.postgresql.org/docs/current/sql-vacuum.html
27. PostgreSQL 19 Documentation — Autovacuum Parameters. https://www.postgresql.org/docs/current/runtime-config-autovacuum.html
28. PostgreSQL 19 Documentation — Monitoring Stats (pg_stat_activity, pg_stat_user_indexes). https://www.postgresql.org/docs/current/monitoring-stats.html
29. PostgreSQL 19 Documentation — REINDEX. https://www.postgresql.org/docs/current/sql-reindex.html
30. PostgreSQL 19 Documentation — CREATE TABLE (fillfactor). https://www.postgresql.org/docs/current/sql-createtable.html
31. PgBouncer Documentation — Configuration. https://www.pgbouncer.org/config.html
32. PgBouncer Documentation — Features (SQL feature map for pooling modes). https://www.pgbouncer.org/features.html
33. PostgreSQL 19 Documentation — Connections and Authentication (max_connections). https://www.postgresql.org/docs/current/runtime-config-connection.html
34. pgx v5 — pgxpool package documentation. https://pkg.go.dev/github.com/jackc/pgx/v5/pgxpool
35. PostgreSQL 19 Documentation — Architectural Fundamentals (process per connection). https://www.postgresql.org/docs/current/tutorial-arch.html
36. pg_repack. https://reorg.github.io/pg_repack/
37. PostgreSQL 19 Documentation — Indexes and ORDER BY. https://www.postgresql.org/docs/current/indexes-ordering.html
38. PostgreSQL 19 Documentation — Constraints (unique index creation). https://www.postgresql.org/docs/current/ddl-constraints.html
39. PostgreSQL 19 Documentation — Parallel Plans. https://www.postgresql.org/docs/current/parallel-plans.html
40. PostgreSQL 19 Documentation — Client Connection Defaults (statement_timeout). https://www.postgresql.org/docs/current/runtime-config-client.html
41. pgx v5 — package documentation (QueryExecMode and plan caching). https://pkg.go.dev/github.com/jackc/pgx/v5
42. PostgreSQL 19 Documentation — pg_trgm (trigram GIN/GiST). https://www.postgresql.org/docs/current/pgtrgm.html
