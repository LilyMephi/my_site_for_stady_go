# Project 06 — Operator: Kubernetes, Terraform, and GitOps

> Part of the Middle Go course. Course mission: [MISSION.md](../../MISSION.md).
> Briefing: [lesson 0006](../../lessons/0006-project-operator.html).
> **Level:** middle+ · **Time:** 50–60 h · **Prerequisites:** project 03 (K8s, Helm, Docker).
> **Stack:** Go 1.27 · controller-runtime · kind · Helm · Terraform · Argo CD · LocalStack.

## Application Skeleton

### 1. Overview and Scope

Operator is a Kubernetes operator project. It manages a custom resource `AppService` (spec: image/replicas/port; status: conditions) and reconciles child resources (Deployment, Service, ConfigMap, HPA) idempotently. The operator runs as a Deployment in kind, uses controller-runtime (manager, cache, client, leader election), and is packaged with Helm. LocalStack provides S3/IAM for an external resource deleted by the finalizer. Later milestones add validating/mutating webhooks, Terraform modules, and Argo CD GitOps.

The theory supports milestones M0–M6:

- **M0 (environment):** kind cluster, kubebuilder scaffold, LocalStack, Makefile, basic CI.
- **M1 (CRD + API):** `AppService` type with kubebuilder markers, validation, status conditions, printer columns, `make manifests`/`make generate`.
- **M2 (reconciler):** Deployment/Service/ConfigMap reconciliation, ownerReferences, create-or-update vs server-side apply, S3 prefix via AWS SDK (LocalStack), finalizer, status Ready/Progressing/Degraded.
- **M3 (webhooks + RBAC):** validating webhook (image allow-list, immutable fields), mutating webhook (defaults), minimal ServiceAccount/Role/ClusterRole, non-root security context.
- **M4 (Helm + Terraform):** Helm chart for the operator; Terraform modules (bucket, IAM via LocalStack); remote state S3 + lockfile; `terraform plan` in CI.
- **M5 (GitOps + CI/CD):** Argo CD Application, sync waves (CRD → operator → CI), GitHub Actions lint/test/build/push, drift demo.
- **M6 (tests + docs):** envtest reconciler tests, e2e create/update/delete, README, runbook, mock interview.

Key terms and mental model:

- **Custom Resource (CR) / Custom Resource Definition (CRD):** `AppService` is the CR (desired state in `spec`, observed state in `status`); the CRD is its schema registered with the API server.
- **Reconcile loop:** level-triggered, idempotent, stateless. The controller reads the current state, computes the desired state, makes the minimum changes, and updates `status`. It never remembers what it created — the API server is the source of truth.
- **Idempotent reconcile:** same spec → no changes; repeated reconcile is a no-op except status refresh.
- **ownerReferences + garbage collection:** child resources (Deployment, Service, ConfigMap, HPA) carry `ownerReferences` pointing to the `AppService`; deleting the CR garbage-collects children (with `blockOwnerDeletion`).
- **Finalizer:** a finalizer keeps the CR from being fully deleted until the controller cleans up external resources (S3 prefix); only then is the finalizer removed.
- **SSA (server-side apply):** `r.Patch(ctx, obj, client.Apply, client.FieldOwner(...))` lets multiple controllers own different fields; `managedFields` shows field ownership.
- **Leader election:** only one controller instance is active; `LeadelectionID` lock prevents split-brain.
- **Optimistic concurrency:** `resourceVersion` on writes (409 on stale → re-read and retry).

### 2. Textual Explanation of How It Works

**CRD registration.** The `AppService` CRD manifest (`config/crd/bases/`) declares `spec` (image, replicas 1–10, port) and `status` (conditions: Ready/Progressing/Degraded, observedGeneration). `kubectl apply -f` or `make install` registers it with the API server; `kubectl get appservice` then works with printer columns (Ready/Image).

**The manager.** `cmd/main.go` builds a controller-runtime manager: scheme (registers `AppService`), cache (informers for reads), client (writes), leader election, health probes, and webhook server (added in M3). `mgr.Start(ctrl.SetupSignalHandler())` blocks until SIGTERM/SIGINT.

