# Research: RAG and quality evaluation

**Date:** 08.12.2026
**Projects:** 08 (Sage)
**Status:** draft

## Questions

1. Which retrieval and generation metrics are actually needed?
2. How does BM25 differ from `ts_rank_cd` and when is hybrid needed?
3. How do RRF and rerank work?
4. Which pgvector settings matter?
5. How to evaluate LLM-as-judge without fooling yourself?

## Facts

- RAG is a pipeline: ingest → parse → chunk → embed → index → retrieve → rerank → prompt → generate.
  Retrieval quality is the main lever. Source: [RAG paper](https://arxiv.org/abs/2005.11401),
  [RAG Survey](https://arxiv.org/abs/2312.10997).
- Retrieval metrics: **recall@k**, **precision@k**, **MRR**, **nDCG@k**, **MAP**; if a question has
  a single gold chunk, recall@k = hit rate@k.
- Generation metrics: **faithfulness/groundedness** (the answer is supported by the context),
  **answer relevance** (the answer addresses the question), **context precision/recall** (context quality),
  **answer correctness** (match with the reference).
- LLM-as-judge is convenient but biased: it likes its own style, is poorly calibrated, and depends on the prompt.
  Calibrate against manual labeling; use pairwise/pointwise deliberately.
- BM25 — lexical ranking: `score = Σ IDF(qi) * (tf * (k1+1)) / (tf + k1*(1-b+b*|d|/avgdl))`.
  `ts_rank_cd` in PostgreSQL is cover density, not BM25. Source: [BM25 review](https://www.staff.city.ac.uk/~sbrp622/papers/foundations_bm25_review.pdf),
  [PostgreSQL FTS](https://www.postgresql.org/docs/current/textsearch-controls.html).
- RRF: `score = Σ 1/(k + rank_i)`, usually `k≈60`; it works with ranks, not absolute scores.
  Source: [RRF paper](https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf).
- Rerank: a cross-encoder reorders the top-N; more accurate, but adds latency/cost.
- pgvector: HNSW `m`/`ef_construction`/`ef_search`; `ef_search` default 40; `hnsw.max_scan_tuples`
  default 20,000; `hnsw.scan_mem_multiplier` default 1; in 0.8.x iterative scan must be enabled,
  in 1.0 it is on by default. Source: [pgvector README](https://github.com/pgvector/pgvector).
- Apply filters on `tenant_id`/`source` together with ANN; with a selective filter you may get
  fewer than `k` — use iterative scan/partial index/partitioning.
- Multi-tenancy: a shared ANN index can degrade recall for tenants; use list partitioning/separate tables.
- Prompt injection: documents may contain instructions; separate data from instructions,
  restrict tools, validate output. Source: [OWASP LLM Top 10](https://owasp.org/www-project-top-10-for-large-language-model-applications/).
- Cost: tokens per request, embedding/response caching, batching, limits, provider fallback.

## Mental models

- **Retrieval is a funnel.** First recall (did we find it), then precision/rerank (what we show).
- **BM25 and vector search look for different things.** BM25 handles exact terms, vectors handle semantics; hybrid does both.
- **RRF is about ranks, not scores.** Do not mix cosine and BM25 directly.
- **Eval is an experiment.** Without a golden set and a baseline, changing chunking/prompt is guesswork.
- **LLM-judge is a biased tool.** Calibrate it and do not treat it as truth.

## Implications for 08

- Add precision@k, nDCG, MAP, context precision/recall, answer correctness, groundedness.
- Add the BM25 formula and how it differs from `ts_rank_cd`.
- Add RRF/weighted RRF and rerank.
- Add pgvector defaults and 0.8 vs 1.0.
- Add multi-tenancy/ACL and prompt injection.
- Add cost and eval in CI.

## Misconceptions

- "Recall@k is the only metric." No, precision/rerank/faithfulness are needed too.
- "`ts_rank_cd` is BM25." No.
- "RRF can be replaced by averaging scores." No, scores are not comparable.
- "LLM-as-judge is truth." No.
- "Filtering after ANN does not change recall." It does, sometimes significantly.

## Sources

- [RAG paper](https://arxiv.org/abs/2005.11401)
- [RAG Survey](https://arxiv.org/abs/2312.10997)
- [pgvector README](https://github.com/pgvector/pgvector)
- [PostgreSQL FTS](https://www.postgresql.org/docs/current/textsearch-controls.html)
- [BM25 review](https://www.staff.city.ac.uk/~sbrp622/papers/foundations_bm25_review.pdf)
- [RRF paper](https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf)
- [OWASP LLM Top 10](https://owasp.org/www-project-top-10-for-large-language-model-applications/)
