# Content audit: теория и планы проектов 01–08

**Дата:** 07.12.2026
**Область:** `PROJECT.md` §3 «Теория» и §4 «План реализации», а также сгенерированные `theory.html`.
**Метод:** ручное чтение, два независимых аудита, сверка с официальной документацией Go/PostgreSQL/Kafka/gRPC/
Kubernetes/Terraform/Go `crypto/tls` и исходниками Go. Найденные ошибки исправлены в Markdown; HTML-теории
02–08 пересобраны, теория 01 обновлена вручную.

## Что исправлено

| Проект | Фактические исправления | Ясность и план |
|---|---|---|
| 01 TaskFlow | `ListenAndServe` больше не теряет ошибку; индекс под keyset с `id`-tiebreaker; `pgx.ErrNoRows` вместо `sql.ErrNoRows`; `citext` требует `create extension`; Go-версия 1.26 | Уточнено, что именованный `Status` не ловит опечатки в литералах; исправлено «другое тело»; M0/M1 acceptance разведены; добавлен retry-хелпер; TTL для idempotency-ключей |
| 02 Pulse | `SKIP LOCKED` не гарантирует отсутствие дублей после сбоя; ClickHouse MV не бэкфиллят историю; `23505` требует rollback перед commit offset; exactly-once ограничен Kafka-транзакцией; `MaxPollRecords` во franz-go; DLQ — не ветка `events`; добавлена DDL `events`; `singleflight` работает по ключу | Diagram исправлена; `make demo` добавлен в Makefile; ClickHouse `events_raw` отделена от PostgreSQL `events`; уточнены point updates |
| 03 Mesh | `requests` не обязательны для запуска, но нужны для QoS/HPA; `grpc.NewClient` с ClusterIP не балансирует — нужен headless; retry на `DeadlineExceeded` ограничен бюджетом; HPA в kind требует metrics-server и requests; `buf breaking` требует `fetch-depth: 0`; `sint32`/`sint64` не wire-совместимы с `int32`/`int64` | Добавлены headless Service, Makefile, bulkhead/load shedding; отмечено, что общая БД — упрощение; HPA по RPS — через adapter |
| 04 Ledger | `23505` прерывает транзакцию — заменено на `ON CONFLICT DO NOTHING`; добавлены `response` и `provider_ref`; один владелец idempotency-ключа; системный счёт `kind='external'` для пополнений; Redis velocity не атомарен с переводом; advisory lock освобождается при commit/rollback; `Int64` вместо `UInt64` | Убрана двусмысленность «глобально уникальный для клиента»; уточнены конкурирующие стратегии M3; добавлен audit log; исправлен label OWASP |
| 05 Beacon | `block`/`mutex` профили выключены по умолчанию; pprof на `DefaultServeMux` может утечь на публичный порт; closed model занижает хвост; k6 нужен `maxVUs`; утечка HTTP-клиента — незакрытый `Body`; burn rate 14.4×/6×/1×; `b.ReportMetric` не заменяет sink; рост slice ≈2×/1.25×; escape analysis уточнён | Разделены `-count` и `-cpu`; SLO acceptance уточнён; добавлены задачи на GC/escape; SQL/JSON оптика привязана к проекту 01 |
| 06 Operator | Finalizer теперь удаляет реальный внешний ресурс (S3 prefix в LocalStack); Terraform state — S3 + `use_lockfile`; EKS убран из LocalStack-схемы; SSA требует `client.FieldOwner`; webhook проверяет allow-list, а не дублирует `maximum`; в status schema добавлены `message`, `lastTransitionTime`, `observedGeneration` | Уточнено, что контроллер сравнивает spec с фактическим состоянием дочерних объектов; добавлены задачи на conversion webhook и SSA |
| 07 Gate | Revocation не входит в TLS handshake и не проверяется Go автоматически; mTLS — per-listener/SNI, не per-route; Redis `INCR+EXPIRE` — fixed window, не token bucket; при ошибке handshake нет HTTP 495/400 — только TLS alert; request smuggling — атака, а не «защита»; hedged requests не удваивают нагрузку; eBPF 4.19+ для kprobe, 5.2+ для CO-RE | Добавлены WebSocket и revocation в план; acceptance mTLS исправлен; добавлен опциональный eBPF-трейс |
| 08 Sage | `ts_rank_cd` — не BM25; фильтры в pgvector требуют iterative scan/partial index; фильтр после ANN даёт меньше `k`, а не обязательно пусто; cosine и inner product нельзя смешивать без выбора стратегии; `tenant_id`/`source` вынесены в колонки; recall@k — не hit rate@1 | Golden set разделён между M3 (seed) и M5 (50+); добавлена задача Go/Python eval; rerank явно опционален в M3 и обязателен в M5; исправлена фраза «из вакансии» |

## Проверено и оставлено без изменений

- Go 1.22 `ServeMux` patterns, `http.MaxBytesReader`, `signal.NotifyContext`, `pgx` транзакции.
- Kafka: партиции, порядок внутри партиции, consumer groups, `acks=all`, идемпотентный producer,
  outbox + `SKIP LOCKED`, Redlock caveat.
- PostgreSQL: таблица изоляции (RC/RR/Serializable), write skew, `40001`/`40P01`/`23505`.
- gRPC: `grpc-timeout`, `GracefulStop`, `grpc_health_v1`, interceptors, status codes.
- Kubernetes: readiness ≠ liveness, probes, PDB, ownerReferences, CRD status subresource.
- pprof: CPU/heap/allocs/goroutine; HNSW `m`/`ef_construction`/`ef_search`; RRF `k≈60`.
- TLS 1.2/1.3 handshake, SNI, ALPN, 0-RTT replay, `Rewrite` + `SetXForwarded` в Go 1.20+.

## Осознанные упрощения и opinions

- «GORM не для прода», «ClickHouse не для платежей», «покрытие 70% для service» — методические рекомендации,
  а не жёсткие факты.
- Цель 5k RPS в проекте 07 зависит от железа; в плане теперь требуется зафиксировать baseline.
- eBPF, multi-version CRD, conversion webhook и SSA — опциональные треки, отмечены в плане.
- Markdown-файлы на GitHub Pages отдаются как текст; основной учебный контент — HTML.

## Как проверялось

```bash
python3 scripts/build_theory.py
node --check assets/progress.js
node --check assets/code.js
node --check assets/quiz.js
python3 -m http.server 8000
```

Дополнительно: два независимых аудита (01–04 и 05–08), сверка спорных утверждений с документацией и
исходниками Go. Локальные ссылки и HTML-структура проверены скриптом; внешние ссылки — выборочно `curl`.
