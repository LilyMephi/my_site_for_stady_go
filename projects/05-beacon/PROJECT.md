# Project 05 — Beacon: Performance and Observability

> Part of the Middle Go course. Course mission: [MISSION.md](../../MISSION.md).
> Briefing: [lesson 0005](../../lessons/0005-project-beacon.html).
> **Level:** middle+ · **Time:** 40–50 h · **Prerequisites:** project 01 (working HTTP service with a DB).
> **Stack:** Go 1.27 · PostgreSQL 19 · pgx · Prometheus · Grafana · k6 · OTel · Jaeger.

## Application Skeleton

### 1. Overview and Scope

Beacon is the performance-and-observability project. It takes the TaskFlow service (project 01) as its base, instruments it with RED metrics, a pprof endpoint, Prometheus + Grafana, and k6 load testing, captures a baseline, then runs one optimization cycle measured with `benchstat` and p99 graphs. Beacon produces no new business domain — it is a measurement discipline project: baseline → hypothesis → profile → change → measure.

The theory supports milestones M0–M6:

- **M0 (baseline):** choose service + 3 endpoints (list, get, create); k6 scenario; baseline p50/p95/p99, RPS, error rate; Prometheus + Grafana in Compose; record in `docs/baseline.md`.
- **M1 (metrics + SLO):** RED metrics on handlers, latency histogram, DB metrics (pool, query time), Grafana dashboard, SLO 99.9% / p99 < 300 ms, recording rules + burn-rate alert verified with `promtool`.
- **M2 (profiling):** pprof endpoint (localhost/auth), CPU/heap/allocs/goroutine profiles under load, top-3 hotspots, `go test -bench` for two hot functions.
- **M3 (optimization):** remove allocations (prealloc/Builder/Pool), `go build -gcflags=-m` escape analysis, optimize JSON/DB query, add/fix index via `EXPLAIN`, `benchstat` before/after, re-run k6.
- **M4 (traces + logs):** OTel SDK, span per handler + SQL, export to Jaeger/Tempo, `slog` with `trace_id`, exemplars in histograms.
- **M5 (load + soak):** k6 1k RPS for 5 min then 1-hour soak; monitor memory/GC/goroutines; compare `GOGC=100` vs `GOMEMLIMIT`; `goleak`; degradation test (slow DB).
- **M6 (report + defense):** `docs/perf-report.md` baseline→change→result, before/after graphs, runbook (capture a profile in production), mock interview.

Key terms and mental model:

- **RED:** Rate, Errors, Duration per handler — the minimal useful signal for an HTTP service.
- **USE:** Utilization, Saturation, Errors for the DB pool and Go runtime — saturation (e.g., pool near `MaxConns`) predicts trouble before errors rise.
- **Histogram quantiles:** percentiles (p50/p95/p99), never averages; buckets must straddle the SLO or `histogram_quantile` lies.
- **Open model:** k6 `constant-arrival-rate`/`ramping-arrival-rate` avoids coordinated omission, which understates tail latency under load.
- **Baseline → hypothesis → profile → change → measure:** one change at a time, measured with `benchstat`, never "it feels faster".

### 2. Textual Explanation of How It Works

**Baseline.** Start the TaskFlow API + PostgreSQL + Prometheus + Grafana in Compose. Run k6 `constant-arrival-rate` against the 3 endpoints (list, get, create). Capture p50/p95/p99, RPS, and error rate; record in `docs/baseline.md`. Prometheus scrapes `/metrics`; Grafana builds the first dashboard.

**Instrumentation.** Middleware adds RED metrics per handler: `http_requests_total{method,path,status}` (counter), `http_request_duration_seconds` (histogram with buckets straddling the SLO), `http_request_errors_total` (5xx). DB metrics: `pg_pool_open_connections` (gauge), `pg_query_duration_seconds` (histogram). Go runtime: `go_goroutines`, `go_gc_duration_seconds`, `go_mem_stats_alloc_bytes`. pprof is exposed on a separate localhost-only mux (`localhost:6060`) to avoid leaking internals.

