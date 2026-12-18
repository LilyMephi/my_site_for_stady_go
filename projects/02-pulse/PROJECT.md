# Project 02 — Pulse: Event-driven pipeline

> Part of the Middle Go course. Course mission: [MISSION.md](../../MISSION.md).
> Briefing: [lesson 0002](../../lessons/0002-project-pulse.html).
> **Level:** middle · **Time:** 45–55 h · **Prerequisites:** project 01 (HTTP, SQL, Docker, tests).
> **Stack:** Go 1.27 · PostgreSQL 19 (`pgx` v5.11) · Apache Kafka 4.x (KRaft, `franz-go` v1.x) · Redis 8.x · ClickHouse 26.11 LTS.

## Application Skeleton

### 1. Overview and Scope

Pulse is an event-driven ingest and processing pipeline. Clients send events (`POST /v1/events`) which are written to PostgreSQL (`events` + `outbox` tables) in one transaction, then published to Kafka via a relay, then consumed to build daily aggregates in PostgreSQL and push raw events to ClickHouse. Every event is keyed by `user_id` so ordering is guaranteed per user only. The system targets at-least-once delivery from Kafka plus an idempotent consumer, which together give exactly-once effect.

The theory supports milestones M0–M6:

- **M0 (infrastructure):** Kafka (KRaft), PostgreSQL, Redis, ClickHouse in Docker Compose; all four clients connect.
- **M1 (ingest API + outbox):** `POST /v1/events`, validation, `events` + `outbox` in one transaction, idempotency by `event_id`.
- **M2 (relay to Kafka):** poll outbox with `FOR UPDATE SKIP LOCKED`, publish with key `user_id`, backoff and retry.
- **M3 (consumers):** daily aggregates, dedup via `processed_events`, manual offset commit, retry/DLQ, raw sink to ClickHouse in batches.
- **M4 (Redis cache + limits):** cache-aside with TTL+jitter+singleflight, rate limit via Redis Lua token bucket, distributed lock.
- **M5 (observability + tests):** Prometheus metrics, testcontainers integration tests, `-race`, load test.
- **M6 (docs + defense):** architecture diagram, runbook, replay procedure, README.

Key terms and mental model:

- **Outbox pattern:** instead of dual-writing to PostgreSQL and Kafka (which can diverge), write the event to an `outbox` table in the same DB transaction as the business effect, then a relay polls the outbox and publishes to Kafka. This eliminates the dual-write problem.
- **At-least-once + idempotent consumer = exactly-once effect:** Kafka redelivers on failure; the consumer dedupes via `processed_events` so the business effect (aggregate) is applied once.
- **`FOR UPDATE SKIP LOCKED`:** lets multiple relay instances claim different outbox rows without colliding; locked rows are skipped by other instances.
- **Partition key:** `user_id` is the Kafka key, so all events for one user land in the same partition and preserve per-user ordering.

### 2. Textual Explanation of How It Works

**Ingest.** A client sends `POST /v1/events` with `{event_type, user_id, occurred_at, payload}`. The handler validates `event_type ∈ {page_view, signup, purchase}`, `user_id > 0`, and `occurred_at` not in the future. On invalid input → `400`/`422`. The service opens one PostgreSQL transaction and inserts into both `events` (source of truth) and `outbox` (reliable queue), then commits. Idempotency: if the same `event_id` was already processed, the row already exists and the handler replays the stored response instead of inserting again.

**Relay.** A long-running poller runs `SELECT ... FROM outbox WHERE available_at <= now() AND published_at IS NULL ORDER BY available_at FOR UPDATE SKIP LOCKED LIMIT N`. Each claimed row is published to Kafka topic `events` with key = `user_id` (string) and `acks=all`. On success the relay sets `published_at`. On failure it increments `attempts`, records `last_error`, and sets `available_at = now() + 2^attempts` (capped at 256 s) for backoff. After `maxAttempts` the row is routed to the `events-dlq` topic.

**Consumer.** A consumer group `pulse-consumer` reads Kafka with manual offset commit. For each record it inserts into `processed_events` (unique `(consumer, event_id)`) inside the same DB transaction where it applies the effect: upsert `daily_aggregates` and write the raw event to ClickHouse in batches. Only after the DB commit does it commit the Kafka offset. On conflict (already processed) it rolls back, commits the offset, and exits — guaranteeing exactly-once effect.

