# DOC-AUDIT: теория и документация Middle Go

**Дата:** 08.12.2026
**Область:** `projects/*/PROJECT.md` §3, `projects/*/theory.html`, `lessons/*.html`,
`reference/*.html`, верхнеуровневые `.md`.
**Метод:** инвентаризация, автоматические проверки ссылок/якорей/HTML/JS, сборка теорий в изолированной
копии, сверка ключевых утверждений с первоисточниками, содержательный аудит разделов теории.
**Скиллы:** `research` (первоисточники), `research-paper-writing` (критерии читаемости и
claim-evidence), `karpathy-guidelines` (минимальные хирургические правки и проверяемые критерии).
`teach` из ранней версии аудита в текущем каталоге отсутствует: его роль закрывают
[`STYLE-GUIDE.md`](./STYLE-GUIDE.md) и [`AI-WORKFLOW.md`](./AI-WORKFLOW.md).
**Статус:** Phase 0 завершена. Правки в документацию не вносились, кроме этого отчёта.
**Примечание:** инвентаризация и метрики — снимок до P0-фиксов. Новые файлы (`plan.html`,
`reference/market.html`, `reference/mission.html`, `docs/STYLE-GUIDE.md`) и изменения перечислены
в `CONTENT-AUDIT.md`.

---

## 1. Executive summary

1. **Теория — это конспект, а не полная теория.** 8 проектов, 71 раздел, **8 187 слов**.
   Средний раздел — **115 слов**, медиана — 110, минимум — 39, максимум — 333.
   Теория занимает ~12% всей документации; остальное — планы, уроки, рынок и справочники.
2. **Сборка теорий 02–08 здорова:** `theory.html` синхронны с `PROJECT.md` §3, повторный запуск
   `build_theory.py` не меняет файлы (идемпотентен).
3. **Теория 01 — ручная и не покрыта сборкой:** в `theory.html` есть текст, которого нет в `PROJECT.md`
   (например, Dockerfile-пример и интервью-вставки). Два источника истины расходятся.
4. **Критично для сайта:** множество ссылок ведут на `PROJECT.md` и другие `.md`. GitHub Pages отдаёт
   Markdown как текст, поэтому пользователь уходит со стилизованной страницы в сырой файл.
5. **Фактические ошибки/риски:** Go 1.26 указана как актуальная (на 08.12.2026 актуальна **1.27.4**);
   `MaxPollRecords` приписан franz-go как опция (в franz-go это метод `PollRecords(ctx, N)`);
   версии eBPF (4.19/5.2) не подтверждаются README `cilium/ebpf`; pgvector требует уточнения
   поведения 0.8.x vs 1.0.
6. **Глоссарий расходится:** `GLOSSARY.md` — 23 термина, `reference/glossary.html` — 27;
   ещё ~26 используемых терминов не определены (HNSW, BM25, RRF, MVCC, error budget, finalizer,
   webhook, eBPF, prompt injection, recall@k, faithfulness, leader election, SSA, WAL, DLQ и др.).
7. **Нет docs-CI:** workflow только деплоит сайт; сборка теорий, ссылки, HTML и Markdown не проверяются.
8. **Хорошая база:** 0 битых внутренних ссылок, у всех страниц кроме `index.html` есть `h1`,
   `lang`, `viewport`; дублирующихся `id` нет; print-CSS присутствует; JS проходит `node --check`.

---

## 2. Scope, метод и шкала

### 2.1. Что проверялось

- Все `.md`, `.html`, `.js`, `.css`, `.py`, `.yml` в репозитории (без `.git`).
- Внутренние ссылки и якоря.
- Структура HTML: `h1`, `h2`, `h3`, `lang`, `viewport`, дубли `id`, изображения без `alt`.
- Markdown: заголовки, code fences, таблицы, дубли абзацев.
- Сборка: `python3 scripts/build_theory.py` в копии репозитория, повторный запуск, diff.
- JS: `node --check` для всех `assets/*.js`.
- Факты: Go, PostgreSQL, pgvector, franz-go, PostgreSQL FTS, eBPF.
- Содержание: объём и покрытие тем по каждому проекту.

### 2.2. Шкала серьёзности

| Уровень | Значение |
|---|---|
| **Critical** | Ломает обучение или сайт; исправлять до переписывания теории. |
| **Major** | Заметно снижает полноту/достоверность; исправлять в Phase 2/5. |
| **Minor** | Полировка, доступность, удобство; можно позже. |

### 2.3. Шкала глубины темы

| Балл | Значение |
|---|---|
| 0 | Темы нет. |
| 1 | Упоминание без объяснения. |
| 2 | Базовое объяснение, достаточно для старта. |
| 3 | Рабочая теория: механика, примеры, trade-offs. |
| 4 | Глубокая теория: внутренности, failure modes, источники, сравнения. |

**Важно:** матрица ниже — оценка аудитора по тексту, а не точная наука. Она нужна, чтобы приоритизировать
ресёрч и переписывание.

---

## 3. Baseline-метрики

### 3.1. Документация по категориям

| Категория | Файлов | Слов | ~Чтение (200 сл/мин) | Комментарий |
|---|---:|---:|---:|---|
| Верхнеуровневые `.md` | 8 | 8 519 | 42.6 мин | README, MISSION, NOTES, GLOSSARY, RESOURCES, DEPLOY, CONTENT-AUDIT, рынок |
| Learning records | 2 | 242 | 1.2 мин | Короткие, по формату |
| `projects/*/PROJECT.md` | 8 | 16 034 | 80.2 мин | Планы M0–M6 сильные, теория — ~8 187 слов |
| `projects/*/README.md` | 8 | 1 327 | 6.6 мин | Короткие, статус/запуск |
| `lessons/*.html` | 11 | 16 831 | 84.2 мин | Брифинги, тест, Q&A |
| `reference/*.html` | 4 | 4 703 | 23.5 мин | Словарь, шпаргалка, стек, гид |
| `projects/*/theory.html` | 8 | 19 307 | 96.5 мин | HTML-версии теории; 01 — ручная |
| `index.html` | 1 | 44 | 0.2 мин | Редирект |

**Итого:** ~67 000 слов. Это большой курс, но теория в нём — меньшая часть.

### 3.2. Теория по проектам

| Проект | Разделов | Слов теории | Ср. слов/раздел | Источников | Комментарий |
|---|---:|---:|---:|---:|---|
| 01 TaskFlow | 8 | 1 392 | 174 | 7 | Самый объёмный; есть PostgreSQL-раздел на 333 слова |
| 02 Pulse | 8 | 963 | 120 | 7 | Kafka/outbox/Redis/ClickHouse |
| 03 Mesh | 8 | 914 | 114 | 6 | gRPC/K8s/Helm |
| 04 Ledger | 9 | 1 234 | 137 | 7 | Double-entry/изоляция/антифрод |
| 05 Beacon | 9 | 856 | 95 | 8 | pprof/GC/k6/SLO |
| 06 Operator | 9 | 892 | 99 | 7 | reconcile/CRD/Terraform/GitOps |
| 07 Gate | 9 | 925 | 103 | 8 | TLS/PKI/proxy/Linux/eBPF |
| 08 Sage | 11 | 1 011 | 92 | 8 | RAG/pgvector/hybrid/eval |
| **Всего** | **71** | **8 187** | **115** | **58** | Медиана 110; min 39; max 333 |

