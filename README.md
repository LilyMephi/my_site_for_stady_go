# Middle Go — практический курс из 8 проектов

Рабочее пространство обучения для перехода **C++ → Go** и получения **удалённой работы за рубежом**.
Собрано по анализу рынка [`go_middle_market.md`](./go_middle_market.md) (срез 04.12.2026). Текущая работа
в РФ — мост и финансовый буфер; все 8 проектов и темы сохраняются.

**Живой сайт:** [lilymephi.github.io/my_site_for_stady_go](https://lilymephi.github.io/my_site_for_stady_go/)

## Быстрый старт

1. Откройте [`lessons/0000-course-map.html`](./lessons/0000-course-map.html) — маршрут, диагностика, ритм.
2. Прочитайте [миссию](./reference/mission.html) — зачем всё это.
3. Начните с [`lessons/0001-project-taskflow.html`](./lessons/0001-project-taskflow.html).
4. Задание проекта — в [`projects/01-taskflow/task.html`](./projects/01-taskflow/task.html),
   пункты исполнения — в [`projects/01-taskflow/steps.html`](./projects/01-taskflow/steps.html),
   теория — в [`projects/01-taskflow/theory.html`](./projects/01-taskflow/theory.html),
   полный план — в [`projects/01-taskflow/plan.html`](./projects/01-taskflow/plan.html).
5. Проверьте себя в [тесте](./lessons/0009-knowledge-check.html) и найдите ответы в
   [Q&A](./lessons/0010-qa.html).
6. Если тема проекта — PostgreSQL, откройте [отдельный раздел](./postgresql/index.html):
   шесть блоков, практика, шпаргалка и тест.

## Что есть на сайте

- **Маршрут** — восемь проектов, диагностика, прогресс и кнопка «Продолжить».
- **Брифинги** — 15–20 минут на проект: зачем рынку, теория за 10 минут, quiz и кнопки на задание.
- **Задание** — отдельная страница проекта: описание, состав работы и критерии приёмки.
- **Пункты исполнения** — пошаговый чек-лист M0–M6 с задачами, acceptance-критериями и прогрессом.
- **Теория** — отдельные HTML-страницы с оглавлением, подсветкой кода и копированием.
- **Тест** — 24 вопроса по всем проектам с объяснениями и результатом.
- **Q&A** — 34 ответа по Go, SQL, Kafka, gRPC, K8s, TLS, RAG и интервью, с поиском.
- **Гид** — как устроен сайт, прогресс, мобильная версия и деплой.
- **Справочники** — карта стека, словарь терминов, Go-шпаргалка.
- **PostgreSQL** — [отдельный раздел](./postgresql/index.html): 6 блоков, 44 задания, шпаргалка,
  тест и прогресс по блокам.

## Как устроен курс

```text
lessons/                 # брифинги 0000–0008, тест 0009, Q&A 0010
projects/NN-name/
  PROJECT.md             # ГЛАВНЫЙ ФАЙЛ: теория + архитектура + план M0–M6
  task.html              # описание задания и критерии приёмки
  steps.html             # пункты исполнения M0–M6 с задачами и прогрессом
  theory.html            # §3 теория в виде сайта
  plan.html              # весь PROJECT.md в HTML: теория + план + DoD
  README.md              # как запустить, статус
reference/               # стек, словарь, шпаргалка, гид, анализ рынка, миссия
postgresql/              # отдельный раздел: 6 блоков, практика, шпаргалка, тест
assets/                  # общий CSS, quiz, прогресс, подсветка, тест, Q&A
scripts/                 # пересборка теорий, планов, рынка и миссии
docs/                    # аудит документации и style guide
learning-records/        # что реально освоено
MISSION.md               # цель и границы
RESOURCES.md             # первоисточники и сообщества
GLOSSARY.md              # канонические термины
NOTES.md                 # предпочтения и открытые вопросы
DEPLOY.md                # GitHub Pages и проверка деплоя
CONTENT-AUDIT.md         # аудит теории и планов
```

## Восемь проектов

| № | Проект | Что доказывает | Время |
|---|---|---|---|
| 01 | [TaskFlow](./lessons/0001-project-taskflow.html) | REST, PostgreSQL, тесты, Docker, CI | 50 ч |
| 02 | [Pulse](./lessons/0002-project-pulse.html) | Kafka, outbox, Redis, ClickHouse | 45–55 ч |
| 03 | [Mesh](./lessons/0003-project-mesh.html) | gRPC, protobuf, Kubernetes, Helm | 50–60 ч |
| 04 | [Ledger](./lessons/0004-project-ledger.html) | double-entry, изоляция, антифрод | 50–60 ч |
| 05 | [Beacon](./lessons/0005-project-beacon.html) | pprof, k6, Prometheus, SLO | 40–50 ч |
| 06 | [Operator](./lessons/0006-project-operator.html) | CRD, reconcile, Terraform, GitOps | 50–60 ч |
| 07 | [Gate](./lessons/0007-project-gate.html) | TLS/PKI, mTLS, proxy, Linux | 50–60 ч |
| 08 | [Sage](./lessons/0008-project-sage.html) | RAG, pgvector, hybrid search, eval | 55–65 ч |

Суммарно ~380–460 часов: **6–9 месяцев при 2–3 часах в день** (14–21 ч/нед), с параллельным английским
треком и mock-интервью.

## Теория проектов

Все теории — отдельные сайты с навигацией, подсветкой кода и кнопкой «скопировать код»:

[01 TaskFlow](./projects/01-taskflow/theory.html) ·
[02 Pulse](./projects/02-pulse/theory.html) ·
[03 Mesh](./projects/03-mesh/theory.html) ·
[04 Ledger](./projects/04-ledger/theory.html) ·
[05 Beacon](./projects/05-beacon/theory.html) ·
[06 Operator](./projects/06-operator/theory.html) ·
[07 Gate](./projects/07-gate/theory.html) ·
[08 Sage](./projects/08-sage/theory.html)

Полный `PROJECT.md` в HTML — цель, теория, план M0–M6, Definition of Done и вопросы:

[01 TaskFlow](./projects/01-taskflow/plan.html) ·
[02 Pulse](./projects/02-pulse/plan.html) ·
[03 Mesh](./projects/03-mesh/plan.html) ·
[04 Ledger](./projects/04-ledger/plan.html) ·
[05 Beacon](./projects/05-beacon/plan.html) ·
[06 Operator](./projects/06-operator/plan.html) ·
[07 Gate](./projects/07-gate/plan.html) ·
[08 Sage](./projects/08-sage/plan.html)

Пересобрать HTML-страницы из Markdown (теории 01–08, планы, анализ рынка и миссию):

```bash
python3 scripts/build_theory.py
```

Отдельный раздел PostgreSQL собирается из `reference/research/postgresql/`:

```bash
python3 scripts/build_postgresql.py
```

`theory.html` содержит только §3, `plan.html` — весь `PROJECT.md`. Оба файла генерируются из Markdown;
проверка без записи — `python3 scripts/build_theory.py --check`.

Общая шапка с выпадающими меню и метатеги живут в `scripts/site_shell.py`. Рукописные уроки
синхронизируются с ней командой `python3 scripts/apply_site_shell.py` (проверка — `--check`).
Поиск, `sitemap.xml`, `robots.txt` и `404.html` собираются из готовых страниц:

```bash
python3 scripts/build_site_meta.py          # search-index.json, sitemap, robots, 404
python3 scripts/check_shell.py              # шапка, skip-link, meta, один h1
```

## PostgreSQL

[PostgreSQL для Go-бэкенда](./postgresql/index.html) — отдельный раздел, который углубляет SQL-темы
проектов 01, 02, 04, 05 и 08:

- шесть блоков: SQL, схема, транзакции, идемпотентность, производительность и Go-экосистема;
- 44 задания в сквозном мини-ledger и трекер практики;
- шпаргалка по `psql`, индексам, `EXPLAIN`, SQLSTATE и pgx;
- тест из 18 вопросов и прогресс по блокам в `localStorage`.

Материал сверен с PostgreSQL 19.0; примеры совместимы с 18+. Канонический Markdown —
`reference/research/postgresql/`.

## Проверка знаний

[Тест](./lessons/0009-knowledge-check.html) — 24 вопроса, по три на проект. После каждого ответа показывается
объяснение, в конце — результат и рекомендация. 80%+ — можно переходить к mock-интервью; 60–79% — вернуться
к слабым темам; ниже 60% — перечитать теорию и повторить тест через день.

[Тест по PostgreSQL](./postgresql/test.html) — 18 вопросов по шести блокам с объяснениями и отдельным
лучшим результатом.

## Q&A

[Вопросы и ответы](./lessons/0010-qa.html) — 34 коротких ответа по Go, HTTP/PostgreSQL, Kafka, gRPC/K8s,
финтеху, observability, TLS, RAG и карьере. Есть поиск по вопросам и ответам, «Развернуть все» и
«Свернуть все».

## Документация

- [Индекс документации](./docs/INDEX.md) — одна точка входа ко всем документам.
- [Гид по сайту](./reference/site-guide.html) — навигация, прогресс, тесты, мобильная версия, деплой.
- [Анализ рынка](./reference/market.html) — HTML-версия `go_middle_market.md`, срез 04.12.2026.
- [Миссия](./reference/mission.html) — HTML-версия `MISSION.md`: цель и границы курса.
- [DEPLOY.md](./DEPLOY.md) — GitHub Pages, Actions, локальный сервер, проверка после деплоя.
- [CONTENT-AUDIT.md](./CONTENT-AUDIT.md) — фактические исправления и проверка планов.
- [DOC-AUDIT.md](./docs/DOC-AUDIT.md) — полный аудит теории: метрики, пробелы, бэклог.
- [STYLE-GUIDE.md](./docs/STYLE-GUIDE.md) — контракт раздела теории и языковая политика.
- [AI-WORKFLOW.md](./docs/AI-WORKFLOW.md) — скиллы, промпт и проверяемые примеры кода.
- [LITERATURE-PLAN.md](./docs/LITERATURE-PLAN.md) — план дополнения теории: карточки тем,
  ресёрч, встраивание и проверки.
- [Research notes](./reference/research/index.md) — доказательная база P1: Go, HTTP, PostgreSQL
  и следующие треки.
- [PostgreSQL: учебный курс](./reference/research/postgresql/README.md) — 6 блоков, практика на
  Docker, шпаргалка и проверенные первоисточники.
- [PostgreSQL: HTML-раздел](./postgresql/index.html) — навигация, практика, шпаргалка, тест и прогресс.

## Прогресс

На странице маршрута есть общий progress bar, статусы проектов и кнопка «Продолжить». В каждом проекте —
чек-лист теории и milestone'ов, следующая точка и заметка. Прогресс хранится в `localStorage` браузера;
для переноса на другое устройство используйте **Экспорт/Импорт** на маршруте.

## Аудит контента

Фактические исправления и проверка планов: [`CONTENT-AUDIT.md`](./CONTENT-AUDIT.md).

## Принципы

- **Один проект = один артефакт портфолио**, а не учебная песочница.
- **Теория только под практику**: сначала концепция, затем milestone с acceptance-критериями.
- **Retrieval practice**: quiz в каждом брифинге, mock-интервью после проекта.
- **Язык:** учебный текст — русский; код, имена, термины и коммиты — английский; mock-интервью
  постепенно переводим на английский.
- **Проверяемость**: Definition of Done, тесты, CI, нагрузочный тест, runbook.
- **Рынок → проект**: каждое требование из анализа привязано к конкретному проекту
  ([карта стека](./reference/stack-map.html)).

## Статус

Курс спроектирован, проекты не начаты. На сайте уже доступны маршрут, восемь брифингов, восемь теорий,
тест на 24 вопроса, Q&A на 34 вопроса и трекер прогресса. Первый шаг — диагностика в
[маршруте](./lessons/0000-course-map.html#diagnostic) и M0 проекта 01.