**Failure handling.** Retries cover only transient errors (network, 5xx, timeout) with exponential backoff + jitter, max 5 attempts, then DLQ. `4xx` is never retried. Poison messages land in `events-dlq`; an alert fires on `dlq_size > 0`; a replay procedure moves DLQ records back to `events` with the same key for reprocessing.

**Connectivity (skeleton).** `/healthz` → `200` when the process is alive (no dependency touch). `/readyz` → `200` only when PostgreSQL `Ping`, Kafka metadata list, Redis `PING`, and ClickHouse ping all succeed; otherwise `503`. Graceful shutdown on `SIGTERM`/`SIGINT`: readiness down, stop accepting connections, drain ≤ 10 s, close all clients and the pool, exit 0.

### 3. Implementation Guide

Implement in this order:

1. **M0 scaffold.** `go mod init`, create `cmd/ingest/main.go`, `internal/`, `migrations/`, `docker-compose.yml`, `Makefile`, `.env.example`. Docker Compose starts Kafka (KRaft), PostgreSQL, Redis, ClickHouse. Add CI stub.
2. **M1 ingest API + outbox.** `internal/config/config.go` parses env. `internal/middleware/` adds recovery, request ID, structured JSON `slog` logging. Migrations create `events`, `outbox`, `processed_events`. Implement `POST /v1/events` with validation and one-transaction write to `events` + `outbox`. Idempotency by `event_id` (unique constraint; same `event_id` → no duplicate row).
3. **M2 relay to Kafka.** Implement the poller with `FOR UPDATE SKIP LOCKED`, franz-go producer with key `user_id` and `acks=all`, backoff (`attempts`, `last_error`, `available_at`), mark `published_at`. Metric `outbox_unpublished`. Test that two relay instances never take the same rows.
4. **M3 consumers.** Aggregator computes `daily_aggregates`. Dedup via `processed_events` in one transaction. Manual offset commit. Retry with backoff, DLQ after N attempts. Raw sink to ClickHouse in batches (never one row at a time). Test: `kill -9` of the consumer loses no events; redelivery does not double the aggregate; malformed message → DLQ.
5. **M4 Redis cache + limits.** Cache-aside for top events and daily aggregates with TTL+jitter and `singleflight` on misses. Rate limit on ingest via Redis Lua token bucket (`429` + `Retry-After`). Distributed lock for background jobs via DB lease (`locked_until`, `locked_by`, `version` + heartbeat). Endpoint `GET /v1/stats/top?window=1d`.
6. **M5 observability + tests.** Prometheus metrics (ingest, lag, processed, DLQ, duration). Integration tests with testcontainers for Postgres, Kafka, Redis, ClickHouse. Tests for duplicate, DLQ, consumer restart. `go test -race`, linter, CI. Load test 1k events/s with lag measurement.
7. **M6 docs + defense.** Architecture diagram and flow description. Runbook: lag grows, DLQ grows, relay lags, ClickHouse unavailable. Replay procedure from DLQ. README with curl examples. Mock interview.

**Minimal runnable example (relay poll loop):**

```go
func pollOnce(ctx context.Context, db *sqlpool.Pool, prod kafka.Producer) error {
	rows, err := db.Query(ctx,
		`SELECT id, topic, aggregate_id, payload FROM outbox
		 WHERE available_at <= now() AND published_at IS NULL
		 ORDER BY available_at FOR UPDATE SKIP LOCKED LIMIT 10`)
	if err != nil {
		return err
	}
	defer rows.Close()
	for rows.Next() {
		var id int64
		var topic, aggregateID string
		var payload []byte
		if err := rows.Scan(&id, &topic, &aggregateID, &payload); err != nil {
			return err
		}
		if _, err := prod.Produce(ctx, &kafka.Message{
			Topic: topic, Key: []byte(aggregateID), Value: payload,
		}); err != nil {
			// backoff: bump attempts, set available_at
			return err
		}
		if _, err := db.Exec(ctx, `UPDATE outbox SET published_at = now() WHERE id = $1`, id); err != nil {
			return err
		}
	}
	return nil
}
```

*What it does:* claims outbox rows without colliding with other relay instances, publishes to Kafka, marks published.
*Where it belongs:* `internal/relay/relay.go`.
*Verify after implementing:* two relay instances running simultaneously must not claim the same `outbox.id`; when Kafka stops, the outbox grows.

### 4. Rules, Contracts, and Correctness Requirements

