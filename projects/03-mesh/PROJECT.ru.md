# Проект 03 — Mesh: микросервисы на gRPC и Kubernetes

> Часть курса Middle Go. Миссия курса: [MISSION.md](../../MISSION.md).
> Бриф: [урок 0003](../../lessons/0003-project-mesh.html).
> **Уровень:** middle · **Время:** 54 h · **Предварительные требования:** проект 01 (HTTP, SQL, Docker, базовые тесты).
> **Стек:** Go 1.27 · protobuf · gRPC · PostgreSQL 19 · Docker · kind · Helm.

## Скелет приложения

### 1. Обзор и границы

Mesh — это система микросервисов на gRPC с REST-шлюзом, работающая в Kubernetes. Три gRPC-сервиса (`auth`, `catalog`, `orders`) используют одну общую базу PostgreSQL (упрощение курса — границы сервисов обеспечиваются в коде, а не отдельными схемами). REST-шлюз на `grpc-gateway` предоставляет HTTP-эндпоинты. Клиенты аутентифицируются по JWT, выпущенному `auth`; чтение из `catalog` публичное, а заказы требуют валидного токена. Protobuf-контракты версионируются с помощью `buf`, а сервисы общаются по gRPC с дедлайнами, повторами (только для идемпотентных вызовов), circuit breaker и трейсами OpenTelemetry.

Теория поддерживает вехи M0–M6:

- **M0 (контракты):** `proto/`, `buf.yaml`, `buf.gen.yaml`, генерация кода, health-сервис, `buf lint`/`buf breaking` в CI.
- **M1 (сервис auth):** регистрация/вход, bcrypt/argon2id, JWT, gRPC-сервер с перехватчиками, валидация, маппинг ошибок.
- **M2 (catalog + orders):** CRUD товаров, создание заказа, межсервисные gRPC-вызовы с дедлайнами, серверный стриминг `WatchProducts`.
- **M3 (REST-шлюз):** grpc-gateway с `google.api.http`, маппинг ошибок gRPC→HTTP, CORS, OpenAPI из proto.
- **M4 (Kubernetes + Helm):** кластер kind, Deployment/Service, headless-сервис + клиентский LB, пробы, ресурсы, HPA, PDB, Helm-чарт.
- **M5 (наблюдаемость + устойчивость):** перехватчики OTel → Jaeger, метрики Prometheus, retry/circuit breaker/bulkhead, корректная остановка.
- **M6 (тесты + документация):** интеграционный тест gateway→auth→catalog→orders, нагрузочный тест, README, runbook.

Ключевые термины и ментальная модель:

- **Сначала protobuf-контракты:** сервисы договариваются о `.proto`-файле; Go-код генерируется с помощью `buf generate`; ломающие изменения ловятся `buf breaking` в CI.
- **Дедлайны gRPC:** каждый RPC несёт `context.WithTimeout`; дедлайн дочернего вызова должен быть меньше бюджета родительского. `DeadlineExceeded` не повторяется.
- **Проброс метаданных:** `authorization`, `x-request-id`, `traceparent` передаются между сервисами через метаданные gRPC / W3C Trace Context, чтобы один запрос можно было проследить по цепочке `gateway → auth → catalog → orders`.
- **Повторять только идемпотентные вызовы:** `GetProduct` и `WatchProducts` безопасно повторять; `CreateOrder` — нет. Повторяемые коды — `Unavailable` и `Aborted`; `InvalidArgument`, `Unauthenticated`, `DeadlineExceeded` не повторяются никогда.
- **Headless-сервис + клиентский LB:** catalog публикуется через headless Service; клиенты напрямую разрешают IP подов и распределяют вызовы round-robin (без service mesh Envoy/Linkerd в MVP).

### 2. Текстовое объяснение того, как это работает

**Регистрация и вход.** Клиент вызывает `auth.v1.AuthService/Login` (унарный gRPC) с `{email, password}`. Сервис auth хеширует пароль через bcrypt/argon2id, проверяет его, выпускает JWT с `exp`, `iss`, `aud`, `sub` и возвращает `{token}` в `LoginResponse`. Неверный пароль → `codes.Unauthenticated` (шлюз преобразует в HTTP `401`).

