# Research: observability and SRE

**Date:** 08.12.2026
**Projects:** 05 (Beacon), 02/03/07/08
**Status:** draft

## Questions

1. How to formulate SLI/SLO correctly?
2. How to calculate error budget and burn rate?
3. What are the pitfalls of Prometheus histograms?
4. What do OTel semantic conventions and sampling provide?
5. Which pprof/runtime/trace tools are needed?

## Facts

- **SLI** — the ratio of good events to valid events: `good / valid`. **SLO** — the target SLI value
  over a window (for example, 99.9% over 30 days). **Error budget** = `1 - SLO`.
  Source: [Google SRE Workbook: Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/).
- **Burn rate** — the speed at which the budget is consumed relative to the normal pace. Multiwindow
  multi-burn-rate alerts reduce noise: for example, 14.4× over 1 hour and 6× over 6 hours — page;
  1× over 3 days — ticket. Source: SRE Workbook.
- `histogram_quantile` computes the quantile from buckets; the error depends on bucket boundaries. You
  cannot average quantiles across pods; aggregate buckets, not `p95`.
  Source: [Prometheus Histograms](https://prometheus.io/docs/practices/histograms/).
- Native histograms reduce cardinality/bucket overhead, but require support.
- `rate`/`irate`/`increase` have different semantics; `increase` extrapolates, `irate` uses the last
  two points. Source: [Prometheus Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/).
- OTel semantic conventions define attribute names (`http.request.method`, `url.path`,
  `db.system`, `messaging.system`); use them rather than your own.
  Source: [OTel Semantic Conventions](https://opentelemetry.io/docs/concepts/semantic-conventions/).
- Sampling: head-based (decision at the start), tail-based (based on the outcome); tail-based is more
  expensive, but catches errors/slow traces. Source: [OTel Sampling](https://opentelemetry.io/docs/concepts/sampling/).
- Go: `runtime/metrics` provides stable metrics; `debug.SetGCPercent`/`SetMemoryLimit`; `GODEBUG=gctrace=1`;
  `runtime/trace`+`go tool trace`; pprof labels (`pprof.Do`).
  Sources: [runtime/metrics](https://pkg.go.dev/runtime/metrics),
  [runtime/trace](https://pkg.go.dev/runtime/trace),
  [pprof labels](https://pkg.go.dev/runtime/pprof#Do).
- k6 executors: `constant-arrival-rate`, `ramping-arrival-rate`, `constant-vus`, `shared-iterations`;
  thresholds define pass/fail. Source: [k6 Executors](https://k6.io/docs/using-k6/scenarios/executors/).
- `GOMEMLIMIT` is a soft limit; `GOGC` is a CPU/memory trade-off; don't set both "at random".
  Source: [GC Guide](https://go.dev/doc/gc-guide).

## Mental models

- **An SLI is the question "what is good for the user?"** Not "CPU 80%", but "the request succeeded and was fast".
- **Error budget is a budget for risk.** When it runs out → slow down releases, rather than "heroically fixing things".
- **A metric is not the truth.** The histogram, buckets, and aggregation affect the conclusion.
- **A trace is the path of a request.** It answers "where", while a metric answers "how many".

## Implications for 05

- Add an SLI spec: good/valid events, window, target.
- Add burn-rate math and multiwindow.
- Add histogram buckets/quantile caveats.
- Add OTel semconv, sampling, `runtime/metrics`, `runtime/trace`, pprof labels.
- Add k6 executors/thresholds.

## Misconceptions

- "Average latency is enough." No, the tail matters more.
- "p95 can be averaged across pods." No.
- "SLO = SLA." No, SLO is an internal target, SLA is a contract.
- "More metrics is better." No, consider cardinality and cost.
- "GOMEMLIMIT guarantees no OOM." No, it is a soft limit.

## Sources

- [Google SRE Workbook: Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/)
- [Prometheus Histograms](https://prometheus.io/docs/practices/histograms/)
- [OTel Semantic Conventions](https://opentelemetry.io/docs/concepts/semantic-conventions/)
- [OTel Sampling](https://opentelemetry.io/docs/concepts/sampling/)
- [k6 Executors](https://k6.io/docs/using-k6/scenarios/executors/)
- [runtime/metrics](https://pkg.go.dev/runtime/metrics)
- [runtime/trace](https://pkg.go.dev/runtime/trace)
- [GC Guide](https://go.dev/doc/gc-guide)
