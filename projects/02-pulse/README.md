# Pulse

Event-driven product analytics pipeline: HTTP ingest → outbox → Kafka → aggregates in PostgreSQL + raw events
in ClickHouse, cache in Redis.

## Running

```bash
make up          # Redpanda, PostgreSQL, Redis, ClickHouse
make topics      # create events and events-dlq
make run-ingest
make run-relay
make run-aggregator
make demo        # send 100 events
```

## Documentation

- **[PROJECT.md](./PROJECT.md)** — Kafka, outbox, Redis, ClickHouse theory and milestone plan.
- **[theory.html](./theory.html)** — the same theory as a standalone site: navigation, syntax highlighting, "copy code" button.
- [Project briefing](../../lessons/0002-project-pulse.html) — lesson with quiz.
- [Stack map](../../reference/stack-map.html) — where Kafka and ClickHouse fit in market requirements.

## Stack

Go · Kafka (Redpanda) · PostgreSQL · Redis · ClickHouse · Prometheus · testcontainers · Docker.

## Status

- [ ] M0. Infrastructure
- [ ] M1. Ingest API + outbox
- [ ] M2. Relay to Kafka
- [ ] M3. Consumers
- [ ] M4. Redis: cache and limits
- [ ] M5. Observability and tests
- [ ] M6. Documentation and defense

## Definition of Done

A consumer can be killed without losing events; redelivery does not duplicate aggregates; lag and DLQ are visible in metrics;
the full checklist is in [PROJECT.md §5](./PROJECT.md#5-definition-of-done).
