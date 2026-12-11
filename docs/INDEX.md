# Индекс документации Middle Go

**Дата:** 08.12.2026
**Назначение:** одна точка входа, чтобы не искать документы по репозиторию.

## 1. Быстрый старт

| Документ | Зачем |
|---|---|
| [README](../README.md) | Что это, быстрый старт, восемь проектов |
| [Маршрут курса](../lessons/0000-course-map.html) | Диагностика, прогресс, порядок проектов |
| [Миссия](../reference/mission.html) | Цель, критерии успеха, границы |
| [Гид по сайту](../reference/site-guide.html) | Навигация, прогресс, мобильная версия, деплой |

## 2. Теория и планы

Для каждого проекта есть два HTML-слоя: `theory.html` — §3 теория, `plan.html` — весь `PROJECT.md`.

| Проект | Теория | План и теория | Канонический Markdown |
|---|---|---|---|
| 01 TaskFlow | [theory](../projects/01-taskflow/theory.html) | [plan](../projects/01-taskflow/plan.html) | [PROJECT.md](../projects/01-taskflow/PROJECT.md) |
| 02 Pulse | [theory](../projects/02-pulse/theory.html) | [plan](../projects/02-pulse/plan.html) | [PROJECT.md](../projects/02-pulse/PROJECT.md) |
| 03 Mesh | [theory](../projects/03-mesh/theory.html) | [plan](../projects/03-mesh/plan.html) | [PROJECT.md](../projects/03-mesh/PROJECT.md) |
| 04 Ledger | [theory](../projects/04-ledger/theory.html) | [plan](../projects/04-ledger/plan.html) | [PROJECT.md](../projects/04-ledger/PROJECT.md) |
| 05 Beacon | [theory](../projects/05-beacon/theory.html) | [plan](../projects/05-beacon/plan.html) | [PROJECT.md](../projects/05-beacon/PROJECT.md) |
| 06 Operator | [theory](../projects/06-operator/theory.html) | [plan](../projects/06-operator/plan.html) | [PROJECT.md](../projects/06-operator/PROJECT.md) |
| 07 Gate | [theory](../projects/07-gate/theory.html) | [plan](../projects/07-gate/plan.html) | [PROJECT.md](../projects/07-gate/PROJECT.md) |
| 08 Sage | [theory](../projects/08-sage/theory.html) | [plan](../projects/08-sage/plan.html) | [PROJECT.md](../projects/08-sage/PROJECT.md) |

## 3. Справочники

| Документ | Зачем |
|---|---|
| [Карта стека](../reference/stack-map.html) | Требование рынка → проект → артефакт |
| [Словарь](../reference/glossary.html) | 60 терминов с «не путать» |
| [Go-шпаргалка](../reference/go-cheatsheet.html) | Синтаксис и команды на каждый день |
| [PostgreSQL](../postgresql/index.html) | 6 блоков: SQL, схема, транзакции, outbox, EXPLAIN, pgx |
| [Практика PostgreSQL](../postgresql/practice.html) | Сквозной мини-ledger, 44 задания |
| [Шпаргалка PostgreSQL](../postgresql/cheatsheet.html) | psql, индексы, планы, SQLSTATE, pgx |
| [Анализ рынка](../reference/market.html) | Вакансии, вилки, требования (срез 04.12.2026) |
| [Миссия](../reference/mission.html) | Зачем курс и что вне scope |

## 4. Проверка знаний

| Документ | Зачем |
|---|---|
| [Тест](../lessons/0009-knowledge-check.html) | 24 вопроса с объяснениями |
| [Тест по PostgreSQL](../postgresql/test.html) | 18 вопросов по шести блокам |
| [Q&A](../lessons/0010-qa.html) | 34 коротких ответа с поиском |

## 5. Research notes

Доказательная база P1: факты, ссылки, следствия для проектов, заблуждения.

