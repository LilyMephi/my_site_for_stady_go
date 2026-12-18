# Project 08 — Sage: RAG service (capstone)

> Part of the Middle Go course. Course mission: [MISSION.md](../../MISSION.md).
> Briefing: [lesson 0008](../../lessons/0008-project-sage.html).
> **Level:** capstone · **Time:** 55–65 h · **Prerequisites:** projects 01–07 (HTTP, SQL, Kafka, gRPC, K8s, observability).
> **Stack:** Go 1.27 · PostgreSQL 19 + pgvector · Kafka · S3 · Python (optional sidecar) · OTel · Helm · kind.

## Application Skeleton

### 1. Overview and Scope

Sage is a RAG (Retrieval-Augmented Generation) capstone service. Users upload documents (Markdown/HTML/PDF); the service parses them, recursively chunks with overlap, embeds the chunks, indexes them in PostgreSQL + pgvector (HNSW), and answers questions via hybrid retrieval (vector search + full-text search, RRF fusion, optional cross-encoder rerank), building a cited prompt and streaming the LLM answer over SSE. Every document/chunk/query carries `tenant_id` for multi-tenancy — there is no shared index across tenants. Ingest is idempotent by `content_hash` + `source` + `tenant_id`; changed documents create a new version and deactivate old chunks.

The theory supports milestones M0–M6:

- **M0 (skeleton):** API, PostgreSQL + pgvector, Kafka ingest topic, MinIO (S3-compatible), schema (`documents`, `chunks`, `queries`), config/health/logs/Docker.
- **M1 (ingestion + chunking):** upload + parse (Markdown/HTML/PDF), recursive chunking with overlap + parent-child, idempotency by `content_hash`, document versions + deactivation of old chunks.
- **M2 (embeddings + index):** `Embedder` interface (HTTP provider + fake for tests), batch + retry + cache by `content_hash`, pgvector HNSW + backfill, model version in schema.
- **M3 (retrieval):** vector search with `tenant_id`/`source` filters, full-text (`tsvector` + `ts_rank_cd`), RRF + top-k + optional rerank, seed golden set (~20 questions), recall@5 + latency.
- **M4 (generation):** prompt with citations + refusal, SSE streaming + cancellation, prompt-injection protection + context limit, answer contains `chunk_id`/URL.
- **M5 (eval + observability):** golden set 50+ questions, recall@k/MRR, faithfulness (LLM judge + manual sample), OTel spans per stage + tokens/cost, CI eval regression, Python eval script (or Go-only decision).
- **M6 (capstone integration):** Helm chart + deploy to kind, load test + p95 SLO, runbook (provider unavailable, empty index, cost increased), demo (5 questions with citations), mock interview + defense.

Key terms and mental model:

- **RAG is a pipeline:** ingestion (parse → chunk → embed → index) and retrieval (embed question → hybrid search → rerank → cited prompt → generate → stream). Quality is determined by retrieval, not generation.
- **pgvector HNSW:** approximate nearest-neighbor index on `vector(1536)` using cosine distance (`<=>` with normalized vectors or `vector_cosine_ops`) or inner product (`<#>` with `vector_ip_ops`) — never mix index types.
- **Hybrid search + RRF:** vector search + PostgreSQL full-text (`ts_rank_cd`) fused by Reciprocal Rank Fusion (`score = Σ 1/(k + rank_i)`, `k ≈ 60`); tie-break by `id` for determinism.
- **Multi-tenancy via `tenant_id`:** every document/chunk/query carries `tenant_id`; all queries filter by it. A selective filter must include `tenant_id` to avoid cross-tenant leaks and recall loss — pgvector does not filter efficiently without it.
- **Idempotent ingest:** `UNIQUE(tenant_id, source, content_hash)` on `documents`; re-uploading the same content does not duplicate; changed content → new `version`, old chunks deactivated (`active = false`).

### 2. Textual Explanation of How It Works

