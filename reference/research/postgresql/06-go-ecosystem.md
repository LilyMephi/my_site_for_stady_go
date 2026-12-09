# Go-экосистема для PostgreSQL: pgx, sqlc, миграции, ошибки, тесты

**Дата:** 09.12.2026
**Блок:** 6 — Go-экосистема
**Проекты курса:** 01, 04, 05
**Цель:** собрать рабочий стек доступа к PostgreSQL на Go: драйвер `pgx/v5`, пул, генерация кода через `sqlc`, миграции, обработку ошибок по SQLSTATE и тесты на реальной базе. Отдельная цель — понимать, где инструмент помогает, а где начинает мешать, и не тащить в проект лишний слой.

> Версия: PostgreSQL 19 (`/docs/current`, релиз 19.11.2026); pgx v5.13.0, Go 1.25+ [1].

## Что нужно освоить (карта темы)

- **pgx/v5:** почему он, `pgx.Conn` vs `pgxpool.Pool`, адаптер `stdlib`, конфигурация через DSN/`ParseConfig`, TLS, режимы кеша prepared statements и их совместимость с PgBouncer.
- **pgxpool:** параметры пула, бюджет соединений, `Acquire`/`Release`/`Ping`/`Stat`, контекст на каждый запрос.
- **Сканирование:** `pgx.Rows`, `CollectRows`, `RowToStructByName`, `pgtype` для NULL, `uuid`/`numeric`/`time`, `SendBatch`, `CopyFrom`, `LISTEN`/`NOTIFY`.
- **sqlc:** SQL-first генерация, `sqlc.yaml`, аннотации `:one/:many/:exec/:copyfrom`, nullable-маппинг, overrides, ограничения, workflow.
- **Query builders:** squirrel и bob — когда оправданы.
- **Миграции:** goose, golang-migrate, atlas; forward-only, CI, embed.
- **Ошибки:** `*pgconn.PgError`, `errors.As`, SQLSTATE, маппинг в доменные ошибки, retryable.
- **Контекст:** проброс `context.Context`, таймауты, отмена, propagation из HTTP.
- **Наблюдаемость:** `QueryTracer`, OpenTelemetry, метрики пула, логирование.
- **Тесты:** testcontainers-go, реальная БД vs моки, миграции в тестах, транзакция-на-тест.

## Теория

### 1. Почему pgx/v5

pgx — «pure Go» драйвер и тулкит для PostgreSQL: низкоуровневый интерфейс, который даёт доступ к специфичным возможностям — `LISTEN`/`NOTIFY` и `COPY`, плюс адаптер к `database/sql` [1]. Тулкит (`pgtype`, разбор протокола) используется и сторонними проектами [1].

Аргументы, которые реально важны на практике:

- **Нативный протокол и бинарный формат.** Расширенный протокол с кешированием prepared statements — режим по умолчанию; текстовый формат используется только в `QueryExecModeExec`/`QueryExecModeSimpleProtocol` [1].
- **`COPY` из коробки:** `CopyFrom` может быть быстрее серии `INSERT` уже на **5 строках** [1].
- **`LISTEN`/`NOTIFY`** через `Conn.WaitForNotification`, который блокируется до уведомления или отмены контекста [1].
- **Batch-запросы** (`SendBatch`) — несколько запросов за один round-trip [1].
- **Богатая система типов** (`pgtype`), включая массивы, `jsonb`, `numeric`, `uuid`, диапазоны [8].

Контекст выбора: `lib/pq` находится в maintenance mode, и pgx стал дефолтным драйвером для многих Go-проектов — это прямо зафиксировано в документации sqlc [2].

### 2. pgx.Conn vs pgxpool.Pool vs stdlib

| Что | Когда использовать |
|---|---|
| `pgx.Conn` | одно соединение: CLI, одноразовые скрипты, воркер, который держит `LISTEN` |
| `pgxpool.Pool` | сервис с конкурентными запросами — **дефолтный выбор** |
| `stdlib.OpenDB` / `OpenDBFromPool` | нужна совместимость с `database/sql` (библиотека, ORM, `sqlc` с `sql_package: database/sql`) |

`stdlib` — это «слой совместимости от pgx к database/sql»; соединение открывается через `sql.Open("pgx", dsn)`, либо `stdlib.OpenDB(pgx.ConnConfig)`, либо `stdlib.OpenDBFromPool(pool)` поверх существующего пула [3].

**Ловушка:** `stdlib.OpenDB` создаёт **свой** `database/sql`-пул, который внутри создаёт pgx-соединения. Если рядом уже есть `pgxpool`, вы получаете два пула и двойной бюджет соединений. Если нужен `database/sql`-интерфейс — берите `OpenDBFromPool` [3].

### 3. Конфигурация: DSN, ParseConfig, TLS

