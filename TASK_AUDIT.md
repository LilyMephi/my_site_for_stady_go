# TASK_AUDIT — correctness and usefulness of assignments

> **Date:** 2026-12-10 · **Mode:** audit · **Scope:** chapter 01 (TaskFlow): §4 M0–M6, §5 DoD, briefing quiz `lessons/0001-project-taskflow.html`
> **Commit:** `09aa7f1`
> **Method:** inventory → mechanical checks → five passes.
> **Out of scope:** fact-checking external sources, literary editing, layout audit.

## 0. Summary

- Checked: **7 milestones** (M0–M6, containing **42 tasks**), **DoD** (8 items), **3 quiz questions**.
- **P0: 0 · P1: 1 · P2: 7.** Verdicts: keep 5 / fix 6 / replace 0 / drop 0. Edits: **6/6 applied** (2026-12-10).
- Top risks:
  1. **T-01-M3 (P1)** — the e2e Acceptance requires "creating a team", which is not in the M3 checklist (no CRUD for teams/members); the RBAC roles from §3.9 have nothing to demonstrate on.
  2. **T-01-M6 / D-01 (P2)** — Acceptance "another person brings it up in 10 minutes" and DoD "OpenAPI matches" are subjective / have no verification command.
  3. **T-01-M2 (P2)** — theory §3.4 gives the schema only for `users`/`teams`/`tasks`; the `team_members` schema (with a `role` field for RBAC) and `comments`, which M2/M3 require, are not specified anywhere.
- Positive (noting so as not to "fix" what works): Go 1.27 / PostgreSQL 19 / pgx v5.11 / goose v3 versions agree with `BOOK_CONTEXT.md` §2.1; the chapter 01 acceptances have no escape-hatch "or" (unlike chapter 05, already noted in `AUDIT_REPORT.md`); P0s from `AUDIT_REPORT.md` §3.2 for chapter 01 are closed — I don't duplicate them, I reference them.
- Rubric: 3 axes × 0–3 (maximum 9). `keep` — no edits; `fix` — there is a proposal; `replace` — cannot be fixed by wording; `drop` — the assignment is not needed.

## 1. Matrix

| ID | Where | Type | Assignment | Corr. | Verif. | Usefulness | Verdict | Sev |
|---|---|---|---|---|---|---|---|---|
| T-01-M0 | `PROJECT.md:1474` | milestone | Skeleton and environment (6 tasks) | 2 | 2 | 3 | fix | P2 |
| T-01-M1 | `PROJECT.md:1485` | milestone | HTTP skeleton (5 tasks) | 2 | 3 | 3 | fix | P2 |
| T-01-M2 | `PROJECT.md:1496` | milestone | Schema and data access (6 tasks) | 2 | 3 | 3 | fix | P2 |
| T-01-M3 | `PROJECT.md:1506` | milestone | Authentication and CRUD (7 tasks) | 2 | 3 | 3 | fix | **P1** |
| T-01-M4 | `PROJECT.md:1517` | milestone | Production hardening (7 tasks) | 3 | 3 | 2 | keep | P2 |
| T-01-M5 | `PROJECT.md:1530` | milestone | Tests and CI (6 tasks) | 3 | 3 | 3 | keep | P2 |
| T-01-M6 | `PROJECT.md:1541` | milestone | Documentation and defense (5 tasks) | 3 | 1 | 2 | fix | P2 |
| D-01 | `PROJECT.md:1551` | DoD | Definition of Done (8 items) | 2 | 2 | 3 | fix | P2 |
| Q-1-1 | `lessons/0001-*.html:148` | quiz | ReadHeaderTimeout → which stage | 3 | 3 | 2 | keep | — |
| Q-1-2 | `lessons/0001-*.html:159` | quiz | UPDATE version 0 rows → code | 3 | 3 | 3 | keep | — |
| Q-1-3 | `lessons/0001-*.html:170` | quiz | Where to declare the service interface | 3 | 3 | 3 | keep | — |

## 2. P0 and P1 cards