**The reconciler.** `AppServiceReconciler.Reconcile(ctx, req)`:
1. Get the `AppService` by namespaced name; if not found → return nil (already deleted).
2. Compare desired (from spec) vs actual (existing child resources); create/update Deployment, Service, ConfigMap with `ownerReferences`.
3. Update status conditions (Ready when the child Deployment reports ready; Progressing while rolling; Degraded on error), setting `observedGeneration = spec.generation`.
4. Return `reconcile.Result{RequeueAfter: ...}` for periodic status refresh, or an error for rate-limited requeue.

**External resource (M2+).** The finalizer creates an S3 prefix/bucket via AWS SDK (LocalStack) when the CR is created; on deletion, it deletes the prefix, then removes the finalizer so the CR and children are garbage-collected.

**SSA vs create-or-update.** The reconciler can use `client.FieldOwner("appservice-operator")` with server-side apply (multiple field owners tracked in `managedFields`) or a traditional get → compare → update loop. SSA is preferred when several controllers touch the same object.

**Webhooks (M3).** A validating webhook rejects invalid objects (image allow-list, immutable `image` after creation) with clear messages. A mutating webhook sets defaults (port, labels, resources). Both run in the operator pod (TLS cert from cert-manager or self-signed).

**RBAC.** A ServiceAccount + Role/ClusterRole grant only the resources the operator manages (appservices, deployments, services, configmaps, hpas, events) — never `cluster-admin`. The pod runs non-root with a read-only root filesystem and dropped capabilities.

**Observability.** Metrics endpoint `:8080` (controller-runtime `metricsserver`: reconcile count, duration, errors), health probe `:8081`, structured logs with `request` (namespace/name), `reconcile` result, and error.

**Graceful shutdown.** `mgr.Start` handles SIGTERM/SIGINT via `ctrl.SetupSignalHandler()`: stops cache, clients, webhook server; releases leader election lock; exit 0.

### 3. Implementation Guide

Implement in this order:

1. **M0 environment.** kind cluster (`make kind-up`), kubebuilder scaffold (`kubebuilder init`, `kubebuilder create api`), LocalStack for S3/IAM, Makefile (`kind-up`, `install`, `run`, `deploy`, `test`), basic CI. Verify: `kubectl get crd | grep appservices` after install.
2. **M1 CRD + API.** `api/v1/appservice_types.go` with kubebuilder markers (spec.image, spec.replicas 1–10, spec.port; status.conditions). CRD manifest with schema, status subresource, printer columns. `make manifests`, `make generate`. Verify: `kubectl apply` of invalid object rejected; `kubectl get apps` shows Ready/Image.
3. **M2 reconciler.** Reconciler creates/updates Deployment + Service + ConfigMap with ownerReferences; create-or-update and field comparison; server-side apply with `FieldOwner`. S3 prefix/bucket via AWS SDK (LocalStack) as external resource. Finalizer deletes the prefix, then removes the finalizer. Status Ready/Progressing/Degraded; error requeue. Verify: changing `spec.replicas` triggers scaling; deleting the CR deletes children + S3 prefix.
4. **M3 webhooks + RBAC.** Validating webhook (image allow-list, immutable field); mutating webhook (defaults); ServiceAccount + minimal Role/ClusterRole; security context (non-root, read-only root FS, dropped capabilities). Verify: invalid object rejected with clear message; operator has no extra permissions.
5. **M4 Helm + Terraform.** Helm chart for operator (Chart.yaml, values.yaml, templates, CRD). Terraform modules: bucket, IAM (LocalStack), kind namespace. Remote state S3 + `use_lockfile = true` (Terraform 1.10+). `terraform plan` in CI. Verify: `helm upgrade --install` updates operator; `terraform apply` creates bucket.
6. **M5 GitOps + CI/CD.** Argo CD in kind; Application pointing to the repo; sync waves (CRD → operator → CR). GitHub Actions: lint, test, build, push. Drift demo: manual change → Argo reverts. Verify: git commit triggers deploy; drift detected.
7. **M6 tests + docs.** envtest for reconciler; e2e create → wait Ready → delete; README: architecture, deployment, debugging; runbook: CrashLoop, webhook TLS, CRD not found; mock interview. Verify: e2e passes in CI; runbook diagnoses 3 typical failures.

