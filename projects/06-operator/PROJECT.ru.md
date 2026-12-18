# Проект 06 — Operator: Kubernetes, Terraform и GitOps

> Часть курса Middle Go. Миссия курса: [MISSION.md](../../MISSION.md).
> Бриф: [lesson 0006](../../lessons/0006-project-operator.html).
> **Уровень:** middle+ · **Время:** 54 h · **Предварительные требования:** проект 03 (K8s, Helm, Docker).
> **Стек:** Go 1.27 · controller-runtime · kind · Helm · Terraform · Argo CD · LocalStack.

## Скелет приложения

### 1. Обзор и рамки

Operator — это проект Kubernetes-оператора. Он управляет кастомным ресурсом `AppService` (spec: image/replicas/port; status: conditions) и идемпотентно согласует дочерние ресурсы (Deployment, Service, ConfigMap, HPA). Оператор запускается как Deployment в kind, использует controller-runtime (manager, cache, client, leader election) и упаковывается с помощью Helm. LocalStack предоставляет S3/IAM для внешнего ресурса, который удаляется финализатором. Следующие вехи добавляют валидирующие и мутирующие вебхуки, модули Terraform и GitOps на Argo CD.

Теория поддерживает вехи M0–M6:

- **M0 (окружение):** кластер kind, заготовка kubebuilder, LocalStack, Makefile, базовый CI.
- **M1 (CRD + API):** тип `AppService` с маркерами kubebuilder, валидация, условия статуса, колонки принтера, `make manifests`/`make generate`.
- **M2 (реконсилер):** согласование Deployment/Service/ConfigMap, ownerReferences, create-or-update против server-side apply, S3-префикс через AWS SDK (LocalStack), финализатор, статус Ready/Progressing/Degraded.
- **M3 (вебхуки + RBAC):** валидирующий вебхук (allow-list образов, неизменяемые поля), мутирующий вебхук (значения по умолчанию), минимальные ServiceAccount/Role/ClusterRole, security context для non-root.
- **M4 (Helm + Terraform):** Helm-чарт для оператора; модули Terraform (bucket, IAM через LocalStack); удалённое состояние в S3 + lockfile; `terraform plan` в CI.
- **M5 (GitOps + CI/CD):** Application в Argo CD, sync waves (CRD → оператор → CI), GitHub Actions lint/test/build/push, демонстрация дрейфа.
- **M6 (тесты + документация):** envtest-тесты реконсилера, e2e create/update/delete, README, runbook, mock interview.

Ключевые термины и ментальная модель:

- **Custom Resource (CR) / Custom Resource Definition (CRD):** `AppService` — это CR (желаемое состояние в `spec`, наблюдаемое состояние в `status`); CRD — его схема, зарегистрированная в API-сервере.
- **Цикл согласования (reconcile loop):** level-triggered, идемпотентный, без сохранения состояния. Контроллер читает текущее состояние, вычисляет желаемое, вносит минимальные изменения и обновляет `status`. Он никогда не помнит, что создал, — источник истины это API-сервер.
- **Идемпотентный reconcile:** тот же spec → никаких изменений; повторный reconcile ничего не делает, кроме обновления статуса.
- **ownerReferences + сборка мусора:** дочерние ресурсы (Deployment, Service, ConfigMap, HPA) содержат `ownerReferences`, указывающие на `AppService`; удаление CR приводит к сборке мусора дочерних ресурсов (с `blockOwnerDeletion`).
- **Финализатор:** финализатор не даёт полностью удалить CR, пока контроллер не очистит внешние ресурсы (S3-префикс); только после этого финализатор удаляется.
- **SSA (server-side apply):** `r.Patch(ctx, obj, client.Apply, client.FieldOwner(...))` позволяет нескольким контроллерам владеть разными полями; `managedFields` показывает владение полями.
- **Leader election:** активен только один экземпляр контроллера; блокировка `LeadelectionID` предотвращает split-brain.
- **Оптимистичная блокировка (optimistic concurrency):** `resourceVersion` при записи (409 при устаревшей версии → перечитать и повторить).

### 2. Текстовое объяснение принципа работы

**Регистрация CRD.** Манифест CRD `AppService` (`config/crd/bases/`) объявляет `spec` (image, replicas 1–10, port) и `status` (conditions: Ready/Progressing/Degraded, observedGeneration). `kubectl apply -f` или `make install` регистрирует его в API-сервере; после этого `kubectl get appservice` работает с колонками принтера (Ready/Image).