`pgx.Connect` и `pgxpool.New` принимают как URL (`postgres://user:pass@host:5432/db?sslmode=verify-full`), так и key=value строку; поддерживаемые параметры — те же, что у `pgconn.ParseConfig` и libpq [1].

```go
cfg, err := pgxpool.ParseConfig(os.Getenv("DATABASE_URL"))
if err != nil {
	return fmt.Errorf("parse dsn: %w", err)
}
// Дальше поля cfg можно менять напрямую (MaxConns и т.д.).
```

`ParseConfig` дополнительно понимает параметры pgx: `default_query_exec_mode` (`cache_statement`, `cache_describe`, `describe_exec`, `exec`, `simple_protocol`; по умолчанию `cache_statement`), `statement_cache_capacity` (512) и `description_cache_capacity` (512) [1].

TLS задаётся в DSN через libpq-параметры. `sslmode=verify-ca` проверяет цепочку до корневого сертификата, `verify-full` дополнительно сверяет имя хоста с SAN/CN сертификата; `verify-full` рекомендуется для security-sensitive окружений [4]. Для продакшена минимум — `require`, норма — `verify-full` с `sslrootcert`.

### 4. Режимы выполнения запросов и PgBouncer

`ConnConfig.DefaultQueryExecMode` управляет тем, как pgx готовит и выполняет запросы; по умолчанию — расширенный протокол с автоматической подготовкой и кешированием [1].

| Режим | Что делает | Round-trips |
|---|---|---|
| `QueryExecModeCacheStatement` (default) | готовит и кеширует statement | 1 после кеширования |
| `QueryExecModeCacheDescribe` | кеширует описание (типы аргументов/результата) | 1 после кеширования |
| `QueryExecModeDescribeExec` | описывает на каждом выполнении, без named statements | 2 |
| `QueryExecModeExec` | типы выводятся из Go-типов, текстовый формат | 1 |
| `QueryExecModeSimpleProtocol` | simple protocol, клиентская интерполяция | 1 |

Документация pgx прямо описывает совместимость с PgBouncer: `QueryExecModeCacheStatement` можно использовать, если PgBouncer настроен (`max_prepared_statements`); для старых версий или при выключенной поддержке — `QueryExecModeExec`; `QueryExecModeCacheDescribe` и `SimpleProtocol` тоже совместимы. `QueryExecModeDescribeExec` **нельзя** использовать с transaction pooling, потому что PgBouncer может выдать другое серверное соединение между describe и execute. SQL-уровневые `PREPARE` не поддерживаются в transaction-режиме [1].

Со стороны PgBouncer: `max_prepared_statements` по умолчанию 200; при `0` поддержка протокольных prepared statements в transaction/statement режимах отключается [5]. В таблице совместимости «Protocol-level prepared plans» для transaction pooling — «Yes» со сноской про ненулевой `max_prepared_statements`, а `PREPARE`/`DEALLOCATE` — «Never» [6].

Практическое правило: **либо** PgBouncer в transaction-режиме с `max_prepared_statements > 0` и дефолтным режимом pgx, **либо** `default_query_exec_mode=exec`. Смешивать «старый PgBouncer + cache_statement» нельзя — получите ошибку вида `prepared statement ... does not exist` (точная формулировка зависит от версии).

### 5. pgxpool: параметры и бюджет

| Поле | Смысл | Дефолт |
|---|---|---|
| `MaxConns` | максимум соединений | max(4, `NumCPU()`) |
| `MinConns` | минимум (может временно просесть) | 0 |
| `MaxConnLifetime` | жизнь соединения | 1 час |
| `MaxConnLifetimeJitter` | разброс, чтобы не пересоздавались синхронно | 0 |
| `MaxConnIdleTime` | простой до закрытия health check'ом | 30 минут |
| `HealthCheckPeriod` | период проверки idle-соединений | 1 минута |

Источник значений — документация `pgxpool.Config` [7]. Там же: каждая фоновая попытка добрать `MinConns` имеет таймаут 60 секунд, включая хуки [7].

Бюджет: `instances × MaxConns + миграции + админ < max_connections`. При `max_connections=100` и 10 подах `MaxConns` должен быть ≤ 8–9. Ошибка «новичок ставит 100» приводит к тому, что база тратит время на переключение процессов, а не на запросы.

`Stat()` даёт снимок: `AcquireCount`, `AcquireDuration`, `AcquiredConns`, `CanceledAcquireCount`, `EmptyAcquireCount`, `EmptyAcquireWaitTime` (v5.7.3+), `IdleConns`, `MaxConns`, `ConstructingConns` [7]. Метрики, которые стоит выводить: `AcquiredConns/MaxConns` (утилизация), `EmptyAcquireCount` (пул мал), `CanceledAcquireCount` (контексты истекают в очереди).

### 6. Сканирование строк

