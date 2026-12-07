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
> и кнопкой «скопировать код». Markdown ниже остаётся каноническим исходником.

### 3.1. Бенчмарки, которым можно верить

```go
func BenchmarkParseTask(b *testing.B) {
    b.ReportAllocs()
    input := []byte(`{"title":"write docs","status":"todo"}`)
    b.ResetTimer()
    for i := 0; i < b.N; i++ {
        var t Task
        if err := json.Unmarshal(input, &t); err != nil {
            b.Fatal(err)
        }
    }
}
```

Правила:

- `b.ResetTimer()` после подготовки данных.
- `b.ReportAllocs()` — аллокации часто важнее наносекунд.
- Не используйте результат, который компилятор может выбросить; сохраняйте его в глобальную
  переменную-приёмник (sink). `b.ReportMetric` — для собственных единиц, он не заменяет sink.
- `-benchmem` для аллокаций, `-count=10` для стабильности. `-cpu=1,2,4` проверяет чувствительность
  к `GOMAXPROCS`, а не стабильность.
- Сравнивайте через `benchstat old.txt new.txt`, а не «на глаз».
- Микробенчмарк не равен продакшену: кэш, сеть, БД и конкурентность меняют картину.

### 3.2. pprof: где на самом деле болит

Подключение:

```go
import _ "net/http/pprof"

go func() {
    _ = http.ListenAndServe("localhost:6060", nil)
}()
```

Этот вариант использует `http.DefaultServeMux`. Если основной сервер тоже на нём, pprof окажется на публичном
порту. Для прода поднимите отдельный mux или закройте pprof авторизацией.

Профили:

| Профиль | Что показывает | Когда |
|---|---|---|
| `profile` | CPU | высокая latency/CPU |
| `heap` | живые объекты | рост памяти |
| `allocs` | все аллокации | GC pressure |
| `goroutine` | стеки горутин | утечки, блокировки |
| `block` | блокировки на каналах/мьютексах | задержки |
| `mutex` | contention | драки за lock |

`block` и `mutex` по умолчанию выключены. Включите `runtime.SetBlockProfileRate(1)` и
`runtime.SetMutexProfileFraction(1)`, иначе профили будут пустыми.

```bash
go tool pprof -http=:8081 http://localhost:6060/debug/pprof/profile?seconds=30
go tool pprof -http=:8081 http://localhost:6060/debug/pprof/heap
go tool pprof -http=:8081 http://localhost:6060/debug/pprof/goroutine
```

Читайте **top** и **flame graph**. Ищите не «медленную функцию», а путь, который даёт наибольшую долю
CPU/аллокаций. В проде включайте pprof только на localhost или за auth: профиль раскрывает внутренности.

### 3.3. Аллокации и escape analysis

```bash
go build -gcflags="-m -m" ./... 2>&1 | grep -E "escapes|moved to heap"
```

Типичные причины escape:

- возврат `&x`: объект обычно перемещается в кучу, потому что должен жить после возврата; компилятор может
  оставить его на стеке только после инлайна и доказательства, что указатель не утечёт;
- интерфейс, в который кладут значение;
- замыкание, захватывающее переменную;
- слишком большой объект для стека;
- `[]byte` ↔ `string` конверсии.

Практика:

- Предварительно выделяйте слайсы: `make([]T, 0, n)`.
- `strings.Builder` вместо `+` в цикле.
- `sync.Pool` для часто создаваемых буферов (но измеряйте: pool не бесплатен).
- Не оптимизируйте всё: сначала профиль, потом точечные изменения.

### 3.4. Структуры данных и GC

- **Slice** растёт амортизированно: для небольших слайсов capacity примерно удваивается, для больших растёт
  примерно на 25%. Частые `append` без `make` дают лишние копирования.
- **Map** — хеш-таблица; итерация неупорядочена; конкурентная запись паникует. Для конкурентных счётчиков —
  `sync.Map` только при определённом профиле доступа, иначе `Mutex`.
- **String** неизменяем; `[]byte(s)` копирует. Для парсинга используйте `[]byte` и избегайте лишних конверсий.
- **GC**: `GOGC` задаёт целевой рост heap; `GOMEMLIMIT` — мягкий лимит. Уменьшение `GOGC` снижает память,
  но повышает CPU. Настраивайте по профилю, а не по совету из статьи.
- `GODEBUG=gctrace=1` показывает паузы и частоту GC.

### 3.5. Утечки горутин

Причины:

- горутина пишет в канал, который никто не читает;
- читает из канала, который никто не пишет;
- `time.Ticker` не остановлен;
- HTTP-клиент без `Timeout` и с незакрытым `resp.Body` (`defer resp.Body.Close()`);
- забытый `cancel()` у context.

Диагностика: профиль `goroutine` (с `debug=2` — стеки), `goleak.VerifyTestMain` в тестах, метрика
`go_goroutines`. Правило: у каждой горутины должен быть владелец и путь завершения.

### 3.6. Нагрузочное тестирование

- **k6** — сценарии на JS, метрики p95/p99, thresholds.
- **Open model** (постоянный RPS) лучше отражает прод, чем closed model (N пользователей в цикле). В closed
  model генератор ждёт ответа: при деградации сервера нагрузка падает, и хвост занижается (coordinated
  omission). Open model держит arrival rate постоянным.
- **Warmup** обязателен: соединения, кэши, пулы и GC. JIT в Go нет, но прогрев кэшей и пулов всё равно
  влияет на первые минуты теста.
- **Coordinated omission**: если генератор ждёт ответа, он занижает хвост. k6 с `constant-arrival-rate` помогает.
- Смотрите p50/p95/p99, а не среднее. Среднее скрывает хвост.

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

### 3.7. Метрики, SLO и алерты

- **RED**: Rate (RPS), Errors, Duration (latency).
- **USE**: Utilization, Saturation, Errors — для ресурсов.
- **Histogram** для latency, а не average. Квантили считайте в Prometheus (`histogram_quantile`).
- **SLI** — измерение, **SLO** — цель, **error budget** — допустимая доля ошибок.
- Алерт по **burn rate**: 14.4× за 1 час и 6× за 6 часов — страница; 1× за 3 дня — тикет. Это схема
  multiwindow из SRE Workbook.
- Не алертите на каждый 5xx: шум убивает on-call.

Пример SLO: 99.9% успешных `GET /tasks` за 30 дней, p99 < 300 мс.

### 3.8. Трейсы и логи

- OTel span на handler, на SQL-запрос, на внешний вызов. Атрибуты: `http.method`, `http.route`,
  `db.statement` (без PII), `messaging.system`.
- **Sampling**: head-based 1–10% в проде, tail-based для ошибок.
- **Exemplars** связывают метрику с трейсом.
- Логи структурные (`slog`), с `trace_id`, `request_id`, без паролей и токенов.

### 3.9. Метод оптимизации

1. **Измерь** baseline: latency, RPS, allocs, CPU, память.
2. **Сформулируй гипотезу**: «60% времени — JSON-сериализация».
3. **Подтверди профилем**: top/flame graph.
4. **Измени одну вещь**.
5. **Измерь снова** тем же сценарием.
6. **Запиши результат** и откати, если стало хуже.

Без шага 3 это не оптимизация, а гадание.

Оптимизация SQL и JSON — по материалу проекта 01; здесь вы измеряете эффект и фиксируете цифры.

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