**Manager.** `cmd/main.go` создаёт controller-runtime manager: scheme (регистрирует `AppService`), cache (информеры для чтения), client (для записи), leader election, health-пробы и webhook-сервер (добавляется в M3). `mgr.Start(ctrl.SetupSignalHandler())` блокируется до SIGTERM/SIGINT.

**Реконсилер.** `AppServiceReconciler.Reconcile(ctx, req)`:
1. Получает `AppService` по namespaced name; если не найден → возвращает nil (уже удалён).
2. Сравнивает желаемое (из spec) с фактическим (существующие дочерние ресурсы); создаёт/обновляет Deployment, Service, ConfigMap с `ownerReferences`.
3. Обновляет условия статуса (Ready, когда дочерний Deployment сообщает о готовности; Progressing во время rolling-обновления; Degraded при ошибке), устанавливая `observedGeneration = spec.generation`.
4. Возвращает `reconcile.Result{RequeueAfter: ...}` для периодического обновления статуса или ошибку для повторной постановки в очередь с ограничением частоты.

**Внешний ресурс (M2+).** Финализатор создаёт S3-префикс/bucket через AWS SDK (LocalStack) при создании CR; при удалении он удаляет префикс и затем снимает финализатор, чтобы CR и дочерние ресурсы были собраны сборщиком мусора.

**SSA против create-or-update.** Реконсилер может использовать `client.FieldOwner("appservice-operator")` с server-side apply (несколько владельцев полей отслеживаются в `managedFields`) или традиционный цикл get → compare → update. SSA предпочтительнее, когда один и тот же объект затрагивают несколько контроллеров.

**Вебхуки (M3).** Валидирующий вебхук отклоняет недопустимые объекты (allow-list образов, неизменяемое `image` после создания) с понятными сообщениями. Мутирующий вебхук задаёт значения по умолчанию (port, labels, resources). Оба работают в поде оператора (TLS-сертификат от cert-manager или самоподписанный).

**RBAC.** ServiceAccount + Role/ClusterRole предоставляют доступ только к ресурсам, которыми управляет оператор (appservices, deployments, services, configmaps, hpas, events), — никогда не `cluster-admin`. Под работает от non-root с read-only root filesystem и сброшенными capabilities.

**Наблюдаемость.** Эндпоинт метрик `:8080` (controller-runtime `metricsserver`: количество reconcile, длительность, ошибки), health-проба `:8081`, структурированные логи с `request` (namespace/name), результатом `reconcile` и ошибкой.

**Корректная остановка.** `mgr.Start` обрабатывает SIGTERM/SIGINT через `ctrl.SetupSignalHandler()`: останавливает cache, клиентов, webhook-сервер; освобождает блокировку leader election; завершается с кодом 0.

### 3. Руководство по реализации

Реализуйте в следующем порядке:

1. **Окружение M0.** Кластер kind (`make kind-up`), заготовка kubebuilder (`kubebuilder init`, `kubebuilder create api`), LocalStack для S3/IAM, Makefile (`kind-up`, `install`, `run`, `deploy`, `test`), базовый CI. Проверка: `kubectl get crd | grep appservices` после установки.
2. **M1 CRD + API.** `api/v1/appservice_types.go` с маркерами kubebuilder (spec.image, spec.replicas 1–10, spec.port; status.conditions). Манифест CRD со схемой, status subresource, колонками принтера. `make manifests`, `make generate`. Проверка: `kubectl apply` недопустимого объекта отклоняется; `kubectl get apps` показывает Ready/Image.
3. **M2 Реконсилер.** Реконсилер создаёт/обновляет Deployment + Service + ConfigMap с ownerReferences; create-or-update и сравнение полей; server-side apply с `FieldOwner`. S3-префикс/bucket через AWS SDK (LocalStack) как внешний ресурс. Финализатор удаляет префикс, затем снимает финализатор. Статус Ready/Progressing/Degraded; повтор при ошибке. Проверка: изменение `spec.replicas` вызывает масштабирование; удаление CR удаляет дочерние ресурсы + S3-префикс.
4. **M3 Вебхуки + RBAC.** Валидирующий вебхук (allow-list образов, неизменяемое поле); мутирующий вебхук (значения по умолчанию); ServiceAccount + минимальные Role/ClusterRole; security context (non-root, read-only root FS, сброшенные capabilities). Проверка: недопустимый объект отклоняется с понятным сообщением; у оператора нет лишних прав.
5. **M4 Helm + Terraform.** Helm-чарт для оператора (Chart.yaml, values.yaml, templates, CRD). Модули Terraform: bucket, IAM (LocalStack), namespace для kind. Удалённое состояние в S3 + `use_lockfile = true` (Terraform 1.10+). `terraform plan` в CI. Проверка: `helm upgrade --install` обновляет оператор; `terraform apply` создаёт bucket.
6. **M5 GitOps + CI/CD.** Argo CD в kind; Application, указывающий на репозиторий; sync waves (CRD → оператор → CR). GitHub Actions: lint, test, build, push. Демонстрация дрейфа: ручное изменение → Argo откатывает. Проверка: git commit запускает деплой; дрейф обнаружен.
7. **M6 Тесты + документация.** envtest для реконсилера; e2e create → wait Ready → delete; README: архитектура, деплой, отладка; runbook: CrashLoop, webhook TLS, CRD not found; mock interview. Проверка: e2e проходит в CI; runbook диагностирует 3 типичные ошибки.