`pgx.Rows` — итератор; `CollectRows` собирает всё в срез, `RowToStructByName` маппит по именам полей структуры (регистронезависимо, переопределяется `db`-тегом), `RowToStructByPos` — по позиции, `RowToStructByNameLax` допускает отсутствие части полей [1].

```go
type User struct {
	ID        int64      `db:"id"`
	Email     string     `db:"email"`
	DeletedAt *time.Time `db:"deleted_at"`
}

func GetUser(ctx context.Context, pool *pgxpool.Pool, id int64) (User, error) {
	rows, err := pool.Query(ctx, `SELECT id, email, deleted_at FROM users WHERE id = $1`, id)
	if err != nil {
		return User{}, err
	}
	defer rows.Close()

	u, err := pgx.CollectExactlyOneRow(rows, pgx.RowToStructByName[User])
	if err != nil {
		return User{}, err
	}
	return u, rows.Err()
}
```

Правила:

- Всегда `defer rows.Close()` — иначе соединение не вернётся в пул, пока не закончится результат.
- Всегда проверять `rows.Err()` после цикла: ошибка сети/отмены приходит именно туда, а не в `Scan`.
- `QueryRow(...).Scan()` возвращает `pgx.ErrNoRows` — это нормальный «не найдено», а не сбой.

### 7. pgtype и NULL

Для nullable-колонок pgx предлагает `pgtype.*` с полем `Valid bool`: например, `pgtype.Text{String: "x", Valid: true}` [8]. Альтернативы: указатель (`*string`) для простых случаев и `sql.Null*` при работе через `database/sql`.

```go
var bio pgtype.Text
err := pool.QueryRow(ctx, `SELECT bio FROM users WHERE id=$1`, id).Scan(&bio)
if err != nil { return err }
if !bio.Valid {
	// NULL в базе
}
```

Для `uuid` — `pgtype.UUID` (16 байт) или сторонний `google/uuid` с адаптером; для `numeric` — `pgtype.Numeric` (не `float64`, иначе потеря точности на деньгах); для времени — `time.Time`/`pgtype.Timestamptz`. `pgtype.Text` реализует `database/sql.Scanner`, `TextValuer` и JSON-маршалинг [8].

Правило: **деньги — `numeric` + `pgtype.Numeric` (или `int64` в копейках)**, никогда `float64`.

### 8. Batch, CopyFrom, LISTEN/NOTIFY

`SendBatch` отправляет пачку запросов одним round-trip [1]:

```go
b := &pgx.Batch{}
b.Queue(`INSERT INTO audit (actor_id, action) VALUES ($1, $2)`, actorID, "login")
b.Queue(`UPDATE users SET last_seen_at = now() WHERE id = $1`, actorID)

br := pool.SendBatch(ctx, b)
defer br.Close()

for i := 0; i < b.Len(); i++ {
	if _, err := br.Exec(); err != nil {
		return fmt.Errorf("batch item %d: %w", i, err)
	}
}
```

`CopyFrom` — для массовой загрузки; быстрее серии `INSERT` уже с 5 строк [1]. Источник данных — `pgx.CopyFromSlice` или собственная реализация `CopyFromSource` [1].

```go
_, err := pool.CopyFrom(ctx,
	pgx.Identifier{"events"},
	[]string{"id", "kind", "payload"},
	pgx.CopyFromSlice(len(events), func(i int) ([]any, error) {
		return []any{events[i].ID, events[i].Kind, events[i].Payload}, nil
	}),
)
```

`LISTEN/NOTIFY`. Правило: `LISTEN` и `WaitForNotification` держите на **выделенном** соединении (`pgx.Conn`), а не на пуле — иначе не контролируете, на каком именно соединении живёт подписка. `NOTIFY` можно отправлять через пул. Сам механизм: `WaitForNotification` блокируется до уведомления или отмены контекста [1].

```go
conn, err := pgx.Connect(ctx, dsn)
if err != nil { return err }
defer conn.Close(ctx)

if _, err := conn.Exec(ctx, "listen order_events"); err != nil { return err }

n, err := conn.WaitForNotification(ctx) // блокируется до уведомления или отмены ctx
if err != nil { return err }
log.Printf("channel=%s payload=%s", n.Channel, n.Payload)
```

### 9. sqlc

sqlc генерирует типизированный Go-код из SQL: вы пишете схему и запросы, он — структуры и методы. Конфигурация — `sqlc.yaml` версии 2 [9]:

```yaml
version: "2"
sql:
  - engine: "postgresql"
    schema: "internal/db/schema.sql"
    queries: "internal/db/queries"
    gen:
      go:
        package: "db"
        out: "internal/db"
        sql_package: "pgx/v5"
        emit_json_tags: true
        emit_interface: true
        emit_empty_slices: true
```

`sql_package` — `pgx/v4`, `pgx/v5` или `database/sql` (по умолчанию); `sql_driver` обязателен, если используется `:copyfrom` [9]. Поддержка pgx/v5 появилась в sqlc v1.18.0 [2].

