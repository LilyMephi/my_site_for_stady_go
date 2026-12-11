# Research notes: доказательная база курса

**Дата:** 08.12.2026
**Статус:** Phase 1 (P1), в работе.
**Правило:** только первоисточники — спецификации, официальная документация, исходники, RFC, papers.
Каждая заметка фиксирует: вопрос, факт, ссылку, следствия для проектов, заблуждения и открытые вопросы.

Заметки — не учебный текст. Они нужны, чтобы:
1. проверить утверждения перед переписыванием теории;
2. сохранить «было → стало → почему»;
3. не тащить в курс неподтверждённые числа и версии.

## Треки

| Файл | Тема | Проекты | Статус |
|---|---|---|---|
| `01-go-runtime.md` | Go, runtime, GC, память, context, errors, HTTP, SQL-пул | 01, 05 | applied to 01 |
| `02-http-api.md` | HTTP semantics, кэширование, идемпотентность, таймауты, безопасность | 01, 07 | applied to 01 |
| `03-postgresql.md` | MVCC, изоляция, блокировки, индексы, EXPLAIN, keyset, миграции | 01, 04 | applied to 01 |
| `04-kafka-events.md` | Kafka, outbox, доставка, ребаланс | 02 | applied to 02 |
| `05-grpc-k8s.md` | gRPC, protobuf, Kubernetes, операторы | 03, 06 | applied to 03/06 |
| `06-fintech-ledger.md` | Деньги, double-entry, сверка, антифрод | 04 | applied to 04 |
| `07-observability-sre.md` | SLO, метрики, трейсы, pprof, k6 | 05 | applied to 05 |
| `08-tls-pki-network.md` | TLS, PKI, mTLS, proxy, Linux, eBPF | 07 | applied to 07 |
| `09-rag-llm.md` | RAG, pgvector, hybrid search, eval | 08 | applied to 08 |
| `10-learning-career.md` | Retrieval practice, CEFR, интервью | все | applied to lessons/plan |
| `11-auth-jwt.md` | JWT, claims, HS256/RS256, refresh, отзыв | 01, 03, 07 | applied to 01 |
| `12-infra-ci.md` | Compose, PostgreSQL в контейнере, GitHub Actions | 01, 02, 04, 06 | applied to 01 |

## Учебные материалы

- [`postgresql/`](postgresql/README.md) — отдельный конспект-курс по PostgreSQL для Go-бэкенда:
  шесть блоков (SQL, DDL, транзакции, идемпотентность/outbox, производительность/MVCC, Go-стек),
  практика на учебной схеме, шпаргалка и проверенные первоисточники. Не заменяет research-заметку
  `03-postgresql.md`, а разворачивает её в упражнения.
- [HTML-раздел PostgreSQL](../../postgresql/index.html) — та же программа на сайте: навигация по
  блокам, трекер практики, поиск по шпаргалке и тест из 18 вопросов. Собирается
  `python3 scripts/build_postgresql.py`.

## Как обновлять

1. Найти первоисточник (спецификация, docs, source, RFC).
2. Записать факт и ссылку; если факт зависит от версии — указать версию и дату.
3. Добавить следствие для конкретного проекта.
4. Отметить, если утверждение — мнение или упрощение.
5. Обновить `RESOURCES.md` и `GLOSSARY.md`, если появился новый термин.