**Минимальный рабочий пример (реконсилер):**

```go
func (r *AppServiceReconciler) Reconcile(ctx context.Context, req ctrl.Request) (ctrl.Result, error) {
	log := log.FromContext(ctx)

	var appsv1 appsv1.AppService
	if err := r.Get(ctx, req.NamespacedName, &appsv1); err != nil {
		return ctrl.Result{}, client.IgnoreNotFound(err)
	}

	// Desired children from spec.
	dep := desiredDeployment(&appsv1)
	svc := desiredService(&appsv1)
	cm := desiredConfigMap(&appsv1)

	// Create or update children with ownerReferences.
	for _, obj := range []client.Object{dep, svc, cm} {
		if err := r.Patch(ctx, obj, client.Apply, client.FieldOwner("appservice-operator")); err != nil {
			return ctrl.Result{}, err
		}
	}

	// Status: Ready when child Deployment reports ready.
	appsv1.Status.Conditions = conditions(Ready, metav1.ConditionTrue, "Available", "deployment ready")
	appsv1.Status.ObservedGeneration = appsv1.Generation
	if err := r.Status().Patch(ctx, &appsv1, client.Merge); err != nil {
		return ctrl.Result{}, err
	}

	return ctrl.Result{RequeueAfter: 30 * time.Second}, nil
}
```

*Что делает:* согласует `AppService` → создаёт/обновляет дочерние ресурсы через SSA → обновляет статус; идемпотентен (повторные вызовы ничего не меняют, кроме обновления статуса).
*Где должен находиться:* `internal/controller/appservice_controller.go`.
*Как проверить после реализации:* `kubectl apply -f config/samples/` → `kubectl get appservice` показывает `Ready=True`; дочерние Deployment/Service/ConfigMap существуют.

### 4. Правила, контракты и требования корректности