| Rule / contract | What it means | Why it exists | Who enforces it | Violated → | Verification |
|---|---|---|---|---|---|
| One-transaction ingest | `events` + `outbox` written in a single DB transaction | No dual-write divergence | Service (repo) | Lost event or orphaned outbox row | `POST /v1/events` → row in both tables; rollback on failure |
| Idempotency | `processed_events` unique `(consumer, event_id)`; effect + dedup in one transaction | Exactly-once effect under redelivery | Consumer + DB unique constraint | Duplicate aggregate → wrong stats | Same event processed twice → aggregate incremented once |
| Outbox claim | `FOR UPDATE SKIP LOCKED`; `available_at <= now()`, `published_at IS NULL` | Multiple relay instances without collision | Relay poller | Two instances take same row → duplicate publish | Two relays → disjoint row sets |
| Partition key | Kafka key = `user_id` | Per-user ordering only | Producer | Cross-user ordering assumed → bug | Events for one user in one partition |
| Delivery guarantee | At-least-once Kafka + idempotent consumer | Reliable delivery without exactly-once Kafka txns | Kafka + consumer | Message lost → gap in aggregates | `kill -9` consumer → no lost events on restart |
| Retry policy | Transient only; exponential backoff + jitter; max 5; then DLQ | Avoid amplifying failures | Consumer/relay | Retry on 4xx → waste / infinite loop | `4xx` never retried; DLQ after N |
| DLQ | `events-dlq` topic; alert on `dlq_size > 0`; replay with same key | Handle poison messages | Relay + ops | Poison blocks the partition | Malformed message → DLQ; alert fires |
| Rate limit | Token bucket per user/IP via Redis Lua; `429` + `Retry-After` | Abuse protection | Middleware | No limit → DB/Kafka overload | Burst → `429` |
| Cache | TTL + jitter; singleflight on misses | Reduce DB load; avoid thundering herd | Service + Redis | 100 misses → 100 DB hits | 100 concurrent misses → 1 DB hit |
| Timeouts | Per-operation context timeouts; no retry on 4xx | Bound slow clients | All components | Hung connection | Slow client → timeout |

### 5. Pitfalls, Edge Cases, and Failure Modes

- **Dual-write divergence.** Writing to PostgreSQL and Kafka separately can leave them out of sync. *Prevention:* outbox pattern — write to `outbox` in the same DB transaction as the event. *Test:* kill the process mid-transaction → neither table has a partial row.
- **Duplicate aggregate.** Consumer redelivers the same Kafka record after a crash before offset commit. *Prevention:* dedup via `processed_events` in the same transaction as the effect. *Test:* replay the same event → aggregate incremented once.
- **Relay collision.** Two relay instances poll and claim the same outbox row → duplicate Kafka publish. *Prevention:* `FOR UPDATE SKIP LOCKED`. *Test:* run two relays → disjoint `outbox.id` sets.
- **Outbox growth during Kafka outage.** If Kafka is down, `published_at` is never set and the outbox grows. *Prevention:* monitor `outbox_unpublished`; alert; drain after recovery. *Test:* stop Kafka → outbox grows; restart → rows publish.
- **Poison message blocks partition.** A malformed record that always fails blocks the consumer. *Prevention:* max attempts → DLQ; continue with next partition. *Test:* send malformed message → it lands in DLQ; partition continues.
- **Offset committed before effect.** If the consumer commits the offset but crashes before applying the effect, the event is lost. *Prevention:* commit offset only after DB commit. *Test:* kill -9 after DB commit but before offset commit → redelivery applies effect once (dedup).
- **ClickHouse one-row inserts.** Inserting raw events one at a time is slow and inefficient. *Prevention:* batch inserts. *Test:* 1k events/s → batches observed in ClickHouse.
- **Redis rate limit split-brain.** In-memory rate limiters don't work across instances. *Prevention:* Redis Lua token bucket. *Test:* two instances → shared counter; burst → `429`.
- **Cache stampede.** 100 concurrent misses for one key hit the DB 100 times. *Prevention:* `singleflight`. *Test:* 100 concurrent misses → 1 DB hit.
- **Backoff too aggressive / too gentle.** `2^attempts` can overwhelm a recovering dependency or delay recovery too long. *Prevention:* cap at 256 s, add jitter, monitor `outbox_unpublished`. *Test:* Kafka restart → outbox drains within expected time.
- **Kafka retention vs dedup TTL.** `processed_events` retention must exceed Kafka retention + safety margin (dedup 9–10 days vs Kafka 7 days). *Prevention:* size `processed_events` retention accordingly. *Test:* old redelivery after Kafka retention → still deduped.
- **`occurred_at` in the future.** Bad client clocks create future timestamps. *Prevention:* validation rejects future `occurred_at`. *Test:* future timestamp → `422`.

