# Research: Docker Compose, PostgreSQL, and GitHub Actions

**Date:** 11.12.2026
**Projects:** 01 (TaskFlow), 02/04 (multi-component compose), 06 (CI/CD)
**Status:** applied to 01 §3.7
**Version:** Compose v2 / Compose Spec; GitHub Actions (current syntax as of 11.12.2026);
PostgreSQL 19 (`postgres:19-alpine`).

## Questions

1. Which keys are required in `docker-compose.yml` and what do they do?
2. How to bring up PostgreSQL and prevent the API from starting before the DB?
3. When are `POSTGRES_*` applied and why does changing the password not work on an old volume?
4. What is a GitHub Actions workflow made of and what is a "stub"?
5. Which permissions, caching, and security rules does CI need?

## Facts

### Docker Compose

- `docker-compose.yml` describes `services`, `networks`, `volumes`, `secrets`, `configs`.
  The `version` key is deprecated in Compose v2.
  Source: [Compose file reference](https://docs.docker.com/compose/compose-file/).
- A service sets `image` or `build`, `environment`/`env_file`, `ports`/`expose`, `volumes`,
  `depends_on`, `healthcheck`, `restart`, `profiles`, `stop_grace_period`, `init`.
  Source: Compose file reference.
- `depends_on` with `condition: service_healthy` waits for the healthcheck; `service_completed_successfully` —
  waits for a one-shot service to finish. Source: Compose file reference, `depends_on`.
- `${VAR}` is substituted from `.env` or the host environment; `.env` is not committed, `.env.example`
  is committed. Source: [Compose environment variables](https://docs.docker.com/compose/how-tos/environment-variables/).
- Commands: `docker compose config`, `up -d`, `ps`, `logs -f`, `exec`, `down`, `down -v`.
  Source: [docker compose CLI](https://docs.docker.com/reference/cli/docker/compose/).
- `ports: "127.0.0.1:5432:5432"` publishes the port only on localhost; without an address — on all interfaces.
- A named volume survives `down`, but not `down -v`.

### PostgreSQL in a container

- The `postgres` image reads `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `POSTGRES_INITDB_ARGS`,
  `PGDATA`; init scripts go in `/docker-entrypoint-initdb.d`.
  Source: [postgres image](https://hub.docker.com/_/postgres).
- `POSTGRES_*` are applied only on first initialization of an empty `PGDATA`; changing the password in compose
  does not change it in an existing volume.
- `pg_isready` checks whether the server accepts connections; used in a healthcheck.
  Source: [pg_isready](https://www.postgresql.org/docs/current/app-pg-isready.html).
- Inside the compose network, the host is the service name (`postgres`), not `localhost`; `localhost` inside the
  `api` container is `api` itself.
- DSN: `postgres://user:pass@postgres:5432/db?sslmode=disable` for local runs; TLS in production.
- Migrations are a one-shot service (`goose up`) with `service_completed_successfully`, not run from each
  API replica.

### GitHub Actions

- A workflow is YAML in `.github/workflows/`; an event (`on`) triggers the workflow, the workflow consists of
  jobs, a job runs on a runner and consists of steps.
  Source: [Workflow syntax](https://docs.github.com/en/actions/using-workflows/workflow-syntax-for-github-actions).
- `permissions` sets the rights of `GITHUB_TOKEN`; the minimum for tests is `contents: read`.
  Source: Workflow syntax, `permissions`.
- `actions/checkout@v4` copies the repository; `actions/setup-go@v5` installs Go and caches modules
  with `cache: true`.
  Source: [actions/checkout](https://github.com/actions/checkout), [actions/setup-go](https://github.com/actions/setup-go).
- Pin third-party actions by SHA; `pull_request_target` with untrusted code grants access to secrets.
  Source: [Security hardening for GitHub Actions](https://docs.github.com/en/actions/security-guides/security-hardening-for-github-actions).
- Docker layer cache: `cache-from: type=gha`, `cache-to: type=gha,mode=max`.
  Source: [Docker GitHub Actions cache](https://docs.docker.com/build/ci/github-actions/cache/).
- M0 stub: a `build` job on `push`/`pull_request`, `checkout`, with no build steps; a green status
  and a place for subsequent steps.

## Implications for projects

### 01 TaskFlow

- §3.7: compose structure, minimal skeleton, key table, `.env.example`, commands.
- §3.7: full compose with `postgres`, one-shot `migrate`, `api`; `${POSTGRES_PASSWORD}` instead of
  a password in the file.
- §3.7: PostgreSQL env, `pg_isready`, DSN, migration order, verification.
- §3.7: GitHub Actions stub, YAML anatomy, full CI, permissions, cache, security.
- M0: acceptance with `pg_isready` and a green workflow.

### 02 Pulse / 04 Ledger

- A multi-component compose (Kafka, Redis, ClickHouse) uses the same keys:
  `healthcheck`, `depends_on`, `profiles`, named volumes.

### 06 Operator

- CI builds the image; GitOps (Argo CD) delivers the state. Do not confuse CI and CD.

## Misconceptions

- "`version:` is required." Deprecated in Compose v2.
- "`depends_on` waits for readiness." Only with `condition: service_healthy`.
- "Changing `POSTGRES_PASSWORD` in compose changes the password." Only on an empty volume.
- "`localhost` inside a container is the host." It is the container itself.
- "An empty job in CI is useless." It is a green placeholder and a point for branch protection.
- "`latest` is a normal tag." It creates an unreproducible build.

## Sources

- [Compose file reference](https://docs.docker.com/compose/compose-file/)
- [Compose environment variables](https://docs.docker.com/compose/how-tos/environment-variables/)
- [docker compose CLI](https://docs.docker.com/reference/cli/docker/compose/)
- [postgres image](https://hub.docker.com/_/postgres)
- [pg_isready](https://www.postgresql.org/docs/current/app-pg-isready.html)
- [GitHub Actions workflow syntax](https://docs.github.com/en/actions/using-workflows/workflow-syntax-for-github-actions)
- [GitHub Actions security hardening](https://docs.github.com/en/actions/security-guides/security-hardening-for-github-actions)
- [Docker GitHub Actions cache](https://docs.docker.com/build/ci/github-actions/cache/)
