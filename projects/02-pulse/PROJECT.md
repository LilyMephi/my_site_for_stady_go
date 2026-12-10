# Проект 02 — Pulse: event-driven pipeline

> Часть курса «Middle Go». Миссия: [MISSION.md](../../MISSION.md).
> Брифинг: [урок 0002](../../lessons/0002-project-pulse.html).
> **Уровень:** middle · **Время:** 45–55 ч · **Предпосылки:** проект 01 (HTTP, SQL, Docker, тесты).
> **Стек:** Go 1.27 · PostgreSQL 19 (`pgx` v5.11) · Apache Kafka 4.x (KRaft, `franz-go` v1.x) · Redis 8.x · ClickHouse 26.11 LTS.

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
- [8. Что дальше](#8-что-дальше)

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

**Worked example.** Событие `user_id = 7` уходит в топик `events` с ключом `"7"`. Производитель
хеширует ключ (murmur2, тот же алгоритм, что в Java-клиенте), маскирует старший бит и берёт остаток
от деления на число партиций. Пока партиций не меняется, все события пользователя 7 попадают в одну
партицию и сохраняют порядок. Консьюмер группы читает её строго по offset: порядок виден внутри
партиции, но не между событиями разных пользователей.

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
эффект, но не записать факт обработки (или наоборот). `processed_events` тоже растёт, поэтому его
чистят или партиционируют по `processed_at`. Правило удержания: дедупликация живёт **не меньше**, чем
события в Kafka, иначе replay старого диапазона снова применит эффект:

```text
dedup_retention >= kafka_retention + safety_margin
```

Kafka хранит события 7 дней — держите `processed_events` 9–10 дней. Реализация — фоновая очистка
`delete from processed_events where processed_at < now() - interval '10 days'` плюс тест: после
очистки replay'ьте диапазон внутри Kafka-retention и проверьте, что агрегат не вырос. Этот тест падает,
если кто-то снизил retention дедупликации ниже окна Kafka.

**Граница exactly-once.** Kafka-транзакция покрывает запись в Kafka и offset, но не внешнюю БД,
HTTP или ClickHouse. Для внешней системы нужен идемпотентный приёмник или outbox.

**Worked example.** Цикл консьюмера на franz-go: `PollFetches` отдаёт пачку, `EachRecord` применяет
обработку, `CommitRecords` коммитит offset только успешно обработанных записей. `DisableAutoCommit`
отключает автокоммит — по умолчанию kgo раз в 5 секунд коммитит то, что уже отдано в `PollFetches`,
это тоже at-least-once, но грубее, чем нужно для ручного контроля.

```go
package main

import (
    "context"
    "log"

    "github.com/twmb/franz-go/pkg/kgo"
)

// process — бизнес-логика: агрегат + processed_events в одной транзакции БД.
func process(r *kgo.Record) error { return nil }

func consume(ctx context.Context, brokers []string, group, topic string) error {
    cl, err := kgo.NewClient(
        kgo.SeedBrokers(brokers...),
        kgo.ConsumerGroup(group),
        kgo.ConsumeTopics(topic),
        kgo.ConsumeResetOffset(kgo.NewOffset().AtEnd()), // auto.offset.reset: свежие события
        kgo.Balancers(kgo.CooperativeStickyBalancer()),
        kgo.DisableAutoCommit(), // коммитим только после успешной обработки
    )
    if err != nil {
        return err
    }
    defer cl.Close()

    for ctx.Err() == nil {
        fetches := cl.PollFetches(ctx)

        fetches.EachError(func(t string, p int32, err error) {
            log.Printf("fetch %s/%d: %v", t, p, err)
        })

        var toCommit []*kgo.Record
        fetches.EachPartition(func(p kgo.FetchTopicPartition) {
            var last *kgo.Record
            for _, r := range p.Records {
                if err := process(r); err != nil {
                    // offset в партиции монотонен: дальше не идём, иначе коммит
                    // более поздней записи «перепрыгнет» неудачную
                    log.Printf("process %s/%d@%d: %v", p.Topic, p.Partition, r.Offset, err)
                    break
                }
                last = r
            }
            if last != nil {
                toCommit = append(toCommit, last) // коммитим последнюю успешную в партиции
            }
        })
        if err := cl.CommitRecords(ctx, toCommit...); err != nil {
            log.Printf("commit: %v", err)
        }
    }
    return ctx.Err()
}
```

Коммит после обработки, а не до: если процесс упадёт между `process` и `CommitRecords`, offset не
закоммичен, событие перечитается — дубль, который гасит `processed_events`. Коммит считается по
партиции, а не по каждой записи: offset монотонен, и коммит более поздней записи подтвердил бы
неудачную. Поэтому цикл останавливается на первой ошибке в партиции, а коммитится последняя
успешная запись до неё. Обратите внимание на `ConsumeResetOffset(kgo.NewOffset().AtEnd())`:
в отличие от Java-клиента, где `auto.offset.reset` по умолчанию `latest`, kgo по умолчанию
начинает с начала партиции (`AtStart`). Без явного `AtEnd` свежий консьюмер перечитает всю историю
топика. При ребалансе регистрируют `OnPartitionsRevoked`, чтобы закоммитить незакоммиченную работу
до ухода партиции; строгий вариант — `BlockRebalanceOnPoll` + `AllowRebalance`, при котором
ребаланс ждёт окончания обработки пачки, но слишком долгая пачка рискует вышвырнуть воркера из
группы по session timeout.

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
    aggregate_id text not null,             -- partition key: id агрегата, порядок по сущности
    payload      jsonb not null,
    created_at   timestamptz not null default now(),
    available_at timestamptz not null default now(),  -- следующий разрешённый момент публикации
    attempts     int not null default 0,
    last_error   text,
    locked_at    timestamptz,                -- NULL = никем не занята
    published_at timestamptz
);

