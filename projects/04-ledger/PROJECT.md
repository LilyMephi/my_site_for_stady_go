# Project 04 — Ledger: Fintech Core

> Part of the Middle Go course. Course mission: [MISSION.md](../../MISSION.md).
> Briefing: [lesson 0004](../../lessons/0004-project-ledger.html).
> **Level:** middle+ · **Time:** 50–60 h · **Prerequisites:** projects 01–02 (SQL, transactions, Kafka, tests).
> **Stack:** Go 1.27 · PostgreSQL 19 · pgx v5.11 · Kafka · ClickHouse · Redis.

## Application Skeleton

### 1. Overview and Scope

Ledger is a fintech core built on double-entry bookkeeping. Money moves only as balanced entries: every transfer creates at least two entries whose amounts sum to zero per currency, and each account's `balance_minor` always equals the sum of its entries. Transfers are idempotent via an `Idempotency-Key` and run under `SERIALIZABLE` isolation with retry on serialization failures. The system never creates money out of thin air — system accounts (`external`, `equity`, `suspense`) are seeded by migration, and deferred triggers enforce the invariants at COMMIT, not only in tests.

The theory supports milestones M0–M6:

- **M0 (schema + infrastructure):** PostgreSQL (+ Kafka/ClickHouse for later), migrations for `accounts`, `ledger_transactions`, `entries`, `transfers`, `idempotency_keys`; deferred triggers; `money` package.
- **M1 (accounts + double-entry):** create account, deposit from external, opening entry (equity/external → user), forbid negative balance, trial balance.
- **M2 (transfers + idempotency):** `POST /transfers` with `Idempotency-Key`; replay returns stored `201`; `in_progress` → `409` + `Retry-After`.
- **M3 (isolation + concurrency):** `SERIALIZABLE` + retry on `40001`, deterministic lock order, advisory locks, write-skew/deadlock tests.
- **M4 (antifraud + events):** velocity rules (Redis), hold for review, outbox → Kafka `transfer.posted`.
- **M5 (reconciliation + analytics):** provider settlement file import, matching, ClickHouse, audit log, reconciliation job.
- **M6 (tests + docs):** property-based tests, fuzzing, chaos test (`kill -9` mid-transaction), README, runbook.

Key terms and mental model:

- **Double-entry:** every `ledger_transaction` carries `entries` whose `amount_minor` sum to `0` per currency (enforced by a deferred trigger at COMMIT). Money is never created or destroyed — it only moves between accounts.
- **Money is `int64` minor units:** `price`/`amount` stored in cents/kopecks, never `float64`. FX uses rational rates (`rateNum/rateDen`) with rounding half-even once at conversion.
- **Idempotency claim model:** `idempotency_keys` unique on `(client_id, key)`; key reserved before the business write; same key+same body → replay stored `201`; same key+different body → `409`; `in_progress` → `409` + `Retry-After`.
- **Serializable + retry:** transfers run in a single `SERIALIZABLE` transaction; on `40001` (serialization failure) the entire transaction is retried with backoff + jitter. Locks are acquired in deterministic order (smaller `account_id` first) to avoid deadlocks.
- **Immutable entries:** `entries` cannot be `UPDATE`/`DELETE`d (trigger + revoked privileges); corrections are compensating entries referencing the original via `ref_tx_id`.

### 2. Textual Explanation of How It Works

**Account creation and deposit.** `POST /accounts` creates an account (kind `user`|`external`|`suspense`, `account_type` asset|liability|equity|revenue|expense, currency). A deposit is a transfer from the `external` system account to the user account: `external −X`, `user +X`. An opening entry (`equity`/`external` → `user`) records the initial balance. Money never appears from nowhere — every credit has a matching debit.

**Transfer.** `POST /transfers` with `{client_id, entries:[{account_id, amount_minor, currency}], idempotency_key}`. The handler validates the idempotency key (reserve it first), opens one `SERIALIZABLE` transaction, acquires row locks on the involved accounts in deterministic order (smaller `account_id` first), checks balances (`balance_minor >= amount` for debits), writes `entries` (sum = 0 per currency) and a `transfers` row, then commits. Deferred triggers at COMMIT verify `sum(entries)=0` per currency and `balance=sum(entries)` per account; any violation aborts the transaction.

