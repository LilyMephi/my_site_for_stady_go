# Research: gRPC, protobuf, Kubernetes

**Date:** 08.12.2026
**Projects:** 03 (Mesh), 06 (Operator), 08 (Helm)
**Status:** draft

## Questions

1. How do HTTP/2 flow control and limits affect gRPC?
2. How do a resolver/balancer work, and why doesn't ClusterIP balance gRPC?
3. Which retry/hedging policies are safe?
4. How do you return errors with details?
5. Which K8s objects and controller-runtime details does an operator need?

## Facts

- gRPC runs on top of HTTP/2: stream multiplexing, flow control, binary frames.
  Source: [gRPC Core Concepts](https://grpc.io/docs/what-is-grpc/core-concepts/).
- `MaxRecvMsgSize`, `MaxSendMsgSize`, `MaxConcurrentStreams`, keepalive (`Time`, `Timeout`,
  `PermitWithoutStream`) limit resources and terminate "dead" connections.
  Source: [gRPC Go server options](https://pkg.go.dev/google.golang.org/grpc#MaxRecvMsgSize),
  [keepalive](https://pkg.go.dev/google.golang.org/grpc/keepalive).
- In Kubernetes, `ClusterIP` is a virtual IP; L4 balancing pins an HTTP/2 stream to one pod.
  For client-side LB you need a headless Service (`clusterIP: None`) and a resolver/balancer.
  Source: [Kubernetes Service](https://kubernetes.io/docs/concepts/services-networking/service/).
- `grpc.NewClient` (the modern API) doesn't connect immediately; `grpc.Dial`/`WithBlock` are legacy.
  Source: [grpc.NewClient](https://pkg.go.dev/google.golang.org/grpc#NewClient).
- A resolver `dns:///` + `round_robin`/`pick_first` controls address selection; `wait-for-ready`
  changes the behavior of the first call. Source: [gRPC Name Resolution](https://grpc.io/docs/guides/custom-name-resolution/).
- A retry policy is set in the service config (`maxAttempts`, `initialBackoff`, `retryableStatusCodes`);
  hedging is a separate policy. `DeadlineExceeded` can't be retried indefinitely.
  Source: [gRPC Retry](https://grpc.io/docs/guides/retry/).
- Errors with details: `status.WithDetails`, `errdetails.BadRequest`, `RetryInfo`, `ErrorInfo`.
  Source: [gRPC Status](https://pkg.go.dev/google.golang.org/grpc/status).
- K8s: `EndpointSlice` is a scalable replacement for Endpoints; `NetworkPolicy` is L3/L4 isolation;
  QoS (`Guaranteed`/`Burstable`/`BestEffort`) affects eviction; PDB limits simultaneous
  pod removal. Sources: [EndpointSlice](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/),
  [NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/),
  [QoS](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/),
  [PDB](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/).
- controller-runtime: the manager holds the cache/informers, the client reads from the cache and writes to the API;
  `MaxConcurrentReconciles` sets concurrency; `RequeueAfter` is periodic reconciliation.
  Source: [controller-runtime](https://pkg.go.dev/sigs.k8s.io/controller-runtime).
- Server-side apply: `client.Apply`, `client.FieldOwner`, `client.ForceOwnership`; field ownership conflicts
  are visible in `managedFields`. Source: [Kubernetes SSA](https://kubernetes.io/docs/reference/using-api/server-side-apply/).
- CRD versions/conversion webhook: `served`, `storage`, `conversion.strategy`; without conversion
  old versions can't be read. Source: [CRD Versioning](https://kubernetes.io/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definition-versioning/).
- Admission: `ValidatingWebhookConfiguration`/`MutatingWebhookConfiguration`, `failurePolicy`,
  `sideEffects`, `admissionReviewVersions`; CEL validation is `x-kubernetes-validations`.
  Source: [Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/).
- `envtest` starts an API server/etcd without a cluster; the `fake client` is for unit tests.
  Source: [envtest](https://book.kubebuilder.io/reference/envtest.html).
- Terraform: state lock, modules, `plan`, drift, `import`, `moved`; Argo CD: `Application`,
  `ApplicationSet`, `syncPolicy`, sync waves, health checks.
  Sources: [Terraform docs](https://developer.hashicorp.com/terraform/docs),
  [Argo CD docs](https://argo-cd.readthedocs.io/).

## Mental models

- **A gRPC connection is a long-lived HTTP/2 stream.** An L4 balancer doesn't redistribute it across pods.
- **Retry is a policy, not a loop.** Budget and status codes matter more than the number of attempts.
- **Reconcile is level-triggered.** Compare spec to actual state, not to an event.
- **SSA is field ownership.** A conflict is not an error but a signal that two managers are writing the same field.

## Implications for 03/06

- 03: add HTTP/2 flow control, limits, resolver/balancer, retry/hedging, error details,
  EndpointSlice/NetworkPolicy/QoS.
- 06: add informers/cache, `MaxConcurrentReconciles`, `observedGeneration`, conversion webhook,
  CEL, `envtest`, SSA conflicts, Argo CD ApplicationSet/sync waves.

## Misconceptions

- "ClusterIP balances gRPC." No, a stream is pinned to one pod.
- "Retry can be used for any method." No, only for idempotent/safe ones.
- "Reconcile can keep state in memory." No, the source of truth is the API server.
- "SSA resolves all conflicts." No, field ownership must be designed.

## Sources

- [gRPC Core Concepts](https://grpc.io/docs/what-is-grpc/core-concepts/)
- [gRPC Retry](https://grpc.io/docs/guides/retry/)
- [gRPC Go](https://pkg.go.dev/google.golang.org/grpc)
- [Kubernetes Docs](https://kubernetes.io/docs/)
- [Kubebuilder Book](https://book.kubebuilder.io/)
- [controller-runtime](https://pkg.go.dev/sigs.k8s.io/controller-runtime)
- [Terraform Docs](https://developer.hashicorp.com/terraform/docs)
- [Argo CD Docs](https://argo-cd.readthedocs.io/)
