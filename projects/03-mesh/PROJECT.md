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

**Зачем это знать.** В Mesh три сервиса (`auth`, `catalog`, `orders`) общаются по gRPC, и контракт
живёт дольше кода: клиенты обновляются независимо, старая версия сервиса должна работать с новой
версией клиента. Ошибка в номере поля ломает совместимость тихо — компилятор не заметит, а прод
упадёт. Раздел питает M0: контракты `proto/` и проверка `buf breaking`.

**Mental model.** **Protobuf** — это IDL и бинарный формат одновременно. Номер поля — адрес
значения в **wire format** (бинарной кодировке), а не порядковый номер: на проводе значение
записано как тройка «номер поля, тип, данные». Имя поля существует только в исходнике, поэтому
переименование безопасно, а перенумерация — нет.

**Механика.** Wire format кодирует каждое поле тегом из номера поля и wire-типа; целые числа —
varint'ом, строки — длиной и байтами. Отрицательные `int32`/`int64` в varint занимают 10 байт,
поэтому для часто отрицательных чисел берут `sint32`/`sint64`: там применяется **zigzag** —
знаковое число сворачивается в беззнаковое (`0 → 0, -1 → 1, 1 → 2`), и varint остаётся коротким.
Цена zigzag — wire-несовместимость с `int32`/`int64`: менять одно на другое нельзя без смены номера.

Правила, которые делают контракт безопасным для эволюции:

- **Номера полей не переиспользуются.** Удаляя поле, помечайте диапазон и имя:
  `reserved 7, 15 to 18; reserved "old_name";` — компилятор запретит занять их снова.
- **Новые поля добавляются, старые не меняют смысл.** Старый клиент не увидит новое поле;
  сервер обязан отдавать ему дефолт (нулевое значение).
- **`optional` включает presence.** Без него proto3 не отличает «не задано» от нуля
  (`0`, `""`, `false`). `optional` добавляет бит присутствия — критично для `PATCH`-семантики.
- **`oneof`** — для взаимоисключающих вариантов (в C++ это `std::variant`), **`map<K,V>`** — словарь;
  оба ограничены правилами wire-совместимости.
- **Первый элемент enum обязан быть нулевым.** proto3 считает `0` дефолтом, поэтому
  `enum Status { STATUS_UNSPECIFIED = 0; STATUS_ACTIVE = 1; }` — добавление значений безопасно,
  а удаление или перенумерация — нет.
- **Well-known types** (`google.protobuf.Timestamp`, `Duration`, `Empty`, `wrappers.*`) дают
  стандартную форму для времени, интервалов и nullable-примитивов — не изобретайте свои.
- **JSON-маппинг.** У каждого proto есть канонический JSON: имена полей — `camelCase`,
  `int64`/`uint64` сериализуются строкой (иначе JS потеряет точность), `bytes` — base64,
  `Timestamp` — RFC 3339, `Duration` — `"1.5s"`. grpc-gateway (§3.8) отдаёт этот JSON наружу.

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
  optional string description = 5;  // presence: «не задано» vs «пусто»
  google.protobuf.Timestamp created_at = 6;

  reserved 7, 15 to 18;             // бывшие deleted_at и legacy-поля
  reserved "old_price";
}

service CatalogService {
  rpc GetProduct(GetProductRequest) returns (Product);
  rpc WatchProducts(WatchProductsRequest) returns (stream Product);
}
```

`buf.yaml` объявляет модуль и lint-правила, `buf.gen.yaml` — плагины генерации:

```yaml
# buf.yaml — лежит в корне, описывает модуль proto/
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

Три команды в CI: `buf lint` (стиль и корректность), `buf breaking --against '.git#branch=main'`
(совместимость с main), `buf generate` (перегенерировать Go-код). `buf breaking` ловит удаление
поля, смену типа или номера до прода. В GitHub Actions нужен `fetch-depth: 0`, иначе `buf` не
с чем сравнивать.

**Failure modes.**

- Переиспользован номер поля — старый клиент читает мусор: поле интерпретируется по новому типу,
  ошибка проявляется как «странные данные» без паники.
- Удалено поле без `reserved` — компилятор не мешает занять номер снова, старый трафик читает не то.
- `sint32` заменён на `int32` — wire-несовместимость: те же байты, другой смысл.
- Первое значение enum не `0` — дефолтом станет произвольное значение, и «не задано» совпадёт
  с реальным состоянием.

**Trade-offs.**

| Решение | Плюсы | Минусы | Когда |
|---|---|---|---|
| Protobuf vs JSON | меньше размер, схема, типы | бинарный, нужна генерация | внутренний RPC |
| `sint32` vs `int32` | компактно для отрицательных | wire-несовместим с `int32` | счётчики, дельты |
| `optional` vs дефолт | presence, отличает «не задано» | чуть больше байт | `PATCH`, nullable |
| well-known types vs свои | стандарт, JSON-маппинг | зависимость от `google/protobuf` | время, duration |