**Поток с аутентификацией.** Клиент передаёт JWT в `Authorization: Bearer <token>` (метаданные gRPC `authorization`). Перехватчик JWT каждого сервиса проверяет подпись, allowlist алгоритмов, `exp`, `iss`, `aud` и извлекает `sub`. Метаданные `authorization` и `x-request-id` пробрасываются в нижележащие сервисы через `metadata.AppendToOutgoingContext` / `metadata.FromIncomingContext`.

**Catalog и orders.** `catalog.v1.CatalogService/GetProduct` возвращает товар; `WatchProducts` — серверный стриминговый RPC, присылающий обновления товаров. `orders.v1.OrdersService/CreateOrder` вызывает Auth (проверить токен) и Catalog (проверить существование товара) по gRPC с дедлайнами, затем создаёт заказ. Заказ создаётся только с валидным токеном и при существующем товаре; если Catalog не уложился в таймаут, заказ не создаётся (`DeadlineExceeded` не повторяется).

**Поток данных от начала до конца.** Клиент → REST-шлюз (grpc-gateway) → gRPC-сервис → репозиторий (pgxpool) → PostgreSQL. Межсервисные вызовы: `orders → auth`, `orders → catalog`. Записи выполняются в транзакции в слое сервиса; чтения используют контекст только для чтения. Уровень изоляции по умолчанию — Read Committed.

**Устойчивость.** Клиентские повторы с экспоненциальной задержкой + jitter (только для идемпотентных методов), circuit breaker на каждый upstream (closed → open → half-open), bulkhead/load shedding (отклонение с `ResourceExhausted`/`429` при перегрузке) и дедлайны на каждый вызов меньше бюджета родителя.

**Наблюдаемость.** Перехватчики OTel создают спан на каждый RPC; `traceparent` (W3C Trace Context) устанавливается шлюзом и пробрасывается через метаданные gRPC. Спаны экспортируются по OTLP в Collector → Jaeger. Логи коррелируются по `trace_id` и `request_id`. Метрики Prometheus считают RPC, длительность и ошибки по сервисам.

**Health и readiness.** Каждый сервис поднимает `grpc.health.v1.Health`; `Check` → `SERVING`, когда сервис и БД готовы, и `NOT_SERVING` в противном случае. Пробы readiness/liveness в Kubernetes используют gRPC health probe. REST-шлюз `/healthz` → `200`.

**Корректная остановка.** По `SIGTERM`/`SIGINT`: `grpc.Server.GracefulStop()` обёрнут в таймаут 10 с; ожидание активных RPC; закрытие пулов; выход с кодом 0. `GracefulStop()` без таймаута — режим отказа (зависает на застрявших RPC).

### 3. Руководство по реализации

Реализуйте в таком порядке:

1. **Контракты M0.** `proto/auth/v1/auth.proto`, `proto/catalog/v1/catalog.proto`, `proto/orders/v1/orders.proto`; `buf.yaml`, `buf.gen.yaml`; `buf generate` в `gen/`; health-сервис в каждом proto; `buf lint` + `buf breaking` в CI (`fetch-depth: 0`).
2. **Сервис auth M1.** Register/Login с bcrypt/argon2id и JWT. gRPC-сервер с перехватчиками: recovery, request ID, логирование. Валидация и маппинг ошибок в коды gRPC. Интеграционные тесты с `bufconn`.
3. **Catalog + orders M2.** CRUD товаров, создание заказа. Orders вызывает Catalog и Auth по gRPC с дедлайнами. Проброс метаданных (`authorization`, `x-request-id`). Серверный стриминг `WatchProducts`.
4. **REST-шлюз M3.** grpc-gateway с аннотациями `google.api.http` (`GET /v1/products/{id}`, `POST /v1/orders`, `POST /v1/auth/login`). Единый формат ошибок, маппинг кодов gRPC→HTTP. CORS, лимит тела запроса, таймауты. OpenAPI, сгенерированный из proto.
5. **Kubernetes + Helm M4.** Кластер kind, ingress-nginx, metrics-server. Deployment/Service/ConfigMap/Secret для трёх сервисов. Headless Service для catalog + `round_robin`. Пробы, ресурсы (requests/limits), HPA, PDB. Helm-чарт с `values-local.yaml` и `values.schema.json`.
6. **Наблюдаемость + устойчивость M5.** Перехватчики OTel с экспортом в Collector → Jaeger. Метрики RPC в Prometheus. Клиентский retry с backoff, circuit breaker, bulkhead/load shedding на шлюзе. Health/readiness, корректная остановка.
7. **Тесты + документация M6.** Интеграционный тест «gateway → auth → catalog → orders». Нагрузочный тест 100 RPS, измерение p99. README: архитектура, деплой, примеры grpcurl. Runbook: CrashLoop пода, 503, OOM.