**Ingestion.** A document is uploaded (`POST /v1/documents`) as a file + metadata. The service parses it (Markdown/HTML/PDF), extracts metadata, computes `content_hash`, and recursively chunks with overlap (chunk by runes, not bytes, to avoid cutting UTF-8 characters). Each chunk gets `chunk_index`, `content`, `token_count`, `embedding`, `metadata`, `tenant_id`, `source`. The document + chunks are written in one PostgreSQL transaction. Idempotency: if `UNIQUE(tenant_id, source, content_hash)` already exists, the re-upload is a no-op (no duplicate). If the content changed, a new `documents.version` is created and old chunks are deactivated (`active = false`). Chunks are then embedded and indexed into pgvector (HNSW). A Kafka `documents-ingest` event (key = `document_id`) can drive an async chunker → embedder → pgvector consumer, idempotent via `content_hash`.

**Retrieval and generation.** A user asks a question (`POST /v1/query` with `{question, tenant_id, top_k?}`). The question is embedded, then hybrid retrieval runs: pgvector HNSW vector search (filtered by `tenant_id`/`source`) + PostgreSQL full-text `ts_rank_cd`, fused by RRF, optionally reranked by a cross-encoder (top-20 → top-5). The top chunks become cited context (`[source: chunk_id]`). A prompt is built with citations + a refusal instruction ("I do not know" when no relevant context). The LLM generates the answer, streamed to the client over SSE with context cancellation. Tokens (`prompt_tokens`, `completion_tokens`) and `cost_usd` are logged per query.

**Observability.** OTel spans per stage (ingest, embed, retrieve, rerank, generate) with tokens and cost. `slog` structured logs with `request_id`/`trace_id`, no PII.

**Connectivity (skeleton).** `/healthz` → `200` when alive (no dependency touch). `/readyz` → `200` when `pool.Ping()` succeeds, the `vector` extension exists, and Kafka metadata is listable; `503` otherwise. Graceful shutdown on `SIGTERM`/`SIGINT`: readiness down, drain ≤ 10 s, close Kafka producer and pool, exit 0.

### 3. Implementation Guide

Implement in this order:

1. **M0 skeleton.** `go mod init`, create `cmd/sage/api/main.go`, `internal/`, `migrations/`, `docker-compose.yml`, `Makefile`, `.env.example`. Docker Compose: PostgreSQL (with pgvector), Kafka (KRaft), MinIO. Migrations create `documents`, `chunks`, `queries`; enable `CREATE EXTENSION IF NOT EXISTS vector`. Verify: `vector` extension present; Kafka topic `documents-ingest` exists.
2. **M1 ingestion + chunking.** Upload endpoint (Markdown/HTML/PDF) + parsing + metadata. Recursive chunking with overlap (parent-child). Idempotency by `content_hash`. Document versions + deactivation of old chunks. Verify: re-upload → no duplicates; changed document → new version, old chunks deactivated.
3. **M2 embeddings + index.** `Embedder` interface (HTTP provider + fake for tests). Batch + retry + cache by `content_hash`. pgvector HNSW + backfill. Model version in schema (`embedding_model`). Verify: 10k chunks indexed; re-indexing uses cache.
4. **M3 retrieval.** Vector search with `tenant_id`/`source` filters. Full-text search (`tsvector` + `ts_rank_cd`). RRF + top-k + optional rerank. Seed golden set (~20 questions); recall@5 + latency. Verify: hybrid improves recall@5 over vector-only on the seed set.
5. **M4 generation.** Prompt with citations + refusal. SSE streaming + cancellation. Prompt-injection protection + context limit. Answer contains `chunk_id`/URL. Verify: no context → refusal; citations point to real chunks.
6. **M5 eval + observability.** Golden set 50+ questions; recall@k, MRR; faithfulness (LLM judge + manual sample). OTel spans per stage + tokens/cost. CI eval regression. Python eval script over HTTP (or documented Go-only decision). Verify: chunking change visible in metrics; trace shows request cost.
7. **M6 capstone integration.** Helm chart + deploy to kind. Load test + p95 SLO. Runbook (provider unavailable, empty index, cost increased). Demo (5 questions with citations). Mock interview + defense. Verify: service deployed, answers with citations, eval + SLO documented.

