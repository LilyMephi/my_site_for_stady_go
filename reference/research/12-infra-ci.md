# Research: Docker Compose, PostgreSQL и GitHub Actions

**Дата:** 11.12.2026
**Проекты:** 01 (TaskFlow), 02/04 (многокомпонентный compose), 06 (CI/CD)
**Статус:** applied to 01 §3.7
**Версия:** Compose v2 / Compose Spec; GitHub Actions (актуальный синтаксис на 11.12.2026);
PostgreSQL 19 (`postgres:19-alpine`).

## Вопросы

1. Какие ключи обязательны в `docker-compose.yml` и что они делают?
2. Как поднять PostgreSQL и не дать API стартовать раньше БД?
3. Когда применяются `POSTGRES_*` и почему смена пароля не работает на старом volume?
4. Из чего состоит GitHub Actions workflow и что такое «заготовка»?
5. Какие permissions, кэш и security-правила нужны CI?

## Факты

### Docker Compose

- `docker-compose.yml` описывает `services`, `networks`, `volumes`, `secrets`, `configs`.
  Ключ `version` в Compose v2 устарел.
  Источник: [Compose file reference](https://docs.docker.com/compose/compose-file/).
- Сервис задаёт `image` или `build`, `environment`/`env_file`, `ports`/`expose`, `volumes`,
  `depends_on`, `healthcheck`, `restart`, `profiles`, `stop_grace_period`, `init`.
  Источник: Compose file reference.
- `depends_on` с `condition: service_healthy` ждёт healthcheck; `service_completed_successfully` —
  завершения one-shot сервиса. Источник: Compose file reference, `depends_on`.
- `${VAR}` подставляется из `.env` или окружения хоста; `.env` не коммитится, `.env.example`
  коммитится. Источник: [Compose environment variables](https://docs.docker.com/compose/how-tos/environment-variables/).
- Команды: `docker compose config`, `up -d`, `ps`, `logs -f`, `exec`, `down`, `down -v`.
  Источник: [docker compose CLI](https://docs.docker.com/reference/cli/docker/compose/).
- `ports: "127.0.0.1:5432:5432"` публикует порт только на localhost; без адреса — на все интерфейсы.
- Named volume переживает `down`, но не `down -v`.

### PostgreSQL в контейнере

- Образ `postgres` читает `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `POSTGRES_INITDB_ARGS`,
  `PGDATA`; init-скрипты — в `/docker-entrypoint-initdb.d`.
  Источник: [postgres image](https://hub.docker.com/_/postgres).
- `POSTGRES_*` применяются только при первой инициализации пустого `PGDATA`; смена пароля в compose
  не меняет его в существующем volume.
- `pg_isready` проверяет, принимает ли сервер соединения; используется в healthcheck.
  Источник: [pg_isready](https://www.postgresql.org/docs/current/app-pg-isready.html).
- Внутри compose-сети хост — имя сервиса (`postgres`), а не `localhost`; `localhost` в контейнере
  `api` — это сам `api`.
- DSN: `postgres://user:pass@postgres:5432/db?sslmode=disable` для локального запуска; в проде — TLS.
- Миграции — one-shot сервис (`goose up`) с `service_completed_successfully`, а не из каждой
  реплики API.

### GitHub Actions

- Workflow — YAML в `.github/workflows/`; событие (`on`) запускает workflow, workflow состоит из
  jobs, job выполняется на runner и состоит из steps.
  Источник: [Workflow syntax](https://docs.github.com/en/actions/using-workflows/workflow-syntax-for-github-actions).
- `permissions` задаёт права `GITHUB_TOKEN`; минимум для тестов — `contents: read`.
  Источник: Workflow syntax, `permissions`.
- `actions/checkout@v4` копирует репозиторий; `actions/setup-go@v5` ставит Go и кэширует модули
  при `cache: true`.
  Источник: [actions/checkout](https://github.com/actions/checkout), [actions/setup-go](https://github.com/actions/setup-go).
- Сторонние actions пиньте по SHA; `pull_request_target` с недоверенным кодом даёт доступ к секретам.
  Источник: [Security hardening for GitHub Actions](https://docs.github.com/en/actions/security-guides/security-hardening-for-github-actions).
- Кэш Docker-слоёв: `cache-from: type=gha`, `cache-to: type=gha,mode=max`.
  Источник: [Docker GitHub Actions cache](https://docs.docker.com/build/ci/github-actions/cache/).
- Заготовка M0: job `build` на `push`/`pull_request`, `checkout`, без шагов сборки; зелёный статус
  и место для следующих шагов.

## Следствия для проектов

### 01 TaskFlow

- §3.7: структура compose, минимальный скелет, таблица ключей, `.env.example`, команды.
- §3.7: полный compose с `postgres`, one-shot `migrate`, `api`; `${POSTGRES_PASSWORD}` вместо
  пароля в файле.
- §3.7: PostgreSQL env, `pg_isready`, DSN, порядок миграций, проверка.
- §3.7: заготовка GitHub Actions, анатомия YAML, полный CI, permissions, кэш, security.
- M0: acceptance с `pg_isready` и зелёным workflow.

### 02 Pulse / 04 Ledger

- Многокомпонентный compose (Kafka, Redis, ClickHouse) использует те же ключи:
  `healthcheck`, `depends_on`, `profiles`, named volumes.

### 06 Operator

- CI собирает образ; GitOps (Argo CD) доставляет состояние. Не путать CI и CD.

## Заблуждения

- «`version:` обязателен». В Compose v2 устарел.
- «`depends_on` ждёт готовности». Только с `condition: service_healthy`.
- «Смена `POSTGRES_PASSWORD` в compose меняет пароль». Только на пустом volume.
- «`localhost` внутри контейнера — это хост». Это сам контейнер.
- «Пустой job в CI бесполезен». Это зелёный placeholder и точка для branch protection.
- «`latest` — нормальный тег». Невоспроизводимая сборка.

## Источники

- [Compose file reference](https://docs.docker.com/compose/compose-file/)
- [Compose environment variables](https://docs.docker.com/compose/how-tos/environment-variables/)
- [docker compose CLI](https://docs.docker.com/reference/cli/docker/compose/)
- [postgres image](https://hub.docker.com/_/postgres)
- [pg_isready](https://www.postgresql.org/docs/current/app-pg-isready.html)
- [GitHub Actions workflow syntax](https://docs.github.com/en/actions/using-workflows/workflow-syntax-for-github-actions)
- [GitHub Actions security hardening](https://docs.github.com/en/actions/security-guides/security-hardening-for-github-actions)
- [Docker GitHub Actions cache](https://docs.docker.com/build/ci/github-actions/cache/)
