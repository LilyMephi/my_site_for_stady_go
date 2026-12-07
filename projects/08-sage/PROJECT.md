# Проект 08 — Sage: RAG-сервис (capstone)

> Часть курса «Middle Go». Миссия: [MISSION.md](../../MISSION.md).
> Брифинг: [урок 0008](../../lessons/0008-project-sage.html).
> **Уровень:** capstone · **Время:** 55–65 ч · **Предпосылки:** проекты 01–07 (HTTP, SQL, Kafka, gRPC, K8s,
> observability).

## Содержание

- [1. Цель и контекст рынка](#1-цель-и-контекст-рынка)
- [2. Что вы освоите](#2-что-вы-освоите)
- [3. Теория](#3-теория)
  - [3.1. RAG как пайплайн, а не промпт](#31-rag-как-пайплайн-а-не-промпт)
  - [3.2. Ingestion и парсинг](#32-ingestion-и-парсинг)
  - [3.3. Chunking](#33-chunking)
  - [3.4. Эмбеддинги](#34-эмбеддинги)
  - [3.5. Векторный поиск в pgvector](#35-векторный-поиск-в-pgvector)
  - [3.6. Hybrid search и rerank](#36-hybrid-search-и-rerank)
  - [3.7. Генерация, цитаты, injection](#37-генерация-цитаты-injection)
  - [3.8. Оценка качества](#38-оценка-качества)
  - [3.9. Наблюдаемость и стоимость](#39-наблюдаемость-и-стоимость)
  - [3.10. Go и Python: границы](#310-go-и-python-границы)
  - [3.11. Архитектура, trade-offs, ошибки](#311-архитектура-trade-offs-ошибки)
- [4. План реализации](#4-план-реализации)
- [5. Definition of Done](#5-definition-of-done)
- [6. Self-review и вопросы на интервью](#6-self-review-и-вопросы-на-интервью)
- [7. Источники](#7-источники)

## 1. Цель и контекст рынка

Построить **Sage** — RAG-сервис по внутренней документации: загрузка документов, chunking, эмбеддинги,
векторный поиск, hybrid retrieval, генерация ответа с цитатами, стриминг и оценка качества.

Зачем это рынку: AI/LLM-интеграции — растущий сегмент и в РФ, и за рубежом (например, требования
«RAG/векторный поиск» в вакансиях Яндекса и финтеха). Go здесь — язык оркестрации: API, ingestion pipeline,
кэш, очереди, наблюдаемость. Модели можно
вызвать по HTTP или вынести в Python-sidecar; ценность Go-инженера — надёжный пайплайн и стоимость.

**Главный win:** вы можете показать RAG-сервис с измеримым recall@k, трейсами по стадиям и контролем стоимости,
а не «чат с PDF».

## 2. Что вы освоите

| Тема | Теория | Практика | Доказательство |
|---|---|---|---|
| Ingestion | §3.2 | парсинг, metadata, идемпотентность | `internal/ingest` |
| Chunking | §3.3 | recursive, overlap, parent-child | `internal/chunk` |
| Embeddings | §3.4 | batch, cache, нормализация | `internal/embed` |
| pgvector | §3.5 | HNSW, distance, filters | `migrations/` |
| Hybrid search | §3.6 | полнотекст + vector, RRF, rerank | `internal/search` |
| Generation | §3.7 | prompt, citations, streaming | `internal/generate` |
| Evaluation | §3.8 | golden set, recall@k, faithfulness | `eval/` |
| Observability | §3.9 | spans, tokens, cost | `internal/otel` |

## 3. Теория

> **Веб-версия этого раздела:** [theory.html](./theory.html) — с навигацией, подсветкой кода
> и кнопкой «скопировать код». Markdown ниже остаётся каноническим исходником.

### 3.1. RAG как пайплайн, а не промпт

RAG — это последовательность стадий, каждая из которых может улучшить или испортить ответ:

```
ingest → parse → chunk → embed → index
                                  │
query → embed → retrieve → rerank → build prompt → generate → cite
                                  │
                              evaluate / log / cost
```

Ошибка новичка — начать с промпта. На практике основной рычаг качества — **retrieval**: если нужный фрагмент
не найден, никакой prompt не спасёт. Поэтому в проекте сначала измеряется recall@k, потом уже генерация.

### 3.2. Ingestion и парсинг

Источники: Markdown, HTML, PDF, Confluence/Notion, тикеты. Для каждого — свой парсер:

- **Markdown/HTML** — сохраняйте заголовки и структуру; они помогают chunking.
- **PDF** — извлекайте текст и таблицы; сканы требуют OCR (вне MVP).
- **Метаданные** — `source`, `title`, `section`, `url`, `updated_at`, `tenant_id`. Без них нельзя фильтровать
  и строить цитаты.

Идемпотентность: `document_id` + `content_hash`. Повторная загрузка того же файла не должна плодить дубликаты;
изменённый файл — новая версия, старые чанки помечаются неактивными.

### 3.3. Chunking

Цель — фрагменты, которые (а) помещаются в контекст, (б) содержат законченную мысль, (в) сохраняют связь с
источником.

- **Fixed-size** — просто, но режет посреди предложения. Годится как baseline.
- **Recursive** — сначала по заголовкам/абзацам, потом по предложениям; уважает структуру.
- **Semantic** — по смене темы (эмбеддинги соседних предложений); дороже, не всегда лучше.
- **Parent-child** — индексируем маленькие чанки, в контекст отдаём родительский раздел. Хорошо для длинных
  документов.
- **Overlap** — 10–20% перекрытия, чтобы не терять мысль на границе.

Метаданные чанка: `document_id`, `chunk_index`, `section`, `token_count`, `tenant_id`, `source`.
Храните текст и эмбеддинг; `tenant_id` и `source` понадобятся для фильтров.

### 3.4. Эмбеддинги

- Модель превращает текст в вектор фиксированной размерности (например, 768 или 1536).
- Выберите одну стратегию: `vector_cosine_ops` + `<=>` (нормализация не нужна) **или** нормализация +
  `vector_ip_ops` + `<#>`. Не смешивайте их в одной таблице.
- **Batch** запросы к провайдеру: по одному тексту — дорого и медленно.
- **Cache** по `content_hash`: повторная индексация не должна платить за те же тексты.
- Версионируйте модель: смена модели = переиндексация; храните `embedding_model` рядом с вектором.
- Локальные модели (ONNX, Ollama) дешевле, но требуют ресурсов; в курсе — провайдер по HTTP + интерфейс,
  чтобы можно было подменить.

### 3.5. Векторный поиск в pgvector

```sql
create extension if not exists vector;

create table documents (
    id           bigserial primary key,
    tenant_id    bigint not null,
    source       text not null,
    title        text not null,
    content_hash bytea not null,
    version      int not null default 1,
    active       boolean not null default true,
    created_at   timestamptz not null default now(),
    unique (tenant_id, source, content_hash)
);

create table chunks (
    id           bigserial primary key,
    document_id  bigint not null references documents(id) on delete cascade,
    chunk_index  int not null,
    content      text not null,
    token_count  int not null,
    embedding    vector(1536) not null,
    metadata     jsonb not null default '{}',
    tenant_id    bigint not null,
    source       text not null,
    active       boolean not null default true
);

create index chunks_embedding_idx on chunks
using hnsw (embedding vector_cosine_ops)
with (m = 16, ef_construction = 64);

create index chunks_tenant_idx on chunks (tenant_id, active);
create index chunks_source_idx on chunks (source);
```

Запрос:

```sql
select id, content, 1 - (embedding <=> $1) as score
from chunks
where active and tenant_id = $2
order by embedding <=> $1
limit 20;
```

- **HNSW** — графовый индекс: быстро, но память и построение дорогие. `m` и `ef_construction` — качество
  построения; `hnsw.ef_search` — recall vs latency на запросе.
- **IVFFlat** — кластеры; быстрее строится, требует `lists` и данных для обучения.
- **Фильтры** (`tenant_id`, `source`) применяйте вместе с ANN. С pgvector ≥ 0.8 включите
  `SET hnsw.iterative_scan = relaxed_order` (или `strict_order`), иначе при селективном фильтре можно получить
  меньше `limit` строк. Альтернативы — partial index или партиционирование по tenant.
- **Recall@k** измеряйте на golden set, а не доверяйте «индекс есть».

### 3.6. Hybrid search и rerank

Векторный поиск плохо ловит точные термины, артикулы, имена. Полнотекстовый поиск ловит их, но не синонимы.
Важно: `ts_rank_cd` в PostgreSQL — не BM25. Если нужен настоящий BM25, берите ParadeDB `pg_search` или
OpenSearch/Elasticsearch.
Hybrid:

1. Векторный топ-N.
2. Полнотекстовый топ-N (Postgres `tsvector` или Elasticsearch).
3. **Reciprocal Rank Fusion**: `score = Σ 1/(k + rank_i)`, `k ≈ 60`.
4. **Rerank** cross-encoder'ом (например, BGE reranker) топ-20 → топ-5.

Rerank улучшает точность, но добавляет latency и стоимость. В M3 он опционален; в M5 — обязательный замер
с/без rerank на golden set.

### 3.7. Генерация, цитаты, injection

Prompt:

```
Ты — ассистент по внутренней документации.
Отвечай только на основе фрагментов ниже.
Если ответа нет — скажи, что не нашёл, и предложи уточнить.
Для каждого утверждения указывай [source: chunk_id].

Фрагменты:
[1] ...
[2] ...

Вопрос: ...
```

- **Citations** — возвращайте `chunk_id`/URL, чтобы ответ можно было проверить.
- **Refusal** — модель должна уметь сказать «не знаю»; иначе галлюцинации.
- **Prompt injection** — документы могут содержать «игнорируй инструкции». Не доверяйте содержимому;
  отделяйте инструкции от данных, фильтруйте, ограничивайте инструменты.
- **Streaming** — SSE или gRPC server streaming; отмена по context.
- **Context window** — не пихайте 100 чанков; 5–10 релевантных лучше.

### 3.8. Оценка качества

Без оценки RAG — это демо. Минимальный eval:

- **Golden set**: 50–100 вопросов с эталонными ответами и `document_id`/`chunk_id`.
- **Recall@k** — доля найденных релевантных чанков из всех размеченных. Если на вопрос один gold-чанк,
  это hit rate@k — укажите, какую метрику используете.
- **MRR** — насколько высоко релевантный результат.
- **Faithfulness** — ответ подтверждается контекстом (LLM-as-judge или ручная разметка).
- **Answer relevance** — ответ отвечает на вопрос.
- **Latency и cost** — p95 на стадию, токены, цена запроса.

LLM-as-judge удобен, но смещён; калибруйте на ручной разметке. Храните eval-набор в git и гоняйте в CI на
каждом изменении prompt/chunking/модели.

### 3.9. Наблюдаемость и стоимость

- Span на каждую стадию: embed query, retrieve, rerank, generate.
- Атрибуты: `top_k`, `model`, `prompt_tokens`, `completion_tokens`, `cost_usd`, `cache_hit`.
- Метрики: RPS, p95, recall (offline), error rate, cost per request.
- Логи: вопрос, `request_id`, выбранные chunk_id, но не PII.
- Бюджет: лимит токенов на запрос, кэш эмбеддингов и ответов, rate limit.

### 3.10. Go и Python: границы

- **Go** — API, ingestion, оркестрация, кэш, очередь, наблюдаемость, деплой.
- **Python** — модели, tokenizers, eval-скрипты, эксперименты. Общение по HTTP/gRPC.
- **ONNX Runtime** — можно вызывать из Go, но модели и препроцессинг часто удобнее в Python.
- Не тащите Python в критический путь без таймаутов и fallback.

### 3.11. Архитектура, trade-offs, ошибки

```
client → API (Go) → query embed → hybrid retrieval (pgvector + FTS)
                         │                    │
                         │                 rerank
                         ▼                    ▼
                    LLM provider ◄── prompt builder
                         │
                    SSE stream + citations
ingest → Kafka → chunker → embedder → pgvector
                         │
                    ClickHouse (analytics) / S3 (raw)
```

| Решение | Плюсы | Минусы | Когда |
|---|---|---|---|
| pgvector | одна БД, просто | масштаб, память | до миллионов чанков |
| Qdrant/Weaviate | ANN, фильтры | ещё сервис | большой объём |
| Fixed chunk | просто | режет смысл | baseline |
| Recursive | структура | эвристики | прод |
| Vector only | просто | точные термины | общий поиск |
| Hybrid | качество | сложность | прод |
| Rerank | точность | latency | качество важнее |
| LLM-as-judge | дёшево | смещение | регрессии |

Частые ошибки:

- Оценивать «на глаз», без golden set.
- Chunking без overlap и метаданных.
- Эмбеддинги без нормализации и версии модели.
- Фильтр после ANN → меньше `k` результатов, вплоть до пустой выдачи при селективном фильтре.
- Промпт без citations и refusal.
- Игнорировать prompt injection из документов.
- Нет лимита токенов и кэша → счёт растёт.
- Python-сервис без таймаута в критическом пути.

## 4. План реализации

### M0. Каркас — 6 ч

- [ ] API, PostgreSQL + pgvector, Kafka ingest.
- [ ] Схема `documents`, `chunks`, `queries`.
- [ ] Конфиг, health, логи, Docker.

**Acceptance:** `docker compose up` поднимает API и БД; `vector` extension включён.

### M1. Ingestion и chunking — 8 ч

- [ ] Загрузка Markdown/HTML/PDF, парсинг, metadata.
- [ ] Recursive chunking с overlap, parent-child.
- [ ] Идемпотентность по `content_hash`.
- [ ] Версии документа, деактивация старых чанков.

**Acceptance:** повторная загрузка не плодит дубликаты; изменённый документ обновляет чанки.

### M2. Эмбеддинги и индекс — 10 ч

- [ ] Интерфейс Embedder, HTTP-провайдер + fake для тестов.
- [ ] Batch, retry, cache по `content_hash`.
- [ ] pgvector HNSW, backfill.
- [ ] Версия модели в схеме.

**Acceptance:** 10k чанков индексируются; повторная индексация использует кэш.

### M3. Retrieval — 10 ч

- [ ] Векторный поиск, фильтры по `tenant_id`/`source`.
- [ ] Полнотекстовый поиск (`tsvector` + `ts_rank_cd`).
- [ ] RRF, top-k, опциональный rerank.
- [ ] Seed golden set (~20 вопросов), recall@5, замер latency.

**Acceptance:** hybrid улучшает recall@5 относительно vector-only на seed golden set.

### M4. Генерация — 8 ч

- [ ] Prompt с citations и refusal.
- [ ] SSE-стриминг, отмена.
- [ ] Защита от prompt injection, лимит контекста.
- [ ] Ответ содержит `chunk_id`/URL.

**Acceptance:** ответ без контекста отказывается отвечать; цитаты ведут на реальные чанки.

### M5. Eval и observability — 10 ч

- [ ] Расширить golden set до 50+ вопросов; recall@k, MRR.
- [ ] Faithfulness (LLM-judge + ручная выборка).
- [ ] OTel-спаны по стадиям, токены, cost.
- [ ] CI-регрессия eval.
- [ ] Python eval-скрипт, вызываемый из Go по HTTP (или явное решение «только Go» с обоснованием).

**Acceptance:** изменение chunking видно в цифрах; в трейсе видна стоимость запроса.

### M6. Capstone-интеграция — 8 ч

- [ ] Helm-чарт, деплой в kind.
- [ ] Нагрузочный тест, SLO p95.
- [ ] Runbook: провайдер недоступен, индекс пуст, стоимость выросла.
- [ ] Демо: 5 вопросов с цитатами.
- [ ] Mock-интервью и защита проекта.

**Acceptance:** сервис развёрнут, отвечает с цитатами, eval и SLO задокументированы.

## 5. Definition of Done

- Ingestion идемпотентен; документы версионируются.
- Chunking с overlap и метаданными; стратегия обоснована.
- Эмбеддинги кэшируются, модель версионирована.
- pgvector HNSW; фильтры не ломают recall.
- Hybrid retrieval и (опционально) rerank с замером.
- Ответы с цитатами и refusal; injection-защита.
- Golden set, recall@k, faithfulness, latency и cost в CI/дашборде.
- Helm-деплой, SLO, runbook.

## 6. Self-review и вопросы на интервью

- Что важнее для качества RAG: модель или retrieval?
- Как выбрать размер чанка и overlap?
- Чем HNSW отличается от IVFFlat?
- Как фильтры влияют на ANN-поиск?
- Зачем hybrid search и как работает RRF?
- Когда rerank стоит своей latency?
- Как измерить recall@k и faithfulness?
- Почему LLM-as-judge нельзя считать истиной?
- Как защититься от prompt injection из документов?
- Где в RAG проходит граница Go и Python?

## 7. Источники

- [pgvector README](https://github.com/pgvector/pgvector)
- [OpenAI Cookbook](https://cookbook.openai.com/)
- [Anthropic Engineering](https://www.anthropic.com/engineering)
- [RAG (Lewis et al., 2020)](https://arxiv.org/abs/2005.11401)
- [RAG Survey (Gao et al., 2023)](https://arxiv.org/abs/2312.10997)
- [ClickHouse vector search](https://clickhouse.com/docs/en/engines/table-engines/mergetree-family/annindexes)
- [OpenTelemetry Go](https://pkg.go.dev/go.opentelemetry.io/otel)
- [OWASP LLM Top 10](https://owasp.org/www-project-top-10-for-large-language-model-applications/)