**Minimal runnable example (hybrid retrieval with RRF):**

```sql
-- Vector search (filtered by tenant_id), then RRF fuse with full-text
WITH vec AS (
  SELECT chunk_id, rank() OVER (ORDER BY embedding <=> $1::vector) AS r
  FROM chunks
  WHERE tenant_id = $2 AND active = true
  ORDER BY embedding <=> $1::vector
  LIMIT 50
),
fts AS (
  SELECT chunk_id, rank() OVER (ORDER BY ts_rank_cd(doc, query) DESC) AS r
  FROM chunks, plainto_tsquery($3) AS query
  WHERE tenant_id = $2 AND active = true AND doc @@ query
  ORDER BY ts_rank_cd(doc, query) DESC
  LIMIT 50
)
SELECT c.chunk_id, c.content, c.metadata,
       SUM(1.0 / (60.0 + COALESCE(v.r, 1000)) + 1.0 / (60.0 + COALESCE(f.r, 1000))) AS score
FROM chunks c
LEFT JOIN vec v ON v.chunk_id = c.chunk_id
LEFT JOIN fts f ON f.chunk_id = c.chunk_id
WHERE c.tenant_id = $2 AND c.active = true
GROUP BY c.chunk_id, c.content, c.metadata
ORDER BY score DESC
LIMIT $4;
```

*What it does:* fuses vector and full-text results by RRF (`k=60`), filtered by tenant, returning scored chunks.
*Where it belongs:* `internal/store/store.go` (or a retrieval service).
*Verify after implementing:* hybrid recall@5 > vector-only recall@5 on the seed golden set; all returned chunks belong to the requesting `tenant_id`.

### 4. Rules, Contracts, and Correctness Requirements

| Rule / contract | What it means | Why it exists | Who enforces it | Violated → | Verification |
|---|---|---|---|---|---|
| Tenant isolation | Every document/chunk/query carries `tenant_id`; all queries filter by it | No cross-tenant data leaks | Service + DB queries | Missing `tenant_id` filter → cross-tenant results | Query with foreign `tenant_id` → empty / no leak |
| Idempotent ingest | `UNIQUE(tenant_id, source, content_hash)`; re-upload → no duplicate; changed → new version + deactivate old chunks | Safe re-uploads, version history | DB unique constraint + service | Duplicate documents / lost versions | Re-upload same content → one document |
| pgvector index type | `vector_cosine_ops` + `<=>` (normalized) OR `vector_ip_ops` + `<#>` — never mix | Correct nearest-neighbor results | Schema + queries | Mixed index types → wrong similarity | ANN returns expected nearest neighbors |
| Chunking by runes | Chunk by runes (not bytes); overlap 10–20%; metadata: document_id, chunk_index, section, token_count, tenant_id, source | Avoid cutting UTF-8 chars; context reassembly | Service | Byte-splitting → broken characters | Chunks validate UTF-8 boundaries |
| Embedding model version | Store `embedding_model` version; changing it → re-index; cache by `content_hash` | Consistent vectors; avoid stale index | Service + schema | New model, old vectors → bad retrieval | Model change triggers re-index |
| Vector search filters | Selective filters (tenant_id) must be in the query; `ef_search` default 40 | pgvector filters + ANN efficiency | Service | Post-filtering → recall loss / slow | recall@k measured on golden set |
| Hybrid + RRF | Vector + full-text fused by RRF (`k ≈ 60`); tie-break by `id` | Better recall than either alone | Service | Vector-only → lower recall | Hybrid recall@5 > vector-only on golden set |
| Generation citations | Answer cites `[source: chunk_id]`; refusal when no context | Attributable, verifiable answers | Service | Hallucination / no citation | Answer contains real chunk_id/URL; refusal on empty |
| Prompt injection protection | Documents are untrusted; separate instructions from data; restrict tools | Prevent prompt injection | Service | Injection → leaked instructions / actions | Injection test → refused / neutralized |
| Context limit | 5–10 chunks; SSE streaming + context cancellation | Bound cost/latency; allow client cancel | Service | Unbounded context → high cost/slow | Context chunk count capped; cancellation works |
| Cost/token tracking | `prompt_tokens`, `completion_tokens`, `cost_usd` per query; token budget per request | Cost visibility and control | Service | No cost tracking → surprise spend | Query log has tokens + cost |
| SSE streaming | Stream LLM tokens over SSE; honor context cancellation | Low latency to first token; cancel on disconnect | Service | Buffering whole response → slow TTFT | SSE streams incrementally |