**SLO.** 99.9% successful `GET /tasks` over 30 days, p99 < 300 ms. Error budget = `1 − SLO`. Recording rules compute the SLO per endpoint; multiwindow burn-rate alerts: 14.4× over 1 h and 6× over 6 h → page; 1× over 3 days → ticket. Verified with `promtool test rules`.

**Profiling.** Under k6 load, capture CPU (`profile`), heap (`heap`), allocs (`allocs`), goroutine (`goroutine`), block (`block`), mutex (`mutex`) via pprof. Identify the top-3 hotspots and record hypotheses with percentages. Run `go test -bench` for two hot functions.

**Optimization.** Pick the top hypothesis: remove allocations (prealloc, `strings.Builder`, `sync.Pool`), run `go build -gcflags=-m` to remove escapes, optimize JSON marshaling or a DB query, add/fix an index based on `EXPLAIN (ANALYZE, BUFFERS)`. Measure with `benchstat` before/after for microbenchmarks, then re-run k6 and compare p99. Target: p99 improved ≥ 20% or allocs/op reduced ≥ 30%, with proof.

**Traces and logs.** OTel SDK creates a span per handler + SQL with attributes `http.request.method`, `http.route`, `db.system`; exemplars link histogram buckets to traces; sampling head 1–10% / tail for errors. `slog` structured logs with `trace_id`/`request_id`, no PII.

**Load and soak.** k6: 1k RPS for 5 minutes, then 1-hour soak. Monitor memory, GC, goroutines. Compare p99 and memory under `GOGC=100` vs `GOMEMLIMIT=<limit>`. `goleak` in tests to assert no goroutine leaks. Degradation test: slow the DB; the service must not fail.

### 3. Implementation Guide

Implement in this order:

1. **M0 baseline.** Take TaskFlow source as base (or a synthetic API with 3 endpoints). Add Prometheus metrics handler on `/metrics`. `docker-compose.yml`: TaskFlow API + PostgreSQL + Prometheus + Grafana. k6 scenario `load/beacon.k6.js` (open model, p95/p99 thresholds). `docs/baseline.md` with p50/p95/p99, RPS, error rate.
2. **M1 metrics + SLO.** `internal/metrics/`: RED counters + latency histogram per handler; DB pool/query metrics. Grafana dashboard: RPS, errors, p99, saturation. SLO recording rules + burn-rate alerts; `promtool test rules`.
3. **M2 profiling.** `internal/pprof/`: pprof on `localhost:6060` (localhost/auth only). Capture CPU/heap/allocs/goroutine under load. Top-3 hotspots + hypotheses. `go test -bench` for two hot functions.
4. **M3 optimization.** Remove allocations (prealloc/Builder/Pool). `go build -gcflags=-m`, remove 1–2 escapes. Optimize JSON/DB query. Add/fix index via `EXPLAIN`. `benchstat` before/after. Re-run k6; record p99.
5. **M4 traces + logs.** OTel SDK: span per handler + SQL; export to Jaeger/Tempo. `slog` with `trace_id`, levels, no PII. Exemplars in histogram.
6. **M5 load + soak.** k6 1k RPS / 1-hour soak. Monitor memory/GC/goroutines. `GOGC`/`GOMEMLIMIT` comparison. `goleak`. Degradation test.
7. **M6 report + defense.** `docs/perf-report.md` with baseline→hypothesis→change→result and numbers. Before/after graphs. Runbook: capture a profile in production. Mock interview.

**Minimal runnable example (RED middleware):**

