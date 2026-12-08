# Research: Kafka и event-driven

**Дата:** 08.12.2026
**Проекты:** 02 (Pulse), 04 (outbox)
**Статус:** draft

## Вопросы

1. Что такое ISR и как `acks`/`min.insync.replicas` влияют на durability?
2. Когда включать idempotent producer и транзакции?
3. Как работает ребаланс и что такое cooperative sticky?
4. Что такое consumer lag и как его читать?
5. Где заканчивается exactly-once?

## Факты

- Kafka — распределённый **лог**: записи append-only, читаются по offset, порядок гарантирован только
  внутри партиции. Источник: [Kafka Design](https://kafka.apache.org/documentation/#design).
- **ISR** — реплики, которые успевают за лидером. `acks=all` ждёт подтверждения от всех ISR
  (с учётом `min.insync.replicas`). Если ISR меньше `min.insync.replicas`, запись отклоняется.
  Источник: [Kafka Design: Replication](https://kafka.apache.org/documentation/#replication).
- `acks=0` — не ждать; `acks=1` — ждать лидера; `acks=all` — ждать ISR.
  Источник: [Producer Configs](https://kafka.apache.org/documentation/#producerconfigs_acks).
- Idempotent producer: `enable.idempotence=true`, `acks=all`, `retries>0`,
  `max.in.flight.requests.per.connection<=5`; даёт дедупликацию на уровне producer session.
  Источник: [Producer Configs](https://kafka.apache.org/documentation/#producerconfigs_enable.idempotence).
- Транзакции: `transactional.id`, `initTransactions`, `beginTransaction`, `sendOffsetsToTransaction`,
  `commitTransaction`; консьюмер с `isolation.level=read_committed` не видит незакоммиченные записи.
  Источник: [Kafka Transactions](https://kafka.apache.org/documentation/#transactions).
- Exactly-once в Kafka ограничен транзакцией Kafka; для внешней системы нужен идемпотентный приёмник.
- Ребаланс: eager (stop-the-world) vs cooperative sticky (инкрементальный); static membership
  (`group.instance.id`) уменьшает ребалансы при рестартах. Источник:
  [Consumer Configs](https://kafka.apache.org/documentation/#consumerconfigs).
- `max.poll.interval.ms` — сколько консьюмер может не вызывать `poll`; превышение → ребаланс.
  `session.timeout.ms` — heartbeat timeout.
- **Consumer lag** = log-end-offset - committed offset; считается по партициям.
  Источник: [Kafka Consumer](https://kafka.apache.org/documentation/#consumerapi).
- Schema registry хранит контракты (Avro/Protobuf/JSON Schema) и проверяет совместимость.
  Источник: [Confluent Schema Registry](https://docs.confluent.io/platform/current/schema-registry/index.html).
- `PollRecords(ctx, N)` в franz-go ограничивает пачку; в Java-клиенте — `max.poll.records`.
  Источник: [franz-go kgo](https://pkg.go.dev/github.com/twmb/franz-go/pkg/kgo#Client.PollRecords).

## Mental models

- **Партиция — единица порядка и параллелизма.** Больше партиций — больше параллелизма, но больше
  overhead и меньше гибкости при изменении.
- **`acks` — компромисс durability vs latency.** `all` не бесплатен; без `min.insync.replicas`
  он не гарантирует запись в достаточное число реплик.
- **Exactly-once — свойство цепочки.** Kafka-транзакция + идемпотентный sink; иначе будет дубль.
- **Lag — не ошибка, а сигнал.** Он растёт и при медленной обработке, и при остановке консьюмера.

## Следствия для 02 Pulse

- Добавить в §3.2 ISR, `acks`, `min.insync.replicas`, idempotent producer, transactions.
- Добавить в §3.4 `PollRecords(ctx, N)` вместо «MaxPollRecords»; объяснить `max.poll.interval.ms`.
- Добавить ребаланс: eager vs cooperative, static membership.
- Добавить consumer lag и `read_committed`.
- Добавить schema registry и совместимость.

## Заблуждения

- «`acks=all` гарантирует exactly-once». Нет, только запись в ISR.
- «Idempotent producer решает дубли консьюмера». Нет, только producer session.
- «Kafka гарантирует порядок в топике». Нет, только в партиции.
- «Lag всегда означает, что консьюмер сломан». Нет, может быть медленная обработка.
- «`max.poll.records` — настройка franz-go». В franz-go это аргумент `PollRecords`.

## Источники

- [Kafka Documentation](https://kafka.apache.org/documentation/)
- [Kafka Design](https://kafka.apache.org/documentation/#design)
- [Producer Configs](https://kafka.apache.org/documentation/#producerconfigs)
- [Consumer Configs](https://kafka.apache.org/documentation/#consumerconfigs)
- [Kafka Transactions](https://kafka.apache.org/documentation/#transactions)
- [franz-go kgo](https://pkg.go.dev/github.com/twmb/franz-go/pkg/kgo)
- [Confluent Schema Registry](https://docs.confluent.io/platform/current/schema-registry/index.html)