- [Индекс research](../reference/research/index.md)
- [Go/runtime](../reference/research/01-go-runtime.md)
- [HTTP/API](../reference/research/02-http-api.md)
- [PostgreSQL](../reference/research/03-postgresql.md)
- [PostgreSQL: учебный курс](../reference/research/postgresql/README.md) — 6 блоков, практика, шпаргалка
- [Kafka](../reference/research/04-kafka-events.md)
- [gRPC/K8s](../reference/research/05-grpc-k8s.md)
- [Финтех](../reference/research/06-fintech-ledger.md)
- [Observability/SRE](../reference/research/07-observability-sre.md)
- [TLS/PKI](../reference/research/08-tls-pki-network.md)
- [RAG/eval](../reference/research/09-rag-llm.md)
- [Learning science/карьера](../reference/research/10-learning-career.md)

## 6. Мета-документация

| Документ | Зачем |
|---|---|
| [AUDIT_REPORT](../AUDIT_REPORT.md) | Единый аудит: глава → пробел → статус; вход для редактуры |
| [BOOK_CONTEXT](../BOOK_CONTEXT.md) | Единый источник правды: стиль, стек, глоссарий, архитектура |
| [OUTLINE](../OUTLINE.md) | Каркас и полное оглавление книги |
| [DOC-AUDIT](DOC-AUDIT.md) | Аудит теории: метрики, пробелы, бэклог |
| [CONCEPT-MAP](CONCEPT-MAP.md) | Темы → понятия → глубина → пробелы → предпосылки |
| [STYLE-GUIDE](STYLE-GUIDE.md) | Как писать теорию: язык, структура, claim-evidence |
| [AI-WORKFLOW](AI-WORKFLOW.md) | Скиллы, готовый промпт и контракт проверяемых примеров |
| [LITERATURE-PLAN](LITERATURE-PLAN.md) | План дополнения теории: карточки тем, ресёрч, встраивание, проверки |
| [READING-TIME](READING-TIME.md) | Время чтения по единой формуле |
| [CONTENT-AUDIT](../CONTENT-AUDIT.md) | История фактических исправлений |
| [DEPLOY](../DEPLOY.md) | GitHub Pages, Actions, проверка после деплоя |
| [RESOURCES](../RESOURCES.md) | Первоисточники и сообщества |
| [GLOSSARY](../GLOSSARY.md) | Канонический список терминов |
| [NOTES](../NOTES.md) | Предпочтения и открытые вопросы |
| [Learning records](../learning-records/0003-doc-architecture.md) | Архитектура документации; 0002 — миссия |

## 7. Сборка и проверки

```bash
python3 scripts/build_theory.py          # теории, plan.html, market.html, mission.html
python3 scripts/build_theory.py --check   # проверка без записи
python3 scripts/build_postgresql.py       # HTML-раздел PostgreSQL
python3 scripts/build_postgresql.py --check
python3 scripts/build_glossary.py         # reference/glossary.html
python3 scripts/build_glossary.py --check
python3 scripts/build_progress.py         # assets/progress-data.js
python3 scripts/build_progress.py --check
python3 scripts/build_reading_time.py     # docs/READING-TIME.md
python3 scripts/build_reading_time.py --check
python3 scripts/check_links.py            # локальные ссылки и якоря
python3 scripts/check_lessons.py          # структура уроков, теста, Q&A
python3 scripts/check_go_examples.py      # компиляция и vet проверяемых go-примеров
node --check assets/*.js
```

CI: `.github/workflows/docs.yml` запускает эти проверки на push/PR.

## 8. Как обновлять

1. Меняйте канонический Markdown: `PROJECT.md`, `MISSION.md`, `go_middle_market.md`, `GLOSSARY.md`.
2. Пересоберите HTML: `python3 scripts/build_theory.py && python3 scripts/build_glossary.py`.
3. Проверьте: `python3 scripts/check_links.py`.
4. Обновите `CONTENT-AUDIT.md`, если изменился факт или структура.
5. Для новой темы сначала добавьте заметку в `reference/research/`, затем — в теорию.
