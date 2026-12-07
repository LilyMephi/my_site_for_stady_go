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

> **Веб-версия этого раздела:** [theory.html](./theory.html) — с навигацией, подсветкой кода и печатной
> вёрсткой. Markdown ниже остаётся каноническим исходником.

### 3.1. Архитектура: handler → service → repo

Начните с **модульного монолита** из трёх слоёв. Микросервисы на этом этапе — способ добавить себе сеть, таймауты
и распределённые транзакции без пользы.

```
HTTP → middleware → handler → service → repo → PostgreSQL
                                  │
                                  └── domain types / errors
```

Правила, которые важнее названий слоёв:

- **Зависимости направлены внутрь.** Handler знает про service, service — про интерфейс repo, repo — про pgx.
  Domain-типы не импортируют HTTP и SQL.
- **Интерфейс объявляет потребитель.** Если service нужен `TaskRepo`, интерфейс живёт в пакете `task`, а не в
  пакете `postgres`. Это делает тесты простыми: подставили fake — проверили бизнес-правило.
- **Не плодите слой ради слоя.** Если операция — один `SELECT`, handler может вызвать repo. Но как только появляется
  правило («нельзя закрыть задачу без исполнителя»), оно уходит в service.
- **DI руками.** В `main.go` соберите pool → repo → service → handler. Это 30 строк, которые видно целиком;
  `wire`/`fx` добавите, когда граф вырастет.

Типы домена:

```go
type Task struct {
    ID          int64
    TeamID      int64
    Title       string
    Description string
    Status      Status
    AssigneeID  *int64
    Version     int64
    CreatedAt   time.Time
    UpdatedAt   time.Time
}

type Status string

const (
    StatusTodo  Status = "todo"
    StatusDoing Status = "doing"
    StatusDone  Status = "done"
)
```

`Status` — именованный тип, а не `string`: он не даёт случайно передать `string`-переменную и путать `Status`
с `string`. Опечатки в строковых литералах компилятор не поймает — для этого нужен `Validate()`.

### 3.2. HTTP-сервер, который не падает

**Таймауты обязательны.** Без них медленный клиент держит соединение и горутину бесконечно. Минимальный набор:

```go
srv := &http.Server{
    Addr:              ":8080",
    Handler:           mux,
    ReadHeaderTimeout: 5 * time.Second,  // slowloris
    ReadTimeout:       10 * time.Second,
    WriteTimeout:      20 * time.Second,
    IdleTimeout:       60 * time.Second,
}
```

**Роутинг.** С Go 1.22 стандартный `ServeMux` умеет методы и path-параметры:

```go
mux.HandleFunc("GET /api/v1/tasks/{id}", h.Get)
mux.HandleFunc("POST /api/v1/tasks", h.Create)
```

Этого достаточно для проекта. `chi` добавляет группы и middleware-стек; берите, если стандартного мало, но
объясните на интервью, что именно вы получили.

**Middleware** — это `func(http.Handler) http.Handler`. Порядок важен: recover → request ID → logging → auth →
rate limit → handler. Recovery пишет stack в лог, но наружу отдаёт 500 без деталей.

**JSON.** Всегда ограничивайте тело (`http.MaxBytesReader`), отключайте неизвестные поля
(`DisallowUnknownFields`), проверяйте `Content-Type`, не доверяйте `id` из тела — берите из path.

**Context.** В handler создавайте дочерний context с таймаутом от `r.Context()`. Не используйте
`context.Background()` внутри запроса: вы разрываете отмену.

**Graceful shutdown.** По `SIGTERM` перестаньте принимать новые соединения и дайте текущим до 10 секунд.
Если порт занят, процесс не должен молча висеть: отправьте ошибку `ListenAndServe` в канал и завершитесь.

```go
ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
defer stop()

errCh := make(chan error, 1)
go func() {
    if err := srv.ListenAndServe(); err != nil && !errors.Is(err, http.ErrServerClosed) {
        errCh <- err
    }
}()

select {
case err := <-errCh:
    slog.Error("server", "err", err)
case <-ctx.Done():
}

shutdownCtx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
defer cancel()
_ = srv.Shutdown(shutdownCtx)
```

### 3.3. Ошибки и их HTTP-маппинг

В Go ошибка — значение. Три уровня:

1. **Sentinel** для ожидаемых исходов: `ErrNotFound`, `ErrConflict`, `ErrForbidden`.
2. **Обёртка** с контекстом: `fmt.Errorf("get task %d: %w", id, err)`.
3. **Типизированная** ошибка для деталей: `ValidationError{Field: "title"}`.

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

Не отдавайте `err.Error()` наружу для 500: там могут быть имена таблиц, SQL и пути. Логируйте внутреннюю ошибку
с request ID, клиенту — стабильный код.