**Minimal runnable example (reconciler):**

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

*What it does:* reconciles `AppService` → creates/updates children via SSA → updates status; idempotent (repeated calls change nothing except status refresh).
*Where it belongs:* `internal/controller/appservice_controller.go`.
*Verify after implementing:* `kubectl apply -f config/samples/` → `kubectl get appservice` shows `Ready=True`; child Deployment/Service/ConfigMap exist.

### 4. Rules, Contracts, and Correctness Requirements

| Rule / contract | What it means | Why it exists | Who enforces it | Violated → | Verification |
|---|---|---|---|---|---|
| Idempotent reconcile | Same spec → no changes; repeated reconcile is a no-op except status refresh | Prevent duplicate resources | Reconciler | Duplicate Deployments | Repeated reconcile → no new resources |
| ownerReferences + GC | Children carry `ownerReferences` + `blockOwnerDeletion` pointing to the CR | Children deleted with parent | Kubernetes GC | Orphaned resources after CR delete | Delete CR → Deployment/Service/ConfigMap gone |
| Finalizer | Finalizer blocks CR deletion until external resource (S3 prefix) removed; then finalizer removed | Clean up external resources | Reconciler + finalizer | S3 prefix leaked | Delete CR → prefix deleted → CR gone |
| Leader election | One active controller via `LeadelectionID` lock | Avoid split-brain / duplicate writes | controller-runtime | Two active controllers → conflicting writes | Scale operator to 2 → only one leader |
| Optimistic concurrency | `resourceVersion` on writes; 409 on stale → re-read and retry | Lost-update prevention | API server | Stale overwrite → 409 error | Concurrent updates → one retries |
| Minimal RBAC | Role/ClusterRole only for resources the operator manages | Least privilege | RBAC | `cluster-admin` → over-privileged | `kubectl auth can-i` shows limited perms |
| Non-root pod | securityContext: runAsNonRoot, read-only root FS, dropped caps | Container hardening | Pod spec | Root container → escape risk | `kubectl get pod -o yaml` shows non-root |
| SSA field ownership | `client.FieldOwner(...)`; `managedFields` shows owners | Multiple controllers can share an object | controller-runtime | Field conflicts | `kubectl get -o yaml` shows managedFields |
| Status observedGeneration | Status updated only when `observedGeneration` lags `generation` | Prevent stale status | Reconciler | Status lies about generation | Reconcile twice → status consistent |
| Predicates | Filter events (ignore status-only changes) | Prevent reconcile storms | Controller watches | Reconcile loop on status changes | Status-only update → no reconcile |

### 5. Pitfalls, Edge Cases, and Failure Modes