**Idempotency.** Before the business write, the handler inserts into `idempotency_keys` with `(client_id, key)`, a body hash, status `in_progress`. `ON CONFLICT (client_id, key) DO NOTHING RETURNING key` — if the key exists, the handler replays the stored response code/body (`201` for a completed same-body request). Same key + different body hash → `409`. `in_progress` and not expired → `409` + `Retry-After` (the caller retries instead of executing in parallel). `failed`/`expired` → the new caller takes over and re-executes.

**Compensation.** A refund/chargeback/reversal is a new `ledger_transaction` referencing the original via `ref_tx_id`, with reversing entries. Entries are never `UPDATE`d — immutability is enforced by trigger, so history is append-only.

**Isolation and concurrency.** `SERIALIZABLE` prevents write skew but aborts on `40001`; the entire transaction retries. `pg_advisory_xact_lock(least(a,b), greatest(a,b))` can serialize on a business key and is released on commit/rollback. Deadlocks (`40P01`) retry with backoff.

**Outbox (M4+).** `transfer.posted` events are written to an outbox table in the same transaction as the entries; a relay publishes them to Kafka; an idempotent consumer suppresses duplicates. At-least-once Kafka + idempotent consumer = exactly-once effect.

**Connectivity (skeleton).** `/healthz` → `200` when alive (no DB touch). `/readyz` → `200` when `pool.Ping()` succeeds and deferred triggers exist; `503` otherwise. Graceful shutdown on `SIGTERM`/`SIGINT`: readiness down, drain ≤ 10 s, close pool, exit 0.

### 3. Implementation Guide

Implement in this order:

1. **M0 scaffold.** `go mod init`, create `cmd/ledger/main.go`, `internal/`, `migrations/`, `docker-compose.yml`, `Makefile`, `.env.example`. PostgreSQL 19. Migrations: `accounts` (chart of accounts), `ledger_transactions`, `entries`, `transfers`, `idempotency_keys`. Deferred triggers migration: entry immutability, tx balanced (`sum=0`), account balance (`balance=sum`).
2. **M1 money package.** `internal/money/` — `Money{AmountMinor int64, Currency string, Exponent int8}`; overflow-checked `Add`; `ValidateEntries`; FX rational rate (`rateNum/rateDen`); rounding half-even once. Tests for overflow, currencies, FX rounding.
3. **M1 accounts + double-entry.** Repo methods for accounts/entries/transfers. Create account; deposit from `external`; opening entry. Forbid negative balance (`UPDATE ... WHERE balance_minor >= $1`). Trial balance query: `sum(balance_minor) = 0`.
4. **M2 transfers + idempotency.** `POST /transfers` with `Idempotency-Key`; `idempotency_keys` unique + body hash; replay returns stored `201`; different hash → `409`; `in_progress` → `409` + `Retry-After`; TTL + background key cleanup.
5. **M3 isolation + concurrency.** Transfer under `SERIALIZABLE` + retry on `40001` (entire transaction). Deterministic lock order (smaller `account_id` first). `pg_advisory_xact_lock` for a business key. Write-skew test: two transfers from different accounts of a client. Deadlock + retry test.
6. **M4 antifraud + events.** Velocity rules (Redis), amount threshold, risk score 0–100. Hold for manual review (`pending` without entries). Fail-closed with queue; alert when rule engine unavailable. Outbox → Kafka `transfer.posted` in the same transaction as entries; idempotent notification consumer.
7. **M5 reconciliation + analytics.** Import provider settlement file (CSV/JSON). Matching by `(provider_ref, amount, currency)`; report missing/extra/mismatch. ClickHouse table with dedup by `event_id` and batch insertion. Audit log: who/what/when/`request_id`; no PII. Daily reconciliation job + alert.
8. **M6 tests + docs.** Property-based tests (`testing/quick`) for invariants (compensation returns balance to zero). Fuzz testing for amount/currency parser. Chaos: `kill -9` mid-transaction; check convergence after restart. README + runbook.

**Minimal runnable example (transfer under SERIALIZABLE with retry):**

