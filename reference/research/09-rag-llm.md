# Research: RAG и оценка качества

**Дата:** 08.12.2026
**Проекты:** 08 (Sage)
**Статус:** draft

## Вопросы

1. Какие метрики retrieval и generation реально нужны?
2. Чем BM25 отличается от `ts_rank_cd` и когда нужен hybrid?
3. Как работает RRF и rerank?
4. Какие настройки pgvector важны?
5. Как оценивать LLM-as-judge и не обманывать себя?

## Факты

- RAG — пайплайн: ingest → parse → chunk → embed → index → retrieve → rerank → prompt → generate.
  Качество retrieval — главный рычаг. Источник: [RAG paper](https://arxiv.org/abs/2005.11401),
  [RAG Survey](https://arxiv.org/abs/2312.10997).
- Retrieval-метрики: **recall@k**, **precision@k**, **MRR**, **nDCG@k**, **MAP**; если на вопрос
  один gold-чанк, recall@k = hit rate@k.
- Generation-метрики: **faithfulness/groundedness** (ответ подтверждён контекстом),
  **answer relevance** (ответ по вопросу), **context precision/recall** (качество контекста),
  **answer correctness** (совпадение с эталоном).
- LLM-as-judge удобен, но смещён: любит свой стиль, плохо калиброван, зависит от prompt.
  Калибруйте на ручной разметке; используйте pairwise/pointwise осознанно.
- BM25 — лексическое ранжирование: `score = Σ IDF(qi) * (tf * (k1+1)) / (tf + k1*(1-b+b*|d|/avgdl))`.
  `ts_rank_cd` в PostgreSQL — cover density, не BM25. Источник: [BM25 review](https://www.staff.city.ac.uk/~sbrp622/papers/foundations_bm25_review.pdf),
  [PostgreSQL FTS](https://www.postgresql.org/docs/current/textsearch-controls.html).
- RRF: `score = Σ 1/(k + rank_i)`, обычно `k≈60`; работает с рангами, не с абсолютными score.
  Источник: [RRF paper](https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf).
- Rerank: cross-encoder переупорядочивает топ-N; точнее, но добавляет latency/cost.
- pgvector: HNSW `m`/`ef_construction`/`ef_search`; `ef_search` default 40; `hnsw.max_scan_tuples`
  default 20 000; `hnsw.scan_mem_multiplier` default 1; в 0.8.x iterative scan нужно включать,
  в 1.0 — по умолчанию. Источник: [pgvector README](https://github.com/pgvector/pgvector).
- Фильтры по `tenant_id`/`source` применяйте вместе с ANN; при селективном фильтре можно получить
  меньше `k` — используйте iterative scan/partial index/partitioning.
- Multi-tenancy: общий ANN-индекс может ухудшать recall для tenant'ов; list partitioning/separate tables.
- Prompt injection: документы могут содержать инструкции; отделяйте данные от инструкций,
  ограничивайте инструменты, валидируйте выход. Источник: [OWASP LLM Top 10](https://owasp.org/www-project-top-10-for-large-language-model-applications/).
- Стоимость: токены на запрос, кэш эмбеддингов/ответов, batch, лимиты, fallback провайдера.

## Mental models

- **Retrieval — воронка.** Сначала recall (нашли ли), потом precision/rerank (что показываем).
- **BM25 и vector ищут разное.** BM25 — точные термины, vector — семантика; hybrid — оба.
- **RRF — про ранги, не про score.** Не смешивайте cosine и BM25 напрямую.
- **Eval — это эксперимент.** Без golden set и baseline изменение chunking/prompt — гадание.
- **LLM-judge — инструмент с bias.** Калибруйте и не считайте истиной.

## Следствия для 08

- Добавить precision@k, nDCG, MAP, context precision/recall, answer correctness, groundedness.
- Добавить BM25 формулу и отличие от `ts_rank_cd`.
- Добавить RRF/weighted RRF и rerank.
- Добавить pgvector defaults и 0.8 vs 1.0.
- Добавить multi-tenancy/ACL и prompt injection.
- Добавить стоимость и eval в CI.

## Заблуждения

- «Recall@k — единственная метрика». Нет, нужна precision/rerank/faithfulness.
- «`ts_rank_cd` — BM25». Нет.
- «RRF можно заменить средним score». Нет, score несравнимы.
- «LLM-as-judge — истина». Нет.
- «Фильтр после ANN не меняет recall». Меняет, иногда сильно.

## Источники

- [RAG paper](https://arxiv.org/abs/2005.11401)
- [RAG Survey](https://arxiv.org/abs/2312.10997)
- [pgvector README](https://github.com/pgvector/pgvector)
- [PostgreSQL FTS](https://www.postgresql.org/docs/current/textsearch-controls.html)
- [BM25 review](https://www.staff.city.ac.uk/~sbrp622/papers/foundations_bm25_review.pdf)
- [RRF paper](https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf)
- [OWASP LLM Top 10](https://owasp.org/www-project-top-10-for-large-language-model-applications/)