```go
func redMiddleware(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		start := time.Now()
		wrapped := &statusRecorder{ResponseWriter: w}
		next.ServeHTTP(wrapped, r)
		duration := time.Since(start)
		httpRequestsTotal.WithLabelValues(r.Method, r.URL.Path, http.StatusText(wrapped.status)).Inc()
		httpRequestDuration.WithLabelValues(r.Method, r.URL.Path).Observe(duration.Seconds())
		if wrapped.status >= 500 {
			httpRequestsErrorsTotal.WithLabelValues(r.Method, r.URL.Path, http.StatusText(wrapped.status)).Inc()
		}
	})
}
```

*What it does:* wraps a handler to record rate, errors, and duration per `{method, path, status}`.
*Where it belongs:* `internal/middleware/middleware.go`.
*Verify after implementing:* `curl /metrics` exposes `http_requests_total` and `http_request_duration_seconds` buckets; k6 run records p99 in `docs/baseline.md`.

### 4. Rules, Contracts, and Correctness Requirements

| Rule / contract | What it means | Why it exists | Who enforces it | Violated → | Verification |
|---|---|---|---|---|---|
| Percentiles, not averages | p50/p95/p99 reported, never mean | Averages hide tail latency | Reporting | Average used → misleading SLO | Baseline/report show percentiles |
| Histogram buckets straddle SLO | buckets include the SLO latency (e.g., 300 ms) | `histogram_quantile` needs data near SLO | Metrics setup | Buckets miss SLO → quantile lies | Buckets verified against 300 ms SLO |
| Open model load test | k6 `constant-arrival-rate`, not closed | Avoid coordinated omission understating tail | k6 script | Closed model → falsely low p99 | k6 scenario uses open model |
| pprof localhost-only | pprof bound to `localhost:6060` | Avoid leaking profiling internals | Config | pprof public → info leak | `curl` from remote host fails |
| No PII in logs | `slog` structured with request ID, no body/Authorization | Privacy | Logger | PII logged → compliance issue | Log inspection |
| SLO + error budget | 99.9% / p99 < 300 ms over 30 days; error budget = 1−SLO | Define reliability target | SLO config | No SLO → cannot measure reliability | Recording rules + promtool |
| Burn-rate alert | 14.4×/1h and 6×/6h → page; 1×/3d → ticket | Detect rapid budget consumption | Prometheus rules | No alert → slow degradation missed | `promtool test rules` passes |
| One change at a time | baseline → hypothesis → profile → one change → measure | Isolate cause of improvement | Process | Multiple changes → unknown cause | benchstat before/after single change |
| Deterministic benchmark | `b.ResetTimer()` after setup; `sink` used so compiler doesn't discard | Reproducible microbenchmarks | Benchmarks | Optimized away → false result | `go test -bench` stable |

### 5. Pitfalls, Edge Cases, and Failure Modes

- **Averages hide tail latency.** Reporting mean instead of p99 makes slow requests invisible. *Prevention:* always use percentiles; histogram buckets straddle the SLO. *Test:* baseline shows p99 ≫ p50.
- **Coordinated omission.** Closed-model load tests understate tail latency under saturation. *Prevention:* k6 open model (`constant-arrival-rate`). *Test:* open model p99 higher and more honest than closed.
- **Histogram without SLO buckets.** `histogram_quantile(0.99, ...)` returns garbage if no buckets near 300 ms. *Prevention:* place buckets around the SLO. *Test:* quantile returns sensible value near SLO.
- **pprof information leak.** pprof exposed publicly leaks heap/CPU internals. *Prevention:* bind pprof to `localhost:6060` only, behind auth. *Test:* remote `curl :6060/debug/pprof/` fails.
- **GC tuned wrong.** `GOGC=100` default may be too aggressive/high for the workload; `GOMEMLIMIT` caps memory. *Prevention:* compare both in soak test. *Test:* soak shows stable memory under chosen setting.
- **Goroutine leak.** Background goroutines accumulate over a soak. *Prevention:* `goleak` in tests; cancel contexts on shutdown. *Test:* `goleak` passes; goroutine count stable over 1 hour.
- **Slow DB doesn't crash service.** Unbounded DB wait times exhaust connections. *Prevention:* context timeouts, pool limits, degradation test. *Test:* slow DB → service responds (degraded) rather than hanging.
- **Optimization without measurement.** "It feels faster" is not evidence. *Prevention:* `benchstat` + k6 p99 before/after with numbers. *Test:* report shows measured improvement ≥ thresholds.
- **Exemplars missing.** Histogram buckets without exemplars can't be traced to a slow request. *Prevention:* enable exemplars, link to OTel traces. *Test:* trace shows which SQL query caused the delay.
- **No baseline.** Without a repeatable baseline, improvements can't be proven. *Prevention:* `docs/baseline.md` + repeatable k6 scenario. *Test:* running k6 twice gives similar p99.

