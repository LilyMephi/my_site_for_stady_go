# Research: observability и SRE

**Дата:** 08.12.2026
**Проекты:** 05 (Beacon), 02/03/07/08
**Статус:** draft

## Вопросы

1. Как правильно сформулировать SLI/SLO?
2. Как считать error budget и burn rate?
3. Какие подводные камни у Prometheus histogram?
4. Что даёт OTel semantic conventions и sampling?
5. Какие pprof/runtime/trace инструменты нужны?

## Факты

- **SLI** — отношение хороших событий к валидным: `good / valid`. **SLO** — целевое значение SLI
  за окно (например, 99.9% за 30 дней). **Error budget** = `1 - SLO`.
  Источник: [Google SRE Workbook: Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/).
- **Burn rate** — скорость расходования бюджета относительно нормального темпа. Multiwindow
  multi-burn-rate алерты снижают шум: например, 14.4× за 1 час и 6× за 6 часов — page;
  1× за 3 дня — ticket. Источник: SRE Workbook.
- `histogram_quantile` считает квантиль по bucket'ам; ошибка зависит от границ. Нельзя усреднять
  квантили по подам; агрегируйте bucket'ы, а не `p95`.
  Источник: [Prometheus Histograms](https://prometheus.io/docs/practices/histograms/).
- Native histograms уменьшают cardinality/bucket overhead, но требуют поддержки.
- `rate`/`irate`/`increase` имеют разную семантику; `increase` экстраполирует, `irate` — последние
  две точки. Источник: [Prometheus Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/).
- OTel semantic conventions задают имена атрибутов (`http.request.method`, `url.path`,
  `db.system`, `messaging.system`); используйте их, а не свои.
  Источник: [OTel Semantic Conventions](https://opentelemetry.io/docs/concepts/semantic-conventions/).
- Sampling: head-based (решение в начале), tail-based (по результату); tail-based дороже, но ловит
  ошибки/медленные трейсы. Источник: [OTel Sampling](https://opentelemetry.io/docs/concepts/sampling/).
- Go: `runtime/metrics` даёт стабильные метрики; `debug.SetGCPercent`/`SetMemoryLimit`; `GODEBUG=gctrace=1`;
  `runtime/trace`+`go tool trace`; pprof labels (`pprof.Do`).
  Источники: [runtime/metrics](https://pkg.go.dev/runtime/metrics),
  [runtime/trace](https://pkg.go.dev/runtime/trace),
  [pprof labels](https://pkg.go.dev/runtime/pprof#Do).
- k6 executors: `constant-arrival-rate`, `ramping-arrival-rate`, `constant-vus`, `shared-iterations`;
  thresholds задают pass/fail. Источник: [k6 Executors](https://k6.io/docs/using-k6/scenarios/executors/).
- `GOMEMLIMIT` — soft limit; `GOGC` — trade-off CPU/память; не ставьте оба «наугад».
  Источник: [GC Guide](https://go.dev/doc/gc-guide).

## Mental models

- **SLI — это вопрос «что для пользователя хорошо?»** Не «CPU 80%», а «запрос успешен и быстр».
- **Error budget — бюджет на риск.** Он кончается → замедляем релизы, а не «героически чиним».
- **Метрика — не истина.** Гистограмма, bucket'ы и агрегация влияют на вывод.
- **Trace — это путь запроса.** Он отвечает «где», а метрика — «сколько».

## Следствия для 05

- Добавить SLI spec: good/valid events, окно, target.
- Добавить burn-rate math и multiwindow.
- Добавить histogram buckets/quantile caveats.
- Добавить OTel semconv, sampling, `runtime/metrics`, `runtime/trace`, pprof labels.
- Добавить k6 executors/thresholds.

## Заблуждения

- «Среднее latency — достаточно». Нет, хвост важнее.
- «p95 можно усреднять по подам». Нет.
- «SLO = SLA». Нет, SLO — внутренняя цель, SLA — контракт.
- «Больше метрик — лучше». Нет, cardinality и стоимость.
- «GOMEMLIMIT гарантирует отсутствие OOM». Нет, soft limit.

## Источники

- [Google SRE Workbook: Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/)
- [Prometheus Histograms](https://prometheus.io/docs/practices/histograms/)
- [OTel Semantic Conventions](https://opentelemetry.io/docs/concepts/semantic-conventions/)
- [OTel Sampling](https://opentelemetry.io/docs/concepts/sampling/)
- [k6 Executors](https://k6.io/docs/using-k6/scenarios/executors/)
- [runtime/metrics](https://pkg.go.dev/runtime/metrics)
- [runtime/trace](https://pkg.go.dev/runtime/trace)
- [GC Guide](https://go.dev/doc/gc-guide)