create index outbox_unpublished_idx on outbox (id) where published_at is null;
```

Relay:

```sql
select id, topic, aggregate_id, payload, attempts
from outbox
where published_at is null
  and available_at <= now()
  and (locked_at is null or locked_at < now() - interval '5 minutes')
order by id
limit 100
for update skip locked;
```

`SKIP LOCKED` позволяет запускать несколько relay-инстансов без одновременного взятия одной строки.
Публикация и обновление `published_at` не атомарны между БД и Kafka: при падении после публикации
событие уйдёт повторно — поэтому консьюмер всё равно должен быть идемпотентным. `available_at`
реализует backoff после ошибки, а `locked_at` — возврат зависших строк: если relay умер, не сняв
блокировку, через 5 минут строку подхватит другой инстанс.

**Worked example.** Relay на `pgx` + `franz-go` в две фазы: сначала атомарно «захватить» пачку
(`UPDATE ... RETURNING` с `SKIP LOCKED`) и закоммитить, потом публиковать уже вне транзакции. Так
соединение с БД не держится на время сетевых вызовов к брокеру, а `locked_at` остаётся видимым
другим relay. Каждая публикация идёт с ключом. Пример — иллюстрация на внешних пакетах, поэтому
без метки `verified`.

```go
package main

import (
    "context"
    "fmt"

    "github.com/jackc/pgx/v5"
    "github.com/jackc/pgx/v5/pgxpool"
    "github.com/twmb/franz-go/pkg/kgo"
)

type outboxRow struct {
    ID          int64
    Topic       string
    AggregateID string
    Payload     []byte
    Attempts    int
}

func backoffSeconds(attempts int) int {
    if attempts > 8 { // 2^8 = 256s, дальше не растём
        attempts = 8
    }
    return 1 << attempts // 1s, 2s, 4s, ... 256s
}

