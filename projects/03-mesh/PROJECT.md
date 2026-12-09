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
  - [3.9. gRPC под нагрузкой: лимиты, балансировка, ошибки](#39-grpc-под-нагрузкой-лимиты-балансировка-ошибки)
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
> и печатной вёрсткой. Markdown ниже остаётся каноническим исходником.

### 3.1. Protobuf: контракт, который переживёт версии

**Зачем это знать.** В Mesh три сервиса общаются по gRPC. Контракт живёт дольше кода: клиенты
обновляются независимо, старые версии должны работать. Ошибка в proto-номере ломает совместимость
тихо, без ошибки компиляции.

**Mental model.** Protobuf — бинарный формат и IDL. Номер поля — это адрес в wire-формате, а не
«порядковый номер». Поменяли номер — сломали совместимость; переиспользовали — старый клиент
прочитает мусор.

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

**Правила совместимости.**

- Никогда не переиспользуйте номера полей. Удалённое поле помечайте
  `reserved 7; reserved "old_name";`.
- Добавляйте новые поля, не меняйте смысл старых. Старый клиент не увидит новое поле.
- `optional` даёт presence: можно отличить «не задано» от нулевого значения.
- `oneof` — для взаимоисключающих вариантов; `map` — для словарей.
- `int32`/`int64`/`bool` формально совместимы по wire-формату, но семантика меняется.
  `sint32`/`sint64` используют zigzag и не совместимы с `int32`/`int64`.
- Версионируйте пакет: `catalog.v1`, `catalog.v2`; не ломайте `v1`.

`buf` в CI:

```bash
buf lint
buf breaking --against '.git#branch=main'
buf generate
```

`buf breaking` ловит удаление поля или смену типа до прода. В GitHub Actions нужен `fetch-depth: 0`,
иначе не с чем сравнивать.

**Failure modes.**

- Переиспользован номер поля — старый клиент читает мусор.
- Удалено поле без `reserved` — номер можно случайно занять снова.
- `sint32` заменил `int32` — wire-несовместимость.
- Нет `buf breaking` — ошибка находится в проде.

**Проверь себя.** Почему номер поля важнее имени? Что делает `reserved`? Чем `sint32` отличается от
`int32`? Зачем `fetch-depth: 0`?

**Источники:** [Protobuf proto3](https://protobuf.dev/programming-guides/proto3/),
[Buf Docs](https://buf.build/docs/).

### 3.2. gRPC: unary, streaming, deadlines, interceptors

**Зачем это знать.** gRPC — не «REST по-другому». Это HTTP/2 с мультиплексированием, дедлайнами
и своими кодами ошибок. Если не поставить дедлайн, запрос может висеть до таймаута ОС.

**Mental model.** Один HTTP/2 connection несёт много streams. Дедлайн — часть контракта вызова:
он передаётся заголовком `grpc-timeout` и превращается в `context.DeadlineExceeded`. Сервер обязан
его уважать.

Четыре режима:

- **Unary** — один запрос, один ответ.
- **Server streaming** — один запрос, поток ответов (`WatchProducts`).
- **Client streaming** — поток запросов, один ответ.
- **Bidirectional** — оба потока.

```go
ctx, cancel := context.WithTimeout(ctx, 2*time.Second)
defer cancel()
resp, err := client.GetProduct(ctx, &catalogv1.GetProductRequest{Id: id})
```

**Metadata** — аналог заголовков: `authorization`, `x-request-id`, `traceparent`. Не кладите туда
большие данные и PII.

**Status codes.** gRPC использует свои коды: `NotFound`, `InvalidArgument`, `PermissionDenied`,
`Unauthenticated`, `DeadlineExceeded`, `Unavailable`, `ResourceExhausted`. Маппинг в HTTP делает
gateway.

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

**Health.** Подключите `grpc_health_v1` и обновляйте статус при готовности зависимостей.
**Graceful stop.** `GracefulStop()` ждёт активные RPC; оберните в таймаут и только потом `Stop()`.

**Failure modes.**

- Нет дедлайна — каскадные зависания.
- `context.Background()` в interceptor — отмена не работает.
- Нет `StreamInterceptor` — стриминг без auth/logging.
- `GracefulStop()` без таймаута — деплой висит.

**Проверь себя.** Чем unary отличается от server streaming? Как передаётся дедлайн? Зачем
`ChainUnaryInterceptor`? Что делает `GracefulStop`?

**Источники:** [gRPC Core Concepts](https://grpc.io/docs/what-is-grpc/core-concepts/),
[grpc-go](https://pkg.go.dev/google.golang.org/grpc).

### 3.3. Service discovery и балансировка

**Зачем это знать.** В Kubernetes `ClusterIP` выглядит как балансировщик, но для gRPC он закрепляет
долгий HTTP/2-поток на одном поде. Без headless Service и client-side LB весь трафик может уйти
в один под.

**Mental model.** L4-балансировщик видит TCP-соединение, а не RPC. gRPC мультиплексирует RPC в одном
соединении, поэтому балансировка должна работать на уровне соединений/адресов.

- **ClusterIP Service** — стабильный виртуальный IP, kube-proxy балансирует L4.
- **Headless Service** (`clusterIP: None`) — DNS возвращает IP подов; клиент балансирует сам.
- **gRPC + ClusterIP** — поток закрепляется на одном поде.
- Варианты: headless + client-side LB, service mesh (Envoy/Linkerd), отдельный proxy.

```go
conn, err := grpc.NewClient(
    "dns:///catalog-headless:50051", // headless Service: DNS отдаёт IP подов
    grpc.WithTransportCredentials(insecure.NewCredentials()),
    grpc.WithDefaultServiceConfig(`{"loadBalancingConfig":[{"round_robin":{}}]}`),
)
```

`grpc.NewClient` не соединяется сразу; соединение устанавливается на первом RPC. `grpc.Dial`/
`WithBlock` — легаси. `wait-for-ready` включайте осознанно: иначе первый вызов упадёт, пока поды
стартуют.

**Failure modes.**

- gRPC через ClusterIP — весь трафик на одном поде.
- `round_robin` с ClusterIP — балансировка «в пустоту».
- `wait-for-ready` всегда — запрос висит вместо быстрого fail.
- Нет headless Service — client-side LB не видит поды.

**Проверь себя.** Почему ClusterIP не балансирует gRPC? Когда нужен headless? Чем `grpc.NewClient`
отличается от `Dial`? Что делает `wait-for-ready`?

**Источники:** [Kubernetes Service](https://kubernetes.io/docs/concepts/services-networking/service/),
[gRPC Name Resolution](https://grpc.io/docs/guides/custom-name-resolution/).

### 3.4. Отказоустойчивость вызовов

**Зачем это знать.** В распределённой системе сбой одного сервиса не должен ронять весь заказ.
Но retry без бюджета превращает сбой в шторм.

**Mental model.** Таймаут — бюджет. Таймаут родителя больше таймаута ребёнка, иначе вы отмените
полезную работу. Retry — только для идемпотентных методов; breaker — не retry.

- **Timeout** на каждый вызов, меньше бюджета родителя.
- **Retry** только для идемпотентных методов и `Unavailable`; `DeadlineExceeded` — только если
  бюджет позволяет.
- **Circuit breaker** — после серии ошибок перестать долбить упавший сервис.
- **Bulkhead** — отдельные пулы/лимиты для зависимостей.
- **Load shedding** — быстро отклонять часть запросов (429/ResourceExhausted).
- **Hedged requests** — дублировать запрос при высокой latency; только идемпотентные.

**Worked example.** Retry с бюджетом: попытка не начинается, если до дедлайна меньше 50 ms, а
`DeadlineExceeded` не повторяется. Функция вызывается только для идемпотентного метода; пример
собирается `go build` без внешних зависимостей.

```go
// verified: go build
package main

import (
    "context"
    "errors"
    "fmt"
    "time"
)

// retryIdempotent assumes call is idempotent and returns only retryable errors.
func retryIdempotent(ctx context.Context, attempts int, call func(context.Context) error) error {
    if attempts < 1 {
        return errors.New("no attempts")
    }

    var last error
    for i := 0; i < attempts; i++ {
        if deadline, ok := ctx.Deadline(); ok && time.Until(deadline) < 50*time.Millisecond {
            break
        }

        err := call(ctx)
        if err == nil {
            return nil
        }
        if errors.Is(err, context.DeadlineExceeded) || errors.Is(err, context.Canceled) {
            return err // the budget is spent; another attempt only amplifies the outage
        }
        last = err

        select {
        case <-ctx.Done():
            return ctx.Err()
        case <-time.After(time.Duration(i+1) * 100 * time.Millisecond):
        }
    }
    if last == nil {
        return errors.New("deadline is too close for another attempt")
    }
    return fmt.Errorf("after %d attempts: %w", attempts, last)
}

func main() {}
```

**Failure modes.**

- Retry `DeadlineExceeded` без бюджета — каскадное усиление.
- Breaker и retry путают — storm.
- Нет bulkhead — одна зависимость съедает все ресурсы.
- Hedging на неидемпотентном методе — дубли.

**Проверь себя.** Почему таймаут родителя больше? Когда retry безопасен? Чем breaker отличается от
retry? Когда hedging оправдан?

**Источники:** [gRPC Retry](https://grpc.io/docs/guides/retry/),
[Google SRE Book](https://sre.google/books/).

### 3.5. Наблюдаемость между сервисами

**Зачем это знать.** В микросервисах ошибка может быть в gateway, auth, catalog или orders. Без
трейсов и корреляции логов поиск причины превращается в гадание.

**Mental model.** Trace — путь запроса; span — одна операция; `traceparent` связывает сервисы.
Метрики отвечают «сколько», трейсы — «где», логи — «что именно».

OpenTelemetry в Go:

- `otelgrpc` interceptor создаёт span на каждый RPC и прокидывает `traceparent` через metadata.
- `otelhttp` — для REST gateway.
- Метрики: длительность, коды, размеры сообщений.
- Логи коррелируются по `trace_id` и `request_id`.

Экспорт: OTLP → Collector → Tempo/Jaeger + Prometheus. В курсе достаточно Collector + Jaeger
all-in-one.

**Failure modes.**

- Нет propagation — трейс обрывается на gateway.
- Логи без `trace_id` — нельзя связать с трейсом.
- 100% sampling в проде — дорого; 1% — ошибки не видны.
- Нет метрик по кодам — непонятно, где деградация.

**Проверь себя.** Чем span отличается от trace? Зачем `traceparent`? Что выбрать: head или tail
sampling? Как связать лог и трейс?

**Источники:** [OpenTelemetry Go](https://pkg.go.dev/go.opentelemetry.io/otel),
[OTel Semantic Conventions](https://opentelemetry.io/docs/concepts/semantic-conventions/).

### 3.6. Kubernetes: минимум для продакшена

**Зачем это знать.** Pod, который запускается локально, и pod, который переживает eviction, HPA
и rolling update, — разные вещи. Минимум ниже закрывает большую часть прод-проблем.

**Mental model.** Kubernetes управляет желаемым состоянием. Probes отвечают на разные вопросы:
readiness — «можно ли отправлять трафик», liveness — «жив ли процесс», startup — «запустился ли».
Resources/QoS определяют, кого вытеснят первым.

- **Deployment** — replicas, strategy, labels.
- **Service** — доступ внутри кластера; **Ingress** — внешний HTTP-вход.
- **ConfigMap/Secret** — конфигурация; секреты не в git.
- **Probes:** readiness, liveness, startup; liveness не зависит от БД.
- **Resources:** requests/limits; без requests — `BestEffort`, HPA по CPU не работает.
- **HPA** — CPU из коробки, RPS/кастомные метрики через adapter; нужен metrics-server.
- **PDB** — не убить все поды при обслуживании узла.
- **Security context:** non-root, read-only root FS, dropped capabilities.
- **EndpointSlice, NetworkPolicy, QoS** — масштабируемость, изоляция, eviction.

**Failure modes.**

- `livenessProbe` проверяет БД — рестарт-петля.
- Нет requests/limits — OOM/eviction.
- HPA без metrics-server — не масштабирует.
- Секреты в `values.yaml`/git.
- Нет PDB — обслуживание узла убивает все поды.

**Проверь себя.** Чем readiness отличается от liveness? Зачем startup probe? Что такое QoS? Почему
HPA нужен metrics-server?

**Источники:** [Kubernetes Docs](https://kubernetes.io/docs/),
[QoS](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/).

### 3.7. Helm и локальный кластер

**Зачем это знать.** Helm упаковывает манифесты в версионируемый чарт; локальный kind позволяет
проверить деплой без облака. Ошибка в шаблоне видна только при `helm template`/`upgrade`.

**Mental model.** Chart — шаблоны + values; `helm template` рендерит, `helm upgrade --install`
применяет. CRD обновляются отдельно: `helm upgrade` не всегда обновляет CRD.

```text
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

Локально: `kind create cluster`, `kubectl apply`, ingress-nginx. Не пытайтесь воспроизвести весь прод —
цель понять объекты и петлю деплоя.

**Failure modes.**

- CRD не обновился при `helm upgrade`.
- Секреты в `values.yaml`.
- Нет `helm lint`/`template` в CI — шаблон ломается в проде.
- `latest` тег — невоспроизводимый деплой.

**Проверь себя.** Чем `helm template` отличается от `upgrade`? Почему CRD обновляют отдельно? Зачем
`helm lint`? Что даёт kind?

**Источники:** [Helm Docs](https://helm.sh/docs/), [kind](https://kind.sigs.k8s.io/).

### 3.8. Архитектура, trade-offs, ошибки

**Mental model.** Внешний REST gateway → внутренние gRPC-сервисы. Общая БД — упрощение курса; в проде
у каждого сервиса своя схема/БД, иначе микросервисы снова делят состояние.

```text
client → Ingress → gateway (REST) → auth / catalog / orders (gRPC)
                                      │        │         │
                                      └────────┴─────────┘
                                           PostgreSQL
```

| Решение | Плюсы | Минусы | Когда |
|---|---|---|---|
| REST gateway + gRPC | внешний REST, внутренний контракт | два слоя | публичный API |
| Чистый gRPC | скорость, типы | сложнее клиентам | внутренние сервисы |
| ClusterIP | просто | L4-закрепление HTTP/2 | простые случаи |
| Headless + LB | реальная балансировка | сложнее | gRPC в проде |
| Монолит | нет сети | связность | до 3–5 команд |
| Микросервисы | независимый деплой | распределённые сбои | реальная потребность |

**Частые ошибки.**

- Переиспользование номера поля в proto.
- Нет дедлайнов — каскадные зависания.
- `livenessProbe` проверяет БД — рестарт-петля.
- Нет requests/limits — OOM/eviction.
- Секреты в `values.yaml`.
- gRPC через ClusterIP — весь трафик на одном поде.
- `context.Background()` в interceptor.
- Нет `reserved` при удалении поля.

**Проверь себя.** Где граница REST/gRPC? Почему общая БД — упрощение? Что выбрать: ClusterIP или
headless? Когда монолит лучше микросервисов?

**Источники:** [gRPC Docs](https://grpc.io/docs/), [Kubernetes Docs](https://kubernetes.io/docs/).

### 3.9. gRPC под нагрузкой: лимиты, балансировка, ошибки

**Mental model.** gRPC-соединение — долгий HTTP/2-поток. Лимиты и keepalive защищают память и
соединения; resolver/balancer выбирают адрес; retry/hedging управляют хвостом.

**HTTP/2 и лимиты.** `MaxRecvMsgSize`, `MaxSendMsgSize`, `MaxConcurrentStreams`, keepalive
(`Time`, `Timeout`, `PermitWithoutStream`). Без keepalive «мёртвое» соединение живёт до таймаута ОС;
без лимитов большой ответ съедает память.

**Балансировка.** Headless + `round_robin`/`pick_first`; `dns:///`; `grpc.NewClient`; `wait-for-ready`.
Источник: [grpc.NewClient](https://pkg.go.dev/google.golang.org/grpc#NewClient).

**Retry и hedging.** Service config: `maxAttempts`, `initialBackoff`, `maxBackoff`,
`backoffMultiplier`, `retryableStatusCodes`. Только идемпотентные методы. Источник:
[gRPC Retry](https://grpc.io/docs/guides/retry/).

**Ошибки с деталями.** `status.WithDetails` + `errdetails.BadRequest`/`RetryInfo`/`ErrorInfo`.
Не отдавайте stack trace. Источник: [gRPC Status](https://pkg.go.dev/google.golang.org/grpc/status).

**Kubernetes-детали.** `EndpointSlice`, `NetworkPolicy`, QoS, PDB.
Источники: [EndpointSlice](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/),
[NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

**Failure modes.**

- Нет keepalive — «мёртвые» соединения.
- Нет `MaxRecvMsgSize` — OOM.
- Retry на `DeadlineExceeded` без бюджета — каскад.
- Нет NetworkPolicy — поды видят все сервисы.
- `wait-for-ready` всегда — запрос висит.

**Проверь себя.** Зачем `MaxConcurrentStreams`? Чем `pick_first` отличается от `round_robin`? Когда
retry опасен? Зачем `status.WithDetails`?

**Источники:** [gRPC Core Concepts](https://grpc.io/docs/what-is-grpc/core-concepts/),
[gRPC Retry](https://grpc.io/docs/guides/retry/),
[Kubernetes Docs](https://kubernetes.io/docs/).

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
