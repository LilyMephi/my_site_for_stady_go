# PostgreSQL: шпаргалка для Go-разработчика

**Дата:** 09.12.2026
**Версия:** PostgreSQL 19.0; команды совместимы с 16+.
**Как пользоваться:** это не замена конспекту. Если команда непонятна — откройте соответствующий
файл блока и раздел «Теория».

## 1. Подключение и `psql`

```bash
# строка подключения для локального compose.yaml
psql "postgres://course:course@localhost:5432/course?sslmode=disable"

# файл ~/.pgpass: chmod 600, формат host:port:db:user:password
```

| Команда | Что делает |
|---|---|
| `\l` | список баз |
| `\c dbname` | подключиться к базе |
| `\dt` | таблицы |
| `\d table` | колонки, типы, индексы, ограничения |
| `\d+ table` | то же + размеры и storage |
| `\di` | индексы |
| `\dn` | схемы |
| `\df` | функции |
| `\x` | вертикальный вывод (удобно для широких строк) |
| `\timing` | время выполнения запросов |
| `\e` | открыть редактор для запроса |
| `\i file.sql` | выполнить файл |
| `\copy ...` | клиентский COPY (файл доступен клиенту, не серверу) |
| `\watch 2` | повторять последний запрос каждые 2 секунды |
| `\?` | все meta-команды |
| `\q` | выход |

```sql
-- CSV на клиенте
\copy users (email, display_name) FROM 'users.csv' WITH (FORMAT csv, HEADER true);
```

## 2. Типы: PostgreSQL → Go

| PostgreSQL | Go (pgx/v5) | Правило |
|---|---|---|
| `smallint` / `integer` / `bigint` | `int16` / `int32` / `int64` | В API и ID — `int64` |
| `numeric(20,2)` | `pgtype.Numeric`, `string` | **Никогда `float64` для денег** |
| `uuid` | `pgtype.UUID`, `[16]byte`, `string` | `google/uuid` — через адаптер `pgx-google-uuid` |
| `timestamptz` | `time.Time` | Всегда с поясом; хранится как UTC |
| `date` | `time.Time` | Время — полночь, пояс зависит от сессии |
| `jsonb` | `[]byte`, `json.RawMessage`, структура с `json`-тегами | Схему валидируйте в приложении или `CHECK` |
| `text[]` / `int[]` | `[]string` / `[]int32`, `[]int64` | Для GIN и `ANY($1)` |
| `bytea` | `[]byte` | Бинарные данные |
| `boolean` | `bool` | — |
| `NULL` | `pgtype.Text`, `pgtype.Int8`, `*T` | Не путайте `NULL` и zero value |

```sql
-- UUID: встроенные функции, расширение не нужно
SELECT gen_random_uuid();          -- v4, совместимо со старыми версиями
SELECT uuidv4();                   -- v4, PG 18+
SELECT uuidv7();                   -- v7, time-ordered, PG 18+
```

> `uuidv7()` даёт локальность вставок в B-tree лучше, чем v4. Если генерируете ID в приложении,
> используйте UUIDv7 или ULID.

## 3. Запросы, которые нужны каждый день

```sql
-- Пагинация: OFFSET дорогой на больших таблицах
SELECT id, created_at, amount
FROM transfers
ORDER BY created_at DESC, id DESC
LIMIT 50 OFFSET 10000;             -- читает и выбрасывает 10000 строк

-- Keyset (cursor) пагинация: O(limit), нужен индекс (created_at, id)
SELECT id, created_at, amount
FROM transfers
WHERE (created_at, id) < ($1, $2)  -- курсор предыдущей страницы
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

```sql
-- RETURNING: получить сгенерированные значения без второго SELECT
INSERT INTO users (email, display_name)
VALUES ($1, $2)
RETURNING id, created_at;

UPDATE accounts
SET balance = balance - $1, version = version + 1
WHERE id = $2 AND version = $3
RETURNING balance, version;        -- 0 строк = конфликт версий
```

```sql
-- Upsert: атомарно вставить или обновить
INSERT INTO idempotency_keys (key, user_id, request_hash, status)
VALUES ($1, $2, $3, 'in_progress')
ON CONFLICT (key) DO NOTHING
RETURNING key;                     -- строка есть = ключ захвачен нами

-- Захват истёкшего/неудачного ключа
INSERT INTO idempotency_keys (key, user_id, request_hash, status)
VALUES ($1, $2, $3, 'in_progress')
ON CONFLICT (key) DO UPDATE
SET status = 'in_progress',
    request_hash = EXCLUDED.request_hash,
    updated_at = now(),
    expires_at = now() + interval '24 hours'
WHERE idempotency_keys.status = 'failed'
   OR idempotency_keys.expires_at < now()
