# Research: PostgreSQL, MVCC и транзакции

**Дата:** 08.12.2026
**Проекты:** 01 (база), 04 (финтех)
**Статус:** draft
**Версия:** PostgreSQL 19 (19.11.2026); курс использует 16+ для стабильности.

## Вопросы

1. Как MVCC позволяет читателям не блокировать писателей?
2. Чем RC/RR/Serializable отличаются в PostgreSQL и какие аномалии остаются?
3. Какие lock-моды есть и когда использовать `FOR UPDATE`/`FOR SHARE`/`SKIP LOCKED`?
4. Какие индексы и как читать `EXPLAIN`?
5. Как делать keyset-пагинацию, миграции и пул соединений?

## Факты

### MVCC

- PostgreSQL использует multiversion concurrency control: читатели видят снимок и не блокируют
  писателей; писатели не блокируют читателей. Старые версии строк убирает `VACUUM`.
  Источник: [PostgreSQL: Concurrency Control](https://www.postgresql.org/docs/current/mvcc.html).
- `VACUUM` нужен для освобождения места и предотвращения wraparound; bloat — следствие долгих
  транзакций и редкого vacuum. Источник: [Routine Vacuuming](https://www.postgresql.org/docs/current/routine-vacuuming.html).
- Sequence не транзакционны: `nextval` не откатывается. Источник: [Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html), Important.

### Изоляция

- `Read Committed` — уровень по умолчанию: каждый запрос видит снимок на момент начала запроса;
  два `SELECT` в одной транзакции могут увидеть разные данные.
  Источник: [Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html).
- `Repeatable Read` в PostgreSQL видит снимок на момент начала транзакции и **не допускает phantom read**,
  но допускает **serialization anomalies** (например, write skew).
  Источник: Transaction Isolation, Table 13.1.
- `Serializable` реализован через **SSI** (Serializable Snapshot Isolation): отслеживает
  read/write dependencies и прерывает транзакцию с `40001`.
  Источник: Transaction Isolation, §13.2.3.
- При `40001` нужно повторить **всю транзакцию** с новым снимком; retry только части транзакции
  небезопасен. Источник: Transaction Isolation, §13.2.2.
- `READ ONLY DEFERRABLE` ждёт безопасный снимок; это единственный случай, когда Serializable
  блокируется, а RR — нет. Источник: Transaction Isolation, §13.2.3.
- SSI использует predicate locks `SIReadLock`, видимые в `pg_locks`.
  Источник: Transaction Isolation, §13.2.3.

### Блокировки

- Табличные lock-моды: `ACCESS SHARE`, `ROW SHARE`, `ROW EXCLUSIVE`, `SHARE UPDATE EXCLUSIVE`,
  `SHARE`, `SHARE ROW EXCLUSIVE`, `EXCLUSIVE`, `ACCESS EXCLUSIVE`.
  Источник: [Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html).
- Строчные: `FOR UPDATE`, `FOR NO KEY UPDATE`, `FOR SHARE`, `FOR KEY SHARE`; они блокируют
  писателей/локеров, но не читателей. Источник: Explicit Locking, §13.3.2.
- `FOR UPDATE` может писать на диск; `FOR NO KEY UPDATE` слабее и не блокирует `FOR KEY SHARE`.
  Источник: Explicit Locking, §13.3.2.
- Дедлок возникает при разном порядке блокировок; PostgreSQL сам аварийно завершает одну транзакцию.
  Лучшая защита — одинаковый порядок захвата. Источник: Explicit Locking, §13.3.4.
- `pg_advisory_xact_lock` — транзакционная advisory-блокировка; освобождается при commit/rollback.
  Источник: Explicit Locking, §13.3.5.
- `SKIP LOCKED` — для очередей; не для денежных операций, где нужен строгий порядок/консистентность.

### Индексы и планы

- Типы индексов: B-tree (по умолчанию), hash, GiST, SP-GiST, GIN, BRIN.
  Источник: [Index Types](https://www.postgresql.org/docs/current/indexes-types.html).
- Partial/expression/covering/multicolumn индексы нужны под конкретный запрос; индекс замедляет
  вставки и занимает место.
- `EXPLAIN (ANALYZE, BUFFERS)` выполняет запрос и показывает реальные строки, время и чтения страниц;
  `EXPLAIN` без `ANALYZE` — оценка планировщика.
  Источник: [Using EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html).
- `pg_stat_statements` помогает найти тяжёлые запросы; `auto_explain` — план медленных запросов.
  Источник: [pg_stat_statements](https://www.postgresql.org/docs/current/pgstatstatements.html).

### Пагинация, N+1, миграции, пул

- Keyset: `where (created_at, id) < ($1, $2) order by created_at desc, id desc limit $3`;
  `id` — tiebreaker. OFFSET сканирует и выбрасывает строки.
- N+1: один запрос за списком + N запросов за связями; лечится JOIN, batch `id = any($1)` или
  предзагрузкой.
- Миграции: только вперёд; для несовместимых изменений — expand/contract; `CREATE INDEX CONCURRENTLY`
  не блокирует запись, но не может выполняться внутри транзакции.
- Пул: `database/sql` — `SetMaxOpenConns`, `SetMaxIdleConns`, `SetConnMaxLifetime`, `SetConnMaxIdleTime`;
  `pgxpool` — `MaxConns`, `MinConns`, `MaxConnLifetime`, `MaxConnIdleTime`, `HealthCheckPeriod`.
  Источник: [database/sql](https://pkg.go.dev/database/sql#DB), [pgxpool](https://pkg.go.dev/github.com/jackc/pgx/v5/pgxpool#Config).

## Mental models

- **MVCC — это снимки, а не блокировки.** Читатель не ждёт писателя; но старые версии надо убирать.
- **Уровень изоляции — это набор разрешённых аномалий.** Выбирайте по инварианту, а не «на всякий случай».
- **Write skew не ловится обычной блокировкой строки.** Нужен Serializable, якорная строка или constraint.
- **Индекс — под запрос, а не «на всякий случай».** Сначала план, потом индекс.
- **Retry `40001` — это часть протокола, а не ошибка.** Без retry Serializable неудобен.

## Следствия для проектов

### 01 TaskFlow

- Добавить таблицу RC/RR/Serializable с аномалиями и объяснить, почему для TaskFlow достаточно RC.
- Добавить `ETag`/`If-Match` или `version` для optimistic locking; `409` при конфликте.
- Добавить keyset-пагинацию с tiebreaker.
- Добавить `EXPLAIN (ANALYZE, BUFFERS)` как обязательную практику.
- Добавить пул `pgxpool` и его параметры.
- Объяснить N+1 и batch-запрос.

### 04 Ledger

- Углубить SSI, `40001`, retry whole transaction, `READ ONLY DEFERRABLE`.
- Добавить lock-моды и порядок захвата, `pg_locks`, `deadlock_timeout`.
- Добавить advisory locks и их границы.
- Объяснить, почему `SKIP LOCKED` не для денег.
- Добавить `23P01` exclusion constraints, `23505`, `40P01`.

## Заблуждения

- «Repeatable Read в PostgreSQL = Serializable». Нет, RR допускает serialization anomalies.
- «Serializable не блокирует — значит, ошибок не будет». Нет, будут `40001`, нужен retry.
- «MVCC отменяет VACUUM». Нет, старые версии надо чистить.
- «Индекс всегда ускоряет». Нет, он замедляет запись и занимает место.
- «OFFSET нормально работает на глубине». Нет, сканирует и выбрасывает строки.
- «`FOR UPDATE` — единственный способ заблокировать строку». Есть `FOR NO KEY UPDATE`, `FOR SHARE`,
  `FOR KEY SHARE`.

## Открытые вопросы

- Нужно ли в курсе поднимать partitioning и logical replication в проекте 04?
- Какой уровень изоляции выбрать для Ledger по умолчанию: RR или Serializable?
- Нужен ли `pg_stat_statements` в docker-compose проекта 01?

## Источники

- [PostgreSQL: Concurrency Control](https://www.postgresql.org/docs/current/mvcc.html)
- [PostgreSQL: Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
- [PostgreSQL: Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html)
- [PostgreSQL: Index Types](https://www.postgresql.org/docs/current/indexes-types.html)
- [PostgreSQL: Using EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html)
- [PostgreSQL: Routine Vacuuming](https://www.postgresql.org/docs/current/routine-vacuuming.html)
- [PostgreSQL 19 release](https://www.postgresql.org/about/news/postgresql-19-released-3449/)
- [database/sql](https://pkg.go.dev/database/sql)
- [pgxpool](https://pkg.go.dev/github.com/jackc/pgx/v5/pgxpool)