| Правило / контракт | Что означает | Зачем нужно | Кто обеспечивает | Нарушено → | Проверка |
|---|---|---|---|---|---|
| Идемпотентный reconcile | Тот же spec → никаких изменений; повторный reconcile ничего не делает, кроме обновления статуса | Предотвратить дубликаты ресурсов | Реконсилер | Дубликаты Deployment | Повторный reconcile → нет новых ресурсов |
| ownerReferences + GC | Дочерние ресурсы содержат `ownerReferences` + `blockOwnerDeletion`, указывающие на CR | Дочерние ресурсы удаляются вместе с родителем | Kubernetes GC | Осиротевшие ресурсы после удаления CR | Удалить CR → Deployment/Service/ConfigMap исчезают |
| Финализатор | Финализатор блокирует удаление CR, пока не удалён внешний ресурс (S3-префикс); затем финализатор снимается | Очистка внешних ресурсов | Реконсилер + финализатор | Утечка S3-префикса | Удалить CR → префикс удалён → CR исчез |
| Leader election | Один активный контроллер через блокировку `LeadelectionID` | Избежать split-brain / дублирующих записей | controller-runtime | Два активных контроллера → конфликтующие записи | Масштабировать оператор до 2 → лидер только один |
| Оптимистичная блокировка | `resourceVersion` при записи; 409 при устаревшей версии → перечитать и повторить | Предотвращение потерянных обновлений | API-сервер | Устаревшая перезапись → ошибка 409 | Конкурентные обновления → одно повторяется |
| Минимальный RBAC | Role/ClusterRole только для ресурсов, которыми управляет оператор | Наименьшие привилегии | RBAC | `cluster-admin` → избыточные привилегии | `kubectl auth can-i` показывает ограниченные права |
| Non-root под | securityContext: runAsNonRoot, read-only root FS, сброшенные caps | Укрепление контейнера | Pod spec | Root-контейнер → риск побега | `kubectl get pod -o yaml` показывает non-root |
| Владение полями SSA | `client.FieldOwner(...)`; `managedFields` показывает владельцев | Несколько контроллеров могут совместно использовать объект | controller-runtime | Конфликты полей | `kubectl get -o yaml` показывает managedFields |
| observedGeneration статуса | Статус обновляется, только когда `observedGeneration` отстаёт от `generation` | Предотвратить устаревший статус | Реконсилер | Статус лжёт о generation | Reconcile дважды → статус согласован |
| Предикаты | Фильтруют события (игнорируют изменения только статуса) | Предотвратить reconcile-штормы | Контроллер watches | Цикл reconcile при изменении статуса | Обновление только статуса → нет reconcile |

### 5. Подводные камни, крайние случаи и режимы отказа

- **Неидемпотентный reconcile.** Создание Deployment без проверки его существования → дубликаты при каждом reconcile. *Профилактика:* create-or-update или SSA; сравнивать желаемое с фактическим. *Тест:* запустить reconcile дважды → один Deployment.
- **Забытый финализатор.** CR удалён, но финализатор остался → CR застревает в `Terminating`; утечка S3-префикса, если финализатор снят слишком рано. *Профилактика:* финализатор удаляет префикс, затем снимает сам себя. *Тест:* удалить CR → префикс исчез → CR полностью удалён.
- **Split-brain (два лидера).** Два экземпляра контроллера пишут одновременно → конфликтующие дочерние ресурсы. *Профилактика:* leader election через `LeadelectionID`. *Тест:* масштабировать до 2 реплик → пишет только один лидер.
- **Статус отстаёт от generation.** Обновление статуса без проверки `observedGeneration` → устаревший статус после изменения spec. *Профилактика:* установить `observedGeneration = generation`; обновлять статус только при отставании. *Тест:* изменить spec → статус `Progressing` → `Ready`.
- **Reconcile-шторм.** Отслеживание всех событий, включая изменения только статуса → бесконечные циклы reconcile. *Профилактика:* предикаты фильтруют изменения только статуса. *Тест:* обновление только статуса → reconcile не запускается.
- **Избыточные права RBAC.** `cluster-admin` или слишком широкая Role → риск безопасности. *Профилактика:* минимальная Role только для управляемых ресурсов; non-root под. *Тест:* `kubectl auth can-i` показывает ограниченные права; под работает от non-root.
- **Слишком разрешительная схема CRD.** Принимаются недопустимые `image`/replicas → ошибки во время выполнения. *Профилактика:* маркеры kubebuilder + валидации CEL + валидирующий вебхук (M3). *Тест:* `kubectl apply` недопустимого объекта отклоняется.
- **Webhook TLS.** Мутирующим/валидирующим вебхукам нужен TLS; истечение сертификата ломает admission. *Профилактика:* cert-manager или runbook по ротации. *Тест:* вебхук отклоняет недопустимый объект.
- **Устаревшая блокировка leader election.** После падения остаётся блокировка; новый лидер ждёт истечения lease. *Профилактика:* разумная длительность lease. *Тест:* убить лидера → новый лидер избирается в пределах lease.
- **Финализатор навсегда блокирует GC.** Удаление внешнего ресурса не удаётся → финализатор никогда не снимается → CR застревает. *Профилактика:* повторная попытка удаления префикса; обработка ошибок в финализаторе. *Тест:* LocalStack недоступен → финализатор повторяет попытки и не блокирует бесконечно.

### 6. Соответствие проверки и критериев приёмки

