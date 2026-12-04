# Middle Go — практический курс из 8 проектов

Рабочее пространство обучения для перехода **C++ → Go** и получения **удалённой работы за рубежом**.
Собрано по анализу рынка [`go_middle_market.md`](./go_middle_market.md) (срез 04.12.2026). Текущая работа
в РФ — мост и финансовый буфер; все 8 проектов и темы сохраняются.

## Быстрый старт

1. Откройте [`lessons/0000-course-map.html`](./lessons/0000-course-map.html) — маршрут, диагностика, ритм.
2. Прочитайте [`MISSION.md`](./MISSION.md) — зачем всё это.
3. Начните с [`lessons/0001-project-taskflow.html`](./lessons/0001-project-taskflow.html).
4. Теория проекта — в [`projects/01-taskflow/theory.html`](./projects/01-taskflow/theory.html),
   план — в [`projects/01-taskflow/PROJECT.md`](./projects/01-taskflow/PROJECT.md).

## Как устроен курс

```
lessons/                 # брифинги: 15–20 минут, теория + quiz
projects/NN-name/
  PROJECT.md             # ГЛАВНЫЙ ФАЙЛ: теория + архитектура + план M0–M6
  README.md              # как запустить, статус
reference/               # карта стека, словарь, Go-шпаргалка
assets/                  # общий CSS и quiz-виджет
learning-records/        # что реально освоено
MISSION.md               # цель и границы
RESOURCES.md             # первоисточники и сообщества
GLOSSARY.md              # канонические термины
NOTES.md                 # предпочтения и открытые вопросы
```

## Восемь проектов

| № | Проект | Что доказывает | Время |
|---|---|---|---|
| 01 | [TaskFlow](./lessons/0001-project-taskflow.html) | REST, PostgreSQL, тесты, Docker, CI | 40–50 ч |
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

Пересобрать HTML-теории 02–08 после правок Markdown:

```bash
python3 scripts/build_theory.py
```

Проект 01 имеет ручную версию `theory.html` (с дополнительным Dockerfile-примером) и не перегенерируется.

## Прогресс

На странице маршрута есть общий progress bar, статусы проектов и кнопка «Продолжить». В каждом проекте —
чек-лист теории и milestone'ов, следующая точка и заметка. Прогресс хранится в `localStorage` браузера;
для переноса на другое устройство используйте **Экспорт/Импорт** на маршруте.

## Принципы

- **Один проект = один артефакт портфолио**, а не учебная песочница.
- **Теория только под практику**: сначала концепция, затем milestone с acceptance-критериями.
- **Retrieval practice**: quiz в каждом брифинге, mock-интервью после проекта.
- **English by default**: README, коммиты и документация — на английском; mock-интервью постепенно тоже.
- **Проверяемость**: Definition of Done, тесты, CI, нагрузочный тест, runbook.
- **Рынок → проект**: каждое требование из анализа привязано к конкретному проекту
  ([карта стека](./reference/stack-map.html)).

## Статус

Курс спроектирован, проекты не начаты. Первый шаг — диагностика в
[маршруте](./lessons/0000-course-map.html#diagnostic) и M0 проекта 01.
