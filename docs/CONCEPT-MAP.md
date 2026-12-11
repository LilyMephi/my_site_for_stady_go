# CONCEPT-MAP: темы, понятия и теоретические основы

**Дата:** 08.12.2026
**Фаза:** 1 (карта тем и теоретических основ).
**Назначение:** показать, где каждая тема объяснена, насколько глубоко, что является
предпосылкой и где остались пробелы.

## 1. Шкала глубины

| Балл | Значение |
|---|---|
| 0 | Темы нет. |
| 1 | Упоминание без объяснения. |
| 2 | Базовое объяснение, достаточно для старта. |
| 3 | Рабочая теория: механика, примеры, trade-offs, failure modes. |
| 4 | Глубокая теория: внутренности, сравнения, источники, пограничные случаи. |

Сейчас **ни одна тема не достигает 4**: это честный уровень курса. Цель Phase 5 — довести
ключевые темы до 4, а не раздуть все.

## 2. Карта тем

### 2.1. Go: язык, конкурентность, runtime

| Понятие | Где объяснено | Глубина | Предпосылки |
|---|---|---:|---|
| `context`, отмена, дедлайны | 01 §3.2, 3.3 | 3 | базовая горутина |
| `errors`, `%w`, `Is/As/Join` | 01 §3.3 | 3 | интерфейсы |
| `net/http`, middleware, shutdown | 01 §3.2 | 4 | HTTP |
| `log/slog`, `Handler`, `Record`, `LogValuer` | 01 §3.10 | 4 | интерфейсы |
| GC, `GOGC`, `GOMEMLIMIT` | 05 §3.4, 3.10 | 3 | память, аллокации |
| Escape analysis, аллокации | 05 §3.3 | 3 | указатели |
| GMP, `GOMAXPROCS` | research 01 | 2 | горутины |
| Каналы, `select` | glossary, research 01 | 1 | горутины |
| `sync`, `atomic`, memory model | research 01 | 2 | конкурентность |
| `errgroup`, `singleflight` | glossary | 1 | горутины |
| Generics | — | 0 | интерфейсы |

**Пробелы:** каналы/`select`/`sync` не имеют отдельного раздела; generics не объяснены.
**Проекты:** 01 (база), 05 (performance).

### 2.2. HTTP/REST и надёжность API

| Понятие | Где объяснено | Глубина | Предпосылки |
|---|---|---:|---|
| Методы, safe/idempotent, коды | 01 §3.2 | 3 | HTTP |
| Таймауты, shutdown | 01 §3.2 | 3 | `net/http` |
| `ETag`/`If-Match` | 01 §3.2 | 3 | HTTP |
| Идемпотентность, retry | 01 §3.6 | 3 | HTTP, БД |
| Rate limit | 01 §3.6, 07 §3.5 | 3 | Redis/память |
| Middleware/recovery, request ID | 01 §3.2 | 4 | `net/http` |
| Graceful shutdown, K8s/Compose budget | 01 §3.2 | 4 | `net/http`, сигналы |
| JWT, refresh, RBAC, tenant isolation | 01 §3.9 | 4 | HTTP, crypto |
| Docker Compose, GitHub Actions | 01 §3.7 | 3 | Docker, CI |
| HTTP/2, flow control | research 02 | 2 | HTTP |
| SSE/WebSocket | 07 §3.4 | 2 | streaming |
| CORS/CSRF/security headers | research 02, 07 §3.5 | 2 | HTTP |

**Пробелы:** HTTP/3/QUIC, CORS/CSRF specifics, Problem Details (RFC 9457) как контракт.
**Проекты:** 01 (основной), 07 (proxy).

### 2.3. PostgreSQL, SQL, транзакции