Аннотации в `queries/*.sql` [10]:

```sql
-- name: GetUser :one
SELECT id, email, created_at FROM users WHERE id = $1;

-- name: ListActiveUsers :many
SELECT id, email FROM users WHERE deleted_at IS NULL ORDER BY id LIMIT $1 OFFSET $2;

-- name: CreateUser :one
INSERT INTO users (email) VALUES ($1) RETURNING id, email, created_at;

-- name: SoftDeleteUser :exec
UPDATE users SET deleted_at = now() WHERE id = $1;
```

| Аннотация | Что генерируется |
|---|---|
| `:exec` | метод, возвращающий только `error` |
| `:execresult` / `:execrows` | `sql.Result` / число затронутых строк |
| `:one` | одна структура (`QueryRowContext`) |
| `:many` | срез структур (`QueryContext`) |
| `:copyfrom` | `CopyFrom` (только pgx/driver-specific) [10] |

**Nullable-маппинг:** для nullable-колонок sqlc при `sql_package: pgx/v5` генерирует `pgtype.*` (например, `pgtype.Text` для nullable `TEXT`), для `database/sql` — `sql.Null*` [27]. Это поведение переопределяется через `overrides` в `sqlc.yaml` (указатели, доменные типы) [28].

**Ограничения.** sqlc не строит динамический SQL: количество и форма предикатов фиксированы. Для «фильтров по желанию» используют `sqlc.narg` (всегда nullable-параметр) и SQL, который умеет игнорировать NULL [11]:

```sql
-- name: SearchUsers :many
SELECT id, email FROM users
WHERE (sqlc.narg('email')::text IS NULL OR email = sqlc.narg('email')::text)
  AND (sqlc.narg('active')::bool IS NULL OR is_active = sqlc.narg('active')::bool);
```

Ещё: `sqlc.slice` генерирует динамический `IN`, но **несовместим с prepared statements**, потому что плейсхолдер подставляется на этапе выполнения [11]. Для сложных аналитических запросов с ветвлением sqlc часто проигрывает — тогда пишут ручной SQL.

**Workflow:** `sqlc generate` (или `go:generate sqlc generate`) в CI, плюс `sqlc vet` и `sqlc verify`; схема — те же файлы, что применяют миграции [9]. Проверка «сгенерированный код не разошёлся с SQL» делается перегенерацией в CI и `git diff --exit-code`.

### 10. Query builders: squirrel и bob

**squirrel** — fluent-билдер: `sq.Select("*").From("users").Where(sq.Eq{"deleted_at": nil})`. Для PostgreSQL нужен `PlaceholderFormat(sq.Dollar)`, иначе останутся `?` и запрос упадёт [12]. README прямо помечает проект как «complete»: баг-фиксы принимаются, развитие — нет [12].

**bob** — «Go SQL Access Toolkit»: билдер + исполнитель + генерация моделей/фабрик/запросов из схемы, с упором на «correctness, convenience (not magic), cooperation» [13]. Позволяет поэтапное внедрение — от сырых строк до полностью типизированных запросов [13].

Когда что:

- Статичные запросы, известные на этапе компиляции → **sqlc** (лучший баланс типобезопасности и простоты).
- Динамические фильтры/сортировки, сборка условий в рантайме → **squirrel** (просто) или **bob** (типобезопаснее).
- Сложная аналитика, `EXPLAIN`-тюнинг → **сырой SQL** в константе. Билдеры добавляют слой, из-за которого план запроса труднее предсказать.

### 11. Миграции: goose, golang-migrate, atlas

**goose** — CLI и библиотека; SQL-миграции с аннотациями `-- +goose up` / `-- +goose down`, Go-миграции как функции, поддержка embedded-миграций [14][15]. Важно: аннотации не должны иметь ведущих пробелов, а сложные statement'ы (PL/pgSQL) оборачивают в `-- +goose statementbegin` / `-- +goose statementend` [15].

```bash
goose postgres "$DATABASE_URL" status
goose postgres "$DATABASE_URL" up
goose postgres "$DATABASE_URL" create add_users_index sql
```

В коде:

```go
//go:embed migrations/*.sql
var migrationsFS embed.FS

goose.SetBaseFS(migrationsFS)
if err := goose.SetDialect("postgres"); err != nil { return err }
if err := goose.Up(db, "migrations"); err != nil { return err }
```

`SetBaseFS(fs.FS)` и `Up(db *sql.DB, dir string, ...)` — публичный API [14].

**golang-migrate** — CLI + библиотека, драйверы БД и источников; для embed есть `source/iofs.New(fsys, path)`, а `migrate.New(sourceURL, databaseURL)` создаёт экземпляр с методом `Up()` [16][17].