| Веха | Раздел теории, который её поддерживает | Конкретные проверки |
|---|---|---|
| M0 Окружение | §1 Обзор, §3 Реализация (M0), §4 Leader election/RBAC | `make kind-up && make install`; `kubectl get crd | grep appservices` находит CRD |
| M1 CRD + API | §1 CRD/CR, §2 Регистрация CRD, §4 Схема CRD | `kubectl apply` недопустимого объекта отклоняется; `kubectl get apps` показывает Ready/Image |
| M2 Реконсилер | §2 Реконсилер/внешний ресурс, §4 Идемпотентный reconcile/финализатор | изменение `spec.replicas` → масштабирование; удаление CR → дочерние ресурсы + S3-префикс удалены |
| M3 Вебхуки + RBAC | §2 Вебхуки/RBAC, §4 Минимальный RBAC/non-root | Недопустимый объект отклоняется с понятным сообщением; у оператора нет лишних прав |
| M4 Helm + Terraform | §2 SSA/manager, §4 Владение полями SSA | `helm upgrade --install` обновляет оператор; `terraform apply` создаёт bucket |
| M5 GitOps + CI/CD | §2 GitOps, §4 RBAC | Git commit запускает деплой; дрейф обнаружен и откачен |
| M6 Тесты + документация | §7 Покрытие тестами, §8 Дополнительные материалы | envtest + e2e проходят в CI; runbook диагностирует 3 ошибки |

### 7. Покрытие тестами и требования к их переписыванию

**Стратегия тестирования.** Каждый компонент скелета и каждая веха имеют соответствующие тесты. Тесты — часть критериев приёмки.

**Что тестировать и зачем:**

- **envtest-тесты реконсилера:** реальный бинарник API-сервера (envtest) — reconcile создаёт/обновляет дочерние ресурсы, обновляет статус, финализатор удаляет S3-префикс. *Зачем:* тесты против реального Kubernetes API без кластера.
- **Модульные тесты:** билдеры желаемых ресурсов (Deployment/Service/ConfigMap), логика условий, ownerReferences. *Зачем:* быстро и детерминированно.
- **Тесты вебхуков:** валидирующий/мутирующий вебхук принимает/отклоняет с понятными сообщениями. *Зачем:* корректность admission control.
- **e2e-тесты:** кластер kind — создать CR → дождаться Ready → обновить spec → удалить → проверить GC + исчезновение S3-префикса. *Зачем:* проверяет полный жизненный цикл оператора.
- **Негативные тесты:** недопустимый `image`, `replicas` вне 1–10, недопустимый объект → отклоняется вебхуком/CRD.
- **Тесты конкурентности:** два экземпляра оператора → лидер только один; `-race`.
- **Проверки наблюдаемости:** метрики (количество reconcile/длительность/ошибки) экспортируются; health-проба `:8081`; структурированные логи с `request` namespace/name.

**Рабочие примеры тестов:**

```go
// envtest: reconcile creates Deployment + Service + ConfigMap
func TestReconcileCreatesChildren(t *testing.T) {
	// create AppService via envtest client
	// wait for Deployment/Service/ConfigMap with ownerReferences
	// assert status Ready=True
}
```

*Запуск:* `go test -race -count=1 ./controllers/...` (при заданном `KUBEBUILDER_ASSETS` для envtest)

```go
// Finalizer: delete CR → S3 prefix deleted → CR gone
func TestFinalizerCleansExternalResource(t *testing.T) {
	// create CR with external resource
	// delete CR; wait for finalizer removal
	// assert S3 prefix gone and CR removed
}
```

*Запуск:* `go test -race -count=1 ./controllers/...`

**Тестовое окружение:** envtest (бинарники Kubernetes API server через `KUBEBUILDER_ASSETS`), LocalStack (testcontainers или реальный) для S3/IAM; kind для e2e; переменные окружения `POD_NAMESPACE`, `APP_SERVICE_IMAGE`, `LEADER_ELECTION_ID`; детерминированные проверки.

**Команды запуска:**

```bash
make test              # go test -race -count=1 ./...
make test-envtest      # go test -race -count=1 ./controllers/... (KUBEBUILDER_ASSETS set)
make test-race         # go test -race -count=1 ./...
make cover             # go test -coverprofile=coverage.out ./... && go tool cover -func=coverage.out
```