### 6. Verification and Acceptance Mapping

| Milestone | Theory section that supports it | Concrete checks |
|---|---|---|
| M0 Infrastructure | §1 Overview, §3 Implementation (M0), §4 Rules | `make up`; `make topics` creates `events`/`events-dlq`; `curl /readyz` → `200`; all four containers healthy |
| M1 Ingest API + outbox | §2 Ingest, §3 Implementation (M1), §4 One-transaction ingest | `POST /v1/events` → row in `events` + `outbox`; same `event_id` → no duplicate row |
| M2 Relay to Kafka | §2 Relay, §4 Outbox claim / delivery guarantee | Two relay instances → disjoint rows; Kafka stop → outbox grows; `outbox_unpublished` metric |
| M3 Consumers | §2 Consumer / failure handling, §4 Idempotency | `kill -9` → no lost events; redelivery → no double aggregate; malformed → DLQ |
| M4 Redis + limits | §2 Cache/rate limit, §4 Cache/rate limit rules | 100 misses → 1 DB hit; burst → `429` + `Retry-After`; two workers → one background job |
| M5 Observability + tests | §5 Failure scenarios, §7 Test Coverage | `go test -race`; testcontainers integration tests pass; load test 1k events/s with lag dashboard |
| M6 Docs + defense | §6 Verification, §8 Additional material | Runbook lets another engineer diagnose lag; replay procedure from DLQ works |

### 7. Test Coverage and Test Rewrite Requirements

**Test strategy.** Every skeleton component and milestone has corresponding tests. Tests are part of acceptance, not an afterthought.

**What to test and why:**

- **Unit tests:** validation logic (`event_type`, `user_id`, `occurred_at`), idempotency outcomes, backoff calculation, dedup logic. *Why:* fast and deterministic for business rules.
- **Handler/API tests with `httptest`:** status codes (`201`, `400`, `422`, `429`), idempotent replay. *Why:* proves the ingest contract.
- **Integration tests with testcontainers** (real PostgreSQL, Kafka, Redis, ClickHouse): migrations from scratch, repository methods, outbox claim, end-to-end ingest→Kafka→aggregate. *Why:* catches cross-service and SQL issues.
- **End-to-end tests:** `POST /v1/events` → Kafka → consumer → `daily_aggregates` + ClickHouse. *Why:* verifies the complete pipeline.
- **Negative tests:** invalid `event_type`, `user_id <= 0`, future `occurred_at`, malformed JSON, duplicate `event_id`, rate limit `429`.
- **Failure scenarios:** Kafka unavailable, ClickHouse unavailable, DB unavailable, consumer crash (`kill -9`), DLQ after max attempts, graceful shutdown.
- **Concurrency tests:** two relay instances, parallel ingest requests, `-race`, idempotency under concurrency.
- **Observability assertions:** metrics exposed, logs contain request ID, health/readiness behavior.

**Runnable test examples:**

```go
// Idempotency: same event_id → no duplicate row
func TestIngestIdempotent(t *testing.T) {
	body := `{"event_type":"page_view","user_id":1,"occurred_at":"2026-01-01T00:00:00Z","payload":{}}`
	req1 := httptest.NewRequest(http.MethodPost, "/v1/events", strings.NewReader(body))
	req1.Header.Set("Idempotency-Key", "key-1")
	rr1 := httptest.NewRecorder()
	handler.ServeHTTP(rr1, req1)
	if rr1.Code != http.StatusCreated {
		t.Fatalf("first POST: %d", rr1.Code)
	}
	req2 := httptest.NewRequest(http.MethodPost, "/v1/events", strings.NewReader(body))
	req2.Header.Set("Idempotency-Key", "key-1")
	rr2 := httptest.NewRecorder()
	handler.ServeHTTP(rr2, req2)
	if rr2.Code != http.StatusCreated {
		t.Fatalf("replay POST: %d", rr2.Code)
	}
	var count int
	db.QueryRow(ctx, `SELECT count(*) FROM events WHERE payload = $1`, body).Scan(&count)
	if count != 1 {
		t.Fatalf("expected 1 event, got %d", count)
	}
}
```

