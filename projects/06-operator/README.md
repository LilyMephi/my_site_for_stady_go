# Operator

A Kubernetes operator with the `AppService` CRD: manages Deployment, Service, ConfigMap, and HPA. Plus
Helm, Terraform, LocalStack, and GitOps via Argo CD.

## Getting started

```bash
make kind-up
make install       # CRD
make run           # run the operator locally
make deploy        # Helm chart into the cluster
make demo          # sample AppService
kubectl get apps
```

## Documentation

- **[PROJECT.md](./PROJECT.md)** — control loop theory, CRD, controller-runtime, Terraform, and the plan.
- **[theory.html](./theory.html)** — the same theory as a standalone site: navigation, code highlighting, and a "copy code" button.
- [Project briefing](../../lessons/0006-project-operator.html) — a lesson with a quiz.
- [Stack map](../../reference/stack-map.html) — where K8s and Terraform fit in the requirements.

## Stack

Go · kubebuilder · controller-runtime · AWS SDK v2 · Kubernetes (kind) · Helm · Terraform · LocalStack · Argo CD · GitHub Actions.

## Status

- [ ] M0. Environment
- [ ] M1. CRD and API
- [ ] M2. Reconciler
- [ ] M3. Webhooks and RBAC
- [ ] M4. Helm + Terraform
- [ ] M5. GitOps and CI/CD
- [ ] M6. Tests and documentation

## Definition of Done

`make kind-up && make deploy` brings up the operator and a sample CR; reconcile is idempotent; the
finalizer cleans up resources; Argo CD catches drift. The full checklist is in
[PROJECT.md §5](./PROJECT.md#5-definition-of-done).