// claim одной командой помечает пачку: locked_at делает строки невидимыми для других relay.
func claim(ctx context.Context, db *pgxpool.Pool, limit int) ([]outboxRow, error) {
    rows, err := db.Query(ctx, `
        update outbox
        set locked_at = now()
        where id in (
            select id from outbox
            where published_at is null
              and available_at <= now()
              and (locked_at is null or locked_at < now() - interval '5 minutes')
            order by id
            limit $1
            for update skip locked
        )
        returning id, topic, aggregate_id, payload, attempts`, limit)
    if err != nil {
        return nil, err
    }
    return pgx.CollectRows(rows, func(row pgx.CollectableRow) (outboxRow, error) {
        var r outboxRow
        err := row.Scan(&r.ID, &r.Topic, &r.AggregateID, &r.Payload, &r.Attempts)
        return r, err
    })
}

// relay публикует захваченную пачку и помечает результат: published_at или backoff.
func relay(ctx context.Context, db *pgxpool.Pool, producer *kgo.Client) error {
    batch, err := claim(ctx, db, 100)
    if err != nil {
        return err
    }

    for _, r := range batch {
        rec := &kgo.Record{Topic: r.Topic, Key: []byte(r.AggregateID), Value: r.Payload}
        if err := producer.ProduceSync(ctx, rec).FirstErr(); err != nil {
            // временная ошибка: backoff, снять блокировку, вернуться позже
            _, _ = db.Exec(ctx, `
                update outbox
                set attempts = attempts + 1,
                    last_error = $2,
                    available_at = now() + make_interval(secs => $3),
                    locked_at = null
                where id = $1`,
                r.ID, err.Error(), backoffSeconds(r.Attempts+1))
            continue
        }

        if _, err := db.Exec(ctx,
            `update outbox set published_at = now(), locked_at = null where id = $1`, r.ID); err != nil {
            return fmt.Errorf("mark %d: %w", r.ID, err)
        }
    }
    return nil
}

func main() {}
```

`ProduceSync` ждёт подтверждения от брокера и сам повторяет временные ошибки сети; если он вернул
ошибку, строка снимает блокировку и ждёт `available_at`. Ключ `[]byte(r.AggregateID)` попадает в
partitioner и стабильно определяет партицию, поэтому порядок по агрегату сохраняется. Если relay
умрёт между публикацией и `UPDATE published_at`, строка вернётся через 5 минут и уйдёт повторно —
это at-least-once, и его закрывает идемпотентный консьюмер из §3.2. Обратная сторона двух фаз:
между `claim` и публикацией строки помечены `locked_at`, поэтому `claim` не должен быть больше
пачки, которую процесс успевает обработать за lease.

**Trade-off.** Polling проще и нагляднее; CDC (Debezium) по WAL даёт near-real-time, но добавляет
инфраструктуру и схему. Outbox-таблицу нужно чистить/партиционировать, иначе она растёт быстрее
событий. `aggregate_id` — это и partition key, и identity агрегата: для событий уровня «пользователь»
там лежит `user_id`. Имя колонки совпадает с канонической схемой из раздела PostgreSQL, поэтому
релей можно переиспользовать без маппинга. Порядок публикации — по `id`, но при нескольких relay
порядок между ними не гарантирован; если порядок критичен, используйте один relay на ключ/партицию
или keyed outbox.

**Failure modes.**

- `SELECT * FROM outbox` без `SKIP LOCKED` — два relay дублируют.
- Нет индекса по непубликованным — full scan.
- `aggregate_id` потерян в `SELECT` или `Record` — публикация без ключа, порядок по агрегату ломается.
- Нет `available_at`/`locked_at` — poison-строка навсегда блокирует relay или зависшие строки не возвращаются.
- Outbox не чистится — bloat.
- Считают, что outbox даёт exactly-once сам по себе — нет, нужен идемпотентный консьюмер.

**Проверь себя.** Что такое dual write? Почему `SKIP LOCKED` не даёт exactly-once? Что произойдёт,
если relay упадёт после `Produce`, но до `UPDATE published_at`? Зачем `available_at` и `locked_at`?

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

**Worked example.** Экспоненциальный backoff с jitter и увод в DLQ после лимита. Упрощение: реальный
цикл держит попытки и лимит времени на запись, а не считает попытки глобально.

```go
package main