*Run:* `go test -race -count=1 ./internal/handler/...`

```go
// Outbox claim: two pollers must not take the same row
func TestOutboxClaimNoCollision(t *testing.T) {
	// insert 20 outbox rows, run two pollers concurrently, assert disjoint id sets
}
```

*Run:* `go test -race -count=1 ./internal/relay/...`

**Test environment:** Docker/testcontainers for PostgreSQL, Kafka, Redis, ClickHouse; env vars `DATABASE_URL`, `KAFKA_BROKERS`, `REDIS_ADDR`, `CLICKHOUSE_ADDR`; fixtures in `TestMain`; cleanup via `t.Cleanup`. Deterministic assertions: fixed timestamps, seeded data, no wall-clock reliance.

**Run commands:**

```bash
make test              # go test -race -count=1 ./...
make test-integration  # go test -race -count=1 -tags=integration ./...
make test-race         # go test -race -count=1 ./...
make cover             # go test -coverprofile=coverage.out ./... && go tool cover -func=coverage.out
```

**Minimum coverage:** service + relay packages ≥ 70%. Coverage proves exercised lines, not correctness — pair with behavior assertions.

### 8. Additional Useful Material

**Checklist before marking a milestone done:**
- [ ] All acceptance items checked off.
- [ ] Tests run with `-race` and pass.
- [ ] Outbox claim tested with two concurrent pollers.
- [ ] DLQ and lag visible in metrics.
- [ ] No PII in logs; no secrets in repo.

**Debugging tips and tools:**
- `kafka-topics --list` — verify topics exist.
- `redis-cli ping` → `PONG`; `redis-cli get <key>` — inspect rate-limit counters.
- `pg_isready` / `pg_isready -d "$DATABASE_URL"` — PostgreSQL reachability.
- `docker compose logs` — container output.
- `go test -race -v` — race detection and verbose tests.
- `EXPLAIN (ANALYZE, BUFFERS)` — slow outbox poll query diagnosis.

**Production considerations and trade-offs:**
- KRaft Kafka (no Zookeeper) simplifies ops but requires Kafka 4.x.
- Read Committed is sufficient; no distributed transactions (outbox instead).
- `singleflight` on cache misses prevents thundering herd; TTL+jitter prevents stampede expiry.
- In-memory rate limiting does not work in a cluster; use Redis Lua.

**Self-check questions:**
1. Why write to `outbox` instead of publishing to Kafka directly from the handler?
2. What does `FOR UPDATE SKIP LOCKED` buy the relay?
3. How does the consumer guarantee exactly-once effect?
4. Where does the partition key come from, and what does it guarantee?
5. What happens to a message after `maxAttempts` failures?

**Optional extensions:** schema registry (Protobuf), Debezium CDC, exactly-once Kafka transactions, multi-tenant isolation, exactly-once consumer with Kafka transactions.

**Authoritative sources:** Apache Kafka docs (KRaft, idempotent producer), `franz-go` documentation, PostgreSQL `FOR UPDATE SKIP LOCKED`, Redis Lua scripting, "Designing Data-Intensive Applications" (outbox pattern, idempotent consumers).

### 9. Deeper Study Topics

- **Exactly-once semantics via Kafka transactions:** relevant when Pulse needs stronger guarantees than idempotent consumers.
- **Debezium CDC:** an alternative to the outbox pattern for capturing DB changes.
- **Schema registry / Protobuf:** schema evolution for events, used in production pipelines.
- **Stream processing (ksqlDB, Flink):** complex event processing beyond simple aggregation.
- **ClickHouse MergeTree and materialized views:** analytics-scale rollups (Project 04 Ledger uses ClickHouse too).
- **Distributed tracing across services:** OTel propagation through Kafka (Project 03 Mesh covers traces).
- **Rate limiting algorithms:** token bucket vs leaky bucket vs fixed window (Project 07 Gate covers rate limiting).

---

## Business Logic, Rules, and Contracts

## Business Logic, Rules, and Contracts

### Domain model, entities, fields, relationships, invariants

- `events` (event_id uuid PK, event_type text, user_id bigint, payload jsonb, occurred_at timestamptz, created_at timestamptz).
- `outbox` (id bigserial PK, topic text, aggregate_id text, payload jsonb, created_at timestamptz, available_at timestamptz, attempts int default 0, last_error text, locked_at timestamptz, published_at timestamptz).
- `processed_events` (consumer text, event_id uuid, processed_at timestamptz, PK(consumer, event_id)).
- `daily_aggregates` (day date, user_id bigint, event_type text, count bigint, PK(day, user_id, event_type)).

