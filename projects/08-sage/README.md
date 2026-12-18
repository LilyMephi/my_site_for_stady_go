# Sage

A RAG service for internal documentation: ingestion, chunking, embeddings, pgvector, hybrid search,
generation with citations, eval, and observability. The course capstone.

## Getting started

```bash
make up
make migrate
make ingest docs/
make ask q="How do I configure SSO?"
make eval          # recall@5, faithfulness
```

## Documentation

- **[PROJECT.md](./PROJECT.md)** — RAG theory, pgvector, hybrid search, eval, and the milestone plan.
- **[theory.html](./theory.html)** — the same theory as a standalone site: navigation, code highlighting, and a "copy code" button.
- [Project briefing](../../lessons/0008-project-sage.html) — a lesson with a quiz.
- [Glossary](../../reference/glossary.html) — RAG, chunking, embedding.

## Stack

Go · PostgreSQL + pgvector · Kafka · ClickHouse · OpenTelemetry · Helm · Docker.

## Status

- [ ] M0. Skeleton
- [ ] M1. Ingestion and chunking
- [ ] M2. Embeddings and index
- [ ] M3. Retrieval
- [ ] M4. Generation
- [ ] M5. Eval and observability
- [ ] M6. Capstone integration

## Definition of Done

Ingestion is idempotent; hybrid search improves recall@5 on the golden set; answers include citations
and refusal; there is an SLO, eval in CI, and a runbook. The full checklist is in
[PROJECT.md §5](./PROJECT.md#5-definition-of-done).