```go
func (s *Service) Transfer(ctx context.Context, in TransferIn) (TransferOut, error) {
	var out TransferOut
	err := s.repo.WithTx(ctx, sql.TxOptions{IsoLevel: sql.LevelSerializable}, func(tx *pgx.Tx) error {
		// deterministic lock order: smaller account_id first
		ids := sortedUniqueAccountIDs(in.Entries)
		for _, id := range ids {
			if err := tx.QueryRow(ctx, `SELECT 1 FROM accounts WHERE id = $1 FOR UPDATE`, id).Scan(&dummy); err != nil {
				return err
			}
		}
		// balance check + write entries + transfers row
		// ...
		return nil
	})
	if err != nil {
		if pgxerr := &pgconn.PgError{}; errors.As(err, &pgxerr) && pgxerr.Code == "40001" {
			// retry the entire transaction with backoff
		}
		return out, err
	}
	return out, nil
}
```

*What it does:* runs a transfer in one `SERIALIZABLE` transaction with deterministic lock order; retries the whole transaction on `40001`.
*Where it belongs:* `internal/transfer/transfer.go`.
*Verify after implementing:* `go test -race` transfer test; two concurrent conflicting transfers → one retries and both preserve `sum(entries)=0`.

### 4. Rules, Contracts, and Correctness Requirements

| Rule / contract | What it means | Why it exists | Who enforces it | Violated → | Verification |
|---|---|---|---|---|---|
| Double-entry balance | `sum(entries.amount_minor) = 0` per ledger transaction per currency | Money is conserved | Deferred trigger at COMMIT | Unbalanced tx → transaction aborts | Insert one side only → fails at COMMIT |
| Account balance | `accounts.balance_minor = sum(entries.amount_minor)` per account | Balance reflects history | Deferred trigger | Balance mismatch → abort | `balance` vs `sum(entries)` after N ops |
| Immutable entries | `entries` forbid `UPDATE`/`DELETE` (trigger + privileges) | Append-only audit history | DB trigger/privileges | `UPDATE entries` → error | Attempt UPDATE → permission/trigger error |
| Money type | `int64` minor units only; no `float64`; currencies not mixed without FX | Avoid float rounding | `money` package + handler | `float64` → rounding errors | No `float64` in money paths |
| FX | Rational rate `rateNum/rateDen`; rounding half-even once at conversion; rate fixed per operation | Predictable conversion | Service | Float rate / double rounding | Assert rounding matches half-even |
| Idempotency | `idempotency_keys` unique `(client_id, key)`; reserved before write; replay stored `201`; diff body → `409`; `in_progress` → `409` + `Retry-After` | Safe retries | Service + DB unique | Duplicate transfer → money created | 100 parallel identical requests → one transfer |
| Serializability | Transfer in one `SERIALIZABLE` tx; retry entire tx on `40001` | Prevent write skew / lost updates | DB + service retry | Write skew → inconsistent balances | Write-skew test detects violation |
| Deterministic locks | `SELECT ... FOR UPDATE` on accounts ordered by `account_id`; or `pg_advisory_xact_lock(least, greatest)` | Avoid deadlocks | Service | Deadlock → `40P01` | Two concurrent transfers → no permanent deadlock |
| Idempotency TTL | 24 h TTL on `idempotency_keys`; batch cleanup; **never** TTL on `transfers` (eternal journal) | Reclaim keys; keep journal | Background job | Stale keys block retries | Expired key → takeover allowed |
| HTTP codes | `400`/`422` validation; `409` conflict/idempotency; `201` created | Consistent API | Handler | Wrong status → test failure | Status-code assertions |
| Error body | RFC 9457 Problem Details `{type, title, status, detail, instance}` | Machine-readable errors | Handler | Missing type → client confusion | Assert Problem Details format |

### 5. Pitfalls, Edge Cases, and Failure Modes