**Самые короткие разделы (39–64 слова):**

- 02 §3.7 «Наблюдаемость пайплайна» — 39
- 06 §3.6 «Helm: упаковка оператора» — 39
- 08 §3.10 «Go и Python: границы» — 42
- 03 §3.5 «Наблюдаемость между сервисами» — 45
- 08 §3.9 «Наблюдаемость и стоимость» — 45
- 05 §3.8 «Трейсы и логи» — 47
- 06 §3.8 «GitOps и CI/CD» — 54
- 08 §3.1 «RAG как пайплайн» — 58
- 05 §3.5 «Утечки горутин» — 60
- 03 §3.7 «Helm и локальный кластер» — 62
- 05 §3.9 «Метод оптимизации» — 62
- 07 §3.8 «eBPF: обзор и границы» — 62
- 06 §3.5 «Webhooks и RBAC» — 64
- 08 §3.2 «Ingestion и парсинг» — 64
- 01 §3.7 «Docker и CI» — 73

Это не обязательно плохо: обзорные разделы могут быть короткими. Но для тем, где нужна механика
(Kafka ISR, PostgreSQL MVCC, GC, eBPF, eval RAG), 40–60 слов недостаточно.

### 3.3. HTML/JS baseline

| Проверка | Результат |
|---|---|
| HTML-страниц | 23 |
| `h1` ровно один | 22/23; исключение — `index.html` (редирект) |
| `lang="ru"` | 23/23 |
| `viewport` | 22/23; нет у `index.html` |
| Дубли `id` | 0 |
| Изображения без `alt` | 0 (изображений нет) |
| Навигация | 7 ссылок на всех страницах, кроме `index.html` |
| Print-CSS | есть (`assets/course.css:959`) |
| `:focus`/`:focus-visible` | 5 правил |
| Тёмная тема | нет (не обязательно) |
| JS `node --check` | 6/6 OK |
| `localStorage` | обёрнут в `try/catch`; схема прогресса `version: 1` |
| XSS-риск в JS | явного нет: данные для `innerHTML` — внутренние; поиск Q&A использует `textContent` |

---

## 4. Матрица тем и теоретических основ

### 4.1. Матрица «тема × проект»

| Тема | 01 | 02 | 03 | 04 | 05 | 06 | 07 | 08 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Go: язык, конкурентность, runtime | 3 | 2 | 2 | 2 | 3 | 2 | 2 | 2 |
| HTTP/REST и надёжность API | 3 | 2 | 2 | 1 | 2 | 0 | 3 | 2 |
| PostgreSQL, SQL, транзакции | 3 | 2 | 1 | 3 | 2 | 0 | 0 | 2 |
| Kafka, event-driven, Redis, ClickHouse | 0 | 3 | 0 | 1 | 0 | 0 | 0 | 1 |
| gRPC/protobuf, Kubernetes, Helm | 0 | 0 | 3 | 0 | 0 | 3 | 0 | 1 |
| Финтех: ledger, изоляция, антифрод | 0 | 0 | 0 | 3 | 0 | 0 | 0 | 0 |
| Observability/SRE/performance | 1 | 2 | 2 | 1 | 3 | 1 | 2 | 2 |
| TLS/PKI, сеть, Linux, eBPF | 0 | 0 | 1 | 0 | 0 | 1 | 3 | 0 |
| RAG/LLM, векторный поиск, eval | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 3 |
| Learning design: mental models, retrieval | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |

**Вывод:** ни одна тема не достигает 4. Многие темы закрыты одним проектом (Kafka — 02, финтех — 04,
TLS — 07, RAG — 08). Это нормально для курса, но означает, что «полная теория» должна либо углублять
ядро в каждом проекте, либо явно ссылаться на соседний проект.

### 4.2. Что уже хорошо

- **Структура:** у каждого проекта есть §1 цель, §2 результаты, §3 теория, §4 план M0–M6, §5 DoD,
  §6 вопросы, §7 источники.
- **Практичность:** теория привязана к milestone'ам и acceptance-критериям.
- **Trade-offs:** в каждом проекте есть таблица решений и список частых ошибок.
- **Рынок:** §1 ссылается на `go_middle_market.md`; проценты и цитаты вакансий.
- **Источники:** 6–8 на проект, в основном первоисточники.
- **Язык:** русский текст, английские термины; это соответствует `MISSION.md` и `NOTES.md`.

### 4.3. Чего не хватает по темам

#### Go: язык, конкурентность, runtime

**Есть:** context, errors, interfaces, `net/http`, тесты, pprof, GC, аллокации, утечки горутин.
**Нет/поверхностно:**

- GMP-планировщик: G/M/P, локальные очереди, work-stealing, `GOMAXPROCS`, блокировки, syscalls.
- Memory model: happens-before, `sync/atomic`, гонки, `-race`.
- Каналы и `select`: буферизация, закрытие, `nil`-каналы, `default`, fairness, утечки.
- `sync`: `Mutex`, `RWMutex`, `WaitGroup`, `Once`, `Pool`, `Map`, `Cond`, `atomic` типы.
- `context`: `WithCancelCause`, `WithoutCancel`, `AfterFunc`, `Cause`, правильные паттерны.
- `errgroup`, `singleflight`, `semaphore`, `worker pool`, `fan-in/fan-out`, `pipeline`.
- Generics: type parameters, constraints, когда не нужны.
- Тесты: `t.Cleanup`, `t.Parallel` pitfalls, fuzzing, `testing/synctest`, `httptest`, `testcontainers`.
- Современный runtime: `sync.WaitGroup.Go`, `runtime.AddCleanup`, `unique`, `weak`, Green Tea GC
  (проверить статус в Go 1.27), `GOMEMLIMIT` + `GOGC`.
- `go.mod`/`go.work`, версионирование, `toolchain`, `GOFLAGS`, `govulncheck`.

**Проекты:** 01 (база), 05 (performance), остальные используют Go без теории.

#### HTTP/REST и надёжность API

**Есть:** таймауты, graceful shutdown, middleware, ошибки/коды, идемпотентность, rate limit, retry,
keyset-пагинация, `MaxBytesReader`, `DisallowUnknownFields`.
**Нет/поверхностно:**

- RFC 9110: safe/idempotent методы, 201/202/204, `Location`, `Retry-After`, `Allow`.
- Кэширование: `ETag`, `If-None-Match`, `If-Match`, `Cache-Control`, `Vary`.
- Content negotiation, `Accept`, `Content-Type`, JSON:API/Problem Details (RFC 9457).
- HTTP/2 и HTTP/3, multiplexing, flow control, `GOAWAY`, keep-alive.
- SSE и WebSocket: таймауты, backpressure, cancellation, `Flusher`.
- Безопасность: CORS, CSRF, security headers, JWT validation (alg, exp, iss, aud, key rotation),
  bcrypt/argon2id параметры, OWASP API Top 10.