### T-01-M3-01 — Acceptance requires "creating a team", which is not in the checklist

- **Where:** `projects/01-taskflow/PROJECT.md:1506-1515`
- **Currently:** M3 checklist — registration/login, JWT, RBAC, task CRUD, validation, comments. Acceptance: "e2e scenario in a test: registration → login → **creating a team** → task → comment → close".
- **Check:** in M3 (lines 1508–1513) there is not a single task for CRUD of teams or members (`teams`, `team_members`); in M2 — only table migration, no methods. The RBAC matrix §3.9 (`PROJECT.md:1336-1347`) describes "invite/remove member", "delete team", but the plan does not set a task to implement it.
- **Problem:** the e2e acceptance cannot be completed without writing a team creation endpoint and assigning the creator the `owner` role. The reader either builds the unwritten scenario themselves (acceptance does not map to the checklist), or does not really implement RBAC roles (there is nowhere to store the role — see T-01-M2). Acceptance names a step not covered by any task.
- **Why it matters:** RBAC and tenant isolation are the main "selling" skill of M3 for interviews; if team/membership is not implemented, the check "member cannot read someone else's task by id" (§3.9 failure mode) is impossible, and the DoD "can be shown in an interview" sags.
- **Fix:** in the M3 checklist after the line "RBAC: owner/admin/member" add an item: "CRUD for teams and members: create a team (creator → `owner`), invite/remove a member with a role".
- **Applied:** 2026-12-10, `projects/01-taskflow/PROJECT.md:1509`.
- **Criterion after the fix:** each e2e-Acceptance step (`registration → login → creating a team → …`) maps 1:1 to an M3 checklist item.
- **Severity:** P1 · **Effort:** 5 min · **Related:** `AUDIT_REPORT.md` §3.3 (self-sufficiency — `partial`, RBAC/role without a storage schema).

## 3. Change log

| ID | File | Action | Was | Became | Status |
|---|---|---|---|---|---|
| T-01-M3-01 | `projects/01-taskflow/PROJECT.md` | add | "- [ ] RBAC: owner/admin/member." | "- [ ] RBAC: owner/admin/member.\n- [ ] CRUD for teams and members: create a team (creator → `owner`), invite/remove a member with a role." | fixed (2026-12-10) |
| T-01-M0 | `projects/01-taskflow/PROJECT.md` | add | "- [ ] Structure `cmd/api`, `internal/`, `migrations/`." | "- [ ] Structure `cmd/api`, `internal/`, `migrations/`.\n- [ ] Stub server `cmd/api/main.go` (empty `http.ServeMux`; `/healthz` → 200 added in M1)." | fixed (2026-12-10) |
| T-01-M1 | `projects/01-taskflow/PROJECT.md` | replace | "- [ ] Config from env (port, DSN, JWT secret, timeouts)." | "- [ ] Config from env (port, timeouts; `DATABASE_URL` — in M2, `JWT_SECRET` — in M3; `/readyz` until M2 — 200 stub)." | fixed (2026-12-10) |
| T-01-M2 | `projects/01-taskflow/PROJECT.md` | replace | "- [ ] Migrations: users, teams, tasks, comments, team_members." | "- [ ] Migrations: users, teams, tasks, comments, team_members (`team_members` has a `role` column; `comments` has `task_id`, `author_id`, `body`)." | fixed (2026-12-10) |
| T-01-M6 | `projects/01-taskflow/PROJECT.md` | replace | "**Acceptance:** another person brings up the project using the README in 10 minutes." | "**Acceptance:** on a fresh clone, `cp .env.example .env && docker compose up -d` brings up the API and DB without manual edits; `curl -i localhost:8080/healthz` → `200`." | fixed (2026-12-10) |
| D-01 | `projects/01-taskflow/PROJECT.md` | replace | "- OpenAPI matches the implementation." | "- OpenAPI matches the implementation; the contract test (5 curl examples from §3.3) runs in CI." | fixed (2026-12-10) |