**Минимальный рабочий пример (gRPC-сервер с перехватчиками):**

```go
func run() error {
	lis, err := net.Listen("tcp", ":50051")
	if err != nil {
		return err
	}
	srv := grpc.NewServer(
		grpc.ChainUnaryInterceptor(recovery, requestID, logging, otel),
		grpc.ChainStreamInterceptor(recovery, requestID, logging, otel),
	)
	auth.RegisterAuthServiceServer(srv, &authServer{})
	health.RegisterHealthServer(srv, &healthServer{})
	go func() {
		_ = srv.Serve(lis)
	}()
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	<-ctx.Done()
	stopCh := make(chan struct{})
	go func() { srv.GracefulStop(); close(stopCh) }()
	select {
	case <-stopCh:
	case <-time.After(10 * time.Second):
		srv.Stop()
	}
	return nil
}
```

*Что делает:* поднимает gRPC-сервер с перехватчиками и корректно останавливается по сигналам.
*Где находится:* `cmd/auth/main.go`.
*Как проверить после реализации:* `grpcurl -plaintext localhost:50051 auth.v1.AuthService/Health` → `SERVING`.

### 4. Правила, контракты и требования к корректности

| Правило / контракт | Что означает | Зачем существует | Кто обеспечивает | Нарушение → | Проверка |
|---|---|---|---|---|---|
| Protobuf-контракты | `.proto`-файлы — источник истины; код генерируется через `buf generate` | Совместимость сервисов | `buf` + CI | Ломающее изменение → CI падает | `buf breaking` отклоняет удаление поля |
| Дедлайны | Каждый RPC несёт `context.WithTimeout`; дочерний < родительского | Ограничить медленные вызовы | Вызывающая сторона + перехватчик | Зависший RPC | Возвращается `DeadlineExceeded`, повтор не выполняется |
| Проброс метаданных | `authorization`, `x-request-id`, `traceparent` передаются между сервисами | Трейсинг + аутентификация от начала до конца | Перехватчики | Потеря контекста → 401 / нет трейса | Спаны трейса по 3 сервисам в Jaeger |
| Повтор только идемпотентных | Повторять `GetProduct`/`WatchProducts`; коды `Unavailable`/`Aborted`; никогда `DeadlineExceeded`/`InvalidArgument` | Избежать неидемпотентных побочных эффектов | Клиентский перехватчик | Повтор `CreateOrder` → дубликат заказа | Тест повторов: идемпотентный OK, неидемпотентный — нет |
| Circuit breaker | closed → open → half-open; на каждый upstream | Предотвратить каскадный отказ | Клиент | Отказ upstream → зависание | Открытый breaker → быстрый `503`, без зависания |
| Bulkhead / load shed | Отдельные лимиты на каждую зависимость; отклонение при перегрузке | Защитить сервис | Шлюз | Перегрузка зависимости → каскад | `ResourceExhausted`/`429` под нагрузкой |
| Маппинг ошибок | Код gRPC → HTTP: `InvalidArgument`→400, `Unauthenticated`→401, `PermissionDenied`→403, `NotFound`→404, `AlreadyExists`→409, `ResourceExhausted`→429, `Unavailable`→503, `DeadlineExceeded`→504 | Единый REST-контракт | Шлюз | Неверный статус → тест падает | Проверка статусов через `grpcurl`/curl |
| gRPC health | `Check` → `SERVING`/`NOT_SERVING`; пробы K8s используют его | Liveness/readiness | Каждый сервис | Неготовый под получает трафик | Проба падает → под перезапускается |
| Общая граница БД | Один PostgreSQL; границы сервисов в коде, не в схемах | Упрощение курса | Код | Межсервисные записи → баг связности | Каждый сервис владеет своими записями |
| Деньги | `price_cents` int64 в минимальных единицах, не float | Избежать округления float | Сервис | Цена `float64` → ошибки округления | Цена хранится как int64 в центах |