- Пул соединений: `MaxConns`, `MaxConnLifetime`, `MaxConnIdleTime`, `HealthCheckPeriod`.
- Наблюдаемость: RED-метрики, трейсы, `traceparent`, логи с request ID.

**Проекты:** 01 (основной), 07 (proxy), 02/03/05/08 (используют HTTP).

#### PostgreSQL, SQL, транзакции

**Есть:** схема, индексы, `EXPLAIN`, keyset, N+1, транзакции, оптимистичная блокировка, миграции,
уровни изоляции, write skew, блокировки, дедлоки.
**Нет/поверхностно:**

- MVCC: версии строк, `xmin/xmax`, vacuum, bloat, freeze, `pg_stat_activity`.
- Уровни изоляции: SSI, `SERIALIZABLE`, read-only deferrable, `40001`/`40P01`/`23505`/`23P01`.
- Режимы блокировок: `FOR UPDATE`, `FOR NO KEY UPDATE`, `FOR SHARE`, `FOR KEY SHARE`,
  `NOWAIT`, `SKIP LOCKED`, `pg_locks`, `lock_timeout`, `deadlock_timeout`.
- Индексы: B-tree, GIN, GiST, BRIN, hash, partial, covering, expression, multicolumn, bloom.
- Planner: cost model, statistics, `EXPLAIN (ANALYZE, BUFFERS)`, `pg_stat_statements`, hints.
- Партиционирование, репликация, logical decoding, PITR, backup/restore.
- Пул: `pgxpool`, `database/sql`, `MaxConns`, `MinConns`, `MaxConnLifetime`, `MaxConnIdleTime`.
- Миграции: expand/contract, zero-downtime, `CREATE INDEX CONCURRENTLY`, locks.
- `COPY`, batch insert, `unnest`, `ON CONFLICT`, `RETURNING`, CTE, window functions.

**Проекты:** 01, 04; 02/03/05/08 используют SQL.

#### Kafka, event-driven, Redis, ClickHouse

**Есть:** лог, партиции, offset, consumer groups, rebalance, at-least-once, exactly-once, outbox,
`SKIP LOCKED`, DLQ, backpressure, Redis cache/lock/rate limit, ClickHouse MergeTree/MV.
**Нет/поверхностно:**

- Репликация: leader/follower, ISR, `min.insync.replicas`, `acks=all`, unclean leader election.
- Producer: `enable.idempotence`, `max.in.flight`, retries, delivery timeout, batching, compression.
- Transactions: `transactional.id`, `read_committed`, `sendOffsetsToTransaction`, EOS.
- Rebalance: eager vs cooperative sticky, static membership, `group.instance.id`, session timeout.
- Offset: `auto.offset.reset`, commit sync/async, `__consumer_offsets`, retention.
- Retention/compaction, tombstones, schema registry compatibility, Avro/Protobuf.
- Lag: `kafka-consumer-groups`, Burrow, exporter, per-partition lag, consumer health.
- Outbox: cleanup/partitioning, ordering, relay scaling, CDC/Debezium, inbox.
- Redis: eviction policies, persistence (RDB/AOF), cluster, hot key, cache stampede/penetration/avalanche,
  Redlock caveats, Lua atomicity.
- ClickHouse: `ORDER BY` vs primary key, `ReplacingMergeTree`, `SummingMergeTree`, projections,
  TTL, `FINAL`, async inserts, deduplication, distributed tables.

**Проекты:** 02 (основной), 04 (outbox), 08 (Kafka ingest).

#### gRPC/protobuf, Kubernetes, Helm

**Есть:** proto3, reserved, optional/oneof/map, wire compatibility, `buf`, unary/streaming, deadlines,
metadata, status codes, interceptors, health, graceful stop, service discovery, headless, retries,
breaker, bulkhead, load shedding, probes, resources, HPA, PDB, Helm, kind.
**Нет/поверхностно:**

- HTTP/2: frames, streams, flow control, `MaxConcurrentStreams`, `InitialWindowSize`, keepalive,
  `GOAWAY`.
- gRPC limits: `MaxRecvMsgSize`, `MaxSendMsgSize`, `MaxHeaderListSize`, `MaxConnectionIdle`,
  `MaxConnectionAge`.
- Resolver/balancer API: `pick_first`, `round_robin`, `least_request`, `dns:///`, `passthrough`.
- Retry/hedging policy, `WaitForReady`, `grpc.NewClient` vs `Dial`, `WithBlock`, `WithReturnConnectionError`.
- Error details: `status.WithDetails`, `errdetails`, mapping to HTTP, `grpc-gateway`.
- Protobuf: enum compatibility, `reserved` ranges, `Any`, JSON mapping, `buf lint` rules, `buf breaking`.
- Kubernetes: control plane, informers, workqueue, `EndpointSlice`, `NetworkPolicy`, QoS, eviction,
  `topologySpreadConstraints`, affinity/taints, `Gateway API`, RBAC, `PodSecurity`.
- Helm: hooks, CRD install order, `values.schema.json`, dependencies, OCI, `helm diff`, `helmfile`.

**Проекты:** 03, 06; 08 (Helm-деплой).

#### Финтех: ledger, изоляция, антифрод

**Есть:** minor units, double-entry, инварианты, компенсации, изоляция, write skew, блокировки,
идемпотентность, сверка, аудит, антифрод, ClickHouse.
**Нет/поверхностно:**

- ISO 4217 exponents: не все валюты имеют 2 знака (JPY — 0, KWD — 3); правило «копейки/центы» — упрощение.
- Переполнение `int64`, `math/big`, `numeric`, FX-курсы и округление.
- Chart of accounts, типы счетов, normal balance, trial balance, subledger, period close.
- Suspense accounts, chargebacks, refunds, partial captures, holds, settlement.
- PostgreSQL SSI, lock modes, `pg_locks`, `23P01` exclusion constraints, `SERIALIZABLE` retry.
- Конкурентная идемпотентность: два одинаковых ключа одновременно, `ON CONFLICT` race, TTL ключей.
- Saga/TCC/2PC, outbox/inbox, exactly-once effects, reconciliation three-way.
- AML/KYC, sanctions screening, PCI DSS, PSD2/SCA, fraud model risk, false positives.
- Audit log: tamper-evident, hash chain, retention, GDPR vs financial retention, PII.

**Проекты:** 04.

#### Observability/SRE/performance

**Есть:** benchmarks, pprof, allocations, escape analysis, GC, `GOMEMLIMIT`, goroutine leaks, k6,
SLO/SLI/error budget, burn rate, RED/USE, Prometheus, OTel, traces/logs.
**Нет/поверхностно:**

- `testing.B`: `RunParallel`, `SetBytes`, `StopTimer`, `Cleanup`, `-benchtime`, `-count`, `-cpu`.
- pprof: `-diff_base`, `-base`, `-peek`, `-list`, `-weblist`, `-traces`, `-inuse_space` vs `-alloc_space`,
  labels (`pprof.Do`), `runtime/trace`, `go tool trace`, `GODEBUG`.