- **Non-idempotent reconcile.** Creating a Deployment without checking if it exists → duplicates on every reconcile. *Prevention:* create-or-update or SSA; compare desired vs actual. *Test:* run reconcile twice → one Deployment.
- **Forgotten finalizer.** CR deleted but finalizer remains → CR stuck in `Terminating`; S3 prefix leaked if finalizer removed too early. *Prevention:* finalizer deletes prefix, then removes itself. *Test:* delete CR → prefix gone → CR fully removed.
- **Split-brain (two leaders).** Two controller instances both write → conflicting child resources. *Prevention:* leader election via `LeadelectionID`. *Test:* scale to 2 replicas → only one leader writes.
- **Status lags generation.** Updating status without checking `observedGeneration` → stale status after a spec change. *Prevention:* set `observedGeneration = generation`; only update status when lagging. *Test:* change spec → status `Progressing` → `Ready`.
- **Reconcile storm.** Watching all events including status-only changes → infinite reconcile loops. *Prevention:* predicates filter status-only changes. *Test:* status-only update → no reconcile triggered.
- **RBAC over-permission.** `cluster-admin` or overly broad Role → security risk. *Prevention:* minimal Role for managed resources only; non-root pod. *Test:* `kubectl auth can-i` limited; pod runs non-root.
- **CRD schema too permissive.** Invalid `image`/replicas accepted → runtime errors. *Prevention:* kubebuilder markers + CEL validations + validating webhook (M3). *Test:* `kubectl apply` invalid object rejected.
- **Webhook TLS.** Mutating/validating webhooks need TLS; cert expiration breaks admission. *Prevention:* cert-manager or rotation runbook. *Test:* webhook rejects invalid object.
- **Leader election lock stale.** Crash leaves lock; new leader waits for lease timeout. *Prevention:* reasonable lease duration. *Test:* kill leader → new leader elected within lease.
- **Finalizer blocks GC forever.** External resource deletion fails → finalizer never removed → CR stuck. *Prevention:* retry prefix deletion; error handling in finalizer. *Test:* LocalStack down → finalizer retries, doesn't block indefinitely.

### 6. Verification and Acceptance Mapping

| Milestone | Theory section that supports it | Concrete checks |
|---|---|---|
| M0 Environment | §1 Overview, §3 Implementation (M0), §4 Leader election/RBAC | `make kind-up && make install`; `kubectl get crd | grep appservices` finds it |
| M1 CRD + API | §1 CRD/CR, §2 CRD registration, §4 CRD schema | `kubectl apply` invalid object rejected; `kubectl get apps` shows Ready/Image |
| M2 Reconciler | §2 Reconciler/external resource, §4 Idempotent/finalizer | `spec.replicas` change → scaling; delete CR → children + S3 prefix deleted |
| M3 Webhooks + RBAC | §2 Webhooks/RBAC, §4 Minimal RBAC/non-root | Invalid object rejected with clear message; operator has no extra permissions |
| M4 Helm + Terraform | §2 SSA/manager, §4 SSA field ownership | `helm upgrade --install` updates operator; `terraform apply` creates bucket |
| M5 GitOps + CI/CD | §2 GitOps, §4 RBAC | Git commit triggers deploy; drift detected and reverted |
| M6 Tests + docs | §7 Test Coverage, §8 Additional material | envtest + e2e pass in CI; runbook diagnoses 3 failures |

### 7. Test Coverage and Test Rewrite Requirements

**Test strategy.** Every skeleton component and milestone has corresponding tests. Tests are part of acceptance.

**What to test and why:**

- **envtest reconciler tests:** real API server binary (envtest) — reconcile creates/updates children, updates status, finalizer deletes S3 prefix. *Why:* tests against a real Kubernetes API without a cluster.
- **Unit tests:** desired-resource builders (Deployment/Service/ConfigMap), condition logic, ownerReferences. *Why:* fast, deterministic.
- **Webhook tests:** validating/mutating webhook accept/reject with clear messages. *Why:* admission control correctness.
- **e2e tests:** kind cluster — create CR → wait Ready → update spec → delete → verify GC + S3 prefix gone. *Why:* verifies the full operator lifecycle.
- **Negative tests:** invalid `image`, `replicas` out of 1–10, invalid object → rejected by webhook/CRD.
- **Concurrency tests:** two operator instances → only one leader; `-race`.
- **Observability assertions:** metrics (reconcile count/duration/errors) exposed; health probe `:8081`; structured logs with `request` namespace/name.

**Runnable test examples:**

```go
// envtest: reconcile creates Deployment + Service + ConfigMap
func TestReconcileCreatesChildren(t *testing.T) {
	// create AppService via envtest client
	// wait for Deployment/Service/ConfigMap with ownerReferences
	// assert status Ready=True
}
```

*Run:* `go test -race -count=1 ./controllers/...` (with `KUBEBUILDER_ASSETS` set for envtest)