### 6. Verification and Acceptance Mapping

| Milestone | Theory section that supports it | Concrete checks |
|---|---|---|
| M0 Baseline | §1 Overview, §3 Implementation (M0), §4 Percentiles/open model | Reproducible baseline + graph; `docs/baseline.md` has p50/p95/p99, RPS, error rate |
| M1 Metrics + SLO | §2 Instrumentation/SLO, §4 Histogram buckets/burn-rate | Dashboard shows RPS/errors/p99/saturation; SLO computed per endpoint; `promtool test rules` passes |
| M2 Profiling | §2 Profiling, §4 pprof localhost | CPU/heap/allocs/goroutine profiles captured; top-3 hotspots listed; `go test -bench` for two functions |
| M3 Optimization | §2 Optimization, §4 One change/benchstat | `benchstat` before/after; k6 p99 improved ≥ 20% or allocs/op reduced ≥ 30% with proof |
| M4 Traces + logs | §2 Traces/logs, §4 No PII/exemplars | Trace links HTTP request → SQL query; logs have `trace_id`; exemplars present |
| M5 Load + soak | §2 Load/soak, §4 GC/goroutine leak | 1-hour soak: no memory/goroutine growth; p99 stable; degradation test passes |
| M6 Report + defense | §6 Verification, §8 Additional material | `docs/perf-report.md` has numbers (not "faster"); runbook describes profile capture |

### 7. Test Coverage and Test Rewrite Requirements

**Test strategy.** Every skeleton component and milestone has corresponding tests. Tests are part of acceptance.

**What to test and why:**

- **Unit tests:** metrics labeling, histogram bucket correctness, SLO computation, `statusRecorder` status capture. *Why:* metrics must be accurate or SLOs lie.
- **Benchmark tests:** `go test -bench` for two hot functions before and after optimization. *Why:* prove allocation/CPU changes.
- **Integration tests:** Prometheus scrape endpoint returns metrics; Grafana reachable; pprof reachable on localhost. *Why:* prove the observability stack is wired.
- **End-to-end tests:** k6 run against the service records p99; baseline reproducible. *Why:* verifies the measurement loop.
- **Negative tests:** pprof unreachable from remote host (localhost-only); missing SLO buckets → quantile guarded.
- **Boundary/edge cases:** p99 at threshold, `http_req_failed rate<0.01`, max RPS, `GOMEMLIMIT` OOM boundary.
- **Failure scenarios:** DB slow (degradation), service under soak for memory growth, graceful shutdown with active k6 connections.
- **Concurrency tests:** `-race`, parallel k6 VUs, `goleak` after load.
- **Observability assertions:** metrics exposed with correct labels; logs contain `trace_id`/`request_id`; traces link handler to SQL.

**Runnable test examples:**

```go
// RED middleware records status and duration
func TestRedMiddlewareRecordsStatus(t *testing.T) {
	rr := httptest.NewRecorder()
	req := httptest.NewRequest(http.MethodGet, "/tasks", nil)
	redMiddleware(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusOK)
	})).ServeHTTP(rr, req)
	if rr.Code != http.StatusOK {
		t.Fatalf("got %d", rr.Code)
	}
	// assert metrics registry contains http_requests_total{method=GET,path=/tasks,status=200}
}
```