- `runtime/metrics`, `debug.SetGCPercent`, `debug.SetMemoryLimit`, `GOMEMLIMIT` + `GOGC`,
  Green Tea GC (проверить статус), `arena`/`unique`/`weak`.
- k6: executors (`ramping-arrival-rate`, `constant-vus`, `shared-iterations`), thresholds, tags,
  `handleSummary`, `xk6`, DNS/TLS/HTTP2.
- Prometheus: histogram buckets, `histogram_quantile` caveats, native histograms, exemplars,
  `rate` vs `irate`, `increase` extrapolation, cardinality, staleness.
- SLO: SLI spec (good events / valid events), error budget policy, multiwindow burn-rate math,
  SLO for dependencies.
- OTel: `TracerProvider`, `BatchSpanProcessor`, `Resource`, semantic conventions, head/tail sampling,
  baggage, log correlation.
- Cost: cardinality, retention, sampling, log volume, trace storage.

**Проекты:** 05 (основной), 02/03/07/08 (частично).

#### TLS/PKI, сеть, Linux, eBPF

**Есть:** TLS 1.3 handshake, сертификаты, SAN, SNI, ALPN, 0-RTT, mTLS, revocation, `crypto/tls`,
ReverseProxy, rate limit, circuit breaker, hot reload, Linux tools, eBPF обзор.
**Нет/поверхностно:**

- TLS 1.2 vs 1.3: cipher suites, key exchange, forward secrecy, session tickets, 0-RTT replay.
- Certificate Transparency, OCSP stapling, CRL/OCSP,Must-Staple, CAA, ECH.
- `x509`: `VerifyOptions`, `DNSName`, `Intermediates`, `KeyUsages`, `ExtKeyUsage`, `CertPool`.
- `tls.Config`: `MinVersion`, `MaxVersion`, `CipherSuites`, `CurvePreferences`, `NextProtos`,
  `GetCertificate`, `GetConfigForClient`, `VerifyConnection`, `VerifyPeerCertificate`, `ClientAuth`,
  `ClientCAs`, `RootCAs`, `SessionTicketsDisabled`, `KeyLogWriter`.
- PKI: path length, name constraints, policy constraints, key usage, CSR, ACME, cert-manager,
  step-ca, Vault, SPIFFE/SPIRE, HSM/KMS, key storage.
- HTTP/2 settings, `http.Transport` defaults, `MaxIdleConnsPerHost` (default 2), `ForceAttemptHTTP2`,
  `SO_REUSEPORT`, systemd socket activation, `sd_notify`.
- Linux: `ss`, `tcpdump`, `strace`, `perf`, `bpftrace`, `lsof`, `ulimit`, `sysctl`, `conntrack`,
  `TIME_WAIT`, ephemeral ports.
- eBPF: CO-RE/BTF, `bpf2go`, `cilium/ebpf`, maps, ringbuf, verifier, `CAP_BPF`, kernel requirements.
- OWASP API Top 10 specifics, request smuggling, SSRF, header injection, supply chain, `govulncheck`.

**Проекты:** 07 (основной), 03/06 (частично).

#### RAG/LLM, векторный поиск, eval

**Есть:** RAG pipeline, ingestion, chunking, embeddings, pgvector, HNSW/IVFFlat, cosine/inner product,
hybrid, BM25, RRF, rerank, citations, refusal, prompt injection, golden set, recall@k, MRR,
faithfulness, LLM-as-judge, cost, SSE, Go/Python boundary.
**Нет/поверхностно:**

- Eval: precision@k, nDCG, MAP, context precision/recall, answer correctness, groundedness,
  answer relevance, toxicity/bias, human eval, inter-annotator agreement, statistical significance.
- LLM-as-judge: bias, calibration, prompt design, pairwise vs pointwise, cost.
- Query: rewriting, HyDE, multi-query, routing, agentic RAG, graph RAG, conversation memory.
- Chunking: semantic, late chunking, contextual retrieval, parent-child, overlap, token budgets.
- BM25: формула, `k1`/`b`, отличие от `ts_rank_cd`, когда нужен ParadeDB/OpenSearch.
- RRF: формула, `k`, weighted RRF, normalization.
- Rerank: cross-encoder vs bi-encoder, BGE/Cohere, latency/cost, top-N.
- pgvector: 0.8.x vs 1.0, `hnsw.ef_search` default 40, `hnsw.max_scan_tuples` 20k,
  `hnsw.scan_mem_multiplier` 1, `maintenance_work_mem`, `CREATE INDEX CONCURRENTLY`,
  `halfvec`, binary quantization, filters/iterative scan, partial index, partitioning.
- Multi-tenancy/ACL: tenant filters, document-level access, leakage.
- Ingestion: PDF/OCR/tables, parsing, metadata, dedup, versioning, deletion, GDPR.
- Cost/latency: token budgets, caching, batching, provider outages, fallback, rate limits.

**Проекты:** 08.

#### Learning design

**Есть:** брифинги, quiz, retrieval practice, mock-интервью, learning records, «Проверь себя» в конце
некоторых страниц.
**Нет/поверхностно:**

- Mental model в начале каждого раздела.
- Worked example: «вот вход, вот шаг, вот результат».
- Failure modes: «что сломается, если...».
- Per-section retrieval: 1–2 вопроса после раздела.
- Spacing/interleaving: план повторений между проектами.
- Явные prerequisites: что нужно знать до раздела.
- Оценка сложности и времени на раздел.

---

## 5. Находки

### 5.1. Critical

#### C-01. Устаревшая версия Go

**Evidence:** `projects/01-taskflow/PROJECT.md:306-307`, `reference/go-cheatsheet.html:240,264`,
`CONTENT-AUDIT.md:13`.
**Факт:** по `https://go.dev/doc/devel/release` Go 1.27.0 вышла 19.08.2026, актуальная патч-версия —
**1.27.4 (10.11.2026)**. Go 1.26.11 тоже поддерживается, но не является «актуальной».
**Влияние:** примеры Dockerfile/CI копируют устаревший образ; текст противоречит первоисточнику.
**Действие:** обновить `golang:1.26` → `golang:1.27`, `go-version: "1.26"` → `"1.27"`, текст
«на декабрь 2026 актуальна 1.26+» → «1.27.x»; обновить запись в `CONTENT-AUDIT.md`; добавить
политику версий (пин minor, проверка при каждом релизе).

#### C-02. Теория слишком тонкая для заявленной цели

**Evidence:** 71 раздел, 8 187 слов, средний раздел 115 слов; 15 разделов короче 75 слов;
самые короткие — 39–64 слова (см. §3.2).
**Влияние:** пользователь приходит за «полной теорией», а получает конспект. Особенно не хватает
механики в темах, где без неё нельзя принять решение: Kafka ISR/acks, PostgreSQL MVCC/SSI,
Go runtime/GC, eBPF, RAG eval.
**Действие:** ввести «контракт раздела теории»: mental model → механика → worked example →
failure modes → trade-offs → check-yourself → источники. Целевой объём — 250–400 слов для
ключевых разделов; 100–150 — для обзорных. Не раздувать искусственно: лучше меньше разделов,
но полных.