Invariant: `processed_events` dedup and the business effect are in the same transaction; `outbox` rows are claimed with `FOR UPDATE SKIP LOCKED`.

### Main workflows and state transitions

- Client `POST /v1/events` → write `events` + `outbox` in one DB transaction → `201`.
- Relay claims `outbox` rows (`available_at <= now()`, `published_at IS NULL`, `FOR UPDATE SKIP LOCKED`) → publish to Kafka with key `user_id` → mark `published_at`.
- Consumer reads Kafka (manual commit after processing) → dedupe via `processed_events` in one transaction → apply effect (daily aggregate in PostgreSQL + raw event to ClickHouse in batches) → commit offset.
- On failure after N attempts → route to `events-dlq`.

### Tenant isolation, authentication, authorization, and ownership rules

- No authentication in MVP; events are keyed by `user_id` from the payload.
- `aggregate_id` (= `user_id`) is the Kafka partition key: ordering guaranteed per user only.
- Access control is out of scope for Pulse; tenant isolation belongs to later projects.

### Validation rules and edge cases

- `event_type` ∈ {page_view, signup, purchase}; `user_id` > 0; `occurred_at` not in the future.
- Malformed events → `400`; invalid payload → `422`.
- Duplicate `event_id` (same client) → idempotent replay; different body with same `event_id` → `409`.

### API, database, event, and messaging contracts

**HTTP (ingest API):**

| Method | Path | Body | Success | Errors |
|---|---|---|---|---|
| `POST` | `/v1/events` | `{event_type, user_id, occurred_at, payload}` | `201` | `400/422/429` |
| `GET` | `/v1/stats/top?window=1d` | — | `200` | `400` |

**Database:**

- `events` — source of truth for raw events.
- `outbox` — reliable event queue (eliminates dual write).
- `processed_events` — idempotency dedup table.
- `daily_aggregates` — precomputed rollups.

**Kafka contracts:**

- Topic `events`: key = `user_id` (string), value = JSON event. `acks=all`, idempotent producer (default in franz-go).
- Topic `events-dlq`: key = original record key, value = original record.

**Consumer contracts:**

- Consumer group `pulse-consumer`; manual offset commit after processing.
- `CooperativeStickyBalancer`; `DisableAutoCommit`.
- Offset committed only for successfully processed records; per-partition monotonic offsets.

### Idempotency rules, retries, timeouts, rate limits

- **Idempotency:** `processed_events` insert + effect in one DB transaction; unique index on `(consumer, event_id)`. On conflict → roll back, commit offset, exit.
- **Retries:** only transient errors (network, 5xx, timeout); exponential backoff + jitter; max 5 attempts; then DLQ.
- **DLQ:** `events-dlq` topic; alert on `dlq_size > 0`; replay procedure moves DLQ records back to `events` with the same key.
- **Backpressure:** bounded buffer; `PollRecords(ctx, N)`; batch by row count or timer.
- **Rate limit:** token bucket per user/IP via Redis Lua; `429` + `Retry-After`.

### Transaction boundaries, locking, isolation level, consistency

- Ingest: one PostgreSQL transaction writes `events` + `outbox` (Read Committed).
- Consumer: one transaction inserts `processed_events` + applies effect; offset committed *after* DB commit.
- Relay: claim with `FOR UPDATE SKIP LOCKED`; publish outside the transaction; mark `published_at` after success.
- Isolation: Read Committed; no cross-service distributed transactions (outbox pattern instead).

### Event contracts, partition keys, delivery guarantees, outbox/relay, retries, DLQ

- **Delivery guarantee:** at-least-once (Kafka) + idempotent consumer (DB dedup) = exactly-once effect.
- **Partition key:** `user_id` → ordering per user; partition count = 6 (upper bound on consumer parallelism).
- **Outbox:** polled by relay; `SKIP LOCKED` allows multiple relay instances; `available_at` implements backoff; `locked_at` handles stuck rows (5-minute lease).
- **DLQ:** poison messages after `maxAttempts`; replay with dedup retention >= Kafka retention + safety margin (dedup 9–10 days vs Kafka 7 days).
- **Retry/backoff:** `attempts`, `last_error`, `available_at = now() + 2^attempts seconds` (capped at 256 s).