### 5. Pitfalls, Edge Cases, and Failure Modes

- **Cross-tenant data leak.** Forgetting `tenant_id` in a pgvector query returns another tenant's chunks. *Prevention:* every retrieval query filters `tenant_id`; code review + tests. *Test:* query with foreign tenant → no chunks from that tenant.
- **Byte-splitting UTF-8.** Chunking by bytes cuts multi-byte characters → broken text and bad embeddings. *Prevention:* chunk by runes. *Test:* chunks contain valid UTF-8; no replacement characters.
- **Stale embeddings after model change.** Changing the embedding model without re-indexing mixes vector spaces → poor similarity. *Prevention:* store `embedding_model` version; change → re-index. *Test:* model change triggers re-index of affected documents.
- **Vector-only recall loss.** Pure ANN misses relevant results that full-text would find. *Prevention:* hybrid search + RRF. *Test:* hybrid recall@5 > vector-only on golden set.
- **pgvector filter inefficiency.** `WHERE tenant_id = ... ORDER BY embedding <=> ... LIMIT` can be slow if the filter is selective and pgvector post-filters. *Prevention:* measure recall@k and latency; consider partial indexes. *Test:* latency and recall on realistic tenant data.
- **Hallucination / no citation.** LLM answers without grounding or cites nonexistent chunks. *Prevention:* citation requirement + refusal instruction; validate citations point to real `chunk_id`s. *Test:* no context → refusal; citations reference real chunks.
- **Prompt injection.** A document contains instructions that hijack the generation. *Prevention:* separate system instructions from document data; restrict tools; treat documents as untrusted. *Test:* injection attempt → refused or neutralized.
- **Idempotency violation.** Same `content_hash` re-uploaded creates duplicates. *Prevention:* `UNIQUE(tenant_id, source, content_hash)`; check before insert. *Test:* re-upload → one document, no duplicates.
- **Versioning失效.** Changed document doesn't deactivate old chunks → stale results. *Prevention:* new `version` + set old chunks `active = false`. *Test:* re-upload changed content → new version, old chunks inactive.
- **Embedding provider outage.** LLM/embedding HTTP provider down → failures. *Prevention:* timeouts, fallback (Python sidecar outage handled), retries with backoff, cache by `content_hash`. *Test:* provider down → graceful degradation / cached results.
- **Context window overflow.** Too many chunks → truncated prompt / high cost. *Prevention:* context limit 5–10 chunks; token budget per request. *Test:* context chunk count capped; cost tracked.
- **SSE connection drop.** Client disconnects mid-stream; server keeps generating. *Prevention:* honor context cancellation (`r.Context().Done()`). *Test:* cancel client → server stops generating.
- **Kafka consumer duplicates.** At-least-once Kafka + idempotent consumer via `content_hash` = exactly-once effect. *Prevention:* dedup in the same transaction as indexing. *Test:* redelivered event → chunk indexed once.

### 6. Verification and Acceptance Mapping

