# TaskFlow

Production-ready REST API для командного трекера задач. Первый проект курса «Middle Go».

## Запуск

```bash
cp .env.example .env
docker compose up -d
make migrate-up
make run
curl localhost:8080/healthz
```

## Документация

- **[PROJECT.md](./PROJECT.md)** — теория, архитектура, план реализации по milestone'ам, критерии готовности.
- **[theory.html](./theory.html)** — та же теория в виде отдельного сайта: навигация, код, конспект.
- [Брифинг проекта](../../lessons/0001-project-taskflow.html) — 15-минутный урок с quiz.
- [Карта стека](../../reference/stack-map.html) — зачем этот проект рынку.

## Стек

Go · PostgreSQL · pgx · goose · JWT · slog · httptest · testcontainers · Docker · GitHub Actions.

## Статус

- [ ] M0. Каркас и окружение
- [ ] M1. HTTP-скелет
- [ ] M2. Схема и доступ к данным
- [ ] M3. Аутентификация и CRUD
- [ ] M4. Production hardening
- [ ] M5. Тесты и CI
- [ ] M6. Документация и защита

## Definition of Done

Проект считается готовым, когда `docker compose up` поднимает API и БД, тесты проходят с `-race`, CI зелёный,
а README позволяет другому человеку запустить сервис за 10 минут. Полный чек-лист — в
[PROJECT.md §5](./PROJECT.md#5-definition-of-done).
