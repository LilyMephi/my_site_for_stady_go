# Проект 01 — TaskFlow: production-ready REST API

> Часть курса «Middle Go». Миссия: [MISSION.md](../../MISSION.md).
> Брифинг: [урок 0001](../../lessons/0001-project-taskflow.html).
> **Уровень:** база Go · **Время:** 50 ч · **Предпосылки:** опыт C++/другого языка и pet-проекты.
> **Стек:** Go 1.27 · PostgreSQL 19 · pgx v5.11 · goose v3.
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
  - [3.9. Аутентификация и авторизация](#39-аутентификация-и-авторизация)
  - [3.10. Конфиг, логи, наблюдаемость](#310-конфиг-логи-наблюдаемость)
- [4. План реализации](#4-план-реализации)
- [5. Definition of Done](#5-definition-of-done)
- [6. Self-review и вопросы на интервью](#6-self-review-и-вопросы-на-интервью)
- [7. Источники](#7-источники)
- [8. Что дальше](#8-что-дальше)

## 1. Цель и контекст рынка

Собрать **TaskFlow** — API для командного трекера задач: пользователи, команды, задачи, комментарии, статусы.
Не «todo на выходные», а сервис, который запускается одной командой, имеет миграции, тесты, CI и runbook.

Зачем это рынку: в анализе `go_middle_market.md` PostgreSQL встречается в **43%** вакансий РФ и **44%** зарубежных,
Docker — в 29% и 25%, а «отказоустойчивость и выдерживаемые нагрузки» — прямая цитата из вакансии Ozon. Почти каждое
собеседование Middle Go начинается с HTTP, SQL и тестов. TaskFlow закрывает этот минимум одним артефактом.

**Главный win:** после проекта вы можете с нуля поднять сервис с БД, объяснить каждое решение и показать его в GitHub.

**Что это такое.** TaskFlow — многопользовательский REST API командного трекера задач. Пользователь
регистрируется, создаёт команду или вступает в неё, внутри команды заводит задачи и комментарии.
Команда — это tenant: данные одной команды не видны другой. Сервис не хранит UI и не заменяет Jira;
это production-like backend, на котором видно HTTP, SQL, транзакции, авторизацию и эксплуатацию.

Модель: `users` (email, password_hash), `teams`, `team_members` (user_id, team_id, role),
`tasks` (team_id, title, description, status, assignee_id, version), `comments` (task_id,
author_id, body). Полная схема и индексы — §3.4.

**Что нужно сделать.** Собрать сервис, который поднимается одной командой и проходит M0–M6:

- REST API: регистрация и логин, команды и участники, задачи, комментарии.
- PostgreSQL: схема, миграции goose, repo на pgxpool, индексы, транзакции, keyset-пагинация.
- Auth: bcrypt/argon2id, JWT, RBAC, tenant isolation.
- Надёжность: таймауты, graceful shutdown, идемпотентный `POST`, rate limit, optimistic locking,
  лимит тела запроса.
- Тесты: unit service, `httptest`, testcontainers, `-race`, покрытие service ≥70%.
- Поставка: multi-stage Docker, compose, CI (lint, vet, tests, image), OpenAPI 3.1, README, runbook,
  бенчмарк списка задач.

**Правила бизнес-логики.** Правила живут в service и проверяются тестами; handler отвечает за
транспорт, repo — за SQL.

1. **Tenant isolation.** Каждый запрос к команде, задаче и комментарию ограничен `team_id` из JWT.
   `team_id` из тела или query не принимается. Чужой `id` возвращает `404`, а не `403`: сервис
   не раскрывает существование ресурса.
2. **Роли.** `owner` удаляет команду и управляет участниками; `admin` управляет участниками и
   задачами; `member` создаёт и правит задачи. Матрица прав — §3.9.
3. **Членство.** Создатель команды становится `owner`. Пользователь может состоять в нескольких
   командах. Исполнитель задачи — только участник этой команды.
4. **Жизненный цикл задачи.** Статусы: `todo`, `doing`, `done`. Создать задачу в `done` или
   перевести в `done` без исполнителя нельзя: service возвращает `409`.
5. **Конкурентное обновление.** `PATCH` задачи несёт `version` или `If-Match`. SQL обновляет
   строку только при совпадении версии и `team_id`; 0 строк → `409`, устаревший `If-Match` → `412`.
   Успешное обновление увеличивает `version` на 1.
6. **Идемпотентность.** `POST /api/v1/tasks` принимает `Idempotency-Key`. Тот же ключ и то же
   тело → сохранённый ответ; тот же ключ и другое тело → `409`; конкурентный повтор →
   `409` + `Retry-After`. Ключ занимается в БД до выполнения операции.
7. **Валидация.** `title` — 1–200 символов, `description` — строка (может быть пустой), `status` —
   только `todo|doing|done`, email уникален (`citext`). Семантическая ошибка → `422` в
   `application/problem+json`.
8. **Комментарии.** Комментарий принадлежит задаче и автору; автор — пользователь из JWT; доступ —
   только участникам команды. Удаление команды каскадно удаляет её задачи (`on delete cascade`).
9. **Лимиты.** Логин и создание задач ограничены; превышение → `429` с `Retry-After`.
10. **Коды.** `401` — нет или протух токен; `403` — роль не позволяет; `404` — нет ресурса или
    чужой tenant; `409` — конфликт версии, идемпотентности или закрытие без исполнителя;
    `422` — валидация; `429` — лимит.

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

`ReadHeaderTimeout` защищает от **slowloris** — DoS-атаки, при которой клиент шлёт заголовки
по байту и держит соединение открытым; без таймаута такие соединения копятся и съедают файловые
дескрипторы. `ReadTimeout` ограничивает чтение всего запроса; `WriteTimeout` — запись ответа;
`IdleTimeout` — keep-alive. Для SSE/streaming `WriteTimeout` должен быть больше или управляться
через [`http.ResponseController`](https://pkg.go.dev/net/http#ResponseController).
**SSE** (Server-Sent Events) — односторонний поток событий от сервера к клиенту по одному
HTTP-соединению; в отличие от WebSocket, клиент не шлёт обратно данные.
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

**Условные запросы и optimistic concurrency.** Для `PATCH /tasks/{id}` есть два способа
защититься от потерянных обновлений: на уровне HTTP и на уровне домена.

- **`ETag`/`If-Match`** — HTTP-механизм. `ETag` — это «отпечаток» ресурса, который сервер ставит
  в ответ на `GET`; клиент шлёт его обратно в `If-Match`, и сервер возвращает
  `412 Precondition Failed`, если отпечаток устарел. Работает для любого ресурса, но в общем
  случае требует хранить отпечаток отдельно от данных.
- **`version`** — целое поле в самой записи. Сервер обновляет только при
  `version = <клиентское значение>` и возвращает `409` на несовпадение (§3.4).

Разница — в том, где живёт проверка: `ETag` в транспорте, `version` в доменной модели и SQL.
Отпечаток не обязан быть отдельным полем: если он выводится из `version`, `ETag: "7"` — просто
та же цифра в заголовке, без второго источника правды. Тогда устаревший `If-Match` даёт `412`,
а рассинхрон `version` в теле — `409`. Для TaskFlow канон — `version` и `409` (M4): один
`UPDATE ... WHERE version = $n`, `ETag` в ответе — тот же токен для HTTP-клиентов.
Источник: [RFC 9110 §13](https://www.rfc-editor.org/rfc/rfc9110.html#name-conditional-requests).

**Роутинг.** С Go 1.22 стандартный `ServeMux` умеет методы и path-параметры:

```go
mux.HandleFunc("GET /api/v1/tasks/{id}", h.Get)
mux.HandleFunc("POST /api/v1/tasks", h.Create)
```

Этого достаточно для проекта. `chi` добавляет группы и middleware-стек; берите, если стандартного
мало, но объясните на интервью, что именно вы получили.

**Handler и middleware.** Handler — конечная точка: он разбирает запрос, вызывает service и пишет
ответ. Middleware — обёртка того же типа `func(http.Handler) http.Handler`, которая выполняет
сквозную задачу до или после handler. Цепочка собирается снаружи внутрь: запрос проходит recovery,
request ID, logging, auth, rate limit и попадает в mux; ответ идёт обратно в том же порядке.
Порядок — часть контракта. Recovery снаружи ловит паники всех внутренних слоёв; request ID стоит до
logging, иначе логи не свяжутся; CORS — до auth, иначе preflight `OPTIONS` получит `401`.

**Сигнатура и цепочка.**

```go
// verified: go build
package main

import "net/http"

type Middleware func(http.Handler) http.Handler

func chain(h http.Handler, mw ...Middleware) http.Handler {
    for i := len(mw) - 1; i >= 0; i-- {
        h = mw[i](h)
    }
    return h
}

func main() {
    mux := http.NewServeMux()
    _ = chain(mux, func(next http.Handler) http.Handler { return next })
}
```

`chain` применяет middleware в обратном порядке, поэтому первый в списке становится самым внешним.
Middleware не меняет интерфейс `http.Handler`: цепочку можно собрать в `main`, а каждый слой
протестировать отдельно.

**Что бывает.** У каждого слоя одна задача, и порядок меняет поведение:

| Middleware | Задача | Где в цепочке | Что ломается без него |
|---|---|---|---|
| recovery | panic → stack в лог, `500` без деталей | снаружи | паника закрывает соединение |
| request ID | принять `X-Request-Id` или сгенерировать; в context и ответ | после recovery, до logging | логи не связать с запросом |
| logging | метод, путь, статус, длительность, request ID | после request ID | нет следа запроса |
| auth | `Authorization: Bearer` → claims в context | после logging | доступ без проверки |
| rate limit | per-IP/per-user, `429` + `Retry-After` | после auth для per-user | перегрузка |
| CORS | preflight, allow-origin/methods/headers | до auth | браузер блокирует запрос |
| timeout | context/deadline или `http.TimeoutHandler` | вокруг handler | зависшие запросы |
| body limit | `http.MaxBytesReader` | до чтения тела | большой JSON съедает память |
| security headers | HSTS, `X-Content-Type-Options`, CSP | в конце | XSS/clickjacking |
| metrics/tracing | счётчики, спаны | вокруг handler | нет наблюдаемости |

**Recovery.** Паника в handler не должна ронять процесс. Recovery ловит её, пишет stack в лог и
возвращает `500` без внутренних деталей:

```go
// verified: go build
package main

import (
    "log/slog"
    "net/http"
    "runtime/debug"
)

func recovery(next http.Handler) http.Handler {
    return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
        defer func() {
            if rec := recover(); rec != nil {
                if rec == http.ErrAbortHandler {
                    panic(rec)
                }
                slog.Error("panic", "err", rec, "stack", string(debug.Stack()))
                http.Error(w, "internal error", http.StatusInternalServerError)
            }
        }()
        next.ServeHTTP(w, r)
    })
}

func main() {
    _ = recovery(http.NotFoundHandler())
}
```

`http.ErrAbortHandler` — специальное значение: оно означает намеренный обрыв, его не логируют и не
превращают в `500`. Паника в отдельной горутине middleware не ловится: там нужен свой `recover`.

**Request ID и logging.** Request ID принимается из `X-Request-Id` или генерируется, кладётся в
context и возвращается клиенту. Logging пишет метод, путь, статус, длительность и request ID; тело
запроса и `Authorization` не логируются:

```go
// verified: go build
package main

import (
    "bufio"
    "context"
    "errors"
    "io"
    "log/slog"
    "net"
    "net/http"
    "time"
)

type ctxKey int

const requestIDKey ctxKey = iota

func requestID(next http.Handler) http.Handler {
    return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
        id := r.Header.Get("X-Request-Id")
        if id == "" {
            id = "req-1" // в реальном коде — UUID/ULID
        }
        ctx := context.WithValue(r.Context(), requestIDKey, id)
        w.Header().Set("X-Request-Id", id)
        next.ServeHTTP(w, r.WithContext(ctx))
    })
}

type statusWriter struct {
    http.ResponseWriter
    status int
    bytes  int
}

func (w *statusWriter) WriteHeader(code int) {
    if w.status != 0 {
        return
    }
    w.status = code
    w.ResponseWriter.WriteHeader(code)
}

func (w *statusWriter) Write(p []byte) (int, error) {
    if w.status == 0 {
        w.status = http.StatusOK
    }
    n, err := w.ResponseWriter.Write(p)
    w.bytes += n
    return n, err
}

func (w *statusWriter) Flush() {
    if f, ok := w.ResponseWriter.(http.Flusher); ok {
        f.Flush()
    }
}

func (w *statusWriter) Hijack() (net.Conn, *bufio.ReadWriter, error) {
    h, ok := w.ResponseWriter.(http.Hijacker)
    if !ok {
        return nil, nil, errors.New("hijack not supported")
    }
    return h.Hijack()
}

func logging(logger *slog.Logger, next http.Handler) http.Handler {
    return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
        start := time.Now()
        sw := &statusWriter{ResponseWriter: w}
        next.ServeHTTP(sw, r)
        id, _ := r.Context().Value(requestIDKey).(string)
        logger.Info("request",
            "request_id", id,
            "method", r.Method,
            "path", r.URL.Path,
            "status", sw.status,
            "bytes", sw.bytes,
            "duration", time.Since(start),
        )
    })
}

func main() {
    logger := slog.New(slog.NewJSONHandler(io.Discard, nil))
    h := logging(logger, requestID(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
        w.WriteHeader(http.StatusNoContent)
    })))
    _ = h
}
```

`statusWriter` запоминает код и число байт; без него logging не узнает, что handler ответил `500`.
Обёртка обязана сохранять `http.Flusher` и `http.Hijacker` (или использовать
`http.ResponseController`), иначе SSE и WebSocket ломаются.

**Порядок под задачу.** Универсального порядка нет; он зависит от того, что именно ограничивается:

| Сценарий | Порядок | Почему |
|---|---|---|
| auth на пользователя | recovery → request ID → logging → auth → rate limit → handler | лимит считается по `sub` из токена |
| rate limit на IP | recovery → request ID → logging → rate limit → auth → handler | лимит срабатывает до дорогой проверки токена |
| CORS | recovery → request ID → logging → CORS → auth → rate limit → handler | preflight не должен требовать токен |

**Timeout.** `http.TimeoutHandler` ограничивает время handler, но буферизует ответ; для streaming
надёжнее `http.ResponseController` и context с дедлайном. Таймаут ставится вокруг handler, а не
вокруг recovery: recovery должен успеть записать `500`.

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

**Graceful shutdown.** Graceful shutdown — контролируемое завершение: сервер перестаёт принимать
новые соединения, доигрывает in-flight запросы, закрывает пулы и выходит с кодом 0. Форсированное
завершение (`Close`, `SIGKILL`) рвёт соединения и оставляет транзакции в неопределённом состоянии.
По `SIGTERM` снимите readiness, остановите listener и дайте текущим запросам до 10 секунд. Если
`ListenAndServe` вернул ошибку, процесс должен завершиться с ненулевым кодом, а не молча
залогировать её. Пример собирается как единый файл (`go build`); `srv` здесь объявлен минимально —
полный набор таймаутов показан выше:

```go
// verified: go build
package main

import (
    "context"
    "errors"
    "log/slog"
    "net/http"
    "os"
    "os/signal"
    "syscall"
    "time"
)

func run() error {
    mux := http.NewServeMux()
    srv := &http.Server{
        Addr:              ":8080",
        Handler:           mux,
        ReadHeaderTimeout: 5 * time.Second,
    }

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

`signal.NotifyContext` отменяет `ctx` по сигналу, поэтому `ctx.Done()` срабатывает и на `SIGINT`,
и на `SIGTERM`. `defer stop()` восстанавливает поведение по умолчанию; без него второй `Ctrl-C`
не завершит процесс принудительно. `Shutdown` ждёт in-flight запросы до истечения
`shutdownCtx`; после этого соединения рвутся.

**`Shutdown` vs `Close`.**

| Вызов | Что делает | Когда |
|---|---|---|
| `Shutdown(ctx)` | закрывает listener и idle-соединения, ждёт активные | штатный деплой по `SIGTERM` |
| `Close()` | закрывает все соединения сразу | бюджет истёк, нужен принудительный выход |
| `RegisterOnShutdown(f)` | регистрирует cleanup-функцию | фоновые задачи, пулы |

`Shutdown` не закрывает hijacked-соединения (WebSocket): их нужно отслеживать и закрывать самому.
Если `Shutdown` вернул `context.DeadlineExceeded`, вызывайте `Close` и выходите с ошибкой.

**Бюджет времени.** Таймаут shutdown должен быть меньше, чем даёт оркестратор, иначе процесс
убьют раньше, чем он доиграет запросы:

| Где | Ограничение | Что выбрать |
|---|---|---|
| HTTP-сервер | `shutdownCtx` | 10–20 с |
| Compose | `stop_grace_period` | больше `shutdownCtx` |
| Kubernetes | `terminationGracePeriodSeconds` (по умолчанию 30 с) | больше `shutdownCtx` + `preStop` |

В реальном сервисе после `Shutdown` закройте `pgxpool`, сбросьте логи и трейсы. Не закрывайте БД
до `Shutdown`: in-flight запросы ещё могут в неё ходить. Readiness должен стать `false` до
остановки listener, иначе балансировщик продолжит слать запросы.

**Тест.** Поднимите сервер на `:0`, запустите handler, который ждёт канал, вызовите `Shutdown` и
проверьте: текущий запрос завершился, новый не принимается, процесс вернул `nil`. Такой тест
ловит `Close` вместо `Shutdown` и забытый `defer stop`.

**Failure modes.**

- Нет таймаутов — медленный клиент держит горутину и соединение.
- `context.Background()` в handler — отмена не доходит до БД и downstream.
- `WriteTimeout` меньше времени streaming — SSE/WebSocket рвётся.
- Нет `MaxBytesReader` — большой JSON съедает память.
- `id` берётся из тела — клиент может изменить чужой ресурс.
- `ListenAndServe` ошибка только логируется — процесс висит без порта.
- Middleware в неправильном порядке — auth обходится recover'ом или rate limit не видит пользователя.
- CORS после auth — preflight `OPTIONS` получает `401`, браузер не отправляет основной запрос.
- Обёртка `ResponseWriter` не сохраняет `Flusher`/`Hijacker` — SSE и WebSocket ломаются.
- `Shutdown` без таймаута — деплой висит на зависшем запросе.
- БД закрыта до `Shutdown` — in-flight запросы падают на пуле.
- Readiness не снят до остановки listener — балансировщик шлёт запросы в умирающий процесс.

**Проверь себя.** Чем `ReadHeaderTimeout` отличается от `ReadTimeout`? Что вернуть при устаревшей
версии ресурса? Почему `WriteTimeout` опасен для SSE? Что произойдёт, если убрать `defer stop()`?
Почему recovery ставится снаружи, а CORS — до auth? Чем `Shutdown` отличается от `Close`?

### 3.3. Ошибки и их HTTP-маппинг

**Зачем это знать.** В Go ошибка — значение. Если не выстроить таксономию, внутренние детали
(имена таблиц, SQL, пути) утекают клиенту, а `errors.Is` перестаёт работать.

**Mental model.** Три уровня: **sentinel** — ожидаемый исход (`ErrNotFound`), **wrap** — контекст
(`fmt.Errorf("get task %d: %w", id, err)`), **typed** — детали (`ValidationError{Field: "title"}`).
На границе handler маппит ошибку в транспорт, не наоборот.

```go
// verified: go build
package main

import (
    "errors"
    "fmt"
    "net/http"
)

var (
    ErrNotFound        = errors.New("not found")
    ErrConflict        = errors.New("conflict")
    ErrForbidden       = errors.New("forbidden")
    ErrUnauthenticated = errors.New("unauthenticated")
    ErrRateLimited     = errors.New("rate limited")
)

// ValidationError — typed-ошибка: несёт имя поля, нарушившего правила.
type ValidationError struct {
    Field string
}

func (e *ValidationError) Error() string {
    return "invalid field: " + e.Field
}

func mapError(err error) (int, string) {
    var ve *ValidationError
    switch {
    case errors.Is(err, ErrNotFound):
        return http.StatusNotFound, "not found"
    case errors.Is(err, ErrConflict):
        return http.StatusConflict, "conflict"
    case errors.Is(err, ErrForbidden):
        return http.StatusForbidden, "forbidden"
    case errors.Is(err, ErrUnauthenticated):
        return http.StatusUnauthorized, "unauthenticated"
    case errors.Is(err, ErrRateLimited):
        return http.StatusTooManyRequests, "rate limited"
    case errors.As(err, &ve):
        return http.StatusUnprocessableEntity, ve.Error()
    default:
        return http.StatusInternalServerError, "internal error"
    }
}

func main() {
    fmt.Println(mapError(&ValidationError{Field: "title"}))
}
```

- `%w` сохраняет цепочку; `%v` — нет, поэтому `errors.Is` перестанет работать.
- `errors.Is` проверяет sentinel, `errors.As` — тип; `errors.Join` объединяет несколько ошибок.
  Источник: [errors package](https://pkg.go.dev/errors).
- Порядок в `switch` важен: sentinel-проверки идут до `errors.As`, иначе typed-ошибка перехватит
  всё раньше времени.
- `pgx.ErrNoRows` (или `sql.ErrNoRows` для `database/sql`) — ожидаемый `404`, а не `500`.
- `ValidationError` реализует `Error()`; `Unwrap()` нужен только если она оборачивает другую ошибку.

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

**Формат ошибки.** Для тела ответа используйте Problem Details (RFC 9457): поля `type`, `title`,
`status`, `detail`, `instance`. Один формат для всех ошибок упрощает клиента и документируется в
OpenAPI (M6):

```json
{"type":"about:blank","title":"Conflict","status":409,"detail":"version mismatch","instance":"/api/v1/tasks/7"}
```

`detail` — человеку, `status` — машине; `instance` указывает на ресурс, вызвавший ошибку.

**OpenAPI.** Формат ошибки и контракт ручек фиксируются в одной спецификации 3.1, чтобы клиент и
тесты читали один источник правды. Компонент `Problem` повторяет RFC 9457; `version` в `Task` —
доменный токен оптимистичной блокировки, `ETag` в заголовке — тот же токен в транспорте (§3.2):

```yaml
openapi: 3.1.0
info:
  title: TaskFlow API
  version: 1.0.0
paths:
  /tasks:
    post:
      summary: Create a task
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema: { type: string }
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [title]
              properties:
                title: { type: string, maxLength: 200 }
                description: { type: string }
      responses:
        "201":
          description: Created
          headers:
            Location: { schema: { type: string } }
            ETag: { schema: { type: string } }
          content:
            application/json:
              schema: { $ref: "#/components/schemas/Task" }
        "409": { $ref: "#/components/responses/Conflict" }
    get:
      summary: List tasks (keyset)
      parameters:
        - name: cursor
          in: query
          schema: { type: string }
        - name: limit
          in: query
          schema: { type: integer, default: 20, maximum: 100 }
      responses:
        "200":
          description: Page of tasks
          content:
            application/json:
              schema:
                type: object
                properties:
                  items:
                    type: array
                    items: { $ref: "#/components/schemas/Task" }
                  next_cursor: { type: string }
  /tasks/{id}:
    patch:
      summary: Update a task (optimistic)
      parameters:
        - name: id
          in: path
          required: true
          schema: { type: integer }
        - name: If-Match
          in: header
          schema: { type: string }
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              properties:
                title: { type: string, maxLength: 200 }
                status: { type: string, enum: [todo, doing, done] }
                version: { type: integer }
      responses:
        "200":
          description: Updated
          headers:
            ETag: { schema: { type: string } }
          content:
            application/json:
              schema: { $ref: "#/components/schemas/Task" }
        "409": { $ref: "#/components/responses/Conflict" }
        "412": { $ref: "#/components/responses/PreconditionFailed" }
components:
  schemas:
    Task:
      type: object
      required: [id, team_id, title, status, version, created_at]
      properties:
        id: { type: integer }
        team_id: { type: integer }
        title: { type: string }
        description: { type: string }
        status: { type: string, enum: [todo, doing, done] }
        assignee_id: { type: [integer, "null"] }
        version: { type: integer }
        created_at: { type: string, format: date-time }
        updated_at: { type: string, format: date-time }
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type: { type: string, format: uri }
        title: { type: string }
        status: { type: integer }
        detail: { type: string }
        instance: { type: string }
  responses:
    Conflict:
      description: Version or uniqueness conflict
      content:
        application/problem+json:
          schema: { $ref: "#/components/schemas/Problem" }
    PreconditionFailed:
      description: If-Match does not match the current ETag
      content:
        application/problem+json:
          schema: { $ref: "#/components/schemas/Problem" }
```

Пять curl-примеров для README (M6), с ожидаемым кодом в комментарии:

```bash
# 1. create
curl -i -X POST localhost:8080/api/v1/tasks \
  -H 'Idempotency-Key: 7f2c' -H 'Content-Type: application/json' \
  -d '{"title":"write docs"}'                       # → 201 Created + Location

# 2. list (keyset)
curl -i 'localhost:8080/api/v1/tasks?limit=20&cursor=<next_cursor>'   # → 200, страница + next_cursor

# 3. get
curl -i localhost:8080/api/v1/tasks/7               # → 200, Task c полем version

# 4. patch (optimistic concurrency)
curl -i -X PATCH localhost:8080/api/v1/tasks/7 \
  -H 'If-Match: "3"' -H 'Content-Type: application/json' \
  -d '{"title":"write docs"}'                       # → 200; If-Match устарел → 412
#    вариант без заголовка: тело несёт version → устаревшая версия → 409

# 5. repeat create с тем же ключом
curl -i -X POST localhost:8080/api/v1/tasks \
  -H 'Idempotency-Key: 7f2c' -H 'Content-Type: application/json' \
  -d '{"title":"write docs"}'                       # → 201, replay сохранённого ответа
```

Спецификация разъезжается с кодом, как только меняется одна из сторон. Два пути: генерация из
аннотаций/кода (один источник правды, но инструменты и маркеры) или ручная сверка в PR (проще,
но дрейфует без дисциплины). Для stdlib-сервиса на пять ручек дешевле ручная сверка: ревьюер
сверяет OpenAPI с handler'ами по чек-листу, а контрактный тест прогоняет эти curl-примеры в CI.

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
- `40001`, `40P01`, `23505` — это **SQLSTATE**, пятисимвольные коды ошибок PostgreSQL: `40001`
  — сериализация, `40P01` — дедлок, `23505` — unique_violation. Ловите их по коду, а не по тексту.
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

**Worked example: миграция на goose.** Файл `migrations/0002_add_due_date.sql`:

```sql
-- +goose Up
alter table tasks add column due_date timestamptz;

-- +goose Down
alter table tasks drop column due_date;
```

`goose` накатывает `Up` вверх, `Down` — вниз, и по умолчанию оборачивает миграцию в транзакцию.
Для `CREATE INDEX CONCURRENTLY` это не подходит: PostgreSQL запрещает его внутри транзакции,
поэтому файл помечается `-- +goose NO TRANSACTION`, чтобы `goose` выполнял его вне транзакции:

```sql
-- +goose NO TRANSACTION
-- +goose Up
create index concurrently tasks_due_idx on tasks (due_date);

-- +goose Down
drop index tasks_due_idx;
```

Проверка в CI: поднять БД (testcontainers), `goose up`, затем `goose down` и снова `goose up` —
миграции обратимы и не ломают чистую схему.

**Пул.** `pgxpool` настраивается `MaxConns`, `MinConns`, `MaxConnLifetime`, `MaxConnIdleTime`,
`HealthCheckPeriod` ([pgxpool](https://pkg.go.dev/github.com/jackc/pgx/v5/pgxpool#Config)).
`database/sql` — `SetMaxOpenConns`, `SetMaxIdleConns`, `SetConnMaxLifetime`, `SetConnMaxIdleTime`
([database/sql](https://pkg.go.dev/database/sql#DB)). Слишком маленький пул — очередь; слишком
большой — нагрузка на БД и память.

**Сколько соединений.** PostgreSQL по умолчанию допускает `max_connections = 100`; если
инстансов несколько, суммарный пул должен влезать: `instances × MaxConns < max_connections`,
иначе БД откажет в соединении под нагрузкой. Для одного инстанса TaskFlow разумен старт
`MaxConns = 10`, `MinConns = 2`. `MaxConnLifetime` пересоздаёт соединения после ротации БД,
`HealthCheckPeriod` выкидывает протухшие. Источник:
[Connections and Authentication](https://www.postgresql.org/docs/current/runtime-config-connection.html).

**Практика.** Для каждого индекса в проекте сохраните вывод `EXPLAIN (ANALYZE, BUFFERS)` до и после
и добавьте вывод в README. Это готовый ответ на вопрос «как вы выбирали индекс».

**Failure modes.**

- Нет индекса под запрос — seq scan на большой таблице.
- `OFFSET 100000` — глубокий скан и выброс строк.
- N+1 в списке задач — latency растёт линейно.
- Долгая транзакция — bloat, блокировки, vacuum не успевает.
- `Read Committed` для инварианта, который требует Serializable — write skew.
- Разный порядок блокировок — дедлоки.
- `23505` (`unique_violation`) не обработан — `500` вместо `409`.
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
        wantErr error // sentinel, matched by errors.Is
    }{
        {"ok", CreateTask{Title: "write docs"}, nil},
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

func TestCreateTaskValidation(t *testing.T) {
    svc := NewService(fakeRepo{})
    _, err := svc.CreateTask(context.Background(), CreateTask{})
    var ve *ValidationError
    if !errors.As(err, &ve) || ve.Field != "title" {
        t.Fatalf("got %v, want ValidationError{Field: title}", err)
    }
}
```

Sentinel-ошибки (`ErrConflict`) проверяются через `errors.Is`, typed-ошибки (`ValidationError`) —
через `errors.As`. Смешивать нельзя: `errors.Is(err, ValidationError{...})` без явной реализации
`Is` не сработает.

**Интеграция: testcontainers.** Fake-repo не ловит ошибки SQL, поэтому интеграционные тесты
поднимают настоящий PostgreSQL. `TestMain` стартует `postgres:19-alpine`, собирает DSN, накатывает
миграции и отдаёт управление тестам через `m.Run()`:

```go
package main

import (
    "context"
    "fmt"
    "log"
    "os"
    "testing"

    "github.com/testcontainers/testcontainers-go"
    "github.com/testcontainers/testcontainers-go/wait"
)

func TestMain(m *testing.M) {
    ctx := context.Background()
    req := testcontainers.ContainerRequest{
        Image:        "postgres:19-alpine",
        ExposedPorts: []string{"5432/tcp"},
        Env: map[string]string{
            "POSTGRES_USER":     "taskflow",
            "POSTGRES_PASSWORD": "taskflow",
            "POSTGRES_DB":       "taskflow",
        },
        WaitingFor: wait.ForLog("database system is ready to accept connections"),
    }
    pg, err := testcontainers.GenericContainer(ctx, testcontainers.GenericContainerRequest{
        ContainerRequest: req,
        Started:          true,
    })
    if err != nil {
        log.Fatal(err)
    }

    host, err := pg.Host(ctx)
    if err != nil {
        log.Fatal(err)
    }
    port, err := pg.MappedPort(ctx, "5432")
    if err != nil {
        log.Fatal(err)
    }
    dsn := fmt.Sprintf("postgres://taskflow:taskflow@%s:%s/taskflow?sslmode=disable", host, port.Port())
    if err := migrate(dsn); err != nil {
        log.Fatal(err)
    }

    code := m.Run()
    _ = pg.Terminate(ctx) // os.Exit пропускает defer, поэтому гасим контейнер явно
    os.Exit(code)
}
```

`migrate(dsn)` — ваш вызов `goose up` по собранному DSN. `Terminate` вызывается до `os.Exit`:
`defer` здесь не сработал бы, потому что `os.Exit` завершает процесс без раскрутки стека, и
контейнер остался бы висеть до `docker prune`.

**Handler: `httptest`.** Сеть не нужна: `httptest.NewRecorder` ловит ответ, `httptest.NewRequest`
строит запрос без сокета. `newRouter()` объявлен здесь же, чтобы пример компилировался сам по себе:

```go
// verified: go test
package main

import (
    "net/http"
    "net/http/httptest"
    "testing"
)

func newRouter() http.Handler {
    mux := http.NewServeMux()
    mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, r *http.Request) {
        w.WriteHeader(http.StatusOK)
        _, _ = w.Write([]byte("ok"))
    })
    return mux
}

func TestHealthz(t *testing.T) {
    req := httptest.NewRequest(http.MethodGet, "/healthz", nil)
    rec := httptest.NewRecorder()
    newRouter().ServeHTTP(rec, req)

    if rec.Code != http.StatusOK {
        t.Fatalf("status = %d, want %d", rec.Code, http.StatusOK)
    }
    if body := rec.Body.String(); body != "ok" {
        t.Fatalf("body = %q, want %q", body, "ok")
    }
}
```

**Fuzzing.** Для валидатора важен не конкретный вывод, а инвариант: нет паники, и строка длиннее
200 рун всегда отклоняется. `FuzzValidateTitle` проверяет свойство, а не ожидаемый результат:

```go
// verified: go test
package main

import (
    "errors"
    "testing"
    "unicode/utf8"
)

var errTitleTooLong = errors.New("title too long")

func validateTitle(title string) error {
    if utf8.RuneCountInString(title) > 200 {
        return errTitleTooLong
    }
    return nil
}

func FuzzValidateTitle(f *testing.F) {
    f.Add("write docs")
    f.Add("")
    f.Fuzz(func(t *testing.T, title string) {
        err := validateTitle(title) // must not panic
        if utf8.RuneCountInString(title) > 200 && err == nil {
            t.Fatalf("accepted %d runes", utf8.RuneCountInString(title))
        }
    })
}
```

**Покрытие как gate.** 70% — порог для `internal/service`, не самоцель; он ловит регресс «убрали
assert — покрытие просело»:

```bash
go test -coverprofile=coverage.out ./internal/service/...
go tool cover -func=coverage.out | tail -n 1
# total: (statements) 72.3%
```

В CI порог — один `run`-шаг: `awk` возвращает ненулевой код при покрытии ниже 70%:

```bash
go test -coverprofile=coverage.out ./internal/service/... && \
  go tool cover -func=coverage.out | awk '/^total:/{exit !($3+0>=70)}'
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

**Idempotency-Key.** Клиент присылает заголовок `Idempotency-Key`, сервер хранит
`(user_id, key)` с хешем тела и сохранённым ответом. Повтор с тем же ключом и тем же телом
возвращает сохранённый ответ; тот же ключ с другим телом — `409`; повтор, пока операция ещё
идёт, — `409 + Retry-After`.

Ключ нужно **занять до** выполнения операции, иначе два конкурентных запроса с одним ключом
оба создадут эффект. Поэтому строка хранит состояние, а `response_code`/`response_body`
заполняются только после завершения:

```sql
create table idempotency_keys (
    user_id       bigint not null,
    key           text not null,
    request_hash  bytea not null,
    status        text not null check (status in ('in_progress','completed','failed')),
    response_code int,
    response_body jsonb,
    created_at    timestamptz not null default now(),
    expires_at    timestamptz not null default now() + interval '24 hours',
    primary key (user_id, key)
);
```

`request_hash` считается по **каноническому** JSON — ключи объекта отсортированы, пробелы убраны.
Иначе два одинаковых по смыслу тела дадут разные хеши и ложный `409`.

**Алгоритм** для `POST /tasks`:

1. Клиент шлёт `Idempotency-Key` и тело.
2. Сервер считает `request_hash` и делает `INSERT ... ON CONFLICT (user_id, key) DO NOTHING`
   со статусом `in_progress`.
3. Если `INSERT` вставил строку — ключ свободен, выполняем операцию.
4. Если `INSERT` не вставил — ключ занят, читаем строку:
   - `in_progress` → `409` + `Retry-After` (конкурентный запрос уже работает);
   - `completed` и хеш совпал → вернуть `response_code`/`response_body` (replay);
   - `completed` и хеш разный → `409` (ключ переиспользован с другим телом);
   - `failed` или `expires_at` прошёл → takeover: перевести в `in_progress` и выполнить заново.
5. После выполнения — `UPDATE` в `completed` с кодом и телом ответа.

Конкурентные запросы с одним ключом сериализуются первичным ключом `(user_id, key)`. Takeover
тоже должен быть атомарным, иначе два клиента одновременно возьмут протухшую строку:

```sql
update idempotency_keys
   set status = 'in_progress', expires_at = now() + interval '24 hours'
 where user_id = $1 and key = $2
   and (status = 'failed' or expires_at < now())
returning *;
```

Если `update` вернул ноль строк — ключ уже забрал другой запрос, отвечайте `409 + Retry-After`.
Старые ключи удаляет фоновая очистка (`delete ... where expires_at < now()`); TTL 24 часа —
компромисс между ростом таблицы и окном повтора. Упрощение: при `in_progress` сервер не ждёт
результат, а сразу отдаёт `Retry-After` — для API-клиента этого достаточно.

**Rate limiting.** Для одного инстанса — token bucket в памяти (`golang.org/x/time/rate`). Для
нескольких — Redis с Lua-скриптом. In-memory лимит не работает в кластере: каждый под считает
свой счётчик. Ответ — `429` с `Retry-After`. Token bucket допускает burst; fixed window проще;
sliding window точнее, но дороже. TaskFlow деплоится одним инстансом, поэтому M4 использует
in-memory лимит; это осознанное ограничение, зафиксируйте его в README и переходите на Redis
только при горизонтальном масштабировании.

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
- Cleanup удалил ключ между `INSERT` и `SELECT` — редкая гонка; обрабатывайте «строки нет» повторной вставкой.
- `request_hash` по «сырому» JSON — два одинаковых тела дают ложный `409`.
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

**Compose: структура файла.** `docker-compose.yml` описывает проект: сервисы (контейнеры), сеть,
тома и порядок запуска. Верхний уровень — `services`, `volumes`, `networks`; ключ `version` в
Compose v2 устарел и не нужен. Минимальный сервис:

```yaml
services:
  postgres:
    image: postgres:19-alpine
    environment:
      POSTGRES_USER: taskflow
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
      POSTGRES_DB: taskflow
    ports:
      - "127.0.0.1:5432:5432"
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U taskflow -d taskflow"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s

volumes:
  pgdata:
```

| Ключ | Зачем | Пример |
|---|---|---|
| `services` | контейнеры проекта | `postgres`, `api` |
| `image` / `build` | готовый образ или сборка из `Dockerfile` | `postgres:19-alpine`, `context: .` |
| `environment` / `env_file` | переменные окружения | `${POSTGRES_PASSWORD}`, `.env` |
| `ports` / `expose` | публикация на хост / только внутри сети | `"127.0.0.1:5432:5432"` |
| `volumes` | named volume или bind mount | `pgdata:/var/lib/postgresql/data` |
| `depends_on` | порядок запуска; с `condition` ждёт готовности | `service_healthy` |
| `healthcheck` | проверка готовности контейнера | `pg_isready` |
| `restart` | политика перезапуска | `unless-stopped` |
| `stop_grace_period` | сколько ждать SIGTERM | `15s` |
| `profiles` | опциональные сервисы | `tools` |
| `networks` | общая сеть; сервисы видны по имени | `postgres:5432` |

`${VAR}` подставляет значение из `.env` или окружения хоста. `.env.example` коммитится, `.env` —
нет:

```bash
# .env.example
POSTGRES_PASSWORD=change-me
JWT_SECRET=change-me
HTTP_ADDR=:8080
```

```bash
docker compose config          # проверить итоговый файл и подстановки
docker compose up -d           # поднять всё в фоне
docker compose ps              # статусы и health
docker compose logs -f api     # логи сервиса
docker compose exec postgres psql -U taskflow -d taskflow  # SQL в БД
docker compose down            # остановить, volumes сохранить
docker compose down -v         # остановить и удалить данные
```

**Полный compose TaskFlow.** Локальный запуск — `docker compose up`. БД должна стать ready до
`api`, а миграция — пройти один раз до подъёма реплик:

```yaml
services:
  postgres:
    image: postgres:19-alpine
    environment:
      POSTGRES_USER: taskflow
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
      POSTGRES_DB: taskflow
    ports:
      - "127.0.0.1:5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U taskflow -d taskflow"]
      interval: 5s
      timeout: 3s
      retries: 5
    volumes:
      - pgdata:/var/lib/postgresql/data

  migrate:
    image: ghcr.io/pressly/goose:v3
    environment:
      GOOSE_DRIVER: postgres
      GOOSE_DBSTRING: postgres://taskflow:${POSTGRES_PASSWORD}@postgres:5432/taskflow?sslmode=disable
    volumes:
      - ./migrations:/migrations
    command: ["up"]
    depends_on:
      postgres:
        condition: service_healthy

  api:
    build:
      context: .
    ports:
      - "127.0.0.1:8080:8080"
    environment:
      DATABASE_URL: postgres://taskflow:${POSTGRES_PASSWORD}@postgres:5432/taskflow?sslmode=disable
      HTTP_ADDR: ":8080"
    depends_on:
      migrate:
        condition: service_completed_successfully

volumes:
  pgdata:
```

`migrate` — one-shot сервис: выполняет `goose up` и завершается, `api` стартует только после его
успешного выхода. Официальный образ goose содержит только CLI и работает в `/migrations`, поэтому
каталог миграций монтируется, а строка подключения и драйвер передаются через `GOOSE_DRIVER` и
`GOOSE_DBSTRING`. `${DATABASE_URL}` в `command` не используйте: compose подставляет переменные из
хоста на этапе парсинга, а не из `environment` контейнера — получите пустую строку вместо DSN.

**PostgreSQL: что нужно для запуска.** `POSTGRES_USER`, `POSTGRES_PASSWORD` и `POSTGRES_DB`
применяются только при первой инициализации пустого `PGDATA`. Если volume уже создан, смена
`POSTGRES_PASSWORD` в compose не изменит пароль в БД: нужно либо `down -v` (потеря данных), либо
`ALTER ROLE`. `pg_isready` в healthcheck проверяет, что сервер принимает соединения;
`start_period` даёт время на первый старт. Внутри сети хост — имя сервиса `postgres`, а не
`localhost`: `localhost` в контейнере `api` — это сам `api`. DSN для локального запуска:
`postgres://taskflow:${POSTGRES_PASSWORD}@postgres:5432/taskflow?sslmode=disable`; в проде — TLS и
секрет из хранилища.

```bash
docker compose up -d postgres
docker compose ps
docker compose exec postgres pg_isready -U taskflow -d taskflow
docker compose logs -f postgres
```

`/healthz` не должен зависеть от БД; `/readyz` пингует её с таймаутом. Миграции — one-shot
`migrate`, а не из каждой реплики `api`: две копии `goose up` бьются за одну схему. Если `migrate`
упал, `api` не стартует — это лучше, чем подняться на неполной схеме.

**Makefile.** Единые цели из `BOOK_CONTEXT.md` §2.2:

```makefile
.PHONY: run test lint migrate-up migrate-down

run:
	go run ./cmd/api

test:
	go test -race -count=1 ./...

lint:
	go vet ./...
	golangci-lint run

migrate-up:
	goose -dir migrations postgres "$(DATABASE_URL)" up

migrate-down:
	goose -dir migrations postgres "$(DATABASE_URL)" down
```

**GitHub Actions: заготовка.** Workflow — YAML в `.github/workflows/`; событие (`on`) запускает
workflow, workflow состоит из jobs, job выполняется на runner и состоит из steps. Заготовка M0 —
job `build` на `push` и `pull_request`, без шагов сборки: он даёт зелёный статус и место для
следующих шагов.

```yaml
name: ci
on:
  push:
    branches: [main]
  pull_request:
permissions:
  contents: read
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
```

| Ключ | Что означает |
|---|---|
| `name` | имя workflow в UI |
| `on` | события: `push`, `pull_request`, `workflow_dispatch` |
| `permissions` | права `GITHUB_TOKEN`; минимум — `contents: read` |
| `jobs` | набор jobs; каждый job — отдельный runner |
| `runs-on` | образ runner: `ubuntu-latest` |
| `steps` | шаги job; `uses` — готовый action, `run` — команда |
| `needs` | зависимость job от другого job |
| `with` | параметры action |
| `concurrency` | отмена устаревших запусков на той же ветке |

Заготовка не содержит `setup-go`, `vet`, `test` и сборки образа: это следующие шаги. В полном CI
job `build` уже собирает образ; в M0 это только зелёный placeholder.

**Полный CI.** Тот же набор, что локально, плюс кэш модулей и сборка образа:

```yaml
name: ci

on:
  push:
    branches: [main]
  pull_request:

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-go@v5
        with:
          go-version: "1.27"
          cache: true               # кэш go build + module cache
      - name: Vet
        run: go vet ./...
      - name: Lint
        uses: golangci/golangci-lint-action@v9
        with:
          version: v2.12            # golangci-lint v2; пиньте конкретный minor
      - name: Test
        run: go test -race -count=1 ./...
      - name: Coverage gate
        run: |
          go test -coverprofile=coverage.out ./internal/service/...
          go tool cover -func=coverage.out | awk '/^total:/{if ($3+0 < 70) exit 1}'

  build:
    needs: test
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: docker/setup-buildx-action@v3
      - uses: docker/build-push-action@v6
        with:
          context: .
          push: false
          cache-from: type=gha
          cache-to: type=gha,mode=max
```

`actions/setup-go` с `cache: true` кэширует модули и build cache; `docker/build-push-action`
кэширует слои через `type=gha`. Сторонние actions пиньте по SHA, а не по `@vN`; официальные
`actions/*` можно оставить на мажорном теге. `permissions: contents: read` достаточно для тестов и
сборки; секреты публикации — только в GitHub Secrets и environment protection.
`pull_request_target` с недоверенным кодом не используйте: он даёт доступ к секретам.

**Failure modes.**

- `docker run` от root — лишние права.
- `.env` в образе — утечка секретов.
- `latest` тег — невоспроизводимая сборка.
- Нет `-count=1` — тесты используют кэш и не перезапускаются.
- CI не собирает образ — Dockerfile ломается незаметно.
- Нет кэша — медленный CI.
- Миграция из каждой реплики `api` — две копии `goose up` бьются за одну схему, конфликт на
  `duplicate column`/lock; чинится one-shot сервисом `migrate` или advisory lock.
- `depends_on` без `healthcheck` — `api` стартует раньше, чем PostgreSQL принимает соединение,
  и падает с `connection refused` в рестарт-петлю; `condition: service_healthy` + `pg_isready`
  это снимает.
- Секрет в compose-файле — `POSTGRES_PASSWORD` уезжает в коммит; уносите в `${VAR}`/`.env`
  (не коммитится) или GitHub Secrets.
- `version:` в compose — предупреждение в Compose v2; ключ устарел, удалите его.
- Порт `5432` занят локальным PostgreSQL — меняйте host-порт или биндите `127.0.0.1`.
- Старый volume с другим паролем — `POSTGRES_PASSWORD` применяется только при первой инициализации;
  `down -v` удаляет данные, `ALTER ROLE` меняет пароль без потери.
- `localhost` в `DATABASE_URL` внутри `api` — это сам `api`, а не `postgres`; в контейнере нужен
  хост-сервис.
- `down -v` на проде — удаляет named volume вместе с данными.
- Ошибка в отступах workflow — YAML не парсится, job не запускается; проверяйте `actionlint`.
- Нет `actions/checkout` — job не видит репозиторий и падает на первом шаге.
- `on` переименован или вложен не туда — workflow не срабатывает.

**Проверь себя.** Зачем multi-stage? Что делает `CGO_ENABLED=0`? Почему non-root? Почему версию
Go нужно фиксировать? Чем `depends_on: service_started` отличается от `service_healthy`? Что
делает `permissions: contents: read` в workflow?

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

### 3.9. Аутентификация и авторизация

**Зачем это знать.** M3 — самый большой milestone после каркаса: регистрация, логин, JWT, RBAC.
Ошибка здесь дороже, чем в CRUD: утечка пароля или пропуск проверки прав даёт доступ к чужой команде.

**Mental model.** Аутентификация отвечает на «кто вы», авторизация — «что вам можно». Пароль
проверяется один раз и заменяется на **JWT** (JSON Web Token) — подписанный токен, который клиент
шлёт в `Authorization: Bearer`. RBAC сопоставляет роль из токена с действием над ресурсом;
tenant (команда) ограничивает, до какого `team_id` дотягивается роль.

**Пароли.** Храните не пароль, а **хеш** медленного KDF: bcrypt (cost 10–12) или argon2id
(m=19 MiB, t=2, p=1 по OWASP). Быстрый хеш (MD5/SHA) перебирается миллиардами в секунду, bcrypt
с cost 12 — сотнями. Сравнение — `bcrypt.CompareHashAndPassword`, никогда не `==` по строке.
Pepper (общий секрет поверх соли) добавляет слой, но усложняет ротацию; для проекта достаточно
соли, которую bcrypt/argon2id генерируют сами.

**JWT: зачем и как устроен.** JWT — подписанный, но не зашифрованный токен. Он состоит из трёх
base64url-частей: `header.payload.signature`. Header задаёт `alg` и `kid`; payload — claims;
signature — HMAC или асимметричная подпись. Клиент шлёт `Authorization: Bearer <token>`, сервер
проверяет подпись и claims и не ходит в БД на каждый запрос. Плата — отзыв: до `exp` токен
валиден, если не вести stateful denylist.

**Claims.** `sub` — кто, `exp` — когда протух, `iat` — когда выпущен, `iss`/`aud` — кто
выпустил/кому, `jti` — id токена для отзыва, `kid` — какой ключ использован. Проверяйте все:
`alg` из белого списка (никакого `none`), `exp` в будущем, `iss`/`aud` свои, `kid` из известного
набора. `kid` нужен для ротации: старый ключ держите до протухания выданных токенов. Base64url —
кодирование, а не шифрование: payload читается кем угодно, поэтому PII и секретов в claims нет.

**Функции сервиса.** В коде нужны не только «выпустить/проверить», а полный набор:

| Функция | Вход | Выход | Ошибки |
|---|---|---|---|
| `IssueAccess` | user, team, role, TTL | подписанный JWT | ошибка подписи |
| `IssueRefresh` | user, session ID, TTL | opaque-токен + хеш в БД | ошибка записи |
| `ParseAccess` | token, ожидаемые `iss`/`aud` | claims | expired/invalid/malformed |
| `Refresh` | refresh, session ID | новая пара | revoked/expired/reuse |
| `Revoke` | session ID / `jti` | — | not found |
| `AuthMiddleware` | `http.Handler` | `http.Handler` | `401` |
| `RequireRole` | роль | middleware | `403` |

`IssueAccess` — чистая функция от user/team/role и ключа. `ParseAccess` не должна ходить в БД;
`Refresh` и `Revoke` — stateful, поэтому им нужен store. `AuthMiddleware` разбирает
`Authorization`, кладёт claims в context и вызывает следующий handler; `RequireRole` проверяет
роль уже после аутентификации.

**Библиотека.** `golang-jwt/jwt/v5` даёт выпуск и разбор:

| Метод | Назначение |
|---|---|
| `NewWithClaims(method, claims, opts...)` | создать токен с claims |
| `Token.SignedString(key)` | подписать и получить строку |
| `ParseWithClaims(raw, claims, keyFunc, opts...)` | разобрать, проверить подпись и claims |
| `Parse(raw, keyFunc, opts...)` | разобрать в `MapClaims` |
| `WithValidMethods([]string{"HS256"})` | белый список алгоритмов |
| `WithIssuer`, `WithAudience`, `WithExpirationRequired` | обязательные claims |
| `WithLeeway(30*time.Second)` | допуск на расхождение часов |
| `WithTimeFunc(f)` | фиксированное время в тестах |

`keyFunc` выбирает ключ по `kid` и типу алгоритма; не возвращайте ключ, не проверив `alg`.
`errors.Is(err, jwt.ErrTokenExpired)` отличает протухший токен от подделки.

**Пример: HS256 на stdlib.** Чтобы понять механику, соберите токен руками. Это упрощение: нет
`kid`, ротации и refresh.

```go
// verified: go build
package main

import (
    "crypto/hmac"
    "crypto/sha256"
    "encoding/base64"
    "encoding/json"
    "errors"
    "fmt"
    "strings"
    "time"
)

type header struct {
    Alg string `json:"alg"`
    Typ string `json:"typ"`
}

type claims struct {
    Sub string `json:"sub"`
    Iss string `json:"iss"`
    Aud string `json:"aud"`
    Exp int64  `json:"exp"`
    Iat int64  `json:"iat"`
}

var errInvalid = errors.New("invalid token")

func sign(secret []byte, c claims) (string, error) {
    h, err := json.Marshal(header{Alg: "HS256", Typ: "JWT"})
    if err != nil {
        return "", err
    }
    p, err := json.Marshal(c)
    if err != nil {
        return "", err
    }
    signing := base64.RawURLEncoding.EncodeToString(h) + "." + base64.RawURLEncoding.EncodeToString(p)
    mac := hmac.New(sha256.New, secret)
    _, _ = mac.Write([]byte(signing))
    return signing + "." + base64.RawURLEncoding.EncodeToString(mac.Sum(nil)), nil
}

func parse(secret []byte, raw string, now time.Time) (claims, error) {
    parts := strings.Split(raw, ".")
    if len(parts) != 3 {
        return claims{}, errInvalid
    }
    hb, err := base64.RawURLEncoding.DecodeString(parts[0])
    if err != nil {
        return claims{}, errInvalid
    }
    var h header
    if err := json.Unmarshal(hb, &h); err != nil || h.Alg != "HS256" {
        return claims{}, errInvalid
    }
    mac := hmac.New(sha256.New, secret)
    _, _ = mac.Write([]byte(parts[0] + "." + parts[1]))
    sig, err := base64.RawURLEncoding.DecodeString(parts[2])
    if err != nil || !hmac.Equal(sig, mac.Sum(nil)) {
        return claims{}, errInvalid
    }
    pb, err := base64.RawURLEncoding.DecodeString(parts[1])
    if err != nil {
        return claims{}, errInvalid
    }
    var c claims
    if err := json.Unmarshal(pb, &c); err != nil {
        return claims{}, errInvalid
    }
    if c.Exp == 0 || now.Unix() >= c.Exp {
        return claims{}, errInvalid
    }
    return c, nil
}

func main() {
    secret := []byte("dev-secret")
    raw, err := sign(secret, claims{Sub: "42", Iss: "taskflow", Aud: "taskflow-api", Exp: time.Now().Add(15 * time.Minute).Unix(), Iat: time.Now().Unix()})
    if err != nil {
        panic(err)
    }
    c, err := parse(secret, raw, time.Now())
    if err != nil {
        panic(err)
    }
    fmt.Println(c.Sub)
}
```

**Пример: `golang-jwt`.** В проекте — библиотека; фрагмент не компилируется в книге, потому что
зависит от внешнего пакета:

```go
// без маркера: внешний пакет, не проверяется компилятором в книге
claims := Claims{
    UserID: userID,
    TeamID: teamID,
    Role:   role,
    RegisteredClaims: jwt.RegisteredClaims{
        Subject:   strconv.FormatInt(userID, 10),
        Issuer:    "taskflow",
        Audience:  jwt.ClaimStrings{"taskflow-api"},
        ExpiresAt: jwt.NewNumericDate(time.Now().Add(15 * time.Minute)),
        IssuedAt:  jwt.NewNumericDate(time.Now()),
        ID:        sessionID,
    },
}
token := jwt.NewWithClaims(jwt.SigningMethodHS256, claims)
raw, err := token.SignedString(secret)
// ...
parsed, err := jwt.ParseWithClaims(raw, &Claims{}, func(t *jwt.Token) (any, error) {
    if t.Method.Alg() != jwt.SigningMethodHS256.Alg() {
        return nil, fmt.Errorf("unexpected alg %q", t.Method.Alg())
    }
    return secret, nil
}, jwt.WithValidMethods([]string{"HS256"}), jwt.WithIssuer("taskflow"),
    jwt.WithAudience("taskflow-api"), jwt.WithExpirationRequired())
// дальше: if err != nil || !parsed.Valid { ... }
```

`jwt.WithValidMethods` уже отсекает `none` и чужие алгоритмы; проверка в `keyFunc` — второй барьер.
`token.Header["kid"]` выбирает ключ при ротации.

**Middleware.** Аутентификация — обычное middleware из §3.2. Оно разбирает ровно один
`Authorization: Bearer`, при ошибке отдаёт `401` с `WWW-Authenticate: Bearer` и не логирует токен:

```go
// без маркера: использует пакет jwt и типы проекта
func auth(secret []byte, next http.Handler) http.Handler {
    return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
        values := r.Header.Values("Authorization")
        if len(values) != 1 {
            w.Header().Set("WWW-Authenticate", "Bearer")
            http.Error(w, "unauthorized", http.StatusUnauthorized)
            return
        }
        raw, ok := strings.CutPrefix(values[0], "Bearer ")
        if !ok || raw == "" {
            w.Header().Set("WWW-Authenticate", "Bearer")
            http.Error(w, "unauthorized", http.StatusUnauthorized)
            return
        }
        claims, err := parseAccess(raw, secret)
        if err != nil {
            w.Header().Set("WWW-Authenticate", "Bearer")
            http.Error(w, "unauthorized", http.StatusUnauthorized)
            return
        }
        next.ServeHTTP(w, r.WithContext(withClaims(r.Context(), claims)))
    })
}
```

**Refresh и отзыв.** Access живёт 15–30 минут. Refresh — opaque-токен в БД (хранится хеш), при
каждом обновлении ротируется; повторное использование старого refresh — сигнал компрометации,
сессия отзывается. JWT не умеет мгновенный отзыв без состояния: для logout храните `jti` в
denylist до `exp` или держите `sessions.revoked_at`. Для TaskFlow достаточно короткого TTL и
refresh; для банка — session в БД.

**Хранение на клиенте.** Bearer в памяти вкладки не переживает перезагрузку, зато не остаётся в
`localStorage`; XSS всё равно может перехватить его во время запроса. `httpOnly` + `Secure` cookie
защищает от чтения токена скриптом, но требует CSRF-защиты. В `localStorage` токен доступен любому
скрипту на странице — для админки это плохой выбор.

**RBAC.** Токен отвечает на «кто вы», но не на «что можно». Роли: `owner` (владелец команды),
`admin` (управляет членами и задачами), `member` (работает с задачами). Матрица:

| Действие | owner | admin | member |
|---|---|---|---|
| удалить команду | да | нет | нет |
| пригласить/удалить участника | да | да | нет |
| создать/править задачу | да | да | да |
| читать задачи | да | да | да |

Главное — **tenant isolation**: каждый запрос ограничен `team_id` из JWT, и repo не принимает
`team_id` из тела. Если забыть `where team_id = $1`, `member` прочитает чужую задачу по `id`.

**Failure modes.**

- `alg: none` не отброшен — атакующий подделывает токен без подписи.
- `exp`/`iss`/`aud` не проверены — принят чужой или протухший токен.
- Секрет в коде — утечка репозитория компрометирует все токены.
- `member` читает задачу по `id` без `team_id` — горизонтальная утечка (IDOR).
- Пароль хеширован MD5/SHA — перебирается офлайн за минуты.
- `kid` без белого списка — подмена ключа/алгоритма.
- `alg` из токена выбирает ключ — key confusion: HMAC проверяется публичным RSA-ключом.
- `iss`/`aud` не проверены — токен другого сервиса принимается как свой.
- Токен попал в лог или в URL — утечка через логи, историю и referer.
- Refresh без ротации — украденный токен живёт до истечения.
- Долгий access TTL — отзыв фактически невозможен.
- `localStorage` — XSS читает токен; для админки лучше `httpOnly` cookie + CSRF.
- Payload считают зашифрованным — base64url читается без ключа.

**Trade-offs.**

| Решение | Плюсы | Минусы | Когда выбирать |
|---|---|---|---|
| JWT + короткий TTL | stateless, дешёвая проверка | отзыв только по `exp` | этот проект |
| Session в БД | мгновенный отзыв | запрос к БД на каждый вызов | банкинг, админки |
| HS256 | один секрет, просто | секрет у всех проверяющих | один сервис |
| RS256/EdDSA | проверка публичным ключом, ротация | управление ключами, медленнее | несколько сервисов |
| access + refresh | короткий access, отзыв refresh | нужен store и rotation | этот проект |
| denylist `jti` | мгновенный отзыв | состояние на каждый запрос | logout, высокие требования |
| bcrypt | проверенный, встроен в Go-экосистему | медленнее argon2id против GPU | этот проект |
| argon2id | устойчив к GPU/ASIC | больше параметров, легко ошибиться | новые проекты с требованиями |

**Проверь себя.** Чем аутентификация отличается от авторизации? Почему нельзя хранить пароль
хешированным SHA-256? Что делать, если нужно отозвать JWT до `exp`? Где проверять `team_id`?
Почему payload JWT нельзя считать секретом? Чем access отличается от refresh и где хранить refresh?

**Источники.** [RFC 7519 JWT](https://www.rfc-editor.org/rfc/rfc7519.html) ·
[RFC 8725 JWT BCP](https://www.rfc-editor.org/rfc/rfc8725.html) ·
[OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) ·
[golang-jwt/jwt/v5](https://pkg.go.dev/github.com/golang-jwt/jwt/v5) ·
[golang.org/x/crypto/bcrypt](https://pkg.go.dev/golang.org/x/crypto/bcrypt)

### 3.10. Конфиг, логи, наблюдаемость

**Зачем это знать.** M1 требует конфиг из env и `slog`, а DoD обещает request ID в каждом логе.
Без единого конфига и структурированных логов вы не разберёте инцидент и не поднимете проект
у другого человека.

**Mental model.** Конфиг — явный список env-переменных с дефолтами только для локального запуска;
лог — структурированная запись с request ID, которую фильтруют по полю, а не grep'ают по строке.
Наблюдаемость в главе 01 — это «логи + request ID»; метрики и трейсы придут в главах 02–05.

**Конфиг.** Читайте env в `main.go`, валидируйте при старте и падайте с понятной ошибкой, если
`DATABASE_URL` пуст. Дефолты допустимы только для локального запуска; у секретов дефолтов нет:

```go
// verified: go build
package main

import (
    "errors"
    "fmt"
    "os"
)

type Config struct {
    HTTPAddr    string
    DatabaseURL string
    JWTSecret   string
}

func loadConfig() (Config, error) {
    cfg := Config{
        HTTPAddr:    envOr("HTTP_ADDR", ":8080"),
        DatabaseURL: os.Getenv("DATABASE_URL"),
        JWTSecret:   os.Getenv("JWT_SECRET"),
    }
    switch {
    case cfg.DatabaseURL == "":
        return Config{}, errors.New("DATABASE_URL is required")
    case cfg.JWTSecret == "":
        return Config{}, errors.New("JWT_SECRET is required")
    }
    return cfg, nil
}

func envOr(key, fallback string) string {
    if v := os.Getenv(key); v != "" {
        return v
    }
    return fallback
}

func main() {
    cfg, err := loadConfig()
    if err != nil {
        fmt.Fprintln(os.Stderr, err)
        os.Exit(1)
    }
    _ = cfg
}
```

Шаблон `.env.example` описывает переменные без реальных значений; `cp .env.example .env` — точка
входа из `BOOK_CONTEXT.md` §2.2.

**Логи: `log/slog`.** `slog` — структурированные логи из stdlib. Запись состоит из времени,
уровня, сообщения и атрибутов `key=value`; handler решает, как её сериализовать. В проде —
JSON: `NewJSONHandler(os.Stdout, &slog.HandlerOptions{Level: slog.LevelInfo, AddSource: true})`;
локально — `NewTextHandler`. `slog.New(handler)` создаёт logger, `slog.SetDefault` меняет
глобальный. Request ID middleware — в §3.2; здесь — как настроить logger и handler.

**Методы `Logger`.**

| Метод | Что делает | Когда использовать |
|---|---|---|
| `Debug`, `Info`, `Warn`, `Error` | пишут запись с уровнем | обычные события |
| `DebugContext`, `InfoContext`, `WarnContext`, `ErrorContext` | то же, но передают `context` в handler | request-scoped данные |
| `Log(ctx, level, msg, args...)` | уровень вычисляется в рантайме | обёртки, динамический уровень |
| `LogAttrs(ctx, level, msg, attrs...)` | типизированные `Attr` без `any` | горячий путь, меньше аллокаций |
| `With(args...)` | возвращает logger с постоянными атрибутами | `service`, `request_id` |
| `WithGroup(name)` | группирует последующие атрибуты | вложенные объекты |
| `Enabled(ctx, level)` | проверяет, будет ли запись | дорогие вычисления |
| `Handler()` | возвращает текущий handler | обёртки, тесты |

Уровни: `LevelDebug` (-4), `LevelInfo` (0), `LevelWarn` (4), `LevelError` (8). `LevelVar`
позволяет менять уровень на лету без пересоздания handler. Если атрибут дорогой, сначала
проверьте `logger.Enabled(ctx, slog.LevelDebug)`.

**Handler.** Handler — приёмник записей; `Logger` только готовит `Record` и вызывает его:

```go
type Handler interface {
    Enabled(context.Context, Level) bool
    Handle(context.Context, Record) error
    WithAttrs(attrs []Attr) Handler
    WithGroup(name string) Handler
}
```

`Record` содержит `Time`, `Message`, `Level`, `PC` и атрибуты; `PC` — program counter (счётчик
команд) вызывающего. `HandlerOptions` задаёт `Level`, `AddSource` и `ReplaceAttr`; `AddSource` добавляет
атрибут `source`, `ReplaceAttr` редактирует или удаляет поля (пароли, токены). Встроенные
`JSONHandler` и `TextHandler` покрывают почти всё; свой handler нужен для нестандартного формата,
фильтрации или redaction.

**Что видит handler.**

| Что | Как | Зачем |
|---|---|---|
| уровень | `r.Level == slog.LevelError`, `>= slog.LevelWarn` | фильтр, маршрутизация |
| сообщение | `switch r.Message`, `strings.Contains` | особые события |
| caller | `runtime.CallersFrames([]uintptr{r.PC})` | файл, функция, строка |
| атрибуты | `r.Attrs(func(a slog.Attr) bool { ... })` | redaction, формат |
| имя метода | нельзя | `Record` не хранит `Info` vs `InfoContext` |

Если нужно понять, какой именно вызов сработал, сравнивайте уровень и восстанавливайте caller по
`PC`; имени метода `Info`/`InfoContext` в `Record` нет — его можно добавить только обёрткой на
стороне вызова.

**Пример handler.** Он фильтрует по уровню, скрывает `password`, пишет caller и поддерживает
`With`/`WithGroup`:

```go
// verified: go build
package main

import (
    "context"
    "fmt"
    "io"
    "log/slog"
    "runtime"
    "strings"
    "sync"
)

type handler struct {
    mu       *sync.Mutex
    w        io.Writer
    minLevel slog.Level
    attrs    []slog.Attr
    groups   []string
}

func newHandler(w io.Writer, minLevel slog.Level) *handler {
    return &handler{mu: &sync.Mutex{}, w: w, minLevel: minLevel}
}

func (h *handler) Enabled(_ context.Context, level slog.Level) bool {
    return level >= h.minLevel
}

func (h *handler) Handle(_ context.Context, r slog.Record) error {
    var b strings.Builder
    fmt.Fprintf(&b, "level=%s msg=%q", r.Level, r.Message)
    if r.PC != 0 {
        fs := runtime.CallersFrames([]uintptr{r.PC})
        frame, _ := fs.Next()
        fmt.Fprintf(&b, " caller=%s:%d", frame.File, frame.Line)
    }
    for _, a := range h.attrs {
        writeAttr(&b, h.groups, a)
    }
    r.Attrs(func(a slog.Attr) bool {
        writeAttr(&b, h.groups, a)
        return true
    })
    b.WriteByte('\n')
    h.mu.Lock()
    defer h.mu.Unlock()
    _, err := io.WriteString(h.w, b.String())
    return err
}

func writeAttr(b *strings.Builder, groups []string, a slog.Attr) {
    if a.Key == "password" {
        a.Value = slog.StringValue("***")
    }
    key := a.Key
    if len(groups) > 0 {
        key = strings.Join(groups, ".") + "." + key
    }
    fmt.Fprintf(b, " %s=%v", key, a.Value)
}

func (h *handler) WithAttrs(attrs []slog.Attr) slog.Handler {
    h2 := *h
    h2.attrs = append(append([]slog.Attr(nil), h.attrs...), attrs...)
    return &h2
}

func (h *handler) WithGroup(name string) slog.Handler {
    h2 := *h
    h2.groups = append(append([]string(nil), h.groups...), name)
    return &h2
}

func main() {
    logger := slog.New(newHandler(io.Discard, slog.LevelInfo)).With("service", "taskflow")
    logger.WithGroup("http").Info("request", "method", "GET", "password", "secret")
}
```

`WithAttrs` и `WithGroup` возвращают копию, а не мутируют общий handler; `mu` — указатель, чтобы
копии делили один writer. `Record.Clone` нужен, только если запись сохраняется после `Handle`.
Handler должен быть безопасен для конкурентных вызовов.

**PII и уровни.** В логи не попадают пароли, токены, тела запросов и полные email. Уровни:
`Debug` (локально), `Info` (норма), `Warn` (повтор, деградация), `Error` (требует внимания).
`500` логируется с `Error` + request ID + внутренней ошибкой; наружу уходит стабильный код (§3.3).

**Failure modes.**

- Секрет в дефолте конфига — утечка при пропуске env.
- Конфиг читается лениво по ходу запроса — рассинхрон и сложный запуск.
- Логи без request ID — инцидент не связать с запросом.
- PII в логах — пароль/токен утекает в сборщик.
- `slog` в текстовом режиме на проде — нельзя фильтровать по полям.
- Непарные аргументы в `Info("msg", "key")` — в лог попадает `!BADKEY`, поле теряется.
- `WithGroup` не реализован в своём handler — вложенные атрибуты теряют префикс.
- Handler мутирует общее состояние — data race под нагрузкой; `mu`/копии обязательны.
- `Record` сохранён после `Handle` без `Clone` — атрибуты меняются под ногами.
- `slog.SetDefault` в библиотеке — тесты и приложение зависят от глобального логгера.
- `LogAttrs` и `Info` смешаны без причины — лишние аллокации на горячем пути.

**Trade-offs.**

| Решение | Плюсы | Минусы | Когда выбирать |
|---|---|---|---|
| env-переменные | 12-factor, секреты не в репозитории | нет типов и вложенности | этот проект |
| YAML/файл конфига | структура, вложенность | монтирование, версии схемы | много сервисов, Helm |
| падать при старте | ошибка видна сразу | нет «мягкого» деградирования | обязательные параметры |
| дефолт для секрета | локальный запуск без настройки | утечка при забытом env | никогда для секретов |
| `slog` JSON | фильтрация по полям, парсинг | хуже читается глазами | прод и CI |
| `slog` text | читаемо в терминале | нет полей для запросов | только локально |
| stdlib `slog` | без зависимостей, стабильный API | меньше готовых интеграций | этот проект |
| zap/zerolog | быстрее, больше экосистемы | зависимость и свой API | высоконагруженный сервис |
| `ReplaceAttr` | redaction без handler | только простые правила | секреты по ключу |
| свой `Handler` | любой формат и маршрутизация | нужно писать и тестировать | нестандартный лог |
| `LogAttrs` | меньше аллокаций | больше кода | горячий путь |

**Проверь себя.** Зачем падать при старте, если `DATABASE_URL` пуст? Чем `Debug` отличается от
`Info`? Почему request ID должен быть и в логе, и в ответе? Что видит handler и почему он не знает
имя метода `Info`/`InfoContext`? Зачем нужен `WithGroup`?

**Источники.** [log/slog](https://pkg.go.dev/log/slog) ·
[Structured Logging with slog](https://go.dev/blog/slog) ·
[Go 1.21 release notes](https://go.dev/doc/go1.21) ·
[net/http Request](https://pkg.go.dev/net/http#Request)

## 4. План реализации

### M0. Каркас и окружение — 4 ч

- [ ] Создать репозиторий, `go mod init github.com/<user>/taskflow`, `.gitignore`, `README.md`.
- [ ] Структура `cmd/api`, `internal/`, `migrations/`.
- [ ] Сервер-заглушка `cmd/api/main.go` (пустой `http.ServeMux`; `/healthz` → 200 добавлен в M1).
- [ ] `Makefile`: `run`, `test`, `lint` (`go vet` до M5), `migrate-up`.
- [ ] `.env.example` (`POSTGRES_PASSWORD`, `JWT_SECRET`, `HTTP_ADDR`); `.env` — в `.gitignore`.
- [ ] `docker-compose.yml` с PostgreSQL 19.
- [ ] Заготовка GitHub Actions workflow: job `build` на `push` и `pull_request`, без шагов сборки.

**Acceptance:** `make run` собирает и запускает сервер-заглушку; `cp .env.example .env && docker
compose up -d` поднимает БД, `pg_isready` возвращает `accepting connections`; workflow `ci`
зелёный на `push` и `pull_request`. `/healthz` появится в M1.

### M1. HTTP-скелет — 6 ч

- [ ] Конфиг из env (порт, таймауты; `DATABASE_URL` — в M2, `JWT_SECRET` — в M3; `/readyz` до M2 — заглушка 200).
- [ ] `slog` в JSON, request ID middleware.
- [ ] Роутер, `/healthz`, `/readyz` (заглушка до M2).
- [ ] Таймауты сервера (`ReadHeaderTimeout`, `ReadTimeout`, `WriteTimeout`, `IdleTimeout`) и graceful shutdown.
- [ ] Recover middleware.

**Acceptance:** `/healthz` отвечает 200, сервер корректно завершается по SIGTERM, в логах есть request ID,
есть тест на shutdown.

### M2. Схема и доступ к данным — 8 ч

- [ ] Миграции: users, teams, tasks, comments, team_members (у `team_members` — колонка `role`; у `comments` — `task_id`, `author_id`, `body`).
- [ ] pgxpool с настройками (`MaxConns`, `MinConns`, `MaxConnLifetime`, `MaxConnIdleTime`, `HealthCheckPeriod`).
- [ ] Repo-методы для `tasks`: create/get/list/update/delete.
- [ ] Интеграционный тест с testcontainers: миграции с нуля и repo-методы.
- [ ] Индексы: лента (`team_id`, `created_at desc, id desc`), фильтр по статусу и partial index по `assignee_id`.
- [ ] `EXPLAIN (ANALYZE, BUFFERS)` для двух запросов, выводы в README.

**Acceptance:** миграции накатываются с нуля, интеграционный тест с testcontainers проходит.

### M3. Аутентификация и CRUD — 10 ч

- [ ] Регистрация/логин, bcrypt/argon2id.
- [ ] JWT (access) + middleware; проверка `exp`, `iss`/`aud`, подписи и `alg` из белого списка.
- [ ] Refresh-токен в БД с rotation и logout/revoke; access TTL 15–30 минут.
- [ ] RBAC и tenant isolation: owner/admin/member, `team_id` только из JWT.
- [ ] CRUD команд и участников: создание команды (создатель → `owner`), список, приглашение/удаление участника, смена роли.
- [ ] CRUD задач, смена статуса, назначение исполнителя из участников команды.
- [ ] Валидация входа, единый формат ошибок `application/problem+json`.
- [ ] Комментарии к задачам.

**Acceptance:** e2e-сценарий в тесте: регистрация → логин → создание команды → задача → назначение исполнителя → комментарий → закрытие.

### M4. Production hardening — 8 ч

- [ ] `Idempotency-Key` для `POST /api/v1/tasks`.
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
- [ ] README: запуск, env (`.env.example`), curl-примеры, архитектура.
- [ ] Runbook: что делать при 500, недоступной БД и утечке секретов/PII.
- [ ] Бенчмарк списка задач, результаты в README.
- [ ] Self-review по чек-листу, mock-интервью 45 минут.

**Acceptance:** на свежем клоне `cp .env.example .env && docker compose up -d` поднимает API и БД без ручных правок; `curl -i localhost:8080/healthz` → `200`.

## 5. Definition of Done

- `docker compose up` поднимает API и БД; миграции применяются автоматически.
- Все тесты проходят с `-race`; CI зелёный.
- Нет секретов в репозитории; `.env.example` описывает переменные.
- OpenAPI совпадает с реализацией; контрактный тест (5 curl-примеров §3.3) прогоняется в CI.
- README содержит архитектурную схему и 5 curl-примеров.
- Логи структурированы, есть request ID; 500 не раскрывает внутренности.
- Есть тест на graceful shutdown и на идемпотентность.
- Есть демо-сценарий на 5 минут: создать команду → задачу → комментарий → закрыть задачу.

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
- Как вы храните пароль и почему нельзя хешировать его SHA-256?
- Чем JWT отличается от session в БД и что делать при отзыве токена?

## 7. Источники

- [Go spec](https://go.dev/ref/spec) · [Effective Go](https://go.dev/doc/effective_go)
- [net/http](https://pkg.go.dev/net/http) · [Go 1.22 routing](https://go.dev/blog/routing-enhancements)
- [PostgreSQL docs](https://www.postgresql.org/docs/current/) · [Use The Index, Luke!](https://use-the-index-luke.com/)
- [pgx](https://github.com/jackc/pgx) · [sqlc](https://sqlc.dev/) · [goose](https://github.com/pressly/goose)
- [testcontainers-go](https://golang.testcontainers.org/) · [httptest](https://pkg.go.dev/net/http/httptest)
- [golangci-lint](https://golangci-lint.run/) · [OWASP API Security](https://owasp.org/API-Security/editions/2023/en/0x11-t10/)
- [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)

## 8. Что дальше

- **Вы уже умеете:** поднимать сервис с PostgreSQL одной командой, гонять запросы через слои
  handler → service → repo, тестировать unit/`httptest`/testcontainers, закрывать деплой
  graceful shutdown и CI.
- **Глава 02 добавляет:** второй процесс (relay/consumer), брокер Kafka, outbox, кэш Redis,
  аналитику ClickHouse и гарантии доставки событий.
- **Возьмите с собой:** структуру `cmd/`/`internal/`, `Makefile`, compose-подход, `pgxpool`,
  request ID, testcontainers и CI-пайплайн.
- **Не переносите:** auth/RBAC и схему TaskFlow — в главе 02 событийная схема и нет команд/задач.
- **Почему это логично:** TaskFlow уже умеет идемпотентность, но у него один writer; Pulse
  добавляет второго writer'а и брокер, поэтому там нужен outbox (§3.3 главы 02).
- **Проверьте перед стартом:** `go version` (1.27), `docker compose version`, `psql --version`;
  запустите `docker compose up -d && make migrate-up && make test` в TaskFlow.
