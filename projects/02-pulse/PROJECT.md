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
  - [3.9. Гарантии, ребаланс и транзакции](#39-гарантии-ребаланс-и-транзакции)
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
> и печатной вёрсткой. Markdown ниже остаётся каноническим исходником.

### 3.1. Kafka: партиции, offset, consumer groups

**Зачем это знать.** Pulse принимает события, пишет их в outbox и доставляет в Kafka. Если понять
Kafka как «очередь», легко потерять порядок, получить дубли и не заметить lag. Kafka — это лог,
а не очередь.

**Mental model.** Topic — именованный лог, разбитый на партиции. Партиция — append-only
последовательность; порядок гарантирован только внутри неё. Consumer group делит партиции между
консьюмерами; одна партиция в один момент читается одним консьюмером группы.

```text
producer ── key hash ──► partition 0 ──► consumer A
                         partition 1 ──► consumer B
                         partition 2 ──► consumer B
```

**Механика.**

- **Key** определяет партицию: одинаковый ключ → одна партиция → порядок по сущности.
- **Offset** — позиция в партиции; коммит offset означает «обработано до этой точки».
- **Rebalance** — перераспределение партиций при изменении состава группы; во время eager-ребаланса
  обработка останавливается.
- **Retention** — время/размер хранения; Kafka не «удаляет после прочтения».

**Практические выводы.**

- Нужен порядок по сущности — стабильный ключ (`user_id`, `order_id`).
- Число партиций задаёт верхнюю границу параллелизма консьюмеров.
- Случайный ключ ломает порядок; «горячий» ключ перегружает одну партицию.
- Коммитьте offset **после** успешной обработки, иначе потеряете события при падении.

**Failure modes.**

- Ключ случайный, а порядок важен — события одной сущности в разных партициях.
- Партиций больше, чем нужно, — overhead и долгий ребаланс.
- Offset закоммичен до обработки — потеря событий.
- Один «горячий» ключ — одна партиция, остальные простаивают.

**Проверь себя.** Где гарантирован порядок? Что задаёт ключ? Почему нельзя коммитить offset до
обработки? Что произойдёт при добавлении консьюмера в группу?

**Источники:** [Kafka Design](https://kafka.apache.org/documentation/#design),
[Kafka Consumer](https://kafka.apache.org/documentation/#consumerapi).

### 3.2. Гарантии доставки и идемпотентный консьюмер

**Зачем это знать.** Сеть и процессы падают. Вопрос не «будет ли дубль», а «что произойдёт, когда
он будет». Гарантия доставки — свойство всей цепочки, а не одной настройки.

**Mental model.** At-most-once — можно потерять; at-least-once — можно получить дубль;
exactly-once — нужен идемпотентный приёмник и/или транзакция. В реальном сервисе выбирают
**at-least-once + идемпотентность**.

| Режим | Что гарантирует | Цена |
|---|---|---|
| At-most-once | не более одного раза | возможны потери |
| At-least-once | хотя бы один раз | возможны дубли |
| Exactly-once | ровно один эффект | сложно, дорого; только в пределах Kafka-транзакции |

**Алгоритм идемпотентного консьюмера.**

1. Начать транзакцию БД.
2. Вставить `event_id` в `processed_events` с уникальным индексом.
3. Если конфликт — откатить транзакцию, затем коммитить offset и выйти.
4. Иначе применить бизнес-изменение и закоммитить транзакцию.
5. Только после коммита коммитить offset в Kafka.

```sql
create table processed_events (
    consumer     text not null,
    event_id     uuid not null,
    processed_at timestamptz not null default now(),
    primary key (consumer, event_id)
);
```

Ключевой момент: **дедупликация и побочный эффект — в одной транзакции**. Иначе можно записать
эффект, но не записать факт обработки (или наоборот). `processed_events` тоже растёт: чистите по
retention (7–30 дней) или партиционируйте по `processed_at`.

**Граница exactly-once.** Kafka-транзакция покрывает запись в Kafka и offset, но не внешнюю БД,
HTTP или ClickHouse. Для внешней системы нужен идемпотентный приёмник или outbox.

**Failure modes.**

- Дедупликация в памяти — дубли после рестарта.
- `processed_events` без уникального индекса — дубли.
- Коммит offset до коммита БД — потеря.
- Exactly-once «на словах» без идемпотентного sink — дубли во внешней системе.

**Проверь себя.** Почему dedup и эффект должны быть в одной транзакции? Где заканчивается
exactly-once? Что делать при конфликте `event_id`?

**Источники:** [Kafka Design](https://kafka.apache.org/documentation/#design),
[Kafka Transactions](https://kafka.apache.org/documentation/#transactions).

### 3.3. Outbox: убрать dual write

**Зачем это знать.** Нужно одновременно записать бизнес-данные в БД и отправить событие в Kafka.
Два вызова не атомарны: один может упасть, данные разойдутся. Это **dual write**.

**Mental model.** Outbox — очередь в той же транзакции, что и бизнес-изменение. Relay забирает
строки через `FOR UPDATE SKIP LOCKED`, публикует и помечает опубликованными.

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
    id           bigserial primary key,
    topic        text not null,
    key          text not null,
    payload      jsonb not null,
    created_at   timestamptz not null default now(),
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

`SKIP LOCKED` позволяет запускать несколько relay-инстансов без одновременного взятия одной строки.
Публикация и обновление `published_at` не атомарны между БД и Kafka: при падении после публикации
событие уйдёт повторно — поэтому консьюмер всё равно должен быть идемпотентным.

**Worked example.** Relay на `database/sql`: пачка строк блокируется одной транзакцией, каждая
публикация идемпотентна по `id`. Пример собирается `go build` (только stdlib); в проекте тот же
цикл пишется на `pgx`, но порядок операций не меняется.

```go
// verified: go build
package main

import (
    "context"
    "database/sql"
    "fmt"
)

type outboxRow struct {
    ID      int64
    Topic   string
    Payload []byte
}

// publish must be idempotent: a crash between Publish and the UPDATE repeats the event.
func relay(ctx context.Context, db *sql.DB, publish func(context.Context, string, []byte) error) error {
    tx, err := db.BeginTx(ctx, nil)
    if err != nil {
        return err
    }
    defer tx.Rollback() // no-op after Commit

    rows, err := tx.QueryContext(ctx, `
        SELECT id, topic, payload
        FROM outbox
        WHERE published_at IS NULL
        ORDER BY id
        LIMIT 100
        FOR UPDATE SKIP LOCKED`)
    if err != nil {
        return err
    }

    var batch []outboxRow
    for rows.Next() {
        var r outboxRow
        if err := rows.Scan(&r.ID, &r.Topic, &r.Payload); err != nil {
            rows.Close()
            return err
        }
        batch = append(batch, r)
    }
    if err := rows.Err(); err != nil {
        rows.Close()
        return err
    }
    rows.Close()

    for _, r := range batch {
        if err := publish(ctx, r.Topic, r.Payload); err != nil {
            return fmt.Errorf("publish %d: %w", r.ID, err)
        }
        if _, err := tx.ExecContext(ctx,
            `UPDATE outbox SET published_at = now() WHERE id = $1`, r.ID); err != nil {
            return fmt.Errorf("mark %d: %w", r.ID, err)
        }
    }
    return tx.Commit()
}

func main() {}
```

Транзакция держит блокировку, пока идёт публикация. Для высокой нагрузки строки сначала
«забирают» отдельным `UPDATE ... RETURNING`, публикуют вне транзакции и помечают повторно.

**Trade-off.** Polling проще и нагляднее; CDC (Debezium) по WAL даёт near-real-time, но добавляет
инфраструктуру и схему. Outbox-таблицу нужно чистить/партиционировать, иначе она растёт быстрее
событий. Порядок публикации — по `id`, но при нескольких relay порядок между ними не гарантирован;
если порядок критичен, используйте один relay на ключ/партицию или keyed outbox.

**Failure modes.**

- `SELECT * FROM outbox` без `SKIP LOCKED` — два relay дублируют.
- Нет индекса по непубликованным — full scan.
- Outbox не чистится — bloat.
- Считают, что outbox даёт exactly-once сам по себе — нет, нужен идемпотентный консьюмер.

**Проверь себя.** Что такое dual write? Почему `SKIP LOCKED` не даёт exactly-once? Что произойдёт,
если relay упадёт после `Produce`, но до `UPDATE published_at`?

**Источники:** [Kafka Design](https://kafka.apache.org/documentation/#design),
[Debezium](https://debezium.io/documentation/).

### 3.4. Retry, DLQ и backpressure

**Зачем это знать.** Ошибки бывают временными и постоянными. Retry временной ошибки помогает;
retry «poison message» блокирует партицию. Backpressure защищает память, но не решает причину.

**Mental model.** Retry — усиление нагрузки; лицензия на него — идемпотентность. DLQ — не свалка,
а очередь с алертом и процедурой replay. Backpressure — сигнал «не успеваю», а не «ускорьтесь».

- **Retry** — только для временных ошибок (сеть, `5xx`, таймаут). Экспоненциальный backoff + jitter,
  лимит попыток и общего времени.
- **DLQ** — топик для сообщений, которые не удалось обработать после N попыток. DLQ без алерта
  и replay бесполезна.
- **Poison message** — сообщение, которое всегда валит консьюмер. После лимита — в DLQ и дальше.
- **Backpressure** — ограниченный буфер, батчи, `PollRecords(ctx, N)` в franz-go (в Java-клиенте —
  `max.poll.records`). Если консьюмер не успевает, lag растёт.
- **Batching** — меньше сетевых вызовов, но больше задержка; для платежей осторожно.

**Failure modes.**

- Бесконечный retry poison message — партиция встала.
- DLQ без алерта — сообщения копятся незаметно.
- `max.poll.interval.ms` меньше времени обработки — бесконечные ребалансы.
- Батч больше памяти — OOM.
- Retry неидемпотентной операции — дубли.

**Проверь себя.** Какие ошибки retry'ить? Зачем DLQ? Что такое backpressure? Почему
`PollRecords(ctx, N)` влияет на lag?

**Источники:** [Kafka Consumer](https://kafka.apache.org/documentation/#consumerconfigs),
[franz-go kgo](https://pkg.go.dev/github.com/twmb/franz-go/pkg/kgo#Client.PollRecords).

### 3.5. Redis: кэш, TTL, lock, rate limit

**Зачем это знать.** Redis ускоряет чтение и считает лимиты, но добавляет ещё одну систему, которая
может устареть, потерять данные или стать общим bottleneck.

**Mental model.** Cache-aside: читаем кэш → промах → БД → записываем с TTL. TTL с jitter, чтобы ключи
не истекали одновременно. `singleflight` схлопывает параллельные промахи по одному ключу.

**Инвалидация.** По ключу при записи; для агрегатов — короткий TTL. «Идеальный» кэш не нужен:
устаревание на несколько секунд обычно приемлемо. Для cache stampede — `singleflight`; для
penetration — negative cache; для avalanche — jitter.

**Distributed lock.** `SET key value NX PX ttl` + проверка владельца при удалении (Lua). Redlock
имеет известные ограничения при сетевых разделах; для денег он не заменяет транзакцию в БД.

**Rate limit.** Token bucket: средняя скорость + burst. В одном процессе — `golang.org/x/time/rate`.
В кластере — Redis + Lua: атомарно проверить и уменьшить счётчик. Ключ — user/IP/API-key;
ответ `429` с `Retry-After`.

**Failure modes.**

- Кэш без TTL — вечно устаревшие данные.
- TTL без jitter — лавина промахов.
- Lock без проверки владельца — удаление чужого lock'а.
- In-memory rate limit в кластере — лимит не общий.
- Redis как источник истины — потеря при eviction/restart.

**Проверь себя.** Что такое cache-aside? Зачем jitter? Почему Redlock не для денег? Чем token bucket
отличается от fixed window?

**Источники:** [Redis Docs](https://redis.io/docs/latest/),
[Redis distributed locks](https://redis.io/docs/latest/develop/use/patterns/distributed-locks/).

### 3.6. ClickHouse: аналитика без OLTP-боли

**Зачем это знать.** PostgreSQL — источник истины и OLTP; ClickHouse — аналитика на миллиардах строк.
Если перепутать роли, получите медленные отчёты или «потерянные» данные.

**Mental model.** ClickHouse — колоночная OLAP-БД. Она не заменяет PostgreSQL: нет OLTP-транзакций
и дешёвых построчных `UPDATE`, зато есть сжатие и скорость на больших агрегатах.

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

- `ORDER BY` — первичный ключ и главный фактор скорости; выбирайте под типовые фильтры.
- Партиционирование по месяцу помогает TTL и удалению старых данных.
- `LowCardinality(String)` для повторяющихся значений.
- Материализованные представления срабатывают на вставку и не обрабатывают уже лежащие данные —
  историю нужно перелить отдельно.
- Батчевые вставки обязательны: по одной строке — антипаттерн.

**Failure modes.**

- `ORDER BY` не под запросы — full scan.
- Вставка по одной строке — parts explosion.
- MV считают, что забэкфиллят историю — нет.
- ClickHouse используют как источник истины — нет транзакций.

**Проверь себя.** Чем ClickHouse отличается от PostgreSQL? Зачем `ORDER BY`? Что делает MV при
вставке? Почему батчи обязательны?

**Источники:** [ClickHouse Docs](https://clickhouse.com/docs).

### 3.7. Наблюдаемость пайплайна

**Зачем это знать.** Пайплайн ломается тихо: outbox растёт, lag увеличивается, DLQ наполняется.
Без метрик вы узнаете об этом от пользователей.

**Mental model.** Наблюдаемость пайплайна — три сигнала: lag, outbox, DLQ. Логи и трейсы помогают
найти конкретное событие, но не заменяют метрики.

Минимальные метрики:

- `ingest_requests_total{status}` — приём.
- `outbox_unpublished` (gauge) — relay не успевает.
- `kafka_consumer_lag{partition}` — главный сигнал отставания.
- `events_processed_total{consumer,status}`.
- `dlq_size` — сообщения, требующие человека.
- `processing_duration_seconds` (histogram).

Логи — структурные, с `event_id`, `consumer`, `partition`, `offset`. Трейс — по возможности,
с propagation через Kafka headers.

**Failure modes.**

- Нет алерта на lag/DLQ — инцидент замечают поздно.
- Lag смотрят только по одной партиции.
- Логи без `event_id` — нельзя найти событие.
- Метрики без label `consumer` — непонятно, кто отстаёт.

**Проверь себя.** Какие три сигнала главные? Что означает `outbox_unpublished`? Зачем `event_id`
в логах? Почему lag по партиции важнее общего?

**Источники:** [Prometheus Docs](https://prometheus.io/docs/),
[OpenTelemetry Go](https://pkg.go.dev/go.opentelemetry.io/otel).

### 3.8. Архитектура, trade-offs, ошибки

**Mental model.** Ingest API пишет в PostgreSQL (events + outbox) одной транзакцией; relay публикует
в Kafka; консьюмеры пишут агрегаты в PostgreSQL, сырые события — в ClickHouse, кэш — в Redis.

```text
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

**Частые ошибки.**

- Коммит offset до обработки → потеря событий.
- Дедупликация в памяти → дубли после рестарта.
- Outbox без индекса по непубликованным → full scan.
- `SELECT * FROM outbox` без `SKIP LOCKED` → два relay дублируют.
- Бесконечный retry poison message → партиция встала.
- Кэш без TTL → вечно устаревшие данные.
- Вставка в ClickHouse по одной строке.
- Нет алерта на consumer lag и DLQ.

**Проверь себя.** Где граница транзакции в ingest? Почему outbox не даёт exactly-once? Что
масштабировать при росте lag: партиции, консьюмеры или обработку? Где хранить агрегаты, а где сырые
события?

**Источники:** [Kafka Design](https://kafka.apache.org/documentation/#design),
[ClickHouse Docs](https://clickhouse.com/docs),
[Redis Docs](https://redis.io/docs/latest/).

### 3.9. Гарантии, ребаланс и транзакции

**Mental model.** Durability в Kafka — это кворум, а не «магия брокера». Запись надёжна настолько,
насколько её подтвердили реплики из ISR; порядок гарантирован только внутри партиции; exactly-once —
свойство всей цепочки.

**ISR и `acks`.** ISR (in-sync replicas) — реплики, которые успевают за лидером. `acks=all` ждёт
подтверждения от ISR с учётом `min.insync.replicas`; если ISR меньше минимума, запись отклоняется.

| `acks` | Что ждём | Риск |
|---|---|---|
| `0` | ничего | потеря при падении лидера |
| `1` | лидера | потеря при падении лидера до репликации |
| `all` | все ISR | выше latency, нужен `min.insync.replicas` |

**Idempotent producer.** `enable.idempotence=true`; клиент выставит `acks=all`, `retries>0` и
ограничит `max.in.flight.requests.per.connection<=5`. Это дедупликация в рамках producer session,
а не глобальная гарантия.

**Транзакции.** Для atomic write across partitions и offsets: `transactional.id`, `initTransactions`,
`beginTransaction`, `sendOffsetsToTransaction`, `commitTransaction`. Консьюмер с
`isolation.level=read_committed` не видит незакоммиченные записи. Exactly-once ограничен Kafka:
внешняя система всё равно должна быть идемпотентной.

**Ребаланс.** Eager-ребаланс останавливает всю группу; cooperative sticky перераспределяет
инкрементально. Static membership (`group.instance.id`) уменьшает ребалансы при рестартах.
`max.poll.interval.ms` ограничивает время между `poll`; превышение — ребаланс.

**Consumer lag.** Lag = log-end-offset - committed offset, по каждой партиции. Он растёт и при
медленной обработке, и при остановке консьюмера; смотрите на тренд, а не на одно число.

**Schema registry.** Контракты Avro/Protobuf/JSON Schema и режимы совместимости
(BACKWARD/FORWARD/FULL). Без registry изменение схемы ломает консьюмеров.

**Failure modes.**

- `acks=all` без `min.insync.replicas` — подтверждение от одного ISR.
- Idempotent producer выключен — дубли после retry.
- `max.poll.interval.ms` меньше времени обработки — бесконечные ребалансы.
- `read_committed` не включён — видны незакоммиченные записи.
- Lag смотрят только по одной партиции — «горячая» партиция остаётся незамеченной.
- Нет schema registry — несовместимое изменение ломает прод.

**Проверь себя.** Что гарантирует `acks=all`? Чем idempotent producer отличается от транзакции?
Почему cooperative rebalance лучше eager? Что означает lag по партиции? Где заканчивается
exactly-once?

**Источники:** [Kafka Design](https://kafka.apache.org/documentation/#design),
[Producer Configs](https://kafka.apache.org/documentation/#producerconfigs),
[Consumer Configs](https://kafka.apache.org/documentation/#consumerconfigs),
[Kafka Transactions](https://kafka.apache.org/documentation/#transactions).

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
