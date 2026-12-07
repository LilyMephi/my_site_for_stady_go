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
> и кнопкой «скопировать код». Markdown ниже остаётся каноническим исходником.

### 3.1. Control loop: reconcile как образ мышления

Kubernetes — набор контроллеров, каждый из которых сравнивает **spec** (желаемое) с фактическим состоянием
дочерних объектов в API и записывает результат в **status**. Цикл level-triggered: контроллер получает событие,
но принимает решение по текущему состоянию, а не по диффу события.

Следствия:

- Reconcile должен быть **идемпотентным**: повторный вызов при том же состоянии ничего не меняет.
- Не храните состояние в памяти контроллера; источник истины — API-сервер.
- Ошибка → вернуть `error`: controller-runtime сделает rate-limited requeue. Успех → `RequeueAfter` для
  периодической сверки.
- Не делайте «умный» контроллер, который помнит, что уже создал. Спрашивайте кластер.

### 3.2. CRD: схема, версии, status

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

Правила:

- Схема обязательна: без неё API-сервер не валидирует объект.
- `status` — отдельный subresource; контроллер обновляет его, пользователь не меняет.
- Версионируйте (`v1`, `v1beta1`); для миграции — conversion webhook.
- `additionalPrinterColumns` делает `kubectl get` полезным.
- Не кладите в CRD секреты в открытом виде.

### 3.3. controller-runtime: manager, cache, client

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

- **Manager** держит cache/informers, client, leader election, health probes.
- **Client** читает из кэша, пишет в API-сервер. После записи кэш может быть не сразу обновлён — учитывайте.
- **Predicates** фильтруют события (например, игнорировать status-only изменения).
- **Leader election** обязателен, если реплик больше одной.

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

### 3.4. Идемпотентность, конфликты, finalizers

- **Create-or-update**: `Get` → если `NotFound`, `Create`; иначе сравнить и `Update` только при отличии.
- **Server-side apply** уменьшает конфликты, но требует field manager:
  `r.Patch(ctx, obj, client.Apply, client.FieldOwner("appservice-operator"))`. При необходимости добавьте
  `client.ForceOwnership`.
- **Conflict (409)**: объект изменился между чтением и записью; перечитайте и повторите.
- **Finalizer** — маркер, который не даёт удалить объект, пока контроллер не сделает cleanup (удалить внешние
  ресурсы, снять DNS, закрыть счёт). Удаляйте finalizer только после успешного cleanup.
- **ownerReferences** — сборка мусора: удалили `AppService` → Kubernetes удалит дочерние Deployment/Service.
- **Status conditions**: `Ready`, `Progressing`, `Degraded` с `reason`, `message`, `lastTransitionTime`.

Частая ошибка: создать Deployment и на каждом reconcile перезаписывать его, ломая HPA или ручные изменения.
Сравнивайте только управляемые поля.

### 3.5. Webhooks и RBAC

- **Validating webhook** — отклонить то, что не выразить схемой: например, image только из allow-list
  registry или запрет менять immutable-поле после создания.
- **Mutating webhook** — проставить defaults (порт, labels, ресурсы).
- Webhook требует TLS-сертификат; в курсе — cert-manager или самоподписанный с rotator.
- **RBAC**: ServiceAccount оператору, Role/ClusterRole только на нужные ресурсы. Не давайте `cluster-admin`.
- **Security context**: non-root, read-only root FS, dropped capabilities.

### 3.6. Helm: упаковка оператора

Чарт оператора содержит Deployment, ServiceAccount, RBAC, CRD (или CRD отдельно), webhook-конфигурацию.
`values.yaml` — образ, replicas, resources, leader election. `helm lint` и `helm template` в CI.
CRD обновляйте осторожно: `helm upgrade` не всегда обновляет CRD, часто нужен отдельный шаг.

### 3.7. Terraform: инфраструктура как код

- **Provider** — плагин к API (AWS, Kubernetes, Helm).
- **State** — сопоставление ресурсов Terraform с реальными объектами. Храните в S3; с Terraform 1.10+
  используйте нативный lock `use_lockfile = true`. DynamoDB-lock — легаси-вариант, упомяните как альтернативу.
- **Module** — переиспользуемый набор ресурсов с input/output.
- **Plan** — что изменится; **Apply** — применить. Всегда читайте plan.
- **Drift** — реальность разошлась со state; `terraform plan` покажет.
- **Import** — добавить существующий ресурс в state.
- **Workspaces** — окружения (dev/staging/prod) с разными state.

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

Локально: LocalStack для S3/IAM, kind для Kubernetes. Помните: LocalStack — не AWS; различия фиксируйте в README.

### 3.8. GitOps и CI/CD

- **CI** (GitHub Actions): lint, test, build image, scan, push.
- **CD** (Argo CD): синхронизирует кластер с git-репозиторием. Желаемое состояние — в git, а не в `kubectl`.
- **Sync waves** — порядок применения (CRD → оператор → CR).
- **Drift detection** — Argo покажет расхождение.
- **Image update** — отдельный коммит/PR, а не `latest` тег.
- **Secrets** — Sealed Secrets/External Secrets, не в git.

### 3.9. Архитектура, trade-offs, ошибки

```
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

Частые ошибки:

- Контроллер хранит состояние в памяти.
- Reconcile не идемпотентен: каждый раз создаёт новый ресурс.
- Забыт finalizer → внешние ресурсы утекают.
- `cluster-admin` для оператора.
- CRD без схемы.
- Секреты в values/git.
- `terraform apply` без review plan.
- `latest` тег образа.
- CRD не обновляется при `helm upgrade`.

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
