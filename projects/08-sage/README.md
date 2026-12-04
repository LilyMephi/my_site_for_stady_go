# Sage

RAG-сервис по внутренней документации: ingestion, chunking, эмбеддинги, pgvector, hybrid search, генерация
с цитатами, eval и наблюдаемость. Capstone курса.

## Запуск

```bash
make up
make migrate
make ingest docs/
make ask q="Как настроить SSO?"
make eval          # recall@5, faithfulness
```

## Документация

- **[PROJECT.md](./PROJECT.md)** — теория RAG, pgvector, hybrid search, eval и план по milestone'ам.
- **[theory.html](./theory.html)** — та же теория в виде отдельного сайта: навигация, подсветка кода, кнопка «скопировать код».
- [Брифинг проекта](../../lessons/0008-project-sage.html) — урок с quiz.
- [Словарь](../../reference/glossary.html) — RAG, chunking, эмбеддинг.

## Стек

Go · PostgreSQL + pgvector · Kafka · ClickHouse · OpenTelemetry · Helm · Docker.

## Статус

- [ ] M0. Каркас
- [ ] M1. Ingestion и chunking
- [ ] M2. Эмбеддинги и индекс
- [ ] M3. Retrieval
- [ ] M4. Генерация
- [ ] M5. Eval и observability
- [ ] M6. Capstone-интеграция

## Definition of Done

Ingestion идемпотентен; hybrid search улучшает recall@5 на golden set; ответы с цитатами и refusal; есть SLO,
eval в CI и runbook. Полный чек-лист — в [PROJECT.md §5](./PROJECT.md#5-definition-of-done).
