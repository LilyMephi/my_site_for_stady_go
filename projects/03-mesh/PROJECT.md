# Проект 03 — Mesh: gRPC-микросервисы и Kubernetes

> Часть курса «Middle Go». Миссия: [MISSION.md](../../MISSION.md).
> Брифинг: [урок 0003](../../lessons/0003-project-mesh.html).
> **Уровень:** middle · **Время:** 50–60 ч · **Предпосылки:** проекты 01–02 (HTTP, SQL, Docker, базовые тесты).

## Содержание

- [1. Цель и контекст рынка](#1-цель-и-контекст-рынка)
- [2. Что вы освоите](#2-что-вы-освоите)
- [3. Теория](#3-теория)
  - [3.1. Protobuf: контракт, который переживёт версии](#31-protobuf-контракт-который-переживёт-версии)
  - [3.2. gRPC: unary, streaming, deadlines, interceptors](#32-grpc-unary-streaming-deadlines-interceptors)
  - [3.3. Service discovery и балансировка](#33-service-discovery-и-балансировка)
  - [3.4. Отказоустойчивость вызовов](#34-отказоустойчивость-вызовов)
  - [3.5. Наблюдаемость между сервисами](#35-наблюдаемость-между-сервисами)
  - [3.6. Kubernetes: минимум для продакшена](#36-kubernetes-минимум-для-продакшена)
  - [3.7. Helm и локальный кластер](#37-helm-и-локальный-кластер)
  - [3.8. Архитектура, trade-offs, ошибки](#38-архитектура-trade-offs-ошибки)
- [4. План реализации](#4-план-реализации)
- [5. Definition of Done](#5-definition-of-done)
- [6. Self-review и вопросы на интервью](#6-self-review-и-вопросы-на-интервью)
- [7. Источники](#7-источники)

## 1. Цель и контекст рынка

Построить **Mesh** — три gRPC-сервиса (`auth`, `catalog`, `orders`), REST-шлюз через grpc-gateway и деплой в
локальный Kubernetes через Helm. Сервисы общаются по protobuf-контрактам, передают дедлайны, трейсы и метаданные.

Зачем это рынку: gRPC явно требуется в **29%** вакансий РФ (Cloud.ru, БЮРО 1440), Kubernetes — в 21% РФ и
**56%** зарубежных. Для платформенных и инфраструктурных ролей это обязательный навык. Даже если вы пойдёте в
продукт на REST, понимание контрактов и деплоя отличает Middle от Junior.

**Главный win:** вы умеете проектировать backward-compatible контракт, поднимать несколько сервисов в K8s и
объяснять, что происходит с запросом от Ingress до БД.

## 2. Что вы освоите

| Тема | Теория | Практика | Доказательство |
|---|---|---|---|
| Protobuf | §3.1 | proto3, buf, breaking check | `proto/` |
| gRPC | §3.2 | unary + server streaming, interceptors | `internal/grpc` |
| Discovery/LB | §3.3 | K8s DNS, headless service | `deploy/` |
| Resilience | §3.4 | deadlines, retries, circuit breaker | `internal/client` |
| Observability | §3.5 | OTel interceptors, metrics | `internal/otel` |
| Kubernetes | §3.6 | Deployment, probes, HPA, PDB | `deploy/k8s` |
| Helm | §3.7 | chart, values, template | `charts/mesh` |

## 3. Теория

> **Веб-версия этого раздела:** [theory.html](./theory.html) — с навигацией, подсветкой кода
> и кнопкой «скопировать код». Markdown ниже остаётся каноническим исходником.

### 3.1. Protobuf: контракт, который переживёт версии

Protobuf — бинарный формат и IDL. Контракт живёт дольше кода: клиенты обновляются независимо, старые версии
должны работать.

```proto
syntax = "proto3";

package catalog.v1;
option go_package = "github.com/you/mesh/gen/catalog/v1;catalogv1";

message Product {
  string id = 1;
  string name = 2;
  int64 price_cents = 3;
  repeated string tags = 4;
  optional string description = 5;
}

message GetProductRequest {
  string id = 1;
}

service CatalogService {
  rpc GetProduct(GetProductRequest) returns (Product);
  rpc WatchProducts(WatchProductsRequest) returns (stream Product);
}
```

Правила совместимости:

- **Никогда не переиспользуйте номера полей.** Удалённое поле помечайте `reserved 7; reserved "old_name";`.
- **Добавляйте новые поля**, не меняйте смысл старых. Старый клиент просто не увидит новое поле.
- **`optional`** даёт presence: можно отличить «не задано» от нулевого значения.
- **`oneof`** для взаимоисключающих вариантов; **`map`** для словарей.
- Не меняйте тип поля без анализа wire-совместимости: `int32`/`int64`/`bool` формально совместимы по
  wire-формату, но семантика при такой замене меняется. Помните, что `sint32`/`sint64` используют zigzag
  и не совместимы с `int32`/`int64` по wire-формату.
- Версионируйте пакет: `catalog.v1`, `catalog.v2`. Не ломайте `v1`.

`buf` в CI:

```bash
buf lint
buf breaking --against '.git#branch=main'
buf generate
```

Это ловит удаление поля или смену типа до того, как сломается прод.

### 3.2. gRPC: unary, streaming, deadlines, interceptors

gRPC работает поверх HTTP/2: один connection, мультиплексирование, бинарные кадры. Четыре режима:

- **Unary** — один запрос, один ответ (большинство вызовов).
- **Server streaming** — один запрос, поток ответов (`WatchProducts`).
- **Client streaming** — поток запросов, один ответ (загрузка файла).
- **Bidirectional** — оба потока (чат, синхронизация).

**Deadlines.** В gRPC дедлайн — часть контракта вызова. Он передаётся заголовком `grpc-timeout` и превращается
в `context.DeadlineExceeded`. Всегда ставьте дедлайн на клиенте; сервер должен его уважать и прерывать работу.

```go
ctx, cancel := context.WithTimeout(ctx, 2*time.Second)
defer cancel()
resp, err := client.GetProduct(ctx, &catalogv1.GetProductRequest{Id: id})
```

**Metadata** — аналог заголовков: `authorization`, `x-request-id`, `traceparent`. Не кладите туда большие
данные и PII.

**Status codes.** gRPC использует свои коды: `NotFound`, `InvalidArgument`, `PermissionDenied`,
`Unauthenticated`, `DeadlineExceeded`, `Unavailable`, `ResourceExhausted`. Маппинг в HTTP делает gateway.

**Interceptors** — middleware для gRPC:

```go
srv := grpc.NewServer(
    grpc.ChainUnaryInterceptor(
        recoveryInterceptor,
        requestIDInterceptor,
        authInterceptor,
        otelInterceptor,
    ),
)
```

Для стримингов нужны отдельные `StreamInterceptor`.

**Health.** Подключите стандартный `grpc_health_v1` и обновляйте статус при готовности зависимостей.

**Graceful stop.** `GracefulStop()` ждёт завершения активных RPC; оберните в таймаут и только потом `Stop()`.

### 3.3. Service discovery и балансировка

В Kubernetes не нужно вручную регистрировать адреса: есть DNS.

- **ClusterIP Service** — стабильный виртуальный IP, kube-proxy балансирует на поды.
- **Headless Service** (`clusterIP: None`) — DNS возвращает IP подов; клиент может балансировать сам.
- **gRPC + ClusterIP** имеет нюанс: HTTP/2 connection долгоживущий, поэтому L4-балансировка закрепляет поток
  на одном поде. Варианты: headless + client-side LB, service mesh (Envoy/Linkerd), или отдельный proxy.

```go
conn, err := grpc.NewClient(
    "dns:///catalog-headless:50051", // headless Service: DNS отдаёт IP подов
    grpc.WithTransportCredentials(insecure.NewCredentials()),
    grpc.WithDefaultServiceConfig(`{"loadBalancingConfig":[{"round_robin":{}}]}`),
)
```

С обычным ClusterIP DNS вернёт один виртуальный IP, и `round_robin` будет балансировать в пустоту. Для
client-side LB нужен именно headless Service.

`wait-for-ready` включайте осознанно: иначе первый вызов упадёт, пока поды стартуют.

### 3.4. Отказоустойчивость вызовов

- **Timeout** на каждый вызов, меньше бюджета родительского запроса.
- **Retry** только для идемпотентных методов и кода `Unavailable`; `DeadlineExceeded` повторяйте только
  если дедлайн был на одну попытку и бюджет родителя ещё позволяет повтор.
- **Circuit breaker** — после серии ошибок перестать долбить упавший сервис, отдавать fallback/ошибку.
- **Bulkhead** — отдельные пулы/лимиты для разных зависимостей, чтобы одна не съела все ресурсы.
- **Load shedding** — при перегрузке отклонять часть запросов быстро (429/ResourceExhausted), а не копить очередь.
- **Hedged requests** — дублировать запрос при высокой latency; осторожно, удваивает нагрузку.

Ключевая идея: **таймаут родителя должен быть больше таймаута ребёнка**, иначе вы отмените полезную работу.

### 3.5. Наблюдаемость между сервисами

OpenTelemetry в Go:

- `otelgrpc` interceptor создаёт span на каждый RPC и прокидывает `traceparent` через metadata.
- `otelhttp` — для REST gateway.
- Метрики: длительность, коды ответов, размеры сообщений.
- Логи коррелируются по `trace_id` и `request_id`.

Экспорт: OTLP → Collector → Tempo/Jaeger + Prometheus. В курсе достаточно Collector + Jaeger all-in-one.

### 3.6. Kubernetes: минимум для продакшена

- **Deployment** — replicas, strategy, labels.
- **Service** — доступ внутри кластера.
- **Ingress** — внешний HTTP-вход (в kind — nginx ingress).
- **ConfigMap/Secret** — конфигурация; секреты не в git.
- **Probes**:
  - `readinessProbe` — можно ли отправлять трафик;
  - `livenessProbe` — жив ли процесс (не делайте её зависимой от БД, иначе рестарт-петля);
  - `startupProbe` — для медленного старта.
- **Resources**: requests/limits для CPU и памяти. Без requests поды всё равно запустятся, но получат
  `BestEffort`: их первыми вытеснят, а HPA по CPU не сможет считать утилизацию.
- **HPA** — автомасштабирование по CPU (из коробки) и по RPS/кастомным метрикам (через adapter).
- **PDB** — не убить все поды при обслуживании узла.
- **Security context**: non-root, read-only root FS, dropped capabilities.

### 3.7. Helm и локальный кластер

Структура чарта:

```
charts/mesh/
├── Chart.yaml
├── values.yaml
└── templates/
    ├── deployment.yaml
    ├── service.yaml
    ├── ingress.yaml
    ├── hpa.yaml
    └── _helpers.tpl
```

```bash
helm lint charts/mesh
helm template mesh charts/mesh -f values-local.yaml
helm upgrade --install mesh charts/mesh -n mesh --create-namespace
```

Локально: `kind create cluster`, `kubectl apply`, ingress-nginx. Не пытайтесь воспроизвести весь прод — цель
понять объекты и петлю деплоя.

### 3.8. Архитектура, trade-offs, ошибки

```
client → Ingress → gateway (REST) → auth / catalog / orders (gRPC)
                                      │        │         │
                                      └────────┴─────────┘
                                           PostgreSQL
```

Общая БД на три сервиса — упрощение курса. В проде у каждого сервиса обычно своя схема или своя БД,
иначе микросервисы снова делят одно состояние.

| Решение | Плюсы | Минусы | Когда |
|---|---|---|---|
| REST gateway + gRPC | внешний REST, внутренний контракт | два слоя | публичный API |
| Чистый gRPC | скорость, типы | сложнее клиентам | внутренние сервисы |
| ClusterIP | просто | L4-закрепление HTTP/2 | простые случаи |
| Headless + LB | реальная балансировка | сложнее | gRPC в проде |
| Монолит | нет сети | связность | до 3–5 команд |
| Микросервисы | независимый деплой | распределённые сбои | реальная потребность |

Частые ошибки:

- Переиспользование номера поля в proto → старый клиент читает мусор.
- Нет дедлайнов → каскадные зависания.
- `livenessProbe` проверяет БД → рестарт-петля при недоступной БД.
- Нет requests/limits → OOM/eviction.
- Секреты в `values.yaml`.
- gRPC-клиент через ClusterIP и удивление, что весь трафик на одном поде.
- `context.Background()` в interceptor → отмена не работает.
- Нет `reserved` при удалении поля.

## 4. План реализации

### M0. Контракты — 6 ч

- [ ] `buf.yaml`, `buf.gen.yaml`, структура `proto/`.
- [ ] `auth.v1`, `catalog.v1`, `orders.v1`.
- [ ] Генерация Go-кода, `buf lint`, `buf breaking` в CI (в `actions/checkout` — `fetch-depth: 0`,
  иначе не с чем сравнивать).
- [ ] Health-сервис в каждом.

**Acceptance:** `buf generate` воспроизводим; CI падает при удалении поля.

### M1. Auth-сервис — 8 ч

- [ ] Register/Login, bcrypt/argon2id, JWT.
- [ ] gRPC-сервер с interceptors: recovery, request ID, logging.
- [ ] Валидация, маппинг ошибок в gRPC codes.
- [ ] Интеграционные тесты с bufconn.

**Acceptance:** `grpcurl` логинит пользователя; неверный пароль → `Unauthenticated`.

### M2. Catalog и Orders — 10 ч

- [ ] CRUD товаров, создание заказа.
- [ ] Orders вызывает Catalog и Auth по gRPC с дедлайнами.
- [ ] Метаданные: `authorization`, `x-request-id`.
- [ ] Server streaming `WatchProducts`.

**Acceptance:** заказ создаётся только с валидным токеном и существующим товаром; при таймауте Catalog
заказ не создаётся.

### M3. REST gateway — 6 ч

- [ ] grpc-gateway с аннотациями.
- [ ] Единый формат ошибок, маппинг gRPC → HTTP.
- [ ] CORS, лимит тела, таймауты.
- [ ] OpenAPI из proto.

**Acceptance:** `curl` создаёт заказ; `404` и `401` соответствуют gRPC-кодам.

### M4. Kubernetes + Helm — 10 ч

- [ ] kind-кластер, ingress-nginx, metrics-server.
- [ ] Deployment/Service/ConfigMap/Secret для трёх сервисов.
- [ ] Headless Service для catalog + `round_robin`; сравнить распределение с ClusterIP.
- [ ] Probes, resources (requests/limits), HPA, PDB.
- [ ] Makefile: `kind-up`, `deploy`, `undeploy`.
- [ ] Helm-чарт с `values-local.yaml`.
- [ ] `helm upgrade --install` и smoke-тест.

**Acceptance:** поды проходят readiness; убийство пода не роняет сервис; HPA масштабирует при нагрузке
(для этого установлен metrics-server и заданы CPU requests).

### M5. Observability и resilience — 8 ч

- [ ] OTel interceptors, экспорт в Collector/Jaeger.
- [ ] Prometheus-метрики по RPC.
- [ ] Retry с backoff, circuit breaker на клиенте.
- [ ] Bulkhead/load shedding на gateway; hedged requests — обсудить, не включать по умолчанию.
- [ ] Health/readiness, graceful stop.

**Acceptance:** в Jaeger виден трейс из gateway через три сервиса; при падении Catalog gateway отдаёт 503,
а не висит.

### M6. Тесты и документация — 6 ч

- [ ] Интеграционный тест «gateway → auth → catalog → orders».
- [ ] Нагрузочный тест 100 RPS, замер p99.
- [ ] README: архитектура, деплой, grpcurl-примеры.
- [ ] Runbook: pod CrashLoop, 503, OOM.
- [ ] Mock-интервью.

**Acceptance:** новый разработчик деплоит по README за 15 минут.

## 5. Definition of Done

- `make kind-up && make deploy` поднимает все сервисы.
- `buf breaking` и линтер в CI; контракты версионированы.
- У каждого RPC есть дедлайн; retry только идемпотентных.
- Probes разделены: readiness ≠ liveness.
- В Jaeger виден сквозной трейс; в Prometheus — метрики по сервисам.
- Секреты не в git; pod запускается non-root.
- Helm-чарт проходит `helm lint` и `helm template`.

## 6. Self-review и вопросы на интервью

- Как обеспечить обратную совместимость proto?
- Что произойдёт, если удалить поле без `reserved`?
- Чем unary отличается от server streaming?
- Как передаётся дедлайн в gRPC?
- Почему gRPC через ClusterIP может балансировать плохо?
- Чем readiness отличается от liveness и что будет при ошибке?
- Зачем requests/limits и что такое OOMKilled?
- Как работает HPA и по каким метрикам масштабировать?
- Как связать трейсы между gateway и сервисами?
- Когда микросервисы — плохая идея?

## 7. Источники

- [gRPC Docs](https://grpc.io/docs/) · [gRPC Go: Interceptors](https://grpc.io/docs/guides/interceptors/)
- [Protobuf proto3](https://protobuf.dev/programming-guides/proto3/) · [Buf Docs](https://buf.build/docs/)
- [grpc-gateway](https://grpc-ecosystem.github.io/grpc-gateway/)
- [Kubernetes Docs](https://kubernetes.io/docs/) · [Helm Docs](https://helm.sh/docs/)
- [kind](https://kind.sigs.k8s.io/) · [OpenTelemetry Go](https://pkg.go.dev/go.opentelemetry.io/otel)
- [Google SRE Book](https://sre.google/books/) — главы про каскадные отказы и таймауты.