*Run:* `go test -race -count=1 ./internal/middleware/...`

```go
// pprof bound to localhost only
func TestPprofLocalhostOnly(t *testing.T) {
	// pprof server listens on 127.0.0.1:6060; remote connect is refused
}
```

*Run:* `go test -race -count=1 ./internal/pprof/...`

**Test environment:** testcontainers PostgreSQL; Prometheus/Grafana in Compose; k6 for load tests; env vars `HTTP_ADDR`, `PPROF_ADDR`, `DATABASE_URL`, `PROMETHEUS_ADDR`; deterministic assertions (fixed timestamps in tests).

**Run commands:**

```bash
make test              # go test -race -count=1 ./...
make bench             # go test -bench=. -benchmem ./internal/...
make benchstat         # benchstat before.txt after.txt
make k6                # k6 run load/beacon.k6.js
make test-race         # go test -race -count=1 ./...
make cover             # go test -coverprofile=coverage.out ./... && go tool cover -func=coverage.out
```

**Minimum coverage:** metrics + middleware packages ≥ 70%. Coverage proves exercised lines, not correctness — pair with behavior assertions (especially SLO and percentile correctness).

### 8. Additional Useful Material

**Checklist before marking a milestone done:**
- [ ] All acceptance items checked off.
- [ ] Baseline reproducible; p50/p95/p99 recorded.
- [ ] pprof localhost-only; profiles captured under load.
- [ ] At least one optimization proven by `benchstat` and p99 graph.
- [ ] SLO + error budget calculated; burn-rate alert verified with `promtool`.
- [ ] Trace links HTTP request → SQL query.
- [ ] 1-hour soak: no memory/goroutine leaks.
- [ ] Report has numbers, not "it got faster".

**Debugging tips and tools:**
- `curl -s localhost:8080/metrics | head` — Prometheus text format.
- `go tool pprof -http=:8080 localhost:6060/debug/pprof/profile` — visualize CPU profile.
- `go build -gcflags=-m` — escape analysis.
- `benchstat before.txt after.txt` — compare benchmarks.
- `promtool test rules` — validate SLO/alert rules.
- `docker compose logs` — container output.
- `go test -race -v` — race detection.
- `EXPLAIN (ANALYZE, BUFFERS)` — slow query diagnosis (TaskFlow material).

**Production considerations and trade-offs:**
- Open model load tests give honest tails but need enough VUs to sustain the arrival rate.
- `GOMEMLIMIT` caps memory but can increase GC CPU; tune based on soak results.
- pprof on localhost only in production; never expose profiling endpoints publicly.
- SLOs are service-level, not infrastructure-level; choose user-facing endpoints.
- Head 1–10% / tail error sampling keeps trace volume manageable.

**Self-check questions:**
1. What is RED, and which three signals does it measure per handler?
2. Why use percentiles (p99) instead of averages for latency?
3. What is coordinated omission, and how does k6's open model avoid it?
4. Why is pprof bound to localhost only?
5. What is the SLO and error budget for `GET /tasks`?

**Optional extensions:** OTel tail-based sampling, Grafana alerts (not just recording rules), `pprof` label-based profiling, continuous profiling, k6 browser tests, SLO burn-rate dashboards.

**Authoritative sources:** "Site Reliability Engineering" (SLOs, error budgets, RED/USE), Prometheus docs (histograms, recording rules), Go pprof docs, `benchstat` (x/perf), k6 docs (open/closed models), OTel semantic conventions.

### 9. Deeper Study Topics