- **Money created out of thin air.** A transfer that credits an account without a matching debit violates conservation. *Prevention:* deferred trigger `sum(entries)=0` at COMMIT aborts unbalanced transactions. *Test:* insert one side only → fails at COMMIT.
- **Write skew.** Two transfers read the same balance, both decide "sufficient funds", both commit → overdraft. `Read Committed` and `Repeatable Read` allow this. *Prevention:* `SERIALIZABLE` + retry on `40001`. *Test:* concurrent transfers from shared-limit accounts → one aborts and retries.
- **Lost update on retry.** Retrying only part of a transaction after `40001` re-applies partial effects. *Prevention:* retry the **entire** transaction. *Test:* retry logic re-runs all statements.
- **Deadlock.** Two transfers lock accounts in opposite order → `40P01`. *Prevention:* deterministic lock order (smaller `account_id` first) or advisory locks. *Test:* reverse-order transfers → deadlock detected and retried.
- **Duplicate transfer on client retry.** Client retries `POST /transfers` after a network timeout. *Prevention:* idempotency key reserved before the write; same key+same body replays `201`. *Test:* 100 parallel identical requests → one transfer.
- **Same key, different body.** Replaying a different payload under the same key would silently apply the wrong transfer. *Prevention:* store body hash; mismatch → `409`. *Test:* same key, different body → `409`.
- **`in_progress` blocks forever.** A crashed transfer leaves `in_progress`; new callers get `409` + `Retry-After`. *Prevention:* TTL 24 h; expired `in_progress` → takeover. *Test:* expired key → new caller executes.
- **Negative balance.** A debit that overdraws an account. *Prevention:* conditional `UPDATE ... WHERE balance_minor >= $1`; 0 rows → reject. *Test:* overdraft attempt → error, balance unchanged.
- **NULL handling.** `owner_id` nullable; `assignee`-like columns nullable. Queries must handle NULL. *Prevention:* explicit NULL handling in SQL and Go. *Test:* queries with NULL values return correct results.
- **Chaos mid-transaction.** `kill -9` during a transfer leaves the DB in some state. *Prevention:* PostgreSQL WAL/atomicity → either fully committed or fully rolled back; triggers re-validate on recovery. *Test:* kill -9 mid-transaction → invariants hold after restart.
- **Reconciliation mismatch.** Provider's settlement file disagrees with internal ledger. *Prevention:* report missing/extra/mismatch rather than silently fixing. *Test:* artificial discrepancy → appears in report.

### 6. Verification and Acceptance Mapping

| Milestone | Theory section that supports it | Concrete checks |
|---|---|---|
| M0 Schema + infra | §1 Overview, §3 Implementation (M0), §4 Double-entry/immutability | Migrations from scratch; checker finds artificially broken balance fails at COMMIT; `money` tests pass |
| M1 Accounts + double-entry | §2 Account/deposit, §4 Double-entry/balance | Create account; deposit external→user; opening entry; trial balance `sum=0`; 1000 random ops → invariants hold |
| M2 Transfers + idempotency | §2 Transfer/idempotency, §4 Idempotency | `POST /transfers` with key → `201`; replay same key → stored `201`; 100 parallel → one transfer; balance intact |
| M3 Isolation + concurrency | §2 Isolation, §4 Serializability/deterministic locks | `SERIALIZABLE` + retry on `40001`; write-skew test; deadlock + retry test; no lost updates under load |
| M4 Antifraud + events | §2 Outbox/antifraud, §4 Idempotency/DLQ | Burst of fast transfers → hold; `transfer.posted` published atomically with entries (outbox); idempotent consumer |
| M5 Reconciliation + analytics | §2 Reconciliation, §4 Error body | Artificial discrepancy → report shows missing/extra/mismatch; audit log reconstructs history; no PII in logs |
| M6 Tests + docs | §7 Test Coverage, §8 Additional material | Property-based + fuzz + chaos tests pass; invariants hold after `kill -9`; runbook describes discrepancy actions |

### 7. Test Coverage and Test Rewrite Requirements

**Test strategy.** Every skeleton component and milestone has corresponding tests. Tests are part of acceptance.

**What to test and why:**