**Минимальное покрытие:** пакеты controller + webhook ≥ 70%. Покрытие доказывает, что строки выполнялись, а не корректность — сочетайте его с поведенческими проверками (особенно идемпотентности и работы финализатора).

### 8. Дополнительные полезные материалы

**Чек-лист перед закрытием вехи:**
- [ ] Все пункты критериев приёмки отмечены.
- [ ] Reconcile идемпотентен: повторный запуск → нет дубликатов.
- [ ] Финализатор удаляет S3-префикс; e2e проверяет, что внешний ресурс исчез.
- [ ] RBAC минимальный; под non-root.
- [ ] Helm-чарт и модули Terraform проходят lint/plan.
- [ ] Argo CD синхронизирует git и обнаруживает дрейф.
- [ ] envtest + e2e проходят в CI.

**Советы и инструменты для отладки:**
- `kubectl get crd | grep appservices` — проверить, что CRD зарегистрирован.
- `kubectl get appservice -o yaml` — посмотреть spec/status/conditions/managedFields.
- `kubectl logs deployment/operator` — структурированные логи reconcile с `request` namespace/name.
- `kubectl describe appservice <name>` — события и переходы статуса.
- `kubectl get events -n <ns>` — события контроллера при переходах reconcile.
- `helm template operator charts/operator -f values-local.yaml` — проверить рендер чарта.
- `kubectl auth can-i` — проверить права RBAC.
- `go test -race -v ./controllers/...` — envtest с детектором гонок.

**Соображения для продакшена и компромиссы:**
- SSA против create-or-update: SSA лучше, когда объект совместно используют несколько контроллеров; create-or-update проще для единственного владельца.
- Кэш в памяти (controller-runtime) даёт быстрые чтения, но является eventually consistent; записи напрямую идут в API-сервер.
- Leader election предотвращает split-brain, но добавляет накладные расходы на lease; это приемлемо для развёртывания с одним оператором.
- Предикаты предотвращают reconcile-штормы, но должны быть тщательно настроены, чтобы не пропускать реальные изменения.

**Вопросы для самопроверки:**
1. В чём разница между CR и CRD?
2. Почему цикл reconcile является level-triggered и не хранит состояния?
3. Как финализатор гарантирует, что S3-префикс удалён до удаления CR?
4. От чего защищает `observedGeneration`?
5. Зачем под работает от non-root с минимальным RBAC?

**Опциональные расширения:** вебхук конвертации CRD (v1→v1beta1), ApplicationSet (мультикластерность), cert-manager для TLS вебхуков, policy-движки (OPA/Kyverno), мультитенантность (разграничение по namespace).

**Авторитетные источники:** документация Kubernetes (CRD, controller-runtime, ownerReferences, финализаторы), руководство controller-runtime, документация kubebuilder, документация Helm, Terraform provider Kubernetes, документация Argo CD.

### 9. Темы для углублённого изучения

- **Cross-plane / Composite Resources:** построение платформенных API более высокого уровня поверх CRD.
- **Федерация / мультикластерность:** управление кластерами из control plane (проект 06 — основа).
- **Policy-движки (OPA/Kyverno):** admission control за пределами вебхуков.
- **Продвинутый GitOps:** ApplicationSet, sync waves, self-heal против ручной синхронизации.
- **Интеграция с service mesh:** сайдкары Envoy/Linkerd для workload'ов, которыми управляет оператор.
- **Возможности Operator SDK:** upgrade-чарты, метрики, профилирование, продвинутый leader election.
- **Кастомный планировщик / admission-плагины:** выход за рамки операторов для размещения workload'ов.

---

## Бизнес-логика, правила и контракты

### Доменная модель, сущности, поля, связи, инварианты

**Spec CR AppService:**
- `image` (string, required) — образ контейнера.
- `replicas` (integer, required, minimum 1, maximum 10) — желаемое число реплик.
- `port` (integer, default 8080) — порт контейнера.

**Status CR AppService:**
- массив `conditions`: `{type, status, reason, message, lastTransitionTime, observedGeneration}` — `Ready`, `Progressing`, `Degraded`.
- `observedGeneration` — поколение spec, последним обработанное контроллером.

**Дочерние ресурсы, принадлежащие оператору через `ownerReferences`:** Deployment, Service, ConfigMap, HPA. Удаление `AppService` приводит к сборке мусора дочерних ресурсов.