#### C-03. Ссылки на сырой Markdown на сайте

**Evidence:** `lessons/0001-project-taskflow.html:97`, `lessons/0009-knowledge-check.html:64` и др.,
`projects/02-pulse/theory.html:356`, футеры `theory.html`.
**Влияние:** GitHub Pages отдаёт `.md` как текст. Пользователь кликает «PROJECT.md §4» и попадает
в сырой файл без навигации и подсветки. Это ломает «читаемость на сайте».
**Действие:** генерировать `plan.html` (полный `PROJECT.md`) или включать план в `theory.html`;
заменить ссылки на `.md` HTML-страницами; оставить Markdown каноническим источником.
Дополнительно — docs-index со ссылками на все HTML-страницы.

#### C-04. Теория 01 — второй источник истины

**Evidence:** `projects/01-taskflow/theory.html` — ручная, 2 958 слов; `PROJECT.md` §3 — 1 392 слова;
сравнение показало ручные вставки (Dockerfile-пример, интервью-фразы, «Практика»).
**Влияние:** правка `PROJECT.md` не обновляет сайт; `theory.html` может уйти вперёд или отстать.
**Действие:** перевести 01 на `build_theory.py` с метаданными в отдельном JSON/front matter и
поддержкой дополнительных блоков; либо добавить `--check`, который сравнивает ключевые разделы
и падает при расхождении. Решить, что канонично: Markdown или HTML.

### 5.2. Major

#### M-01. Глоссарий расходится и не покрывает термины

**Evidence:** `GLOSSARY.md` — 23 термина; `reference/glossary.html` — 27; в HTML есть
«Утечка горутин», «Идемпотентный консьюмер», «GitOps», «Recall@k», `SLO / SLI / error budget`,
которых нет в MD. В теории используются без определения: HNSW, IVFFlat, BM25, RRF, MVCC,
error budget, finalizer, webhook, eBPF, prompt injection, recall@k, faithfulness, leader election,
SSA, WAL, DLQ, schema registry, consumer lag, select, errgroup, singleflight, hedged request,
circuit breaker, token bucket, fixed window, sliding window.
**Влияние:** терминология непоследовательна; новичок не может быстро восстановить смысл.
**Действие:** сделать `GLOSSARY.md` каноническим, расширить до 60–80 терминов, генерировать
`reference/glossary.html`; добавить «не путать» и ссылки на проекты.

#### M-02. `build_theory.py` хранит метаданные и мутирует источники

**Evidence:** `scripts/build_theory.py:26-203` — жёстко заданные `summary`, `sections`, `code`,
`level`; `ensure_md_link`, `ensure_readme_link`, `update_lesson_link` меняют `.md`/`.html`.
**Влияние:** правка теории не обновляет «Конспект в шесть строк»; сборка может неожиданно
менять исходники; нет `--check`.
**Действие:** вынести метаданные в `projects/<id>/theory.meta.json` или front matter; генерировать
summary из Markdown-блока; сделать сборку read-only; добавить `--check` для CI.

#### M-03. Нет docs-CI

**Evidence:** `.github/workflows/pages.yml` только деплоит; нет сборки теорий, линта, проверки ссылок,
HTML-валидации.
**Влияние:** устаревшая теория, битые ссылки и HTML-регрессии попадут на сайт.
**Действие:** добавить workflow: `build_theory.py --check`, markdownlint, link checker,
html-validate, `node --check`.

#### M-04. Противоречие языковой политики

**Evidence:** `README.md:119` — «English by default: README, коммиты и документация — на английском»;
фактически документация русская; `MISSION.md:33` и `NOTES.md:12` говорят «русский учебный текст,
английские термины/код».
**Влияние:** непонятно, на каком языке писать новые документы.
**Действие:** исправить принцип README на «русский учебный текст + English код/термины/коммиты»;
зафиксировать в style guide; отдельно решить язык комментариев в коде.

#### M-05. Фактические неточности

| Утверждение | Где | Первоисточник | Что делать |
|---|---|---|---|
| `MaxPollRecords` — опция franz-go | `projects/02-pulse/PROJECT.md:158` | pkg.go.dev: метод `PollRecords(ctx, maxPollRecords)`, не опция; в Java — `max.poll.records` | Переписать: «`PollRecords(ctx, N)` ограничивает пачку; в Java — `max.poll.records`» |
| eBPF: 4.19+ для kprobe, 5.2+ для CO-RE/BTF | `projects/07-gate/PROJECT.md:205` | `cilium/ebpf` README: >=4.4 should work; CO-RE зависит от BTF | Сверить с docs, смягчить или дать точную ссылку |
| pgvector ≥0.8: включить `hnsw.iterative_scan` | `projects/08-sage/PROJECT.md:164-166` | pgvector README: 0.8.x — включать; 1.0 — по умолчанию; `max_scan_tuples` 20k, `scan_mem_multiplier` 1 | Уточнить поведение версий и дефолты |
| PostgreSQL 16 | `projects/01-taskflow/PROJECT.md:346` | PostgreSQL 19 вышла 19.11.2026 | Зафиксировать политику: пин 16 для стабильности, тест 18/19; или обновить |
| `ts_rank_cd` — не BM25 | `projects/08-sage/PROJECT.md:172` | PostgreSQL docs: cover density | Оставить, добавить ссылку |
| Go 1.22 `ServeMux` patterns | `projects/01-taskflow/PROJECT.md:119` | Go 1.22 feature | Оставить; отличать от «текущей версии Go» |
| Terraform 1.10+ `use_lockfile` | `projects/06-operator/PROJECT.md:221-222` | Нужна проверка по docs | Проверить в Phase 2, не менять до подтверждения |
| HPA в kind требует metrics-server | `projects/03-mesh/PROJECT.md:204`, план M4 | Kubernetes docs | Проверить и добавить ссылку |
| `grpc.NewClient` + ClusterIP не балансирует | `projects/03-mesh/PROJECT.md:151-165` | gRPC docs | Проверить и добавить ссылку |

#### M-06. Пробелы в фундаментальных темах

Сводка по проектам (подробно — §4.3):

- **01:** ETag/If-Match, HTTP caching, 201/202/204, JWT validation, CORS/CSRF, pool sizing,
  observability, migration expand/contract.
- **02:** ISR/acks/idempotent producer/transactions, rebalance protocols, schema registry,
  Redis eviction/persistence, ClickHouse ReplacingMergeTree/projections/TTL.
- **03:** HTTP/2 flow control, gRPC limits, resolver/balancer, retry/hedging policy, error details,
  K8s informers/EndpointSlice/NetworkPolicy/QoS, Helm hooks/CRDs/schema.
- **04:** ISO 4217 exponents, overflow, chart of accounts, suspense/chargebacks, SSI/lock modes,
  idempotency race, saga/TCC, AML/KYC, audit tamper-evidence.
- **05:** advanced `testing.B`, pprof diff/labels, `runtime/trace`, `runtime/metrics`,
  `GOMEMLIMIT`+`GOGC`, modern runtime, k6 executors, histogram caveats, OTel semconv/sampling.