### 5. Подводные камни, крайние случаи и режимы отказа

- **Ломающие изменения proto.** Удаление поля или смена типа ломает клиентов. *Предотвращение:* `buf breaking` в CI; никогда не переиспользуйте номера полей; используйте `reserved`. *Тест:* CI падает при удалении поля.
- **Повтор неидемпотентных вызовов.** Повтор `CreateOrder` создаёт дубликаты заказов. *Предотвращение:* повторять только идемпотентные методы; никогда не повторять `DeadlineExceeded`. *Тест:* повтор неидемпотентного → проверить отсутствие дубликата.
- **Дедлайн больше родительского.** Дочерний RPC переживает родительский контекст, впустую расходуя работу. *Предотвращение:* дедлайн дочернего < бюджета родителя. *Тест:* родитель отменяется → дочерний останавливается.
- **Метаданные не проброшены.** `authorization` теряется между сервисами → `401` ниже по цепочке или запрос без трейса. *Предотвращение:* `metadata.AppendToOutgoingContext` для каждого исходящего вызова. *Тест:* трейс `traceparent` по 3 сервисам.
- **Отмена серверного стриминга.** Клиент отключается посреди `WatchProducts`; сервер продолжает стримить. *Предотвращение:* проверять `ctx.Done()` в цикле стрима. *Тест:* отмена клиента → серверный стрим завершается.
- **gRPC health NOT_SERVING.** K8s убирает под из эндпоинтов; при неверной настройке здоровые поды не получают трафик. *Предотвращение:* корректно настроенные пробы; `SERVING` только когда БД готова. *Тест:* `grpcurl` → `SERVING`; БД недоступна → `NOT_SERVING`.
- **GracefulStop зависает.** `GracefulStop()` в ожидании застрявших RPC никогда не возвращается. *Предотвращение:* обернуть в таймаут 10 с; запасной вариант `srv.Stop()`. *Тест:* `SIGTERM` во время активного RPC → выход до истечения дедлайна.
- **Дисбаланс headless LB.** round_robin по IP подов может перекашиваться, если сессии липкие. *Предотвращение:* сравнить распределение с ClusterIP; помнить, что это best-effort. *Тест:* отправить N запросов → примерно равномерное распределение.
- **Деньги во float.** Хранение цены как `float64` вызывает ошибки округления. *Предотвращение:* `price_cents` int64. *Тест:* проверить отсутствие `float64` на путях работы с деньгами.
- **Нет отдельной БД на сервис.** Общая БД означает, что изменение схемы в одном сервисе затрагивает другие. *Предотвращение:* границы на уровне кода; задокументированное упрощение. *Тест:* каждый сервис запрашивает только свои таблицы.

### 6. Сопоставление проверок и критериев приёмки

| Веха | Раздел теории, который её поддерживает | Конкретные проверки |
|---|---|---|
| M0 Контракты | §1 Обзор, §3 Реализация (M0), §4 Protobuf-контракты | `buf generate` воспроизводим; CI падает при удалении поля; health-сервис в каждом proto |
| M1 Сервис auth | §2 Регистрация/вход, §4 Повторы/маппинг ошибок | `grpcurl` логинит пользователя; неверный пароль → `Unauthenticated`; интеграционные тесты `bufconn` проходят |
| M2 Catalog + Orders | §2 Catalog/orders, §4 Дедлайны/метаданные | Заказ только с валидным токеном + существующим товаром; таймаут Catalog → заказа нет; метаданные проброшены |
| M3 REST-шлюз | §2 Поток данных, §4 Маппинг ошибок | `curl` создаёт заказ; `404`/`401` соответствуют кодам gRPC; OpenAPI из proto |
| M4 Kubernetes + Helm | §2 Headless/LB/health, §4 gRPC health | Поды проходят readiness; убийство пода не роняет сервис; HPA масштабируется под нагрузкой; `helm lint` проходит |
| M5 Наблюдаемость + устойчивость | §2 Устойчивость/наблюдаемость, §4 Circuit breaker/retry | Трейс Jaeger по 3 сервисам; отказ Catalog → шлюз отдаёт `503`, а не зависает; метрики Prometheus по сервисам |
| M6 Тесты + документация | §6 Проверки, §8 Дополнительный материал | Интеграционный тест проходит; нагрузочный тест 100 RPS p99; новый разработчик деплоит за 15 мин |