**Внешний ресурс (M2+):** S3-префикс/bucket через AWS SDK (LocalStack), создаваемый и удаляемый финализатором.

Инвариант: reconcile идемпотентен — повторный вызов с тем же spec ничего не меняет; статус обновляется только когда `observedGeneration` отстаёт от `generation`.

### Основные сценарии и переходы состояний

- Пользователь создаёт `AppService` → контроллер создаёт Deployment/Service/ConfigMap → статус `Ready=True`, когда дочерний Deployment сообщает о готовности.
- Пользователь меняет `spec.replicas` → контроллер обновляет Deployment → статус `Progressing` → `Ready`.
- Пользователь удаляет `AppService` → устанавливается deletionTimestamp → запускается финализатор (удаление S3-префикса) → финализатор снимается → CR и дочерние ресурсы собираются сборщиком мусора.
- Ошибка reconcile → controller-runtime повторно ставит в очередь с ограничением частоты; успех → `RequeueAfter` для периодического обновления статуса.

### Изоляция арендаторов, аутентификация, авторизация и правила владения

- RBAC: ServiceAccount + Role/ClusterRole с **минимальными правами** (только ресурсы, которыми управляет оператор: apps, deployments, services, configmaps, hpas, events; без `cluster-admin`).
- Оператор не выдаёт себя за пользователей; он действует от имени владельца CR.
- `ownerReferences` + `blockOwnerDeletion` гарантируют, что дочерние ресурсы удаляются вместе с родителем.

### Правила валидации и крайние случаи

- Схема CRD валидирует `image` (string), `replicas` (1–10), `port` (integer).
- Валидирующий вебхук (M3): allow-list образов; неизменяемые поля (например, `image` нельзя изменить после создания).
- Мутирующий вебхук (M3): задаёт значения по умолчанию (port, labels, resources).
- Выражения CEL (`x-kubernetes-validations`) покрывают часть валидации без вебхука.
- Конфликт (409) при обновлении: объект изменился между чтением и записью → перечитать и повторить (controller-runtime делает это через обновление кэша).
- `observedGeneration` не даёт статусу лгать при повторных reconcile.

### Контракты API, базы данных, событий и обмена сообщениями

**Kubernetes API (это и есть «база данных»):**
- CR `appServices.platform.example.com` — spec (желаемое) / status (наблюдаемое).
- `Deployment`, `Service`, `ConfigMap`, `HorizontalPodAutoscaler` — дочерние ресурсы.
- `Event` — контроллер публикует события при переходах reconcile.

**gRPC/HTTP:** нет (оператор — это Kubernetes-контроллер, а не сетевой сервис). Manager отдаёт метрики/health на localhost-портах.

**SSA (server-side apply):** `r.Patch(ctx, obj, client.Apply, client.FieldOwner("appservice-operator"))`; `client.ForceOwnership` только если нужно. `managedFields` показывает владельцев полей.

### Правила идемпотентности, повторы, таймауты

- Reconcile **идемпотентен**: то же состояние → никаких изменений.
- Ошибка → вернуть `error` → controller-runtime повторно ставит в очередь с ограничением частоты (экспоненциальная задержка).
- Успех → `RequeueAfter` для периодического reconciliation (актуальность статуса).
- Никакого состояния в памяти: источник истины — API-сервер; контроллер никогда не помнит, что он создал.

### Границы транзакций, блокировки, уровень изоляции, консистентность

- Транзакций БД нет. Консистентность через Kubernetes: оптимистичная блокировка по `resourceVersion` (409 при устаревшей записи), `observedGeneration` для актуальности статуса, leader election (`LeaderElectionID`) чтобы избежать двух активных контроллеров.
- Предикаты фильтруют события (игнорируют изменения только статуса), чтобы предотвратить reconcile-штормы.

### Контракты наблюдаемости

- Эндпоинт метрик (`:8080`) через controller-runtime `metricsserver`: количество reconcile, длительность, ошибки.
- Health-проба (`:8081`).
- Логи: структурированные, с `request` (namespace/name), результатом `reconcile`, ошибкой.
- OTel в MVP не требуется (достаточно метрик + логов).

### Правила работы с деньгами, временем и точностью

Не применимо (денег нет).

### Явные пункты вне рамок и не-цели