- **Unit tests:** `money` package (overflow, currencies, FX rounding), validation, entry balancing. *Why:* fast, deterministic, covers every branch of money logic.
- **Service unit tests (table-driven):** transfer outcomes, idempotency states, optimistic/serializable conflict results. *Why:* business-rule correctness without a DB.
- **Handler tests with `httptest`:** status codes (`201`, `400`, `409`, `422`), RFC 9457 error bodies, idempotency replay. *Why:* proves the HTTP contract.
- **Integration tests with real PostgreSQL:** migrations from scratch, repository methods, transactions, FK constraints, deferred triggers, `sum(entries)=0`. *Why:* catches schema/trigger/SQL issues unit tests miss.
- **End-to-end tests:** `POST /transfers` → DB → trial balance; compensation → balance returns to zero. *Why:* verifies the complete money flow.
- **Negative tests:** overdraft, invalid currency, same key/different body, `in_progress` → `409`, foreign account → `404`.
- **Boundary/edge cases:** `amount_minor = 0` (CHECK `<> 0`), max `int64` overflow, JPY exponent 0 vs KWD exponent 3, NULL `owner_id`, future timestamps.
- **Failure scenarios:** DB unavailable, `kill -9` mid-transaction (chaos), deadlock `40P01`, serialization `40001`, graceful shutdown.
- **Concurrency tests:** parallel transfers, `-race`, optimistic/pessimistic locking, idempotency under 100 parallel identical requests.
- **Observability assertions:** `request_id` in logs; no PII; `transfer_retries_total` metric.

**Runnable test examples:**

```go
// Idempotency: 100 parallel identical transfers → one transfer
func TestTransferIdempotentConcurrent(t *testing.T) {
	in := TransferIn{ClientID: 1, Entries: []Entry{{AccountID: 10, AmountMinor: -100}, {AccountID: 20, AmountMinor: 100}}}
	key := "idem-key-1"
	var wg sync.WaitGroup
	errCh := make(chan error, 100)
	for i := 0; i < 100; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			_, err := svc.Transfer(context.Background(), in, key)
			errCh <- err
		}()
	}
	wg.Close()
	// count transfers for this client
	var n int
	db.QueryRow(ctx, `SELECT count(*) FROM transfers WHERE client_id = $1 AND ...`, 1).Scan(&n)
	if n != 1 {
		t.Fatalf("expected 1 transfer, got %d", n)
	}
}
```

*Run:* `go test -race -count=1 ./internal/transfer/...`

```go
// Deferred trigger: unbalanced insert fails at COMMIT
func TestUnbalancedRejected(t *testing.T) {
	tx, _ := db.Begin(ctx)
	_, err := tx.Exec(ctx, `INSERT INTO entries (tx_id, account_id, amount_minor, currency) VALUES ($1, $2, $3, 'USD')`,
		txID, acctA, +100) // only one side → sum != 0
	if err != nil { tx.Rollback(ctx); t.Fatal(err) }
	err = tx.Commit(ctx)
	if err == nil {
		t.Fatal("expected commit to fail: unbalanced entries")
	}
	tx.Rollback(ctx)
}
```

*Run:* `go test -race -count=1 ./internal/repo/...`

**Test environment:** testcontainers PostgreSQL; env vars `DATABASE_URL`, `POSTGRES_PASSWORD`; fixtures loaded in `TestMain`; cleanup via `t.Cleanup`; deterministic assertions (fixed timestamps, seeded system accounts).

**Run commands:**

```bash
make test              # go test -race -count=1 ./...
make test-unit         # go test -race -count=1 ./internal/...
make test-integration  # go test -race -count=1 -tags=integration ./...
make test-race         # go test -race -count=1 ./...
make cover             # go test -coverprofile=coverage.out ./... && go tool cover -func=coverage.out
```

**Minimum coverage:** service + repo packages ≥ 70%. Coverage proves exercised lines, not correctness — pair with behavior assertions (especially invariant checks).

### 8. Additional Useful Material

**Checklist before marking a milestone done:**
- [ ] All acceptance items checked off.
- [ ] `sum(entries)=0` and `balance=sum(entries)` verified by trigger, not only tests.
- [ ] `money` only `int64` minor units; no `float64`.
- [ ] Idempotency tested under 100 parallel requests.
- [ ] `SERIALIZABLE` + retry; deadlocks handled.
- [ ] No secrets in repo; `request_id` in logs, no PII.

**Debugging tips and tools:**
- `pg_isready -d "$DATABASE_URL"` — DB reachability.
- `EXPLAIN (ANALYZE, BUFFERS)` — slow query diagnosis.
- `\df` in psql — verify deferred triggers exist.
- `SELECT sum(amount_minor) FROM entries GROUP BY tx_id HAVING sum <> 0` — find unbalanced transactions.
- `docker compose logs` — container output.
- `go test -race -v` — race detection.

