# Research: gRPC, protobuf, Kubernetes

**Дата:** 08.12.2026
**Проекты:** 03 (Mesh), 06 (Operator), 08 (Helm)
**Статус:** draft

## Вопросы

1. Как HTTP/2 flow control и лимиты влияют на gRPC?
2. Как работает resolver/balancer и почему ClusterIP не балансирует gRPC?
3. Какие retry/hedging политики безопасны?
4. Как отдавать ошибки с деталями?
5. Какие K8s-объекты и controller-runtime детали нужны оператору?

## Факты

- gRPC работает поверх HTTP/2: мультиплексирование потоков, flow control, бинарные кадры.
  Источник: [gRPC Core Concepts](https://grpc.io/docs/what-is-grpc/core-concepts/).
- `MaxRecvMsgSize`, `MaxSendMsgSize`, `MaxConcurrentStreams`, keepalive (`Time`, `Timeout`,
  `PermitWithoutStream`) ограничивают ресурсы и рвут «мёртвые» соединения.
  Источник: [gRPC Go server options](https://pkg.go.dev/google.golang.org/grpc#MaxRecvMsgSize),
  [keepalive](https://pkg.go.dev/google.golang.org/grpc/keepalive).
- В Kubernetes `ClusterIP` — виртуальный IP; L4-балансировка закрепляет HTTP/2-поток на одном поде.
  Для client-side LB нужен headless Service (`clusterIP: None`) и resolver/balancer.
  Источник: [Kubernetes Service](https://kubernetes.io/docs/concepts/services-networking/service/).
- `grpc.NewClient` (современный API) не соединяется сразу; `grpc.Dial`/`WithBlock` — легаси.
  Источник: [grpc.NewClient](https://pkg.go.dev/google.golang.org/grpc#NewClient).
- Resolver `dns:///` + `round_robin`/`pick_first` управляют выбором адреса; `wait-for-ready`
  меняет поведение первого вызова. Источник: [gRPC Name Resolution](https://grpc.io/docs/guides/custom-name-resolution/).
- Retry policy задаётся в service config (`maxAttempts`, `initialBackoff`, `retryableStatusCodes`);
  hedging — отдельная политика. `DeadlineExceeded` нельзя retry'ить бесконечно.
  Источник: [gRPC Retry](https://grpc.io/docs/guides/retry/).
- Ошибки с деталями: `status.WithDetails`, `errdetails.BadRequest`, `RetryInfo`, `ErrorInfo`.
  Источник: [gRPC Status](https://pkg.go.dev/google.golang.org/grpc/status).
- K8s: `EndpointSlice` — масштабируемая замена Endpoints; `NetworkPolicy` — L3/L4-изоляция;
  QoS (`Guaranteed`/`Burstable`/`BestEffort`) влияет на eviction; PDB ограничивает одновременное
  удаление подов. Источники: [EndpointSlice](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/),
  [NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/),
  [QoS](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/),
  [PDB](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/).
- controller-runtime: manager держит cache/informers, client читает из кэша, пишет в API;
  `MaxConcurrentReconciles` задаёт параллелизм; `RequeueAfter` — периодическая сверка.
  Источник: [controller-runtime](https://pkg.go.dev/sigs.k8s.io/controller-runtime).
- Server-side apply: `client.Apply`, `client.FieldOwner`, `client.ForceOwnership`; конфликты
  field ownership видны в `managedFields`. Источник: [Kubernetes SSA](https://kubernetes.io/docs/reference/using-api/server-side-apply/).
- CRD versions/conversion webhook: `served`, `storage`, `conversion.strategy`; без conversion
  старые версии не читаются. Источник: [CRD Versioning](https://kubernetes.io/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definition-versioning/).
- Admission: `ValidatingWebhookConfiguration`/`MutatingWebhookConfiguration`, `failurePolicy`,
  `sideEffects`, `admissionReviewVersions`; CEL validation — `x-kubernetes-validations`.
  Источник: [Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/).
- `envtest` поднимает API server/etcd без кластера; `fake client` — для unit-тестов.
  Источник: [envtest](https://book.kubebuilder.io/reference/envtest.html).
- Terraform: state lock, modules, `plan`, drift, `import`, `moved`; Argo CD: `Application`,
  `ApplicationSet`, `syncPolicy`, sync waves, health checks.
  Источники: [Terraform docs](https://developer.hashicorp.com/terraform/docs),
  [Argo CD docs](https://argo-cd.readthedocs.io/).

## Mental models

- **gRPC-соединение — долгий HTTP/2-поток.** L4-балансировщик не перераспределяет его между подами.
- **Retry — политика, а не цикл.** Бюджет и коды важнее количества попыток.
- **Reconcile — level-triggered.** Сравнивайте spec с фактическим состоянием, не с событием.
- **SSA — владение полями.** Конфликт — не ошибка, а сигнал, что два менеджера пишут одно поле.

## Следствия для 03/06

- 03: добавить HTTP/2 flow control, лимиты, resolver/balancer, retry/hedging, error details,
  EndpointSlice/NetworkPolicy/QoS.
- 06: добавить informers/cache, `MaxConcurrentReconciles`, `observedGeneration`, conversion webhook,
  CEL, `envtest`, SSA conflicts, Argo CD ApplicationSet/sync waves.

## Заблуждения

- «ClusterIP балансирует gRPC». Нет, поток закрепляется на одном поде.
- «Retry можно делать для любого метода». Нет, только для идемпотентных/безопасных.
- «Reconcile можно хранить состояние в памяти». Нет, источник истины — API-сервер.
- «SSA решает все конфликты». Нет, field ownership нужно проектировать.

## Источники

- [gRPC Core Concepts](https://grpc.io/docs/what-is-grpc/core-concepts/)
- [gRPC Retry](https://grpc.io/docs/guides/retry/)
- [gRPC Go](https://pkg.go.dev/google.golang.org/grpc)
- [Kubernetes Docs](https://kubernetes.io/docs/)
- [Kubebuilder Book](https://book.kubebuilder.io/)
- [controller-runtime](https://pkg.go.dev/sigs.k8s.io/controller-runtime)
- [Terraform Docs](https://developer.hashicorp.com/terraform/docs)
- [Argo CD Docs](https://argo-cd.readthedocs.io/)