```go
// Finalizer: delete CR → S3 prefix deleted → CR gone
func TestFinalizerCleansExternalResource(t *testing.T) {
	// create CR with external resource
	// delete CR; wait for finalizer removal
	// assert S3 prefix gone and CR removed
}
```

*Run:* `go test -race -count=1 ./controllers/...`

**Test environment:** envtest (Kubernetes API server binaries via `KUBEBUILDER_ASSETS`), LocalStack (testcontainers or real) for S3/IAM; kind for e2e; env vars `POD_NAMESPACE`, `APP_SERVICE_IMAGE`, `LEADER_ELECTION_ID`; deterministic assertions.

**Run commands:**

```bash
make test              # go test -race -count=1 ./...
make test-envtest      # go test -race -count=1 ./controllers/... (KUBEBUILDER_ASSETS set)
make test-race         # go test -race -count=1 ./...
make cover             # go test -coverprofile=coverage.out ./... && go tool cover -func=coverage.out
```

**Minimum coverage:** controller + webhook packages ≥ 70%. Coverage proves exercised lines, not correctness — pair with behavior assertions (especially idempotency and finalizer behavior).

### 8. Additional Useful Material

**Checklist before marking a milestone done:**
- [ ] All acceptance items checked off.
- [ ] Reconcile idempotent: repeated run → no duplicates.
- [ ] Finalizer deletes S3 prefix; e2e verifies external resource gone.
- [ ] RBAC minimal; pod non-root.
- [ ] Helm chart and Terraform modules pass lint/plan.
- [ ] Argo CD syncs git and catches drift.
- [ ] envtest + e2e pass in CI.

**Debugging tips and tools:**
- `kubectl get crd | grep appservices` — verify CRD registered.
- `kubectl get appservice -o yaml` — inspect spec/status/conditions/managedFields.
- `kubectl logs deployment/operator` — structured reconcile logs with `request` namespace/name.
- `kubectl describe appservice <name>` — events and status transitions.
- `kubectl get events -n <ns>` — controller events on reconcile transitions.
- `helm template operator charts/operator -f values-local.yaml` — verify chart render.
- `kubectl auth can-i` — verify RBAC permissions.
- `go test -race -v ./controllers/...` — envtest with race detection.

**Production considerations and trade-offs:**
- SSA vs create-or-update: SSA is better when multiple controllers share an object; create-or-update is simpler for a single owner.
- In-memory cache (controller-runtime) gives fast reads but eventually-consistent; direct writes go to the API server.
- Leader election prevents split-brain but adds lease overhead; fine for a single-operator deployment.
- Predicates prevent reconcile storms but must be tuned to avoid missing real changes.

**Self-check questions:**
1. What is the difference between a CR and a CRD?
2. Why is the reconcile loop level-triggered and stateless?
3. How does the finalizer ensure the S3 prefix is deleted before the CR is removed?
4. What does `observedGeneration` prevent?
5. Why does the pod run non-root with minimal RBAC?

**Optional extensions:** CRD conversion webhook (v1→v1beta1), ApplicationSet (multi-cluster), cert-manager for webhook TLS, policy engines (OPA/Kyverno), multi-tenancy (namespace scoping).

**Authoritative sources:** Kubernetes docs (CRDs, controller-runtime, ownerReferences, finalizers), controller-runtime guide, kubebuilder docs, Helm docs, Terraform provider Kubernetes, Argo CD docs.

### 9. Deeper Study Topics

- **Cross-plane / Composite Resources:** building higher-level platform APIs on top of CRDs.
- **Federation / multi-cluster:** managing clusters from a control plane (Project 06 is the foundation).
- **Policy engines (OPA/Kyverno):** admission control beyond webhooks.
- **GitOps advanced:** ApplicationSet, sync waves, self-heal vs manual sync.
- **Service mesh integration:** Envoy/Linkerd sidecars for workloads the operator manages.
- **Operator SDK capabilities:** upgrade charts, metrics, profiling, leader election advanced.
- **Custom scheduler / admission plugins:** going beyond operators for workload placement.

---

## Business Logic, Rules, and Contracts

## Business Logic, Rules, and Contracts

