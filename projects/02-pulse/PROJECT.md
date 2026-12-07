# Проект 02 — Pulse: event-driven pipeline

> Часть курса «Middle Go». Миссия: [MISSION.md](../../MISSION.md).
> Брифинг: [урок 0002](../../lessons/0002-project-pulse.html).
> **Уровень:** middle · **Время:** 45–55 ч · **Предпосылки:** проект 01 (HTTP, SQL, Docker, тесты).

## Содержание

- [1. Цель и контекст рынка](#1-цель-и-контекст-рынка)
- [2. Что вы освоите](#2-что-вы-освоите)
- [3. Теория](#3-теория)
  - [3.1. Kafka: партиции, offset, consumer groups](#31-kafka-партиции-offset-consumer-groups)
  - [3.2. Гарантии доставки и идемпотентный консьюмер](#32-гарантии-доставки-и-идемпотентный-консьюмер)
  - [3.3. Outbox: убрать dual write](#33-outbox-убрать-dual-write)
  - [3.4. Retry, DLQ и backpressure](#34-retry-dlq-и-backpressure)
  - [3.5. Redis: кэш, TTL, lock, rate limit](#35-redis-кэш-ttl-lock-rate-limit)
  - [3.6. ClickHouse: аналитика без OLTP-боли](#36-clickhouse-аналитика-без-oltp-боли)
  - [3.7. Наблюдаемость пайплайна](#37-наблюдаемость-пайплайна)
  - [3.8. Архитектура, trade-offs, ошибки](#38-архитектура-trade-offs-ошибки)
- [4. План реализации](#4-план-реализации)
- [5. Definition of Done](#5-definition-of-done)
- [6. Self-review и вопросы на интервью](#6-self-review-и-вопросы-на-интервью)
- [7. Источники](#7-источники)

## 1. Цель и контекст рынка

Построить **Pulse** — пайплайн продуктовой аналитики: клиент присылает события (`page_view`, `signup`, `purchase`),
сервис надёжно принимает их, публикует в Kafka, считает агрегаты и складывает сырые события в ClickHouse.

Зачем это рынку: Kafka упоминается в **43%** вакансий РФ и **21%** зарубежных, event-driven — в 25% зарубежных,
ClickHouse — в 21% РФ. Но главное — это первый проект, где появляется **распределённая система**: два хранилища,
брокер, кэш и несколько процессов, которые могут падать независимо.

**Главный win:** вы умеете доставлять события без потерь и дублей и объяснять, почему «exactly-once» — это про
идемпотентность, а не про волшебную настройку брокера.

## 2. Что вы освоите

| Тема | Теория | Практика | Доказательство |
|---|---|---|---|
| Kafka | §3.1 | producer, consumer group, partitions | `internal/ingest` |
| Гарантии доставки | §3.2 | manual commit, dedupe table | `processed_events` |
| Outbox | §3.3 | relay с `SKIP LOCKED` | `outbox` |
| Retry/DLQ | §3.4 | backoff, poison messages | `dlq` |
| Redis | §3.5 | cache-aside, singleflight, rate limit | `internal/cache` |
| ClickHouse | §3.6 | MergeTree, агрегаты | `internal/sink` |
| Observability | §3.7 | lag, events/sec, DLQ depth | Prometheus |

## 3. Теория

> **Веб-версия этого раздела:** [theory.html](./theory.html) — с навигацией, подсветкой кода
> и кнопкой «скопировать код». Markdown ниже остаётся каноническим исходником.

### 3.1. Kafka: партиции, offset, consumer groups

Kafka — распределённый **лог**, а не очередь. Сообщения append-only, читаются по offset, хранятся заданное время
(retention). Ключевые понятия:

- **Topic** — именованный лог, разбитый на партиции.
- **Partition** — упорядоченная последовательность. **Порядок гарантирован только внутри партиции.**
- **Key** — хеш ключа определяет партицию. События с одинаковым ключом попадают в одну партицию и читаются
  по порядку.
- **Consumer group** — консьюмеры делят партиции; одна партиция в один момент читается одним консьюмером группы.
- **Rebalance** — перераспределение партиций при изменении состава группы. Во время него обработка может встать.

Практические выводы:

- Если нужен порядок по сущности — используйте стабильный ключ (`user_id`, `order_id`).
- Число партиций задаёт верхнюю границу параллелизма консьюмеров.
- Не делайте ключ случайным, если порядок важен. И не делайте ключ «горячим», если важна равномерность.
- Коммитьте offset **после** успешной обработки, иначе потеряете события при падении.

### 3.2. Гарантии доставки и идемпотентный консьюмер

| Режим | Что гарантирует | Цена |
|---|---|---|
| At-most-once | не более одного раза | возможны потери |
| At-least-once | хотя бы один раз | возможны дубли |
| Exactly-once | ровно один раз | сложно, дорого; в пределах Kafka-транзакции, для внешних систем нужен идемпотентный приёмник |

В реальном сервисе выбирают **at-least-once + идемпотентность**. Идемпотентный консьюмер:

1. Начинает транзакцию БД.
2. Вставляет `event_id` в `processed_events` с уникальным индексом.
3. Если конфликт — откатывает транзакцию БД, затем коммитит offset и выходит.
4. Иначе применяет бизнес-изменение и коммитит транзакцию.
5. Только после коммита коммитит offset в Kafka.

```sql
create table processed_events (
    consumer   text not null,
    event_id   uuid not null,
    processed_at timestamptz not null default now(),
    primary key (consumer, event_id)
);
```

Ключевой момент: **дедупликация и побочный эффект — в одной транзакции**. Иначе можно записать эффект, но не
записать факт обработки (или наоборот).

`processed_events` тоже растёт. Чистите её по retention (например, 7–30 дней) или партиционируйте по
`processed_at`; иначе таблица станет больше самих событий.

### 3.3. Outbox: убрать dual write

Проблема: нужно одновременно записать событие в БД и отправить в Kafka. Если сделать два вызова, один может
упасть — данные разойдутся. Это **dual write**.

Outbox: в одной транзакции пишем бизнес-данные и строку в `outbox`. Отдельный relay читает непубликованные
строки и отправляет в Kafka, затем помечает опубликованными.

```sql
create table events (
    event_id    uuid primary key,
    event_type  text not null,
    user_id     bigint not null,
    payload     jsonb not null,
    occurred_at timestamptz not null,
    created_at  timestamptz not null default now()
);

create table outbox (
    id          bigserial primary key,
    topic       text not null,
    key         text not null,
    payload     jsonb not null,
    created_at  timestamptz not null default now(),
    published_at timestamptz
);

create index outbox_unpublished_idx on outbox (id) where published_at is null;
```

Relay:

```sql
select id, topic, key, payload
from outbox
where published_at is null
order by id
limit 100
for update skip locked;
```

`SKIP LOCKED` позволяет запускать несколько relay-инстансов без дублей. Публикация и обновление
`published_at` не атомарны между БД и Kafka: при падении после публикации событие уйдёт повторно — поэтому
консьюмер всё равно должен быть идемпотентным. Альтернатива — CDC (Debezium) по WAL, но для курса polling
проще и нагляднее.

### 3.4. Retry, DLQ и backpressure

- **Retry** — только для временных ошибок (сеть, 5xx, таймаут). Экспоненциальный backoff + jitter, ограничение
  попыток и общего времени.
- **DLQ (dead letter queue)** — топик для сообщений, которые не удалось обработать после N попыток. DLQ без
  алерта и процедуры replay бесполезна.
- **Poison message** — сообщение, которое всегда валит консьюмер. Не блокируйте партицию бесконечно: после
  лимита отправляйте в DLQ и двигайтесь дальше.
- **Backpressure** — ограниченный буфер, батчи, `MaxPollRecords` в franz-go (в Java-клиенте —
  `max.poll.records`). Если консьюмер не успевает, lag растёт; это сигнал масштабировать или оптимизировать,
  а не копить в памяти.
- **Batching** — меньше сетевых вызовов, но больше задержка. Для аналитики это нормально; для платежей — нет.

### 3.5. Redis: кэш, TTL, lock, rate limit

**Cache-aside:** читаем кэш → промах → читаем БД → пишем кэш с TTL. TTL с jitter, чтобы ключи не истекали
одновременно. При высокой нагрузке используйте `singleflight`, чтобы N параллельных промахов не превратились
в N запросов к БД.

**Инвалидация:** по ключу при записи; для агрегатов — короткий TTL. Не пытайтесь строить «идеальный» кэш:
устаревание на несколько секунд обычно приемлемо.

**Distributed lock:** `SET key value NX PX ttl` + проверка владельца при удалении (Lua). Redlock имеет известные
ограничения при сетевых разделах; для денег он не заменяет транзакцию в БД. Для дедупликации фоновых задач —
нормально.

**Rate limit:** token bucket. В одном процессе — `golang.org/x/time/rate`. В кластере — Redis + Lua:
атомарно проверить и уменьшить счётчик. Ключ — user/IP/API-key; ответ 429 с `Retry-After`.

### 3.6. ClickHouse: аналитика без OLTP-боли

ClickHouse — колоночная OLAP-БД. Она не заменяет PostgreSQL: нет OLTP-транзакций и дешёвых построчных
`UPDATE`, зато есть сжатие и скорость на миллиардах строк.

```sql
create table events_raw (
    event_id   UUID,
    event_type LowCardinality(String),
    user_id    UInt64,
    occurred_at DateTime64(3),
    payload    String
)
engine = MergeTree
partition by toYYYYMM(occurred_at)
order by (event_type, occurred_at, user_id);
```

`events_raw` — аналитическая копия. Не путайте её с PostgreSQL-таблицей `events`, которая кормит outbox.

- `ORDER BY` — это первичный ключ и главный фактор скорости; выбирайте под типовые фильтры.
- Партиционирование по месяцу помогает TTL и удалению старых данных.
- `LowCardinality(String)` для повторяющихся значений.
- Материализованные представления срабатывают на вставку и не обрабатывают уже лежащие данные — историю
  нужно перелить отдельно. После вставки данные видны сразу.
- Батчевые вставки обязательны: по одной строке — антипаттерн.

### 3.7. Наблюдаемость пайплайна

Минимальные метрики:

- `ingest_requests_total{status}` — приём.
- `outbox_unpublished` (gauge) — relay не успевает.
- `kafka_consumer_lag{partition}` — главный сигнал отставания.
- `events_processed_total{consumer,status}`.
- `dlq_size` — сообщения, требующие человека.
- `processing_duration_seconds` (histogram).

Логи — структурные, с `event_id`, `consumer`, `partition`, `offset`. Трейс — по возможности, с propagation
через Kafka headers.

### 3.8. Архитектура, trade-offs, ошибки

```
client
  │ POST /v1/events
  ▼
ingest API ──tx──► PostgreSQL (events + outbox)
                        │
                        │ relay (SKIP LOCKED)
                        ▼
                 Kafka topic: events
                   /              \
          aggregator/raw sink   ошибки после N попыток
             │        │                 │
      PostgreSQL  ClickHouse        events-dlq
       aggregates
             │
        Redis cache
```

| Решение | Плюсы | Минусы | Когда |
|---|---|---|---|
| Outbox polling | просто, без CDC | задержка, нагрузка на БД | старт, средний поток |
| Debezium CDC | near-real-time | инфраструктура, схема | большой поток |
| JSON events | гибко | нет контракта | ранняя стадия |
| Protobuf/Avro | контракт, размер | schema registry | прод |
| Redis cache | быстрые чтения | устаревание | агрегаты |
| ClickHouse | быстрая аналитика | нет транзакций | сырые события |

Частые ошибки:

- Коммит offset до обработки → потеря событий.
- Дедупликация в памяти → дубли после рестарта.
- Outbox без индекса по непубликованным → full scan.
- `SELECT * FROM outbox` без `SKIP LOCKED` → два relay дублируют.
- Бесконечный retry poison message → партиция встала.
- Кэш без TTL → вечно устаревшие данные.
- Вставка в ClickHouse по одной строке.
- Нет алерта на consumer lag и DLQ.

## 4. План реализации

### M0. Инфраструктура — 4 ч

- [ ] `docker-compose`: Redpanda (Kafka API), PostgreSQL, Redis, ClickHouse.
- [ ] Makefile: `up`, `down`, `topics`, `logs`, `demo`.
- [ ] Проверить, что Go-клиент подключается ко всем четырём.

**Acceptance:** `make up` поднимает всё, `make topics` создаёт топики `events` и `events-dlq`.

### M1. Ingest API + outbox — 6 ч

- [ ] `POST /v1/events` с валидацией (тип, user_id, timestamp).
- [ ] Транзакция: запись в `events` + `outbox`.
- [ ] Идемпотентность по `event_id`.
- [ ] Health/readiness, структурные логи.

**Acceptance:** повторный POST с тем же `event_id` не создаёт вторую строку; событие лежит в outbox.

### M2. Relay в Kafka — 6 ч

- [ ] Poll outbox с `FOR UPDATE SKIP LOCKED`.
- [ ] Публикация с ключом `user_id`, `acks=all`, идемпотентный producer.
- [ ] Пометка `published_at` после успешной отправки.
- [ ] Метрика `outbox_unpublished`.

**Acceptance:** два relay-инстанса не берут одни и те же строки одновременно; при остановке Kafka outbox растёт.
Дубль после сбоя между publish и `published_at` поглощается идемпотентным консьюмером (тест в M3).

### M3. Консьюмеры — 10 ч

- [ ] Агрегатор: считает дневные агрегаты в PostgreSQL.
- [ ] Идемпотентность через `processed_events` в одной транзакции.
- [ ] Manual commit после обработки.
- [ ] Retry с backoff, DLQ после N попыток.
- [ ] Raw sink в ClickHouse батчами.

**Acceptance:** kill -9 консьюмера не теряет события; повторная доставка не увеличивает агрегат дважды;
битое сообщение уходит в DLQ.

### M4. Redis: кэш и лимиты — 8 ч

- [ ] Cache-aside для топ-событий и дневных агрегатов.
- [ ] TTL + jitter, `singleflight` на промахах.
- [ ] Rate limit на ingest (token bucket, Redis Lua для кластера).
- [ ] Distributed lock (`SET NX PX` + проверка владельца) для фоновой задачи.
- [ ] Эндпоинт `GET /v1/stats/top?window=1d`.

**Acceptance:** при 100 параллельных промахах по одному ключу в БД уходит один запрос; лимит возвращает 429;
два воркера не берут одну и ту же фоновую задачу.

### M5. Наблюдаемость и тесты — 8 ч

- [ ] Prometheus-метрики: ingest, lag, processed, DLQ, duration.
- [ ] Интеграционные тесты с testcontainers (Postgres, Redpanda, Redis, ClickHouse).
- [ ] Тест на дубликат, на DLQ, на рестарт консьюмера.
- [ ] `-race`, линтер, CI.
- [ ] Нагрузочный тест: 1k событий/с, замер lag.

**Acceptance:** дашборд показывает lag; тест воспроизводит дубликат и доказывает идемпотентность.

### M6. Документация и защита — 6 ч

- [ ] Архитектурная схема и описание потоков.
- [ ] Runbook: lag растёт, DLQ растёт, relay отстаёт, ClickHouse недоступен.
- [ ] Процедура replay из DLQ.
- [ ] README с curl-примерами.
- [ ] Mock-интервью: гарантии, партиции, outbox, Redis.

**Acceptance:** по runbook другой инженер диагностирует lag без автора.

## 5. Definition of Done

- `make up` поднимает весь стек; `make demo` отправляет 100 событий и показывает агрегаты.
- Потеря консьюмера не теряет события; повтор не дублирует агрегаты.
- DLQ и lag видны в метриках, есть алерт-описание.
- Redis-кэш инвалидируется, TTL с jitter, есть singleflight.
- ClickHouse получает батчи, а не по одной строке.
- Тесты с реальными зависимостями проходят в CI.

## 6. Self-review и вопросы на интервью

- Почему порядок гарантирован только внутри партиции?
- Что произойдёт при ребалансе и как не потерять события?
- Чем at-least-once отличается от exactly-once на практике?
- Зачем нужен outbox, если Kafka надёжна?
- Почему дедупликация должна быть в одной транзакции с эффектом?
- Как работает `SKIP LOCKED` и какие у него ограничения?
- Когда Redis lock опасен?
- Почему ClickHouse не подходит для платежей?
- Как вы поймёте, что пайплайн отстаёт, до жалоб пользователей?
- Как replay'ить DLQ, не создав дубликаты?

## 7. Источники

- [Kafka Documentation](https://kafka.apache.org/documentation/) · [Kafka: Design](https://kafka.apache.org/documentation/#design)
- [Redpanda Docs](https://docs.redpanda.com/) · [franz-go](https://github.com/twmb/franz-go)
- [Designing Data-Intensive Applications](https://dataintensive.net/)
- [Redis Docs](https://redis.io/docs/latest/) · [Redis distributed locks](https://redis.io/docs/latest/develop/use/patterns/distributed-locks/)
- [ClickHouse Docs](https://clickhouse.com/docs)
- [Prometheus Docs](https://prometheus.io/docs/) · [OpenTelemetry Go](https://pkg.go.dev/go.opentelemetry.io/otel)
- [testcontainers-go](https://golang.testcontainers.org/)