```bash
migrate -path ./migrations -database "$DATABASE_URL" up
```

```go
src, err := iofs.New(migrationsFS, "migrations")
if err != nil { return err }
m, err := migrate.NewWithSourceInstance("iofs", src, dsn)
if err != nil { return err }
if err := m.Up(); err != nil && !errors.Is(err, migrate.ErrNoChange) { return err }
```

**atlas** — два стиля. Versioned: `atlas migrate diff <name> --to file://schema.sql --dev-url "docker://postgres/17/dev?search_path=public"`, затем `atlas migrate apply`; Atlas создаёт файлы миграций и `atlas.sum` [18]. Declarative: `atlas schema apply` — вы даёте желаемое состояние (HCL/SQL/ORM), Atlas сравнивает с текущим, планирует и применяет изменения [19].

| Инструмент | Плюсы | Минусы |
|---|---|---|
| goose | простой, embed, Go-миграции | нет автоматического diff |
| golang-migrate | зрелый, много драйверов и источников | нет diff/линта, меньше автоматизации |
| atlas | diff, линт, планирование, CI | сложнее, dev-database, часть возможностей в Pro [19] |

Правила для всех: **forward-only в проде** (down-миграции — только для локальной разработки), миграции в CI на чистой базе, никаких «ручных правок» на прод-базе, `CONCURRENTLY` для индексов на больших таблицах вне транзакционного блока.

### 12. Ошибки: pgconn.PgError и SQLSTATE

`*pgconn.PgError` содержит поля `Severity`, `SeverityUnlocalized`, `Code`, `Message`, `Detail`, `Hint`, `Position`, `InternalPosition`, `InternalQuery`, `Where`, `SchemaName`, `TableName`, `ColumnName`, `DataTypeName`, `ConstraintName`, `File`, `Line`, `Routine`; метод `SQLState()` возвращает код [20].

```go
var pgErr *pgconn.PgError
if errors.As(err, &pgErr) {
	switch pgErr.Code {
	case "23505": // unique_violation
		return ErrEmailAlreadyExists
	case "23503": // foreign_key_violation
		return ErrUserNotFound
	case "23514": // check_violation
		return ErrInvalidBalance
	case "40001", "40P01": // serialization_failure, deadlock_detected
		return ErrRetryable
	case "57014": // query_canceled: context, statement_timeout или ручная отмена
		if ctxErr := ctx.Err(); ctxErr != nil {
			return ctxErr
		}
		return ErrQueryCanceled
	}
}
```

Проверенные коды [21]:

| Код | Имя | Класс |
|---|---|---|
| `23505` | `unique_violation` | 23 — Integrity Constraint Violation |
| `23503` | `foreign_key_violation` | 23 |
| `23514` | `check_violation` | 23 |
| `40001` | `serialization_failure` | 40 — Transaction Rollback |
| `40P01` | `deadlock_detected` | 40 |
| `57014` | `query_canceled` | 57 — Operator Intervention |
| `42P01` | `undefined_table` | 42 — Syntax Error or Access Rule Violation |

Правила:

- Сравнивать **код**, а не текст сообщения: тексты локализуются и меняются между версиями.
- `ConstraintName` позволяет различать два разных `23505` на одной таблице — используйте это, если уникальных индексов несколько.
- **Retryable:** `40001` и `40P01`. Для Serializable документация прямо требует: «Applications using this level must be prepared to retry transactions due to serialization failures» [22]. Повтор `40P01` — стандартная практика; конкретная политика (сколько раз, с каким backoff) — на стороне приложения.
- `57014` — отмена запроса; при истечении `context` это ожидаемый путь, а не баг.
- Доменные ошибки: маппинг делайте **на границе репозитория**, чтобы `pgconn` не протекал в бизнес-логику.

### 13. context.Context

- Контекст передаётся **везде**: `Query`, `QueryRow`, `Exec`, `Begin`, `Acquire`, `Ping`.
- `context.Background()` в слое репозитория — почти всегда ошибка: вы теряете дедлайн HTTP-запроса и отмену при уходе клиента.
- Таймаут ставьте на конкретную операцию, а не на всё приложение: `context.WithTimeout(ctx, 2*time.Second)` вокруг запроса.
- `SET LOCAL statement_timeout` (или `statement_timeout` на роль) — серверная страховка: даже если клиент «забыл» отменить, база сама прервёт запрос [23].

Схема: `HTTP handler` → `service` → `repository`, контекст один и тот же, дедлайны только сужаются.

Отмена на клиенте приводит к отмене запроса на сервере; сервер, как правило, сообщает об этом SQLSTATE `57014` (`query_canceled`) [21]. Конкретный путь pgx при отмене контекста (успел ли прийти `PgError` или вернулся `context.Canceled`) зависит от фазы выполнения — **не проверено экспериментально**, поэтому в коде проверяйте и `errors.Is(err, context.Canceled)`, и `PgError` с кодом `57014`.