### Domain model, entities, fields, relationships, invariants

**AppService CR spec:**
- `image` (string, required) — container image.
- `replicas` (integer, required, minimum 1, maximum 10) — desired replica count.
- `port` (integer, default 8080) — container port.

**AppService CR status:**
- `conditions` array: `{type, status, reason, message, lastTransitionTime, observedGeneration}` — `Ready`, `Progressing`, `Degraded`.
- `observedGeneration` — the spec generation the controller last processed.

**Child resources owned via `ownerReferences`:** Deployment, Service, ConfigMap, HPA. Deleting the `AppService` garbage-collects children.

**External resource (M2+):** an S3 prefix/bucket via AWS SDK (LocalStack), created and deleted by the finalizer.

Invariant: reconcile is idempotent — a repeated call with the same spec changes nothing; status is updated only when `observedGeneration` lags behind `generation`.

### Main workflows and state transitions

- User creates `AppService` → controller creates Deployment/Service/ConfigMap → status `Ready=True` when child Deployment reports ready.
- User changes `spec.replicas` → controller updates Deployment → status `Progressing` → `Ready`.
- User deletes `AppService` → deletionTimestamp set → finalizer runs (delete S3 prefix) → remove finalizer → CR and children garbage-collected.
- Reconcile error → controller-runtime rate-limited requeue; success → `RequeueAfter` for periodic status refresh.

### Tenant isolation, authentication, authorization, and ownership rules

- RBAC: ServiceAccount + Role/ClusterRole with **minimal permissions** (only the resources the operator manages: apps, deployments, services, configmaps, hpas, events; not `cluster-admin`).
- The operator does not impersonate users; it acts on behalf of the CR owner.
- `ownerReferences` + `blockOwnerDeletion` ensures children are deleted with the parent.

### Validation rules and edge cases

- CRD schema validates `image` (string), `replicas` (1–10), `port` (integer).
- Validating webhook (M3): image allow-list; immutable fields (e.g., `image` cannot change after creation).
- Mutating webhook (M3): set defaults (port, labels, resources).
- CEL expressions (`x-kubernetes-validations`) cover part of validation without a webhook.
- Conflict (409) on update: object changed between read and write → re-read and retry (controller-runtime handles via cache refresh).
- `observedGeneration` prevents status from lying on repeated reconciles.

### API, database, event, and messaging contracts

**Kubernetes API (the "database"):**
- `appServices.platform.example.com` CR — spec (desired) / status (observed).
- `Deployment`, `Service`, `ConfigMap`, `HorizontalPodAutoscaler` — child resources.
- `Event` — controller emits events on reconcile transitions.

**gRPC/HTTP:** none (operator is a Kubernetes controller, not a network service). The manager serves metrics/health on localhost ports.

**SSA (server-side apply):** `r.Patch(ctx, obj, client.Apply, client.FieldOwner("appservice-operator"))`; `client.ForceOwnership` only if needed. `managedFields` shows field owners.

### Idempotency rules, retries, timeouts

- Reconcile is **idempotent**: same state → no changes.
- Error → return `error` → controller-runtime rate-limited requeue (exponential backoff).
- Success → `RequeueAfter` for periodic reconciliation (status freshness).
- No in-memory state: the source of truth is the API server; the controller never remembers what it created.

### Transaction boundaries, locking, isolation level, consistency

- No database transactions. Consistency via Kubernetes: optimistic concurrency on `resourceVersion` (409 on stale write), `observedGeneration` for status freshness, leader election (`LeaderElectionID`) to avoid two active controllers.
- Predicates filter events (ignore status-only changes) to prevent reconcile storms.

### Observability contracts

- Metrics endpoint (`:8080`) via controller-runtime `metricsserver`: reconcile count, duration, errors.
- Health probe (`:8081`).
- Logs: structured, with `request` (namespace/name), `reconcile` result, error.
- No OTel required in MVP (metrics + logs suffice).

### Money, time, and precision rules

Not applicable (no money).

### Explicit out-of-scope items and non-goals