| Milestone | Theory section that supports it | Concrete checks |
|---|---|---|
| M0 Skeleton | §1 Overview, §3 Implementation (M0), §4 Tenant isolation/idempotent ingest | `docker compose up` brings up API + DB; `vector` extension enabled; Kafka topic exists |
| M1 Ingestion + chunking | §2 Ingestion, §4 Idempotent ingest/chunking by runes | Re-upload → no duplicates; changed document → new version, old chunks deactivated |
| M2 Embeddings + index | §2 Embeddings/index, §4 pgvector index type/model version | 10k chunks indexed; re-indexing uses cache; model version stored |
| M3 Retrieval | §2 Retrieval, §4 Hybrid+RRF/vector filters | Hybrid recall@5 > vector-only on seed golden set; latency measured |
| M4 Generation | §2 Generation, §4 Citations/prompt injection/context limit | No context → refusal; citations point to real chunks; injection neutralized |
| M5 Eval + observability | §2 Observability, §4 Cost/token tracking | Golden set 50+; recall@k/MRR/faithfulness; OTel trace shows cost per stage |
| M6 Capstone integration | §6 Verification, §8 Additional material | Helm deploy to kind; load test p95 SLO; runbook; demo answers with citations |

### 7. Test Coverage and Test Rewrite Requirements

**Test strategy.** Every skeleton component and milestone has corresponding tests. Tests are part of acceptance.

**What to test and why:**

- **Unit tests:** chunking (rune boundaries, overlap, metadata), embedding cache (by `content_hash`), RRF fusion scoring, citation extraction, refusal logic, prompt-injection detection. *Why:* fast, deterministic for retrieval/generation logic.
- **Handler/API tests with `httptest`:** upload endpoint (`201`, idempotency), query endpoint (`200` answer + citations, `400`/`422`/`429`), refusal on empty context, SSE streaming. *Why:* proves the RAG API contract.
- **Integration tests with real PostgreSQL + pgvector:** migrations from scratch, HNSW index, hybrid search queries, tenant filtering, document versioning. *Why:* pgvector behavior can't be fully unit-tested.
- **End-to-end tests:** upload → chunk → embed → index → query → answer with citations → SSE stream. *Why:* verifies the complete RAG pipeline.
- **Negative tests:** invalid file type, malformed JSON, empty question, foreign `tenant_id` (no leak), missing context → refusal, over `top_k`, rate limit `429`.
- **Boundary/edge cases:** UTF-8 chunk boundaries, `top_k` limits, empty chunks, NULL metadata, very long documents, vector dimension mismatch (1536).
- **Failure scenarios:** embedding provider down, LLM provider down, pgvector unavailable, Kafka unavailable, graceful shutdown during indexing/query.
- **Concurrency tests:** parallel uploads/queries, `-race`, idempotent ingest under concurrency.
- **Observability assertions:** OTel spans per stage with tokens/cost; logs have `request_id`/`trace_id`; no PII.

**Runnable test examples:**

```go
// Chunking by runes with overlap
func TestChunkingRuneBoundaries(t *testing.T) {
	text := "héllo wörld" // multi-byte chars
	chunks := chunkByRunes([]rune(text), 4, 1)
	if len(chunks) == 0 {
		t.Fatal("expected chunks")
	}
	// each chunk must be valid UTF-8 when re-joined
	for _, c := range chunks {
		if !utf8.ValidString(string(c)) {
			t.Fatalf("chunk not valid UTF-8: %q", string(c))
		}
	}
}
```

*Run:* `go test -race -count=1 ./internal/ingest/...`

```go
// Idempotent ingest: same content_hash → no duplicate document
func TestIngestIdempotent(t *testing.T) {
	doc := Document{TenantID: 1, Source: "url", ContentHash: hash1}
	// insert twice; second should be no-op (unique constraint)
	var count int
	db.QueryRow(ctx, `SELECT count(*) FROM documents WHERE tenant_id=$1 AND source=$2 AND content_hash=$3`, 1, "url", hash1).Scan(&count)
	if count != 1 {
		t.Fatalf("expected 1 document, got %d", count)
	}
}
```

*Run:* `go test -race -count=1 ./internal/store/...`

**Test environment:** testcontainers PostgreSQL + pgvector + Kafka + MinIO; env vars `DATABASE_URL`, `KAFKA_BROKERS`, `S3_ENDPOINT`, `S3_BUCKET`, `EMBEDDING_MODEL`; fixtures loaded in `TestMain`; cleanup via `t.Cleanup`; deterministic assertions (fixed timestamps, seeded documents).