import (
    "context"
    "math/rand"
    "time"

    "github.com/twmb/franz-go/pkg/kgo"
)

const maxAttempts = 5

// backoff — экспоненциальная задержка с jitter: 2^n секунд ± случайная половина.
func backoff(attempt int) time.Duration {
    base := time.Duration(1<<attempt) * time.Second
    jitter := time.Duration(rand.Int63n(int64(base / 2)))
    return base + jitter
}

// route решает судьбу записи: применить, отложить или увести в DLQ после maxAttempts.
func route(ctx context.Context, r *kgo.Record, attempts int, producer *kgo.Client) {
    if process(r) == nil {
        return
    }
    if attempts >= maxAttempts {
        dlq := &kgo.Record{Topic: "events-dlq", Key: r.Key, Value: r.Value}
        _ = producer.ProduceSync(ctx, dlq).FirstErr()
    }
}
```

**Replay из DLQ.** Процедура: 1) найдите и исправьте причину poison-сообщения (схема, валидация);
2) остановите штатного консьюмера или replay'ьте отдельной consumer group; 3) переложите записи DLQ
обратно в `events` с тем же ключом, сохраняя порядок; 4) идемпотентный консьюмер поглотит дубли через
`processed_events`; 5) после replay проверьте, что `dlq_size == 0`, а lag вернулся к норме. Replay
безопасен только при выполнении правила §3.2: dedup-retention не короче Kafka-retention, иначе
обработанные события применятся повторно.

**Failure modes.**

- Бесконечный retry poison message — партиция встала.
- DLQ без алерта — сообщения копятся незаметно.
- Обработка пачки дольше session timeout — воркер вышвырнут из группы, ребаланс, дубли.
- Батч больше памяти — OOM.
- Retry неидемпотентной операции — дубли.
- Replay из DLQ без проверки dedup-retention — повторное применение старых событий.

**Проверь себя.** Какие ошибки retry'ить? Зачем DLQ? Что такое backpressure? Почему
`PollRecords(ctx, N)` влияет на lag? Что может пойти не так при replay из DLQ?

**Источники:** [Kafka Consumer](https://kafka.apache.org/documentation/#consumerconfigs),
[franz-go kgo](https://pkg.go.dev/github.com/twmb/franz-go/pkg/kgo#Client.PollRecords).

### 3.5. Redis: кэш, TTL, lock, rate limit

**Зачем это знать.** Redis ускоряет чтение и считает лимиты, но добавляет ещё одну систему, которая
может устареть, потерять данные или стать общим bottleneck.

**Mental model.** Cache-aside: читаем кэш → промах → БД → записываем с TTL. TTL с jitter, чтобы ключи
не истекали одновременно. `singleflight` схлопывает параллельные промахи по одному ключу.

**Инвалидация.** По ключу при записи; для агрегатов — короткий TTL. «Идеальный» кэш не нужен:
устаревание на несколько секунд обычно приемлемо. Три типовых отказа кэша лечатся по-разному:
**cache stampede** — десятки потоков одновременно бьют в БД после промаха по горячему ключу, лечится
`singleflight` (схлопывает параллельные запросы одного ключа в один); **cache penetration** — запросы
на несуществующие ключи каждый раз доходят до БД, лечится negative cache (короткий TTL на «ключа нет»);
**cache avalanche** — массовое истечение TTL одновременно, лечится jitter (разброс TTL).

**Distributed lock.** Для короткого взаимного исключения (несколько секунд) — `SET key token NX PX ttl`,
а при удалении сверяйте владельца Lua-скриптом, чтобы не снять чужой lock. Redlock имеет известные
ограничения при сетевых разделах и для денег не заменяет транзакцию в БД. Для фоновой задачи, которая
может работать **дольше TTL**, проверка владельца при удалении уже не защищает: lock истёк, второй
воркер взял задачу, а первый всё ещё пишет. Здесь нужен fencing-механизм — DB-lease с compare-and-swap:

```sql
create table background_jobs (
    id           bigint primary key,
    payload      jsonb not null,
    locked_until timestamptz,
    locked_by    text,
    version      bigint not null default 0
);

