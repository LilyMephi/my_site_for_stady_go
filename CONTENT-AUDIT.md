# Content audit: теория и планы проектов 01–08

**Дата:** 07.12.2026
**Область:** `PROJECT.md` §3 «Теория» и §4 «План реализации», а также сгенерированные `theory.html`.
**Метод:** ручное чтение, два независимых аудита, сверка с официальной документацией Go/PostgreSQL/Kafka/gRPC/
Kubernetes/Terraform/Go `crypto/tls` и исходниками Go. Найденные ошибки исправлены в Markdown; HTML-теории
02–08 пересобраны, теория 01 обновлена вручную.

## Что исправлено

| Проект | Фактические исправления | Ясность и план |
|---|---|---|
| 01 TaskFlow | `ListenAndServe` больше не теряет ошибку; индекс под keyset с `id`-tiebreaker; `pgx.ErrNoRows` вместо `sql.ErrNoRows`; `citext` требует `create extension`; Go-версия 1.27 | Уточнено, что именованный `Status` не ловит опечатки в литералах; исправлено «другое тело»; M0/M1 acceptance разведены; добавлен retry-хелпер; TTL для idempotency-ключей |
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

---

## Обновление 08.12.2026: P0-фиксы после `docs/DOC-AUDIT.md`

Закрыты критичные пункты аудита, не требующие полного переписывания теории.

| Что | Было | Стало |
|---|---|---|
| Версия Go | `golang:1.26`, «актуальна 1.26+» | `golang:1.27`, «актуальна 1.27.x»; Go 1.27.4 — на 10.11.2026 |
| Теория 01 | ручной `theory.html`, расходился с `PROJECT.md` | генерируется из `PROJECT.md`; Dockerfile и заметки перенесены в Markdown |
| Теории | 02–08 генерировались, 01 — вручную | все 01–08 генерируются; `python3 scripts/build_theory.py --check` |
| Планы на сайте | ссылки на сырой `PROJECT.md` | `projects/*/plan.html` — весь `PROJECT.md` в HTML |
| Рынок и миссия | ссылки на `.md` | `reference/market.html`, `reference/mission.html` |
| Глоссарий | 23 термина в MD, 27 в HTML, расхождения | 60 терминов; `GLOSSARY.md` — источник, `reference/glossary.html` генерируется |
| Языковая политика | «English by default: README и документация на английском» | русский учебный текст + English код/термины/коммиты |
| Документация | не было style guide | `docs/DOC-AUDIT.md`, `docs/STYLE-GUIDE.md` |

**Проверено:**

```bash
python3 scripts/build_theory.py --check
python3 scripts/build_glossary.py --check
node --check assets/*.js
```

- 34 HTML-страницы; 0 битых внутренних ссылок и якорей.
- 0 локальных ссылок на `.md` из HTML (внешние ссылки на GitHub не считаются).
- Все 34 HTML-страницы имеют один `h1`, `lang` и `viewport`; дублей `id` нет.
- Сборка теорий, планов, рынка и миссии идемпотентна.

**Не входит в P0:** глубина теории (P1), inline-цитаты, новые разделы, docs-CI.
Это следующие фазы.

---

## P1: углубление теории (первый проход завершён, 08.12.2026)

**Сделано:**

- `reference/research/` — индекс и 9 заметок по первоисточникам: Go/runtime, HTTP, PostgreSQL,
  Kafka, gRPC/K8s, финтех, observability, TLS/PKI, RAG/eval.
- Теория проекта 01 переписана по контракту `docs/STYLE-GUIDE.md`: **1 392 → 3 449 слов**.
- В проектах 02–08 добавлены deep-dive разделы:
  - 02 §3.9 — ISR/`acks`/idempotent producer/transactions/rebalance/lag;
  - 03 §3.9 — HTTP/2 limits, resolver/balancer, retry/hedging, error details;
  - 04 §3.10 — ISO 4217 minor units, overflow, chart of accounts, suspense, SSI/locks;
  - 05 §3.10 — SLI/SLO, burn rate, histogram caveats, OTel, runtime metrics;
  - 06 §3.10 — informers/cache, `observedGeneration`, SSA, conversion/CEL, envtest, GitOps;
  - 07 §3.10 — TLS 1.2/1.3, CT/OCSP/ECH, `x509`, PKI constraints, transport defaults, eBPF;
  - 08 §3.12 — precision/recall/nDCG/MAP, LLM-judge bias, BM25/RRF, pgvector tuning.
- **Теория: 8 187 → 14 028 слов** после P1; после Phase 5 (02) — **14 796 слов**.
  Добавлены mental models, failure modes, «Проверь себя» и inline-ссылки в новых разделах.
- Исправлены факты: franz-go `PollRecords(ctx, N)`, eBPF >=4.4/BTF, pgvector 0.8.x vs 1.0.
- `RESOURCES.md` дополнен GC guide, memory model, RFC 9111/9457, MVCC/locking/index types,
  `pg_stat_statements`, `database/sql`, `pgxpool`; добавлен раздел Research notes.

**Осталось на Phase 5:** полный параграфный rewrite старых разделов 02–08 и per-section
«Проверь себя» во всех старых разделах. Сейчас глубина закрыта точечными deep-dive разделами.

