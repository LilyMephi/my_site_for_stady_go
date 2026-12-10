# Проект 03 — Mesh: gRPC-микросервисы и Kubernetes

> Часть курса «Middle Go». Миссия: [MISSION.md](../../MISSION.md).
> Брифинг: [урок 0003](../../lessons/0003-project-mesh.html).
> **Уровень:** middle · **Время:** 50–60 ч · **Предпосылки:** проект 01 (HTTP, SQL, Docker, базовые тесты).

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
- [8. Что дальше](#8-что-дальше)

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

**Зачем это знать.** Контракт живёт дольше кода: клиенты обновляются независимо, а ошибка в номере
поля ломает совместимость тихо, без ошибки компиляции. Раздел питает M0: контракты `proto/` и
`buf breaking`.

**Mental model.** **Protobuf** — это IDL и бинарный формат. Номер поля — адрес значения в
**wire format** (бинарной кодировке), а не порядковый номер: на проводе поле — тройка
«номер, тип, данные». Имя поля живёт только в исходнике, поэтому переименование безопасно,
а перенумерация — нет.

**Механика.** Wire format кодирует целые varint'ом, строки — длиной и байтами. Отрицательные
`int32`/`int64` в varint занимают 10 байт, поэтому для часто отрицательных чисел берут
`sint32`/`sint64` с **zigzag**: знаковое число сворачивается в беззнаковое (`0 → 0, -1 → 1, 1 → 2`),
и varint остаётся коротким. Цена zigzag — wire-несовместимость с `int32`/`int64`: менять одно на
другое нельзя без смены номера поля.

Правила эволюции контракта:

- Удаляя поле, помечайте номер и имя: `reserved 7, 15 to 18; reserved "old_name";` — компилятор
  запретит занять их снова.
- Новые поля добавляются, смысл старых не меняется: старый клиент не видит новое поле.
- `optional` включает presence — отличает «не задано» от нуля (`0`, `""`, `false`); критично для
  `PATCH`. `oneof` — взаимоисключающие варианты, `map<K,V>` — словарь.
- Первый элемент enum обязан быть нулевым: proto3 считает `0` дефолтом
  (`enum Status { STATUS_UNSPECIFIED = 0; ... }`), добавление значений безопасно.
- **Well-known types** (`google.protobuf.Timestamp`, `Duration`, `Empty`) — стандартная форма для
  времени и nullable-примитивов. **JSON-маппинг:** имена полей — `camelCase`, `int64` — строка
  (иначе JS теряет точность), `bytes` — base64, `Timestamp` — RFC 3339. grpc-gateway (§3.8) отдаёт
  этот JSON наружу.

**Worked example.** Контракт каталога и конфигурация `buf`:

```proto
syntax = "proto3";

package catalog.v1;
option go_package = "github.com/you/mesh/gen/catalog/v1;catalogv1";

import "google/protobuf/timestamp.proto";

message Product {
  string id = 1;
  string name = 2;
  int64 price_cents = 3;            // деньги — minor units, не float
  repeated string tags = 4;
  optional string description = 5;
  google.protobuf.Timestamp created_at = 6;
  reserved 7, 15 to 18;             // бывшие поля
  reserved "old_price";
}

service CatalogService {
  rpc GetProduct(GetProductRequest) returns (Product);
  rpc WatchProducts(WatchProductsRequest) returns (stream Product);
}
```

```yaml
# buf.yaml
version: v2
modules:
  - path: proto
lint:
  use: [STANDARD]
breaking:
  use: [FILE]
```

```yaml
# buf.gen.yaml
version: v2
plugins:
  - local: protoc-gen-go
    out: gen
    opt: paths=source_relative
  - local: protoc-gen-go-grpc
    out: gen
    opt: paths=source_relative
```

Три команды в CI: `buf lint` (стиль), `buf breaking --against '.git#branch=main'` (совместимость),
`buf generate` (код). `buf breaking` ловит удаление поля или смену типа до прода; в GitHub Actions
нужен `fetch-depth: 0`.

**Failure modes.**

- Переиспользован номер поля — старый клиент читает мусор: байты трактуются по новому типу.
- Удалено поле без `reserved` — номер можно занять снова.
- `sint32` заменён на `int32` — wire-несовместимость: те же байты, другой смысл.

**Trade-offs.**

| Решение | Плюсы | Минусы | Когда |
|---|---|---|---|
| Protobuf vs JSON | меньше размер, схема, типы | бинарный, нужна генерация | внутренний RPC |
| `sint32` vs `int32` | компактно для отрицательных | wire-несовместим | счётчики, дельты |
| `optional` vs дефолт | presence, отличает «не задано» | чуть больше байт | `PATCH`, nullable |
| well-known types vs свои | стандарт, JSON-маппинг | зависимость от `google/protobuf` | время, duration |

**Проверь себя.** Почему номер поля важнее имени? Чем `sint32` отличается от `int32`? Почему
первый элемент enum нулевой? Как `int64` выглядит в JSON?

**Источники:** [Protobuf proto3](https://protobuf.dev/programming-guides/proto3/),
[Wire format](https://protobuf.dev/programming-guides/encoding/),
[Buf Docs](https://buf.build/docs/).

### 3.2. gRPC: unary, streaming, deadlines, interceptors

**Зачем это знать.** gRPC — не «REST по-другому»: это HTTP/2 с мультиплексированием потоков,
дедлайнами и своими кодами ошибок. Без дедлайна запрос висит до таймаута ОС. Раздел питает M1–M2:
сервер `auth` с interceptors и вызовы `orders → catalog`.

**Mental model.** Одно TCP-соединение несёт много потоков (streams). Дедлайн — часть контракта:
клиент шлёт его заголовком `grpc-timeout`, сервер превращает в `context` и обязан уважать. Ошибка —
пара «status code + message», а не HTTP-код.

Четыре режима: **unary** (запрос/ответ), **server streaming** (`WatchProducts`: сервер шлёт `Send`
в цикле), **client streaming** (поток запросов, один ответ), **bidirectional** (оба потока).

Сервер на grpc-go:

```go
type CatalogServer struct {
    catalogv1.UnimplementedCatalogServiceServer
    store Store
}

func (s *CatalogServer) GetProduct(ctx context.Context, req *catalogv1.GetProductRequest) (*catalogv1.Product, error) {
    if req.GetId() == "" {
        return nil, status.Error(codes.InvalidArgument, "id is required")
    }
    p, err := s.store.Get(ctx, req.GetId())
    if errors.Is(err, ErrNotFound) {
        return nil, status.Error(codes.NotFound, "product not found")
    }
    if err != nil {
        return nil, status.Errorf(codes.Internal, "store: %v", err)
    }
    return p, nil
}

func (s *CatalogServer) WatchProducts(req *catalogv1.WatchProductsRequest, stream catalogv1.CatalogService_WatchProductsServer) error {
    for p := range s.store.All(req.Context()) {
        if err := stream.Send(p); err != nil {
            return status.Errorf(codes.Internal, "send: %v", err)
        }
    }
    return nil
}
```

**Маппинг ошибок** живёт на границе handler'а: sentinel `ErrNotFound` → `codes.NotFound`.
Для машиночитаемых деталей — `status.WithDetails`; клиент читает их через
`status.FromError(err).Details()`:

```go
st, _ := status.New(codes.InvalidArgument, "validation failed").WithDetails(&errdetails.BadRequest{
    FieldViolations: []*errdetails.BadRequest_FieldViolation{
        {Field: "name", Description: "must not be empty"},
    },
})
return st.Err()
```

`errdetails.BadRequest`/`RetryInfo`/`ErrorInfo` — protobuf-сообщения, а не stack trace.

**Дедлайн и metadata.** Дедлайн шлётся как `grpc-timeout` и автоматически доезжает в `context`
сервера; metadata (`authorization`, `x-request-id`, `traceparent` §3.5) передаётся через
`metadata.AppendToOutgoingContext`/`FromIncomingContext`:

```go
ctx, cancel := context.WithTimeout(ctx, 2*time.Second)
defer cancel()
resp, err := client.GetProduct(ctx, &catalogv1.GetProductRequest{Id: id})
```

**Interceptors** — middleware gRPC, цепочкой через `ChainUnaryInterceptor`; для streaming —
отдельные `StreamInterceptor`:

```go
srv := grpc.NewServer(
    grpc.ChainUnaryInterceptor(recoveryInterceptor, requestIDInterceptor, authInterceptor, otelInterceptor),
    grpc.ChainStreamInterceptor(recoveryStream, authStream, otelStream),
)
```

**Health и graceful stop.** `grpc_health_v1` + статус по готовности зависимостей — так пробы
Kubernetes (§3.6) и **grpcurl** (CLI-клиент gRPC, как `curl` для REST) видят живость.
`GracefulStop()` ждёт активные RPC; оберните ожидание в таймаут, иначе деплой зависнет.

**Worked example.** Тест без сокета через **bufconn** — in-memory listener, который ведёт себя как
сеть, но не занимает порт:

```go
func dialer(lis *bufconn.Listener) func(context.Context, string) (net.Conn, error) {
    return func(context.Context, string) (net.Conn, error) { return lis.Dial() }
}

func TestGetProduct(t *testing.T) {
    lis := bufconn.Listen(1 << 20)
    srv := grpc.NewServer()
    catalogv1.RegisterCatalogServiceServer(srv, &CatalogServer{store: fakeStore{}})
    go srv.Serve(lis)
    t.Cleanup(srv.Stop)

    conn, err := grpc.NewClient("passthrough:///bufnet",
        grpc.WithContextDialer(dialer(lis)),
        grpc.WithTransportCredentials(insecure.NewCredentials()))
    if err != nil { t.Fatal(err) }
    defer conn.Close()

    _, err = catalogv1.NewCatalogServiceClient(conn).GetProduct(
        context.Background(), &catalogv1.GetProductRequest{Id: "missing"})
    if status.Code(err) != codes.NotFound { t.Fatalf("want NotFound, got %v", err) }
}
```

Перехватчики, metadata и статусы в bufconn работают как в проде, без порта и сети.

**Failure modes.**

- Нет дедлайна — зависший вызов копит горутины и соединения.
- `context.Background()` в interceptor — отмена и дедлайн не проходят вниз.
- Возврат `err` без `status.Error` — клиент получает `codes.Unknown`.
- `GracefulStop()` без таймаута — rolling update висит на зависшем RPC.

**Trade-offs.**

| Решение | Плюсы | Минусы | Когда |
|---|---|---|---|
| gRPC vs REST | типы, streaming, дедлайны | нужна генерация, неудобен curl | внутренние сервисы |
| bufconn vs порт | быстро, нет конфликтов портов | не тестирует сеть/TLS | unit/интеграционные тесты |
| `WithDetails` vs `status.Error` | машиночитаемая ошибка | больше кода | валидация, retry-подсказки |

**Проверь себя.** Как дедлайн доезжает до сервера? Что делает `status.WithDetails`? Зачем тестам
bufconn?

**Источники:** [gRPC Core Concepts](https://grpc.io/docs/what-is-grpc/core-concepts/),
[grpc-go](https://pkg.go.dev/google.golang.org/grpc),
[bufconn](https://pkg.go.dev/google.golang.org/grpc/test/bufconn).

### 3.3. Service discovery и балансировка

**Зачем это знать.** В Kubernetes `ClusterIP` выглядит как балансировщик, но для gRPC закрепляет
долгий HTTP/2-поток на одном поде: без headless Service и client-side LB весь трафик уходит в один
под. Раздел питает M4: headless Service для `catalog`.

**Mental model.** L4-балансировщик видит TCP-соединение, а не RPC, а gRPC мультиплексирует сотни RPC
в одном соединении. Resolver достаёт список IP подов, balancer выбирает адрес для каждого RPC.

- **ClusterIP Service** — виртуальный IP; kube-proxy балансирует L4, и все RPC едут по одному
  соединению к одному поду.
- **Headless Service** (`clusterIP: None`) — DNS возвращает IP подов; клиент балансирует сам.
- Варианты: headless + client-side LB, service mesh (Envoy/Linkerd) или proxy перед gRPC.

```go
conn, err := grpc.NewClient(
    "dns:///catalog-headless:50051", // headless: DNS отдаёт IP подов
    grpc.WithTransportCredentials(insecure.NewCredentials()),
    grpc.WithDefaultServiceConfig(`{"loadBalancingConfig":[{"round_robin":{}}]}`),
)
```

`grpc.NewClient` соединяется лениво, на первом RPC; `grpc.Dial`/`WithBlock` — легаси.
`wait-for-ready` включайте осознанно: с ним первый вызов ждёт подов, без него — быстро падает.
Для старта выгоднее быстрый fail + retry (§3.4).

**Failure modes.**

- gRPC через ClusterIP — весь трафик на одном поде, остальные простаивают.
- `wait-for-ready` всегда — запрос висит вместо быстрого fail.

**Проверь себя.** Почему ClusterIP не балансирует gRPC? Чем `grpc.NewClient` отличается от `Dial`?

**Источники:** [Kubernetes Service](https://kubernetes.io/docs/concepts/services-networking/service/),
[gRPC Name Resolution](https://grpc.io/docs/guides/custom-name-resolution/).

### 3.4. Отказоустойчивость вызовов

**Зачем это знать.** Сбой одного сервиса не должен ронять заказ, но retry без бюджета превращает
сбой в шторм. Раздел питает M5: retry, breaker, bulkhead и load shedding на клиенте.

**Mental model.** Таймаут — бюджет: таймаут родителя больше таймаута ребёнка, иначе вы отмените
полезную работу. Retry — политика, а не цикл: только идемпотентные методы и retryable-коды.
Breaker — не retry: он прекращает попытки.

- **Timeout** на каждый вызов, меньше бюджета родителя.
- **Circuit breaker** — после серии ошибок быстрый отказ, затем пробный half-open.
- **Bulkhead** — отдельные лимиты (пулы, семафоры) на зависимость: сбой одной не съедает ресурсы всех.
- **Load shedding** — при перегрузке отклонять часть запросов (`429`/`ResourceExhausted`), а не копить очередь.
- **Hedged requests** — дублировать запрос после p95, только идемпотентные.

**Worked example.** gRPC-дедлайн приходит как `status.Error(codes.DeadlineExceeded, ...)`, а не как
`context.DeadlineExceeded`, поэтому `errors.Is(err, context.DeadlineExceeded)` его не ловит — нужен
`status.Code(err)`:

```go
// retryIdempotent: повторяет только retryable-коды, с jitter, в рамках бюджета ctx.
func retryIdempotent(ctx context.Context, attempts int, call func(context.Context) error) error {
    if attempts < 1 {
        return errors.New("no attempts")
    }
    var last error
    for i := 0; i < attempts; i++ {
        if d, ok := ctx.Deadline(); ok && time.Until(d) < 50*time.Millisecond {
            break
        }
        if err := call(ctx); err != nil {
            if !isRetryable(err) {
                return err
            }
            last = err
        } else {
            return nil
        }
        select {
        case <-ctx.Done():
            return ctx.Err()
        case <-time.After(backoff(i)):
        }
    }
    if last == nil {
        return errors.New("deadline is too close for another attempt")
    }
    return fmt.Errorf("after %d attempts: %w", attempts, last)
}

func isRetryable(err error) bool {
    switch status.Code(err) {
    case codes.Unavailable, codes.Aborted:
        return true
    case codes.ResourceExhausted:
        return true // только если сервис просит подождать
    case codes.DeadlineExceeded:
        return false // бюджет потрачен
    default:
        return false // InvalidArgument, PermissionDenied, NotFound, FailedPrecondition
    }
}

// backoff: (i+1)*100ms + jitter до половины интервала.
func backoff(i int) time.Duration {
    base := time.Duration(i+1) * 100 * time.Millisecond
    return base + time.Duration(rand.Int64N(int64(base/2+1)))
}
```

Проверка «не retry'ит `InvalidArgument`»: `call` возвращает
`status.Error(codes.InvalidArgument, ...)`, функция должна вернуть её после **одной** попытки.
На `Unavailable` с `attempts=3` — wrapped-ошибка после трёх.

**Failure modes.**

- Retry `DeadlineExceeded` без бюджета — каскадное усиление.
- Нет bulkhead — одна медленная зависимость занимает все горутины.
- Hedging на неидемпотентном методе — дубликаты эффекта.

**Trade-offs.**

| Решение | Плюсы | Минусы | Когда |
|---|---|---|---|
| Retry сразу | доступность | каскад без бюджета | идемпотентные + короткий дедлайн |
| Breaker | защищает от шторма | настройка порогов | зависимость, которая «падает» |
| Load shedding | держит p99 | отказ части клиентов | пиковая нагрузка |

**Проверь себя.** Почему таймаут родителя больше? Почему `errors.Is(err, context.DeadlineExceeded)`
не ловит gRPC-дедлайн?

**Источники:** [gRPC Retry](https://grpc.io/docs/guides/retry/),
[Google SRE Book](https://sre.google/books/).

### 3.5. Наблюдаемость между сервисами

**Зачем это знать.** Ошибка может быть в gateway, `auth`, `catalog` или `orders`. Без трейсов и
корреляции логов вы гадаете, где запрос задержался. Раздел питает M5: OTel и экспорт в Collector/Jaeger.

**Mental model.** **Trace** — путь запроса через сервисы; **span** — одна операция. **traceparent**
переносит идентификаторы между сервисами, чтобы spans складывались в один trace. Метрики — «сколько»,
трейсы — «где», логи — «что».

**Механика.** **traceparent** — заголовок W3C Trace Context, формат
`version-trace_id-span_id-flags`. Пример `00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01`:
`00` — версия, `4bf92f…4736` — 32 hex-символа trace ID, `00f067…b7` — 16 hex-символов span ID,
`01` — флаги (младший бит — sampled). Ставит его первый сервис (SDK при создании root span); дальше
каждый сервис читает trace ID, генерирует свой span ID и передаёт заголовок. В gRPC это metadata
с ключом `traceparent`, в REST — HTTP-заголовок.

**OpenTelemetry (OTel)** — SDK, который инструментирует сервис и экспортирует сигналы. `otelgrpc`
создаёт span на RPC и прокидывает `traceparent`, `otelhttp` — для REST gateway. Экспорт по OTLP в
**Collector** — прокси, который принимает и перенаправляет сигналы: трейсы в **Tempo/Jaeger**,
метрики в Prometheus. В курсе достаточно Collector + Jaeger all-in-one.

```go
// cmd/catalog/main.go — OTel setup (фрагмент; импорты: otlptracegrpc, sdktrace, otel)
ctx := context.Background()
exp, err := otlptracegrpc.New(ctx, otlptracegrpc.WithEndpoint("collector:4317"), otlptracegrpc.WithInsecure())
if err != nil { log.Fatal(err) }

tp := sdktrace.NewTracerProvider(
    sdktrace.WithBatcher(exp),
    sdktrace.WithSampler(sdktrace.TraceIDRatioBased(1.0)), // 100% локально; в проде меньше
)
otel.SetTracerProvider(tp)

srv := grpc.NewServer(grpc.StatsHandler(otelgrpc.NewServerHandler())) // span + propagation
```

Логи коррелируются по `trace_id` (из span) и `request_id` (из metadata) — кладите оба в каждую запись.

**Failure modes.**

- Нет propagation — трейс обрывается на gateway.
- 100% sampling в проде — дорого; 1% — редкие ошибки не видны. Решение — tail sampling на Collector'е.
- Нет метрик по кодам — деградация видна только по жалобам.

**Проверь себя.** Из чего состоит `traceparent` и кто его ставит? Head или tail sampling? Как связать
лог и трейс?

**Источники:** [OpenTelemetry Go](https://pkg.go.dev/go.opentelemetry.io/otel),
[W3C Trace Context](https://www.w3.org/TR/trace-context/),
[OTel Semantic Conventions](https://opentelemetry.io/docs/concepts/semantic-conventions/).

### 3.6. Kubernetes: минимум для продакшена

**Зачем это знать.** Контейнер из `docker run` и контейнер, который переживает eviction, HPA и
rolling update, — разные вещи. Минимум ниже закрывает вытеснение, рестарт-петли и неравномерную
нагрузку. Раздел питает M4: манифесты `deploy/k8s/`.

**Mental model.** Kubernetes сводит систему к желаемому состоянию. Probes отвечают на разные
вопросы: **readiness** — «можно ли слать трафик», **liveness** — «жив ли процесс», **startup** —
«запустился ли». **QoS** (Guaranteed/Burstable/BestEffort) из requests/limits решает, кого вытеснят
первым.

Объекты: **Deployment** (replicas, стратегия), **Service**/Ingress (доступ), **HPA** — масштабирует
реплики по метрикам (нужен **metrics-server**, собирающий метрики подов), **PDB** — сколько подов
можно выбить при обслуживании узла, **NetworkPolicy** — L3/L4-изоляция, **EndpointSlice** —
масштабируемая замена Endpoints (список IP за Service).

**Worked example.** Манифесты каталога:

```yaml
# deploy/k8s/catalog.yaml — Deployment + headless Service
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
spec:
  replicas: 3
  selector:
    matchLabels: { app: catalog }
  template:
    metadata:
      labels: { app: catalog }
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 65532            # distroless:nonroot
        seccompProfile: { type: RuntimeDefault }
      containers:
        - name: catalog
          image: ghcr.io/you/mesh/catalog:v0.1.0
          ports:
            - { containerPort: 50051, name: grpc }
          resources:
            requests: { cpu: 100m, memory: 128Mi }  # без requests HPA не работает
            limits:   { cpu: 500m, memory: 256Mi }
          readinessProbe:
            grpc: { port: 50051, service: grpc.health.v1.Health }  # SERVING при готовых зависимостях
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            grpc: { port: 50051, service: grpc.health.v1.Health }  # не зависит от БД
            periodSeconds: 10
            failureThreshold: 3
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities: { drop: [ALL] }
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-headless
spec:
  clusterIP: None                  # headless: DNS отдаёт IP подов (§3.3)
  selector: { app: catalog }
  ports:
    - { port: 50051, targetPort: grpc }
```

```yaml
# deploy/k8s/catalog-scalability.yaml — HPA + PDB
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: catalog
spec:
  scaleTargetRef: { apiVersion: apps/v1, kind: Deployment, name: catalog }
  minReplicas: 3
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target: { type: Utilization, averageUtilization: 70 }
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: catalog
spec:
  minAvailable: 2                 # при 3 репликах допускаем выбытие одной
  selector:
    matchLabels: { app: catalog }
```

```yaml
# deploy/k8s/catalog-netpol.yaml — изоляция
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: catalog-deny
spec:
  podSelector: { matchLabels: { app: catalog } }
  policyTypes: [Ingress, Egress]   # без rules → deny by default
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: catalog-allow
spec:
  podSelector: { matchLabels: { app: catalog } }
  ingress:
    - from: [{ podSelector: { matchLabels: { app: orders } } }]
      ports: [{ protocol: TCP, port: 50051 }]
  egress:
    - to: [{ podSelector: { matchLabels: { app: postgres } } }]
      ports: [{ protocol: TCP, port: 5432 }]
```

```yaml
# deploy/k8s/ingress.yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: gateway
  annotations:
    nginx.ingress.kubernetes.io/proxy-read-timeout: "60"
spec:
  ingressClassName: nginx
  rules:
    - host: mesh.local
      http:
        paths:
          - path: /api
            pathType: Prefix
            backend:
              service: { name: gateway, port: { number: 8080 } }
```

**Failure modes.**

- `livenessProbe` проверяет БД — рестарт-петля.
- Нет requests/limits — QoS `BestEffort`, eviction; HPA по CPU не работает.
- HPA без metrics-server — метрики пусты.
- Нет PDB — дренаж узла выбивает все реплики.
- Без NetworkPolicy — любой под достучится до БД.

**Проверь себя.** Чем readiness отличается от liveness? Почему HPA нужен metrics-server? Что делает
NetworkPolicy без rules?

**Источники:** [Kubernetes Docs](https://kubernetes.io/docs/),
[Pod QoS](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/),
[PDB](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/).

### 3.7. Helm и локальный кластер

**Зачем это знать.** Helm упаковывает манифесты в версионируемый чарт; локальный `kind` даёт
проверить деплой без облака. Раздел питает M4: чарт `charts/mesh` и Makefile-цели `kind-up`/`deploy`.

**Mental model.** Chart — шаблоны + values; `helm template` рендерит, `helm upgrade --install`
применяет. CRD обновляются отдельно: `helm upgrade` не всегда обновляет CRD.

Скелет чарта:

```text
charts/mesh/
├── Chart.yaml            # name, version, appVersion
├── values.yaml           # дефолты: replicas, образы, лимиты
├── values-local.yaml     # переопределения для kind (секреты не в git)
├── values.schema.json    # схема валидации values
└── templates/
    ├── deployment.yaml
    ├── service.yaml
    ├── ingress.yaml
    ├── hpa.yaml
    ├── pdb.yaml
    └── _helpers.tpl      # общие шаблоны (имена, метки)
```

`values.schema.json` ловит опечатку в ключе (`replcias` вместо `replicas`) на `helm install`, а не
в проде:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["image", "replicas"],
  "properties": {
    "replicas": { "type": "integer", "minimum": 1 },
    "image": { "type": "string", "pattern": "^[^:]+:[^:]+$" }
  }
}
```

Хуки — Jobs на фазах `pre-install`/`post-upgrade`, для миграций перед деплоем. CRD в Mesh не нужны:
это расширения API, они в главе 06 (оператор).

```bash
helm lint charts/mesh
helm template mesh charts/mesh -f values-local.yaml
helm upgrade --install mesh charts/mesh -n mesh --create-namespace
```

**kind** — Kubernetes в Docker-контейнере. Последовательность:

```bash
kind create cluster --name mesh
kubectl apply -f https://raw.githubusercontent.com/kubernetes/ingress-nginx/main/deploy/static/provider/kind/deploy.yaml
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
docker build -t mesh/catalog:v0.1.0 ./cmd/catalog
kind load docker-image mesh/catalog:v0.1.0 --name mesh   # kind не видит образы на хосте
kubectl apply -k deploy/k8s
kubectl get pods -n mesh               # Running, readiness пройдена
```

`kind load docker-image` обязателен: кластер в контейнере не видит образы на хосте.

**Failure modes.**

- Секреты в `values.yaml`.
- Нет `helm lint`/`template` в CI — шаблон ломается в проде.
- `latest` тег — невоспроизводимый деплой.
- Забыли `kind load docker-image` — поды висят в `ImagePullBackOff`.

**Проверь себя.** Чем `helm template` отличается от `upgrade`? Что даёт `kind load docker-image`?

**Источники:** [Helm Docs](https://helm.sh/docs/),
[kind](https://kind.sigs.k8s.io/),
[values.schema.json](https://helm.sh/docs/topics/charts/#schema-files).

### 3.8. Архитектура, trade-offs, ошибки

**Зачем это знать.** Внешние клиенты хотят REST, внутренние сервисы — gRPC. **grpc-gateway** строит
мост между ними, но добавляет слой, который надо настраивать. Раздел питает M3: аннотации, error
mapping, CORS, OpenAPI.

**Mental model.** REST gateway → gRPC-сервисы. Gateway — сгенерированный из proto HTTP-сервер:
принимает REST-запрос, транслирует в gRPC-вызов, отдаёт JSON. Общая БД — упрощение курса.

```text
client → Ingress → gateway (REST) → auth / catalog / orders (gRPC)
                                      │        │         │
                                      └────────┴─────────┘
                                           PostgreSQL
```

**Механика grpc-gateway.** Аннотации `google.api.http` задают соответствие REST-пути RPC-методу:

```proto
import "google/api/annotations.proto";

service CatalogService {
  rpc GetProduct(GetProductRequest) returns (Product) {
    option (google.api.http) = { get: "/v1/products/{id}" };
  }
}
```

Плагин grpc-gateway генерирует `RegisterCatalogServiceHandlerFromEndpoint` — HTTP-хендлер; плагин
`openapiv2` генерирует OpenAPI из тех же аннотаций, чтобы документация не расходилась с кодом.

**Error mapping.** `InvalidArgument` → `400`, `Unauthenticated` → `401`, `PermissionDenied` → `403`,
`NotFound` → `404`, `AlreadyExists` → `409`, `ResourceExhausted` → `429`, `Unavailable` → `503`,
`DeadlineExceeded` → `504`, остальные → `500`. Gateway делает это по умолчанию. CORS — middleware;
большие тела — лимит чтения.

**Общая БД — упрощение.** Изменение схемы `orders` ломает `catalog`, если они делят таблицы —
возвращается связность монолита. Альтернатива — «схема на сервис»: у каждого своя схема/БД, общение
только через API. В курсе одна БД ради скорости; границы сервисов держите по коду.

**Trade-offs.**

| Решение | Плюсы | Минусы | Когда |
|---|---|---|---|
| REST gateway + gRPC | внешний REST, внутренний контракт | два слоя | публичный API |
| Чистый gRPC | скорость, типы, streaming | неудобен curl | внутренние сервисы |
| Общая БД | просто | связанность схем | курс/прототип |
| Схема на сервис | изоляция | миграции N хранилищ | прод |

**Проверь себя.** Где граница REST/gRPC? Что делает `google.api.http`? Почему общая БД — упрощение?

**Источники:** [grpc-gateway](https://grpc-ecosystem.github.io/grpc-gateway/),
[gRPC Docs](https://grpc.io/docs/), [Kubernetes Docs](https://kubernetes.io/docs/).

### 3.9. gRPC под нагрузкой: лимиты, балансировка, ошибки

**Зачем это знать.** Корректный gRPC-сервис ломается под нагрузкой не из-за логики, а из-за ресурсов
соединения и памяти. Это углубление §3.3 и §3.6: там — «что», здесь — «какие параметры и что ломается».

**Mental model.** gRPC-соединение — долгий HTTP/2-поток, держащий память (буферы потоков) и
дескрипторы. Без лимитов один клиент съедает память; без keepalive соединение к упавшему поду висит
до таймаута ОС.

**Лимиты и keepalive** на сервере:

```go
srv := grpc.NewServer(
    grpc.MaxRecvMsgSize(4<<20),      // 4 MiB на сообщение
    grpc.MaxSendMsgSize(4<<20),
    grpc.MaxConcurrentStreams(100),  // потоков на соединение
    grpc.KeepaliveParams(keepalive.ServerParameters{
        MaxConnectionIdle: 5 * time.Minute,
        Time:              2 * time.Minute,
        Timeout:           20 * time.Second,
    }),
)
```

На клиенте `keepalive.ClientParameters{Time, Timeout, PermitWithoutStream}`:
`PermitWithoutStream: true` шлёт ping без активного RPC — клиент замечает «мёртвый» под раньше.
`MaxConcurrentStreams` при превышении даёт `ResourceExhausted`; `MaxRecvMsgSize` — тоже, но вместо OOM.

**Resolver и balancer.** `dns:///` перечитывает DNS не чаще, чем раз в 30 секунд (дефолт grpc-go),
поэтому новый под появляется с задержкой до полуминуты. `pick_first` держит первый адрес,
`round_robin` распределяет RPC:

```json
{
  "loadBalancingConfig": [{ "round_robin": {} }],
  "healthCheckConfig": { "serviceName": "grpc.health.v1.Health" }
}
```

**Outlier detection** (выкидывание «плохого» пода) в grpc-go — через xDS/mesh; без mesh его заменяет
keepalive + retry (§3.4). **Flow control** HTTP/2 ограничивает байты в полёте окном
(`WINDOW_UPDATE`): медленный читатель тормозит писателя, а не копит память.

**EndpointSlice vs Endpoints.** Endpoints — один большой объект, EndpointSlice — набор slice'ов
примерно по 100 адресов; при большом Service EndpointSlice дешевле обновлять и он не раздувает
etcd/watch. Kubernetes 1.37 предпочитает EndpointSlice; gRPC через headless Service читает эти адреса.

**Failure modes.**

- Нет keepalive — «мёртвое» соединение живёт до таймаута ОС.
- Нет `MaxRecvMsgSize` — клиент шлёт 100 MiB, сервер до OOMKilled.
- `MaxConcurrentStreams` слишком мал — `ResourceExhausted` без реальной перегрузки.

**Trade-offs.**

| Решение | Плюсы | Минусы | Когда |
|---|---|---|---|
| `pick_first` | просто, одно соединение | нет распределения | один под / sticky |
| `round_robin` | распределяет RPC | нужен headless + health | много подов |
| keepalive агрессивный | быстрее ловит «мёртвый» под | лишний трафик ping | WAN, за NAT |

**Проверь себя.** Чем `pick_first` отличается от `round_robin`? Почему resolver перечитывает DNS с
задержкой? Что защищает от гигантского сообщения?

**Источники:** [gRPC Go keepalive](https://pkg.go.dev/google.golang.org/grpc/keepalive),
[gRPC Name Resolution](https://grpc.io/docs/guides/custom-name-resolution/),
[EndpointSlice](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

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

## 8. Что дальше

- **Вы уже умеете:** проектировать backward-compatible protobuf-контракт, поднимать три gRPC-сервиса
  с дедлайнами и metadata в Kubernetes через Helm, отдавать REST наружу через grpc-gateway и видеть
  сквозной трейс в Jaeger.
- **Глава 04 добавляет:** строгие инварианты данных (double-entry, `sum(entries) = 0`), уровни
  изоляции и `40001`, идемпотентность денежной операции, сверку с внешним провайдером. Это перенос
  акцента с «как общаются сервисы» на «как не потерять деньги».
- **Возьмите с собой:** структуру `proto/` + `buf`, паттерн «interceptor + error mapping», Helm-чарт
  и Makefile-цели `kind-up`/`deploy`, OTel-перехватчики.
- **Не переносите:** gRPC и Kubernetes — в главе 04 их нет, там один HTTP-сервис и PostgreSQL.
  Если вы пропустили главу 02, для M4 главы 04 нужны outbox/Kafka — вернитесь к ней перед этим milestone.
- **Почему это логично:** Mesh показал несколько сервисов и их деплой; Ledger возвращается к одному
  сервису, чтобы выжать максимум из транзакций и изоляции, а не из сети.
- **Проверьте перед стартом:** `make kind-up && make deploy` в Mesh, зелёный `buf breaking`,
  `kubectl get pods` без CrashLoop, трейс в Jaeger от gateway до `orders`.
