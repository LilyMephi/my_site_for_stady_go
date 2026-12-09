# Проект 05 — Beacon: производительность и наблюдаемость

> Часть курса «Middle Go». Миссия: [MISSION.md](../../MISSION.md).
> Брифинг: [урок 0005](../../lessons/0005-project-beacon.html).
> **Уровень:** middle+ · **Время:** 40–50 ч · **Предпосылки:** проект 01 (работающий HTTP-сервис с БД).

## Содержание

- [1. Цель и контекст рынка](#1-цель-и-контекст-рынка)
- [2. Что вы освоите](#2-что-вы-освоите)
- [3. Теория](#3-теория)
  - [3.1. Бенчмарки, которым можно верить](#31-бенчмарки-которым-можно-верить)
  - [3.2. pprof: где на самом деле болит](#32-pprof-где-на-самом-деле-болит)
  - [3.3. Аллокации и escape analysis](#33-аллокации-и-escape-analysis)
  - [3.4. Структуры данных и GC](#34-структуры-данных-и-gc)
  - [3.5. Утечки горутин](#35-утечки-горутин)
  - [3.6. Нагрузочное тестирование](#36-нагрузочное-тестирование)
  - [3.7. Метрики, SLO и алерты](#37-метрики-slo-и-алерты)
  - [3.8. Трейсы и логи](#38-трейсы-и-логи)
  - [3.9. Метод оптимизации](#39-метод-оптимизации)
  - [3.10. SLO и метрики: точные формулировки](#310-slo-и-метрики-точные-формулировки)
- [4. План реализации](#4-план-реализации)
- [5. Definition of Done](#5-definition-of-done)
- [6. Self-review и вопросы на интервью](#6-self-review-и-вопросы-на-интервью)
- [7. Источники](#7-источники)

## 1. Цель и контекст рынка

Взять сервис из проекта 01 (или синтетический API) и превратить его в **измеряемую систему**: бенчмарки,
pprof, метрики, трейсы, SLO, нагрузочные тесты и отчёт «до/после».

Зачем это рынку: highload и профилирование — ядро российского рынка (Ozon, SearchInform, САЛАИР), а
observability обязательна в **58%** зарубежных вакансий. Performance-роли в США платят $148–246k (Salesforce
в выборке). Умение не «оптимизировать наугад», а находить bottleneck по профилю — ключевой дифференциатор.

**Главный win:** вы можете показать график p99 до/после и объяснить каждое изменение цифрами, а не ощущениями.

## 2. Что вы освоите

| Тема | Теория | Практика | Доказательство |
|---|---|---|---|
| Бенчмарки | §3.1 | `testing.B`, `benchstat` | `*_test.go` |
| pprof | §3.2 | CPU/heap/block/mutex | профили |
| Аллокации | §3.3 | escape analysis, `sync.Pool` | отчёт |
| GC | §3.4 | `GOGC`, `GOMEMLIMIT` | графики |
| Утечки | §3.5 | `goleak`, goroutine profile | тест |
| Нагрузка | §3.6 | k6, open model, percentiles | отчёт |
| SLO | §3.7 | RED, histogram, error budget | дашборд |
| Трейсы | §3.8 | OTel, spans, exemplars | Jaeger |

## 3. Теория

> **Веб-версия этого раздела:** [theory.html](./theory.html) — с навигацией, подсветкой кода
> и печатной вёрсткой. Markdown ниже остаётся каноническим исходником.

### 3.1. Бенчмарки, которым можно верить

**Зачем это знать.** «Стало быстрее» без цифр — не оптимизация. Бенчмарк нужен, чтобы отделить
гипотезу от реальности и не оптимизировать то, что не болит.

**Mental model.** Бенчмарк — эксперимент с контролируемыми условиями. Микробенчмарк измеряет функцию,
а не прод: кэш, сеть, БД и конкурентность меняют картину.

**Worked example.** Бенчмарк с `sink`, чтобы компилятор не выбросил результат. Пример проверяется
командой `go test -run . -bench . -benchtime=1x` в `scripts/check_go_examples.py`.

```go
// verified: go test
package main

import (
    "encoding/json"
    "testing"
)

type Task struct {
    Title  string `json:"title"`
    Status string `json:"status"`
}

var sink Task

func BenchmarkParseTask(b *testing.B) {
    input := []byte(`{"title":"write docs","status":"todo"}`)
    b.ReportAllocs()
    b.ResetTimer()
    for i := 0; i < b.N; i++ {
        var t Task
        if err := json.Unmarshal(input, &t); err != nil {
            b.Fatal(err)
        }
        sink = t
    }
}
```

- `b.ResetTimer()` — после подготовки данных.
- `b.ReportAllocs()` — аллокации часто важнее наносекунд.
- Результат нельзя выбрасывать: сохраняйте в глобальный sink. `b.ReportMetric` не заменяет sink.
- `-benchmem` — аллокации, `-count=10` — стабильность, `-cpu=1,2,4` — чувствительность к `GOMAXPROCS`.
- Сравнивайте через `benchstat old.txt new.txt`, а не «на глаз».

**Failure modes.**

- Бенчмарк без sink — компилятор выбросил работу.
- `b.ResetTimer` до подготовки — в результат попала подготовка.
- Один прогон — шум.
- Микробенчмарк выдают за прод.

**Проверь себя.** Зачем sink? Что делает `-count`? Почему `-cpu` — не стабильность? Когда нужен
`benchstat`?

**Источники:** [testing package](https://pkg.go.dev/testing#B),
[benchstat](https://pkg.go.dev/golang.org/x/perf/cmd/benchstat).

### 3.2. pprof: где на самом деле болит

**Зачем это знать.** Профиль показывает, где CPU/память, а не где «кажется». Без профиля оптимизация
превращается в гадание.

**Mental model.** Профиль — это выборка. `profile` — CPU, `heap` — живые объекты, `allocs` — все
аллокации, `goroutine` — стеки, `block`/`mutex` — ожидания. `block`/`mutex` по умолчанию выключены.

```go
// verified: go build
package main

import (
    "net/http"
    "net/http/pprof"
)

func startPprof(addr string) *http.Server {
    mux := http.NewServeMux() // separate from the public server
    mux.HandleFunc("/debug/pprof/", pprof.Index)
    mux.HandleFunc("/debug/pprof/cmdline", pprof.Cmdline)
    mux.HandleFunc("/debug/pprof/profile", pprof.Profile)
    mux.HandleFunc("/debug/pprof/symbol", pprof.Symbol)
    mux.HandleFunc("/debug/pprof/trace", pprof.Trace)

    srv := &http.Server{Addr: addr, Handler: mux}
    go func() { _ = srv.ListenAndServe() }()
    return srv
}

func main() {}
```

Отдельный mux не пересекается с публичным сервером; в продакшене добавьте аутентификацию или
bind на loopback. Импорт `_ "net/http/pprof"` нужен только для регистрации на `DefaultServeMux`.

| Профиль | Что показывает | Когда |
|---|---|---|
| `profile` | CPU | высокая latency/CPU |
| `heap` | живые объекты | рост памяти |
| `allocs` | все аллокации | GC pressure |
| `goroutine` | стеки горутин | утечки, блокировки |
| `block` | блокировки на каналах/мьютексах | задержки |
| `mutex` | contention | драки за lock |

`block` и `mutex` по умолчанию выключены: `runtime.SetBlockProfileRate(1)`,
`runtime.SetMutexProfileFraction(1)`. `pprof.Do`/`pprof.Labels` добавляют метки запроса.

```bash
go tool pprof -http=:8081 http://localhost:6060/debug/pprof/profile?seconds=30
go tool pprof -http=:8081 http://localhost:6060/debug/pprof/heap
go tool pprof -http=:8081 http://localhost:6060/debug/pprof/goroutine
```

**Failure modes.**

- pprof на публичном порту — утечка внутренностей.
- `block`/`mutex` не включены — пустой профиль.
- Смотрят top, а не flame graph — теряют путь.
- Профиль снят без нагрузки — нерелевантно.

**Проверь себя.** Чем `heap` отличается от `allocs`? Зачем `SetBlockProfileRate`? Почему pprof нельзя
на публичный порт? Что даёт flame graph?

**Источники:** [Go Diagnostics](https://go.dev/doc/diagnostics),
[runtime/pprof](https://pkg.go.dev/runtime/pprof).

### 3.3. Аллокации и escape analysis

**Зачем это знать.** Аллокации — это GC pressure и latency. Но оптимизировать их нужно после профиля,
а не «на всякий случай».

**Mental model.** Значение живёт на стеке, если компилятор доказал, что оно не переживёт функцию.
Иначе — escape to heap. Escape analysis — функция контекста, а не правило языка.

```bash
go build -gcflags="-m -m" ./... 2>&1 | grep -E "escapes|moved to heap"
```

Типичные причины escape:

- возврат `&x` — объект должен жить после возврата;
- интерфейс, в который кладут значение;
- замыкание, захватывающее переменную;
- слишком большой объект для стека;
- `[]byte` ↔ `string` конверсии.

Практика: `make([]T, 0, n)`, `strings.Builder`, `sync.Pool` для буферов, reuse JSON decoder.
`sync.Pool` не бесплатен — измеряйте.

**Failure modes.**

- Prealloc без измерения — лишняя память.
- `sync.Pool` для редких объектов — overhead.
- `[]byte(s)` в цикле — копии.
- Оптимизация без профиля — не туда.

**Проверь себя.** Когда значение escape'ит? Почему `&x` часто в куче? Зачем `strings.Builder`? Когда
`sync.Pool` помогает?

**Источники:** [GC Guide](https://go.dev/doc/gc-guide),
[Go Blog: Profiling](https://go.dev/blog/pprof).

### 3.4. Структуры данных и GC

**Зачем это знать.** GC — это trade-off CPU ↔ память. `GOGC`/`GOMEMLIMIT` двигают точку, но не
отменяют сборку.

**Mental model.** Slice растёт амортизированно; map — хеш-таблица; string неизменяем. GC конкурентный,
non-moving, mark-sweep. `GOGC` задаёт целевой рост heap, `GOMEMLIMIT` — мягкий лимит.

- Slice: для небольших capacity ≈2×, для больших ≈1.25× (implementation detail).
- Map: итерация неупорядочена; конкурентная запись паникует; `sync.Map` — для особого профиля.
- String: `[]byte(s)` копирует; для парсинга — `[]byte`.
- GC: `GOGC` — target heap; `GOMEMLIMIT` — soft limit; `GODEBUG=gctrace=1` — трейс.
- `runtime/metrics` — стабильные метрики; `debug.SetGCPercent`/`SetMemoryLimit` — управление.

**Failure modes.**

- `GOGC=off` без памяти — OOM.
- `GOMEMLIMIT` ниже live heap — thrashing.
- `sync.Map` вместо mutex — медленнее.
- Конкурентная запись в map — panic.

**Проверь себя.** Чем `GOGC` отличается от `GOMEMLIMIT`? Почему `GOMEMLIMIT` soft? Когда `sync.Map`?
Почему map нельзя писать конкурентно?

**Источники:** [GC Guide](https://go.dev/doc/gc-guide),
[runtime/metrics](https://pkg.go.dev/runtime/metrics).

### 3.5. Утечки горутин

**Зачем это знать.** Горутина, которая никогда не завершится, держит память и соединения. Профиль
`goroutine` и `goleak` ловят это раньше, чем OOM.

**Mental model.** У каждой горутины должен быть владелец и путь завершения. Канал, ticker, HTTP body,
context — типичные источники утечек.

Причины:

- горутина пишет в канал, который никто не читает;
- читает из канала, который никто не пишет;
- `time.Ticker` не остановлен;
- HTTP-клиент без `Timeout` и незакрытым `resp.Body`;
- забытый `cancel()` у context.

Диагностика: профиль `goroutine` (`debug=2`), `goleak.VerifyTestMain`, метрика `go_goroutines`.

**Failure modes.**

- `defer resp.Body.Close()` забыт — соединение/горутина.
- `Ticker.Stop()` не вызван — утечка.
- `context.Background()` — отмена не доходит.
- Нет владельца — никто не завершает.

**Проверь себя.** Почему горутина на канале может утечь? Зачем `goleak`? Что закрывает `resp.Body`?
Как найти утечку?

**Источники:** [goleak](https://github.com/uber-go/goleak),
[runtime/pprof](https://pkg.go.dev/runtime/pprof).

### 3.6. Нагрузочное тестирование

**Зачем это знать.** p99 на проде важнее среднего. Closed model занижает хвост; open model держит
arrival rate.

**Mental model.** Нагрузочный тест — это модель прода. Open model (постоянный RPS) лучше отражает
реальность, чем closed (N пользователей в цикле). Coordinated omission занижает хвост.

- k6: сценарии на JS, метрики p95/p99, thresholds.
- Open model: `constant-arrival-rate`, `ramping-arrival-rate`.
- Closed model: `constant-vus` — при деградации нагрузка падает.
- Warmup: соединения, кэши, пулы, GC.
- Смотрите p50/p95/p99, а не среднее.

```js
import http from "k6/http";
import { check } from "k6";

export const options = {
  scenarios: {
    steady: {
      executor: "constant-arrival-rate",
      rate: 1000,
      timeUnit: "1s",
      duration: "5m",
      preAllocatedVUs: 100,
      maxVUs: 500,
    },
  },
  thresholds: {
    http_req_duration: ["p(99)<200"],
    http_req_failed: ["rate<0.01"],
  },
};

export default function () {
  const res = http.get("http://localhost:8080/api/v1/tasks?limit=20");
  check(res, { "status 200": (r) => r.status === 200 });
}
```

**Failure modes.**

- Closed model — заниженный хвост.
- Нет `maxVUs` — тест не добивает нагрузку.
- Нет warmup — первые минуты искажают.
- Среднее вместо p99 — хвост скрыт.

**Проверь себя.** Чем open model отличается от closed? Что такое coordinated omission? Зачем
`maxVUs`? Почему p99 важнее среднего?

**Источники:** [k6 Executors](https://k6.io/docs/using-k6/scenarios/executors/),
[k6 Thresholds](https://k6.io/docs/using-k6/thresholds/).

### 3.7. Метрики, SLO и алерты

**Зачем это знать.** Алерт на каждый 5xx — шум. SLO и burn rate дают бюджет на риск и осмысленные
страницы.

**Mental model.** SLI — измерение, SLO — цель, error budget — допустимая доля ошибок. Burn rate —
скорость расходования бюджета.

- **RED**: Rate, Errors, Duration.
- **USE**: Utilization, Saturation, Errors.
- **Histogram** для latency, не average; квантили — `histogram_quantile`.
- **SLI** = good / valid; **SLO** = цель за окно; **error budget** = `1 - SLO`.
- **Burn rate**: 14.4× за 1 час и 6× за 6 часов — page; 1× за 3 дня — ticket.
- Не алертите на каждый 5xx.

Пример SLO: 99.9% успешных `GET /tasks` за 30 дней, p99 < 300 мс.

**Failure modes.**

- Среднее latency — хвост скрыт.
- `histogram_quantile` без bucket'ов вокруг SLO — врёт.
- Алерт на каждый 5xx — шум.
- SLO без error budget policy — бюджет есть, решения нет.

**Проверь себя.** Чем SLI отличается от SLO? Как считается burn rate? Почему average недостаточно?
Зачем bucket'ы?

**Источники:** [SRE Workbook](https://sre.google/workbook/alerting-on-slos/),
[Prometheus Histograms](https://prometheus.io/docs/practices/histograms/).

### 3.8. Трейсы и логи

**Зачем это знать.** Метрики говорят «сколько», трейсы — «где», логи — «что именно». Без корреляции
по `trace_id` поиск причины медленный.

**Mental model.** Span — операция, trace — путь запроса, `traceparent` — связь. Логи должны содержать
`trace_id`/`request_id`, но не PII.

- OTel span на handler, SQL, внешний вызов.
- Атрибуты: `http.request.method`, `http.route`, `db.system`, `messaging.system`.
- Sampling: head-based 1–10%, tail-based для ошибок.
- Exemplars связывают метрику с трейсом.
- `slog` структурный, с `trace_id`, `request_id`, без паролей/токенов.

**Failure modes.**

- Нет propagation — трейс обрывается.
- Логи без `trace_id` — нельзя связать.
- PII в логах — утечка.
- 100% sampling — дорого.

**Проверь себя.** Чем span отличается от trace? Зачем `traceparent`? Что такое exemplar? Какие поля
обязательны в логе?

**Источники:** [OpenTelemetry Go](https://pkg.go.dev/go.opentelemetry.io/otel),
[OTel Semantic Conventions](https://opentelemetry.io/docs/concepts/semantic-conventions/).

### 3.9. Метод оптимизации

**Зачем это знать.** Без метода оптимизация превращается в случайные изменения и регрессии.

**Mental model.** Baseline → гипотеза → профиль → одно изменение → измерение → запись. Без профиля
это не оптимизация, а гадание.

1. Измерь baseline: latency, RPS, allocs, CPU, память.
2. Сформулируй гипотезу: «60% времени — JSON».
3. Подтверди профилем: top/flame graph.
4. Измени одну вещь.
5. Измерь снова тем же сценарием.
6. Запиши результат; откати, если хуже.

**Failure modes.**

- Несколько изменений сразу — неясно, что помогло.
- Нет baseline — не с чем сравнить.
- Профиль без нагрузки — нерелевантно.
- Нет записи — результат забыт.

**Проверь себя.** Зачем baseline? Почему одно изменение? Что делать, если стало хуже? Где хранить
результат?

**Источники:** [Go Blog: Profiling](https://go.dev/blog/pprof).

### 3.10. SLO и метрики: точные формулировки

**Mental model.** SLO — ответ на «что для пользователя хорошо?». SLI — `good/valid`; SLO — цель;
error budget — риск. Метрика — не истина: гистограммы и агрегация влияют на вывод.

**SLI/SLO.** Пример: доля `GET /tasks` с `2xx/3xx` и временем < 300 мс среди валидных запросов;
SLO 99.9% за 30 дней; error budget = `1 - SLO`. Источник:
[SRE Workbook](https://sre.google/workbook/alerting-on-slos/).

**Burn rate.** 14.4×/1ч и 6×/6ч — page; 1×/3д — ticket. Числа следуют из бюджета, а не магия.

**Histogram.** `histogram_quantile` зависит от bucket'ов; не усредняйте p95 по подам; bucket'ы вокруг
SLO; native histograms уменьшают cardinality. Источник:
[Prometheus Histograms](https://prometheus.io/docs/practices/histograms/).

**OTel.** Semantic conventions (`http.request.method`, `url.path`, `db.system`), head/tail sampling,
`TracerProvider`/`BatchSpanProcessor`/`Resource`. Источники:
[OTel Semantic Conventions](https://opentelemetry.io/docs/concepts/semantic-conventions/),
[OTel Sampling](https://opentelemetry.io/docs/concepts/sampling/).

**Go runtime.** `runtime/metrics`, `debug.SetGCPercent`/`SetMemoryLimit`, `GODEBUG=gctrace=1`,
`runtime/trace` + `go tool trace`, pprof labels. Источники:
[runtime/metrics](https://pkg.go.dev/runtime/metrics),
[runtime/trace](https://pkg.go.dev/runtime/trace).

**k6.** `constant-arrival-rate`, `ramping-arrival-rate`, `constant-vus`, `shared-iterations`;
thresholds; `maxVUs`. Источник: [k6 Executors](https://k6.io/docs/using-k6/scenarios/executors/).

**Failure modes.**

- SLI без окна/доли — неизмерим.
- Усреднение p95 — неверный квантиль.
- Bucket'ы не покрывают SLO.
- Head sampling 1% — ошибки не видны.

**Проверь себя.** Чем SLI отличается от SLO? Как считается burn rate? Почему нельзя усреднять p95?
Зачем bucket'ы вокруг SLO?

**Источники:** [SRE Workbook](https://sre.google/workbook/alerting-on-slos/),
[Prometheus Histograms](https://prometheus.io/docs/practices/histograms/),
[OTel Semantic Conventions](https://opentelemetry.io/docs/concepts/semantic-conventions/).

## 4. План реализации

### M0. Baseline — 5 ч

- [ ] Выбрать сервис (TaskFlow) и 3 endpoint'а: list, get, create.
- [ ] k6-сценарий, baseline p50/p95/p99, RPS, error rate.
- [ ] Prometheus + Grafana в compose.
- [ ] Зафиксировать цифры в `docs/baseline.md`.

**Acceptance:** есть воспроизводимый baseline и график.

### M1. Метрики и SLO — 6 ч

- [ ] RED-метрики на handler'ы, histogram latency.
- [ ] Метрики БД: пул, время запросов.
- [ ] Дашборд Grafana: RPS, errors, p99, saturation.
- [ ] SLO 99.9% / p99 < 300 мс, error budget.
- [ ] Recording rules + multiwindow burn-rate alert; проверка через `promtool test rules`.

**Acceptance:** дашборд показывает все три сигнала; SLO вычисляется recording rule'ом по каждому endpoint'у.

### M2. Профилирование — 8 ч

- [ ] pprof-эндпоинт (localhost/auth).
- [ ] CPU-профиль под нагрузкой, heap, allocs, goroutine.
- [ ] Найти топ-3 hotspot'а, записать гипотезы.
- [ ] `go test -bench` для двух горячих функций.

**Acceptance:** есть профили и список гипотез с долями.

### M3. Оптимизация — 10 ч

- [ ] Убрать лишние аллокации (prealloc, Builder, pool).
- [ ] Прогнать `go build -gcflags=-m`, убрать 1–2 escape.
- [ ] Оптимизировать JSON/DB-запрос (материал проекта 01).
- [ ] Добавить/поправить индекс по EXPLAIN (материал проекта 01).
- [ ] `benchstat` до/после для микробенчмарков.
- [ ] Повторить k6, записать p99.

**Acceptance:** p99 улучшен минимум на 20% или allocs/op снижены минимум на 30%, с доказательством.

### M4. Трейсы и логи — 7 ч

- [ ] OTel SDK, span на handler + SQL.
- [ ] Экспорт в Jaeger/Tempo.
- [ ] `slog` с `trace_id`, уровнями, без PII.
- [ ] Exemplars в histogram.

**Acceptance:** по трейсу видно, какой SQL дал задержку.

### M5. Нагрузка и soak — 8 ч

- [ ] k6: 1k RPS 5 минут, затем soak 1 час.
- [ ] Мониторинг памяти, GC, goroutines.
- [ ] Сравнить p99 и память при `GOGC=100` и `GOMEMLIMIT=<ваш лимит>`.
- [ ] `goleak` в тестах.
- [ ] Тест на деградацию: БД медленная, сервис не падает.

**Acceptance:** нет утечек и роста памяти; latency стабилен на протяжении soak.

### M6. Отчёт и защита — 6 ч

- [ ] `docs/perf-report.md`: baseline → гипотеза → изменение → результат.
- [ ] Графики до/после.
- [ ] Runbook: как снять профиль в проде.
- [ ] Mock-интервью: pprof, GC, SLO, аллокации.

**Acceptance:** отчёт читается за 10 минут и содержит цифры, а не «стало быстрее».

## 5. Definition of Done

- Есть baseline и повторяемый k6-сценарий.
- pprof доступен безопасно; сняты CPU/heap/goroutine профили.
- Минимум одна оптимизация доказана `benchstat` и графиком p99.
- SLO и error budget посчитаны; есть алерт по burn rate.
- Трейс связывает HTTP-запрос и SQL.
- Soak-тест не показывает утечек памяти и горутин.
- Отчёт содержит «до/после» и объяснение trade-offs.

## 6. Self-review и вопросы на интервью

- Чем `heap` отличается от `allocs` в pprof?
- Как найти утечку горутин?
- Что такое escape analysis и как его читать?
- Как `GOGC` и `GOMEMLIMIT` влияют на latency?
- Почему среднее latency бесполезно?
- Что такое coordinated omission?
- Чем open model нагрузка отличается от closed?
- Как построить SLO и алерт по burn rate?
- Как связать метрику с трейсом?
- Когда `sync.Pool` вредит?

## 7. Источники

- [Go Blog: Profiling Go Programs](https://go.dev/blog/pprof)
- [Go Diagnostics](https://go.dev/doc/diagnostics) · [`runtime/pprof`](https://pkg.go.dev/runtime/pprof)
- [Package `runtime/trace`](https://pkg.go.dev/runtime/trace)
- [k6 Docs](https://k6.io/docs/) · [Prometheus Docs](https://prometheus.io/docs/)
- [Google SRE Book](https://sre.google/books/) — SLO, error budget, on-call.
- [OpenTelemetry Go](https://pkg.go.dev/go.opentelemetry.io/otel)
- [`log/slog`](https://pkg.go.dev/log/slog) · [goleak](https://github.com/uber-go/goleak)
- [benchstat](https://pkg.go.dev/golang.org/x/perf/cmd/benchstat)