### 7. Покрытие тестами и требования к переписыванию тестов

**Стратегия тестирования.** У каждого компонента скелета и каждой вехи есть соответствующие тесты. Тесты — часть приёмки.

**Что тестировать и зачем:**

- **Юнит-тесты:** валидация, маппинг ошибок в коды gRPC, проброс метаданных, обработка дедлайнов. *Зачем:* быстро, детерминированно.
- **Тесты `bufconn`:** gRPC-сервер в процессе для каждого сервиса без сети. *Зачем:* проверяет gRPC-контракт без реального кластера.
- **Тесты обработчиков/шлюза:** `httptest` для grpc-gateway; коды статусов, маппинг gRPC→HTTP, OpenAPI. *Зачем:* доказывает HTTP-контракт.
- **Интеграционные тесты:** `bufconn` + реальный PostgreSQL; полный поток gateway→auth→catalog→orders. *Зачем:* ловят межсервисные проблемы.
- **End-to-end тесты:** кластер kind + smoke-тесты `grpcurl`/`curl`. *Зачем:* проверяет деплой.
- **Негативные тесты:** неверный пароль (`401`), невалидный токен (`401`), несуществующий товар (`404`), админская запись без роли (`403`), таймаут Catalog (заказа нет).
- **Сценарии отказов:** Catalog недоступен (circuit breaker → `503`), БД недоступна, корректная остановка под нагрузкой, застрявший RPC.
- **Тесты конкурентности:** параллельные RPC, `-race`, retry при конкуренции.
- **Проверки наблюдаемости:** спаны трейса Jaeger по сервисам; `trace_id`/`request_id` в логах; метрики Prometheus экспортируются.

**Рабочие примеры тестов:**

```go
// CreateOrder requires valid token + existing product
func TestCreateOrderRequiresTokenAndProduct(t *testing.T) {
	// no token → Unauthenticated
	_, err := ordersClient.CreateOrder(ctx, &orderspb.CreateOrderRequest{})
	if !status.Error(err, codes.Unauthenticated) {
		t.Fatalf("want Unauthenticated, got %v", err)
	}
	// nonexistent product → InvalidArgument / NotFound
	_, err = ordersClient.CreateOrder(ctx, &orderspb.CreateOrderRequest{Token: validToken, ProductId: "nope"})
	if got := status.Code(err); got != codes.InvalidArgument && got != codes.NotFound {
		t.Fatalf("want InvalidArgument/NotFound, got %v", got)
	}
}
```

*Запуск:* `go test -race -count=1 ./internal/orders/...`

```go
// Metadata propagation test via bufconn
func TestMetadataPropagated(t *testing.T) {
	// call orders with authorization metadata; assert auth+catalog received it
}
```

*Запуск:* `go test -race -count=1 ./internal/...`

**Тестовое окружение:** bufconn для gRPC; testcontainers/kind для Kubernetes-тестов; PostgreSQL через testcontainers; переменные окружения `AUTH_ADDR`, `CATALOG_ADDR`, `ORDERS_ADDR`, `DATABASE_URL`; детерминированные проверки.

**Команды запуска:**

```bash
make test              # go test -race -count=1 ./...
make test-integration  # go test -race -count=1 -tags=integration ./...
make test-race         # go test -race -count=1 ./...
make cover             # go test -coverprofile=coverage.out ./... && go tool cover -func=coverage.out
```

**Минимальное покрытие:** пакеты сервисов ≥ 70%. Покрытие доказывает, что строки выполнились, а не корректность — сочетайте его с проверками поведения.

### 8. Дополнительный полезный материал