- **06:** informers/workqueue, `observedGeneration`, SSA conflicts, conversion webhook, CEL/admission,
  `envtest`, `MaxConcurrentReconciles`, Helm hooks, Terraform state/modules/drift, Argo CD ApplicationSet.
- **07:** TLS 1.2 vs 1.3, cipher suites, CT/OCSP stapling/ECH, `x509` VerifyOptions, PKI constraints,
  `http.Transport` defaults, `SO_REUSEPORT`, systemd, eBPF CO-RE/bpf2go, OWASP specifics.
- **08:** eval metrics (precision@k, nDCG, context precision/recall), LLM-as-judge bias,
  query rewriting/HyDE, chunking strategies, BM25 formula, RRF, rerank, pgvector tuning/1.0,
  multi-tenancy/ACL, PDF/OCR, cost/latency.

#### M-07. Источники только в конце, без inline-цитат

**Evidence:** `## 7. Источники` в каждом `PROJECT.md`; в теории нет сносок/ссылок на конкретные
утверждения.
**Влияние:** нельзя быстро проверить спорный тезис; читатель не видит, где факт, а где мнение.
**Действие:** добавить inline-ссылки для ключевых claims; помечать «мнение» и «упрощение»;
в конце — список с аннотациями.

#### M-08. Milestones дублируются в `progress.js`

**Evidence:** `assets/progress.js:9+` — жёстко заданные M0–M6; те же шаги в `PROJECT.md` §4.
**Влияние:** переименование milestone в Markdown не обновит прогресс-трекер.
**Действие:** генерировать milestones из единого JSON/Markdown; или добавить проверку.

#### M-09. В теории нет учебных опор

**Evidence:** у каждого проекта есть «Конспект в шесть строк» и «Что дальше», но нет mental model,
worked example, failure modes и per-section «Проверь себя».
**Влияние:** теория читается как справочник, а не как учебный материал; слабее retrieval practice.
**Действие:** добавить шаблон раздела и 1–2 вопроса после каждого ключевого раздела.

#### M-10. Время чтения и уровень указаны непоследовательно

**Evidence:** kicker'ы theory.html — 25–45 минут; текст — 5–15 минут по 200 сл/мин; `PROJECT.md` —
40–65 часов на проект.
**Влияние:** пользователь не понимает, что значит «25 минут» — только текст, с кодом или с практикой.
**Действие:** определить формулу: текст/200 + код/примеры + практика; указывать отдельно.

### 5.3. Minor

- **m-01.** `index.html` — нет `h1` и `viewport`; это редирект, но для доступности/SEO лучше добавить.
- **m-02.** 19 Markdown-файлов содержат code fences без языка (особенно `DEPLOY.md`, `PROJECT.md`);
  добавить `bash`, `yaml`, `sql`, `go`, `text`.
- **m-03.** Одинаковый блок «Веб-версия этого раздела» дублируется в 7 `PROJECT.md`; можно
  генерировать или вынести в шаблон.
- **m-04.** `TODO/TBD/FIXME` в верхнем регистре нет; найденные совпадения — ложные (`todo` в коде).
- **m-05.** У `<nav>` нет `aria-label`; добавить «Основная навигация».
- **m-06.** Тёмной темы нет; не обязательно, но `prefers-color-scheme` улучшит чтение.
- **m-07.** Нет `404.html`, поиска по документации, sitemap/robots; для статического курса — nice to have.
- **m-08.** Нет docs-index: пользователь не видит карту всех документов и их статус.

---

## 6. Fact-check log

| # | Утверждение | Первоисточник | Статус | Действие |
|---|---|---|---|---|
| F-01 | Go 1.27.0 вышла 19.08.2026; 1.27.4 — 10.11.2026 | `go.dev/doc/devel/release` | **Подтверждено** | Исправить 1.26 → 1.27.x |
| F-02 | PostgreSQL 19 вышла 19.11.2026 | `postgresql.org/about/news/postgresql-19-released-3449/` | **Подтверждено** | Зафиксировать политику версий |
| F-03 | pgvector 0.8.7 — текущая по README | `github.com/pgvector/pgvector` README | **Подтверждено** | Уточнить 0.8.x vs 1.0 |
| F-04 | `hnsw.iterative_scan` нужен до 1.0; `max_scan_tuples` 20k; `scan_mem_multiplier` 1 | pgvector README | **Подтверждено** | Добавить дефолты и версию |
| F-05 | `ts_rank_cd` — cover density, не BM25 | PostgreSQL docs, §12.3.3 | **Подтверждено** | Оставить, добавить ссылку |
| F-06 | franz-go: `PollRecords(ctx, maxPollRecords)` — метод, не опция | pkg.go.dev `kgo` | **Подтверждено** | Исправить формулировку |
| F-07 | eBPF: 4.19+ для kprobe, 5.2+ для CO-RE/BTF | `cilium/ebpf` README | **Не подтверждено** | Сверить, смягчить, дать ссылку |
| F-08 | Terraform 1.10+ `use_lockfile` | Terraform docs | **Требует проверки** | Phase 2 |
| F-09 | HPA в kind требует metrics-server | Kubernetes docs | **Требует проверки** | Phase 2 |
| F-10 | `grpc.NewClient` + ClusterIP не балансирует | gRPC docs | **Требует проверки** | Phase 2 |
| F-11 | Kafka exactly-once ограничен транзакцией | Kafka docs | **Требует проверки** | Phase 2 |
| F-12 | Go не проверяет revocation в TLS handshake | `crypto/tls` docs | **Требует проверки** | Phase 2 |
| F-13 | `net/http` отклоняет CL+TE | `net/http` docs | **Требует проверки** | Phase 2 |
| F-14 | slice growth ≈2×/1.25× | Go runtime source | **Хрупкое утверждение** | Дать «implementation detail» |
| F-15 | `sync.Map` только для особого профиля | `sync` docs | **Требует проверки** | Phase 2 |

**Правило:** всё, что не подтверждено, не удаляем молча — переносим в `reference/research/` с
пометкой «needs verification» и решаем в Phase 2/5.

---

## 7. Build и site audit

### 7.1. Сборка

- `python3 scripts/build_theory.py` в копии репозитория: **успешно**, 7 страниц (02–08).
- Повторный запуск: **idempotent**, diff пустой.
- Сравнение оригинала и пересобранных 02–08: **diff пустой** — `theory.html` синхронны с Markdown.
- 01 не участвует в сборке; расхождения с `PROJECT.md` — см. C-04.

### 7.2. GitHub Pages

- `pages.yml` копирует `assets`, `lessons`, `projects`, `reference`, `index.html`, `.nojekyll`,
  верхнеуровневые `.md`.
- `docs/` не копируется. `reference/research/` будет копироваться, если появится.
- Нет шага сборки теорий и проверок; сайт публикует то, что закоммичено.
- Markdown отдаётся как текст → ссылки на `.md` уводят из сайта (C-03).

### 7.3. HTML/доступность