### 14. Наблюдаемость

pgx поддерживает трассировку через `ConnConfig.Tracer`; для объединения нескольких трассировщиков есть `multitracer` [1]. Интерфейсы: `QueryTracer` (`TraceQueryStart`/`TraceQueryEnd`), `ConnectTracer`, `PrepareTracer`, `BatchTracer`, `CopyFromTracer` [1].

```go
type otelTracer struct{ tracer trace.Tracer }

func (t *otelTracer) TraceQueryStart(ctx context.Context, _ *pgx.Conn, data pgx.TraceQueryStartData) context.Context {
	ctx, span := t.tracer.Start(ctx, "pgx.query")
	span.SetAttributes(attribute.String("db.statement", data.SQL))
	return ctx
}

func (t *otelTracer) TraceQueryEnd(ctx context.Context, _ *pgx.Conn, data pgx.TraceQueryEndData) {
	span := trace.SpanFromContext(ctx)
	if data.Err != nil {
		span.RecordError(data.Err)
	}
	span.End()
}

cfg.ConnConfig.Tracer = &otelTracer{tracer: tp.Tracer("pgx")}
```

`TraceQueryStart` получает `TraceQueryStartData` (SQL, args) и возвращает контекст, который будет передан в `TraceQueryEnd` [1].

Метрики: `pool.Stat()` — утилизация, ожидание, отмены [7]. Логи: `tracelog` из pgx для структурного логирования запросов (в продакшене — с уровнем и семплированием, не `debug` на все запросы).

### 15. Тестирование

**testcontainers-go** поднимает реальный Postgres в Docker: `postgres.Run(ctx, "postgres:17-alpine", postgres.WithDatabase("test"), ...)`, затем `ConnectionString(ctx)` [24]. Модуль также умеет `WithInitScripts` для начального SQL [24].

```go
func setupDB(t *testing.T) *pgxpool.Pool {
	t.Helper()
	ctx := context.Background()

	ctr, err := postgres.Run(ctx, "postgres:17-alpine",
		postgres.WithDatabase("app_test"),
		postgres.WithUsername("app"),
		postgres.WithPassword("secret"),
		postgres.BasicWaitStrategies(),
	)
	if err != nil { t.Fatal(err) }
	t.Cleanup(func() { _ = ctr.Terminate(ctx) })

	dsn, err := ctr.ConnectionString(ctx, "sslmode=disable")
	if err != nil { t.Fatal(err) }

	pool, err := pgxpool.New(ctx, dsn)
	if err != nil { t.Fatal(err) }
	t.Cleanup(pool.Close)
	return pool
}
```

Стратегии:

- **Реальная БД** — обязательна для SQL: типы, ограничения, `RETURNING`, `ON CONFLICT`, план запроса. Моки этого не проверяют.
- **Транзакция-на-тест:** `tx, _ := pool.Begin(ctx)`, работаем через `tx`, в конце `Rollback` — база остаётся чистой без `TRUNCATE`.
- **Миграции в тестах:** применяйте те же миграции, что в проде (goose/atlas), иначе тесты проверяют другую схему.
- **pgxmock** — мок-драйвер для проверки взаимодействия; он не валидирует SQL и типы, поэтому подходит для unit-тестов слоя, но не заменяет интеграционные [25].

## Примеры SQL

```sql
-- Схема под примеры.
CREATE TABLE users (
    id         bigserial PRIMARY KEY,
    email      text NOT NULL,
    bio        text,
    is_active  boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    deleted_at timestamptz
);

CREATE UNIQUE INDEX users_email_uniq ON users (lower(email)) WHERE deleted_at IS NULL;

-- UPSERT: типовой сценарий, который легко проверить в тесте.
INSERT INTO users (email, bio) VALUES ($1, $2)
ON CONFLICT (lower(email)) WHERE deleted_at IS NULL
DO UPDATE SET bio = EXCLUDED.bio
RETURNING id;
```

```sql
-- Диагностика из кода/psql: что реально выполнилось.
EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
SELECT id, email FROM users WHERE lower(email) = $1;
```

## Пример на Go (pgx/v5)