**Чек-лист перед закрытием вехи:**
- [ ] Все пункты критериев приёмки отмечены.
- [ ] `buf lint` и `buf breaking` проходят в CI.
- [ ] У каждого RPC есть дедлайн; повторы только для идемпотентных.
- [ ] Jaeger показывает сквозной трейс; метрики Prometheus экспортируются.
- [ ] Пробы разделены: readiness ≠ liveness; под работает не от root.

**Советы и инструменты для отладки:**
- `grpcurl -plaintext localhost:50051 <service>/<method>` — вызвать gRPC из CLI.
- `grpcurl -plaintext localhost:50051 grpc.health.v1.Health/Check` — проверка health.
- `kubectl get pods -n mesh` / `kubectl logs` — статус и логи подов.
- `helm template mesh charts/mesh -f values-local.yaml` — проверить рендер чарта.
- `jaeger` UI — проследить запрос по сервисам.
- `go test -race -v` — обнаружение гонок.

**Продакшн-соображения и компромиссы:**
- Общий PostgreSQL упрощает MVP, но связывает сервисы; отдельные БД на сервис — эволюция на будущее.
- Без service mesh (Envoy/Linkerd); headless + клиентский LB сохраняют простоту MVP.
- Ручной DI (без фреймворка) делает зависимости явными.
- `buf breaking` с `fetch-depth: 0` не даёт ломающим изменениям попасть в merge.

**Вопросы для самопроверки:**
1. Что является источником истины для контрактов сервисов?
2. Какие коды gRPC повторяемые, а какие никогда не повторяются?
3. Как `traceparent` проходит от шлюза через три сервиса?
4. В чём разница между пробами readiness и liveness?
5. Почему `GracefulStop()` обёрнут в таймаут 10 с?

**Опциональные расширения:** mTLS (проект 07 Gate), отдельная база данных на сервис, service mesh (Envoy/Linkerd), CRD (проект 06 Operator), gRPC-web.

**Авторитетные источники:** документация gRPC, Protobuf language guide, документация `buf`, документация `grpc-gateway`, семантические конвенции OpenTelemetry, документация о пробах Kubernetes.

### 9. Темы для углублённого изучения

- **mTLS и zero-trust networking:** проект 07 (Gate) рассматривает TLS/PKI и mTLS для защиты взаимодействия сервисов.
- **Отдельная база данных на сервис + Saga:** настоящие границы микросервисов с распределёнными транзакциями.
- **Service mesh (Envoy/Linkerd/istio):** управление трафиком, mTLS, наблюдаемость на уровне инфраструктуры.
- **Операторы Kubernetes (CRD):** проект 06 (Operator) рассматривает декларативное управление инфраструктурой.
- **Событийная интеграция (Kafka):** проект 02 (Pulse) рассматривает асинхронные событийные пайплайны как альтернативу синхронному gRPC.
- **Распределённый трейсинг, продвинутый уровень:** стратегии сэмплирования, проброс контекста через очереди сообщений.
- **Балансировка нагрузки gRPC, продвинутый уровень:** round_robin vs pick_first vs xDS.

---

## Бизнес-логика, правила и контракты

### Доменная модель, сущности, поля, связи, инварианты

- **auth:** users (id, email, password_hash), sessions/tokens (JWT).
- **catalog:** products (id, name, price_cents int64 в минимальных единицах, tags, description, created_at).
- **orders:** orders (id, user_id, status pending|paid|failed|cancelled, total_cents, created_at), order_items.
- Инвариант: заказ создаётся только с валидным токеном и при существующем товаре; total = сумма позиций.

### Основные сценарии и переходы состояний

- Register/Login → JWT → просмотр каталога (`WatchProducts` серверный стриминг) → создание заказа (вызывает Auth + Catalog по gRPC с дедлайнами) → заказ `pending` → оплата → `paid` или `failed`.

### Правила изоляции арендаторов, аутентификации, авторизации и владения

- **Аутентификация:** JWT (пароль bcrypt/argon2id), выпускается `auth`; метаданные `authorization` пробрасываются в `catalog`/`orders`.
- **Авторизация:** заказы требуют валидного токена; чтение из catalog публичное; записи (админские) требуют роли.
- **Владение:** пользователь видит только свои заказы.
- Метаданные: `authorization`, `x-request-id` передаются через `metadata.AppendToOutgoingContext`/`FromIncomingContext`.