---

## P2: сайт и процессы (первый проход, 08.12.2026)

**Сделано:**

- **Docs-CI:** `.github/workflows/docs.yml` — `build_theory.py --check`, `build_glossary.py --check`,
  `check_links.py`, `node --check`.
- **Проверка ссылок:** `scripts/check_links.py` — 34 HTML, 39 Markdown, 2 208 локальных ссылок;
  проверяет цели, якоря и запрещает локальные `.md`-ссылки из HTML.
- **Индекс документации:** `docs/INDEX.md` — быстрый старт, теории/планы, справочники, research,
  мета-документы, команды сборки.
- **Доступность:** `aria-label` у основной навигации и `lesson-nav`; глобальный `:focus-visible`.
- **Тёмная тема:** `prefers-color-scheme: dark` в `assets/course.css`.
- **`index.html`:** добавлены `h1` и `viewport`.

- **Code fences:** размечены незаполненные блоки (39 блоков в 11 файлах): `text`, `bash`, `sql`,
  `go`, `yaml`, `dockerfile`.
- **Milestones:** `assets/progress-data.js` генерируется из `PROJECT.md` (`scripts/build_progress.py`);
  `progress.js` больше не хранит milestones.
- **Время чтения:** `docs/READING-TIME.md` и формула `words/200 + 0.5*code_blocks`
  (`scripts/build_reading_time.py`).

**P2 закрыт в объёме первого прохода.**

---

## Phase 5: полный rewrite теории (в работе, 08.12.2026)

- **02 Pulse** — §3.1–3.9: **1 444 → 2 185 слов**.
- **03 Mesh** — §3.1–3.9: **1 426 → 1 864 слов**.
- **04 Ledger** — §3.1–3.10: **1 817 → 2 399 слов**.
- **05 Beacon** — §3.1–3.10: **1 397 → 1 805 слов**.
- **06 Operator** — §3.1–3.10: **1 417 → 2 040 слов**.
- **07 Gate** — §3.1–3.10: **1 457 → 1 825 слов**.
- **08 Sage** — §3.1–3.12: **1 637 → 1 995 слов**.
- Добавлены mental models, worked examples, failure modes, trade-offs, «Проверь себя»,
  inline-источники.
- **Phase 5 завершён.** Все 8 проектов переписаны; общая теория: **17 563 слова**.

---

## Phase 6: уроки и справочники (проверено, 08.12.2026)

- 8 брифингов: обязательные секции `why/learn/theory/plan/quiz/source`, по 3 quiz, primary source.
- Тест: 24 вопроса; Q&A: 34 ответа.
- Справочники: стек, словарь (60 терминов), Go-шпаргалка, гид по сайту.
- Навигация/aria-label, print-CSS, мобильная прокрутка таблиц — из P2.
- Добавлен `scripts/check_lessons.py` и проверка в docs-CI.

Структурных переписываний уроков не потребовалось: они уже соответствуют шаблону плана.

---

## Phase 7: финальная верификация (08.12.2026)

- `build_theory.py --check`, `build_glossary.py --check`, `build_progress.py --check`,
  `build_reading_time.py --check` — OK.
- `check_links.py`: 34 HTML, 43 Markdown, 2 514 локальных ссылок, 0 ошибок.
- `check_lessons.py`: 8 брифингов, 24 вопроса теста, 34 Q&A — OK.
- `node --check assets/*.js`, `py_compile scripts/*.py`, YAML workflow — OK.
- Smoke-тест локального сервера: 10 страниц (`/`, маршрут, урок, тест, Q&A, теория, план,
  словарь, рынок, миссия) — все `200`.
- Итоговая теория: **17 563 слова**.
- Изменения в рабочем дереве; коммит не делался.

---

## Phase 8: проверяемые примеры кода (09.12.2026)

- Добавлено **10 проверяемых примеров** в `projects/*/PROJECT.md` §3 — по одному-два на проект:
  HTTP body limits (01), outbox relay (02), retry budget (03), money overflow и double-entry (04),
  benchmark с sink и pprof на отдельном mux (05), `observedGeneration` (06), TLS/mTLS (07),
  chunking по рунам и RRF (08).
- Контракт: полный `package main`, только stdlib, маркер `// verified: go build|go test` первой
  строкой; фрагменты с `pgx`/`kgo`/`grpc`/`controller-runtime` остаются без маркера.
- Добавлен `scripts/check_go_examples.py`: извлекает маркированные блоки, собирает каждый в
  изолированном модуле с `GOPROXY=off`, запускает `go build` + `go vet` или `go test -bench`.
- Docs-CI устанавливает Go 1.27 и запускает проверку; в `docs/INDEX.md` добавлена команда.
- Создан `docs/AI-WORKFLOW.md`: инвентаризация скиллов, матрица «задача → скиллы», готовый промпт,
  контракт примеров и Definition of Done.

**Проверено:**

```bash
python3 scripts/check_go_examples.py     # 10/10 ok
python3 scripts/build_theory.py --check
python3 scripts/build_glossary.py --check
python3 scripts/build_progress.py --check
python3 scripts/build_reading_time.py --check
python3 scripts/check_links.py
python3 scripts/check_lessons.py
node --check assets/*.js
```