RETURNING key;
```

```sql
-- Очередь задач в PostgreSQL: несколько воркеров не берут одну строку
WITH next_job AS (
    SELECT id
    FROM jobs
    WHERE status = 'queued' AND run_at <= now()
    ORDER BY run_at, id
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
UPDATE jobs j
SET status = 'running', locked_at = now(), locked_by = $1, attempts = attempts + 1
FROM next_job
WHERE j.id = next_job.id
RETURNING j.*;
```

```sql
-- Оконная функция: running total по счёту
SELECT account_id,
       created_at,
       amount,
       SUM(amount) OVER (
           PARTITION BY account_id
           ORDER BY created_at, id
           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
       ) AS running_balance
FROM ledger_entries
WHERE account_id = $1
ORDER BY created_at, id;
```

## 4. Транзакции и блокировки

```sql
BEGIN;
SET LOCAL statement_timeout = '3s';       -- только до COMMIT/ROLLBACK
SET LOCAL lock_timeout = '1s';

SELECT id FROM accounts WHERE id = ANY($1) ORDER BY id FOR UPDATE;
-- ... проверки и UPDATE ...

SAVEPOINT before_audit;
-- ... рискованная часть ...
ROLLBACK TO SAVEPOINT before_audit;       -- откат части транзакции
COMMIT;
```

| Уровень | Снимок | Разрешает | Когда использовать |
|---|---|---|---|
| `READ COMMITTED` (default) | на каждый запрос | nonrepeatable read, phantom, serialization anomaly | Обычный CRUD |
| `REPEATABLE READ` | на транзакцию | serialization anomaly | Чтение согласованного среза, отчёты |
| `SERIALIZABLE` | SSI | ничего; при конфликте — `40001` | Деньги, инварианты, сложные проверки |

```sql
BEGIN ISOLATION LEVEL SERIALIZABLE;
-- при 40001 повторить ВСЮ транзакцию целиком
COMMIT;
```

| Приём | Синтаксис | Зачем |
|---|---|---|
| Пессимистичная блокировка | `SELECT ... FOR UPDATE` | Не дать изменить строку конкурентам |
| Слабее, не блокирует FK | `FOR NO KEY UPDATE` | Обновление неключевых полей |
| Читательская блокировка | `FOR SHARE` | Запретить изменение, разрешить чтение |
| Не ждать | `FOR UPDATE NOWAIT` | Сразу `55P03` вместо очереди |
| Очередь | `FOR UPDATE SKIP LOCKED` | Воркеры разбирают разные строки |
| Оптимистичная | `UPDATE ... WHERE version = $n` | Без блокировки; 0 строк = retry |
| Advisory | `pg_advisory_xact_lock(key)` | Блокировка логического ресурса |

> `SKIP LOCKED` — для очередей, **не** для денежных переводов: он может пропустить строку,
> которую прямо сейчас обрабатывает другой воркер.

## 5. Индексы: что выбрать

| Запрос | Индекс |
|---|---|
| `WHERE id = $1` | B-tree (PK уже есть) |
| `WHERE user_id = $1 ORDER BY created_at DESC` | составной `(user_id, created_at DESC, id DESC)` |
| `WHERE deleted_at IS NULL` | частичный `WHERE deleted_at IS NULL` |
| `WHERE lower(email) = $1` | expression `(lower(email))` |
| `WHERE payload @> '{"type":"paid"}'` | GIN `(payload jsonb_path_ops)` |
| `WHERE tags && ARRAY['go','db']` | GIN `(tags)` |
| `WHERE created_at >= $1` на огромной таблице | BRIN `(created_at)` |
| Только равенство | hash (редко; B-tree обычно лучше) |

```sql
CREATE INDEX CONCURRENTLY transfers_user_created_idx
    ON transfers (from_account_id, created_at DESC, id DESC);

CREATE INDEX CONCURRENTLY users_email_lower_idx
    ON users (lower(email));

CREATE INDEX CONCURRENTLY outbox_unpublished_idx
    ON outbox (created_at, id) WHERE published_at IS NULL;

CREATE INDEX CONCURRENTLY outbox_payload_gin_idx
    ON outbox USING gin (payload jsonb_path_ops);
```

Правила:

- Порядок колонок в составном индексе: сначала равенство, потом диапазон/сортировка.
- Индекс на FK-колонку нужен вручную: PostgreSQL не создаёт его автоматически.
- Частичный индекс меньше и быстрее, если условие всегда присутствует в запросе.
- `CREATE INDEX CONCURRENTLY` нельзя запускать внутри транзакции. В goose:
  `-- +goose NO TRANSACTION` в начале файла миграции.
- Лишние индексы замедляют `INSERT/UPDATE` и занимают место. Проверяйте `idx_scan`.

## 6. `EXPLAIN`: минимальный протокол

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT ...;

-- JSON для визуализации в explain.dalibo.com
EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
SELECT ...;
```

Что смотреть:

1. `Seq Scan` на большой таблице с сильным фильтром — кандидат на индекс.
2. `rows=` (оценка) против `actual rows=` — сильная ошибка значит устаревшую статистику (`ANALYZE`).
3. `Rows Removed by Filter` — индекс не покрывает условие.
4. `Buffers: shared read=` — данные не в кеше; `hit=` — из кеша.
5. `Nested Loop` с большим `loops` — возможен N+1 на уровне плана.
6. `Sort` с `external merge Disk` — не хватило `work_mem`.

```sql
ANALYZE transfers;                          -- обновить статистику
SET enable_seqscan = off;                   -- только для диагностики!
EXPLAIN (ANALYZE, BUFFERS) SELECT ...;
RESET enable_seqscan;
```

## 7. Коды ошибок, которые обрабатывают в Go

| SQLSTATE | Имя | Типичная реакция |
|---|---|---|
| `23505` | `unique_violation` | Вернуть 409 или прочитать существующую строку |
| `23503` | `foreign_key_violation` | 400/409: ссылка на несуществующую запись |
| `23514` | `check_violation` | 400: нарушен инвариант (например, отрицательный баланс) |
| `23502` | `not_null_violation` | 400: не передано обязательное поле |
| `40001` | `serialization_failure` | Повторить всю транзакцию с backoff |
| `40P01` | `deadlock_detected` | Повторить транзакцию; исправить порядок блокировок |
| `55P03` | `lock_not_available` | 409/503: занято, попробовать позже |
| `57014` | `query_canceled` | Таймаут/отмена клиента; проверить `context` |
| `25P02` | `in_failed_sql_transaction` | Нельзя продолжать без `ROLLBACK` |
| `42P01` | `undefined_table` | Ошибка миграции/схемы |
| `42703` | `undefined_column` | Ошибка схемы или SQL |
| `53300` | `too_many_connections` | Пул/PgBouncer переполнены |
| `08006` | `connection_failure` | Сеть/сервер; reconnect |

```go
var pgErr *pgconn.PgError
if errors.As(err, &pgErr) {
    switch pgErr.Code {
    case "23505":
        // pgErr.ConstraintName помогает отличить users_email_unique от transfers_idempotency_key_unique
    case "40001", "40P01":
        // retryable
    }
}
```

## 8. Диагностика

```sql
-- Активные запросы и их возраст
SELECT pid,
       now() - xact_start AS xact_age,
       state,
       wait_event_type,
       wait_event,
       left(query, 100) AS query
FROM pg_stat_activity
WHERE state <> 'idle'
ORDER BY xact_start;

-- Кто кого блокирует
SELECT pid, pg_blocking_pids(pid) AS blockers, state, query
FROM pg_stat_activity
WHERE cardinality(pg_blocking_pids(pid)) > 0;

-- Незавершённые блокировки
SELECT * FROM pg_locks WHERE NOT granted;

-- Мёртвые строки и autovacuum
SELECT relname, n_live_tup, n_dead_tup, last_autovacuum, last_vacuum
FROM pg_stat_user_tables
ORDER BY n_dead_tup DESC
LIMIT 10;

-- Неиспользуемые индексы
SELECT relname, indexrelname, idx_scan, pg_size_pretty(pg_relation_size(indexrelid)) AS size
FROM pg_stat_user_indexes
WHERE idx_scan = 0
ORDER BY pg_relation_size(indexrelid) DESC;

-- Размер таблицы вместе с индексами
SELECT pg_size_pretty(pg_total_relation_size('transfers'));

-- Cache hit ratio (нормально > 99% для OLTP)
SELECT round(sum(blks_hit) * 100.0 / nullif(sum(blks_hit + blks_read), 0), 2) AS hit_pct
FROM pg_stat_database;
```

## 9. Go: pgx/v5

```go
func NewPool(ctx context.Context, dsn string) (*pgxpool.Pool, error) {
    cfg, err := pgxpool.ParseConfig(dsn)
    if err != nil {
        return nil, fmt.Errorf("parse dsn: %w", err)
    }
    cfg.MaxConns = 10
    cfg.MinConns = 2
    cfg.MaxConnLifetime = time.Hour
    cfg.MaxConnIdleTime = 30 * time.Minute
    cfg.HealthCheckPeriod = time.Minute
    cfg.MaxConnLifetimeJitter = time.Minute

    pool, err := pgxpool.NewWithConfig(ctx, cfg)
    if err != nil {
        return nil, fmt.Errorf("new pool: %w", err)
    }
    if err := pool.Ping(ctx); err != nil {
        pool.Close()
        return nil, fmt.Errorf("ping: %w", err)
    }
    return pool, nil
}
```

```go
// Транзакция: Commit и Rollback обрабатываются BeginFunc.
err := pgx.BeginFunc(ctx, pool, func(tx pgx.Tx) error {
    if _, err := tx.Exec(ctx, `SET LOCAL statement_timeout = '3s'`); err != nil {
        return err
    }
    var balance pgtype.Numeric
    err := tx.QueryRow(ctx,
        `SELECT balance FROM accounts WHERE id = $1 FOR UPDATE`, fromID,
    ).Scan(&balance)
    if err != nil {
        return err
    }
    _, err = tx.Exec(ctx,
        `UPDATE accounts SET balance = balance - $1, version = version + 1 WHERE id = $2`,
        amount, fromID)
    return err
})
```

```go
// Ошибки: errors.As, а не сравнение строк
var pgErr *pgconn.PgError
if errors.As(err, &pgErr) && pgErr.Code == "23505" {
    return ErrDuplicate
}

// Чтение строк в структуры
rows, err := pool.Query(ctx, `SELECT id, email FROM users`)
if err != nil {
    return nil, err
}
defer rows.Close()
users, err := pgx.CollectRows(rows, pgx.RowToStructByName[User])
// после CollectRows проверьте rows.Err() через err
```

```go
// Массовая вставка
rows := [][]any{
    {transferID, accountID, "-100.00"},
    {transferID, otherID, "100.00"},
}
n, err := pool.CopyFrom(ctx,
    pgx.Identifier{"ledger_entries"},
    []string{"transfer_id", "account_id", "amount"},
    pgx.CopyFromRows(rows),
)
```

Правила:

- `context.Context` — первый аргумент каждого метода БД. Не `context.Background()` в репозитории.
- `rows.Close()` обязателен; `defer` сразу после успешного `Query`.
- Не держите соединение/транзакцию во время HTTP-вызова или `time.Sleep`.
- `database/sql` + pgx stdlib добавляет второй пул; не смешивайте без причины.
- Пул: `MaxConns × число инстансов < max_connections` с запасом на миграции и админов.

## 10. Инструменты

```bash
# goose
goose -dir ./migrations postgres "$DATABASE_URL" status
goose -dir ./migrations postgres "$DATABASE_URL" up
goose -dir ./migrations postgres "$DATABASE_URL" down
goose -dir ./migrations create add_users sql

# golang-migrate
migrate -path ./migrations -database "$DATABASE_URL" up
migrate -path ./migrations -database "$DATABASE_URL" down 1
migrate create -ext sql -dir ./migrations -seq add_users

# sqlc
sqlc init
sqlc generate
sqlc vet
sqlc compile

# atlas (проверьте синтаксис под вашу версию в docs)
atlas schema inspect -u "$DATABASE_URL"
atlas migrate apply --url "$DATABASE_URL" --dir "file://migrations"
```

`sqlc.yaml` (минимальный, version 2):

```yaml
version: "2"
sql:
  - engine: "postgresql"
    queries: "internal/db/queries"
    schema: "internal/db/migrations"
    gen:
      go:
        package: "db"
        out: "internal/db/gen"
        sql_package: "pgx/v5"
        emit_json_tags: true
        emit_pointers_for_null_types: true
```

## 11. PgBouncer: что ломается

| Режим | Когда отпускает соединение | Ограничения |
|---|---|---|
| `session` | после отключения клиента | Максимальная совместимость, меньше всего экономии |
| `transaction` | после `COMMIT/ROLLBACK` | Нельзя session state: `SET`, advisory locks, `LISTEN`, временные таблицы |
| `statement` | после каждого запроса | Нельзя многошаговые транзакции |

- `default_pool_size = 20` — это **server**-соединения на пару user/database, не клиентские.
- `max_client_conn` — клиентские соединения.
- Prepared statements в transaction mode: включите `max_prepared_statements` в PgBouncer
  (1.21+) **или** переключите pgx на `QueryExecModeExec` / simple protocol.
- `SET` внутри транзакции может «протечь» на другое соединение; используйте `SET LOCAL`.

## 12. Чек-лист перед коммитом SQL-кода

- [ ] Все параметры переданы через `$1, $2`, конкатенации нет.
- [ ] `context` доходит до `Query/Exec/QueryRow`.
- [ ] Есть `LIMIT` у запросов, которые могут вернуть много строк.
- [ ] Для списков — keyset-пагинация, не `OFFSET` на глубине.
- [ ] `INSERT/UPDATE` с `RETURNING`, если нужны сгенерированные значения.
- [ ] Проверено `rows affected` у `UPDATE/DELETE`.
- [ ] `defer rows.Close()` и проверка `rows.Err()`.
- [ ] Ошибки разбираются по SQLSTATE, а не по тексту.
- [ ] Транзакция не держится во время сетевых вызовов.
- [ ] Для миграции с `CONCURRENTLY` отключена транзакция.
- [ ] Новый индекс обоснован запросом и проверен `EXPLAIN`.