### Правила валидации и крайние случаи

- `id` товара обязателен → `codes.InvalidArgument`; товар не найден → `codes.NotFound`.
- Создание заказа с невалидным токеном → `codes.Unauthenticated`; с несуществующим товаром → `codes.InvalidArgument`/`NotFound`.
- Когда Catalog не уложился в таймаут → заказ не создаётся (`codes.DeadlineExceeded` не повторяется).

### Контракты API, базы данных, событий и обмена сообщениями

**gRPC (proto3):**

| Сервис | RPC | Запрос | Ответ | Режим |
|---|---|---|---|---|
| `auth.v1.AuthService` | `Login` | `LoginRequest` | `LoginResponse {token}` | унарный |
| `auth.v1.AuthService` | `Register` | `RegisterRequest` | `RegisterResponse {user}` | унарный |
| `catalog.v1.CatalogService` | `GetProduct` | `GetProductRequest {id}` | `Product` | унарный |
| `catalog.v1.CatalogService` | `WatchProducts` | `WatchProductsRequest` | `stream Product` | серверный стриминг |
| `orders.v1.OrdersService` | `CreateOrder` | `CreateOrderRequest` | `Order` | унарный |

**REST (grpc-gateway):** `GET /v1/products/{id}`, `POST /v1/orders`, `POST /v1/auth/login`.

**Маппинг кодов gRPC → HTTP:** `InvalidArgument`→400, `Unauthenticated`→401, `PermissionDenied`→403, `NotFound`→404, `AlreadyExists`→409, `ResourceExhausted`→429, `Unavailable`→503, `DeadlineExceeded`→504, иначе→500.

**Детали ошибок:** `status.WithDetails` + `errdetails.BadRequest`/`RetryInfo`/`ErrorInfo` для машиночитаемых деталей.

### Контракты дедлайнов, метаданных и перехватчиков

- Каждый RPC несёт дедлайн (`context.WithTimeout`); таймаут родителя > таймаута ребёнка.
- Метаданные (`authorization`, `x-request-id`, `traceparent`) пробрасываются между сервисами.
- Перехватчики: recovery, request ID, логирование, OTel (трейсы). Объединяются через `ChainUnaryInterceptor`/`ChainStreamInterceptor`.

### Правила идемпотентности, повторы, таймауты, лимиты

- **Повторы:** только идемпотентные методы (GetProduct, WatchProducts); повторяемые коды `Unavailable`, `Aborted`; `DeadlineExceeded` не повторяется; `InvalidArgument` не повторяется никогда. Экспоненциальная задержка + jitter в пределах бюджета ctx.
- **Circuit breaker:** closed → open → half-open; на каждый upstream.
- **Bulkhead/load shedding:** отдельные лимиты на каждую зависимость; при перегрузке отклонять (`ResourceExhausted`/`429`).
- **Hedged requests:** обсуждаются, по умолчанию не включены (только для идемпотентных).
- **Таймауты:** дедлайн на вызов меньше бюджета родителя; заголовок `grpc-timeout`.

### Границы транзакций, блокировки, уровень изоляции, согласованность

- Общий PostgreSQL (упрощение курса): границы сервисов в коде, а не отдельные схемы.
- Уровень изоляции по умолчанию Read Committed; распределённых транзакций между сервисами нет (каждый сервис владеет своими записями).

### Контракты наблюдаемости

- **traceparent** (W3C Trace Context): `version-trace_id-span_id-flags`; устанавливается первым сервисом, пробрасывается через метаданные gRPC `traceparent` / HTTP-заголовок.
- Перехватчики OTel создают спан на каждый RPC; экспорт по OTLP в Collector → Jaeger.
- Логи коррелируются по `trace_id` и `request_id` в каждой записи.

### Правила работы с деньгами, временем и точностью

- Деньги: `price_cents` в минимальных единицах (int64), не float. Валюта ISO 4217.

### Явно вынесенное за рамки и нецели

- Никаких Kafka, Redis, ClickHouse (они относятся к Pulse/Ledger).
- В MVP нет отдельной БД на сервис (упрощение с общей БД).
- Нет service mesh (Envoy/Linkerd); вместо него headless + клиентский LB.
- Нет CRD (они относятся к проекту Operator).
- Нет mTLS (относится к Gate); только JWT.

