# Ресурсы для изучения PostgreSQL

**Дата проверки ссылок:** 09.12.2026
**Правило:** сначала первоисточник (документация, исходник, спецификация), потом книга или статья.
Ссылки проверены HTTP-запросом; отдельные площадки (Stack Overflow, некоторые блоги) могут
блокировать автоматические запросы — открывайте их в браузере.

## 1. Официальная документация: карта

Начинать любой вопрос нужно здесь. Документация PostgreSQL — не справочник «по диагонали»,
а учебник с примерами. Версия в ссылках — `current` (сейчас 19.0).

| Тема | Документ | Зачем |
|---|---|---|
| Основы SQL | [The SQL Language](https://www.postgresql.org/docs/current/tutorial-sql.html) | SELECT, JOIN, агрегаты на учебной схеме |
| Запросы | [Queries](https://www.postgresql.org/docs/current/queries.html) | JOIN, подзапросы, `WITH`, окна — канонические примеры |
| CTE | [WITH Queries](https://www.postgresql.org/docs/current/queries-with.html) | `MATERIALIZED`, data-modifying CTE |
| Окна | [Window Functions](https://www.postgresql.org/docs/current/functions-window.html) | `ROW_NUMBER`, `LAG/LEAD`, рамки |
| INSERT | [INSERT](https://www.postgresql.org/docs/current/sql-insert.html) | `RETURNING`, `ON CONFLICT` |
| SELECT | [SELECT](https://www.postgresql.org/docs/current/sql-select.html) | `LIMIT/OFFSET`, `FOR UPDATE`, `SKIP LOCKED` |
| Типы | [Data Types](https://www.postgresql.org/docs/current/datatype.html) | UUID, `TIMESTAMPTZ`, `NUMERIC`, JSONB, массивы |
| Ограничения | [Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html) | PK, FK, `CHECK`, `UNIQUE`, `EXCLUDE` |
| Identity | [Identity Columns](https://www.postgresql.org/docs/current/ddl-identity-columns.html) | `GENERATED ... AS IDENTITY` вместо `serial` |
| Индексы | [Indexes](https://www.postgresql.org/docs/current/indexes.html) | B-tree, составные, частичные, expression |
| Типы индексов | [Index Types](https://www.postgresql.org/docs/current/indexes-types.html) | GIN, GiST, BRIN, hash |
| GIN | [GIN Indexes](https://www.postgresql.org/docs/current/gin.html) | JSONB, массивы, полнотекстовый поиск |
| Транзакции | [Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html) | `BEGIN/COMMIT/ROLLBACK/SAVEPOINT` |
| Изоляция | [Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html) | RC/RR/Serializable, таблица аномалий |
| Блокировки | [Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html) | режимы, `FOR UPDATE`, deadlocks, advisory |
| MVCC | [Concurrency Control](https://www.postgresql.org/docs/current/mvcc.html) | версии строк, снимки |
| VACUUM | [Routine Vacuuming](https://www.postgresql.org/docs/current/routine-vacuuming.html) | bloat, autovacuum, wraparound |
| EXPLAIN | [Using EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html) | планы, `ANALYZE`, `BUFFERS` |
| Настройка | [Performance Tips](https://www.postgresql.org/docs/current/performance-tips.html) | что tuning реально меняет |
| `pg_stat_statements` | [pg_stat_statements](https://www.postgresql.org/docs/current/pgstatstatements.html) | поиск тяжёлых запросов |
| `auto_explain` | [auto_explain](https://www.postgresql.org/docs/current/auto-explain.html) | планы медленных запросов в логе |
| Ошибки | [Error Codes](https://www.postgresql.org/docs/current/errcodes-appendix.html) | `23505`, `40001`, `40P01`, `57014` |
| `psql` | [psql](https://www.postgresql.org/docs/current/app-psql.html) | meta-команды, `\copy`, `\watch` |
| Партиционирование | [Table Partitioning](https://www.postgresql.org/docs/current/ddl-partitioning.html) | очистка старых ключей/событий |
| Мониторинг | [Monitoring](https://www.postgresql.org/docs/current/monitoring.html) | `pg_stat_*`, активность, блокировки |
| Версии и EOL | [Versioning Policy](https://www.postgresql.org/support/versioning/) | сколько живёт ваша версия |

## 2. Практика SQL

| Ресурс | Уровень | Зачем |
|---|---|---|
| [PGExercises](https://pgexercises.com/) | начальный → продвинутый | 80+ задач на одной схеме: JOIN, агрегаты, окна, рекурсия. Лучший бесплатный тренажёр именно под PostgreSQL |
| [SQLBolt](https://sqlbolt.com/) | начальный | интерактивные основы SELECT/JOIN за один вечер |
| [Mode SQL Tutorial](https://mode.com/sql-tutorial/) | начальный → средний | аналитические запросы, окна, `CASE` |
| [Use The Index, Luke](https://use-the-index-luke.com/) | средний | индексы и планы без привязки к СУБД; читать перед блоком 5 |
| [PostgreSQL Tutorial](https://www.postgresqltutorial.com/) | начальный | быстрые рецепты; вторичный источник, сверяйте с официальной документацией |

## 3. Книги

| Книга | Автор, год | Цена | Кому и зачем |
|---|---|---|---|
| [PostgreSQL 14 Internals](https://postgrespro.com/community/books/internals) | Egor Rogov, Postgres Pro | бесплатно (PDF) | Лучшее объяснение MVCC, блокировок, индексов, буферного кеша и планировщика. Версия 14, но концепции применимы к 15–19. Читать после блока 3 |
| [The Art of PostgreSQL](https://theartofpostgresql.com/) | Dimitri Fontaine, 2-е изд., 2026 | платно (~$89) | SQL для разработчиков приложений: оконные функции, CTE, типы, моделирование. Покрывает PostgreSQL 10–18 |
| [SQL Performance Explained](https://use-the-index-luke.com/) | Markus Winand | сайт бесплатно, книга платно | Индексы и производительность на уровне «почему именно этот индекс». Достаточно сайта |
| [Designing Data-Intensive Applications](https://dataintensive.net/) | Martin Kleppmann, 2017 | платно | Главы 3 и 7 — хранилища и транзакции. Не про PostgreSQL, а про то, как думать о данных |
| [Database Internals](https://www.databass.dev/) | Alex Petrov, 2019 | платно | Опционально: B-tree, WAL, MVCC на уровне учебника |

> Книги про конкретную старую версию PostgreSQL (например, «Up and Running», 3-е изд. 2017)
> не берите как основной источник: синтаксис миграций и identity-колонок изменился.

## 4. Курсы и видео

| Ресурс | Формат | Зачем |
|---|---|---|
| [CMU 15-445/645: Database Systems](https://15445.courses.cs.cmu.edu/) | лекции + задания, бесплатно | Как устроена СУБД: страницы, буферный пул, индексы, выполнение запросов, конкурентность. Не PostgreSQL-специфично, но закрывает «почему» |
| [PG Casts](https://www.pgcasts.com/) | короткие скринкасты | Отдельные приёмы PostgreSQL; часть материалов бесплатна |
| [Postgres.fm](https://postgres.fm/) | подкаст | Новости и практика от практиков PostgreSQL; тренирует английский на слух |
| [Postgres Weekly](https://postgresweekly.com/) | рассылка | Раз в неделю: статьи, релизы, доклады. Не учебник, но держит в курсе |

## 5. Статьи и блоги

| Ресурс | Зачем |
|---|---|
| [Brandur: Implementing Stripe-like Idempotency Keys in Postgres](https://brandur.org/idempotency-keys) | Эталонная статья по идемпотентным ключам: схема, атомарные фазы, state machine. Читать вместе с блоком 4 |
| [Brandur: Transactionally Staged Job Drains in Postgres](https://brandur.org/job-drain) | Очередь задач в Postgres, `SKIP LOCKED`, связь с outbox |
| [Brandur: ACID](https://brandur.org/acid) | Короткое и точное объяснение ACID на практике |
| [microservices.io: Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox.html) | Каноническое описание паттерна и его вариантов |
| [Stripe API: Idempotent requests](https://stripe.com/docs/api/idempotent_requests) | Как выглядит контракт `Idempotency-Key` у реального API |
| [AWS Builders' Library: Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/) | Почему ретраи неизбежны и как они связаны с идемпотентностью |
| [pganalyze Blog](https://pganalyze.com/blog) | Планы, индексы, autovacuum, эксплуатация |
| [Crunchy Data Blog](https://www.crunchydata.com/blog) | Практические статьи по PostgreSQL и Kubernetes |
| [EDB Blog](https://www.enterprisedb.com/blog) | Материалы вендора; полезны разборы планировщика и миграций |
| [tapoueh.org](https://tapoueh.org/) | Блог Dimitri Fontaine: SQL, расширения, pgloader |

## 6. Go-экосистема

| Ресурс | Зачем |
|---|---|
| [jackc/pgx](https://github.com/jackc/pgx) | Основной драйвер: README, примеры, changelog |
| [pgx/v5 API](https://pkg.go.dev/github.com/jackc/pgx/v5) | `Conn`, `Tx`, `Rows`, `Batch`, `CopyFrom` |
| [pgxpool API](https://pkg.go.dev/github.com/jackc/pgx/v5/pgxpool) | `Config`, `Pool`, `Stat` |
| [pgconn API](https://pkg.go.dev/github.com/jackc/pgx/v5/pgconn) | `PgError`, коды SQLSTATE |
| [pgx Wiki](https://github.com/jackc/pgx/wiki) | Рецепты: типы, `NULL`, batch, COPY |
| [sqlc](https://docs.sqlc.dev/) | Генерация типобезопасного Go из SQL |
| [goose](https://github.com/pressly/goose) | Миграции; простой CLI и Go-API |
| [golang-migrate](https://github.com/golang-migrate/migrate) | Миграции; популярен в Kubernetes/CI |
| [Atlas](https://atlasgo.io/docs) | Декларативные и версионные миграции, линтер схемы |
| [squirrel](https://github.com/Masterminds/squirrel) | Построитель запросов с плейсхолдерами `$1` |
| [bob](https://github.com/stephenafamo/bob) | Типобезопасный построитель запросов |
| [testcontainers-go](https://github.com/testcontainers/testcontainers-go) | Реальный PostgreSQL в тестах |
| [PgBouncer: Configuration](https://www.pgbouncer.org/config.html) | `pool_mode`, `default_pool_size`, `max_prepared_statements` |
| [PgBouncer: Features](https://www.pgbouncer.org/features.html) | Ограничения transaction pooling |

## 7. Инструменты

| Инструмент | Зачем |
|---|---|
| [pgAdmin](https://www.pgadmin.org/) | GUI для схемы, планов и мониторинга |
| [DBeaver](https://dbeaver.io/) | Универсальный GUI, удобен для нескольких СУБД |
| [pgBadger](https://github.com/darold/pgbadger) | Анализ логов PostgreSQL, отчёт по медленным запросам |
| [explain.dalibo.com](https://explain.dalibo.com/) | Визуализация плана `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` |
| [usql](https://github.com/xo/usql) | Универсальный CLI к разным СУБД |

Встроенные средства, которые важнее любого GUI:

```sql
-- Тяжёлые запросы (нужен pg_stat_statements)
SELECT query, calls, mean_exec_time, total_exec_time, rows
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;

-- Кто кого блокирует
SELECT pid, wait_event_type, wait_event, state, query
FROM pg_stat_activity
WHERE state <> 'idle';

-- Размеры таблиц и индексов
SELECT relname, pg_size_pretty(pg_total_relation_size(oid)) AS total
FROM pg_class
WHERE relkind IN ('r', 'i')
ORDER BY pg_total_relation_size(oid) DESC
LIMIT 20;
```

## 8. Сообщества

| Ресурс | Зачем |
|---|---|
| [pgsql-general](https://www.postgresql.org/list/) | Официальные списки рассылки; архивы поиском по ошибке |
| [PostgreSQL IRC](https://www.postgresql.org/community/irc/) | Быстрые вопросы в реальном времени |
| [PostgreSQL Wiki](https://wiki.postgresql.org/wiki/Main_Page) | Рецепты, известные проблемы, планы версий |
| [Stack Overflow: postgresql](https://stackoverflow.com/questions/tagged/postgresql) | Конкретные ошибки; проверяйте дату ответа и версию |
| [r/PostgreSQL](https://www.reddit.com/r/PostgreSQL/) | Обсуждения и ссылки; качество нестабильно |

## 9. Что читать под каждый блок

| Блок | Обязательное | Дополнительно |
|---|---|---|
| 1. SQL | `tutorial-sql`, `queries`, `queries-with`, `functions-window` | PGExercises, SQLBolt |
| 2. DDL | `datatype`, `ddl-constraints`, `ddl-identity-columns` | The Art of PostgreSQL, главы о типах |
| 3. Транзакции | `transaction-iso`, `explicit-locking`, `mvcc` | PostgreSQL 14 Internals, главы о MVCC и блокировках |
| 4. Идемпотентность | `sql-insert` (`ON CONFLICT`), brandur.org | microservices.io, Stripe docs |
| 5. Производительность | `using-explain`, `indexes*`, `routine-vacuuming` | Use The Index Luke, pganalyze blog |
| 6. Go | pgx/v5 docs, sqlc docs, goose docs | PgBouncer docs, testcontainers-go |
