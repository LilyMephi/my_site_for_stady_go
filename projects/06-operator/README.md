# Operator

Kubernetes-оператор с CRD `AppService`: управляет Deployment, Service, ConfigMap и HPA. Плюс Helm, Terraform,
LocalStack и GitOps через Argo CD.

## Запуск

```bash
make kind-up
make install       # CRD
make run           # оператор локально
make deploy        # Helm-чарт в кластер
make demo          # пример AppService
kubectl get apps
```

## Документация

- **[PROJECT.md](./PROJECT.md)** — теория control loop, CRD, controller-runtime, Terraform и план.
- **[theory.html](./theory.html)** — та же теория в виде отдельного сайта: навигация, подсветка кода, кнопка «скопировать код».
- [Брифинг проекта](../../lessons/0006-project-operator.html) — урок с quiz.
- [Карта стека](../../reference/stack-map.html) — место K8s и Terraform в требованиях.

## Стек

Go · kubebuilder · controller-runtime · AWS SDK v2 · Kubernetes (kind) · Helm · Terraform · LocalStack · Argo CD · GitHub Actions.

## Статус

- [ ] M0. Окружение
- [ ] M1. CRD и API
- [ ] M2. Reconciler
- [ ] M3. Webhooks и RBAC
- [ ] M4. Helm + Terraform
- [ ] M5. GitOps и CI/CD
- [ ] M6. Тесты и документация

## Definition of Done

`make kind-up && make deploy` поднимает оператор и пример CR; reconcile идемпотентен; finalizer чистит ресурсы;
Argo CD ловит drift. Полный чек-лист — в [PROJECT.md §5](./PROJECT.md#5-definition-of-done).
