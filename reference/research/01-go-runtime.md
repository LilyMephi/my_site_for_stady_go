# Research: Go, runtime и память

**Дата:** 08.12.2026
**Проекты:** 01 (база), 05 (performance)
**Статус:** draft
**Версия Go:** 1.27.4 (10.11.2026), см. `https://go.dev/doc/devel/release`.

## Вопросы

1. Где живут значения Go и когда включается GC?
2. Что такое GMP-модель и что реально задаёт `GOMAXPROCS`?
3. Как `GOGC` и `GOMEMLIMIT` влияют на CPU/память?
4. Что гарантирует memory model и как ловить data race?
5. Какие паттерны `context` и `errors` нужны в проекте 01?
6. Какие настройки `net/http` и `database/sql`/`pgx` обязательны?

## Факты

### Память и GC

- Go использует **трассирующий mark-sweep GC**; GC не перемещает объекты (non-moving).
  Источник: [A Guide to the Go Garbage Collector](https://go.dev/doc/gc-guide).
- Значения, чей lifetime неизвестен компилятору, **escape to the heap**; остальные могут жить на стеке.
  Escape analysis — функция контекста и компилятора, а не «правило языка».
  Источник: GC Guide, раздел “Where Go Values Live”.
- GC-цикл состоит из фаз mark/sweep/off; во время mark GC работает конкурентно с приложением.
  Источник: GC Guide, “The GC cycle”, “Latency”.
- `GOGC` задаёт целевой рост heap: `Target heap = Live heap + (Live heap + roots) * GOGC / 100`.
  Удвоение `GOGC` примерно удваивает memory overhead и примерно вдвое снижает GC CPU.
  Источник: GC Guide, “GOGC”.
- `GOMEMLIMIT` — **мягкий** лимит на память runtime; он не гарантирует отсутствие OOM и может
  привести к thrashing, если выставлен слишком низко. Для контейнера рекомендуют оставлять 5–10% headroom.
  Источник: GC Guide, “Memory limit”.
- Во время mark-фазы GC может забирать около 25% CPU; при memory limit есть ограничение примерно 50% CPU,
  чтобы избежать thrashing. Источник: GC Guide, “Latency”, “Memory limit”.
- `runtime.AddCleanup`, `weak.Pointer`, `runtime.SetFinalizer` позволяют реагировать на смерть объекта,
  но это низкоуровневые инструменты; для файлов/сокетов нужен явный `Close`.
  Источник: GC Guide, “Finalizers, cleanups, and weak pointers”.

### GMP и планировщик

- G — goroutine, M — OS thread, P — processor с локальной очередью. `GOMAXPROCS` задаёт число P,
  а не число горутин. Источник: [runtime package](https://pkg.go.dev/runtime),
  [runtime/proc.go](https://github.com/golang/go/blob/master/src/runtime/proc.go).
- Планировщик использует work-stealing: простаивающий P забирает работу у других P.
  Источник: `runtime/proc.go` (комментарии к scheduler), [runtime package](https://pkg.go.dev/runtime).
- Сетевые операции уходят в netpoller; блокирующие syscall могут создавать новый M.
  Источник: `runtime/proc.go`, `runtime/netpoll.go`.

### Memory model и race

- Go memory model задаёт **happens-before**: без синхронизации одновременный доступ к памяти,
  где хотя бы одна операция — запись, является data race. Источник: [Go Memory Model](https://go.dev/ref/mem).
- `sync/atomic` и каналы создают happens-before; `-race` ловит data race во время тестов.
  Источник: [Go Memory Model](https://go.dev/ref/mem), [Race Detector](https://go.dev/doc/articles/race_detector).

### Context

- `context.Context` несёт отмену, дедлайн и request-scoped значения; значения — исключение, не DI.
  Источник: [context package](https://pkg.go.dev/context).
- `WithCancelCause`, `Cause`, `WithoutCancel`, `AfterFunc` появились в Go 1.21+ и полезны для
  управляемой отмены. Источник: [context package](https://pkg.go.dev/context).

### Errors

- Ошибка — значение. `%w` создаёт цепочку, `errors.Is/As` проверяют её, `errors.Join` объединяет.
  Источник: [errors package](https://pkg.go.dev/errors), [Go blog: Working with Errors](https://go.dev/blog/error-handling-and-go).

### `log/slog`

- `slog` появился в Go 1.21 как структурированный логгер из stdlib: `Logger` + `Handler`.
  Источник: [log/slog](https://pkg.go.dev/log/slog), [Go 1.21 release notes](https://go.dev/doc/go1.21).
- `Logger` имеет `Debug/Info/Warn/Error`, `Log`, `LogAttrs`, `*Context`-варианты, `With`,
  `WithGroup`, `Enabled`, `Handler`. Источник: [log/slog#Logger](https://pkg.go.dev/log/slog#Logger).
- `Handler` — четыре метода: `Enabled`, `Handle`, `WithAttrs`, `WithGroup`. `Record` хранит
  `Time`, `Message`, `Level`, `PC` и атрибуты; имени метода логирования в `Record` нет.
  Источник: [log/slog#Handler](https://pkg.go.dev/log/slog#Handler), [log/slog#Record](https://pkg.go.dev/log/slog#Record).
- `HandlerOptions` задаёт `Level`, `AddSource`, `ReplaceAttr`; `NewJSONHandler`/`NewTextHandler`
  покрывают большинство случаев. `LogValuer` позволяет кастомно представить значение (redaction).
  Источник: [log/slog#HandlerOptions](https://pkg.go.dev/log/slog#HandlerOptions), [log/slog#LogValuer](https://pkg.go.dev/log/slog#LogValuer).
- `LevelDebug=-4`, `LevelInfo=0`, `LevelWarn=4`, `LevelError=8`; `LevelVar` меняет уровень на лету.
  Источник: [log/slog#Level](https://pkg.go.dev/log/slog#Level), [log/slog#LevelVar](https://pkg.go.dev/log/slog#LevelVar).

### HTTP и SQL-пул

- `http.Server` требует явных таймаутов: `ReadHeaderTimeout`, `ReadTimeout`, `WriteTimeout`,
  `IdleTimeout`, `MaxHeaderBytes`; `Shutdown` ждёт in-flight запросы.
  Источник: [net/http package](https://pkg.go.dev/net/http#Server).
- `database/sql` пул настраивается `SetMaxOpenConns`, `SetMaxIdleConns`, `SetConnMaxLifetime`,
  `SetConnMaxIdleTime`. Источник: [database/sql](https://pkg.go.dev/database/sql#DB).
- `pgxpool` имеет собственные `MaxConns`, `MinConns`, `MaxConnLifetime`, `MaxConnIdleTime`,
  `HealthCheckPeriod`. Источник: [pgxpool](https://pkg.go.dev/github.com/jackc/pgx/v5/pgxpool#Config).

## Mental models

- **Стек vs куча:** стек — быстрый и освобождается автоматически; куча — для значений, которые
  переживают функцию или чей размер неизвестен. Escape analysis — не «оптимизация ради оптимизации»,
  а объяснение, почему аллокации появляются.
- **GC — не бесплатный:** это trade-off CPU ↔ память. `GOGC` двигает точку, `GOMEMLIMIT` задаёт
  верхнюю границу, но не отменяет GC.
- **GMP:** P — это «право выполнять Go-код», M — поток ОС, G — задача. Блокирующий syscall освобождает P,
  поэтому тысячи горутин не равны тысячам потоков.
- **Context:** это дерево отмены, а не мешок для зависимостей.
- **Ошибки:** sentinel — для ожидаемых исходов, wrap — для контекста, typed — для деталей.

## Следствия для проектов

### 01 TaskFlow

- Объяснить, почему `context` идёт первым аргументом и почему `context.Background()` в handler ломает отмену.
- Показать три уровня ошибок и таблицу HTTP-маппинга.
- Добавить в §3.4 пул соединений: `MaxConns`, `MaxConnLifetime`, `MaxConnIdleTime`.
- В §3.2 объяснить таймауты сервера и что `WriteTimeout` ломает долгий streaming.
- В §3.10 объяснить `slog`: методы `Logger`, контракт `Handler`, `Record`, кастомный handler.
- В §3.5 добавить `-race`, `t.Cleanup`, table-driven, `httptest`, testcontainers.

### 05 Beacon

- Углубить GC: `GOGC`, `GOMEMLIMIT`, `runtime/metrics`, `debug.SetGCPercent`, `debug.SetMemoryLimit`.
- Добавить pprof labels, `runtime/trace`, `go tool trace`, `GODEBUG=gctrace=1`.
- Объяснить, что `GOMEMLIMIT` — soft limit, а не замена cgroups.

## Заблуждения

- «`GOMAXPROCS` — число горутин». Нет, это число P.
- «`GOMEMLIMIT` — жёсткий лимит». Нет, soft; OOM всё равно возможен.
- «GC останавливает весь мир». В Go GC в основном конкурентный; есть короткие STW-паузы.
- «`runtime.GC()` делает сборку детерминированной». Нет, он лишь запускает цикл.
- «Канал — это очередь с гарантией доставки». Нет, канал не переживает рестарт и не даёт at-least-once.
- «Context можно использовать для DI». Нет, это антипаттерн.

## Открытые вопросы

- Как в Go 1.27 влияет Green Tea GC на latency/throughput? Нужна отдельная проверка по release notes.
- Какие метрики `runtime/metrics` наиболее полезны для SLO в проекте 05?
- Нужно ли в курсе затрагивать `arena`/`unique`/`weak` или достаточно `AddCleanup`?

## Источники

- [A Guide to the Go Garbage Collector](https://go.dev/doc/gc-guide)
- [Go Memory Model](https://go.dev/ref/mem)
- [runtime package](https://pkg.go.dev/runtime)
- [runtime/proc.go](https://github.com/golang/go/blob/master/src/runtime/proc.go)
- [context package](https://pkg.go.dev/context)
- [errors package](https://pkg.go.dev/errors)
- [net/http package](https://pkg.go.dev/net/http)
- [log/slog](https://pkg.go.dev/log/slog)
- [Structured Logging with slog](https://go.dev/blog/slog)
- [Go 1.21 release notes](https://go.dev/doc/go1.21)
- [database/sql](https://pkg.go.dev/database/sql)
- [pgxpool](https://pkg.go.dev/github.com/jackc/pgx/v5/pgxpool)
- [Go 1.27 release notes](https://go.dev/doc/go1.27)