**Run commands:**

```bash
make test              # go test -race -count=1 ./...
make test-integration  # go test -race -count=1 -tags=integration ./...
make test-race         # go test -race -count=1 ./...
make cover             # go test -coverprofile=coverage.out ./... && go tool cover -func=coverage.out
```

**Minimum coverage:** store + ingest + retrieval packages ≥ 70%. Coverage proves exercised lines, not correctness — pair with behavior assertions (especially tenant isolation and idempotency).

### 8. Additional Useful Material

**Checklist before marking a milestone done:**
- [ ] All acceptance items checked off.
- [ ] Tenant isolation verified (no cross-tenant chunks).
- [ ] Ingest idempotent; documents versioned.
- [ ] Embeddings cached; model versioned.
- [ ] Hybrid recall@5 > vector-only on golden set.
- [ ] Answers with citations; refusal on empty context; injection neutralized.
- [ ] Eval (recall@k, MRR, faithfulness) in CI/dashboard.
- [ ] Helm deploy; SLO; runbook.

**Debugging tips and tools:**
- `psql -d "$DATABASE_URL" -c "SELECT extname FROM pg_extension WHERE extname='vector'"` — verify pgvector.
- `SELECT count(*), tenant_id FROM chunks GROUP BY tenant_id` — check per-tenant chunk counts.
- `EXPLAIN (ANALYZE, BUFFERS) SELECT ... embedding <=> ...` — diagnose ANN query plans.
- `docker compose logs` — container output (API, Kafka, MinIO).
- `go test -race -v` — race detection.
- OTel collector / Jaeger UI — trace a query through embed → retrieve → generate stages.

**Production considerations and trade-offs:**
- pgvector is sufficient up to millions of chunks; a dedicated vector DB (Qdrant/Weaviate) is an out-of-scope later option.
- HNSW `ef_search` trades recall for latency; tune based on measured recall@k.
- Embedding/LLM provider calls are the costliest part; cache by `content_hash` and enforce a token budget per request.
- Hybrid search improves recall but adds latency; optional rerank adds more latency — measure before enabling.
- Python sidecar for eval/LLM adds operational complexity; a Go-only decision is documented if chosen.

**Self-check questions:**
1. How is multi-tenancy enforced in pgvector queries?
2. Why chunk by runes instead of bytes?
3. How does RRF fuse vector and full-text results?
4. What happens when the same `content_hash` is re-uploaded?
5. Why must citations point to real `chunk_id`s?

**Optional extensions:** fine-tuned embedding models, query expansion / query rewriting, agentic RAG (multi-step retrieval), citations with page numbers, document access control lists (ACLs) beyond tenant_id, multimodal (images), eval-as-a-service.

**Authoritative sources:** pgvector documentation, "Retrieval-Augmented Generation" (Lewis et al.), RRF (Cormack et al.), OTel semantic conventions, SSE spec, `slog` documentation.

### 9. Deeper Study Topics

- **Vector search tuning:** HNSW parameters (M, ef_construction, ef_search), IVFFlat vs HNSW, quantization for memory.
- **Fine-tuned embeddings:** domain-specific embedding models and evaluation.
- **Agentic RAG:** multi-hop retrieval, tool use, self-correction loops.
- **Graph RAG:** knowledge graphs combined with vector search.
- **Long-context vs RAG:** when to use large context windows instead of retrieval.
- **Evaluation frameworks:** Ragas, TruLens, LLM-as-judge, faithfulness metrics.
- **Multimodal RAG:** images, audio, video as document sources.

---

## Business Logic, Rules, and Contracts

## Business Logic, Rules, and Contracts

### Domain model, entities, fields, relationships, invariants

- `documents` (id bigserial PK, tenant_id bigint, source text, title text, content_hash bytea, version int default 1, active boolean default true, created_at timestamptz, UNIQUE(tenant_id, source, content_hash)).
- `chunks` (id bigserial PK, document_id → documents on delete cascade, chunk_index int, content text, token_count int, embedding vector(1536), metadata jsonb default '{}', tenant_id bigint, source text, active boolean default true).
- `queries` (id bigserial PK, tenant_id bigint, question text, answer text, model text, prompt_tokens int, completion_tokens int, cost_usd numeric, created_at timestamptz).

