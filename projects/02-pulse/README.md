# Pulse

Event-driven pipeline продуктовой аналитики: HTTP ingest → outbox → Kafka → агрегаты в PostgreSQL + сырые события
в ClickHouse, кэш в Redis.

## Запуск

```bash
make up          # Redpanda, PostgreSQL, Redis, ClickHouse
make topics      # создать events и events-dlq
make run-ingest
make run-relay
make run-aggregator
make demo        # отправить 100 событий
```

## Документация

- **[PROJECT.md](./PROJECT.md)** — теория Kafka, outbox, Redis, ClickHouse и план по milestone'ам.
- **[theory.html](./theory.html)** — та же теория в виде отдельного сайта: навигация, подсветка кода, кнопка «скопировать код».
- [Брифинг проекта](../../lessons/0002-project-pulse.html) — урок с quiz.
- [Карта стека](../../reference/stack-map.html) — место Kafka и ClickHouse в требованиях рынка.

## Стек

Go · Kafka (Redpanda) · PostgreSQL · Redis · ClickHouse · Prometheus · testcontainers · Docker.

## Статус

- [ ] M0. Инфраструктура
- [ ] M1. Ingest API + outbox
- [ ] M2. Relay в Kafka
- [ ] M3. Консьюмеры
- [ ] M4. Redis: кэш и лимиты
- [ ] M5. Наблюдаемость и тесты
- [ ] M6. Документация и защита

## Definition of Done

Консьюмер можно убить без потери событий; повторная доставка не дублирует агрегаты; lag и DLQ видны в метриках;
полный чек-лист — в [PROJECT.md §5](./PROJECT.md#5-definition-of-done).