| Понятие | Где объяснено | Глубина | Предпосылки |
|---|---|---:|---|
| Схема, индексы, keyset | 01 §3.4 | 3 | SQL |
| MVCC, VACUUM | 01 §3.4, research 03 | 3 | транзакции |
| Изоляция RC/RR/Serializable, SSI | 01 §3.4, 04 §3.3 | 3 | MVCC |
| Блокировки, дедлоки | 04 §3.4, 04 §3.10 | 3 | транзакции |
| `EXPLAIN (ANALYZE, BUFFERS)` | 01 §3.4 | 3 | индексы |
| Пул `pgxpool`/`database/sql` | 01 §3.4 | 3 | Go, БД |
| Партиционирование, репликация | — | 0 | БД |
| Logical decoding/CDC | 02 §3.3 | 1 | WAL |

**Пробелы:** partitioning, replication, logical decoding, `pg_stat_statements` как практика.
**Проекты:** 01, 04; 02/03/05/08 используют SQL.

### 2.4. Kafka, event-driven, Redis, ClickHouse

| Понятие | Где объяснено | Глубина | Предпосылки |
|---|---|---:|---|
| Лог, партиции, offset | 02 §3.1 | 3 | брокеры |
| Consumer groups, rebalance | 02 §3.1, 3.9 | 3 | партиции |
| ISR, `acks`, `min.insync.replicas` | 02 §3.9 | 3 | репликация |
| Idempotent producer, transactions | 02 §3.9 | 3 | producer/consumer |
| Outbox, `SKIP LOCKED` | 02 §3.3 | 3 | БД, Kafka |
| DLQ, retry, backpressure | 02 §3.4 | 3 | consumer |
| Redis cache/TTL/lock/rate limit | 02 §3.5 | 3 | Redis |
| ClickHouse MergeTree/MV | 02 §3.6 | 3 | OLAP |
| Schema registry | 02 §3.9 | 2 | Avro/Protobuf |
| CDC/Debezium | 02 §3.3 | 1 | WAL |
| Kafka Streams | — | 0 | Kafka |

**Пробелы:** CDC, Kafka Streams, replay/DLQ-процедуры, schema evolution.
**Проекты:** 02 (основной), 04 (outbox), 08 (ingest).

### 2.5. gRPC/protobuf, Kubernetes, Helm, Terraform, GitOps

| Понятие | Где объяснено | Глубина | Предпосылки |
|---|---|---:|---|
| proto3, reserved, compatibility | 03 §3.1 | 3 | IDL |
| gRPC unary/streaming, deadlines | 03 §3.2 | 3 | HTTP/2 |
| Interceptors, health, graceful stop | 03 §3.2 | 3 | gRPC |
| Service discovery, headless, retry | 03 §3.3–3.4, 3.9 | 3 | K8s |
| HTTP/2 limits, resolver/balancer | 03 §3.9 | 3 | gRPC |
| K8s probes, resources, HPA, PDB | 03 §3.6 | 3 | контейнеры |
| EndpointSlice, NetworkPolicy, QoS | 03 §3.9 | 2 | K8s |
| controller-runtime, CRD, finalizers | 06 §3.1–3.4 | 3 | K8s API |
| SSA, conversion, CEL, envtest | 06 §3.10 | 2 | CRD |
| Helm, Terraform, Argo CD | 06 §3.6–3.8, 3.10 | 3 | K8s/IaC |

**Пробелы:** conversion webhook практика, CEL, envtest, ApplicationSet, multi-cluster.
**Проекты:** 03, 06; 08 (Helm).

### 2.6. Финтех: ledger, изоляция, антифрод

| Понятие | Где объяснено | Глубина | Предпосылки |
|---|---|---:|---|
| Деньги, minor units | 04 §3.1, 3.10 | 3 | типы |
| ISO 4217 exponents | 04 §3.10 | 3 | валюты |
| Double-entry, инварианты | 04 §3.2 | 3 | БД |
| Изоляция, write skew, SSI | 04 §3.3, 3.10 | 3 | PostgreSQL |
| Блокировки, дедлоки | 04 §3.4, 3.10 | 3 | PostgreSQL |
| Идемпотентность | 04 §3.5 | 3 | HTTP/БД |
| Сверка, компенсации | 04 §3.6 | 3 | ledger |
| Антифрод | 04 §3.7 | 2 | правила/Redis |
| Chart of accounts, suspense | 04 §3.10 | 2 | учёт |
| AML/KYC, PCI/PSD2 | research 06 | 1 | регуляторика |

