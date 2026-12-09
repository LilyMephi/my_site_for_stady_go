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
  - [3.12. Eval RAG: метрики и подводные камни](#312-eval-rag-метрики-и-подводные-камни)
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
> и печатной вёрсткой. Markdown ниже остаётся каноническим исходником.

### 3.1. RAG как пайплайн, а не промпт

**Зачем это знать.** RAG — не «добавить документы в prompt». Это пайплайн, где ошибка на любой стадии
ухудшает ответ. Главный рычаг качества — retrieval.

**Mental model.** RAG — воронка: ingest → parse → chunk → embed → index; query → embed → retrieve →
rerank → prompt → generate → cite. Если нужный фрагмент не найден, prompt не спасёт.

```text
ingest → parse → chunk → embed → index
                                  │
query → embed → retrieve → rerank → build prompt → generate → cite
                                  │
                              evaluate / log / cost
```

**Механика.** Сначала измеряется recall@k на golden set, потом генерация. Ошибка новичка — начать
с промпта и «починить» им плохой retrieval.

**Failure modes.**

- Оценивают «на глаз» — нет baseline.
- Начинают с prompt, а не retrieval.
- Нет golden set — нельзя сравнить.

**Проверь себя.** Где главный рычаг качества? Почему prompt не спасёт? Что измерять первым?

**Источники:** [RAG paper](https://arxiv.org/abs/2005.11401),
[RAG Survey](https://arxiv.org/abs/2312.10997).

### 3.2. Ingestion и парсинг

**Зачем это знать.** Мусор на входе даёт мусор на выходе. Без metadata нельзя фильтровать и строить
цитаты; без идемпотентности — дубликаты.

**Mental model.** Ingestion — это нормализация источников в документы с metadata и версиями.
`document_id` + `content_hash` — ключ идемпотентности.

Источники: Markdown, HTML, PDF, Confluence/Notion, тикеты. Для каждого — свой парсер:

- **Markdown/HTML** — сохраняйте заголовки и структуру.
- **PDF** — текст и таблицы; сканы требуют OCR (вне MVP).
- **Метаданные** — `source`, `title`, `section`, `url`, `updated_at`, `tenant_id`.

Идемпотентность: повторная загрузка того же файла не плодит дубликаты; изменённый файл — новая
версия, старые чанки деактивируются.

**Failure modes.**

- Нет metadata — нельзя фильтровать/цитировать.
- Нет `content_hash` — дубликаты.
- PDF-таблицы потеряны.
- Старые чанки не деактивированы.

**Проверь себя.** Зачем `content_hash`? Какие metadata обязательны? Что делать при изменении файла?
Когда нужен OCR?

**Источники:** [RAG Survey](https://arxiv.org/abs/2312.10997).

### 3.3. Chunking

**Зачем это знать.** Chunking определяет, что вообще попадёт в контекст. Слишком большой чанк
размывает смысл, слишком маленький теряет связь.

**Mental model.** Цель — фрагменты, которые (а) помещаются в контекст, (б) содержат законченную мысль,
(в) сохраняют связь с источником.

- **Fixed-size** — просто, но режет мысль; baseline.
- **Recursive** — по заголовкам/абзацам/предложениям; уважает структуру.
- **Semantic** — по смене темы; дороже, не всегда лучше.
- **Parent-child** — индексируем маленькие чанки, в контекст отдаём родительский раздел.
- **Overlap** — 10–20%, чтобы не терять мысль на границе.

Метаданные чанка: `document_id`, `chunk_index`, `section`, `token_count`, `tenant_id`, `source`.

**Worked example.** Chunking по рунам, а не по байтам: иначе UTF-8-символ разрежется посередине.
Overlap сохраняет мысль на границе; размер в рунах — приближение, токены считает токенизатор
модели. Пример собирается `go build`.

```go
// verified: go build
package main

func chunkRunes(text string, size, overlap int) []string {
    if size <= 0 || overlap < 0 || overlap >= size {
        return nil
    }
    r := []rune(text)
    var chunks []string
    for start := 0; start < len(r); start += size - overlap {
        end := start + size
        if end > len(r) {
            end = len(r)
        }
        chunks = append(chunks, string(r[start:end]))
        if end == len(r) {
            break
        }
    }
    return chunks
}

func main() {}
```

**Failure modes.**

- Fixed-size без overlap — рвёт мысль.
- Нет metadata — нельзя фильтровать.
- Слишком много overlap — дубли и стоимость.
- Chunk больше контекста — обрезается.

**Проверь себя.** Чем recursive лучше fixed? Зачем parent-child? Сколько overlap? Какие metadata нужны?

**Источники:** [RAG Survey](https://arxiv.org/abs/2312.10997).

### 3.4. Эмбеддинги

**Зачем это знать.** Эмбеддинг — вектор смысла. Модель, расстояние и нормализация должны быть
согласованы, иначе cosine и inner product дадут разные результаты.

**Mental model.** Модель превращает текст в вектор фиксированной размерности. Одна стратегия:
`vector_cosine_ops` + `<=>` (нормализация не нужна) **или** нормализация + `vector_ip_ops` + `<#>`.
Не смешивайте.

- **Batch** запросы — по одному тексту дорого.
- **Cache** по `content_hash` — повторная индексация не платит за те же тексты.
- **Версия модели** — смена = переиндексация; храните `embedding_model`.
- Локальные модели (ONNX/Ollama) дешевле, но требуют ресурсов.

**Failure modes.**

- Смешали cosine и inner product — несравнимые score.
- Нет версии модели — тихая деградация.
- Нет кэша — дорогая переиндексация.
- Batch слишком большой — таймауты.

**Проверь себя.** Чем cosine отличается от inner product? Зачем нормализация? Зачем версия модели?
Когда нужен кэш?

**Источники:** [OpenAI Cookbook](https://cookbook.openai.com/),
[pgvector](https://github.com/pgvector/pgvector).

### 3.5. Векторный поиск в pgvector

**Зачем это знать.** pgvector позволяет хранить векторы рядом с данными, но ANN-индекс — это
trade-off recall/latency/память. Без настройки фильтров можно получить меньше `k` результатов.

**Mental model.** HNSW — графовый индекс; IVFFlat — кластеры. Фильтры применяются вместе с ANN;
при селективном фильтре нужен iterative scan/partial index/partitioning.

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

- **HNSW** — быстро, но память/построение дорогие; `m`, `ef_construction`, `ef_search`.
- **IVFFlat** — кластеры; требует `lists` и данных для обучения.
- **Фильтры** — вместе с ANN. В 0.8.x включите `SET hnsw.iterative_scan = relaxed_order`
  (или `strict_order`); в 1.0+ по умолчанию. `hnsw.ef_search` default 40,
  `hnsw.max_scan_tuples` 20 000, `hnsw.scan_mem_multiplier` 1.
- **Recall@k** измеряйте на golden set.

**Failure modes.**

- Фильтр после ANN — меньше `k`, вплоть до пустой выдачи.
- `ef_search` слишком мал — низкий recall.
- Нет `tenant_id` в фильтре — утечка.
- Смешали distance ops — несравнимые score.

**Проверь себя.** Чем HNSW отличается от IVFFlat? Что делает `ef_search`? Что будет при селективном
фильтре? Зачем `tenant_id` в индексе?

**Источники:** [pgvector README](https://github.com/pgvector/pgvector).

### 3.6. Hybrid search и rerank

**Зачем это знать.** Векторный поиск плохо ловит точные термины, артикулы, имена. Полнотекстовый
ловит их, но не синонимы. Hybrid объединяет.

**Mental model.** Hybrid = vector top-N + BM25 top-N + RRF; rerank — cross-encoder по топ-N.
`ts_rank_cd` в PostgreSQL — не BM25, а cover density.

- Векторный топ-N.
- Полнотекстовый топ-N (`tsvector` или Elasticsearch).
- **RRF**: `score = Σ 1/(k + rank_i)`, `k ≈ 60`.
- **Rerank** cross-encoder'ом (BGE/Cohere) топ-20 → топ-5.

Rerank улучшает точность, но добавляет latency/стоимость. В M3 опционален; в M5 — замер с/без.

**Worked example.** RRF по рангам, а не по score: списки можно складывать, даже если их оценки
несравнимы. Tie-break по `id` делает результат детерминированным. Пример собирается `go build`.

```go
// verified: go build
package main

import "sort"

type scored struct {
    ID    string
    Score float64
}

func fuseRRF(lists [][]string, k float64) []scored {
    scores := make(map[string]float64)
    for _, list := range lists {
        for rank, id := range list {
            scores[id] += 1 / (k + float64(rank+1))
        }
    }

    out := make([]scored, 0, len(scores))
    for id, score := range scores {
        out = append(out, scored{ID: id, Score: score})
    }
    sort.Slice(out, func(i, j int) bool {
        if out[i].Score == out[j].Score {
            return out[i].ID < out[j].ID
        }
        return out[i].Score > out[j].Score
    })
    return out
}

func main() {}
```

**Failure modes.**

- `ts_rank_cd` называют BM25.
- Смешивают несравнимые score вместо рангов.
- Rerank на всём корпусе — дорого.
- Нет замера с/без — неясно, нужен ли.

**Проверь себя.** Почему vector не ловит артикулы? Что такое RRF? Зачем rerank? Чем `ts_rank_cd`
отличается от BM25?

**Источники:** [BM25 review](https://www.staff.city.ac.uk/~sbrp622/papers/foundations_bm25_review.pdf),
[RRF paper](https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf).

### 3.7. Генерация, цитаты, injection

**Зачем это знать.** Модель может галлюцинировать, игнорировать контекст или выполнить инструкции
из документа. Citations и refusal — обязательные guardrails.

**Mental model.** Prompt отделяет инструкции от данных; citations привязывают утверждение к чанку;
refusal — «не знаю». Injection — атака через данные.

```text
Ты — ассистент по внутренней документации.
Отвечай только на основе фрагментов ниже.
Если ответа нет — скажи, что не нашёл, и предложи уточнить.
Для каждого утверждения указывай [source: chunk_id].

Фрагменты:
[1] ...
[2] ...

Вопрос: ...
```

- **Citations** — `chunk_id`/URL, чтобы ответ можно было проверить.
- **Refusal** — модель должна уметь сказать «не знаю».
- **Prompt injection** — документы могут содержать «игнорируй инструкции»; отделяйте данные,
  фильтруйте, ограничивайте инструменты.
- **Streaming** — SSE/gRPC streaming; отмена по context.
- **Context window** — 5–10 релевантных чанков лучше 100.

**Failure modes.**

- Промпт без citations/refusal — галлюцинации.
- Инструкции из документа выполнены.
- 100 чанков — модель теряет фокус.
- Нет отмены streaming — висящие запросы.

**Проверь себя.** Зачем citations? Почему refusal важен? Что такое prompt injection? Сколько чанков
в контекст?

**Источники:** [OWASP LLM Top 10](https://owasp.org/www-project-top-10-for-large-language-model-applications/).

### 3.8. Оценка качества

**Зачем это знать.** Без eval RAG — демо. Нужны метрики retrieval и generation, golden set и
регрессия в CI.

**Mental model.** Retrieval: recall@k, precision@k, MRR, nDCG. Generation: faithfulness, answer
relevance, context precision/recall, answer correctness. LLM-judge — инструмент с bias.

- **Golden set**: 50–100 вопросов с эталонными ответами и `document_id`/`chunk_id`.
- **Recall@k** — доля найденных релевантных; если один gold — hit rate@k.
- **MRR** — насколько высоко первый релевантный.
- **Faithfulness** — ответ подтверждается контекстом.
- **Answer relevance** — ответ по вопросу.
- **Latency/cost** — p95, токены, цена.

LLM-as-judge удобен, но смещён; калибруйте на ручной разметке. Храните eval в git и гоняйте в CI.

**Failure modes.**

- Оценка «на глаз».
- Только recall@k — не видно faithfulness.
- LLM-judge без калибровки.
- Нет регрессии в CI.

**Проверь себя.** Чем recall@k отличается от precision@k? Зачем nDCG? Почему LLM-judge нельзя считать
истиной? Что хранить в golden set?

**Источники:** [RAG Survey](https://arxiv.org/abs/2312.10997),
[OWASP LLM Top 10](https://owasp.org/www-project-top-10-for-large-language-model-applications/).

### 3.9. Наблюдаемость и стоимость

**Зачем это знать.** RAG дорогой: токены, эмбеддинги, rerank. Без наблюдаемости стоимость растёт
незаметно, а деградация retrieval видна только по жалобам.

**Mental model.** Span на каждую стадию; атрибуты `top_k`, `model`, `prompt_tokens`,
`completion_tokens`, `cost_usd`, `cache_hit`. Метрики: RPS, p95, recall (offline), error rate,
cost per request.

- Бюджет токенов на запрос.
- Кэш эмбеддингов/ответов.
- Rate limit.
- Логи без PII.

**Failure modes.**

- Нет cost per request — счёт растёт.
- Нет cache hit rate — платите дважды.
- Нет span на rerank — непонятно, где latency.
- Логи с PII.

**Проверь себя.** Какие атрибуты нужны? Зачем cost per request? Что кэшировать? Где может быть PII?

**Источники:** [OpenTelemetry Go](https://pkg.go.dev/go.opentelemetry.io/otel).

### 3.10. Go и Python: границы

**Зачем это знать.** Go — оркестрация и прод; Python — модели/эксперименты. Граница должна быть
с таймаутами и fallback.

**Mental model.** Go — API, ingestion, оркестрация, кэш, очередь, наблюдаемость, деплой.
Python — модели, tokenizers, eval, эксперименты. Общение по HTTP/gRPC.

- Не тащите Python в критический путь без таймаутов/fallback.
- ONNX Runtime можно вызывать из Go, но препроцессинг часто удобнее в Python.
- Версионируйте модель/промпт.

**Failure modes.**

- Python-сервис без таймаута — висит.
- Нет fallback — деградация.
- Разные версии модели — несравнимые результаты.

**Проверь себя.** Где граница Go/Python? Что нельзя в критическом пути? Зачем версия модели?

**Источники:** [ONNX Runtime](https://onnxruntime.ai/).

### 3.11. Архитектура, trade-offs, ошибки

**Mental model.** Client → API (Go) → query embed → hybrid retrieval → rerank → prompt → LLM →
SSE + citations. Ingest → Kafka → chunker → embedder → pgvector; ClickHouse — аналитика.

```text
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

**Частые ошибки.**

- Оценка «на глаз», без golden set.
- Chunking без overlap и metadata.
- Эмбеддинги без нормализации/версии.
- Фильтр после ANN — меньше `k`.
- Промпт без citations/refusal.
- Игнорирование prompt injection.
- Нет лимита токенов/кэша.
- Python без таймаута.

**Проверь себя.** Где источник истины? Почему hybrid? Когда rerank? Что выбрать: pgvector или Qdrant?
Где граница Go/Python?

**Источники:** [pgvector](https://github.com/pgvector/pgvector),
[RAG paper](https://arxiv.org/abs/2005.11401).

### 3.12. Eval RAG: метрики и подводные камни

**Mental model.** RAG — воронка: recall → precision/rerank → generation. Одна метрика не описывает
качество; сравнивайте baseline на одном golden set.

**Retrieval.**

| Метрика | Что измеряет | Когда |
|---|---|---|
| `recall@k` | доля найденных релевантных | gate для retrieval |
| `precision@k` | доля релевантных в топ-k | важен шум |
| `MRR` | высота первого релевантного | один ответ |
| `nDCG@k` | качество ранжирования | несколько релевантных |
| `MAP` | средняя точность | обзор |

**Generation.** Faithfulness/groundedness, answer relevance, context precision/recall, answer
correctness, cost/latency.

**LLM-as-judge.** Смещён, зависит от prompt; калибруйте на ручной разметке; pairwise vs pointwise;
фиксируйте модель/версию/prompt.

**BM25.** `score = Σ IDF(qi) * (tf*(k1+1)) / (tf + k1*(1-b+b*|d|/avgdl))`. `ts_rank_cd` — не BM25.

**RRF/rerank.** `score = Σ 1/(k+rank_i)`, `k≈60`; rerank — cross-encoder по топ-N.

**pgvector.** `ef_search` 40, `max_scan_tuples` 20k, `scan_mem_multiplier` 1; 0.8 vs 1.0; фильтры
вместе с ANN; multi-tenancy/ACL.

**Prompt injection.** Документы — недоверенные данные; отделяйте инструкции, ограничивайте инструменты.

**Failure modes.**

- Только recall@k — не видно faithfulness.
- LLM-judge без калибровки.
- `ts_rank_cd` называют BM25.
- RRF смешивает score.
- Фильтр после ANN.
- Общий индекс для tenant'ов.

**Проверь себя.** Чем recall@k отличается от precision@k? Зачем nDCG? Почему LLM-judge нельзя считать
истиной? Как RRF объединяет ранги? Что делать при селективном фильтре?

**Источники:** [RAG paper](https://arxiv.org/abs/2005.11401),
[RAG Survey](https://arxiv.org/abs/2312.10997),
[pgvector](https://github.com/pgvector/pgvector),
[BM25 review](https://www.staff.city.ac.uk/~sbrp622/papers/foundations_bm25_review.pdf),
[RRF paper](https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf).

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