### Money, time, and precision rules

Not applicable (no money). Timestamps use `timestamptz` (PostgreSQL) and `DateTime64(3)` (ClickHouse).

### Explicit out-of-scope items and non-goals

- No authentication/authorization (belongs to TaskFlow/Mesh).
- No exactly-once via Kafka transactions (idempotent consumer instead).
- No schema registry in MVP (JSON events; Protobuf optional).
- No Debezium CDC (outbox polling instead).
- No multi-tenant isolation.

---

## Acceptance Criteria

### M0. Infrastructure — 4 h

- [ ] `docker-compose.yml`: Kafka (KRaft), PostgreSQL, Redis, ClickHouse.
- [ ] `Makefile`: `up`, `down`, `topics`, `logs`, `demo`.
- [ ] Go client connects to all four services.
- [ ] **Verification:** `make up` brings everything up; `make topics` creates `events` and `events-dlq`; `curl -i localhost:8080/readyz` → `200`.

### M1. Ingest API + outbox — 6 h

- [ ] `POST /v1/events` with validation (type, user_id, timestamp).
- [ ] Transaction: write to `events` + `outbox` in one DB transaction.
- [ ] Idempotency by `event_id` (same `event_id` → no duplicate row).
- [ ] Health/readiness; structured logs.
- [ ] **Verification:** repeated POST with same `event_id` does not create a second row; the event is in the outbox.

### M2. Relay to Kafka — 6 h

- [ ] Poll outbox with `FOR UPDATE SKIP LOCKED` (filter by `available_at` and `locked_at`).
- [ ] Publish with key `user_id`, `acks=all`, idempotent producer.
- [ ] Backoff after an error (`attempts`, `last_error`, `available_at`).
- [ ] Mark `published_at` after successful sending.
- [ ] Metric `outbox_unpublished`.
- [ ] **Verification:** two relay instances do not take the same rows simultaneously; when Kafka stops, the outbox grows.

### M3. Consumers — 10 h

- [ ] Aggregator: computes daily aggregates in PostgreSQL.
- [ ] Idempotency via `processed_events` in one transaction.
- [ ] Manual commit after processing.
- [ ] Retry with backoff, DLQ after N attempts.
- [ ] Raw sink to ClickHouse in batches.
- [ ] **Verification:** `kill -9` of the consumer loses no events; redelivery does not increment the aggregate twice; a malformed message goes to the DLQ.

### M4. Redis: cache and limits — 8 h

- [ ] Cache-aside for top events and daily aggregates.
- [ ] TTL + jitter; `singleflight` on misses.
- [ ] Rate limit on ingest (token bucket, Redis Lua for a cluster).
- [ ] Distributed lock for a background job — DB lease (`locked_until`, `locked_by`, `version`) with heartbeat.
- [ ] Endpoint `GET /v1/stats/top?window=1d`.
- [ ] **Verification:** with 100 concurrent misses for one key, only one request reaches the DB; the limit returns `429`; two workers do not take the same background job.

### M5. Observability and tests — 8 h

- [ ] Prometheus metrics: ingest, lag, processed, DLQ, duration.
- [ ] Integration tests with testcontainers (Postgres, Kafka, Redis, ClickHouse).
- [ ] Test for duplicate, DLQ, and consumer restart.
- [ ] `-race`, linter, CI.
- [ ] Load test: 1k events/s, lag measurement.
- [ ] **Verification:** the dashboard shows lag; the test reproduces a duplicate and proves idempotency.

### M6. Documentation and defense — 6 h

- [ ] Architecture diagram and flow description.
- [ ] Runbook: lag grows, DLQ grows, relay lags, ClickHouse unavailable.
- [ ] Replay procedure from the DLQ.
- [ ] README with curl examples.
- [ ] Mock interview: guarantees, partitions, outbox, Redis.
- [ ] **Verification:** using the runbook, another engineer diagnoses lag without the author.

### Definition of Done

- [ ] `make up` brings up the whole stack; `make demo` sends 100 events and shows aggregates.
- [ ] Losing a consumer loses no events; a repeat does not duplicate aggregates.
- [ ] DLQ and lag are visible in metrics, and an alert description exists.
- [ ] The Redis cache is invalidated, TTL has jitter, and singleflight is present.
- [ ] ClickHouse receives batches, not one row at a time.
- [ ] Tests with real dependencies pass in CI.
