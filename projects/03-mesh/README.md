# Mesh

Три gRPC-сервиса (`auth`, `catalog`, `orders`), REST-шлюз и деплой в Kubernetes через Helm.

## Запуск

```bash
make proto        # buf generate
make kind-up      # локальный кластер
make deploy       # helm upgrade --install
make smoke        # grpcurl + curl
```

## Документация

- **[PROJECT.md](./PROJECT.md)** — теория protobuf/gRPC/K8s, архитектура и план по milestone'ам.
- **[theory.html](./theory.html)** — та же теория в виде отдельного сайта: навигация, подсветка кода, кнопка «скопировать код».
- [Брифинг проекта](../../lessons/0003-project-mesh.html) — урок с quiz.
- [Карта стека](../../reference/stack-map.html) — зачем gRPC и K8s рынку.

## Стек

Go · gRPC · protobuf · buf · grpc-gateway · PostgreSQL · Kubernetes (kind) · Helm · OpenTelemetry · Jaeger.

## Статус

- [ ] M0. Контракты
- [ ] M1. Auth-сервис
- [ ] M2. Catalog и Orders
- [ ] M3. REST gateway
- [ ] M4. Kubernetes + Helm
- [ ] M5. Observability и resilience
- [ ] M6. Тесты и документация

## Definition of Done

`make kind-up && make deploy` поднимает сервисы; в Jaeger виден сквозной трейс; readiness и liveness разделены;
полный чек-лист — в [PROJECT.md §5](./PROJECT.md#5-definition-of-done).