Applied 2026-12-10: 6/6. M1 clarified — `/readyz` until M2 responds with a stub, otherwise the deferred `DATABASE_URL` breaks the readiness check. M6 uses `docker compose up -d`, not the blocking `up`.

### 3.1. Task description clarification — 2026-12-10

Wording of M0–M6 verified against theory §3.2, §3.3, §3.4, §3.9, §3.10. Fixed:

| Where | Was | Became | Why |
|---|---|---|---|
| M0 | `go mod init` without a path | `go mod init github.com/<user>/taskflow` | without an argument the command does not run |
| M0 | `lint` | `lint` (`go vet` until M5) | `golangci-lint` appears only in M5 |
| M1 | `/readyz` | `/readyz` (stub until M2) | DB and `pgxpool` — in M2 |
| M1 | "Server timeouts" | `ReadHeaderTimeout`, `ReadTimeout`, `WriteTimeout`, `IdleTimeout` | theory §3.2 requires all four |
| M2 | pgxpool: 2 parameters | 5 pool parameters | theory §3.4 lists `MinConns`, `MaxConnIdleTime`, `HealthCheckPeriod` |
| M2 | repo methods without an object | "for `tasks`" | unambiguous scope |
| M2 | "indexes for list and assignee" | three indexes per the §3.4 schema | consistent with theory |
| M2 | no testcontainers task | added | acceptance required a test not in the checklist |
| M3 | JWT: `exp`, signature, algorithm | + `iss`/`aud`, `alg` from an allow-list | theory §3.9 requires verifying all claims |
| M3 | RBAC without tenant isolation | + `team_id` only from JWT | closes the IDOR failure mode |
| M3 | team CRUD without list/role | + list and role change | CRUD completeness |
| M3 | "single error format" | `application/problem+json` | theory §3.3 |
| M4 | "Idempotency-Key for POST" | `POST /api/v1/tasks` | concrete endpoint |
| M6 | README "env" | `env` + `.env.example` | acceptance uses this file |
| M6 | "500/DB down/leak" | "500, unavailable DB, secrets/PII leak" | unambiguous |
| DoD | "show in 5 minutes" | 5-minute demo scenario | criterion became verifiable |

### 3.2. Project description sync — 2026-12-10

Short copies of the description lagged behind §4–§5 after the edits:

| Where | Was | Became | Why |
|---|---|---|---|
| `PROJECT.md:5` | "Time: 40–50 h" | "Time: 50 h" | sum M0–M6 = 50 h, as in `OUTLINE.md` |
| `projects/01-taskflow/README.md` | "run in 10 minutes" | "bring up through the M6 steps without manual edits" | "10 minutes" is no longer a criterion |
| `lessons/0001-project-taskflow.html` | "40–50 hours" | "50 hours" | sync with the chapter |
| `lessons/0001-project-taskflow.html` | "OpenAPI matches; starts in 10 minutes" | OpenAPI + contract test; `docker compose up -d` | matches DoD and M6 |
| `README.md` (root) | "40–50 h" in the table | "50 h" | sync with the chapter |

### 3.3. Expanding the project description — 2026-12-10

Three blocks added to §1 of `PROJECT.md`:

- **What this is** — tenant model, entities, and boundaries: no UI, payments, real-time, or replacing Jira.
- **What needs to be built** — API, PostgreSQL, auth, reliability, tests, delivery.
- **Business logic rules** — 10 verifiable rules: tenant isolation, roles, membership, task lifecycle, optimistic locking, idempotency, validation, comments, limits, response codes.

Synced:

| Where | What changed |
|---|---|
| M3 | assignee selection — only from team members |
| M3 acceptance | added step "assign assignee" before comment and close |
| `projects/01-taskflow/README.md` | added "What's inside" block with key rules |
| `task.html` / `plan.html` | rebuilt; description and rules shown on the site |

## 4. Coverage and gaps