Invariants: `content_hash` + `source` + `tenant_id` uniquely identify a document version (idempotency key); a changed document becomes a new version and old chunks are deactivated (`active = false`); every chunk carries `tenant_id` for multi-tenancy/ACL (no shared index across tenants).

### Main workflows and state transitions

- Ingest: upload (Markdown/HTML/PDF) → parse → metadata → recursive chunking with overlap → embed → index into pgvector → `documents.version` incremented, old chunks deactivated.
- Query: user question → embed → hybrid retrieval (pgvector HNSW vector search + PostgreSQL full-text `ts_rank_cd`) → RRF fusion → optional rerank (cross-encoder) → build prompt with citations → LLM generate → SSE stream + citations → log cost/tokens.
- Eval: golden set → recall@k, MRR, faithfulness (LLM judge + manual sample) → CI regression.

### Tenant isolation, authentication, authorization, and ownership rules

- Multi-tenancy: every document/chunk/query carries `tenant_id`; all queries filter by `tenant_id`. No shared index across tenants (a selective filter must include `tenant_id` to avoid leaks and recall loss).
- No authentication in MVP (auth belongs to TaskFlow/Mesh); `tenant_id` passed as a header/claim.

### Validation rules and edge cases

- Chunking: chunk by runes (not bytes) to avoid cutting UTF-8 characters; overlap 10–20%; chunk metadata: `document_id`, `chunk_index`, `section`, `token_count`, `tenant_id`, `source`.
- Embeddings: batch requests (one text at a time is expensive); cache by `content_hash`; store `embedding_model` version (changing it means re-indexing); `vector_cosine_ops` + `<=>` (no normalization needed) OR normalization + `vector_ip_ops` + `<#>` — never mix.
- Vector search: `ef_search` default 40; filters together with ANN (selective filter → iterative scan/partial index); measure `recall@k` on a golden set.
- Hybrid search: RRF `score = Σ 1/(k + rank_i)`, `k ≈ 60`; tie-break by `id` for determinism; rerank top-20 → top-5 (optional, adds latency/cost).
- Generation: citations `[source: chunk_id]`; refusal ("I do not know") when no answer; prompt injection protection (documents are untrusted data; separate instructions, restrict tools); context limit (5–10 chunks); streaming via SSE with context cancellation.

### API, database, event, and messaging contracts

**HTTP (REST API):**

| Method | Path | Body | Success | Errors |
|---|---|---|---|---|
| `POST` | `/v1/documents` | file + metadata | `201` Document | `400/422/429` |
| `GET` | `/v1/documents/{id}` | — | `200` Document | `404` |
| `POST` | `/v1/query` | `{question, tenant_id, top_k?}` | `200` Answer + citations (SSE) | `400/422/429` |
| `GET` | `/v1/search` | `{q, tenant_id, top_k?}` | `200` chunks + scores | `400` |

**Database:** PostgreSQL + pgvector is the source of truth for documents/chunks. S3 stores raw documents. ClickHouse (analytics) optional.

**Kafka:** topic `documents-ingest` — key = `document_id`, value = ingest event. At-least-once; idempotent consumer via `content_hash`.

### Idempotency rules, retries, timeouts

- Ingest idempotency: re-uploading the same `content_hash` + `source` + `tenant_id` does not create duplicates; a changed document creates a new `version` and deactivates old chunks.
- Embedding cache by `content_hash`: re-indexing does not pay for the same texts twice.
- LLM calls: timeouts + fallback (Python sidecar outage); idempotent where possible.

### Transaction boundaries, locking, isolation level, consistency

- Document + chunks written in one PostgreSQL transaction.
- Read Committed default; pgvector HNSW is eventually consistent for fresh inserts (merge timing).
- `FOR UPDATE` on document version when re-uploading to avoid lost updates.