**Production considerations and trade-offs:**
- `SERIALIZABLE` prevents write skew but aborts more often under contention; retry budget is essential.
- Deferred triggers enforce invariants at COMMIT even when application code is correct — defense in depth.
- `pgxpool` over `database/sql` for PostgreSQL-specific features.
- `idempotency_keys` separate from `transfers`; journal is eternal (no TTL on transfers).

**Self-check questions:**
1. What two invariants do the deferred triggers enforce, and when?
2. Why is money `int64` minor units, never `float64`?
3. How does the idempotency claim model handle a crashed `in_progress` transfer?
4. Why retry the **entire** transaction on `40001`, not just the failing statement?
5. How are corrections made if entries are immutable?

**Optional extensions:** multi-currency accounts with FX ledger, chargeback representment, hold/release (pre-auth), scheduled/recurring transfers, audit hash chain, multi-ledger (branches).

**Authoritative sources:** "Double-entry bookkeeping" (accounting), PostgreSQL docs (serializable isolation, deferred triggers, advisory locks), RFC 9457 (Problem Details), `pgx` documentation, Go `database/sql`/`pgx` transaction docs.

### 9. Deeper Study Topics

- **Distributed transactions / Saga / 2PC:** when Ledger must move money across external services (payments, FX providers) with atomicity.
- **Event sourcing / outbox:** reliable event publishing (Project 02 Pulse covers this) for `transfer.posted`.
- **Temporal / workflow engines:** long-running money flows (clearing, settlement) with retries and compensation.
- **CQRS and read models:** separating the write ledger from analytics/reporting (ClickHouse in M5).
- **Regulatory/fintech compliance:** AML, KYC, transaction reporting, data residency.
- **High-throughput ledger:** sharding, partitioning, ledger compaction, snapshot balances.

---

## Business Logic, Rules, and Contracts

## Business Logic, Rules, and Contracts

### Domain model, entities, fields, relationships, invariants

- `accounts` (id bigserial PK, owner_id bigint nullable, kind user|external|suspense, account_type asset|liability|equity|revenue|expense, currency char(3), balance_minor bigint default 0, version bigint default 1, status active|closed).
- `transfers` (id uuid PK, client_id bigint, provider_ref text unique nullable, status pending|posted|settled|failed|reversed, response jsonb, created_at timestamptz).
- `ledger_transactions` (id uuid PK, transfer_id → transfers, kind capture|fee|fx|refund|chargeback|reversal, ref_tx_id → ledger_transactions nullable, status pending|posted|failed, created_at timestamptz). No unique on transfer_id (fee/FX/reversal reference one transfer).
- `entries` (id bigserial PK, tx_id → ledger_transactions, account_id → accounts, amount_minor bigint check <> 0, currency char(3), created_at timestamptz). Immutable: no UPDATE/DELETE.
- `idempotency_keys` (client_id, key PK, request_hash text, status in_progress|completed|failed, response_code int, response_body jsonb, expires_at timestamptz default now()+24h, created_at). CHECK: completed → response_code not null.

Invariants (enforced by deferred triggers at COMMIT):
1. `sum(entries.amount_minor) = 0` per ledger transaction per currency.
2. `accounts.balance_minor = sum(entries.amount_minor)` per account.
3. Entries are immutable (`UPDATE`/`DELETE` forbidden by trigger + revoked privileges).

### Main workflows and state transitions

- Create account → deposit (external −X, user +X) → opening entry (equity/external → user) → transfer (user A −X, user B +X) → compensation/refund/chargeback (reverse entries referencing the original via `ref_tx_id`).
- Transfer state machine: `pending → posted → settled`, terminals `failed`/`reversed`. Chargeback/refund/partial capture are new ledger transactions, not `UPDATE`s of the original.

### Tenant isolation, authentication, authorization, and ownership rules

- MVP: transfers are keyed by `client_id`; idempotency is per `(client_id, key)`.
- No RBAC in MVP; ownership is `client_id` scoping. Tenant isolation belongs to earlier projects (TaskFlow).

### Validation rules and edge cases

