# TaskFlow

Production-ready REST API for a team task tracker. The first project of the Middle Go course.

## What's inside

- Teams and roles `owner`/`admin`/`member`; tenant isolation by `team_id` from JWT.
- Tasks: `todo`/`doing`/`done`, assignee from team members, optimistic locking by `version`.
- Task comments; access is restricted to team members.
- Idempotent `POST /api/v1/tasks`, rate limit, keyset pagination.

## Running

```bash
cp .env.example .env
docker compose up -d
make migrate-up
make run
curl localhost:8080/healthz
```

## Documentation

- **[PROJECT.md](./PROJECT.md)** — theory, architecture, milestone-based implementation plan, readiness criteria.
- **[theory.html](./theory.html)** — the same theory as a standalone site: navigation, code, summary.
- [Project briefing](../../lessons/0001-project-taskflow.html) — a 15-minute lesson with a quiz.
- [Stack map](../../reference/stack-map.html) — why the market needs this project.

## Stack

Go · PostgreSQL · pgx · goose · JWT · slog · httptest · testcontainers · Docker · GitHub Actions.

## Status

- [ ] M0. Scaffold and environment
- [ ] M1. HTTP skeleton
- [ ] M2. Schema and data access
- [ ] M3. Authentication and CRUD
- [ ] M4. Production hardening
- [ ] M5. Tests and CI
- [ ] M6. Documentation and defense

## Definition of Done

The project is considered ready when `docker compose up` brings up the API and DB, tests pass with `-race`, CI is green,
and the README lets you bring up the service following the M6 steps without manual edits. The full checklist is in
[PROJECT.md §5](./PROJECT.md#5-definition-of-done).