```go
package store

import (
	"context"
	"errors"
	"fmt"
	"time"

	"github.com/jackc/pgx/v5/pgconn"
	"github.com/jackc/pgx/v5/pgxpool"
)

var (
	ErrNotFound      = errors.New("not found")
	ErrEmailConflict = errors.New("email already exists")
	ErrRetryable     = errors.New("retryable transaction error")
	ErrQueryCanceled = errors.New("query canceled")
)

type Store struct{ pool *pgxpool.Pool }

func New(ctx context.Context, dsn string, maxConns int32) (*Store, error) {
	cfg, err := pgxpool.ParseConfig(dsn)
	if err != nil {
		return nil, fmt.Errorf("parse dsn: %w", err)
	}
	cfg.MaxConns = maxConns
	cfg.MinConns = 1
	cfg.MaxConnLifetime = 30 * time.Minute
	cfg.MaxConnLifetimeJitter = 3 * time.Minute
	cfg.MaxConnIdleTime = 5 * time.Minute
	cfg.HealthCheckPeriod = time.Minute

	pool, err := pgxpool.NewWithConfig(ctx, cfg)
	if err != nil {
		return nil, fmt.Errorf("new pool: %w", err)
	}
	if err := pool.Ping(ctx); err != nil {
		pool.Close()
		return nil, fmt.Errorf("ping: %w", err)
	}
	return &Store{pool: pool}, nil
}

func (s *Store) Close() { s.pool.Close() }

func (s *Store) CreateUser(ctx context.Context, email, bio string) (int64, error) {
	ctx, cancel := context.WithTimeout(ctx, 3*time.Second)
	defer cancel()

	const q = `INSERT INTO users (email, bio) VALUES ($1, $2) RETURNING id`

	var id int64
	err := s.pool.QueryRow(ctx, q, email, bio).Scan(&id)
	if err != nil {
		var pgErr *pgconn.PgError
		if errors.As(err, &pgErr) {
			switch pgErr.Code {
			case "23505":
				return 0, ErrEmailConflict
			case "40001", "40P01":
				return 0, ErrRetryable
			}
		}
		return 0, fmt.Errorf("insert user: %w", err)
	}
	return id, nil
}
```

## Подводные камни

1. **Конкатенация SQL.** `"WHERE id = " + r.URL.Query().Get("id")` — SQL-инъекция. Только параметры `$1..$n`; динамические идентификаторы — через allow-list, а не через `fmt.Sprintf`.
2. **Игнорирование `rows.Err()` и `Close()`.** Ошибка сети приходит в `Err()`, а незакрытые rows держат соединение пула.
3. **Нет `Ping` на старте.** Приложение поднимается «успешно» и падает на первом запросе; health-check должен проверять БД.
4. **Неверный размер пула.** `MaxConns=100` × 20 подов = 2000 соединений при `max_connections=100`; получите `too many clients already`.
5. **Использование rows после `Close`.** `rows` — поток; после закрытия данные недоступны, а `Scan` вернёт ошибку.
6. **Двойной пул.** `stdlib.OpenDB` рядом с `pgxpool` — два независимых пула [3].
7. **Prepared statements + PgBouncer.** `cache_statement` против transaction pooling без `max_prepared_statements` — ошибки «prepared statement does not exist» [1][5].
8. **Огромные `IN`-списки.** `IN ($1,...,$10000)` упирается в лимит числа параметров протокола и в качество плана; для больших наборов — `= ANY($1::bigint[])` или временная таблица + join.
9. **Отсутствие контекста.** Запрос без дедлайна висит вечно, держит соединение и транзакцию, мешает vacuum.
10. **`SELECT *` + `RowToStructByName`.** Добавили колонку в таблицу — структура перестала матчиться; перечисляйте колонки явно.

## Практика (4–6 заданий)

1. **Драйвер и пул.** Поднимите Postgres в Docker, подключитесь через `pgxpool`, выведите `pool.Stat()` под нагрузкой 100 goroutine по 50 мс. Объясните, почему `EmptyAcquireWaitTime` растёт.
2. **PgBouncer.** Поставьте PgBouncer в transaction-режиме перед базой. Воспроизведите ошибку с `cache_statement` при `max_prepared_statements=0`, затем почините двумя способами (включить параметр / перейти на `exec`).
3. **sqlc.** Опишите схему `users`/`orders`, сгенерируйте код с `sql_package: pgx/v5`, добавьте `:one`, `:many`, `:exec`, `:copyfrom`. Проверьте, какие типы получились для nullable-колонок, и настройте `overrides`.
4. **Ошибки.** Напишите таблицу-тест: вставка дубликата (`23505`), нарушение FK (`23503`), `CHECK` (`23514`), отмена контекста (`57014`/`context.Canceled`). Убедитесь, что маппинг в доменные ошибки происходит в одном месте.
5. **Миграции.** Сделайте миграцию с индексом `CREATE INDEX CONCURRENTLY` для goose и для atlas. Объясните, почему для `CONCURRENTLY` нужен особый режим (вне транзакции).
6. **Тесты.** Настройте testcontainers-go по гайду модуля [26], примените миграции, напишите тест с транзакцией-на-тест и проверкой rollback. Сравните с тестом на pgxmock: что именно вы потеряли.

## Чек-лист самопроверки

