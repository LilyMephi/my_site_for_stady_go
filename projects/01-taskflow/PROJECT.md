# Проект 01 — TaskFlow: production-ready REST API

> Часть курса «Middle Go». Миссия: [MISSION.md](../../MISSION.md).
> Брифинг: [урок 0001](../../lessons/0001-project-taskflow.html).
> **Уровень:** база Go · **Время:** 40–50 ч · **Предпосылки:** опыт C++/другого языка и pet-проекты.
> Go-синтаксис освежим по ходу, а Go-специфику (context, errors, interfaces, tests) разберём с нуля.

## Содержание

- [1. Цель и контекст рынка](#1-цель-и-контекст-рынка)
- [2. Что вы освоите](#2-что-вы-освоите)
- [3. Теория](#3-теория)
  - [3.1. Архитектура: handler → service → repo](#31-архитектура-handler--service--repo)
  - [3.2. HTTP-сервер, который не падает](#32-http-сервер-который-не-падает)
  - [3.3. Ошибки и их HTTP-маппинг](#33-ошибки-и-их-http-маппинг)
  - [3.4. PostgreSQL: схема, индексы, транзакции](#34-postgresql-схема-индексы-транзакции)
  - [3.5. Тестирование без иллюзий](#35-тестирование-без-иллюзий)
  - [3.6. Надёжность: shutdown, идемпотентность, лимиты](#36-надёжность-shutdown-идемпотентность-лимиты)
  - [3.7. Docker и CI](#37-docker-и-ci)
  - [3.8. Trade-offs и частые ошибки](#38-trade-offs-и-частые-ошибки)
- [4. План реализации](#4-план-реализации)
- [5. Definition of Done](#5-definition-of-done)
- [6. Self-review и вопросы на интервью](#6-self-review-и-вопросы-на-интервью)
- [7. Источники](#7-источники)

## 1. Цель и контекст рынка

Собрать **TaskFlow** — API для командного трекера задач: пользователи, команды, задачи, комментарии, статусы.
Не «todo на выходные», а сервис, который запускается одной командой, имеет миграции, тесты, CI и runbook.

Зачем это рынку: в анализе `go_middle_market.md` PostgreSQL встречается в **43%** вакансий РФ и **44%** зарубежных,
Docker — в 29% и 25%, а «отказоустойчивость и выдерживаемые нагрузки» — прямая цитата из вакансии Ozon. Почти каждое
собеседование Middle Go начинается с HTTP, SQL и тестов. TaskFlow закрывает этот минимум одним артефактом.

**Главный win:** после проекта вы можете с нуля поднять сервис с БД, объяснить каждое решение и показать его в GitHub.

## 2. Что вы освоите

| Тема | Теория | Практика | Доказательство |
|---|---|---|---|
| Go: структуры, интерфейсы, композиция | §3.1 | слои и DI без фреймворка | `internal/` пакеты |
| Ошибки | §3.3 | `%w`, `errors.Is/As`, маппинг в HTTP | таблица ошибок |
| Context | §3.2 | таймауты, отмена, shutdown | `main.go` |
| `net/http` | §3.2 | роутер, middleware, JSON | handlers |
| PostgreSQL | §3.4 | схема, индексы, EXPLAIN, транзакции | `migrations/`, `repo.go` |
| Тесты | §3.5 | table-driven, `httptest`, testcontainers | `*_test.go` |
| Надёжность | §3.6 | idempotency, rate limit, retries | middleware |
| Docker/CI | §3.7 | multi-stage, GitHub Actions | `Dockerfile`, workflow |

## 3. Теория

> **Веб-версия этого раздела:** [theory.html](./theory.html) — с навигацией, подсветкой кода
> и печатной вёрсткой. Markdown ниже остаётся каноническим исходником.

### 3.1. Архитектура: handler → service → repo

**Зачем это знать.** TaskFlow — не набор ручек, а сервис, который должен переживать изменения:
новые поля, правила, источники данных. Слои нужны не для «красоты», а чтобы изменение в SQL не ломало
HTTP-контракт, а бизнес-правило можно было протестировать без сети и базы.

**Mental model.** Запрос идёт внутрь: `HTTP → handler → service → repo → PostgreSQL`. Зависимости
направлены внутрь, к домену. Domain-типы не знают ни про `net/http`, ни про `pgx`; handler не знает
SQL, repo не знает HTTP-коды. Это позволяет менять транспорт и хранилище независимо.

```text
HTTP → middleware → handler → service → repo → PostgreSQL
                                  │
                                  └── domain types / errors
```

**Механика.** У каждого слоя одна ответственность:

- **handler** — разбирает HTTP, валидирует вход, вызывает service и маппит результат/ошибку в HTTP.
  Он не открывает транзакцию и не пишет SQL.
- **service** — бизнес-правила и границы транзакций: «нельзя закрыть задачу без исполнителя»,
  «нельзя дважды списать деньги». Здесь живут инварианты.
- **repo** — доступ к данным: SQL, `pgx`, маппинг строк в domain-типы. Он не решает, можно ли
  выполнять операцию.
- **domain** — типы, значения и sentinel-ошибки. Он не импортирует инфраструктуру.

Интерфейс объявляет **потребитель**. Если service нужен `TaskRepo`, интерфейс живёт в пакете `task`,
а не в пакете `postgres`. Тогда тест подставляет fake, а repo может быть pgx, memory или внешним API.
Это правило из [Go Code Review Comments](https://go.dev/wiki/CodeReviewComments#interfaces).

DI — руками, в `main.go`: pool → repo → service → handler. Это 30 строк, которые видно целиком.
`wire`/`fx` добавляйте, когда граф действительно вырастет, а не заранее.

**Worked example: `POST /tasks`.**

1. Handler проверяет `Content-Type`, ограничивает тело, декодирует JSON и валидирует поля.
2. Handler вызывает `service.CreateTask(ctx, cmd)`; `ctx` — от `r.Context()`, не `Background()`.
3. Service проверяет бизнес-правила, открывает транзакцию и вызывает `repo.Insert`.
4. Repo делает `INSERT ... RETURNING id, version, created_at`.
5. Service коммитит транзакцию и возвращает domain-объект.
6. Handler отдаёт `201 Created`, `Location: /api/v1/tasks/{id}` и JSON.

Ошибка на любом шаге поднимается наверх как значение; handler маппит её в HTTP-код, не раскрывая
внутренности.

**Failure modes.**

- Handler вызывает repo напрямую — бизнес-правило размазывается по HTTP-слою.
- Интерфейс объявлен в пакете repo — service зависит от конкретной реализации.
- Domain импортирует `net/http` — домен нельзя переиспользовать и тестировать без HTTP.
- Service возвращает `http.StatusConflict` — транспорт протекает в бизнес-логику.
- Транзакция открыта в handler — границы транзакции не совпадают с бизнес-операцией.
- Циклические импорты из-за «общего» пакета `models`.

**Проверь себя.** Где должна жить проверка «нельзя закрыть задачу без исполнителя»? Где должен жить
интерфейс `TaskRepo`? Что произойдёт с тестами, если service начнёт принимать `*http.Request`?

### 3.2. HTTP-сервер, который не падает

**Зачем это знать.** HTTP — это контракт и бюджет времени. Без таймаутов один медленный клиент держит
горутину и соединение; без корректных кодов клиент не понимает, повторять ли запрос; без graceful
shutdown деплой рвёт in-flight запросы.

**Mental model.** У каждого запроса есть три бюджета: время, байты и отмена. Таймауты ограничивают
время, `MaxBytesReader`/`MaxHeaderBytes` — байты, `context` — отмену. Middleware — это цепочка
функций `func(http.Handler) http.Handler`, где порядок важен.

**Таймауты.** Минимальный набор для `http.Server`:

```go
srv := &http.Server{
    Addr:              ":8080",
    Handler:           mux,
    ReadHeaderTimeout: 5 * time.Second,  // slowloris
    ReadTimeout:       10 * time.Second,
    WriteTimeout:      20 * time.Second, // осторожно: ломает долгий streaming
    IdleTimeout:       60 * time.Second,
    MaxHeaderBytes:    1 << 20,
}
```

`ReadHeaderTimeout` защищает от slowloris; `ReadTimeout` ограничивает чтение всего запроса;
`WriteTimeout` — запись ответа; `IdleTimeout` — keep-alive. Для SSE/streaming `WriteTimeout` должен
быть больше или управляться через [`http.ResponseController`](https://pkg.go.dev/net/http#ResponseController).
Поля и значения по умолчанию — в [net/http Server](https://pkg.go.dev/net/http#Server).

**HTTP-семантика.** Метод и код — часть контракта, а не украшение:

| Метод | Safe | Idempotent | Когда использовать |
|---|---|---|---|
| `GET` | да | да | чтение |
| `HEAD` | да | да | метаданные без тела |
| `PUT` | нет | да | полная замена ресурса |
| `PATCH` | нет | нет* | частичное обновление |
| `DELETE` | нет | да | удаление |
| `POST` | нет | нет | создание/команда |

\* `PATCH` можно сделать идемпотентным, но это свойство конкретной реализации, а не метода.
Источник: [RFC 9110 §9](https://www.rfc-editor.org/rfc/rfc9110.html#name-method-definitions).

Коды, которые нужно различать:

| Код | Когда |
|---|---|
| `201 Created` | ресурс создан; добавьте `Location` |
| `202 Accepted` | работа принята, но не завершена |
| `204 No Content` | успех без тела |
| `400 Bad Request` | синтаксис/тело не разобраны |
| `401 Unauthorized` | нет/невалидна аутентификация |
| `403 Forbidden` | аутентификация есть, прав нет |
| `404 Not Found` | ресурса нет (или скрываем существование) |
| `409 Conflict` | конфликт версии/уникальности |
| `413 Content Too Large` | тело больше лимита |
| `415 Unsupported Media Type` | неверный `Content-Type` |
| `422 Unprocessable Content` | синтаксис валиден, семантика нет |
| `429 Too Many Requests` | rate limit; добавьте `Retry-After` |

Источник: [RFC 9110 §15](https://www.rfc-editor.org/rfc/rfc9110.html#name-status-codes).

**Условные запросы.** Для `PATCH /tasks/{id}` используйте `ETag`/`If-Match` или поле `version`.
Клиент присылает версию, сервер обновляет только при совпадении и возвращает `409`, если версия
устарела. Это optimistic concurrency: дешевле блокировки и хорошо работает в REST.
Источник: [RFC 9110 §13](https://www.rfc-editor.org/rfc/rfc9110.html#name-conditional-requests).

**Роутинг.** С Go 1.22 стандартный `ServeMux` умеет методы и path-параметры:

```go
mux.HandleFunc("GET /api/v1/tasks/{id}", h.Get)
mux.HandleFunc("POST /api/v1/tasks", h.Create)
```

Этого достаточно для проекта. `chi` добавляет группы и middleware-стек; берите, если стандартного
мало, но объясните на интервью, что именно вы получили.

**Middleware.** Порядок: recover → request ID → logging → auth → rate limit → handler. Recovery
пишет stack в лог, но наружу отдаёт `500` без деталей. Request ID должен попадать в лог и в ответ.

**JSON.** Ограничивайте тело (`http.MaxBytesReader`), отключайте неизвестные поля
(`DisallowUnknownFields`), проверяйте `Content-Type`, не доверяйте `id` из тела — берите из path.
`MaxBytesReader` возвращает `*http.MaxBytesError`; маппьте её в `413`.
Источник: [net/http MaxBytesReader](https://pkg.go.dev/net/http#MaxBytesReader).

**Worked example.** Минимальный разбор тела запроса: проверка `Content-Type`, лимит байтов,
запрет неизвестных полей и защита от второго JSON-значения в том же теле. Пример собирается
командой `go build` в `scripts/check_go_examples.py`; `413` и `400` маппятся на границе handler.

```go
// verified: go build
package main

import (
    "encoding/json"
    "errors"
    "io"
    "mime"
    "net/http"
)

type createTask struct {
    Title    string `json:"title"`
    Assignee string `json:"assignee"`
}

func decodeCreate(w http.ResponseWriter, r *http.Request) (createTask, error) {
    mediaType, _, err := mime.ParseMediaType(r.Header.Get("Content-Type"))
    if err != nil || mediaType != "application/json" {
        return createTask{}, errors.New("unsupported media type")
    }
    r.Body = http.MaxBytesReader(w, r.Body, 1<<20) // 1 MiB
    dec := json.NewDecoder(r.Body)
    dec.DisallowUnknownFields()

    var cmd createTask
    if err := dec.Decode(&cmd); err != nil {
        var tooLarge *http.MaxBytesError
        if errors.As(err, &tooLarge) {
            return createTask{}, tooLarge // caller maps to 413
        }
        return createTask{}, err // caller maps to 400
    }
    if err := dec.Decode(&struct{}{}); err != io.EOF {
        return createTask{}, errors.New("body must contain a single JSON object")
    }
    if cmd.Title == "" {
        return createTask{}, errors.New("title is required")
    }
    return cmd, nil
}

func main() {}
```

`errors.As` обязателен: `MaxBytesReader` возвращает `*http.MaxBytesError`, а не sentinel.
`Content-Type` сравнивайте через `mime.ParseMediaType`: клиент вправе прислать
`application/json; charset=utf-8` ([RFC 9110 §8.3](https://www.rfc-editor.org/rfc/rfc9110.html#name-content-type)).
Второй `Decode` ловит `{"title":"a"}{"title":"b"}` — иначе лишние данные молча игнорируются.

**Context.** В handler создавайте дочерний context с таймаутом от `r.Context()`. Не используйте
`context.Background()` внутри запроса: вы разрываете отмену. Если нужен фоновый процесс, который
должен пережить запрос, это явное решение, а не случайность.

**Graceful shutdown.** По `SIGTERM` перестаньте принимать новые соединения и дайте текущим до 10 секунд.
Если `ListenAndServe` вернул ошибку, процесс должен завершиться с ненулевым кодом, а не молча
залогировать её:

```go
func run() error {
    ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
    defer stop()

    errCh := make(chan error, 1)
    go func() {
        if err := srv.ListenAndServe(); err != nil && !errors.Is(err, http.ErrServerClosed) {
            errCh <- err
        }
    }()

    var runErr error
    select {
    case runErr = <-errCh:
        slog.Error("server", "err", runErr)
    case <-ctx.Done():
    }

    shutdownCtx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
    defer cancel()
    _ = srv.Shutdown(shutdownCtx)
    return runErr
}

func main() {
    if err := run(); err != nil {
        os.Exit(1)
    }
}
```

**Failure modes.**

- Нет таймаутов — медленный клиент держит горутину и соединение.
- `context.Background()` в handler — отмена не доходит до БД и downstream.
- `WriteTimeout` меньше времени streaming — SSE/WebSocket рвётся.
- Нет `MaxBytesReader` — большой JSON съедает память.
- `id` берётся из тела — клиент может изменить чужой ресурс.
- `ListenAndServe` ошибка только логируется — процесс висит без порта.
- Middleware в неправильном порядке — auth обходится recover'ом или rate limit не видит пользователя.

**Проверь себя.** Чем `ReadHeaderTimeout` отличается от `ReadTimeout`? Что вернуть при устаревшей
версии ресурса? Почему `WriteTimeout` опасен для SSE? Что произойдёт, если убрать `defer stop()`?

### 3.3. Ошибки и их HTTP-маппинг

**Зачем это знать.** В Go ошибка — значение. Если не выстроить таксономию, внутренние детали
(имена таблиц, SQL, пути) утекают клиенту, а `errors.Is` перестаёт работать.

**Mental model.** Три уровня: **sentinel** — ожидаемый исход (`ErrNotFound`), **wrap** — контекст
(`fmt.Errorf("get task %d: %w", id, err)`), **typed** — детали (`ValidationError{Field: "title"}`).
На границе handler маппит ошибку в транспорт, не наоборот.

```go
var (
    ErrNotFound  = errors.New("not found")
    ErrConflict  = errors.New("conflict")
    ErrForbidden = errors.New("forbidden")
)

func mapError(err error) (int, string) {
    switch {
    case errors.Is(err, ErrNotFound):
        return http.StatusNotFound, "not found"
    case errors.Is(err, ErrConflict):
        return http.StatusConflict, "conflict"
    case errors.Is(err, ErrForbidden):
        return http.StatusForbidden, "forbidden"
    default:
        return http.StatusInternalServerError, "internal error"
    }
}
```

- `%w` сохраняет цепочку; `%v` — нет, поэтому `errors.Is` перестанет работать.
- `errors.Is` проверяет sentinel, `errors.As` — тип; `errors.Join` объединяет несколько ошибок.
  Источник: [errors package](https://pkg.go.dev/errors).
- `pgx.ErrNoRows` (или `sql.ErrNoRows` для `database/sql`) — ожидаемый `404`, а не `500`.
- `ValidationError` должен реализовать `Error()` и, при необходимости, `Unwrap()`.

**HTTP-маппинг.** Держите таблицу в одном месте, чтобы не расползались разные коды для одного исхода:

| Ошибка | HTTP | Комментарий |
|---|---|---|
| `ErrNotFound` | `404` | или `403`, если скрываете существование |
| `ErrConflict` | `409` | версия/уникальность |
| `ErrForbidden` | `403` | аутентификация есть, прав нет |
| `ValidationError` | `422` | семантика полей |
| `ErrUnauthenticated` | `401` | нет/невалиден токен |
| `ErrRateLimited` | `429` | добавьте `Retry-After` |
| прочее | `500` | логируйте с request ID, наружу — стабильный код |

Не отдавайте `err.Error()` наружу для `500`: там могут быть имена таблиц, SQL и пути. Логируйте
внутреннюю ошибку с request ID, клиенту — стабильный код.

**Failure modes.**

- `%v` вместо `%w` — `errors.Is` не находит sentinel.
- `pgx.ErrNoRows` утекает как `500`.
- Один sentinel на все случаи — невозможно различить `404` и `409`.
- `ValidationError` без `Error()`/`Unwrap()` — `errors.As` не работает.
- Внутренняя ошибка отдаётся клиенту — утечка схемы/путей.
- Ошибка логируется без request ID — нельзя связать с запросом.

**Проверь себя.** Чем `errors.Is` отличается от `errors.As`? Почему `%w` важен? Какой код вернуть,
если `INSERT` нарушил unique constraint? Что логировать при `500`?

### 3.4. PostgreSQL: схема, индексы, транзакции

**Зачем это знать.** Почти каждое собеседование Middle Go начинается с SQL: схема, индекс, план,
транзакция. Ошибка здесь стоит дороже, чем в HTTP-слое: данные теряются или блокируются.

**Mental model.** PostgreSQL — это MVCC-база: читатель видит снимок и не блокирует писателя;
писатель не блокирует читателя. Индекс — структура под конкретный запрос, а не «ускорение всего».
Транзакция — граница атомарности и изоляции.

Схема (упрощённо):

```sql
create extension if not exists citext;

create table users (
    id            bigserial primary key,
    email         citext not null unique,
    password_hash text not null,
    created_at    timestamptz not null default now()
);

create table teams (
    id         bigserial primary key,
    name       text not null,
    created_at timestamptz not null default now()
);

create table tasks (
    id          bigserial primary key,
    team_id     bigint not null references teams(id) on delete cascade,
    title       text not null check (length(title) between 1 and 200),
    description text not null default '',
    status      text not null check (status in ('todo','doing','done')),
    assignee_id bigint references users(id),
    version     bigint not null default 1,
    created_at  timestamptz not null default now(),
    updated_at  timestamptz not null default now()
);

create index tasks_team_created_idx on tasks (team_id, created_at desc, id desc);
create index tasks_team_status_created_idx on tasks (team_id, status, created_at desc, id desc);
create index tasks_assignee_idx on tasks (assignee_id) where assignee_id is not null;
```

**Индексы.** Индекс нужен под конкретный запрос. Для ленты без фильтра — `(team_id, created_at desc,
id desc)`. Для фильтра по статусу — `(team_id, status, created_at desc, id desc)`. `id` в конце нужен
как tiebreaker для keyset-пагинации. Для «мои задачи» — partial index по `assignee_id`.
Проверяйте `EXPLAIN (ANALYZE, BUFFERS)`, а не гадайте. Индекс замедляет вставки и занимает место —
не индексируйте всё. Типы индексов: B-tree, hash, GiST, SP-GiST, GIN, BRIN
([Index Types](https://www.postgresql.org/docs/current/indexes-types.html)).

**MVCC и VACUUM.** Старые версии строк не исчезают сразу: их убирает `VACUUM`. Долгие транзакции
держат снимок и мешают cleanup, поэтому «idle in transaction» — плохой паттерн.
Источник: [Concurrency Control](https://www.postgresql.org/docs/current/mvcc.html).

**Изоляция.** В PostgreSQL три реальных уровня:

| Уровень | Dirty read | Nonrepeatable read | Phantom | Serialization anomaly |
|---|---|---|---|---|
| Read Committed | нет | да | да | да |
| Repeatable Read | нет | нет | нет* | **да** |
| Serializable | нет | нет | нет | нет |

\* PostgreSQL RR сильнее стандарта и не допускает фантомы, но допускает write skew и другие
serialization anomalies. Источник: [Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html).

- `Read Committed` — по умолчанию; каждый запрос видит снимок на момент начала запроса.
- `Repeatable Read` — снимок на момент начала транзакции; при конфликте обновления возможен `40001`.
- `Serializable` — SSI: отслеживает read/write dependencies и прерывает транзакцию с `40001`.
  При `40001` повторяйте **всю транзакцию** с новым снимком.
- `SERIALIZABLE READ ONLY DEFERRABLE` ждёт безопасный снимок; это единственный случай, когда
  Serializable блокируется, а RR — нет.

**Блокировки.** Строчные: `FOR UPDATE`, `FOR NO KEY UPDATE`, `FOR SHARE`, `FOR KEY SHARE`.
`FOR UPDATE` блокирует строку до конца транзакции; `FOR NO KEY UPDATE` слабее и не блокирует
`FOR KEY SHARE`. `SKIP LOCKED` — для очередей, не для денег. Порядок блокировок должен быть
одинаковым во всех транзакциях, иначе дедлок. PostgreSQL сам завершает одну из транзакций при
дедлоке; ловите `40P01` и повторяйте. Источник:
[Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html).

**Keyset-пагинация.** `OFFSET` прост, но на больших таблицах сканирует и выбрасывает строки. Keyset:

```sql
select id, title, status, created_at
from tasks
where team_id = $1
  and (created_at, id) < ($2, $3)
order by created_at desc, id desc
limit $4;
```

Для первой страницы — без `where`. `id` в `order by` и в сравнении обязателен: иначе одинаковые
`created_at` дадут нестабильный порядок.

**Оптимистичная блокировка.** Для конкурентного обновления задачи:

```sql
update tasks
set title = $1, version = version + 1, updated_at = now()
where id = $2 and version = $3
returning version;
```

Если `RowsAffected() == 0` — версия устарела, отдайте `409`. Альтернатива — `select ... for update`,
но она держит блокировку дольше и хуже масштабируется.

**N+1.** Список задач + исполнители: один запрос с `join` или batch-запрос по `id = any($1)`.
Цикл с `QueryRow` внутри — классическая ошибка.

**Миграции.** `goose` (или `atlas`), только вперёд, в репозитории. Не меняйте уже применённые миграции.
Для несовместимых изменений — expand/contract: добавить колонку → заполнить → переключить код →
удалить старую. `CREATE INDEX CONCURRENTLY` не блокирует запись, но не может выполняться внутри
транзакции.

**Пул.** `pgxpool` настраивается `MaxConns`, `MinConns`, `MaxConnLifetime`, `MaxConnIdleTime`,
`HealthCheckPeriod` ([pgxpool](https://pkg.go.dev/github.com/jackc/pgx/v5/pgxpool#Config)).
`database/sql` — `SetMaxOpenConns`, `SetMaxIdleConns`, `SetConnMaxLifetime`, `SetConnMaxIdleTime`
([database/sql](https://pkg.go.dev/database/sql#DB)). Слишком маленький пул — очередь; слишком
большой — нагрузка на БД и память.

**Практика.** Для каждого индекса в проекте сохраните вывод `EXPLAIN (ANALYZE, BUFFERS)` до и после
и добавьте вывод в README. Это готовый ответ на вопрос «как вы выбирали индекс».

**Failure modes.**

- Нет индекса под запрос — seq scan на большой таблице.
- `OFFSET 100000` — глубокий скан и выброс строк.
- N+1 в списке задач — latency растёт линейно.
- Долгая транзакция — bloat, блокировки, vacuum не успевает.
- `Read Committed` для инварианта, который требует Serializable — write skew.
- Разный порядок блокировок — дедлоки.
- `23505` не обработан — `500` вместо `409`.
- Пул исчерпан — запросы ждут, latency растёт.
- Миграция «руками» в prod — невоспроизводимая схема.

**Проверь себя.** Почему PostgreSQL RR не допускает phantom, но допускает write skew? Когда нужен
`FOR UPDATE`, а когда `FOR NO KEY UPDATE`? Почему keyset лучше `OFFSET`? Что делать при `40001`?
Зачем `EXPLAIN (ANALYZE, BUFFERS)`, а не просто `EXPLAIN`?

### 3.5. Тестирование без иллюзий

**Зачем это знать.** Тест — это не «галочка», а способ зафиксировать поведение. Если тест не падает
при поломке правила, он бесполезен.

**Mental model.** Пирамида: много unit-тестов на service, меньше handler-тестов через `httptest`,
немного интеграционных с реальной БД. Моки — на границах (repo, внешний клиент), а не на каждом шаге.
Тестируйте поведение, а не реализацию.

- **Table-driven** — стандарт: `tests := []struct{...}`, `t.Run`, `t.Parallel`.
- **httptest** — без сети: `httptest.NewRequest`, `httptest.NewRecorder`.
- **Интеграционные** — testcontainers-go поднимает PostgreSQL; миграции накатываются в `TestMain`.
  Это ловит ошибки SQL, которые fake-repo не поймает.
- **`-race`** — обязателен в CI. Гонки в тестах — тоже баги.
- **`t.Cleanup`** — освобождайте ресурсы детерминированно.
- **Fuzzing** — `FuzzXxx` для парсеров/валидаторов; полезен для JSON и path-параметров.
- **Покрытие** — ориентир 70% для service, но не цель. 100% покрытия при отсутствии assert'ов
  бесполезно.

**Worked example: table-driven service test.**

```go
func TestCreateTask(t *testing.T) {
    tests := []struct {
        name    string
        cmd     CreateTask
        wantErr error
    }{
        {"ok", CreateTask{Title: "write docs"}, nil},
        {"empty title", CreateTask{}, ErrValidation},
        {"no assignee", CreateTask{Title: "x", Status: StatusDone}, ErrConflict},
    }
    for _, tt := range tests {
        t.Run(tt.name, func(t *testing.T) {
            t.Parallel()
            svc := NewService(fakeRepo{})
            _, err := svc.CreateTask(context.Background(), tt.cmd)
            if !errors.Is(err, tt.wantErr) {
                t.Fatalf("got %v, want %v", err, tt.wantErr)
            }
        })
    }
}
```

**Критерий качества.** Тест должен падать, если сломать бизнес-правило. Если тест зелёный при удалении
проверки — это не тест, а декорация.

**Failure modes.**

- Только happy path — ошибки не покрыты.
- Нет `-race` — гонки проходят в CI.
- Fake repo скрывает SQL — интеграционные ошибки не ловятся.
- Тест зависит от локальной БД — CI нестабилен.
- Покрытие как цель — тесты без assert'ов.
- `t.Parallel` без `t.Cleanup` — общие ресурсы ломаются.
- Flaky-тесты игнорируются — доверие к CI падает.

**Проверь себя.** Зачем нужен testcontainers, если есть fake repo? Что ловит `-race`? Почему
покрытие 100% не гарантирует качество? Где место fuzzing?

### 3.6. Надёжность: shutdown, идемпотентность, лимиты

**Зачем это знать.** Клиент может повторить запрос из-за таймаута; сеть может моргнуть; один
пользователь может занять все ресурсы. Надёжность — это не «добавить retry», а сделать повтор
безопасным.

**Mental model.** Retry — это усиление нагрузки. Идемпотентность — лицензия на retry. Health —
два разных вопроса: «процесс жив?» и «можно ли отправлять трафик?».

**Idempotency-Key.** Клиент присылает заголовок, сервер хранит `(user_id, key)` с хешем тела и
сохранённым ответом. Повтор с тем же ключом возвращает тот же ответ; другое тело с тем же ключом — `409`.

```sql
create table idempotency_keys (
    user_id      bigint not null,
    key          text not null,
    request_hash bytea not null,
    status_code  int not null,
    response     jsonb not null,
    created_at   timestamptz not null default now(),
    primary key (user_id, key)
);
```

Алгоритм: `INSERT ... ON CONFLICT DO NOTHING RETURNING`; если строки нет — прочитать существующую;
сравнить `request_hash`; вернуть сохранённый ответ или `409`. Конкурентные запросы с одним ключом
сериализуются уникальным индексом. Старые ключи не храните вечно: TTL (например, 24 часа) и фоновая
очистка.

**Rate limiting.** Для одного инстанса — token bucket в памяти (`golang.org/x/time/rate`). Для
нескольких — Redis с Lua-скриптом. In-memory лимит не работает в кластере. Ответ — `429` с
`Retry-After`. Token bucket допускает burst; fixed window проще; sliding window точнее, но дороже.

**Retry.** Повторяйте только идемпотентные операции, с exponential backoff и jitter. Не retry'те
`400/401/403/404/422`. Ограничьте число попыток и общий deadline. Бюджет retry должен быть меньше
бюджета родительского запроса.

**Health.** `/healthz` — процесс жив; `/readyz` — готов принимать трафик (БД доступна). Не смешивайте.
Liveness не должна зависеть от БД, иначе при недоступной БД оркестратор начнёт перезапускать здоровый
процесс и устроит рестарт-петлю.

**Failure modes.**

- In-memory rate limit в кластере — лимит не общий.
- Retry неидемпотентной операции — дубликаты.
- Нет TTL у idempotency-ключей — таблица растёт.
- `Retry-After` отсутствует — клиент долбит сразу.
- `/healthz` зависит от БД — рестарт-петля.
- Нет общего deadline — retry живёт дольше запроса.

**Проверь себя.** Что делает retry безопасным? Почему in-memory лимит не работает в кластере?
Чем `/healthz` отличается от `/readyz`? Что вернуть при повторном POST с другим телом?

### 3.7. Docker и CI

**Зачем это знать.** Проект должен запускаться одной командой у другого человека и в CI. Если
сборка зависит от локального окружения, это не артефакт, а демо.

**Mental model.** Multi-stage разделяет build и runtime: в финальный образ попадает только бинарник
и сертификаты. CI — это воспроизводимый запуск тех же команд, что и локально.

```dockerfile
# Pin for reproducibility; check go.dev/dl for the current stable.
FROM golang:1.27 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build -trimpath -ldflags="-s -w" -o /out/api ./cmd/api

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/api /api
USER nonroot:nonroot
EXPOSE 8080
ENTRYPOINT ["/api"]
```

- `CGO_ENABLED=0` — статический бинарник; `-trimpath` — воспроизводимость; `-ldflags="-s -w"` —
  меньше размер.
- `distroless/static:nonroot` — меньше поверхность атаки и non-root по умолчанию.
- Версия Go фиксируется (`1.27`); проверяйте [go.dev/dl](https://go.dev/dl/) перед стартом.
- Секреты — только через GitHub Secrets, не в YAML и не в образе.
- CI: `go vet`, `golangci-lint`, `go test -race -count=1 ./...`, сборка образа. Кэшируйте модули и слои.

**Failure modes.**

- `docker run` от root — лишние права.
- `.env` в образе — утечка секретов.
- `latest` тег — невоспроизводимая сборка.
- Нет `-count=1` — тесты используют кэш и не перезапускаются.
- CI не собирает образ — Dockerfile ломается незаметно.
- Нет кэша — медленный CI.

**Проверь себя.** Зачем multi-stage? Что делает `CGO_ENABLED=0`? Почему non-root? Почему версию
Go нужно фиксировать?

### 3.8. Trade-offs и частые ошибки

| Решение | Плюсы | Минусы | Когда выбирать |
|---|---|---|---|
| stdlib `ServeMux` | нет зависимостей, понятно | меньше удобств | этот проект |
| chi | middleware, группы | ещё одна зависимость | несколько API-групп |
| `database/sql` | стандарт, переносимо | ручной scan | простые запросы |
| pgx | скорость, типы, pool | привязка к Postgres | этот проект |
| sqlc | типобезопасность, меньше boilerplate | генерация, кривой SQL | много запросов |
| GORM | быстро стартовать | скрытые запросы, N+1 | прототип, не прод |
| offset pagination | просто | медленно на глубине | админка |
| keyset | стабильно быстро | сложнее | лента, API |
| Read Committed | дефолт, быстро | write skew | простые операции |
| Serializable | строгие гарантии | `40001`, retry | деньги, инварианты |
| `FOR UPDATE` | предсказуемо | блокировки, дедлоки | точечные операции |
| optimistic locking | не держит блокировку | `409` при конфликте | API, редкие конфликты |

**Частые ошибки.**

- Нет таймаутов у сервера и БД → висящие горутины.
- `context.Background()` в handler → отмена не доходит.
- `pgx.ErrNoRows` (или `sql.ErrNoRows` при `database/sql`) утекает как 500.
- N+1 в списке задач.
- Пароль хранится в открытом виде или MD5; нужен bcrypt/argon2id.
- JWT без проверки `exp`, `iss`, `aud`; секрет в коде.
- `OFFSET 100000` на проде.
- Тесты только на happy path.
- `docker run` от root.
- Миграции «руками» в prod.
- In-memory rate limit в кластере.
- Retry неидемпотентной операции.
- `WriteTimeout` меньше времени streaming.
- `ETag`/`If-Match` не проверяются — потерянные обновления.

**Проверь себя.** Какой уровень изоляции выбрать для перевода денег? Почему optimistic locking
лучше `FOR UPDATE` для API? Что выбрать: `database/sql` или pgx? Когда `chi` оправдан?

## 4. План реализации

### M0. Каркас и окружение — 4 ч

- [ ] Создать репозиторий, `go mod init`, `.gitignore`, `README.md`.
- [ ] Структура `cmd/api`, `internal/`, `migrations/`.
- [ ] `Makefile`: `run`, `test`, `lint`, `migrate-up`.
- [ ] `docker-compose.yml` с PostgreSQL 16.
- [ ] Пустой GitHub Actions workflow.

**Acceptance:** `make run` собирает и запускает сервер-заглушку, `docker compose up -d` поднимает БД.
`/healthz` появится в M1.

### M1. HTTP-скелет — 6 ч

- [ ] Конфиг из env (порт, DSN, JWT secret, таймауты).
- [ ] `slog` в JSON, request ID middleware.
- [ ] Роутер, `/healthz`, `/readyz`.
- [ ] Таймауты сервера и graceful shutdown.
- [ ] Recover middleware.

**Acceptance:** `/healthz` отвечает 200, сервер корректно завершается по SIGTERM, в логах есть request ID,
есть тест на shutdown.

### M2. Схема и доступ к данным — 8 ч

- [ ] Миграции: users, teams, tasks, comments, team_members.
- [ ] pgxpool с настройками (`MaxConns`, `MaxConnLifetime`).
- [ ] Repo-методы: create/get/list/update/delete.
- [ ] Индексы под список задач и исполнителя.
- [ ] `EXPLAIN (ANALYZE, BUFFERS)` для двух запросов, выводы в README.

**Acceptance:** миграции накатываются с нуля, интеграционный тест с testcontainers проходит.

### M3. Аутентификация и CRUD — 10 ч

- [ ] Регистрация/логин, bcrypt/argon2id.
- [ ] JWT (access) + middleware; проверка `exp`, подписи, алгоритма.
- [ ] RBAC: owner/admin/member.
- [ ] CRUD задач, смена статуса, назначение исполнителя.
- [ ] Валидация входа, единый формат ошибок.
- [ ] Комментарии к задачам.

**Acceptance:** e2e-сценарий в тесте: регистрация → логин → создание команды → задача → комментарий → закрытие.

### M4. Production hardening — 8 ч

- [ ] Idempotency-Key для POST.
- [ ] Rate limit на логин и создание задач.
- [ ] Keyset-пагинация и фильтры.
- [ ] Оптимистичная блокировка задачи (`version`).
- [ ] Retry-хелпер с backoff и лимитом; тест, что 4xx не ретраится.
- [ ] Структурные логи без PII.
- [ ] Ограничение тела запроса.

**Acceptance:** повторный POST с тем же ключом не создаёт дубль; параллельное обновление даёт 409; лимит
возвращает 429 с `Retry-After`.

### M5. Тесты и CI — 8 ч

- [ ] Unit-тесты service (table-driven).
- [ ] Handler-тесты через `httptest`.
- [ ] Интеграционные тесты с testcontainers.
- [ ] `go test -race -count=1 ./...`, покрытие ≥70% для service.
- [ ] `golangci-lint` + `go vet` в CI.
- [ ] Сборка Docker-образа в CI.

**Acceptance:** CI зелёный на чистом клоне, тесты не зависят от локальной БД.

### M6. Документация и защита — 6 ч

- [ ] OpenAPI 3.1 для всех ручек.
- [ ] README: запуск, env, curl-примеры, архитектура.
- [ ] Runbook: что делать при 500/БД down/утечке.
- [ ] Бенчмарк списка задач, результаты в README.
- [ ] Self-review по чек-листу, mock-интервью 45 минут.

**Acceptance:** другой человек поднимает проект по README за 10 минут.

## 5. Definition of Done

- `docker compose up` поднимает API и БД; миграции применяются автоматически.
- Все тесты проходят с `-race`; CI зелёный.
- Нет секретов в репозитории; `.env.example` описывает переменные.
- OpenAPI совпадает с реализацией.
- README содержит архитектурную схему и 5 curl-примеров.
- Логи структурированы, есть request ID; 500 не раскрывает внутренности.
- Есть тест на graceful shutdown и на идемпотентность.
- Проект можно показать на собеседовании за 5 минут.

## 6. Self-review и вопросы на интервью

- Почему handler не ходит в БД напрямую?
- Где объявлять интерфейс repo и почему?
- Что произойдёт, если убрать `ReadHeaderTimeout`?
- Чем 401 отличается от 403, а 409 от 422?
- Как вы тестируете SQL, если нет реальной БД?
- Почему `OFFSET` плохо масштабируется?
- Как работает оптимистичная блокировка и что вернуть при конфликте?
- Как сделать идемпотентным `POST /tasks`?
- Что будет с in-flight запросами при `Shutdown`?
- Как вы поймёте, что запрос тормозит: метрики, логи или трейсы?

## 7. Источники

- [Go spec](https://go.dev/ref/spec) · [Effective Go](https://go.dev/doc/effective_go)
- [net/http](https://pkg.go.dev/net/http) · [Go 1.22 routing](https://go.dev/blog/routing-enhancements)
- [PostgreSQL docs](https://www.postgresql.org/docs/current/) · [Use The Index, Luke!](https://use-the-index-luke.com/)
- [pgx](https://github.com/jackc/pgx) · [sqlc](https://sqlc.dev/) · [goose](https://github.com/pressly/goose)
- [testcontainers-go](https://golang.testcontainers.org/) · [httptest](https://pkg.go.dev/net/http/httptest)
- [golangci-lint](https://golangci-lint.run/) · [OWASP API Security](https://owasp.org/API-Security/editions/2023/en/0x11-t10/)
- [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