-- взять задачу атомарно: только если свободна или истёк lease
update background_jobs
set locked_by = $1, locked_until = now() + interval '30 seconds', version = version + 1
where id = $2 and (locked_until is null or locked_until < now())
returning version;
```

Воркер берёт задачу этим `UPDATE ... RETURNING`: если строк нет — задачу уже взял другой. Пока работает,
он продлевает lease (`update ... where id=$2 and locked_by=$1 and version=$3`); если 0 строк обновлено —
lease перехвачен, и текущий воркер обязан остановиться. `version` — монотонный fencing token: каждый
перехват увеличивает его, поэтому устаревший воркер не может «продлить» чужой lease. Гарантию
M4-acceptance «два воркера не берут одну задачу» даёт условный `UPDATE`, а не Lua при удалении.

**Rate limit.** Token bucket: средняя скорость + burst. В одном процессе — `golang.org/x/time/rate`.
В кластере — Redis + Lua: атомарно проверить и уменьшить счётчик. Ключ — user/IP/API-key;
ответ `429` с `Retry-After`.

**Failure modes.**

- Кэш без TTL — вечно устаревшие данные.
- TTL без jitter — лавина промахов.
- Lock без проверки владельца — удаление чужого lock'а.
- Фоновая задача дольше TTL lock'а — два исполнителя пишут одновременно.
- In-memory rate limit в кластере — лимит не общий.
- Redis как источник истины — потеря при eviction/restart.

**Trade-off.** Redis-lock дёшев и годится для коротких секций; DB-lease требует таблицы и heartbeat,
но переживает перехват и даёт fencing token. Если задача умеет идемпотентно завершаться, можно было бы
обойтись at-least-once без строгого fencing — но acceptance M4 требует «не берут одну задачу».

**Проверь себя.** Что такое cache-aside? Зачем jitter? Чем stampede отличается от penetration?
Почему проверка владельца при удалении не защищает задачу дольше TTL? Чем token bucket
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

**Дедупликация.** ClickHouse не гарантирует уникальность при вставке. Для аналитики хватает
`ReplacingMergeTree`: `event_id` в `ORDER BY` плюс версия (или `is_deleted`), и при слиянии parts
остаётся последняя версия строки. До слияния дубли видны в запросах, поэтому в отчётах либо ждут
слияния, либо берут `argMax(...)`. Это «со временем», а не гарантия записи: источником истины остаётся
`processed_events` из §3.2.

**TTL.** `TTL occurred_at + INTERVAL 90 DAY` на колонке или всей таблице — ClickHouse сам выбрасывает
старые parts. Это дешевле ручного `DELETE`, который в MergeTree дорог.

**Worked example.** Батч из нескольких строк одной вставкой; в Go буферизуйте события и сбрасывайте
пачку по числу строк или по таймеру, что наступит раньше:

```sql
insert into events_raw (event_id, event_type, user_id, occurred_at, payload) values
    ('<uuid>', 'page_view', 7, '2026-12-10 09:00:00', '{"path":"/"}'),
    ('<uuid>', 'purchase',  7, '2026-12-10 09:05:00', '{"amount":1999}');
```

```go
// sink копит события и сбрасывает батчем: по числу строк или по таймеру.
type sink struct {
    buf     []event
    maxRows int
}

func (s *sink) add(e event) {
    s.buf = append(s.buf, e)
    if len(s.buf) >= s.maxRows {
        s.flush()
    }
}