- 22/23 страницы имеют ровно один `h1`; `index.html` — исключение.
- Нет дублирующихся `id`, нет изображений без `alt`.
- Навигация консистентна (7 ссылок).
- Print-CSS есть; тёмной темы нет.
- `:focus-visible` есть у кнопок копирования/квиза/прогресса; глобального `:focus-visible` нет.

### 7.4. JS

- `node --check` — 6/6 OK.
- `progress.js`: `localStorage` в `try/catch`, схема `version: 1`, импорт проверяет версию;
  `innerHTML` используется с внутренними данными.
- `test.js`: best score в `localStorage`, `innerHTML` с внутренним сообщением.
- `qa.js`: поиск по `textContent`, безопасно.
- Риск: `progress.js` хранит milestones отдельно от `PROJECT.md` (M-08).

---

## 8. Content quality audit

### 8.1. Что работает

- Чёткая структура проекта: цель → результаты → теория → план → DoD → вопросы → источники.
- Хорошие таблицы trade-offs и списки частых ошибок.
- Практичные acceptance-критерии в M0–M6.
- Привязка к рынку и вакансиям.
- Русский язык с английскими терминами; единый стиль в целом.

### 8.2. Что мешает читаемости

- **Плотность:** много буллетов подряд, мало связного объяснения «почему».
- **Жаргон без определения:** см. M-01.
- **Нет worked example:** код есть, но нет «вход → шаг → результат → проверка».
- **Нет failure modes:** «частые ошибки» в конце проекта, а не рядом с решением.
- **Нет per-section retrieval:** quiz только в уроках, не в теории.
- **Нет inline-цитат:** источники в конце, не у утверждения.
- **Повторы:** «веб-версия» в 7 файлах; milestones в JS; summary в build script.
- **Неравномерность:** 01 §3.4 — 333 слова, 02 §3.7 — 39 слов; читатель не понимает, где глубина.

### 8.3. Приоритеты для переписывания

1. **Ядро Go/HTTP/PostgreSQL** (01–04) — без него остальные проекты не читаются.
2. **Kafka и gRPC/K8s** (02–03) — самые востребованные рынком.
3. **Финтех и observability** (04–05) — дифференциаторы.
4. **TLS и RAG** (07–08) — ниши, но важные для портфолио.
5. **Learning design** — сквозной слой для всех.

---

## 9. Приоритетный бэклог

### P0 — до переписывания теории

| ID | Действие | Файлы | Фаза |
|---|---|---|---|
| P0-01 | Исправить Go 1.26 → 1.27.x | `projects/01-taskflow/PROJECT.md`, `reference/go-cheatsheet.html`, `CONTENT-AUDIT.md` | 0/5 |
| P0-02 | Заменить ссылки на `.md` HTML-страницами (plan.html или включить план в theory) | `lessons/*.html`, `projects/*/theory.html` | 5/6 |
| P0-03 | Решить каноничность теории 01: генератор или `--check` | `projects/01-taskflow/theory.html`, `scripts/build_theory.py` | 5 |
| P0-04 | Расширить и синхронизировать глоссарий | `GLOSSARY.md`, `reference/glossary.html` | 4 |
| P0-05 | Зафиксировать контракт раздела теории и style guide | `docs/STYLE-GUIDE.md` | 3 |
| P0-06 | Исправить языковую политику в README | `README.md` | 4 |

**Статус P0 на 08.12.2026:** все шесть пунктов закрыты. Go обновлён до 1.27.x; теория 01 переведена
на генератор; добавлены `plan.html`, `reference/market.html`, `reference/mission.html`; глоссарий расширен
до 60 терминов и генерируется из `GLOSSARY.md`; созданы `docs/STYLE-GUIDE.md` и этот аудит; языковая
политика README исправлена. Проверки: `build_theory.py --check`, `build_glossary.py --check`,
0 локальных `.md`-ссылок из HTML, 0 битых ссылок/якорей.

**Статус P1 на 08.12.2026 (первый проход завершён):** созданы
`reference/research/{index,01-go-runtime,02-http-api,03-postgresql,04-kafka-events,05-grpc-k8s,06-fintech-ledger,07-observability-sre,08-tls-pki-network,09-rag-llm}.md`;
теория проекта 01 переписана по контракту style guide (1 392 → 3 449 слов); в проектах 02–08 добавлены
deep-dive разделы по ключевым пробелам. Теория выросла с **8 187 до 14 028 слов**. Исправлены
franz-go `PollRecords`, eBPF-версии и pgvector 0.8 vs 1.0.

**Статус Phase 5 на 08.12.2026 (завершён):** все 8 проектов переписаны полностью:
01, 02, 03, 04, 05, 06, 07, 08. Общая теория — **17 563 слова**.

**Статус Phase 6 на 08.12.2026 (проверено):** 8 брифингов имеют обязательные секции и primary
source; тест — 24 вопроса; Q&A — 34 ответа; справочники на месте. Добавлен `scripts/check_lessons.py`
и проверка в docs-CI.

**Статус Phase 7 на 08.12.2026 (завершён):** все проверки и smoke-тест прошли; 34 HTML,
43 Markdown, 2 514 локальных ссылок, 0 ошибок; теория — **17 563 слова**. Коммит не делался.

**Статус P2 на 08.12.2026 (первый проход завершён):** добавлены `.github/workflows/docs.yml`,
`scripts/check_links.py`, `docs/INDEX.md`; `aria-label` у навигации, глобальный `:focus-visible`,
тёмная тема `prefers-color-scheme`, `h1`/`viewport` в `index.html`.
Закрыты code fences (39 блоков), генерация milestones (`assets/progress-data.js`) и время чтения
(`docs/READING-TIME.md`). Остаётся Phase 5: полный rewrite старых разделов 02–08.

### P1 — содержание теории

| ID | Действие | Проекты | Фаза |
|---|---|---|---|
| P1-01 | Добавить недостающие основы Go/runtime | 01, 05, все | 5 |
| P1-02 | Добавить HTTP semantics, caching, security | 01, 07 | 5 |
| P1-03 | Добавить PostgreSQL MVCC/SSI/locks/indexes/planner | 01, 04 | 5 |
| P1-04 | Добавить Kafka ISR/acks/transactions/rebalance | 02 | 5 |
| P1-05 | Добавить gRPC limits/resolver/retry policy, K8s informers/SSA | 03, 06 | 5 |
| P1-06 | Добавить финтех-детали: ISO 4217, overflow, chart of accounts, suspense, chargebacks | 04 | 5 |
| P1-07 | Добавить observability: SLI spec, burn-rate math, histogram caveats, OTel semconv | 05 | 5 |
| P1-08 | Добавить TLS/PKI depth: TLS 1.2/1.3, revocation, CT, x509, PKI constraints | 07 | 5 |
| P1-09 | Добавить RAG eval: precision@k, nDCG, context precision/recall, LLM-judge bias | 08 | 5 |
| P1-10 | Фактчек и исправление franz-go/eBPF/pgvector/PostgreSQL | 02, 07, 08, 01 | 2/5 |
| P1-11 | Inline-цитаты и аннотированные источники | все | 5 |
| P1-12 | Mental model, worked example, failure modes, check-yourself | все | 5 |