Разница статусов, которую спрашивают: **401** — не аутентифицирован, **403** — аутентифицирован, но нельзя,
**404** — нет ресурса (или нет доступа, если не хотите раскрывать существование), **409** — конфликт версий/уникальности,
**422** — семантически невалидные данные, **429** — rate limit.

### 3.4. PostgreSQL: схема, индексы, транзакции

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

**Индексы.** Индекс нужен под конкретный запрос. Для ленты без фильтра — `(team_id, created_at desc, id desc)`.
Для фильтра по статусу — `(team_id, status, created_at desc, id desc)`. `id` в конце нужен как tiebreaker
для keyset-пагинации. Для «мои задачи» — partial index по `assignee_id`. Проверяйте
`EXPLAIN (ANALYZE, BUFFERS)`, а не гадайте. Индекс замедляет вставки и занимает место — не индексируйте всё.

**N+1.** Список задач + исполнители: один запрос с `join` или batch-запрос по `id = any($1)`. Цикл с
`QueryRow` внутри — классическая ошибка.

**Пагинация.** `OFFSET` прост, но на больших таблицах сканирует и выбрасывает строки. Keyset:
`where (created_at, id) < ($1, $2) order by created_at desc, id desc limit $3`. Для первой страницы — без `where`.

**Транзакции.** `BeginTx` + `defer tx.Rollback(ctx)` + `Commit`. Для конкурентного обновления задачи:
оптимистичная блокировка по `version`:

```sql
update tasks
set title = $1, version = version + 1, updated_at = now()
where id = $2 and version = $3
returning version;
```

Если `RowsAffected() == 0` — версия устарела, отдайте 409. Альтернатива — `select ... for update`, но она держит
блокировку дольше и хуже масштабируется.

**Миграции.** `goose` (или `atlas`), только вперёд, в репозитории. Не меняйте уже применённые миграции. Для
несовместимых изменений — expand/contract: добавить колонку → заполнить → переключить код → удалить старую.

### 3.5. Тестирование без иллюзий

Пирамида: много unit-тестов на service, меньше handler-тестов через `httptest`, немного интеграционных с реальной
БД. Моки нужны на границах (repo, внешний клиент), а не на каждом шаге.

- **Table-driven** — стандарт: `tests := []struct{...}`, `t.Run`, `t.Parallel`.
- **httptest** — без сети: `httptest.NewRequest`, `httptest.NewRecorder`.
- **Интеграционные** — testcontainers-go поднимает PostgreSQL; миграции накатываются в `TestMain`. Это ловит
  ошибки SQL, которые fake-repo не поймает.
- **`-race`** — обязателен в CI. Гонки в тестах — тоже баги.
- **Покрытие** — ориентир 70% для service, но не цель. 100% покрытия при отсутствии assert'ов бесполезно.
- **Бенчмарки** — для горячих ручек (список задач, JSON), с `-benchmem`.

### 3.6. Надёжность: shutdown, идемпотентность, лимиты

**Idempotency-Key.** Клиент присылает заголовок, сервер хранит `(user_id, key)` с хешем тела и сохранённым ответом.
Повтор с тем же ключом возвращает тот же ответ; другое тело с тем же ключом — 409.

```sql
create table idempotency_keys (
    user_id     bigint not null,
    key         text not null,
    request_hash bytea not null,
    status_code int not null,
    response    jsonb not null,
    created_at  timestamptz not null default now(),
    primary key (user_id, key)
);
```

Старые ключи не храните вечно: задайте TTL (например, 24 часа) и удаляйте их фоновой job'ой. Иначе таблица
растёт быстрее, чем приходят полезные повторы.

**Rate limiting.** Для одного инстанса — token bucket в памяти (`golang.org/x/time/rate`). Для нескольких — Redis
с Lua-скриптом. На интервью важно сказать, что in-memory лимит не работает в кластере.

**Retry.** Повторяйте только идемпотентные операции, с exponential backoff и jitter. Не retry'те 400/401/403/422.
Ограничьте число попыток и общий deadline.

**Health.** `/healthz` — процесс жив; `/readyz` — готов принимать трафик (БД доступна). Не смешивайте.

### 3.7. Docker и CI

Multi-stage: сборка в `golang:1.26`, запуск в `distroless/static:nonroot`. `CGO_ENABLED=0`, `-trimpath`,
`-ldflags="-s -w"`. Версия в примере зафиксирована для воспроизводимости; на декабрь 2026 актуальна 1.26+,
проверьте [go.dev/dl](https://go.dev/dl/) перед стартом. Не запускайте от root, не копируйте `.env` в образ.

CI: `go vet`, `golangci-lint`, `go test -race -count=1 ./...`, сборка образа. Кэшируйте модули и слои.
Секреты — только через GitHub Secrets, не в YAML.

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

Частые ошибки:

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