---

## Критерии приёмки

### M0. Контракты — 6 h

- [ ] `buf.yaml`, `buf.gen.yaml`, структура `proto/` (`auth.v1`, `catalog.v1`, `orders.v1`).
- [ ] Генерация Go-кода; `buf lint`, `buf breaking` в CI (`fetch-depth: 0`).
- [ ] Health-сервис в каждом proto.
- [ ] **Проверка:** `buf generate` воспроизводим; CI падает при удалении поля.

### M1. Сервис auth — 8 h

- [ ] Register/Login, bcrypt/argon2id, JWT.
- [ ] gRPC-сервер с перехватчиками: recovery, request ID, логирование.
- [ ] Валидация, маппинг ошибок в коды gRPC.
- [ ] Интеграционные тесты с bufconn.
- [ ] **Проверка:** `grpcurl` логинит пользователя; неверный пароль → `Unauthenticated`.

### M2. Catalog и Orders — 10 h

- [ ] CRUD товаров, создание заказа.
- [ ] Orders вызывает Catalog и Auth по gRPC с дедлайнами.
- [ ] Метаданные: `authorization`, `x-request-id`.
- [ ] Серверный стриминг `WatchProducts`.
- [ ] **Проверка:** заказ создаётся только с валидным токеном и при существующем товаре; если Catalog не уложился в таймаут, заказ не создаётся.

### M3. REST-шлюз — 6 h

- [ ] grpc-gateway с аннотациями `google.api.http`.
- [ ] Единый формат ошибок, маппинг gRPC → HTTP.
- [ ] CORS, лимит тела запроса, таймауты.
- [ ] OpenAPI из proto.
- [ ] **Проверка:** `curl` создаёт заказ; `404` и `401` соответствуют кодам gRPC.

### M4. Kubernetes + Helm — 10 h

- [ ] Кластер kind, ingress-nginx, metrics-server.
- [ ] Deployment/Service/ConfigMap/Secret для трёх сервисов.
- [ ] Headless Service для catalog + `round_robin`; сравнить распределение с ClusterIP.
- [ ] Пробы, ресурсы (requests/limits), HPA, PDB.
- [ ] Makefile: `kind-up`, `deploy`, `undeploy`.
- [ ] Helm-чарт с `values-local.yaml`; `values.schema.json`.
- [ ] `helm upgrade --install` и smoke-тест.
- [ ] **Проверка:** поды проходят readiness; убийство пода не роняет сервис; HPA масштабируется под нагрузкой.

### M5. Наблюдаемость и устойчивость — 8 h

- [ ] Перехватчики OTel, экспорт в Collector/Jaeger.
- [ ] Метрики RPC в Prometheus.
- [ ] Retry с backoff, circuit breaker на клиенте.
- [ ] Bulkhead/load shedding на шлюзе; hedged requests — обсудить, не включать.
- [ ] Health/readiness, корректная остановка.
- [ ] **Проверка:** Jaeger показывает трейс от шлюза через три сервиса; при отказе Catalog шлюз возвращает `503`, а не зависает.

### M6. Тесты и документация — 6 h

- [ ] Интеграционный тест «gateway → auth → catalog → orders».
- [ ] Нагрузочный тест 100 RPS, измерение p99.
- [ ] README: архитектура, деплой, примеры grpcurl.
- [ ] Runbook: CrashLoop пода, 503, OOM.
- [ ] Пробное собеседование (mock interview).
- [ ] **Проверка:** новый разработчик деплоит по README за 15 минут.

### Definition of Done

- [ ] `make kind-up && make deploy` поднимает все сервисы.
- [ ] `buf breaking` и линтер в CI; контракты версионируются.
- [ ] У каждого RPC есть дедлайн; повторы только для идемпотентных.
- [ ] Пробы разделены: readiness ≠ liveness.
- [ ] Jaeger показывает сквозной трейс; Prometheus — метрики по сервисам.
- [ ] Секреты не в git; под работает не от root.
- [ ] Helm-чарт проходит `helm lint` и `helm template`.