- No PostgreSQL, no Kafka, no Redis, no ClickHouse.
- No gRPC/HTTP business API.
- No multi-cluster (ApplicationSet mentioned as out of scope).
- No CRD conversion webhook in MVP (single version `v1`).
- No production cloud (kind/LocalStack only; EKS mentioned as out of scope).

---

## Acceptance Criteria

### M0. Environment — 5 h

- [ ] A kind cluster and kubebuilder scaffold.
- [ ] LocalStack for S3/IAM.
- [ ] Makefile: `kind-up`, `install`, `run`, `deploy`, `test`.
- [ ] Basic CI.
- [ ] **Verification:** `make kind-up && make install` installs the CRD; `kubectl get crd | grep appservices` finds it.

### M1. CRD and API — 7 h

- [ ] The `AppService` type with kubebuilder markers.
- [ ] Validation: image, replicas, port.
- [ ] Status conditions and printer columns.
- [ ] `make manifests`, `make generate`.
- [ ] **Verification:** `kubectl apply` of an invalid object is rejected; `kubectl get apps` shows Ready/Image.
- Optional: add `v1beta1` → `v1` and a conversion webhook.

### M2. Reconciler — 10 h

- [ ] Deployment + Service + ConfigMap.
- [ ] ownerReferences, create-or-update, field comparison.
- [ ] Compare create-or-update and server-side apply (`client.FieldOwner`).
- [ ] An S3 prefix/bucket via AWS SDK (LocalStack) as an external resource.
- [ ] Finalizer: delete the S3 prefix and only then remove the finalizer.
- [ ] Status: Ready/Progressing/Degraded.
- [ ] Requeue on errors.
- [ ] **Verification:** changing `spec.replicas` triggers scaling; deleting the CR deletes the child resources and the S3 prefix; e2e verifies the prefix is actually gone.

### M3. Webhooks and RBAC — 7 h

- [ ] A validating webhook (image allow-list, immutable field).
- [ ] A mutating webhook (defaults).
- [ ] A ServiceAccount + Role/ClusterRole with minimal permissions.
- [ ] Security context (non-root, read-only root FS, dropped capabilities).
- [ ] **Verification:** an invalid object is rejected with a clear message; the operator has no extra permissions.

### M4. Helm + Terraform — 10 h

- [ ] A Helm chart for the operator, values, CRD.
- [ ] Terraform modules: bucket, IAM (LocalStack), kind namespace.
- [ ] Remote state: S3 + `use_lockfile = true` (Terraform 1.10+); DynamoDB locking is legacy.
- [ ] `terraform plan` in CI, apply manually.
- [ ] **Verification:** `helm upgrade --install` updates the operator; `terraform apply` creates the bucket; the plan is readable.

### M5. GitOps and CI/CD — 8 h

- [ ] Argo CD in kind, an Application pointing to the repository.
- [ ] GitHub Actions: lint, test, build, push.
- [ ] Sync waves: CRD → operator → CR.
- [ ] Drift demo: change a resource manually, and Argo reverts it.
- [ ] **Verification:** a commit to git triggers a deploy; drift is detected.

### M6. Tests and documentation — 7 h

- [ ] envtest for the reconciler.
- [ ] e2e: create a CR, wait for Ready, delete it.
- [ ] README: architecture, deployment, debugging.
- [ ] Runbook: CrashLoop, webhook TLS, CRD not found.
- [ ] Mock interview.
- [ ] **Verification:** e2e passes in CI; the runbook helps diagnose three typical failures.

### Definition of Done

- [ ] `make kind-up && make deploy` brings up the operator and a sample CR.
- [ ] Reconcile is idempotent: a repeated run does not create duplicates.
- [ ] The finalizer deletes the S3 prefix; e2e verifies that after the CR is deleted the external resource is gone.
- [ ] RBAC is minimal; the pod is non-root.
- [ ] The Helm chart and Terraform modules pass lint/plan.
- [ ] Argo CD syncs git and catches drift.
- [ ] The e2e test creates, updates, and deletes the CR.
