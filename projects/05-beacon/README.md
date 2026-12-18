# Beacon

Performance and observability lab: baseline, pprof, benchmarks, metrics, traces, SLO, and load
tests on the service from project 01.

## Running

```bash
make up            # service + Prometheus + Grafana + Jaeger
make baseline      # k6, record baseline
make profile-cpu   # capture a 30-second CPU profile
make bench         # microbenchmarks
```

## Documentation

- **[PROJECT.md](./PROJECT.md)** — theory of pprof, allocations, GC, SLO, and the milestone plan.
- **[theory.html](./theory.html)** — the same theory as a standalone site: navigation, code highlighting, "copy code" button.
- [Project briefing](../../lessons/0005-project-beacon.html) — lesson with a quiz.
- [Cheatsheet](../../reference/go-cheatsheet.html) — pprof and test commands.

## Stack

Go · pprof · benchstat · k6 · Prometheus · Grafana · OpenTelemetry · Jaeger · Docker.

## Status

- [ ] M0. Baseline
- [ ] M1. Metrics and SLO
- [ ] M2. Profiling
- [ ] M3. Optimization
- [ ] M4. Traces and logs
- [ ] M5. Load and soak
- [ ] M6. Report and defense

## Definition of Done

There is a baseline and a repeatable k6 scenario; the optimization is proven by `benchstat` and a p99 graph; the soak test
shows no leaks; the report includes "before/after". The full checklist is in
[PROJECT.md §5](./PROJECT.md#5-definition-of-done).