### P2 — сайт и процессы

| ID | Действие | Файлы | Фаза |
|---|---|---|---|
| P2-01 | Docs-CI: build --check, markdownlint, link check, html-validate | `.github/workflows/` | 7 |
| P2-02 | Docs-index / поиск по документации | `docs/`, `reference/` | 6 |
| P2-03 | Исправить `index.html` (h1, viewport) | `index.html` | 6 |
| P2-04 | Языки code fences | 19 `.md` | 5 |
| P2-05 | `aria-label` для nav, глобальный `:focus-visible` | HTML/CSS | 6 |
| P2-06 | Тёмная тема | `assets/course.css` | 6 |
| P2-07 | Генерировать milestones из одного источника | `assets/progress.js` | 6 |
| P2-08 | Время чтения/уровень по единой формуле | theory/lessons | 6 |

---

## 10. Phase 0 acceptance

- [x] Инвентаризация всех файлов.
- [x] Проверка внутренних ссылок и якорей (0 битых).
- [x] Проверка HTML/JS (h1/lang/viewport/дубли id/`node --check`).
- [x] Сборка теорий в изолированной копии; идемпотентность.
- [x] Сверка ключевых фактов с первоисточниками.
- [x] Матрица тем и глубины.
- [x] Приоритетный бэклог P0/P1/P2.
- [x] Отчёт `docs/DOC-AUDIT.md`.

**Что дальше (Phase 1):**

1. `docs/CONCEPT-MAP.md` — полная карта понятий и предпосылок.
2. `docs/STYLE-GUIDE.md` — контракт раздела теории и язык.
3. `reference/research/` — 10 исследовательских файлов, начиная с Go, HTTP, PostgreSQL.
4. После первых трёх research-файлов — пилотное обновление теории 01 и пересборка `theory.html`.

---

## Appendix A. Инвентаризация документов

| Файл | Тип | Слов | ~Мин | Статус |
|---|---|---:|---:|---|
| `CONTENT-AUDIT.md` | Top-level | 767 | 3.8 | manual |
| `DEPLOY.md` | Top-level | 1069 | 5.3 | manual |
| `GLOSSARY.md` | Top-level | 676 | 3.4 | manual |
| `MISSION.md` | Top-level | 470 | 2.4 | manual |
| `NOTES.md` | Top-level | 298 | 1.5 | manual |
| `README.md` | Top-level | 841 | 4.2 | manual |
| `RESOURCES.md` | Top-level | 1783 | 8.9 | manual |
| `go_middle_market.md` | Top-level | 2615 | 13.1 | manual |
| `index.html` | Index | 44 | 0.2 | redirect |
| `learning-records/0001-starting-point.md` | Learning | 103 | 0.5 | manual |
| `learning-records/0002-mission-clarified.md` | Learning | 139 | 0.7 | manual |
| `projects/01-taskflow/PROJECT.md` | PROJECT.md | 2470 | 12.3 | canonical |
| `projects/02-pulse/PROJECT.md` | PROJECT.md | 1968 | 9.8 | canonical |
| `projects/03-mesh/PROJECT.md` | PROJECT.md | 1879 | 9.4 | canonical |
| `projects/04-ledger/PROJECT.md` | PROJECT.md | 2195 | 11.0 | canonical |
| `projects/05-beacon/PROJECT.md` | PROJECT.md | 1805 | 9.0 | canonical |
| `projects/06-operator/PROJECT.md` | PROJECT.md | 1843 | 9.2 | canonical |
| `projects/07-gate/PROJECT.md` | PROJECT.md | 1930 | 9.7 | canonical |
| `projects/08-sage/PROJECT.md` | PROJECT.md | 1944 | 9.7 | canonical |
| `projects/01-taskflow/README.md` | Project README | 167 | 0.8 | manual |
| `projects/02-pulse/README.md` | Project README | 173 | 0.9 | manual |
| `projects/03-mesh/README.md` | Project README | 157 | 0.8 | manual |
| `projects/04-ledger/README.md` | Project README | 161 | 0.8 | manual |
| `projects/05-beacon/README.md` | Project README | 164 | 0.8 | manual |
| `projects/06-operator/README.md` | Project README | 176 | 0.9 | manual |
| `projects/07-gate/README.md` | Project README | 170 | 0.8 | manual |
| `projects/08-sage/README.md` | Project README | 159 | 0.8 | manual |
| `lessons/0000-course-map.html` | Lesson | 2142 | 10.7 | manual |
| `lessons/0001-project-taskflow.html` | Lesson | 1336 | 6.7 | manual |
| `lessons/0002-project-pulse.html` | Lesson | 1149 | 5.7 | manual |
| `lessons/0003-project-mesh.html` | Lesson | 1153 | 5.8 | manual |
| `lessons/0004-project-ledger.html` | Lesson | 1161 | 5.8 | manual |
| `lessons/0005-project-beacon.html` | Lesson | 1136 | 5.7 | manual |
| `lessons/0006-project-operator.html` | Lesson | 1102 | 5.5 | manual |
| `lessons/0007-project-gate.html` | Lesson | 1148 | 5.7 | manual |
| `lessons/0008-project-sage.html` | Lesson | 1141 | 5.7 | manual |
| `lessons/0009-knowledge-check.html` | Lesson | 3043 | 15.2 | manual |
| `lessons/0010-qa.html` | Lesson | 2320 | 11.6 | manual |
| `reference/glossary.html` | Reference | 1455 | 7.3 | manual |
| `reference/go-cheatsheet.html` | Reference | 1256 | 6.3 | manual |
| `reference/site-guide.html` | Reference | 924 | 4.6 | manual |
| `reference/stack-map.html` | Reference | 1068 | 5.3 | manual |
| `projects/01-taskflow/theory.html` | Theory | 2958 | 14.8 | manual |
| `projects/02-pulse/theory.html` | Theory | 2306 | 11.5 | generated |
| `projects/03-mesh/theory.html` | Theory | 2296 | 11.5 | generated |
| `projects/04-ledger/theory.html` | Theory | 2706 | 13.5 | generated |
| `projects/05-beacon/theory.html` | Theory | 2190 | 10.9 | generated |
| `projects/06-operator/theory.html` | Theory | 2184 | 10.9 | generated |
| `projects/07-gate/theory.html` | Theory | 2283 | 11.4 | generated |
| `projects/08-sage/theory.html` | Theory | 2384 | 11.9 | generated |

---

## Appendix B. Команды для воспроизведения

```bash
# ссылки/якоря/HTML/JS
python3 - <<'PY'
# см. скрипт из Phase 0; проверяет href/src, id, h1, lang, viewport
PY
node --check assets/*.js

# сборка теорий в копии
tar -C . --exclude=.git -cf - . | tar -C /tmp/opencode/audit-repo -xf -
cd /tmp/opencode/audit-repo && python3 scripts/build_theory.py
# повторный запуск и diff — проверка идемпотентности
```

**Ограничения:** внешние ссылки проверялись выборочно, не все; факты, помеченные «требует проверки»,
не считаются подтверждёнными; матрица глубины — экспертная оценка, а не измерение.