- [ ] Объясняю, почему pgx, а не `lib/pq`, и что даёт бинарный протокол.
- [ ] Знаю разницу `pgx.Conn` / `pgxpool.Pool` / `stdlib` и ловушку двойного пула.
- [ ] Настраиваю пул осознанно и считаю бюджет соединений для N инстансов.
- [ ] Перечисляю 5 режимов `QueryExecMode` и знаю, какие совместимы с PgBouncer.
- [ ] Понимаю роль `max_prepared_statements` в transaction-режиме.
- [ ] Сканирую строки через `CollectRows`/`RowToStructByName` и не забываю `rows.Err()`.
- [ ] Отличаю `pgtype.Text` от `*string` и не храню деньги в `float64`.
- [ ] Знаю, когда `CopyFrom` и `SendBatch` дают выигрыш.
- [ ] Пишу `sqlc.yaml`, аннотации и понимаю, где sqlc бессилен.
- [ ] Выбираю между sqlc, squirrel/bob и сырым SQL осознанно.
- [ ] Делаю forward-only миграции с embed и прогоняю их в CI.
- [ ] Разбираю `*pgconn.PgError` по коду и `ConstraintName`, мапплю в доменные ошибки.
- [ ] Классифицирую `40001`/`40P01` как retryable.
- [ ] Пробрасываю контекст из HTTP до запроса и ставлю таймауты.
- [ ] Подключаю `QueryTracer` и метрики пула.
- [ ] Тестирую на реальной базе через testcontainers, а не только моками.

## Источники

1. pgx v5 — README и обзор (LISTEN/NOTIFY, COPY, database/sql адаптер). https://pkg.go.dev/github.com/jackc/pgx/v5
2. sqlc Documentation — Using Go and pgx. https://docs.sqlc.dev/en/latest/guides/using-go-and-pgx.html
3. pgx v5 — stdlib package documentation. https://pkg.go.dev/github.com/jackc/pgx/v5/stdlib
4. PostgreSQL 19 Documentation — SSL Support (sslmode). https://www.postgresql.org/docs/current/libpq-ssl.html
5. PgBouncer Documentation — Configuration (max_prepared_statements, pool modes). https://www.pgbouncer.org/config.html
6. PgBouncer Documentation — Features (SQL feature map). https://www.pgbouncer.org/features.html
7. pgx v5 — pgxpool package documentation (Config, Stat). https://pkg.go.dev/github.com/jackc/pgx/v5/pgxpool
8. pgx v5 — pgtype package documentation. https://pkg.go.dev/github.com/jackc/pgx/v5/pgtype
9. sqlc Documentation — Configuration (sqlc.yaml v2). https://docs.sqlc.dev/en/latest/reference/config.html
10. sqlc Documentation — Query annotations. https://docs.sqlc.dev/en/latest/reference/query-annotations.html
11. sqlc Documentation — Macros (sqlc.narg, sqlc.slice). https://docs.sqlc.dev/en/latest/reference/macros.html
12. Masterminds/squirrel — README (PlaceholderFormat, Dollar). https://github.com/Masterminds/squirrel
13. stephenafamo/bob — README. https://github.com/stephenafamo/bob
14. pressly/goose v3 — package documentation (SetBaseFS, Up). https://pkg.go.dev/github.com/pressly/goose/v3
15. pressly/goose — documentation: annotations. https://pressly.github.io/goose/documentation/annotations/
16. golang-migrate/migrate v4 — package documentation. https://pkg.go.dev/github.com/golang-migrate/migrate/v4
17. golang-migrate — source/iofs package. https://pkg.go.dev/github.com/golang-migrate/migrate/v4/source/iofs
18. Atlas Documentation — Versioned Migrations (migrate diff). https://atlasgo.io/versioned/intro
19. Atlas Documentation — Declarative schema apply. https://atlasgo.io/declarative/apply
20. pgx v5 — pgconn package documentation (PgError). https://pkg.go.dev/github.com/jackc/pgx/v5/pgconn
21. PostgreSQL 19 Documentation — Appendix A. PostgreSQL Error Codes. https://www.postgresql.org/docs/current/errcodes-appendix.html
22. PostgreSQL 19 Documentation — Transaction Isolation (retry on serialization failure). https://www.postgresql.org/docs/current/transaction-iso.html
23. PostgreSQL 19 Documentation — Client Connection Defaults (statement_timeout). https://www.postgresql.org/docs/current/runtime-config-client.html
24. Testcontainers for Go — Postgres module, package reference (Run, ConnectionString, WithInitScripts). https://pkg.go.dev/github.com/testcontainers/testcontainers-go/modules/postgres
25. pashagolub/pgxmock — README. https://github.com/pashagolub/pgxmock
26. Testcontainers for Go — Postgres module, guide. https://golang.testcontainers.org/modules/postgres/
27. sqlc Documentation — Datatypes (nullable mapping, pgtype). https://docs.sqlc.dev/en/latest/reference/datatypes.html
28. sqlc Documentation — Overriding types. https://docs.sqlc.dev/en/latest/howto/overrides.html
