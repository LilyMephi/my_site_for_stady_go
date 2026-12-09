# Go / Backend Resources

Курируемый набор источников для миссии «Middle Go Developer». Правило: **сначала первоисточник, потом статья**.
Всё, что не помечено как «мнение», проверяется по официальной документации или книге.

## Research notes

- [reference/research/index.md](./reference/research/index.md) — доказательная база P1: факты, ссылки,
  следствия для проектов, заблуждения. Начинать проверку спорного утверждения отсюда.
- [reference/research/postgresql/README.md](./reference/research/postgresql/README.md) — учебный курс
  по PostgreSQL для Go: SQL, схема, транзакции, идемпотентность/outbox, производительность, pgx/sqlc.
- [postgresql/index.html](./postgresql/index.html) — HTML-раздел курса с навигацией, практикой,
  шпаргалкой и тестом.

## Knowledge

### Go: язык и идиомы

- [The Go Programming Language Specification](https://go.dev/ref/spec)
  Единственный авторитет по семантике языка. Использовать для: спорных вопросов о типах, интерфейсах, каналах, `defer`.
- [Effective Go](https://go.dev/doc/effective_go)
  Идиоматичный Go от команды языка. Использовать для: стиль, именование, композиция, обработка ошибок.
- [Go Blog](https://go.dev/blog/)
  Первоисточник по эволюции языка, планировщику, GC, профилированию. Использовать для: «почему это работает именно так».
- [Go by Example](https://gobyexample.com/)
  Короткие исполняемые примеры. Использовать для: быстрый синтаксический рефреш перед проектом.
- [Learn Go with Tests](https://quii.gitbook.io/learn-go-with-tests)
  TDD-подход к языку. Использовать для: первые тесты, table-driven, `httptest`.
- [100 Go Mistakes and How to Avoid Them](https://100go.co/)
  Каталог типичных ошибок с разбором. Использовать для: code review собственного кода.
- [Go Code Review Comments](https://go.dev/wiki/CodeReviewComments)
  Что ревьюеры Go считают важным. Использовать для: self-review перед сдачей проекта.
- [Uber Go Style Guide](https://github.com/uber-go/guide)
  Практичный стайлгайд промышленного уровня. Использовать для: структура пакетов, ошибки, concurrency.
- [Google Go Style Guide](https://google.github.io/styleguide/go/)
  Ещё один промышленный стандарт. Использовать для: спорные вопросы стиля.
- [A Guide to the Go Garbage Collector](https://go.dev/doc/gc-guide)
  Официальное объяснение GC, `GOGC`, `GOMEMLIMIT`, escape analysis. Использовать для: проект 05 и вопросы
  про память на интервью.

### Concurrency и внутренности

- [Go runtime: `proc.go`](https://github.com/golang/go/blob/master/src/runtime/proc.go)
  Исходник планировщика G-M-P. Использовать для: понимание `GOMAXPROCS`, блокировок, миграции горутин
  (читать вместе с комментариями к `findrunnable` и `schedule`).
- [Go Memory Model](https://go.dev/ref/mem)
  Happens-before и data races. Использовать для: `sync`, `atomic`, каналы, `-race`.
- [Go Blog: Profiling Go Programs](https://go.dev/blog/pprof)
  Практическое введение в pprof. Использовать для: CPU/heap профили.
- [Diagnostics](https://go.dev/doc/diagnostics)
  Официальная карта диагностических инструментов. Использовать для: pprof, trace, GODEBUG, race.
- [Package `runtime/pprof`](https://pkg.go.dev/runtime/pprof)
  API профилирования. Использовать для: ручное и серверное профилирование.
- [Package `runtime/trace`](https://pkg.go.dev/runtime/trace)
  Трассировка планировщика и горутин. Использовать для: латентность и блокировки.
- [Package `sync`](https://pkg.go.dev/sync)
  `Mutex`, `RWMutex`, `WaitGroup`, `Once`, `Pool`. Использовать для: синхронизация.
- [Package `context`](https://pkg.go.dev/context)
  Каноническая семантика отмены и дедлайнов. Использовать для: HTTP/gRPC/БД.
- [Package `errors`](https://pkg.go.dev/errors)
  `Is`, `As`, `Join`, `Unwrap`. Использовать для: иерархии ошибок.

### HTTP, API, тестирование

- [Package `net/http`](https://pkg.go.dev/net/http)
  Сервер, клиент, middleware, таймауты. Использовать для: REST API и прокси.
- [Package `net/http/httptest`](https://pkg.go.dev/net/http/httptest)
  Тестовые серверы и запросы. Использовать для: handler-тесты без сети.
- [Go 1.22 `ServeMux` patterns](https://go.dev/blog/routing-enhancements)
  Методы и path-параметры в стандартном роутере. Использовать для: маршрутизация без фреймворка.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0)
  Контракт API. Использовать для: описание и генерация клиентов.
- [JSON RFC 8259](https://www.rfc-editor.org/rfc/rfc8259)
  Формат JSON. Использовать для: спорные случаи кодирования.
- [HTTP Semantics RFC 9110](https://www.rfc-editor.org/rfc/rfc9110)
  Методы, коды, идемпотентность. Использовать для: корректный REST.
- [HTTP Caching RFC 9111](https://www.rfc-editor.org/rfc/rfc9111.html)
  `Cache-Control`, `ETag`, валидация. Использовать для: кэш и условные запросы.
- [Problem Details RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html)
  Стандартный формат ошибок API. Использовать для: единый error contract.
- [golangci-lint](https://golangci-lint.run/)
  Мета-линтер. Использовать для: CI и локальный pre-commit.

### SQL и PostgreSQL

- [PostgreSQL Documentation](https://www.postgresql.org/docs/current/)
  Первоисточник по всему. Использовать для: SQL, индексы, транзакции, репликация.
- [PostgreSQL: Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
  Уровни изоляции и аномалии. Использовать для: финтех-проект и конкурентность.
- [PostgreSQL: Concurrency Control (MVCC)](https://www.postgresql.org/docs/current/mvcc.html)
  Снимки, vacuum, SSI. Использовать для: объяснение MVCC и serialization anomalies.
- [PostgreSQL: Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html)
  Table/row locks, deadlocks, advisory locks. Использовать для: проект 04 и конкурентные обновления.
- [PostgreSQL: Index Types](https://www.postgresql.org/docs/current/indexes-types.html)
  B-tree, GIN, GiST, BRIN. Использовать для: выбор индекса под запрос.
- [Use The Index, Luke!](https://use-the-index-luke.com/)
  Индексы и планы запросов без воды. Использовать для: EXPLAIN и оптимизация.
- [PostgreSQL: EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html)
  Чтение планов. Использовать для: `EXPLAIN (ANALYZE, BUFFERS)`.
- [PostgreSQL: pg_stat_statements](https://www.postgresql.org/docs/current/pgstatstatements.html)
  Поиск тяжёлых запросов. Использовать для: профилирование SQL.
- [database/sql](https://pkg.go.dev/database/sql)
  Пул соединений и настройки. Использовать для: сравнение с pgx.
- [pgxpool](https://pkg.go.dev/github.com/jackc/pgx/v5/pgxpool)
  Пул pgx. Использовать для: `MaxConns`, `MaxConnLifetime`, `HealthCheckPeriod`.
- [pgx](https://github.com/jackc/pgx)
  Драйвер и пул для PostgreSQL. Использовать для: основной доступ к БД.
- [sqlc](https://sqlc.dev/)
  Генерация типобезопасного Go из SQL. Использовать для: repository layer.
- [goose](https://github.com/pressly/goose)
  Миграции. Использовать для: версионирование схемы.
- [Testcontainers for Go](https://golang.testcontainers.org/)
  Реальные зависимости в тестах. Использовать для: интеграционные тесты с Postgres/Kafka.

### Kafka и event-driven

- [Apache Kafka Documentation](https://kafka.apache.org/documentation/)
  Первоисточник: топики, партиции, consumer groups, гарантии. Использовать для: теория.
- [Kafka: Design](https://kafka.apache.org/documentation/#design)
  Внутреннее устройство. Использовать для: почему порядок только внутри партиции.
- [Redpanda Docs](https://docs.redpanda.com/home/)
  Kafka-совместимый брокер для локальной разработки. Использовать для: docker-compose без ZooKeeper.
- [franz-go](https://github.com/twmb/franz-go)
  Идиоматичный Kafka-клиент. Использовать для: producer/consumer.
- [Confluent Developer](https://developer.confluent.io/)
  Учебные материалы по Kafka. Использовать для: паттерны, schema registry.
- [Designing Data-Intensive Applications](https://dataintensive.net/)
  Книга Клеппманна. Использовать для: консистентность, репликация, потоки событий.

### gRPC и protobuf

- [gRPC Documentation](https://grpc.io/docs/)
  Концепции и языковые гайды. Использовать для: unary/streaming, deadlines, interceptors.
- [Protocol Buffers Language Guide (proto3)](https://protobuf.dev/programming-guides/proto3/)
  Синтаксис и правила совместимости. Использовать для: контракты.
- [Buf](https://buf.build/docs/)
  Линтинг и breaking-change detection для proto. Использовать для: CI контрактов.
- [grpc-gateway](https://grpc-ecosystem.github.io/grpc-gateway/)
  REST ↔ gRPC. Использовать для: внешний API.
- [gRPC Go: Interceptors](https://grpc.io/docs/guides/interceptors/)
  Middleware для gRPC. Использовать для: auth, logging, tracing.

### Kubernetes, Docker, IaC

- [Kubernetes Documentation](https://kubernetes.io/docs/)
  Первоисточник. Использовать для: Deployment, Service, probes, HPA, RBAC.
- [Kubebuilder Book](https://book.kubebuilder.io/)
  Операторы и CRD. Использовать для: проект 06.
- [controller-runtime](https://pkg.go.dev/sigs.k8s.io/controller-runtime)
  API оператора. Использовать для: reconciler.
- [Helm Docs](https://helm.sh/docs/)
  Чарты и шаблоны. Использовать для: упаковка сервисов.
- [Terraform Docs](https://developer.hashicorp.com/terraform/docs)
  Провайдеры, state, модули. Использовать для: инфраструктура как код.
- [Docker Docs: Multi-stage builds](https://docs.docker.com/build/building/multi-stage/)
  Маленькие образы. Использовать для: Go-сервисы.
- [Distroless](https://github.com/GoogleContainerTools/distroless)
  Минимальные runtime-образы. Использовать для: production Dockerfile.
- [kind](https://kind.sigs.k8s.io/)
  Локальный Kubernetes в Docker. Использовать для: практика без облака.
- [Argo CD](https://argo-cd.readthedocs.io/)
  GitOps. Использовать для: CD.

### Observability и SRE

- [Prometheus Documentation](https://prometheus.io/docs/)
  Метрики и PromQL. Использовать для: инструментирование.
- [OpenTelemetry Docs](https://opentelemetry.io/docs/)
  Трейсы, метрики, логи. Использовать для: OTel SDK в Go.
- [Google SRE Book](https://sre.google/books/)
  SLI/SLO, error budget, on-call. Использовать для: production-мышление.
- [Grafana Docs](https://grafana.com/docs/)
  Дашборды. Использовать для: визуализация.
- [k6 Docs](https://k6.io/docs/)
  Нагрузочное тестирование. Использовать для: проверка SLO.
- [slog](https://pkg.go.dev/log/slog)
  Структурные логи в stdlib. Использовать для: логирование.
- [OpenTelemetry Go](https://pkg.go.dev/go.opentelemetry.io/otel)
  API трейсинга. Использовать для: spans.

### Redis, ClickHouse, поиск

- [Redis Documentation](https://redis.io/docs/latest/)
  Структуры данных, TTL, eviction. Использовать для: кэш и rate limit.
- [Redis: Distributed Locks](https://redis.io/docs/latest/develop/use/patterns/distributed-locks/)
  Redlock и его ограничения. Использовать для: критичный разбор.
- [ClickHouse Documentation](https://clickhouse.com/docs)
  MergeTree, агрегаты, materialized views. Использовать для: аналитика.
- [ClickHouse: Vector Search](https://clickhouse.com/docs/en/engines/table-engines/mergetree-family/annindexes)
  ANN-индексы. Использовать для: RAG-проект.
- [pgvector](https://github.com/pgvector/pgvector)
  Векторный поиск в PostgreSQL. Использовать для: RAG-проект.
- [Elasticsearch Guide](https://www.elastic.co/guide/en/elasticsearch/reference/current/index.html)
  Полнотекстовый поиск. Использовать для: альтернатива ClickHouse.

### Безопасность, TLS, сеть

- [Package `crypto/tls`](https://pkg.go.dev/crypto/tls)
  TLS в Go. Использовать для: mTLS, сертификаты.
- [Package `crypto/x509`](https://pkg.go.dev/crypto/x509)
  Парсинг и проверка сертификатов. Использовать для: PKI.
- [Cloudflare Blog: TLS/PKI](https://blog.cloudflare.com/)
  Практика промышленного TLS. Использовать для: handshake, OCSP, mTLS.
- [Package `net/http/httputil`](https://pkg.go.dev/net/http/httputil#ReverseProxy)
  Reverse proxy из stdlib. Использовать для: gateway.
- [cilium/ebpf](https://github.com/cilium/ebpf)
  eBPF на Go. Использовать для: опциональный трек проекта 07.
- [OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x11-t10/)
  Угрозы API. Использовать для: security review.

### AI / RAG

- [pgvector README](https://github.com/pgvector/pgvector)
  HNSW/IVF, операторы расстояния. Использовать для: индекс.
- [OpenAI Cookbook](https://cookbook.openai.com/)
  Рецепты RAG, эмбеддинги, оценка. Использовать для: практика.
- [Anthropic Engineering](https://www.anthropic.com/engineering)
  Статьи о context engineering и RAG. Использовать для: дизайн пайплайна.
- [Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks (Lewis et al.)](https://arxiv.org/abs/2005.11401)
  Оригинальная статья RAG. Использовать для: базовая теория.
- [RAG Survey (Gao et al., 2023)](https://arxiv.org/abs/2312.10997)
  Систематический обзор. Использовать для: терминология и таксономия.

### Рынок и карьера

- [go_middle_market.md](./go_middle_market.md)
  Локальный анализ рынка РФ/зарубеж, срез 04.12.2026. Использовать для: приоритизация тем и вилок.
- [Go Developer Survey 2025](https://go.dev/blog/survey2025)
  Что реально используют Go-разработчики. Использовать для: контекст стека.
- [Stack Overflow Developer Survey 2025](https://survey.stackoverflow.co/2025/technology)
  Популярность и «admired» Go. Использовать для: мотивация и рынок.

### Английский и интервью

- [Tech Interview Handbook](https://www.techinterviewhandbook.org/)
  Открытый гайд по техническим и behavioral-интервью. Использовать для: структура ответов, STAR, подготовка
  к интервью на английском.
- [Cambridge English: B2 First](https://www.cambridgeenglish.org/exams-and-tests/first/)
  Официальное описание уровня B2 и формата экзамена. Использовать для: калибровка уровня и критерии речи.
- [BBC Learning English](https://www.bbc.co.uk/learningenglish/)
  Бесплатные материалы по аудированию и лексике. Использовать для: ежедневная практика 20–30 минут.
- [System Design Primer](https://github.com/donnemartin/system-design-primer)
  Открытая база по system design. Использовать для: mock-интервью и объяснение trade-offs на английском.

## Wisdom (Communities)

- [r/golang](https://www.reddit.com/r/golang/)
  Крупное модерарируемое сообщество. Использовать для: code review, вопросы по идиомам.
- [Gophers Slack](https://invite.slack.golangbridge.org/)
  Официальный Slack-канал Go. Использовать для: быстрые вопросы и нетворкинг.
- [Go Forum](https://forum.golangbridge.org/)
  Форум с архивом ответов. Использовать для: поиск по ошибкам.
- [Stack Overflow: go](https://stackoverflow.com/questions/tagged/go)
  База ответов. Использовать для: конкретные ошибки компиляции/рантайма.
- [CNCF Slack](https://cloud-native.slack.com/)
  Kubernetes, Prometheus, OTel. Вход по приглашению; актуальную ссылку ищите на `cncf.io`.
  Использовать для: инфраструктурные вопросы.
- [r/ExperiencedDevs](https://www.reddit.com/r/ExperiencedDevs/)
  Карьера и интервью. Использовать для: обсуждение уровня и офферов.
- [ODS / Highload++](https://ods.ai/)
  Российские конференции по данным и highload. Использовать для: доклады и нетворкинг.
- [Golang Moscow / Go SPb meetups](https://www.meetup.com/)
  Локальные митапы. Использовать для: живые доклады и знакомства.
- [Hacker News: Who is hiring?](https://news.ycombinator.com/)
  Международный рынок. Использовать для: понимание требований.

## Gaps

- Нет одного русскоязычного project-based курса, покрывающего production-стек целиком; курс собран из первоисточников.
- Нет публичных данных по вилкам именно Middle Go в РФ с большой выборкой (hh.ru скрывает 80% зарплат).
- Нет бесплатного облачного окружения, полностью повторяющего AWS/EKS; используем LocalStack/kind и помечаем различия.
- Английский B2+ — отдельный трек; цель пользователя — remote abroad, поэтому 30–45 минут в день и
  mock-интервью на английском обязательны. Нужен диагностический тест уровня (CEFR) в первую неделю.

## Заметки о сообществах

Пользователь пока не выражал предпочтений против сообществ. Если попросит не участвовать — зафиксировать здесь
и не предлагать в будущих сессиях.
