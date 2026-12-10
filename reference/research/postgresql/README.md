# PostgreSQL для Go-бэкенда: учебные материалы

**Дата:** 09.12.2026
**Назначение:** отдельный конспект-курс по PostgreSQL для проектов 01 (TaskFlow) и 04 (Ledger):
от SQL и схемы до транзакций, идемпотентности, производительности и интеграции с Go.
**Версия PostgreSQL:** материалы сверены с документацией **PostgreSQL 19.0** (текущая стабильная,
релиз 19.11.2026). Поддерживаются 15–19; курс и `compose.yaml` используют **18+**, потому что
основные API (identity columns, `gen_random_uuid()`, `ON CONFLICT`, `SKIP LOCKED`, JSONB, GIN)
в них одинаковы. Отличия версий отмечены в тексте.

## Зачем это отдельно от `03-postgresql.md`

[`../03-postgresql.md`](../03-postgresql.md) — короткая доказательная база: 5 вопросов и факты со ссылками.
Эта папка — **учебный материал**: объяснение, SQL-примеры, Go-код, задания, чек-листы и
шпаргалка. Файлы не дублируют research-заметку, а разворачивают её в практику.

## Состав папки

| Файл | Блок | Что внутри |
|---|---|---|
| [01-sql-basics.md](01-sql-basics.md) | 1. SQL | CRUD, NULL, пагинация, `RETURNING`, JOIN, CTE, агрегаты, окна |
| [02-schema-design.md](02-schema-design.md) | 2. DDL | типы, ограничения, индексы под ограничения, миграции, соответствие схеме главы 04 |
| [03-transactions-concurrency.md](03-transactions-concurrency.md) | 3. Транзакции | ACID, изоляция, `FOR UPDATE`, `SKIP LOCKED`, deadlocks |
| [04-idempotency-outbox.md](04-idempotency-outbox.md) | 4. Идемпотентность | ключи, `ON CONFLICT`, outbox, очистка |
| [05-performance-mvcc.md](05-performance-mvcc.md) | 5. Производительность | B-tree/GIN, `EXPLAIN`, MVCC, VACUUM, пул |
| [06-go-ecosystem.md](06-go-ecosystem.md) | 6. Go | pgx/v5, pgxpool, sqlc, goose, `PgError`, context |
| [PRACTICE.md](PRACTICE.md) | Все | сквозной проект «мини-ledger», 30+ заданий и приёмка |
| [CHEATSHEET.md](CHEATSHEET.md) | Все | psql, типы, планы, коды ошибок, команды инструментов |
| [RESOURCES.md](RESOURCES.md) | Все | проверенные курсы, книги, блоги, сообщества |
| [compose.yaml](compose.yaml) | — | PostgreSQL 18 + `pg_stat_statements` для упражнений |
| [init/](init/) | — | учебная схема и seed-данные |

## Быстрый старт

```bash
cd reference/research/postgresql
docker compose up -d
docker compose exec db psql -U course -d course
```

Если порт 5432 уже занят:

```bash
POSTGRES_PORT=55432 docker compose up -d
psql "postgres://course:course@localhost:55432/course?sslmode=disable"
```

Проверка, что всё поднялось и расширение доступно:

```sql
SELECT version();
SELECT count(*) FROM pg_stat_statements;
SELECT * FROM users;
```

> Теоретические примеры в файлах блоков используют условные таблицы (`posts`, `articles`,
> `orders`, `events`), чтобы не смешивать темы. Все задания [`PRACTICE.md`](PRACTICE.md)
> рассчитаны на схему из `init/`.

Пересоздать базу с нуля (удалит данные):

```bash
docker compose down -v && docker compose up -d
```

Подключение из Go и других клиентов:

```text
postgres://course:course@localhost:5432/course?sslmode=disable
```

> `sslmode=disable` допустим только для локального контейнера. В проектах и на стендах —
> `sslmode=verify-full` и сертификат.

## Маршрут: 6 недель по 4–6 часов

| Неделя | Блок | Практический результат | Проверка |
|---|---|---|---|
| 1 | 1. SQL | 10 запросов к учебной схеме, keyset-пагинация | `PRACTICE.md`, задания 1.1–1.10 |
| 2 | 2. DDL | миграции goose, схема с ограничениями | задания 2.1–2.6, `goose up/down` |
| 3 | 3. Транзакции | перевод денег без lost update, очередь на `SKIP LOCKED` | задания 3.1–3.6, два параллельных `psql` |
| 4 | 4. Идемпотентность | `POST /transfers` с `Idempotency-Key`, outbox-релей | задания 4.1–4.6, повтор запроса |
| 5 | 5. Производительность | `EXPLAIN (ANALYZE, BUFFERS)` до/после индекса, 1M строк | задания 5.1–5.7, замеры |
| 6 | 6. Go | сервис на pgxpool + sqlc + goose, тесты на testcontainers | задания 6.1–6.8, `go test ./...` |

Правило недели: **сначала попытка, потом чтение**. Задание без выполненного запроса не считается
сделанным; чек-лист в конце файла закрывается только после воспроизведения.

## Как читать

1. Откройте файл блока и раздел «Что нужно освоить» — это карта.
2. Выполните SQL из раздела «Примеры» в `psql`, меняя данные.
3. Прочитайте «Подводные камни» и объясните каждый пункт вслух.
4. Сделайте задания из `PRACTICE.md`.
5. Закройте чек-лист файла. Если пункт не объясняется без подглядывания — вернитесь к разделу.

## Связь с восемью проектами курса

- **01 TaskFlow** — блоки 1, 2, 5, 6: CRUD, пагинация, миграции, индексы, pgx.
- **02 Pulse** — блок 4: outbox, идемпотентные потребители, Kafka.
- **04 Ledger** — блоки 3, 4: переводы, изоляция, `FOR UPDATE`, идемпотентные списания.
- **05 Beacon** — блок 5: `pg_stat_statements`, планы, пул, latency.
- **08 Sage** — блок 5: GIN/JSONB и pgvector (векторный индекс — отдельная тема).

## Границы

Материалы **не покрывают**: репликацию, logical decoding, backup/PITR, настройку ОС и ядра,
шардирование, pgvector, PL/pgSQL в глубину, администрирование кластера. Это следующий трек;
здесь — то, что нужно Go-разработчику каждый день.

## Источники

Все утверждения в файлах снабжены ссылками на первоисточники: официальную документацию PostgreSQL,
документацию pgx/sqlc/goose/golang-migrate/atlas и PgBouncer. Полный список — в
[RESOURCES.md](RESOURCES.md). Если ссылка и текст расходятся, приоритет у документации;
дата сверки — 09.12.2026.