func (s *sink) flush() { insertBatch(s.buf); s.buf = s.buf[:0] }
```

Таймерную ветку (`ticker`, при тике — `flush`) добавьте рядом; обе ветки должны быть безопасны для
конкурентного вызова из одного консьюмера.

**Trade-off.** `ReplacingMergeTree` дёшев, но дубли видны до слияния; точный дедуп стоил бы дорогих
`FINAL`-запросов. Для сырых событий Pulse выбирает eventual-дедуп: точность агрегатов обеспечивает
PostgreSQL-агрегатор, ClickHouse отвечает за скорость на больших объёмах.

**Failure modes.**

- `ORDER BY` не под запросы — full scan.
- Вставка по одной строке — parts explosion.
- MV считают, что забэкфиллят историю — нет.
- ClickHouse используют как источник истины — нет транзакций.
- Полагаются на `ReplacingMergeTree` как на мгновенный дедуп — дубли видны до слияния.

**Проверь себя.** Чем ClickHouse отличается от PostgreSQL? Зачем `ORDER BY`? Что делает MV при
вставке? Почему батчи обязательны? Почему дедуп в ClickHouse — «со временем», а не гарантия?

**Источники:** [ClickHouse Docs](https://clickhouse.com/docs).

### 3.7. Наблюдаемость пайплайна

**Зачем это знать.** Пайплайн ломается тихо: outbox растёт, lag увеличивается, DLQ наполняется.
Без метрик вы узнаете об этом от пользователей.

**Mental model.** Наблюдаемость пайплайна — три сигнала: lag, outbox, DLQ. Логи и трейсы помогают
найти конкретное событие, но не заменяют метрики.

Минимальные метрики (тип в скобках):

- `ingest_events_total{status}` (counter) — приём; `status` различает `201` и `4xx/5xx`.
- `outbox_unpublished` (gauge) — relay не успевает; растёт — значит relay отстаёт от ingest.
- `kafka_consumer_lag{partition,consumer_group}` (gauge) — главный сигнал отставания.
- `events_processed_total{consumer,status}` (counter) — `status` = `ok` / `dlq` / `error`.
- `dlq_size` (gauge) — сообщения, требующие человека.
- `processing_duration_seconds` (histogram) — задержка обработки по стадиям.

Counter растёт монотонно (его не «сбрасывают»), gauge показывает текущее значение, histogram считает
квантили. Lag — это gauge: он и растёт, и падает. Два алерта, без которых пайплайн «слепой»: рост
`kafka_consumer_lag` выше порога дольше X минут (например, `sum by (partition) (kafka_consumer_lag) > 1000
for 5m`) и `dlq_size > 0` (любое сообщение в DLQ — инцидент, а не фон).

Логи — структурные, с `event_id`, `consumer`, `partition`, `offset`. Трейс — по возможности,
с propagation через Kafka headers.

**Интеграционные тесты.** Юнит-тесты не ловят рассинхрон схемы Kafka и ClickHouse. M5 поднимает
testcontainers: реальные Kafka, Redis и ClickHouse в контейнере, тест прогоняет `produce → consume →
assert`, рестарт консьюмера (`kill` контейнера) и доказательство идемпотентности. Это тот же приём,
что testcontainers для PostgreSQL в главе 01, но на брокере и OLAP-хранилище.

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

**Настройки для Pulse.**

| Настройка | Значение Pulse | kgo / зачем |
|---|---|---|
| Партиции `events` | 6 | верхняя граница параллелизма консьюмеров |
| Replication factor | 3 | пережить потерю одного брокера |
| `min.insync.replicas` | 2 | при `acks=all` запись ждёт минимум 2 реплики |
| `acks` | `all` | `kgo.RequiredAcks(kgo.AllISRAcks())` |
| Compression | `zstd` | меньше сеть/диск, цена — CPU |
| Linger | 5–10 мс | `kgo.ProducerLinger` — батчинг без заметной задержки |
| `max.poll.records` | — | `client.PollRecords(ctx, N)`; в kgo нет прямого флага |
| `max.poll.interval.ms` | — | в kgo аналога нет: heartbeats шлёт фоновая горутина |
| `session.timeout.ms` | 45 с | `kgo.SessionTimeout` — вышвырнуть мёртвого воркера |
| `heartbeat.interval.ms` | 3 с | `kgo.HeartbeatInterval` — не выше 1/3 session timeout |
| `auto.offset.reset` | `latest` | `kgo.ConsumeResetOffset(kgo.NewOffset().AtEnd())`; kgo по умолчанию — `AtStart` |

**Idempotent producer.** В Java-клиенте это `enable.idempotence=true` + `acks=all`; в franz-go
идемпотентная запись включена **по умолчанию**, чтобы выключить — `kgo.DisableIdempotentWrite()`.
Производитель добавляет sequence number, брокер отбрасывает повторно переданные записи в рамках
producer session. Это дедупликация на уровне записи, а не глобальная гарантия: она не спасает, если
приложение само дважды публикует одно событие.

**Транзакции.** Java-концепты переводятся в franz-go так:

| Java-клиент | franz-go (`kgo`) |
|---|---|
| `enable.idempotence=true` | по умолчанию; `DisableIdempotentWrite()` выключает |
| `acks=all` | `RequiredAcks(kgo.AllISRAcks())` |
| `transactional.id` | `kgo.TransactionalID("...")` |
| `initTransactions` + `beginTransaction` | `client.BeginTransaction()` |
| `sendOffsetsToTransaction` + `commitTransaction` | `client.EndTransaction(ctx, kgo.TryCommit)` |
| `isolation.level=read_committed` | `kgo.FetchIsolationLevel(kgo.ReadCommitted())` |
| consume-transform-produce (EOS) | `kgo.NewGroupTransactSession(...)` |
| `max.poll.records` | `client.PollRecords(ctx, N)` |

Транзакция даёт атомарность между записью в топики и коммитом offset, но не покрывает внешнюю БД,
HTTP или ClickHouse. Exactly-once ограничен Kafka: внешняя система всё равно должна быть идемпотентной.
В Pulse транзакции не нужны: достаточно идемпотентного producer (§3.2 дедуплицирует эффект), а
`GroupTransactSession` оставлен как опция для сценария «консьюмер пишет результат и коммитит offset
атомарно».

**Ребаланс.** Eager-ребаланс останавливает всю группу; cooperative sticky перераспределяет
инкрементально, не останавливая обработку (kgo: `Balancers(kgo.CooperativeStickyBalancer())`, он же
по умолчанию). Static membership (`kgo.InstanceID(id)`, в Java — `group.instance.id`) уменьшает
ребалансы при рестартах. В отличие от Java-клиента, у kgo нет `max.poll.interval.ms`: сердечные удары
шлёт фоновая горутина, поэтому долгая обработка записи сама по себе не вышвыривает воркера из группы.
Строгий контроль — `BlockRebalanceOnPoll` + `AllowRebalance`: ребаланс ждёт окончания пачки, но слишком
долгая пачка рискует превысить `SessionTimeout`, и воркера вышвырнут уже по таймауту сессии.

**Consumer lag.** Lag = log-end-offset - committed offset, по каждой партиции. Он растёт и при
медленной обработке, и при остановке консьюмера; смотрите на тренд, а не на одно число.

**Schema registry.** Контракты Avro/Protobuf/JSON Schema и режимы совместимости
(BACKWARD/FORWARD/FULL). Registry валидирует схему на границе и не даёт закоммитить несовместимое
изменение: продюсер пишет v2, старый консьюмер читает v1 — при BACKWARD-совместимости это работает.
На старте Pulse можно обойтись JSON без registry, но для событий с контрактом Protobuf добавьте
проверку совместимости в CI (тот же приём, что `buf breaking` в главе 03): пайплайн ломается, если
новая версия схемы не BACKWARD-совместима с задеплоенной.

**Failure modes.**

- `acks=all` без `min.insync.replicas` — подтверждение от одного ISR.
- `DisableIdempotentWrite()` — дубли после retry.
- Обработка пачки дольше `SessionTimeout` (при `BlockRebalanceOnPoll`) — воркер вышвырнут, ребаланс.
- Не задан `FetchIsolationLevel(ReadCommitted())` при чтении транзакционных записей — видны незакоммиченные.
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

- [ ] `docker-compose`: Apache Kafka (KRaft), PostgreSQL, Redis, ClickHouse.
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

- [ ] Poll outbox с `FOR UPDATE SKIP LOCKED` (фильтр по `available_at` и `locked_at`).
- [ ] Публикация с ключом `user_id`, `acks=all`, идемпотентный producer.
- [ ] Backoff после ошибки (`attempts`, `last_error`, `available_at`).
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
- [ ] Distributed lock для фоновой задачи — DB-lease (`locked_until`, `locked_by`, `version`) с heartbeat.
- [ ] Эндпоинт `GET /v1/stats/top?window=1d`.

**Acceptance:** при 100 параллельных промахах по одному ключу в БД уходит один запрос; лимит возвращает 429;
два воркера не берут одну и ту же фоновую задачу.

### M5. Наблюдаемость и тесты — 8 ч

- [ ] Prometheus-метрики: ingest, lag, processed, DLQ, duration.
- [ ] Интеграционные тесты с testcontainers (Postgres, Kafka, Redis, ClickHouse).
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
- Почему `processed_events` нельзя чистить раньше, чем Kafka удалит события?
- Чем fencing token лучше проверки владельца lock'а?

## 7. Источники

- [Kafka Documentation](https://kafka.apache.org/documentation/) · [Kafka: Design](https://kafka.apache.org/documentation/#design)
- [Kafka Producer Configs](https://kafka.apache.org/documentation/#producerconfigs) · [Kafka Transactions](https://kafka.apache.org/documentation/#transactions)
- [franz-go](https://github.com/twmb/franz-go) · [kgo API](https://pkg.go.dev/github.com/twmb/franz-go/pkg/kgo)
- [Debezium](https://debezium.io/documentation/) · [Designing Data-Intensive Applications](https://dataintensive.net/)
- [Redis Docs](https://redis.io/docs/latest/) · [Redis distributed locks](https://redis.io/docs/latest/develop/use/patterns/distributed-locks/)
- [ClickHouse Docs](https://clickhouse.com/docs)
- [Prometheus Docs](https://prometheus.io/docs/) · [OpenTelemetry Go](https://pkg.go.dev/go.opentelemetry.io/otel)
- [testcontainers-go](https://golang.testcontainers.org/)

## 8. Что дальше

- **Вы уже умеете:** передавать событие из БД в Kafka без dual write, держать порядок по ключу,
  делать консьюмер идемпотентным, чинить lag и DLQ, кэшировать чтение и считать лимиты.
- **Глава 03 добавляет:** синхронный контракт (protobuf/gRPC) вместо событий, несколько сервисов,
  деплой в Kubernetes с Helm, дедлайны, OTel и circuit breaker.
- **Возьмите с собой:** Docker/CI, дисциплину идемпотентности, request ID и метрики, структуру
  `cmd/`/`internal/`, подход к интеграционным тестам.
- **Не переносите:** Kafka, Redis и ClickHouse — в главе 03 их нет. Если вы пропустили 02, для 03
  достаточно главы 01 плюс Docker/HTTP/SQL: события не нужны.
- **Почему это логично:** Pulse показал асинхронный обмен через брокер; Mesh добавляет
  синхронный контракт между сервисами и эксплуатацию в кластере — следующий шаг той же линии
  «сервис → несколько сервисов».
- **Проверьте перед стартом:** `docker compose up -d` в Pulse, зелёный `go test -race ./...`,
  `kubectl version --client`, `kind version`, `buf --version`.