**Пробелы:** AML/KYC, PCI/PSD2, FX, chargeback-процессы.
**Проекты:** 04.

### 2.7. Observability, SRE, performance

| Понятие | Где объяснено | Глубина | Предпосылки |
|---|---|---:|---|
| Benchmarks, `benchstat` | 05 §3.1 | 3 | Go testing |
| pprof, профили | 05 §3.2 | 3 | runtime |
| Аллокации, escape analysis | 05 §3.3 | 3 | память |
| GC, `GOMEMLIMIT` | 05 §3.4, 3.10 | 3 | runtime |
| Утечки горутин | 05 §3.5 | 3 | горутины |
| k6, нагрузка | 05 §3.6, 3.10 | 3 | HTTP |
| SLI/SLO, error budget | 05 §3.7, 3.10 | 3 | метрики |
| Burn rate | 05 §3.10 | 3 | SLO |
| Prometheus histogram | 05 §3.10 | 3 | метрики |
| OTel, sampling | 05 §3.8, 3.10 | 3 | трейсы |
| `runtime/metrics`, `runtime/trace` | 05 §3.10 | 2 | runtime |

**Пробелы:** native histograms, tail sampling, стоимость наблюдаемости.
**Проекты:** 05 (основной), 02/03/07/08.

### 2.8. TLS/PKI, сеть, Linux, eBPF

| Понятие | Где объяснено | Глубина | Предпосылки |
|---|---|---:|---|
| TLS 1.3 handshake | 07 §3.1 | 3 | криптография |
| Сертификаты, SAN, SNI, ALPN | 07 §3.1 | 3 | TLS |
| mTLS, revocation | 07 §3.2 | 3 | PKI |
| `crypto/tls`, `x509` | 07 §3.3, 3.10 | 3 | Go |
| Reverse proxy, timeouts | 07 §3.4 | 3 | HTTP |
| Rate limit, breaker, pooling | 07 §3.5–3.6 | 3 | HTTP |
| Hot reload, Linux tools | 07 §3.7 | 3 | Linux |
| eBPF | 07 §3.8, 3.10 | 2 | ядро |
| CT/OCSP/ECH, SPIFFE/HSM | 07 §3.10 | 2 | PKI |
| QUIC/HTTP3 | — | 0 | сеть |

**Пробелы:** QUIC/HTTP3, SPIFFE/SPIRE практика, HSM/KMS.
**Проекты:** 07 (основной), 03/06.

### 2.9. RAG/LLM, векторный поиск, eval

| Понятие | Где объяснено | Глубина | Предпосылки |
|---|---|---:|---|
| RAG pipeline | 08 §3.1 | 3 | LLM/поиск |
| Ingestion, metadata | 08 §3.2 | 3 | парсинг |
| Chunking | 08 §3.3 | 3 | текст |
| Embeddings, distance | 08 §3.4 | 3 | векторы |
| pgvector, HNSW/IVFFlat | 08 §3.5 | 3 | PostgreSQL |
| Hybrid, BM25, RRF | 08 §3.6, 3.12 | 3 | поиск |
| Rerank | 08 §3.6, 3.12 | 3 | модели |
| Citations, refusal, injection | 08 §3.7, 3.12 | 3 | LLM |
| Eval, recall/precision/nDCG | 08 §3.8, 3.12 | 3 | метрики |
| Multi-tenancy/ACL | 08 §3.12 | 2 | pgvector |
| Agentic/graph RAG | — | 0 | RAG |

**Пробелы:** agentic/graph RAG, multi-tenancy практика, human eval.
**Проекты:** 08.

### 2.10. Learning science и карьера