- **Continuous profiling:** production profiling with low overhead (Project 05 is the foundation).
- **Distributed tracing advanced:** tail-based sampling, context propagation across services (Project 03 Mesh covers basic traces).
- **SLO burn-rate dashboards:** multiwindow alerts, error budget policy (SRE practice).
- **k6 advanced:** browser tests, thresholds, garbage collection scenarios.
- **Go runtime internals:** GC, escape analysis, `sync.Pool`, `GOMEMLIMIT`.
- **Observability at scale:** cardinality explosion in metrics, sampling strategies, metric vs log vs trace trade-offs.

---

## Business Logic, Rules, and Contracts

## Business Logic, Rules, and Contracts

### Domain model, entities, fields, relationships, invariants

This project measures an existing service; there is no new business domain. The entities measured are: HTTP requests (method, path, status, duration), DB queries (pool usage, query time), Go runtime (goroutines, allocations, GC cycles, memory), and k6 load (RPS, p99, error rate). Invariant: every handler emits RED metrics; every profile is captured under load.

### Main workflows and state transitions

- Baseline: capture p50/p95/p99 + RPS under k6 → record in `docs/baseline.md`.
- Profile: capture CPU/heap/allocs/goroutine/block/mutex under load → identify top 3 hotspots.
- Hypothesis → one change → re-measure with `benchstat` → record result in `docs/perf-report.md`.
- SLO: 99.9% successful `GET /tasks` over 30 days, p99 < 300 ms; error budget; burn-rate alert.

### Tenant isolation, authentication, authorization, and ownership rules

Not applicable (measurement project, no business domain). pprof bound to localhost/auth to avoid leaking internals.

### Validation rules and edge cases

- k6 thresholds: `p(99)<200`, `http_req_failed rate<0.01`.
- SLO buckets must cover the SLO latency; `histogram_quantile` without buckets around the SLO lies.
- Benchmark requires a `sink` so the compiler does not discard the result; `b.ResetTimer()` after preparation.

### API, database, event, and messaging contracts

**Prometheus metrics (minimum):**

| Metric | Type | Labels | Meaning |
|---|---|---|---|
| `http_requests_total` | counter | method, path, status | RED rate |
| `http_request_duration_seconds` | histogram | method, path | RED duration |
| `http_request_errors_total` | counter | method, path, status | RED errors (5xx) |
| `pg_pool_open_connections` | gauge | — | DB pool usage |
| `pg_query_duration_seconds` | histogram | query | DB query time |
| `go_goroutines` | gauge | — | goroutine count |
| `go_gc_duration_seconds` | histogram | — | GC pause |
| `go_mem_stats_alloc_bytes` | gauge | — | heap allocated |

**pprof profiles:** CPU (`profile`), heap (`heap`), allocs (`allocs`), goroutine (`goroutine`), block (`block`), mutex (`mutex`).

**k6:** open model `constant-arrival-rate` / `ramping-arrival-rate`; thresholds p99 and error rate; `maxVUs` to sustain load.

### Idempotency rules, retries, timeouts

Not applicable to measurement. Load test must not retry failed requests in a way that distorts p99; coordinated omission understates the tail — use open model.

### Transaction boundaries, locking, isolation level, consistency

