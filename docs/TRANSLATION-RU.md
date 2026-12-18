# Russian Translation Guide for Middle Go

Цель перевода — естественный, точный технический русский язык; аудитория — опытный разработчик,
переходящий с C++ на Go. Перевод не должен звучать как машинный или калькированный.

## Общие правила

1. Переводите смысл, а не слова. Предложения можно перестраивать, если нужно для естественного русского
   синтаксиса, но не теряйте детали и не добавляйте новое.
2. Не переводите код, команды, SQL, пути к файлам, имена API-эндпоинтов, HTTP-методы и статусы,
   имена переменных/функций/типов, названия форматов, заголовки протоколов, ключи JSON, значения env,
   названия проектов (TaskFlow, Pulse, Mesh, Ledger, Beacon, Operator, Gate, Sage).
3. Сохраняйте inline-код (`code` в HTML, обратные кавычки в Markdown) без изменений.
4. Сохраняйте HTML-разметку без изменений: все теги, атрибуты, классы, id, data-*, скрипты, ссылки.
   Переводите только видимый текст и человекочитаемые атрибуты (`aria-label`, `placeholder`, `title`,
   `alt`, `data-explanation` у тестов). Не меняйте `href` (ссылки будут локализованы скриптом).
5. Не переводите содержимое `<pre>`, `<code>`, `<script>`, `<style>`, SVG и технических комментариев.
6. Термины при первом упоминании можно оставлять в оригинале, если они общеприняты: middleware, outbox,
   handler/обработчик, cache-aside, key, claim, партиция и т.п. Используйте единые термины из словаря ниже.
7. Не меняйте числа, даты, ссылки, цитаты, SQL-запросы, JSON и структуру таблиц.
8. Типографика: русские кавычки «…», длинное тире —, обычные дефисы в составных словах; сохраняйте тип
   пунктуации исходного текста там, где это разметка.

## Единый словарь терминов

| English | Русский |
|---|---|
| middleware | middleware (не переводить) |
| handler | обработчик |
| request ID | request ID / ID запроса |
| idempotency key | ключ идемпотентности |
| idempotency | идемпотентность |
| idempotent | идемпотентный |
| graceful shutdown | корректная/плавная остановка |
| outbox | outbox (исходящий буфер), обычно просто outbox |
| relay | relay (ретранслятор); при первом упоминании можно «relay» |
| backoff | backoff / экспоненциальная задержка |
| retry | повтор, повторная попытка |
| deadline | дедлайн |
| connection pool | пул соединений |
| schema | схема (БД) |
| migration | миграция |
| query | запрос |
| index | индекс |
| primary key | первичный ключ |
| foreign key / FK | внешний ключ / FK |
| transaction | транзакция |
| isolation level | уровень изоляции |
| lock | блокировка |
| deadlock | дедлок / взаимоблокировка |
| race condition | состояние гонки |
| data race | гонка данных |
| race detector | детектор гонок |
| goroutine leak | утечка горутин |
| benchmark | бенчмарк |
| allocation | аллокация |
| escape analysis | анализ эскейпа (escape analysis) |
| cache-aside | cache-aside |
| token bucket | token bucket (ведро токенов) |
| circuit breaker | circuit breaker (предохранитель) |
| load shedding | load shedding (сброс нагрузки) |
| healthcheck | healthcheck (проверка здоровья) |
| readiness / liveness | readiness / liveness (готовность / живость) |
| pprof profile | профиль pprof |
| trace | трейс |
| metric | метрика |
| span | спан |
| SLO / error budget | SLO / бюджет ошибок |
| feature flag | фича-флаг |
| acceptance criteria | критерии приёмки |
| Definition of Done | Definition of Done (DoD) |
| milestone | веха / этап (milestone) |
| task (в чек-листе) | задача |
| lesson brief | бриф урока |
| assignment | задание |
| execution steps | пункты исполнения |
| extended theory | расширенная теория |
| plan and theory | план и теория |
| cheatsheet | шпаргалка |
| glossary | словарь терминов |
| stack map | карта стека |
| site guide | как пользоваться сайтом |
| market analysis | анализ рынка |
| mission | миссия |
| knowledge check | проверка знаний |
| Q&A | Q&A / вопросы и ответы |
| Course | Курс |
| Home | Главная |
| Route | Маршрут |
| Tests | Тесты |
| Overview | Обзор |
| Practice | Практика |
| Resources | Ресурсы |
| Reference | Справочники |
| Stack | Стек |
| Guide | Гид |
| Glossary | Словарь |
| Market analysis | Анализ рынка |
| Mission | Миссия |
| Block 01 · SQL | Блок 01 · SQL |
| Block 02 · Schema | Блок 02 · Схема |
| Block 03 · Transactions | Блок 03 · Транзакции |
| Block 04 · Idempotency | Блок 04 · Идемпотентность |
| Block 05 · Performance | Блок 05 · Производительность |
| Block 06 · Go | Блок 06 · Go |
| Test · 18 questions | Тест · 18 вопросов |

## Важные технические слова, которые лучше оставлять в оригинале

`INNER JOIN`, `FOR UPDATE`, `SKIP LOCKED`, `ON CONFLICT`, `RETURNING`, `EXPLAIN ANALYZE`, `MVCC`, `WAL`,
`B-tree`, `GIN`, `HNSW`, `RAG`, `LLM`, `JWT`, `HS256`, `bcrypt`, `CSRF`, `CORS`, `SLO`, `SLI`, `OTel`,
`Prometheus`, `Grafana`, `CRD`, `GitOps`, `Argo CD`, `mTLS`, `PKI`, `SNI`, `ALPN`, `HTTP/2`, `gRPC`,
`protobuf`, `Kafka`, `ClickHouse`, `Redis`, `pgx`, `pgxpool`, `sqlc`, `goose`, `testcontainers`.

## Формат перевода HTML-файлов

Если исходный файл — HTML:
- создайте копию с суффиксом `.ru.html` в той же папке;
- в `<html lang="en">` замените на `<html lang="ru">`;
- переведите `<title>`, `<meta name="description">`, `<meta property="og:title">`,
  `<meta property="og:description">` (locale/URL можно оставить — их поправит сборка);
- переведите весь видимый текст в `<main>` и `<footer>`;
- переводите `aria-label`, `placeholder`, `title`, `alt`, `data-explanation` (если это человеческий текст);
- не трогайте `<header>` — его заменит сборка (но можно не переводить навигацию);
- сохраняйте все теги, классы, идентификаторы, атрибуты `data-*`, скрипты, стили, ссылки один-в-один.

## Формат перевода PROJECT.md

Сохраняйте структуру Markdown и маркеры, нужные генератору:
- `## Application Skeleton` → `## Скелет приложения`
- `## Business Logic, Rules, and Contracts` → `## Бизнес-логика, правила и контракты`
- `## Acceptance Criteria` → `## Критерии приёмки`
- `### Definition of Done` → оставить `### Definition of Done` без изменений
- `### M0. Scaffold and environment — 4 h` → `### M0. <перевод названия> — 4 h`
  (сохраняйте `M0.`…`M6.`, тире и `N h`)
- `- [ ] **Verification:** ...` → `- [ ] **Проверка:** ...`
- сохраняйте `- [ ]` у задач и DoD, блоки кода, inline-код, ссылки, таблицы.