**Проверь себя.** Почему номер поля важнее имени? Что делает `reserved`? Чем `sint32` отличается
от `int32`? Почему первый элемент enum должен быть нулевым? Как `int64` выглядит в JSON?

**Источники:** [Protobuf proto3](https://protobuf.dev/programming-guides/proto3/),
[Wire format](https://protobuf.dev/programming-guides/encoding/),
[Buf Docs](https://buf.build/docs/).

### 3.2. gRPC: unary, streaming, deadlines, interceptors

**Зачем это знать.** gRPC — не «REST по-другому»: это HTTP/2 с мультиплексированием потоков,
дедлайнами и собственными кодами ошибок. Если не поставить дедлайн, запрос висит до таймаута ОС
и копит соединения. Раздел питает M1–M2: сервер `auth` с interceptors и вызовы `orders → catalog`.

**Mental model.** Одно TCP-соединение несёт много потоков (streams) одновременно. Дедлайн — часть
контракта вызова: клиент шлёт его заголовком `grpc-timeout`, сервер превращает его в `context` и
обязан уважать. Ошибка возвращается парой «status code + message», а не HTTP-кодом.

**Механика.** Четыре режима вызова:

- **Unary** — один запрос, один ответ (`GetProduct`).
- **Server streaming** — один запрос, поток ответов (`WatchProducts`): сервер шлёт `Send` в цикле.
- **Client streaming** — поток запросов, один ответ (например, загрузка батча).
- **Bidirectional** — оба потока независимо (чат, live-синхронизация).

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
        return nil, status.Errorf(codes.Internal, "store: %v", err) // детали наружу не отдаём
    }
    return p, nil
}

func (s *CatalogServer) WatchProducts(req *catalogv1.WatchProductsRequest, stream catalogv1.CatalogService_WatchProductsServer) error {
    for p := range s.store.All(req.Context()) { // канал закрывается по ctx
        if err := stream.Send(p); err != nil {
            return status.Errorf(codes.Internal, "send: %v", err)
        }
    }
    return nil
}
```

**Маппинг доменных ошибок** живёт на границе handler'а, не внутри бизнес-логики: sentinel-ошибка
(`ErrNotFound`) → `codes.NotFound`. Для машиночитаемых деталей вместо `status.Error` используйте
`status.WithDetails` — клиент достаёт их через `status.FromError(err).Details()`:

```go
import "google.golang.org/genproto/googleapis/rpc/errdetails"

st, _ := status.New(codes.InvalidArgument, "validation failed").WithDetails(&errdetails.BadRequest{
    FieldViolations: []*errdetails.BadRequest_FieldViolation{
        {Field: "name", Description: "must not be empty"},
    },
})
return st.Err()
```

Детали (`errdetails.BadRequest`, `RetryInfo`, `ErrorInfo`) — protobuf-сообщения, а не stack trace:
стек и внутренние ошибки наружу не отдаются.

**Дедлайн и metadata.** Клиент ставит дедлайн на каждый вызов; gRPC шлёт его как `grpc-timeout`,
а сервер получает `context` с тем же дедлайном — propagation происходит автоматически:

```go
ctx, cancel := context.WithTimeout(ctx, 2*time.Second)
defer cancel()
resp, err := client.GetProduct(ctx, &catalogv1.GetProductRequest{Id: id})
```

**Metadata** — аналог заголовков, пары ключ-значение: `authorization`, `x-request-id`,
`traceparent` (§3.5). Передавайте через `metadata.AppendToOutgoingContext`, читайте через
`metadata.FromIncomingContext`. Не кладите в metadata большие данные и PII.

**Interceptors** — middleware для gRPC, цепочкой через `ChainUnaryInterceptor`; для streaming
нужны отдельные `StreamInterceptor`:

```go
srv := grpc.NewServer(
    grpc.ChainUnaryInterceptor(recoveryInterceptor, requestIDInterceptor, authInterceptor, otelInterceptor),
    grpc.ChainStreamInterceptor(recoveryStream, authStream, otelStream),
)
```

**Health и graceful stop.** Подключите `grpc_health_v1` и обновляйте статус при готовности
зависимостей — так пробы Kubernetes (§3.6) и **grpcurl** (CLI-клиент gRPC, как `curl` для REST)
видят живость сервиса. `GracefulStop()` ждёт активные RPC и только потом рвёт соединения;
оберните ожидание в таймаут, иначе деплой зависнет на зависшем RPC.

**Worked example.** Интеграционный тест без сокета — через **bufconn**: in-memory listener,
который ведёт себя как сетевое соединение, но не занимает порт и не ходит в сеть:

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

`bufconn` даёт скорость unit-теста и полноту протокола: перехватчики, metadata и статусы работают
как в проде, без поднятого сервера и порта.

**Failure modes.**

- Нет дедлайна — зависший вызов копит горутины и соединения, растёт латентность всей системы.
- `context.Background()` в interceptor — отмена и дедлайн не проходят вниз по стеку.
- Нет `StreamInterceptor` — стриминг остаётся без auth/logging/tracing.
- Возврат `err` из handler'а без `status.Error` — клиент получает `codes.Unknown` вместо осмысленного кода.
- `GracefulStop()` без таймаута — rolling update висит на зависшем RPC.

**Trade-offs.**

| Решение | Плюсы | Минусы | Когда |
|---|---|---|---|
| gRPC vs REST | типы, streaming, дедлайны | нужна генерация, неудобен curl | внутренние сервисы |
| bufconn vs реальный порт | быстро, нет конфликтов портов | не тестирует сеть/TLS | unit/интеграционные тесты |
| `WithDetails` vs `status.Error` | машиночитаемая ошибка | больше кода | валидация, retry-подсказки |

**Проверь себя.** Чем unary отличается от server streaming? Как дедлайн доезжает до сервера?
Что делает `status.WithDetails` и зачем `errdetails.BadRequest`? Зачем тестам bufconn?

**Источники:** [gRPC Core Concepts](https://grpc.io/docs/what-is-grpc/core-concepts/),
[grpc-go](https://pkg.go.dev/google.golang.org/grpc),
[bufconn](https://pkg.go.dev/google.golang.org/grpc/test/bufconn).

### 3.3. Service discovery и балансировка

**Зачем это знать.** В Kubernetes `ClusterIP` выглядит как балансировщик, но для gRPC он
закрепляет долгий HTTP/2-поток на одном поде. Без headless Service и client-side LB весь трафик
уходит в один под, а остальные простаивают. Раздел питает M4: headless Service для `catalog`.

**Mental model.** L4-балансировщик (kube-proxy, сеть) видит TCP-соединение, а не RPC. gRPC
мультиплексирует сотни RPC внутри одного соединения, поэтому балансировка должна работать на
уровне адресов подов, а не соединений. Resolver достаёт список IP, balancer выбирает, кому
отдать следующий RPC.

**Механика.**

- **ClusterIP Service** — стабильный виртуальный IP; kube-proxy делает L4-балансировку TCP.
  Первый RPC открывает соединение к одному поду, и все последующие едут по нему же.
- **Headless Service** (`clusterIP: None`) — DNS возвращает IP подов напрямую; клиент получает
  список адресов и балансирует сам.
- **Resolver** (`dns:///`) обновляет список адресов; **balancer** (`round_robin`, `pick_first`)
  выбирает адрес для каждого RPC.
- Варианты настоящей балансировки: headless + client-side LB, service mesh (Envoy/Linkerd)
  или отдельный proxy перед gRPC.

```go
conn, err := grpc.NewClient(
    "dns:///catalog-headless:50051", // headless Service: DNS отдаёт IP подов
    grpc.WithTransportCredentials(insecure.NewCredentials()),
    grpc.WithDefaultServiceConfig(`{"loadBalancingConfig":[{"round_robin":{}}]}`),
)
```

`grpc.NewClient` не соединяется сразу — соединение лениво устанавливается на первом RPC.
`grpc.Dial`/`WithBlock` — легаси. `wait-for-ready` включайте осознанно: с ним первый вызов ждёт,
пока появятся поды; без него он быстро падает, пока сервис стартует. Для старта выгоднее быстрый
fail + retry (§3.4), чем «висеть и ждать».

**Failure modes.**

- gRPC через ClusterIP — весь трафик на одном поде: остальные недогружены, один перегружен.
- `round_robin` с ClusterIP — балансировка «в пустоту»: один адрес, нечего выбирать.
- `wait-for-ready` всегда — запрос висит вместо быстрого fail, горутины копятся.
- Нет headless Service — client-side LB не видит поды, DNS отдаёт один виртуальный IP.

**Проверь себя.** Почему ClusterIP не балансирует gRPC? Когда нужен headless? Чем
`grpc.NewClient` отличается от `Dial`? Что делает `wait-for-ready`?

**Источники:** [Kubernetes Service](https://kubernetes.io/docs/concepts/services-networking/service/),
[gRPC Name Resolution](https://grpc.io/docs/guides/custom-name-resolution/).

### 3.4. Отказоустойчивость вызовов

**Зачем это знать.** Сбой одного сервиса не должен ронять весь заказ. Но retry без бюджета
превращает сбой в шторм: каждый повисший запрос порождает ещё несколько. Раздел питает M5:
retry, circuit breaker, bulkhead и load shedding на клиенте.

**Mental model.** Таймаут — бюджет. Таймаут родителя всегда больше таймаута ребёнка, иначе вы
отмените полезную работу раньше, чем она завершится. Retry — политика, а не цикл: повторяем
только идемпотентные методы и только retryable-коды. Breaker — не retry: он прекращает попытки,
а не повторяет их.

**Механика.** Набор инструментов на границе вызовов:

- **Timeout** на каждый вызов, меньше бюджета родителя.
- **Retry** — только идемпотентные методы и retryable-коды (`Unavailable`, `Aborted`; `ResourceExhausted` — с оговоркой).
- **Circuit breaker** — после серии ошибок быстрый отказ, затем пробный half-open запрос.
- **Bulkhead** — отдельные лимиты (пулы, семафоры) на каждую зависимость: сбой одной не съедает
  ресурсы всех остальных.
- **Load shedding** — при перегрузке быстро отклонять часть запросов (`429`/`ResourceExhausted`),
  а не копить очередь.
- **Hedged requests** — дублировать запрос после p95-латентности, чтобы перехватить хвост; только
  идемпотентные.

**Worked example.** Retry с бюджетом и классификацией по gRPC-коду. Ключевой момент: gRPC-дедлайн
приходит как `status.Error(codes.DeadlineExceeded, ...)`, а не как `context.DeadlineExceeded`,
поэтому `errors.Is(err, context.DeadlineExceeded)` его не поймает — нужен `status.Code(err)`:

```go
// retryIdempotent: повторяет только retryable-коды, с jitter, в рамках бюджета ctx.
func retryIdempotent(ctx context.Context, attempts int, call func(context.Context) error) error {
    if attempts < 1 {
        return errors.New("no attempts")
    }
    var last error
    for i := 0; i < attempts; i++ {
        if d, ok := ctx.Deadline(); ok && time.Until(d) < 50*time.Millisecond {
            break // бюджет почти исчерпан — не начинаем попытку
        }
        if err := call(ctx); err != nil {
            if !isRetryable(err) {
                return err // InvalidArgument, NotFound и т. п. повторять бессмысленно
            }
            last = err
        } else {
            return nil
        }
        select {
        case <-ctx.Done():
            return ctx.Err()
        case <-time.After(backoff(i)): // 100ms, 200ms, ... с jitter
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
        return true // retryable, но только если сервис явно просит подождать; иначе быстро упрётесь снова
    case codes.DeadlineExceeded:
        return false // бюджет потрачен: повтор только усилит каскад
    default:
        return false // InvalidArgument, PermissionDenied, NotFound, FailedPrecondition...
    }
}

// backoff: (i+1)*100ms + случайная добавка до половины интервала (jitter).
func backoff(i int) time.Duration {
    base := time.Duration(i+1) * 100 * time.Millisecond
    return base + time.Duration(rand.Int64N(int64(base/2+1)))
}
```

Проверка «не retry'ит `InvalidArgument`» — тест, где `call` возвращает
`status.Error(codes.InvalidArgument, "bad id")`, а функция должна вернуть её после **одной**
попытки. Аналогично тест на `Unavailable` с `attempts=3` должен вернуть wrapped-ошибку после трёх.

**Failure modes.**

- Retry `DeadlineExceeded` без бюджета — каскадное усиление: каждый зависший запрос множится.
- Breaker и retry путают — ретраи уходят в уже открытый breaker, шторм.
- Нет bulkhead — одна медленная зависимость занимает все горутины, остальные встают в очередь.
- Hedging на неидемпотентном методе — дубликаты эффекта.
- Классификация через `errors.Is(err, context.DeadlineExceeded)` — пропускает gRPC-дедлайн.

**Trade-offs.**

| Решение | Плюсы | Минусы | Когда |
|---|---|---|---|
| Retry сразу | простая доступность | каскад без бюджета | идемпотентные + короткий дедлайн |
| Breaker | защищает от шторма | нужна настройка порогов | зависимость, которая «падает» |
| Bulkhead | изолирует зависимости | резервирует ресурсы впустую | критичный путь с N зависимостями |
| Load shedding | держит p99 при перегрузке | отказ части клиентов | пиковая нагрузка |

**Проверь себя.** Почему таймаут родителя больше? Когда retry безопасен? Чем breaker отличается
от retry? Почему `errors.Is(err, context.DeadlineExceeded)` не ловит gRPC-дедлайн?

**Источники:** [gRPC Retry](https://grpc.io/docs/guides/retry/),
[Google SRE Book](https://sre.google/books/).

### 3.5. Наблюдаемость между сервисами

**Зачем это знать.** Ошибка в Mesh может быть в gateway, `auth`, `catalog` или `orders`. Без
трейсов и корреляции логов вы гадаете, на какой границе запрос задержался или упал. Раздел питает
M5: OTel-перехватчики и экспорт в Collector/Jaeger.

**Mental model.** **Trace** — путь одного запроса через сервисы; **span** — одна операция внутри
пути. **traceparent** — заголовок, который переносит идентификаторы от сервиса к сервису, так что
spans складываются в один trace. Метрики отвечают «сколько», трейсы — «где», логи — «что именно».

**Механика.** **traceparent** — заголовок стандарта W3C Trace Context, формат
`version-trace_id-span_id-flags`. Пример: `00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01`,
где `00` — версия, `4bf92f…4736` — 32 hex-символа trace ID, `00f067…b7` — 16 hex-символов span ID,
`01` — флаги (младший бит — sampled). Ставит его первый сервис в цепочке (SDK при создании root
span); дальше каждый сервис читает trace ID, генерирует свой span ID и передаёт заголовок дальше.
В gRPC он едет как metadata с ключом `traceparent`, в REST — как HTTP-заголовок `traceparent`.

**OpenTelemetry (OTel)** — SDK, который инструментирует сервис и экспортирует сигналы. В Go это
перехватчики: `otelgrpc` создаёт span на каждый RPC и прокидывает `traceparent` через metadata,
`otelhttp` — то же для REST gateway. Экспорт идёт по OTLP в **Collector** — прокси-процесс, который
принимает, фильтрует и перенаправляет сигналы; из него трейсы уходят в **Tempo/Jaeger**, метрики —
в Prometheus. В курсе достаточно Collector + Jaeger all-in-one.

```go
// cmd/catalog/main.go — OTel setup (фрагмент; импорты: otlptracegrpc, sdktrace, otel)
ctx := context.Background()
exp, err := otlptracegrpc.New(ctx,
    otlptracegrpc.WithEndpoint("collector:4317"),
    otlptracegrpc.WithInsecure())
if err != nil { log.Fatal(err) }

tp := sdktrace.NewTracerProvider(
    sdktrace.WithBatcher(exp),
    sdktrace.WithSampler(sdktrace.TraceIDRatioBased(1.0)), // 100% локально; в проде меньше
)
otel.SetTracerProvider(tp)

srv := grpc.NewServer(
    grpc.StatsHandler(otelgrpc.NewServerHandler()), // span на каждый RPC + propagation
)
```

Логи коррелируются по `trace_id` (из span) и `request_id` (из metadata): кладите оба в каждую
запись, чтобы связать строку лога с трейсом и с одним запросом.

**Failure modes.**

- Нет propagation — трейс обрывается на gateway: ниже виден только один span.
- Логи без `trace_id` — нельзя связать медленный span со строкой лога.
- 100% sampling в проде — дорого по CPU/сети и хранилищу; 1% — редкие ошибки не видны.
  Решение — tail sampling на Collector'е: хранить все, экспортировать выборочно.
- Нет метрик по кодам — деградация видна только когда пользователь пожалуется.

**Проверь себя.** Чем span отличается от trace? Из чего состоит `traceparent` и кто его ставит?
Что выбрать: head или tail sampling? Как связать лог и трейс?

**Источники:** [OpenTelemetry Go](https://pkg.go.dev/go.opentelemetry.io/otel),
[W3C Trace Context](https://www.w3.org/TR/trace-context/),
[OTel Semantic Conventions](https://opentelemetry.io/docs/concepts/semantic-conventions/).

### 3.6. Kubernetes: минимум для продакшена

**Зачем это знать.** Контейнер, запущенный через `docker run`, и контейнер, который переживает
eviction, HPA и rolling update в кластере, — разные вещи. Минимум ниже закрывает большую часть
прод-проблем: вытеснение, рестарт-петли, неравномерную нагрузку. Раздел питает M4: манифесты
`deploy/k8s/`.

**Mental model.** Kubernetes сводит систему к желаемому состоянию: вы описываете «хочу 3 пода
каталога», контроллеры делают так, чтобы так и было. Probes отвечают на разные вопросы:
**readiness** — «можно ли слать трафик», **liveness** — «жив ли процесс», **startup** — «запустился
ли» (для долгого прогрева). **QoS** (Guaranteed/Burstable/BestEffort) определяется requests/limits
и решает, кого вытеснят первым при нехватке ресурсов.

**Механика.** Объекты и их роли:

- **Deployment** — replicas, стратегия обновления, метки.
- **Service** — доступ внутри кластера; **Ingress** — внешний HTTP-вход.
- **HPA** (HorizontalPodAutoscaler) — масштабирует реплики по метрикам; для CPU-метрик нужен
  **metrics-server** — компонент, собирающий метрики подов и отдающий их API.
- **PDB** (PodDisruptionBudget) — ограничивает, сколько подов можно выбить одновременно при
  обслуживании узла.
- **NetworkPolicy** — L3/L4-изоляция: какие поды могут ходить друг к другу.
- **EndpointSlice** — масштабируемая замена Endpoints: список IP за Service, поделённый на slice'ы.

**Worked example.** Манифесты каталога с числами:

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
      securityContext:              # уровень пода
        runAsNonRoot: true
        runAsUser: 65532            # distroless:nonroot
        seccompProfile: { type: RuntimeDefault }
      containers:
        - name: catalog
          image: ghcr.io/you/mesh/catalog:v0.1.0
          ports:
            - { containerPort: 50051, name: grpc }
          resources:
            requests: { cpu: 100m, memory: 128Mi }  # без requests HPA по CPU не работает
            limits:   { cpu: 500m, memory: 256Mi }  # limits задают QoS
          readinessProbe:
            grpc:                                  # нативная gRPC-проверка (K8s 1.24+)
              port: 50051
              service: grpc.health.v1.Health       # SERVING, когда готовы зависимости
            initialDelaySeconds: 2
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            grpc:
              port: 50051
              service: grpc.health.v1.Health       # жив ли процесс; не зависит от БД
            periodSeconds: 10
            failureThreshold: 3
          securityContext:            # уровень контейнера
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: [ALL]
---
# headless Service: DNS отдаёт IP подов, client-side LB в §3.3
apiVersion: v1
kind: Service
metadata:
  name: catalog-headless
spec:
  clusterIP: None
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
  policyTypes: [Ingress, Egress]   # нет rules → deny by default
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: catalog-allow
spec:
  podSelector: { matchLabels: { app: catalog } }
  ingress:
    - from:
        - podSelector: { matchLabels: { app: orders } }
      ports:
        - { protocol: TCP, port: 50051 }
  egress:
    - to:
        - podSelector: { matchLabels: { app: postgres } }
      ports:
        - { protocol: TCP, port: 5432 }
```

Ingress для REST gateway:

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

- `livenessProbe` проверяет БД — рестарт-петля: БД моргнула → все поды перезапустились.
- Нет requests/limits — под QoS `BestEffort` вытесняется первым; HPA по CPU не работает без requests.
- HPA без metrics-server — метрики пусты, масштабирование не происходит.
- Секреты в `values.yaml`/git — утечка токенов.
- Нет PDB — дренаж узла выбивает все реплики сразу.
- Без NetworkPolicy — любой под в кластере достучится до БД.

**Проверь себя.** Чем readiness отличается от liveness? Что такое QoS и как его задать? Почему
HPA нужен metrics-server? Что делает NetworkPolicy без rules?

**Источники:** [Kubernetes Docs](https://kubernetes.io/docs/),
[Pod QoS](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/),
[PDB](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/).

### 3.7. Helm и локальный кластер

**Зачем это знать.** Helm упаковывает манифесты в версионируемый чарт; локальный `kind` даёт
проверить деплой без облака. Ошибка в шаблоне видна только при `helm template`/`upgrade`. Раздел
питает M4: чарт `charts/mesh` и Makefile-цели `kind-up`/`deploy`.

**Mental model.** Chart — шаблоны + values; `helm template` рендерит их в YAML без применения,
`helm upgrade --install` применяет. CRD обновляются отдельно: `helm upgrade` не всегда обновляет CRD.

**Механика.** Скелет чарта:

```text
charts/mesh/
├── Chart.yaml            # apiVersion: v2, name, version, appVersion
├── values.yaml           # дефолты: replicas, образы, лимиты
├── values-local.yaml     # переопределения для kind (секреты не в git)
├── values.schema.json    # схема валидации values
└── templates/
    ├── deployment.yaml
    ├── service.yaml
    ├── ingress.yaml
    ├── hpa.yaml
    ├── pdb.yaml
    └── _helpers.tpl      # общие функции-шаблоны (имена, метки)
```

`values.schema.json` валидирует `values.yaml` до применения — ловит опечатку в ключе
(`replcias` вместо `replicas`) на `helm install`, а не в проде:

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

Хуки — Jobs, которые Helm запускает на определённых фазах (`pre-install`, `post-upgrade`), —
подходят для миграций перед деплоем. CRD в Mesh не нужны: это расширения API для кастомных типов,
они появляются в главе 06 (оператор). Здесь обходимся стандартными объектами.

Команды:

```bash
helm lint charts/mesh
helm template mesh charts/mesh -f values-local.yaml
helm upgrade --install mesh charts/mesh -n mesh --create-namespace
```

**Локальный кластер kind** — Kubernetes в Docker-контейнере. Последовательность:

```bash
kind create cluster --name mesh
kubectl apply -f https://raw.githubusercontent.com/kubernetes/ingress-nginx/main/deploy/static/provider/kind/deploy.yaml
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
# собрать образ и загрузить в кластер (kind не видит локальный Docker daemon)
docker build -t mesh/catalog:v0.1.0 ./cmd/catalog
kind load docker-image mesh/catalog:v0.1.0 --name mesh
kubectl apply -k deploy/k8s            # или helm upgrade --install
kubectl get pods -n mesh               # проверка: Running, readiness пройдена
```

`kind load docker-image` — ключевой шаг: кластер в контейнере не видит образы на хосте, поэтому
каждый новый образ нужно загрузить явно. Ingress-nginx и metrics-server в kind ставятся отдельными
манифестами. Не воспроизводите весь прод: цель — понять объекты и петлю деплоя.

**Failure modes.**

- CRD не обновился при `helm upgrade`.
- Секреты в `values.yaml`.
- Нет `helm lint`/`template` в CI — шаблон ломается в проде.
- `latest` тег — невоспроизводимый деплой: сегодня под, завтра другой код.
- Забыли `kind load docker-image` — поды висят в `ImagePullBackOff`, образ не найден.

**Проверь себя.** Чем `helm template` отличается от `upgrade`? Зачем `values.schema.json`? Что
даёт `kind load docker-image`? Когда нужны хуки?

**Источники:** [Helm Docs](https://helm.sh/docs/),
[kind](https://kind.sigs.k8s.io/),
[values.schema.json](https://helm.sh/docs/topics/charts/#schema-files).

### 3.8. Архитектура, trade-offs, ошибки

**Зачем это знать.** Внешние клиенты хотят REST, внутренние сервисы — gRPC. **grpc-gateway**
строит мост между ними, но добавляет слой, который надо настраивать и дебажить. Раздел питает M3:
аннотации, error mapping, CORS, OpenAPI.

**Mental model.** Внешний REST gateway → внутренние gRPC-сервисы. Gateway — сгенерированный из
proto HTTP-сервер: он принимает REST-запрос, транслирует его в gRPC-вызов и отдаёт ответ в JSON.
Общая БД — упрощение курса; в проде у каждого сервиса своя схема или БД.

```text
client → Ingress → gateway (REST) → auth / catalog / orders (gRPC)
                                      │        │         │
                                      └────────┴─────────┘
                                           PostgreSQL
```

**Механика grpc-gateway.** Аннотации `google.api.http` в proto задают соответствие REST-пути
RPC-методу:

```proto
import "google/api/annotations.proto";

service CatalogService {
  rpc GetProduct(GetProductRequest) returns (Product) {
    option (google.api.http) = {
      get: "/v1/products/{id}"
    };
  }
}
```

`buf.gen.yaml` добавляет плагин grpc-gateway, который генерирует
`RegisterCatalogServiceHandlerFromEndpoint` — HTTP-хендлер, транслирующий REST в gRPC. Из тех же
аннотаций плагин `openapiv2` генерирует OpenAPI, чтобы документация не расходилась с кодом.

**Error mapping.** gRPC-код → HTTP-статус по таблице: `InvalidArgument` → `400`,
`Unauthenticated` → `401`, `PermissionDenied` → `403`, `NotFound` → `404`, `AlreadyExists` → `409`,
`ResourceExhausted` → `429`, `Unavailable` → `503`, `DeadlineExceeded` → `504`, остальные → `500`.
Gateway делает это по умолчанию; `404` и `401` из acceptance M3 получаются из кодов сервиса.
Для CORS включите соответствующий middleware; для защиты от больших тел — лимит на чтение тела
и таймауты на каждый вызов.

**Общая БД — упрощение.** В Mesh три сервиса пишут в один PostgreSQL. В проде это возвращает
связность монолита: изменение схемы `orders` ломает `catalog`, если они делят таблицы.
Альтернатива — «схема на сервис»: у каждого сервиса своя схема (или своя БД), общение только через
API. В курсе одна БД, чтобы не тратить время на миграции трёх хранилищ; границы сервисов всё равно
держите по коду.

**Trade-offs.**

| Решение | Плюсы | Минусы | Когда |
|---|---|---|---|
| REST gateway + gRPC | внешний REST, внутренний контракт | два слоя, latency | публичный API |
| Чистый gRPC | скорость, типы, streaming | неудобен curl/браузерам | внутренние сервисы |
| ClusterIP | просто | L4-закрепление HTTP/2 | простые случаи |
| Headless + LB | реальная балансировка | сложнее | gRPC в проде |
| Общая БД | просто | связанность схем | курс/прототип |
| Схема на сервис | изоляция | миграции N хранилищ | прод, разные команды |

**Частые ошибки.**

- Переиспользование номера поля в proto.
- Нет дедлайнов — каскадные зависания.
- `livenessProbe` проверяет БД — рестарт-петля.
- Нет requests/limits — OOM/eviction.
- Секреты в `values.yaml`.
- gRPC через ClusterIP — весь трафик на одном поде.
- `context.Background()` в interceptor.
- Нет `reserved` при удалении поля.

**Проверь себя.** Где граница REST/gRPC? Что делает аннотация `google.api.http`? Почему общая БД —
упрощение? Когда монолит лучше микросервисов?

**Источники:** [grpc-gateway](https://grpc-ecosystem.github.io/grpc-gateway/),
[gRPC Docs](https://grpc.io/docs/), [Kubernetes Docs](https://kubernetes.io/docs/).

### 3.9. gRPC под нагрузкой: лимиты, балансировка, ошибки

**Зачем это знать.** Корректный gRPC-сервис ломается под нагрузкой не из-за логики, а из-за
ресурсов соединения и памяти. Лимиты, keepalive и flow control защищают от OOM и «мёртвых»
соединений; resolver/balancer и EndpointSlice — от неравномерной нагрузки. Это углубление §3.3
и §3.6: там — «что», здесь — «какие параметры и что ломается».

**Mental model.** gRPC-соединение — долгий HTTP/2-поток, который держит память (буферы потоков)
и файловые дескрипторы. Без лимитов один клиент с большим сообщением съедает память сервера;
без keepalive соединение к упавшему поду висит до таймаута ОС.

**Механика: лимиты и keepalive.** На сервере:

```go
srv := grpc.NewServer(
    grpc.MaxRecvMsgSize(4<<20),      // 4 MiB на входящее сообщение
    grpc.MaxSendMsgSize(4<<20),
    grpc.MaxConcurrentStreams(100),  // потоков на одно соединение
    grpc.KeepaliveParams(keepalive.ServerParameters{
        MaxConnectionIdle: 5 * time.Minute,
        Time:              2 * time.Minute, // ping, если клиент молчит
        Timeout:           20 * time.Second, // ждём ack на ping
    }),
)
```

На клиенте keepalive задаётся `keepalive.ClientParameters{Time, Timeout, PermitWithoutStream}`:
`PermitWithoutStream: true` шлёт ping даже без активного RPC — так клиент замечает «мёртвый» под
раньше, чем упрётся в него на следующем вызове.

`MaxConcurrentStreams` ограничивает параллельные потоки на соединение — при превышении клиент
получит `ResourceExhausted` и должен переоткрыть соединение или сбавить темп. `MaxRecvMsgSize`
защищает от одного гигантского сообщения: превышение — `ResourceExhausted`, а не OOM.

**Механика: resolver и balancer.** `dns:///` resolver перечитывает DNS не чаще, чем раз в 30
секунд (значение по умолчанию grpc-go), поэтому новый под появляется в балансировке с задержкой до
полуминуты — для деплоя это нормально, для мгновенного масштабирования нет. `pick_first` берёт
первый адрес и не переключается, пока он жив; `round_robin` распределяет RPC по адресам. Service
config задаёт политику:

```json
{
  "loadBalancingConfig": [{ "round_robin": {} }],
  "healthCheckConfig": { "serviceName": "grpc.health.v1.Health" }
}
```

**Outlier detection** (выкидывание «плохого» пода из ротации) в grpc-go доступен через xDS-балансир
и service mesh; без mesh его заменяет связка keepalive + retry (§3.4) + `round_robin`. Это
«упрощение»: в кластере с Envoy/Linkerd outlier detection делает mesh.

**Flow control.** HTTP/2 ограничивает байты в полёте окном (`WINDOW_UPDATE`): медленный читатель
тормозит быстрого писателя, а не копит данные в памяти. Это защита на уровне протокола;
`MaxRecvMsgSize` — прикладной лимит поверх неё.

**EndpointSlice vs Endpoints.** Оба описывают «какие IP за Service», но Endpoints — один большой
объект, а EndpointSlice — набор slice'ов примерно по 100 адресов. При большом Service обновление
одного Endpoints становится дорогим и раздувает etcd/watch-трафик; EndpointSlice делит его на части
и дешевле обновляется. Kubernetes 1.37 отдаёт предпочтение EndpointSlice; gRPC-клиент через
headless Service читает именно эти адреса.

**Failure modes.**

- Нет keepalive — «мёртвое» соединение живёт до таймаута ОС; вызовы падают `Unavailable` с задержкой.
- Нет `MaxRecvMsgSize` — один клиент шлёт 100 MiB, сервер растёт в памяти до OOMKilled.
- `round_robin` без headless — балансировка по одному адресу, см. §3.3.
- `MaxConcurrentStreams` слишком мал — клиент получает `ResourceExhausted` без реальной перегрузки.
- Нет NetworkPolicy — поды видят все сервисы, утечка одного пода даёт доступ ко всей БД.

**Trade-offs.**

| Решение | Плюсы | Минусы | Когда |
|---|---|---|---|
| `pick_first` | просто, одно соединение | нет распределения нагрузки | один под / sticky |
| `round_robin` | распределяет RPC | нужен headless + health | много подов |
| keepalive агрессивный | быстрее ловит «мёртвый» под | лишний трафик ping | WAN, за NAT |
| большой `MaxConcurrentStreams` | выше пропускная | больше памяти на поток | сервер с крупными потоками |

**Проверь себя.** Зачем `MaxConcurrentStreams`? Чем `pick_first` отличается от `round_robin`?
Почему resolver перечитывает DNS с задержкой? Что защищает от одного гигантского сообщения?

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