### Event contracts (Kafka ingest)

- Topic `documents-ingest`: key = `document_id`, value = JSON ingest event (`document_id`, `source`, `content_hash`, `tenant_id`, `url`, `updated_at`).
- Consumer: chunker → embedder → pgvector; idempotent via `content_hash`.

### Money, time, and precision rules

- Cost tracking: `prompt_tokens`, `completion_tokens`, `cost_usd` per query; token budget per request.
- Latency: p95/p99 per stage (ingest, embed, retrieve, rerank, generate).
- Timestamps: `timestamptz`.

### Explicit out-of-scope items and non-goals

- No authentication (tenant_id header only in MVP).
- No fine-tuning; models called over HTTP or Python sidecar.
- No production vector DB (Qdrant/Weaviate) in MVP — pgvector is sufficient up to millions of chunks.
- No real-time voice/video.

---

## Acceptance Criteria

### M0. Skeleton — 6 h

- [ ] API, PostgreSQL + pgvector, Kafka ingest.
- [ ] Schema with `documents`, `chunks`, `queries`.
- [ ] Config, health, logs, Docker.
- [ ] **Verification:** `docker compose up` brings up the API and DB; the `vector` extension is enabled.

### M1. Ingestion and chunking — 8 h

- [ ] Markdown/HTML/PDF upload, parsing, metadata.
- [ ] Recursive chunking with overlap, parent-child.
- [ ] Idempotency by `content_hash`.
- [ ] Document versions, deactivation of old chunks.
- [ ] **Verification:** re-uploading does not create duplicates; a changed document updates its chunks.

### M2. Embeddings and index — 10 h

- [ ] An `Embedder` interface, an HTTP provider + a fake for tests.
- [ ] Batch, retry, cache by `content_hash`.
- [ ] pgvector HNSW, backfill.
- [ ] Model version in the schema.
- [ ] **Verification:** 10k chunks are indexed; re-indexing uses the cache.

### M3. Retrieval — 10 h

- [ ] Vector search, filters by `tenant_id`/`source`.
- [ ] Full-text search (`tsvector` + `ts_rank_cd`).
- [ ] RRF, top-k, optional rerank.
- [ ] A seed golden set (~20 questions), recall@5, latency measurement.
- [ ] **Verification:** hybrid improves recall@5 over vector-only on the seed golden set.

### M4. Generation — 8 h

- [ ] A prompt with citations and refusal.
- [ ] SSE streaming, cancellation.
- [ ] Prompt injection protection, context limit.
- [ ] The answer contains `chunk_id`/URL.
- [ ] **Verification:** without context the answer refuses to answer; citations point to real chunks.

### M5. Eval and observability — 10 h

- [ ] Expand the golden set to 50+ questions; recall@k, MRR.
- [ ] Faithfulness (LLM judge + manual sample).
- [ ] OTel spans per stage, tokens, cost.
- [ ] CI eval regression.
- [ ] A Python eval script called from Go over HTTP (or an explicit "Go only" decision with a rationale).
- [ ] **Verification:** a chunking change is visible in the numbers; the trace shows the request cost.

### M6. Capstone integration — 8 h

- [ ] A Helm chart, deployment to kind.
- [ ] Load test, p95 SLO.
- [ ] Runbook: provider unavailable, empty index, cost increased.
- [ ] Demo: 5 questions with citations.
- [ ] Mock interview and project defense.
- [ ] **Verification:** the service is deployed, answers with citations, and eval and SLO are documented.

### Definition of Done

- [ ] Ingestion is idempotent; documents are versioned.
- [ ] Chunking with overlap and metadata; the strategy is justified.
- [ ] Embeddings are cached, and the model is versioned.
- [ ] pgvector HNSW; filters do not break recall.
- [ ] Hybrid retrieval and (optionally) rerank with measurements.
- [ ] Answers with citations and refusal; injection protection.
- [ ] Golden set, recall@k, faithfulness, latency, and cost in CI/dashboard.
- [ ] Helm deployment, SLO, runbook.