- Нет PostgreSQL, Kafka, Redis, ClickHouse.
- Нет бизнес-API на gRPC/HTTP.
- Нет мультикластерности (ApplicationSet упомянут как вне рамок).
- Нет вебхука конвертации CRD в MVP (одна версия `v1`).
- Нет продакшен-облака (только kind/LocalStack; EKS упомянут как вне рамок).

---

## Критерии приёмки

### M0. Окружение — 5 h

- [ ] Кластер kind и заготовка kubebuilder.
- [ ] LocalStack для S3/IAM.
- [ ] Makefile: `kind-up`, `install`, `run`, `deploy`, `test`.
- [ ] Базовый CI.
- [ ] **Проверка:** `make kind-up && make install` устанавливает CRD; `kubectl get crd | grep appservices` находит его.

### M1. CRD и API — 7 h

- [ ] Тип `AppService` с маркерами kubebuilder.
- [ ] Валидация: image, replicas, port.
- [ ] Условия статуса и колонки принтера.
- [ ] `make manifests`, `make generate`.
- [ ] **Проверка:** `kubectl apply` недопустимого объекта отклоняется; `kubectl get apps` показывает Ready/Image.
- Опционально: добавить `v1beta1` → `v1` и вебхук конвертации.

### M2. Реконсилер — 10 h

- [ ] Deployment + Service + ConfigMap.
- [ ] ownerReferences, create-or-update, сравнение полей.
- [ ] Сравнить create-or-update и server-side apply (`client.FieldOwner`).
- [ ] S3-префикс/bucket через AWS SDK (LocalStack) как внешний ресурс.
- [ ] Финализатор: удалить S3-префикс и только затем снять финализатор.
- [ ] Статус: Ready/Progressing/Degraded.
- [ ] Повтор при ошибках.
- [ ] **Проверка:** изменение `spec.replicas` запускает масштабирование; удаление CR удаляет дочерние ресурсы и S3-префикс; e2e проверяет, что префикс действительно исчез.

### M3. Вебхуки и RBAC — 7 h

- [ ] Валидирующий вебхук (allow-list образов, неизменяемое поле).
- [ ] Мутирующий вебхук (значения по умолчанию).
- [ ] ServiceAccount + Role/ClusterRole с минимальными правами.
- [ ] Security context (non-root, read-only root FS, сброшенные capabilities).
- [ ] **Проверка:** недопустимый объект отклоняется с понятным сообщением; у оператора нет лишних прав.

### M4. Helm + Terraform — 10 h

- [ ] Helm-чарт для оператора, values, CRD.
- [ ] Модули Terraform: bucket, IAM (LocalStack), namespace для kind.
- [ ] Удалённое состояние: S3 + `use_lockfile = true` (Terraform 1.10+); блокировка через DynamoDB — устаревший подход.
- [ ] `terraform plan` в CI, apply вручную.
- [ ] **Проверка:** `helm upgrade --install` обновляет оператор; `terraform apply` создаёт bucket; план читаем.

### M5. GitOps и CI/CD — 8 h

- [ ] Argo CD в kind, Application, указывающий на репозиторий.
- [ ] GitHub Actions: lint, test, build, push.
- [ ] Sync waves: CRD → оператор → CR.
- [ ] Демонстрация дрейфа: вручную изменить ресурс, и Argo его откатывает.
- [ ] **Проверка:** коммит в git запускает деплой; дрейф обнаружен.

### M6. Тесты и документация — 7 h

- [ ] envtest для реконсилера.
- [ ] e2e: создать CR, дождаться Ready, удалить его.
- [ ] README: архитектура, деплой, отладка.
- [ ] Runbook: CrashLoop, webhook TLS, CRD not found.
- [ ] Mock interview.
- [ ] **Проверка:** e2e проходит в CI; runbook помогает диагностировать три типичные ошибки.

### Definition of Done

- [ ] `make kind-up && make deploy` поднимает оператор и пример CR.
- [ ] Reconcile идемпотентен: повторный запуск не создаёт дубликатов.
- [ ] Финализатор удаляет S3-префикс; e2e проверяет, что после удаления CR внешний ресурс исчез.
- [ ] RBAC минимальный; под non-root.
- [ ] Helm-чарт и модули Terraform проходят lint/plan.
- [ ] Argo CD синхронизирует git и обнаруживает дрейф.
- [ ] e2e-тест создаёт, обновляет и удаляет CR.
