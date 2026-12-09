# Проект 06 — Operator: Kubernetes, Terraform и GitOps

> Часть курса «Middle Go». Миссия: [MISSION.md](../../MISSION.md).
> Брифинг: [урок 0006](../../lessons/0006-project-operator.html).
> **Уровень:** middle+ · **Время:** 50–60 ч · **Предпосылки:** проект 03 (K8s, Helm, Docker).

## Содержание

- [1. Цель и контекст рынка](#1-цель-и-контекст-рынка)
- [2. Что вы освоите](#2-что-вы-освоите)
- [3. Теория](#3-теория)
  - [3.1. Control loop: reconcile как образ мышления](#31-control-loop-reconcile-как-образ-мышления)
  - [3.2. CRD: схема, версии, status](#32-crd-схема-версии-status)
  - [3.3. controller-runtime: manager, cache, client](#33-controller-runtime-manager-cache-client)
  - [3.4. Идемпотентность, конфликты, finalizers](#34-идемпотентность-конфликты-finalizers)
  - [3.5. Webhooks и RBAC](#35-webhooks-и-rbac)
  - [3.6. Helm: упаковка оператора](#36-helm-упаковка-оператора)
  - [3.7. Terraform: инфраструктура как код](#37-terraform-инфраструктура-как-код)
  - [3.8. GitOps и CI/CD](#38-gitops-и-cicd)
  - [3.9. Архитектура, trade-offs, ошибки](#39-архитектура-trade-offs-ошибки)
  - [3.10. controller-runtime и GitOps: эксплуатационные детали](#310-controller-runtime-и-gitops-эксплуатационные-детали)
- [4. План реализации](#4-план-реализации)
- [5. Definition of Done](#5-definition-of-done)
- [6. Self-review и вопросы на интервью](#6-self-review-и-вопросы-на-интервью)
- [7. Источники](#7-источники)

## 1. Цель и контекст рынка

Построить **Operator** — Kubernetes-оператор с CRD `AppService`, который управляет Deployment, Service,
ConfigMap и HPA для приложения. Плюс Helm-чарт, Terraform-модули для локального кластера и S3 (LocalStack),
CI/CD и GitOps через Argo CD.

Зачем это рынку: Kubernetes требуется в 21% вакансий РФ и **56%** зарубежных, Terraform — в 15%, CI/CD — в 48%.
Платформенная разработка (Cloud.ru, Базис, Ozon) — отдельный высокооплачиваемый сегмент. Оператор — лучший способ
понять, как K8s устроен изнутри, а не только `kubectl apply`.

**Главный win:** вы можете написать контроллер, который идемпотентно приводит кластер к желаемому состоянию,
и объяснить, почему это не «скрипт на Go».

## 2. Что вы освоите

| Тема | Теория | Практика | Доказательство |
|---|---|---|---|
| Control loop | §3.1 | reconciler, requeue | `internal/controller` |
| CRD | §3.2 | схема, status, printer columns | `api/v1` |
| controller-runtime | §3.3 | manager, cache, client | `main.go` |
| Finalizers | §3.4 | cleanup, ownerRefs | контроллер |
| Webhooks/RBAC | §3.5 | validation, least privilege | `config/` |
| Helm | §3.6 | chart, values schema | `charts/` |
| Terraform | §3.7 | модули, state, LocalStack | `infra/` |
| GitOps | §3.8 | Argo CD, CI | `.github/` |

## 3. Теория

> **Веб-версия этого раздела:** [theory.html](./theory.html) — с навигацией, подсветкой кода
> и печатной вёрсткой. Markdown ниже остаётся каноническим исходником.

### 3.1. Control loop: reconcile как образ мышления

**Зачем это знать.** Оператор — не скрипт «создай Deployment», а контроллер, который постоянно
сравнивает желаемое состояние с фактическим. Если понять цикл, станут понятны finalizers, status,
requeue и большинство ошибок.

**Mental model.** Kubernetes — набор контроллеров. Каждый сравнивает **spec** (желаемое) с фактическим
состоянием дочерних объектов в API и записывает результат в **status**. Цикл level-triggered:
контроллер получает событие, но решение принимает по текущему состоянию, а не по диффу события.

Следствия:

- Reconcile должен быть **идемпотентным**: повторный вызов при том же состоянии ничего не меняет.
- Не храните состояние в памяти контроллера; источник истины — API-сервер.
- Ошибка → вернуть `error`: controller-runtime сделает rate-limited requeue.
- Успех → `RequeueAfter` для периодической сверки.
- Не делайте «умный» контроллер, который помнит, что уже создал. Спрашивайте кластер.

**Worked example.** Пришёл `AppService` с `replicas: 3`. Reconcile читает объект, получает Deployment,
сравнивает `spec.replicas`, обновляет только управляемые поля, пишет status `Ready=True`. Повторный
запуск при том же состоянии не делает ничего.

Тот же инвариант в коде: status обновляется только когда `observedGeneration` отстаёт от
`generation`, поэтому повторный reconcile при том же spec ничего не пишет. Пример собирается
`go build`; интерфейс `Client` повторяет форму controller-runtime `client.Client`.

```go
// verified: go build
package main

import "context"

type Object struct {
    Generation         int64
    ObservedGeneration int64
}

type Client interface {
    Get(ctx context.Context, key string) (*Object, error)
    UpdateStatus(ctx context.Context, obj *Object) error
}

func Reconcile(ctx context.Context, c Client, key string) error {
    obj, err := c.Get(ctx, key)
    if err != nil {
        return err
    }
    if obj.Generation == obj.ObservedGeneration {
        return nil // spec and status agree: nothing to do
    }

    obj.ObservedGeneration = obj.Generation
    return c.UpdateStatus(ctx, obj)
}

func main() {}
```

**Failure modes.**

- Контроллер хранит состояние в памяти — расходится с кластером.
- Reconcile не идемпотентен — каждый раз создаёт новый ресурс.
- Нет `RequeueAfter` — status устаревает.
- Слишком частый requeue — нагрузка на API.

**Проверь себя.** Почему reconcile level-triggered? Почему нельзя хранить состояние в памяти? Когда
возвращать `error`, а когда `RequeueAfter`?

**Источники:** [controller-runtime](https://pkg.go.dev/sigs.k8s.io/controller-runtime),
[Kubebuilder Book](https://book.kubebuilder.io/).

### 3.2. CRD: схема, версии, status

**Зачем это знать.** CRD — API, который вы добавляете в Kubernetes. Без схемы API-сервер не валидирует
объект; без status-subresource пользователь и контроллер дерутся за один объект.

**Mental model.** CRD — это контракт: группа, версия, kind, схема, subresources. `spec` — желаемое,
`status` — наблюдаемое. Версии живут одновременно; `storage` — одна.

```yaml
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: appservices.platform.example.com
spec:
  group: platform.example.com
  scope: Namespaced
  names:
    kind: AppService
    plural: appservices
    singular: appservice
    shortNames: [apps]
  versions:
    - name: v1
      served: true
      storage: true
      schema:
        openAPIV3Schema:
          type: object
          properties:
            spec:
              type: object
              required: [image, replicas]
              properties:
                image:
                  type: string
                replicas:
                  type: integer
                  minimum: 1
                  maximum: 10
                port:
                  type: integer
                  default: 8080
            status:
              type: object
              properties:
                conditions:
                  type: array
                  items:
                    type: object
                    properties:
                      type: {type: string}
                      status: {type: string}
                      reason: {type: string}
                      message: {type: string}
                      lastTransitionTime: {type: string, format: date-time}
                      observedGeneration: {type: integer}
      subresources:
        status: {}
      additionalPrinterColumns:
        - name: Ready
          type: string
          jsonPath: .status.conditions[?(@.type=="Ready")].status
        - name: Image
          type: string
          jsonPath: .spec.image
```

**Правила.**

- Схема обязательна: без неё API-сервер не валидирует объект.
- `status` — отдельный subresource; контроллер обновляет его, пользователь не меняет.
- Версионируйте (`v1`, `v1beta1`); для миграции — conversion webhook.
- `additionalPrinterColumns` делает `kubectl get` полезным.
- Не кладите в CRD секреты в открытом виде.
- CEL (`x-kubernetes-validations`) покрывает часть валидации без webhook.

**Failure modes.**

- CRD без схемы — любой объект проходит.
- Нет `status` subresource — конфликты с пользователем.
- Нет conversion webhook — старые версии не читаются.
- Секреты в CRD — утечка.

**Проверь себя.** Зачем `status` subresource? Что такое `served`/`storage`? Когда нужен conversion
webhook? Зачем printer columns?

**Источники:** [CRD Docs](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/),
[CRD Versioning](https://kubernetes.io/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definition-versioning/).

### 3.3. controller-runtime: manager, cache, client

**Зачем это знать.** controller-runtime скрывает informers, workqueue, leader election и health probes.
Если не понимать, что client читает из кэша, можно получить «создал, но не вижу» и лишние reconcile.

**Mental model.** Manager держит cache/informers, client, leader election и health probes. Client
читает из кэша и пишет в API; после записи кэш может быть не сразу обновлён.

```go
mgr, err := ctrl.NewManager(ctrl.GetConfigOrDie(), ctrl.Options{
    Scheme:                 scheme,
    Metrics:                metricsserver.Options{BindAddress: ":8080"},
    HealthProbeBindAddress: ":8081",
    LeaderElection:         true,
    LeaderElectionID:       "operator.platform.example.com",
})
if err != nil { return err }

if err := (&AppServiceReconciler{
    Client: mgr.GetClient(),
    Scheme: mgr.GetScheme(),
}).SetupWithManager(mgr); err != nil { return err }

return mgr.Start(ctrl.SetupSignalHandler())
```

Reconciler:

```go
func (r *AppServiceReconciler) Reconcile(ctx context.Context, req ctrl.Request) (ctrl.Result, error) {
    var app platformv1.AppService
    if err := r.Get(ctx, req.NamespacedName, &app); err != nil {
        return ctrl.Result{}, client.IgnoreNotFound(err)
    }

    if !app.DeletionTimestamp.IsZero() {
        return r.reconcileDelete(ctx, &app)
    }

    if err := r.reconcileDeployment(ctx, &app); err != nil {
        return ctrl.Result{}, err
    }
    if err := r.reconcileService(ctx, &app); err != nil {
        return ctrl.Result{}, err
    }
    return ctrl.Result{}, r.updateStatus(ctx, &app)
}
```

- **Manager** держит cache/informers, client, leader election, health probes.
- **Client** читает из кэша, пишет в API. После записи кэш может быть не сразу обновлён.
- **Predicates** фильтруют события (например, игнорировать status-only изменения).
- **Leader election** обязателен, если реплик больше одной.
- **`MaxConcurrentReconciles`** задаёт параллелизм.
- **`observedGeneration`** показывает, какую версию spec контроллер уже обработал.

**Failure modes.**

- Client читает из кэша, а код ждёт «сразу после записи» — race.
- Нет leader election — two active controllers.
- Нет predicates — reconcile на каждый status update.
- Нет `observedGeneration` — status врёт.

**Проверь себя.** Чем cache чтение отличается от прямого API? Зачем leader election? Что фильтруют
predicates? Зачем `observedGeneration`?

**Источники:** [controller-runtime](https://pkg.go.dev/sigs.k8s.io/controller-runtime),
[Kubebuilder Book](https://book.kubebuilder.io/).

### 3.4. Идемпотентность, конфликты, finalizers

**Зачем это знать.** Контроллер должен уметь безопасно повторять reconcile, не затирать чужие поля и
не оставлять внешние ресурсы после удаления.

**Mental model.** Create-or-update: `Get` → `NotFound` → `Create`; иначе сравнить управляемые поля и
`Update` только при отличии. SSA — владение полями. Finalizer — маркер cleanup.

- **Create-or-update**: не перезаписывайте объект целиком.
- **Server-side apply**: `r.Patch(ctx, obj, client.Apply, client.FieldOwner("appservice-operator"))`;
  при необходимости `client.ForceOwnership`.
- **Conflict (409)**: объект изменился между чтением и записью; перечитайте и повторите.
- **Finalizer** — не даёт удалить объект, пока контроллер не сделает cleanup.
- **ownerReferences** — сборка мусора: удалили `AppService` → Kubernetes удалит дочерние объекты.
- **Status conditions**: `Ready`, `Progressing`, `Degraded` с `reason`, `message`, `lastTransitionTime`.

**Failure modes.**

- Перезапись Deployment целиком ломает HPA/ручные изменения.
- Забыт finalizer — внешние ресурсы утекают.
- Finalizer снят до cleanup — потеря ресурса.
- SSA `ForceOwnership` затирает поля другого контроллера.
- 409 не обработан — reconcile падает.

**Проверь себя.** Почему нельзя `Update` объект целиком? Что делает finalizer? Чем ownerReference
отличается от finalizer? Что делать при 409?

**Источники:** [Kubernetes SSA](https://kubernetes.io/docs/reference/using-api/server-side-apply/),
[Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/).

### 3.5. Webhooks и RBAC

**Зачем это знать.** Схема CRD не выражает всё: allow-list registry, immutable-поля, defaults.
Webhooks добавляют логику, RBAC ограничивает права оператора.

**Mental model.** Validating webhook отклоняет, mutating — проставляет defaults. Webhook — это
admission-контроллер с TLS; `failurePolicy` решает, что делать при недоступности.

- **Validating webhook** — отклонить то, что не выразить схемой.
- **Mutating webhook** — проставить defaults (порт, labels, resources).
- Webhook требует TLS-сертификат; cert-manager или самоподписанный rotator.
- **RBAC**: ServiceAccount, Role/ClusterRole только на нужные ресурсы; не `cluster-admin`.
- **Security context**: non-root, read-only root FS, dropped capabilities.
- **CEL** — часть валидации без webhook.

**Failure modes.**

- `failurePolicy: Fail` без TLS — API-сервер не может вызвать webhook.
- Webhook без `sideEffects: None` — admission блокируется.
- `cluster-admin` — чрезмерные права.
- Нет allow-list — любой образ.

**Проверь себя.** Чем validating отличается от mutating? Зачем `failurePolicy`? Почему webhook нужен
TLS? Что можно выразить CEL вместо webhook?

**Источники:** [Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/),
[RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

### 3.6. Helm: упаковка оператора

**Зачем это знать.** Оператор — это Deployment + RBAC + CRD + webhook. Helm упаковывает всё в чарт,
но CRD и webhooks требуют аккуратности.

**Mental model.** Chart — шаблоны + values; `helm template` рендерит, `helm upgrade --install`
применяет. CRD обновляются отдельно; hooks задают порядок.

Чарт содержит Deployment, ServiceAccount, RBAC, CRD (или CRD отдельно), webhook-конфигурацию.
`values.yaml` — образ, replicas, resources, leader election. `helm lint`/`helm template` в CI.
CRD обновляйте осторожно: `helm upgrade` не всегда обновляет CRD, часто нужен отдельный шаг.

**Failure modes.**

- CRD не обновился при `helm upgrade`.
- Секреты в `values.yaml`.
- Нет `values.schema.json` — опечатки в values.
- Нет lint/template в CI.

**Проверь себя.** Почему CRD обновляют отдельно? Зачем `helm template`? Что делает `values.schema.json`?

**Источники:** [Helm Docs](https://helm.sh/docs/).

### 3.7. Terraform: инфраструктура как код

**Зачем это знать.** Оператору нужны внешние ресурсы (S3, IAM). Terraform описывает их декларативно,
но state и drift — источник инцидентов.

**Mental model.** Provider — плагин к API; state — сопоставление ресурсов; plan — diff; apply —
применение. Drift — реальность разошлась со state.

- **Provider** — AWS, Kubernetes, Helm.
- **State** — S3; с Terraform 1.10+ `use_lockfile = true`; DynamoDB-lock — легаси.
- **Module** — переиспользуемый набор ресурсов.
- **Plan/Apply** — всегда читайте plan.
- **Drift** — `terraform plan` покажет.
- **Import** — добавить существующий ресурс.
- **Workspaces** — окружения.

```hcl
module "bucket" {
  source      = "./modules/bucket"
  name        = "operator-artifacts"
  environment = var.environment
}

resource "aws_s3_bucket_versioning" "artifacts" {
  bucket = module.bucket.name
  versioning_configuration { status = "Enabled" }
}
```

Локально: LocalStack для S3/IAM, kind для Kubernetes. LocalStack — не AWS; различия фиксируйте.

**Failure modes.**

- State в git — утечка/конфликты.
- Нет lock — параллельный apply.
- `apply` без plan — неожиданные изменения.
- LocalStack приняли за AWS — различия в IAM/S3.

**Проверь себя.** Зачем state lock? Чем plan отличается от apply? Что такое drift? Зачем import?

**Источники:** [Terraform Docs](https://developer.hashicorp.com/terraform/docs),
[LocalStack](https://docs.localstack.cloud/).

### 3.8. GitOps и CI/CD

**Зачем это знать.** GitOps делает Git единственным источником желаемого состояния. Но `prune`/
`selfHeal` могут удалить то, что вы не планировали.

**Mental model.** CI собирает и тестирует; CD-агент (Argo CD) синхронизирует кластер с Git.
Drift detection показывает расхождение; sync waves задают порядок.

- **CI** (GitHub Actions): lint, test, build image, scan, push.
- **CD** (Argo CD): синхронизирует кластер с Git.
- **Sync waves** — порядок (CRD → оператор → CR).
- **Drift detection** — Argo покажет расхождение.
- **Image update** — отдельный коммит/PR, не `latest`.
- **Secrets** — Sealed Secrets/External Secrets.
- **ApplicationSet** — много приложений/кластеров.

**Failure modes.**

- `prune` без review — удаление ресурсов.
- `selfHeal` затирает ручные изменения.
- `latest` тег — невоспроизводимо.
- Секреты в Git.

**Проверь себя.** Чем CI отличается от CD? Зачем sync waves? Что делает `prune`? Где хранить секреты?

**Источники:** [Argo CD Docs](https://argo-cd.readthedocs.io/),
[GitOps](https://opengitops.dev/).

### 3.9. Архитектура, trade-offs, ошибки

**Mental model.** GitHub Actions собирает образ; Git хранит манифесты; Argo CD синхронизирует
kind/EKS; оператор управляет `AppService`; Terraform — S3/IAM.

```text
GitHub Actions → image registry
       │
       ▼
Git repo (manifests/helm) ──► Argo CD ──► kind/EKS
                                           │
                                    Operator (CRD AppService)
                                     ├── Deployment
                                     ├── Service
                                     ├── ConfigMap
                                     └── HPA
Terraform ──► S3/IAM (LocalStack локально); EKS — вне этого проекта
```

| Решение | Плюсы | Минусы | Когда |
|---|---|---|---|
| Operator | автоматизация, CRD | сложность | платформа |
| Helm | шаблоны, версии | CRD-нюансы | упаковка |
| Terraform | IaC, план | state, drift | инфраструктура |
| Argo CD | GitOps, drift | ещё один компонент | CD |
| LocalStack | бесплатно | не AWS | обучение |

**Частые ошибки.**

- Контроллер хранит состояние в памяти.
- Reconcile не идемпотентен.
- Забыт finalizer.
- `cluster-admin` для оператора.
- CRD без схемы.
- Секреты в values/git.
- `terraform apply` без review plan.
- `latest` тег.
- CRD не обновляется при `helm upgrade`.

**Проверь себя.** Где граница Terraform/Argo CD? Почему оператор не заменяет Helm? Что выбрать:
Helm или Kustomize? Когда LocalStack недостаточно?

**Источники:** [Kubebuilder Book](https://book.kubebuilder.io/),
[Terraform Docs](https://developer.hashicorp.com/terraform/docs),
[Argo CD Docs](https://argo-cd.readthedocs.io/).

### 3.10. controller-runtime и GitOps: эксплуатационные детали

**Mental model.** Кэш/informer — оптимизация чтения, не источник истины. SSA — владение полями.
Conversion webhook — мост между версиями CRD. envtest — API-сервер без кластера.

**controller-runtime.** `MaxConcurrentReconciles`, `RequeueAfter`, `client.IgnoreNotFound`,
`observedGeneration`, conditions. Источник: [controller-runtime](https://pkg.go.dev/sigs.k8s.io/controller-runtime).

**SSA.** `client.Apply`, `client.FieldOwner`, `client.ForceOwnership`; `managedFields` показывает
владельцев. Источник: [Kubernetes SSA](https://kubernetes.io/docs/reference/using-api/server-side-apply/).

**CRD/webhooks.** `served`/`storage`/`conversion.strategy`; admission `failurePolicy`, `sideEffects`,
`admissionReviewVersions`; CEL. Источники:
[CRD Versioning](https://kubernetes.io/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definition-versioning/),
[Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/).

**Тесты.** `envtest` — API server/etcd без кластера; `fake client` — unit; kind — e2e.
Источник: [envtest](https://book.kubebuilder.io/reference/envtest.html).

**Terraform.** State lock, modules, plan, drift, import, moved; `use_lockfile` (1.10+).
Источник: [Terraform Docs](https://developer.hashicorp.com/terraform/docs).

**Argo CD.** `Application`/`ApplicationSet`, `syncPolicy`, sync waves, health checks, drift.
`selfHeal`/`prune` — осознанно. Источник: [Argo CD Docs](https://argo-cd.readthedocs.io/).

**Failure modes.**

- `RequeueAfter` не задан — status устаревает.
- `observedGeneration` не обновляется — status врёт.
- SSA `ForceOwnership` затирает чужое.
- Conversion webhook не настроен — старые версии не читаются.
- Webhook без TLS/`failurePolicy` — admission падает.
- Terraform state в git.
- Argo CD `prune` без review.

**Проверь себя.** Зачем `MaxConcurrentReconciles`? Что проверяет envtest? Когда нужен conversion
webhook? Почему `prune` опасен?

**Источники:** [controller-runtime](https://pkg.go.dev/sigs.k8s.io/controller-runtime),
[Kubebuilder Book](https://book.kubebuilder.io/),
[Terraform Docs](https://developer.hashicorp.com/terraform/docs),
[Argo CD Docs](https://argo-cd.readthedocs.io/).

## 4. План реализации

### M0. Окружение — 5 ч

- [ ] kind-кластер, kubebuilder scaffold.
- [ ] LocalStack для S3/IAM.
- [ ] Makefile: `kind-up`, `install`, `run`, `deploy`, `test`.
- [ ] Базовый CI.

**Acceptance:** `make kind-up && make install` ставит CRD; `kubectl get crd | grep appservices` её находит.

### M1. CRD и API — 7 ч

- [ ] Тип `AppService` с kubebuilder-маркерами.
- [ ] Валидация: image, replicas, port.
- [ ] Status conditions, printer columns.
- [ ] `make manifests`, `make generate`.

**Acceptance:** `kubectl apply` невалидного объекта отклоняется; `kubectl get apps` показывает Ready/Image.
Опционально: добавьте `v1beta1` → `v1` и conversion webhook.

### M2. Reconciler — 10 ч

- [ ] Deployment + Service + ConfigMap.
- [ ] ownerReferences, create-or-update, сравнение полей.
- [ ] Сравнить create-or-update и server-side apply (`client.FieldOwner`).
- [ ] S3 prefix/bucket через AWS SDK (LocalStack) как внешний ресурс.
- [ ] Finalizer: удалить S3 prefix и только потом снять finalizer.
- [ ] Status: Ready/Progressing/Degraded.
- [ ] Requeue при ошибках.

**Acceptance:** изменение `spec.replicas` приводит к масштабированию; удаление CR удаляет дочерние ресурсы
и S3 prefix; e2e проверяет, что prefix действительно исчез.

### M3. Webhooks и RBAC — 7 ч

- [ ] Validating webhook (image allow-list, immutable field).
- [ ] Mutating webhook (defaults).
- [ ] ServiceAccount + Role/ClusterRole по минимуму.
- [ ] Security context.

**Acceptance:** невалидный объект отклоняется с понятным сообщением; оператор не имеет лишних прав.

### M4. Helm + Terraform — 10 ч

- [ ] Helm-чарт оператора, values, CRD.
- [ ] Terraform-модули: bucket, IAM (LocalStack), kind namespace.
- [ ] Remote state: S3 + `use_lockfile = true` (Terraform 1.10+); DynamoDB-lock — легаси-вариант.
- [ ] `terraform plan` в CI, apply — вручную.

**Acceptance:** `helm upgrade --install` обновляет оператор; `terraform apply` создаёт bucket; plan читается.

### M5. GitOps и CI/CD — 8 ч

- [ ] Argo CD в kind, Application на репозиторий.
- [ ] GitHub Actions: lint, test, build, push.
- [ ] Sync waves: CRD → operator → CR.
- [ ] Drift demo: изменить ресурс вручную, Argo вернёт.

**Acceptance:** коммит в git приводит к деплою; drift обнаруживается.

### M6. Тесты и документация — 7 ч

- [ ] envtest для reconciler.
- [ ] e2e: создать CR, дождаться Ready, удалить.
- [ ] README: архитектура, деплой, отладка.
- [ ] Runbook: CrashLoop, webhook TLS, CRD not found.
- [ ] Mock-интервью.

**Acceptance:** e2e проходит в CI; runbook помогает диагностировать три типовых сбоя.

## 5. Definition of Done

- `make kind-up && make deploy` поднимает оператор и пример CR.
- Reconcile идемпотентен: повторный запуск не создаёт дублей.
- Finalizer удаляет S3 prefix; e2e проверяет, что после удаления CR внешний ресурс исчез.
- RBAC минимален; pod non-root.
- Helm-чарт и Terraform-модули проходят lint/plan.
- Argo CD синхронизирует git и ловит drift.
- e2e-тест создаёт, обновляет и удаляет CR.

## 6. Self-review и вопросы на интервью

- Почему reconcile должен быть идемпотентным?
- Чем level-triggered отличается от edge-triggered?
- Зачем finalizer и что будет, если его забыть?
- Как работает ownerReference?
- Что такое CRD и чем она отличается от ConfigMap?
- Как избежать конфликтов при update?
- Зачем leader election?
- Чем Terraform state отличается от git?
- Что такое drift и как его поймать?
- Когда оператор — оверинжиниринг?

## 7. Источники

- [Kubebuilder Book](https://book.kubebuilder.io/)
- [controller-runtime](https://pkg.go.dev/sigs.k8s.io/controller-runtime)
- [Kubernetes API Conventions](https://github.com/kubernetes/community/blob/master/contributors/devel/sig-architecture/api-conventions.md)
- [Kubernetes Docs](https://kubernetes.io/docs/) · [Helm Docs](https://helm.sh/docs/)
- [Terraform Docs](https://developer.hashicorp.com/terraform/docs) · [LocalStack](https://docs.localstack.cloud/)
- [Argo CD](https://argo-cd.readthedocs.io/) · [GitOps](https://opengitops.dev/)
- [kind](https://kind.sigs.k8s.io/)