- Money: `int64` minor units only; no `float64`. Currencies are not mixed within one ledger transaction (MVP).
- FX: rational rate `rateNum/rateDen` recorded in the entry; rounding half-even once at conversion time.
- Overflow: checked on every `int64` addition/multiplication.
- `amount_minor <> 0` CHECK on entries.
- `currency` char(3) ISO 4217; JPY exponent 0, KWD/BHD/TND exponent 3, most 2.
- Idempotency: same key + same body hash → replay stored `201`; same key + different hash → `409`; `in_progress` + not expired → `409` + `Retry-After`; `failed`/`expired` → takeover and re-execute.

### API, database, event, and messaging contracts

**HTTP (REST):**

| Method | Path | Body | Success | Errors |
|---|---|---|---|---|
| `POST` | `/accounts` | `{owner_id, kind, account_type, currency}` | `201` Account | `400/422` |
| `POST` | `/transfers` | `{client_id, entries:[{account_id, amount_minor, currency}], idempotency_key}` | `201` Transfer | `400/409/422` |
| `GET` | `/accounts/{id}` | — | `200` Account + balance | `404` |
| `GET` | `/trial-balance` | — | `200` rows + sum=0 | — |

Error body: RFC 9457 Problem Details `{type, title, status, detail, instance}`.

**Database:** PostgreSQL is the source of truth. `transfers` is an eternal journal (no TTL). `idempotency_keys` has a 24 h TTL cleaned by a background job in batches.

### Transaction boundaries, locking, isolation level, consistency

- Transfer: single `SERIALIZABLE` transaction; retry the **entire** transaction on `40001` (serialization_failure) with backoff + jitter + attempt limit.
- Lock order: deterministic (smaller `account_id` first) via `SELECT ... FOR UPDATE ... ORDER BY id`; or `pg_advisory_xact_lock(least(a,b), greatest(a,b))`.
- `SKIP LOCKED` is for queues (outbox), not for money.
- Deadlock `40P01`: retry with backoff.
- Isolation level notes: Read Committed allows write skew; Repeatable Read allows write skew; Serializable prevents it but aborts on `40001`.

### Idempotency rules, retries, timeouts

- **Idempotency:** `idempotency_keys` with unique `(client_id, key)`, body hash, stored response code/body. `ON CONFLICT (client_id, key) DO NOTHING RETURNING key`. Key reserved **before** the business write.
- **Replay returns the stored code (`201`), not `200`.**
- **`in_progress` → `409` + `Retry-After`** (claim model); the retrier waits instead of executing in parallel.
- **TTL 24 h** on `idempotency_keys`; batch cleanup (1–10k rows). **Never** TTL on `transfers` (eternal journal).
- Retry only idempotent operations; no retry on 4xx.

### Event contracts (outbox → Kafka, M4+)

- Outbox table: `transfer.posted` events written in the same DB transaction as the entries.
- Relay publishes to Kafka; idempotent consumer suppresses duplicates.
- Delivery: at-least-once Kafka + idempotent consumer = exactly-once effect.

### Money, time, and precision rules

- Money is `int64` minor units (kopecks/cents), not `float64`.
- Currency exponent: JPY 0, KWD/BHD/TND 3, most 2.
- FX rate fixed at operation time, recorded in the entry; rounding half-even once at conversion.
- `numeric`/`math/big` for FX/percentages/fees, never `float64`.
- In JSON, return a string or minor units, not a float.

### Explicit out-of-scope items and non-goals

- No authentication/authorization in MVP (belongs to TaskFlow/Mesh).
- No separate database per service (single PostgreSQL).
- No exactly-once via Kafka transactions (idempotent consumer instead).
- No WebSocket, no gRPC.

---

## Acceptance Criteria

### M0. Schema and infrastructure — 6 h

- [ ] PostgreSQL + Kafka + ClickHouse in compose (Kafka/ClickHouse used from M4/M5).
- [ ] Migrations: accounts (chart of accounts), ledger_transactions, entries, transfers, idempotency_keys.
- [ ] `money` package: tests for overflow, currencies, FX rounding.
- [ ] Deferred triggers: `sum(entries)=0`, `balance=sum(entries)`, forbidding `UPDATE`/`DELETE` on entries.
- [ ] **Verification:** migrations work from scratch; the checker finds an artificially broken balance (inserting one side of a transaction fails at COMMIT).