Not applicable (inherits TaskFlow's Read Committed + optimistic locking).

### Observability contracts

- **RED:** Rate, Errors, Duration per handler.
- **USE:** Utilization, Saturation, Errors for DB pool and Go runtime.
- **Histogram quantiles:** `histogram_quantile(0.99, rate(http_request_duration_seconds_bucket[5m]))`.
- **SLO:** 99.9% successful `GET /tasks` over 30 days, p99 < 300 ms; error budget = `1 - SLO`.
- **Burn rate:** 14.4× over 1 h and 6× over 6 h → page; 1× over 3 days → ticket.
- **OTel:** span per handler + SQL; attributes `http.request.method`, `http.route`, `db.system`; exemplars link histogram to trace; sampling head 1–10% / tail for errors.
- **Logs:** `slog` structured with `trace_id`, `request_id`; no PII.

### Money, time, and precision rules

Not applicable. Latency measured in milliseconds; p99/p95/p50 percentiles, never average.

### Explicit out-of-scope items and non-goals

- No new business logic (reuses TaskFlow).
- No gRPC, no Kafka, no ClickHouse.
- No production deployment (local Compose/kind only).
- No alerting beyond burn-rate; no on-call rotation.

---

## Acceptance Criteria

### M0. Baseline — 5 h

- [ ] Choose a service (TaskFlow) and 3 endpoints: list, get, create.
- [ ] k6 scenario, baseline p50/p95/p99, RPS, error rate.
- [ ] Prometheus + Grafana in compose.
- [ ] Record the numbers in `docs/baseline.md`.
- [ ] **Verification:** there is a reproducible baseline and a graph.

### M1. Metrics and SLO — 6 h

- [ ] RED metrics on handlers, latency histogram.
- [ ] DB metrics: pool, query time.
- [ ] Grafana dashboard: RPS, errors, p99, saturation.
- [ ] SLO 99.9% / p99 < 300 ms, error budget.
- [ ] Recording rules + multiwindow burn-rate alert; verification via `promtool test rules`.
- [ ] **Verification:** the dashboard shows all three signals; the SLO is computed by a recording rule per endpoint.

### M2. Profiling — 8 h

- [ ] pprof endpoint (localhost/auth).
- [ ] CPU profile under load, heap, allocs, goroutine.
- [ ] Find the top 3 hotspots, record hypotheses.
- [ ] `go test -bench` for two hot functions.
- [ ] **Verification:** there are profiles and a list of hypotheses with percentages.

### M3. Optimization — 10 h

- [ ] Remove unnecessary allocations (prealloc, Builder, pool).
- [ ] Run `go build -gcflags=-m`, remove 1–2 escapes.
- [ ] Optimize JSON/DB query (TaskFlow material).
- [ ] Add/fix an index based on `EXPLAIN` (TaskFlow material).
- [ ] `benchstat` before/after for microbenchmarks.
- [ ] Re-run k6, record p99.
- [ ] **Verification:** p99 improved by at least 20% or allocs/op reduced by at least 30%, with proof.

### M4. Traces and logs — 7 h

- [ ] OTel SDK, span on handler + SQL.
- [ ] Export to Jaeger/Tempo.
- [ ] `slog` with `trace_id`, levels, no PII.
- [ ] Exemplars in the histogram.
- [ ] **Verification:** the trace shows which SQL query caused the delay.

### M5. Load and soak — 8 h

- [ ] k6: 1k RPS for 5 minutes, then soak for 1 hour.
- [ ] Monitor memory, GC, goroutines.
- [ ] Compare p99 and memory with `GOGC=100` and `GOMEMLIMIT=<limit>`.
- [ ] `goleak` in tests.
- [ ] Degradation test: the DB is slow, the service does not fail.
- [ ] **Verification:** no leaks or memory growth; latency is stable throughout the soak.

### M6. Report and defense — 6 h

- [ ] `docs/perf-report.md`: baseline → hypothesis → change → result.
- [ ] Before/after graphs.
- [ ] Runbook: how to capture a profile in production.
- [ ] Mock interview: pprof, GC, SLO, allocations.
- [ ] **Verification:** the report can be read in 10 minutes and contains numbers, not "it got faster".

### Definition of Done

- [ ] There is a baseline and a repeatable k6 scenario.
- [ ] pprof is available securely; CPU/heap/goroutine profiles have been captured.
- [ ] At least one optimization is proven by `benchstat` and a p99 graph.
- [ ] SLO and error budget are calculated; there is a burn-rate alert.
- [ ] A trace links the HTTP request and the SQL query.
- [ ] The soak test shows no memory or goroutine leaks.
- [ ] The report includes "before/after" and an explanation of trade-offs.