| Понятие | Где объяснено | Глубина | Предпосылки |
|---|---|---:|---|
| Retrieval practice | lessons, quiz, `docs/STYLE-GUIDE` | 2 | — |
| Spacing/interleaving | lessons, plan | 1 | retrieval |
| ZPD | `teach`, notes | 1 | — |
| CEFR/English | `RESOURCES`, lessons | 2 | — |
| Mock-интервью | plan, lessons | 2 | проекты |
| STAR/system design | `RESOURCES`, research 10 | 2 | — |

**Пробелы:** явный график повторений, rubric mock-интервью, English-трек по неделям.
**Проекты:** все.

## 3. Матрица «тема × проект»

| Тема | 01 | 02 | 03 | 04 | 05 | 06 | 07 | 08 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Go/runtime | 3 | 2 | 2 | 2 | 3 | 2 | 2 | 2 |
| HTTP/API | 3 | 2 | 2 | 1 | 2 | 0 | 3 | 2 |
| PostgreSQL | 3 | 2 | 1 | 3 | 2 | 0 | 0 | 2 |
| Kafka/events | 0 | 3 | 0 | 1 | 0 | 0 | 0 | 1 |
| gRPC/K8s | 0 | 0 | 3 | 0 | 0 | 3 | 0 | 1 |
| Финтех | 0 | 0 | 0 | 3 | 0 | 0 | 0 | 0 |
| Observability | 1 | 2 | 2 | 1 | 3 | 1 | 2 | 2 |
| TLS/PKI | 0 | 0 | 1 | 0 | 0 | 1 | 3 | 0 |
| RAG/LLM | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 3 |
| Learning design | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |

## 4. Матрица пробелов

| Тип | Где | Что делать |
|---|---|---|
| **Нет** | Generics, partitioning/replication, Kafka Streams, QUIC/HTTP3, agentic/graph RAG | Phase 5: добавить обзор или явно вынести в out of scope. |
| **Поверхностно** | Каналы/`select`/`sync`, CDC, AML/KYC, native histograms, SPIFFE/HSM, multi-tenancy | Phase 5: добавить механику и failure modes. |
| **Дублируется** | Outbox (02/04), идемпотентность (01/04), SLO (05/07) | Оставить один канонический раздел + ссылки. |
| **Противоречит** | Нет явных после P0/P1; eBPF/franz-go/pgvector исправлены | Проверять при каждом ресёрче. |

## 5. Предпосылки

```text
01 TaskFlow
 ├── 02 Pulse        (HTTP, БД, тесты)
 ├── 03 Mesh         (HTTP, БД, Docker)
 │    └── 06 Operator (K8s, gRPC, CI)
 │         └── 07 Gate (TLS, proxy, Linux)
 ├── 04 Ledger       (БД, транзакции)
 │    └── 08 Sage    (БД, Kafka, наблюдаемость)
 └── 05 Beacon       (Go, HTTP, БД)
      └── 07/08      (профилирование, SLO)
```

## 6. Приоритеты Phase 5

1. **01 TaskFlow** — ✅ переписан.
2. **02 Pulse** — ✅ переписан (§3.1–3.9).
3. **03 Mesh** — ✅ переписан (§3.1–3.9).
4. **04 Ledger** — ✅ переписан (§3.1–3.10).
5. **05 Beacon** — ✅ переписан (§3.1–3.10).
6. **06 Operator** — ✅ переписан (§3.1–3.10).
7. **07 Gate** — ✅ переписан (§3.1–3.10).
8. **08 Sage** — ✅ переписан (§3.1–3.12).

**Phase 5 завершён.** Следующая — Phase 6: уроки, справочники, тест и Q&A.

## 7. Критерий готовности темы

Тема считается закрытой, если в её разделе есть:

- mental model;
- механика;
- worked example;
- failure modes;
- trade-offs;
- «Проверь себя»;
- 1–3 первоисточника.

Сейчас это выполнено для проекта 01 и для новых deep-dive разделов 02–08. Для старых разделов
02–08 — задача Phase 5.
