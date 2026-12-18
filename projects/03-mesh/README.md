# Mesh

Three gRPC services (`auth`, `catalog`, `orders`), a REST gateway, and deployment to Kubernetes via Helm.

## Running

```bash
make proto        # buf generate
make kind-up      # local cluster
make deploy       # helm upgrade --install
make smoke        # grpcurl + curl
```

## Documentation

- **[PROJECT.md](./PROJECT.md)** — protobuf/gRPC/K8s theory, architecture, and milestone plan.
- **[theory.html](./theory.html)** — the same theory as a standalone site: navigation, syntax highlighting, "copy code" button.
- [Project briefing](../../lessons/0003-project-mesh.html) — lesson with quiz.
- [Stack map](../../reference/stack-map.html) — why the market needs gRPC and K8s.

## Stack

Go · gRPC · protobuf · buf · grpc-gateway · PostgreSQL · Kubernetes (kind) · Helm · OpenTelemetry · Jaeger.

## Status

- [ ] M0. Contracts
- [ ] M1. Auth service
- [ ] M2. Catalog and Orders
- [ ] M3. REST gateway
- [ ] M4. Kubernetes + Helm
- [ ] M5. Observability and resilience
- [ ] M6. Tests and documentation

## Definition of Done

`make kind-up && make deploy` brings up the services; an end-to-end trace is visible in Jaeger; readiness and liveness are separated;
the full checklist is in [PROJECT.md §5](./PROJECT.md#5-definition-of-done).