### M1. Accounts and double-entry — 8 h

- [ ] Create an account; deposit from an "external" account; opening entry (equity/external → user).
- [ ] Entries with signed amount and currency in a transaction.
- [ ] Forbid negative balance (check / conditional `UPDATE ... WHERE balance_minor >= $1`).
- [ ] Trial balance query: sum of all accounts = 0.
- [ ] Test: after 1000 random operations, the invariants hold.
- [ ] **Verification:** the sum of all entries = 0; the balance matches the entries per account.

### M2. Transfers and idempotency — 10 h

- [ ] `POST /transfers` with `Idempotency-Key`.
- [ ] `idempotency_keys` (unique + body hash); replay returns the stored code (`201`).
- [ ] Different hash with same key → `409`; `in_progress` → `409` + `Retry-After`.
- [ ] Store the response for replay; TTL and background key cleanup.
- [ ] Test: 100 parallel identical requests → one transfer.
- [ ] **Verification:** a retry does not create a duplicate; concurrent requests do not break the balance.

### M3. Isolation and concurrency — 8 h

- [ ] Transfer under `SERIALIZABLE` + retry on `40001` (entire transaction).
- [ ] Deterministic lock order (smaller `account_id` first).
- [ ] Advisory lock (`pg_advisory_xact_lock`) for a business key; released on commit/rollback.
- [ ] Write skew test: two transfers from different accounts of a client violate the total client limit.
- [ ] Deadlock and successful retry test.
- [ ] `transfer_retries_total` metric.
- [ ] **Verification:** under load there are no lost updates; on conflict the transaction is retried.

### M4. Antifraud and events — 8 h

- [ ] Velocity rules (Redis), amount threshold, risk score (0–100).
- [ ] Hold for manual review (`pending` without entries); case management queue.
- [ ] Fallback: fail-closed with a queue; alert when the rule engine is unavailable.
- [ ] Outbox → Kafka events `transfer.posted` (written in the same transaction as the entries).
- [ ] Idempotent notification consumer.
- [ ] **Verification:** a burst of fast transfers goes to hold; the event is published atomically with the effect (outbox).

### M5. Reconciliation and analytics — 8 h

- [ ] Import the provider's settlement file (CSV/JSON).
- [ ] Matching by `(provider_ref, amount, currency)`; report: missing / extra / mismatch.
- [ ] ClickHouse table with dedup by `event_id` and batch insertion.
- [ ] Audit log: who, what, when, `request_id`; no PII.
- [ ] Daily reconciliation job + alert.
- [ ] **Verification:** an artificial discrepancy appears in the report instead of "disappearing"; the audit log can reconstruct the operation's history.

### M6. Tests and documentation — 8 h

- [ ] Property-based tests (`testing/quick`) for invariants (compensation returns balance to zero).
- [ ] Fuzz testing for the amount/currency parser.
- [ ] Chaos: `kill -9` in the middle of a transaction; check convergence after restart.
- [ ] README: architecture, API, incident runbook.
- [ ] Mock interview: isolation, idempotency, reconciliation.
- [ ] **Verification:** after the chaos test, invariants hold; the runbook describes actions on a discrepancy.

### Definition of Done

- [ ] Money only in `int64` minor units; currencies are not mixed without FX; the rate is fixed and rounded once.
- [ ] The invariant `sum(entries)=0` and `balance=sum(entries)` is checked by a deferred trigger, not only by a test.
- [ ] Entries are immutable: trigger/privileges against `UPDATE`/`DELETE`; corrections are compensations.
- [ ] `idempotency_keys` is separate from `transfers`; replay returns the stored `201`; `in_progress` → `409` + `Retry-After`.
- [ ] Chart of accounts (`account_type` + `kind`) and trial balance reconcile to zero.
- [ ] Idempotency works under concurrent load.
- [ ] `SERIALIZABLE` + retry; deadlocks are handled.
- [ ] Reconciliation with the provider produces a report, not a silent fix.
- [ ] Audit and logs contain `request_id` but not PII; critical operations use a hash chain.
- [ ] There are property-based and chaos tests.