- **Read in full:** `projects/01-taskflow/PROJECT.md` (entirely, §1–§8), `BOOK_CONTEXT.md` (§1.4–1.6, §2.1, §3.2), `OUTLINE.md`, `AUDIT_REPORT.md` (chapter 01 §3, P0 list §13, §14–§15), `go_middle_market.md`, `docs/STYLE-GUIDE.md`, `lessons/0001-project-taskflow.html` (all `data-quiz`). `GLOSSARY.md` — terms cross-checked via `BOOK_CONTEXT.md` §3 (the glossary is duplicated there), the separate file was not read (chapter 01 terms are already in the glossary — `AUDIT_REPORT.md` §3.3).
- **Inventory matched:** 7 milestones (declared 7) ✓; 39 tasks inside; DoD 8 items ✓; quiz — **3 questions** against the "5 quiz questions" declared in `BOOK_CONTEXT.md` §1.5. The 3 vs 5 discrepancy is a briefing coverage defect (not a defect of the questions themselves: each has one correct answer, the explanations are true). The protocol minimum "≥3 per lesson" is met.
- **Hours:** M0–M6 = 4+6+8+10+8+8+6 = **50 h**, matches `OUTLINE.md` ("50 h") and the plan line "4+6+8+10+8+8+6 h". Metadata `PROJECT.md:5` and the briefing say "40–50 h" — a range, 50 h is included; not a defect, but I recommend unifying to "50 h".
- **Market:** §1 (`PROJECT.md:35-37`) cites PostgreSQL 43% RF / 44% abroad, Docker 29% / 25%, Ozon's phrase "fault tolerance and sustained loads" — everything matches `go_middle_market.md` §1.3 and §2.3. The requirement "≥2 assignments with direct market linkage" is met: M2 (PostgreSQL 43–44%), M3 (auth/RBAC), M4 (idempotency), M5 (Docker/CI 25–29%), M6 (OpenAPI).
- **Versions:** Go 1.27, PostgreSQL 19 (`postgres:19-alpine`), pgx v5.11, goose v3 — match `BOOK_CONTEXT.md` §2.1 everywhere (metadata, §3.5 testcontainers, §3.7 Dockerfile/compose/CI). No version defects in chapter 01 (global P0-06 concerns other chapters and the PG section — `already: P0-06`).
- **Not duplicating** (closed in `AUDIT_REPORT.md`): `srv`/`slog` in the shutdown example (§3.2) — fixed; `mapError` 6 outcomes (§3.3) — fixed; `ValidationError` + `errors.As` in the test (§3.5) — fixed; `idempotency_keys` with `status`/`expires_at` (§3.6) — fixed; PostgreSQL 16→19 in M0 — fixed.

## 5. Checks

All mechanical checks run on commit `09aa7f1`:

| Command | Result |
|---|---|
| `python3 scripts/check_lessons.py` | OK: 8 briefings, 24 test questions, 34 Q&A items, 18 PostgreSQL questions |
| `python3 scripts/check_links.py` | OK: 46 HTML, 60 Markdown, 4448 local links |
| `python3 scripts/check_go_examples.py` | All 16 examples passed; of them 6 — in chapter 01 |
| `python3 scripts/check_shell.py` | OK: 46 pages |
| `python3 scripts/build_theory.py --check` | OK: all `theory.html` / `plan.html` are up to date |
| `python3 scripts/build_postgresql.py --check` | OK: 11 PostgreSQL pages |
| `python3 scripts/build_site_meta.py --check` | OK: `search-index.json`, `sitemap.xml`, `robots.txt`, `404.html` |

`check_go_examples.py` yields 16 examples, not 13 as stated in `AUDIT_REPORT.md` §3.2: the count in the audit is outdated, all 16 pass.

Not manually re-verified: the syntax of `-- +goose NO TRANSACTION` (§3.4) and the behavior of `http.MaxBytesError` / `mime.ParseMediaType` (§3.2) — they rely on stdlib and the goose README; marked `verify`.

## 6. Run history

| Date | Mode | Scope | P0 | P1 | P2 | Commit |
|---|---|---:|---:|---:|---:|---|
| 2026-12-10 | audit 01 | chapter 01 (M0–M6, DoD, quiz) | 0 | 1 | 7 | `09aa7f1` |
