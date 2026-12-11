# LITERATURE-PLAN: план дополнения теории Middle Go

**Дата:** 11.12.2026
**Статус:** рабочий план. Пополняется темами пользователя; одна тема = одна карточка.
**Область:** `projects/01-taskflow/PROJECT.md` §3 и M0–M3, `GLOSSARY.md`, `docs/CONCEPT-MAP.md`,
`reference/research/*.md`; при необходимости — `lessons/0010-qa.html` и
`reference/go-cheatsheet.html` (отдельным проходом, см. §4.6).
**Связанные документы:** [`BOOK_CONTEXT.md`](../BOOK_CONTEXT.md) (источник правды),
[`docs/STYLE-GUIDE.md`](./STYLE-GUIDE.md) (контракт раздела),
[`docs/AI-WORKFLOW.md`](./AI-WORKFLOW.md) (промпт и проверяемые примеры),
[`OUTLINE.md`](../OUTLINE.md) (структура), [`GLOSSARY.md`](../GLOSSARY.md) (термины),
[`docs/CONCEPT-MAP.md`](./CONCEPT-MAP.md) (глубина тем), [`AUDIT_REPORT.md`](../AUDIT_REPORT.md)
(история пробелов).

---

## 0. Быстрый старт

1. Пользователь дописывает тему в §2.3.
2. Агент превращает её в карточку по шаблону §7 и ставит в бэклог §5.
3. Для запуска выбрать пакет: `A` (M0) — `L-05, L-06, L-07`; `B` (M1) — `L-03, L-04,
   L-01`; `C` (M3) — `L-02`.
4. Вставить промпт из §8 и заменить список карточек.
5. Принять работу по §9 и записать результат в журнал §10.

Если непонятно, с чего начать, — пакет `B`: он даёт самый заметный прирост для главы 01
(middleware, shutdown, `slog`).

---

## 1. Назначение

Этот документ — **техническое задание для исследовательского агента**, а не готовая глава.
Пользователь добавляет тему, агент:

1. проводит ресёрч по первоисточникам;
2. пишет research-заметку с датой и ссылками;
3. встраивает материал в канонический Markdown главы;
4. связывает новый текст с соседними разделами и терминами;
5. пересобирает HTML и прогоняет проверки;
6. возвращает отчёт: что изменено, какие источники, какие риски.

**Что этот план не делает:** не переписывает главу целиком, не меняет нумерацию §1–§7 и
M0–M6, не редактирует сгенерированные `theory.html`/`plan.html` руками, не добавляет
сущности и зависимости, которых нет в `BOOK_CONTEXT.md`.

**Критерий успеха:** читатель после раздела может объяснить механику, воспроизвести пример,
назвать failure modes и ответить на вопрос «почему так, а не иначе»; каждое утверждение
подтверждено источником или помечено как упрощение.

---

## 2. Как пополнять план

### 2.1. Минимальный вход

Пользователь может прислать тему одной строкой, например:

> «добавь про `log/slog` и кастомный handler»

Агент обязан:

1. найти тему в бэклоге §5;
2. если карточки нет — создать её по шаблону §7 и присвоить следующий `L-NN`;
3. уточнить только то, без чего нельзя писать: глава, раздел, аудитория, объём;
4. не начинать ресёрч, пока не зафиксированы «Куда» и «Acceptance».

### 2.2. Правила пополнения

- **ID не переиспользуются.** Новая тема получает следующий свободный номер, даже если старая
  закрыта или отменена.
- **Одна карточка — один атомарный проход.** Если тема распадается на две (например, «JWT» и
  «refresh/revocation»), создаются две карточки со ссылками друг на друга.
- **Приоритет:** `P0` — блокирует milestone; `P1` — нужен для полноты главы; `P2` — улучшение.
- **Пакет** — это набор карточек, которые правят соседние разделы и делаются за один проход,
  чтобы не мержить конфликты: `A` (M0, инфраструктура), `B` (M1, HTTP-скелет), `C` (M3, auth).
- **Зависимости** фиксируются явно: `L-06` зависит от `L-05`; `L-01` и `L-03` делят request ID.
- **Статусы:** `idea` → `ready` → `in-progress` → `review` → `done` → `blocked`.
- **Источник правды — Markdown.** HTML генерируется; правка в HTML будет потеряна.

### 2.3. Входящие темы

Сюда пользователь дописывает новые темы до того, как они станут карточками:

| № | Тема пользователя | Дата | Статус |
|---:|---|---|---|
| 1 | `log/slog`: методы, пример, handler, что сравнивать внутри | 11.12.2026 | → L-01 |
| 2 | JWT: функции, назначение, методы, пример | 11.12.2026 | → L-02 |
| 3 | Middleware помимо handler: recovery, logging и другие | 11.12.2026 | → L-03 |
| 4 | Graceful shutdown: смысл и простой пример | 11.12.2026 | → L-04 |
| 5 | `docker-compose.yml`: что задавать и какие параметры | 11.12.2026 | → L-05 |
| 6 | Запуск БД: что нужно добавить | 11.12.2026 | → L-06 |
| 7 | Заготовка GitHub Actions workflow: что это и что нужно | 11.12.2026 | → L-07 |

---

## 3. Регламент работы агента

### 3.1. Шаг 0. Прочитать канон

Обязательно, до первой правки:

1. `BOOK_CONTEXT.md` — стиль, стек, версии, глоссарий, сущности.
2. `docs/STYLE-GUIDE.md` — контракт §3.x, объём, язык, claim-evidence.
3. `OUTLINE.md` — место раздела в главе и связки с соседями.
4. `GLOSSARY.md` — как называть термины.
5. Целевой `projects/NN-*/PROJECT.md` — текущий текст, соседние §3.x, M-план.
6. `docs/CONCEPT-MAP.md` — текущая глубина темы и пробелы.

Если тема уже закрыта в `AUDIT_REPORT.md` как `closed`, это не значит «не трогать»: карточка
может требовать **углубления** (depth 2 → 3/4), а не повторного создания.

### 3.2. Шаг 1. Зафиксировать текущее состояние

В отчёте и в research-заметке указать:

- что уже есть (абзацы, примеры, источники);
- чего не хватает относительно карточки;
- какие соседние разделы будут затронуты;
- какие термины придётся добавить в глоссарий.

Это защищает от дублей: в главе 01 уже есть graceful shutdown, compose, CI и базовый JWT.
Задача — не переписать заново, а **дополнить и связать**.

### 3.3. Шаг 2. Ресёрч

1. Источники — только первоисточники: `go.dev`, `pkg.go.dev`, `rfc-editor.org`,
   `postgresql.org`, `docs.docker.com`, `docs.github.com`, README проектов.
2. Один факт — один источник; ссылка стоит рядом с утверждением, а не «где-то в конце».
3. Версии фиксируются по `BOOK_CONTEXT.md` §2.1 и проверяются на дату ресёрча:
   Go 1.27, PostgreSQL 19, `golang-jwt/jwt/v5`, Compose v2, GitHub Actions.
4. Если API/флаг/поведение не подтверждается — формулировка ослабляется или удаляется.
5. Research-заметка пишется в `reference/research/`:
   - L-01, L-03, L-04 → раздел в `01-go-runtime.md` или `02-http-api.md`;
   - L-02 → раздел в `02-http-api.md` (auth) или новая `11-auth-jwt.md`;
   - L-05–L-07 → новая `12-infra-ci.md`.
   В заметке: дата, вопрос, короткие ответы, ссылки, следствия для главы, открытые вопросы.
   `reference/research/index.md` обновляется, если появился новый файл.
6. Блоги-пересказы, Stack Overflow и статьи-компиляции — не источник. Они могут только
   подсказать, что искать.

#### 3.3.1. Формат research-заметки

```markdown
## <Тема>

- **Дата:** DD.MM.YYYY
- **Вопрос:** что именно проверяем.
- **Короткий ответ:** 2–4 предложения.
- **Детали:** сигнатуры, поведение, версии, ограничения.
- **Следствия для главы:** что добавить, что убрать, где сослаться.
- **Источники:** ссылка 1 (что подтверждает), ссылка 2.
- **Открытые вопросы:** что осталось неподтверждённым.
```

### 3.4. Шаг 3. Черновик раздела

Каждый ключевой §3.x собирается по полному шаблону `STYLE-GUIDE.md` §3.1:

1. **Зачем это знать** — проблема и место в проекте.
2. **Mental model** — образ, по которому можно предсказать поведение.
3. **Механика** — шаги, состояния, гарантии, ограничения.
4. **Worked example** — вход → шаг → результат → проверка.
5. **Failure modes** — причина → симптом → как починить.
6. **Trade-offs** — таблица «решение / плюсы / минусы / когда выбирать».
7. **Проверь себя** — 1–2 вопроса на retrieval.
8. **Источники** — 1–3 аннотированных первоисточника.

Обзорная тема — по краткому шаблону §3.2 (100–150 слов). Ключевая — 250–400 слов на
подраздел; если не помещается, делится на два подраздела, а не сжимается механика.

### 3.5. Шаг 4. Связность

Это обязательная часть, а не «полировка»:

- **Переходы.** Каждый новый подраздел начинается с одного предложения, которое объясняет,
  почему он идёт после предыдущего (причина, контраст, следствие, ограничение). Не начинать
  с «Теперь рассмотрим».
- **Кросс-ссылки.** Новый текст ссылается на родственные разделы и принимает ссылки от них:
  §3.2 (HTTP/middleware) ↔ §3.9 (auth) ↔ §3.10 (логи) ↔ §3.7 (Docker/CI).
- **Один канонический раздел.** Если тема уже есть в другом месте, не копировать: дать ссылку
  и короткое уточнение. Например, request ID живёт в §3.10, а middleware только вызывает
  `slog.With`.
- **Термины.** Новый термин определяется при первом употреблении и сверяется с `GLOSSARY.md`;
  если его там нет — добавить строку в нужную таблицу, а не объяснять только в главе.
- **Единые обозначения.** `handler`, `middleware`, `Handler`, `Record`, `claims`, `service`,
  `healthcheck` — так, как в `BOOK_CONTEXT.md` §3 и существующем тексте.
- **Без дублей кода.** Один и тот же пример не должен появляться в §3.2, §3.7 и §3.10 в трёх
  вариантах. Выбрать дом, остальное — ссылка.

### 3.6. Шаг 5. Примеры кода

- Полный `package main` только на stdlib; первая строка — `// verified: go build` или
  `// verified: go test`. Такой пример должен собираться в `scripts/check_go_examples.py`.
- Фрагмент с внешним пакетом (`golang-jwt`, `pgx`, `chi`, `kgo`, `grpc`,
  `controller-runtime`) не маркируется `verified`: это иллюстрация, а не проверяемый артефакт.
- Если для темы нужен «как это работает под капотом», можно дать stdlib-реализацию
  (например, HS256 JWT на `crypto/hmac`), но пометить «упрощение» и объяснить, чего в ней нет.
- Никаких выдуманных функций, флагов и полей. Если сигнатура не подтверждена — дать
  псевдокод с пометкой или только текстовое описание.
- Секреты — только плейсхолдеры (`<secret>`, `${JWT_SECRET}`), не реальные значения.
- Вывод ошибок/команд — отдельным блоком `text`, с ожидаемым результатом.

### 3.7. Шаг 6. Сопутствующие обновления

| Документ | Когда обновлять | Что именно |
|---|---|---|
| `GLOSSARY.md` | новый термин | строка `Термин / как пишем / определение / не путать` |
| `BOOK_CONTEXT.md` §3.2 | новая сущность проекта | только если она реально появляется в тексте |
| `docs/CONCEPT-MAP.md` | тема стала глубже | поднять балл глубины и убрать пробел |
| `OUTLINE.md` | новый §3.x | добавить строку в таблицу главы (только с разрешения) |
| `AUDIT_REPORT.md` | закрыт/углублён пробел | статус + доказательство, не удалять строки |
| `lessons/0010-qa.html` | вопрос стал типовым | отдельным проходом; HTML не генерируется из Markdown |
| `reference/go-cheatsheet.html` | нужен быстрый сниппет | отдельным проходом; `book-editor` не пишет в `reference/*.html` |

### 3.8. Шаг 7. Сборка и проверки

```bash
python3 scripts/build_theory.py            # theory.html и plan.html из PROJECT.md
python3 scripts/build_glossary.py          # reference/glossary.html
python3 scripts/build_reading_time.py      # docs/READING-TIME.md
python3 scripts/check_links.py             # локальные ссылки и якоря
python3 scripts/check_go_examples.py       # компиляция verified-примеров
python3 scripts/build_site_meta.py         # search-index, sitemap, robots, 404
python3 scripts/check_shell.py             # шапка, meta, один h1
node --check assets/*.js
```

Если агент не имеет права запускать shell (например, `book-editor`), он обязан вынести эти
команды в раздел «Требует проверки» отчёта, а не утверждать, что всё зелёное.

### 3.9. Шаг 8. Отчёт

Формат — шесть блоков, без вступлений:

1. **Что сделано** — карточки, разделы, объём.
2. **Источники** — по одному на ключевое утверждение, с датой.
3. **Изменения** — что было → что стало, по подразделам.
4. **Связность** — какие ссылки добавлены, какие дубли убраны.
5. **Риски** — версии, ссылки, HTML, неподтверждённые факты.
6. **Требует проверки** — команды и места, которые должен прогнать основной агент.

---

## 4. Канон, стиль и ограничения

### 4.1. Файлы

- **Канон:** `projects/01-taskflow/PROJECT.md` (Markdown).
- **Генерируется:** `projects/01-taskflow/theory.html`, `plan.html` — не редактировать.
- **Справочники:** `reference/go-cheatsheet.html`, `lessons/*.html` — ручные HTML; туда пишет
  только тот, кому это разрешено. Для `book-editor` это запрещено (§7 его промпта).
- **Research:** `reference/research/*.md` — можно и нужно; это доказательная база.

### 4.2. Версии

| Технология | Версия | Где проверить |
|---|---|---|
| Go | 1.27 | `BOOK_CONTEXT.md` §2.1, `go.dev/dl` |
| `log/slog` | stdlib Go 1.21+ | `pkg.go.dev/log/slog` |
| `golang-jwt/jwt` | v5 (уточнить patch) | `pkg.go.dev/github.com/golang-jwt/jwt/v5` |
| PostgreSQL | 19 (`postgres:19-alpine`) | `BOOK_CONTEXT.md` §2.1, Docker Hub |
| Compose | v2, Compose Spec | `docs.docker.com/compose/compose-file/` |
| GitHub Actions | актуальный синтаксис | `docs.github.com/en/actions` |

Версия в тексте — только если она меняет поведение. Иначе — «текущая стабильная» и ссылка.

### 4.3. Язык и объём

- Текст — русский; код, имена, команды, конфиги — английский.
- Один абзац — одна мысль; средняя длина предложения < 25 слов; не больше 6 предложений.
- Глава 01 уже близка к верхней границе объёма. Поэтому:
  - в `PROJECT.md` — mental model, механика, один worked example, failure modes, trade-offs;
  - полные таблицы API и «шпаргалочные» списки — в `reference/go-cheatsheet.html` или в
    research-заметку, со ссылкой из главы;
  - не дублировать один и тот же код в трёх разделах.
- Если новый материал не помещается в бюджет главы — предложить splitting: новый `§3.x`
  с обновлением `OUTLINE.md`, а не «раздуть» существующий раздел.

### 4.4. Claim-evidence

| Тип утверждения | Как оформлять |
|---|---|
| Факт из спецификации | inline-ссылка на RFC/docs + парафраз |
| Поведение библиотеки | `pkg.go.dev` + версия |
| Число/бенчмарк | условия замера + источник + дата |
| Мнение/рекомендация | пометка «мнение» + почему |
| Упрощение курса | пометка «упрощение» + что именно упрощено |

Если claim нельзя подтвердить — ослабить или удалить.

### 4.5. Терминологическая точность

Пользовательские формулировки могут быть неточными; агент обязан привести их к канону:

- «методы помимо хендлеров» → **middleware** (обёртка вокруг `http.Handler`); recovery и
  logging — это middleware. В gRPC аналог — **interceptor**.
- «handler» → `http.Handler`/`HandlerFunc` (конечная точка) vs `slog.Handler` (приёмник
  логов). Это разные интерфейсы; путать нельзя.
- «JWT-функции» → функции сервиса (`IssueAccess`, `ParseAccess`, …) vs методы библиотеки
  (`NewWithClaims`, `ParseWithClaims`, …). В тексте различать.
- «заготовка workflow» → workflow-файл с job `build`, который запускается на `push` и
  `pull_request`, но пока не содержит шагов сборки; он должен давать зелёный статус.

### 4.6. Ограничения инструментов

- `book-editor` умеет `webfetch` только для доменов из своего allowlist. Для L-05–L-07 нужны
  `docs.docker.com`, `docs.github.com`, `hub.docker.com`; их нет в списке. Варианты:
  1. расширить allowlist агента (осознанное изменение конфига);
  2. запустить эти карточки общим агентом с `webfetch`;
  3. собрать факты вручную и передать агенту как research-заметку.
- `book-editor` не запускает shell. Сборку и проверки выполняет основной агент или человек.
- Если правится `reference/go-cheatsheet.html` или `lessons/0010-qa.html`, это отдельный
  проход с другим агентом/разрешением; в отчёте указать, что осталось.

---

## 5. Бэклог

### 5.1. Текущие карточки

| ID | Тема | Куда | Приоритет | Пакет | Объём | Зависит от | Статус |
|---|---|---|---|---|---|---|---|
| L-01 | `log/slog`: методы, handler, примеры | 01 §3.10 | P0 | B (M1) | 700–900 слов, 2 примера | L-03 (request ID) | done |
| L-02 | JWT: назначение, функции, API, пример | 01 §3.9 | P0 | C (M3) | 600–800 слов, 2 примера | L-03 (middleware) | done |
| L-03 | Middleware: recovery, logging и другие | 01 §3.2 | P0 | B (M1) | 500–700 слов, 2 примера | — | done |
| L-04 | Graceful shutdown: смысл и пример | 01 §3.2 | P1 | B (M1) | 300–450 слов, существующий пример | L-03 | done |
| L-05 | `docker-compose.yml`: ключи и запуск | 01 §3.7 | P1 | A (M0) | 500–700 слов, 1 yaml | — | done |
| L-06 | PostgreSQL в compose: запуск БД | 01 §3.7 + M0/M2 | P1 | A (M0) | 350–500 слов, 1 yaml | L-05 | done |
| L-07 | GitHub Actions: заготовка и CI | 01 §3.7 + M0 | P1 | A (M0) | 400–550 слов, 1 yaml | — | done |

### 5.2. Порядок выполнения

Рекомендуемые пакеты, чтобы не править одни и те же абзацы дважды:

1. **Пакет A (M0, инфраструктура):** L-05 → L-06 → L-07.
   Сначала объяснить compose, затем БД внутри него, затем workflow. Все три живут в §3.7 и
   M0; один проход даёт согласованный пример.
2. **Пакет B (M1, HTTP-скелет):** L-03 → L-04 → L-01.
   Сначала middleware (место для recovery/logging), затем shutdown (жизненный цикл), затем
   `slog` (что именно логирует middleware). Request ID пишется один раз в L-03/L-01.
3. **Пакет C (M3, auth):** L-02.
   JWT опирается на middleware из L-03; пример использует `slog` из L-01 (не логировать токен).

Если пользователь хочет быстрый видимый результат — начать с L-03/L-04 (M1), затем L-01.

### 5.3. Что не входит в этот план

- Переписывание глав 02–08 (отдельные аудиты).
- Новые зависимости в проект (chi, zap, viper, wire).
- Замена stdlib на фреймворки.
- Полный курс по Docker/Kubernetes/GitHub Actions: только минимум для TaskFlow.
- Секреты, реальные ключи, production-конфиги.

---

## 6. Карточки

### L-01. `log/slog`: методы, handler и примеры

**Приоритет:** P0 · **Пакет:** B (M1) · **Куда:** `projects/01-taskflow/PROJECT.md` §3.10
«Конфиг, логи, наблюдаемость» · **Объём:** 700–900 слов, 2 примера кода.

#### Сейчас

В §3.10 есть: JSON как режим прода, request ID через `slog.With`, PII/уровни, таблица
trade-offs, источники. Нет:

- таблицы методов `Logger` и их назначения;
- контракта `slog.Handler` (четыре метода, `Record`, `HandlerOptions`);
- примера кастомного handler;
- ответа на вопрос «что можно сравнивать внутри handler и как понять, какой метод вызвал».

#### Цель

Читатель должен уметь:

1. выбрать `Debug/Info/Warn/Error/Log/LogAttrs` и понять, чем они отличаются;
2. подключить `slog.NewJSONHandler`/`NewTextHandler` и `slog.New`;
3. написать свой `Handler`, который фильтрует, дополняет или редактирует записи;
4. понимать, что handler видит `Level`, `Message`, `Time`, `PC`, атрибуты — но **не имя
   метода** `Info`/`InfoContext`;
5. не логировать секреты и не ломать структуру атрибутов.

#### Что исследовать

- Точный набор методов `*slog.Logger` в Go 1.27: `Debug`, `Info`, `Warn`, `Error`, `Log`,
  `LogAttrs`, `DebugContext`, `InfoContext`, `WarnContext`, `ErrorContext`, `With`,
  `WithGroup`, `Enabled`, `Handler`.
- Уровни: `LevelDebug` (-4), `LevelInfo` (0), `LevelWarn` (4), `LevelError` (8);
  `Leveler`, `LevelVar` (динамическое изменение уровня).
- `Attr` и конструкторы: `String`, `Int`, `Int64`, `Uint64`, `Float64`, `Bool`, `Time`,
  `Duration`, `Any`, `Group`; `LogValuer` и `Value.Resolve`.
- `Handler`:

  ```go
  type Handler interface {
      Enabled(context.Context, Level) bool
      Handle(context.Context, Record) error
      WithAttrs(attrs []Attr) Handler
      WithGroup(name string) Handler
  }
  ```

- `Record`: `Time`, `Message`, `Level`, `PC`; методы `Add`, `AddAttrs`, `Attrs`, `Clone`,
  `NumAttrs`.
- `HandlerOptions`: `AddSource`, `Level`, `ReplaceAttr`; `NewJSONHandler`, `NewTextHandler`,
  `New`, `Default`, `SetDefault`.
- Как handler определяет источник: `Record.PC` + `runtime.CallersFrames`; `AddSource`
  добавляет атрибут `source`. **Имя метода логирования в `Record` не передаётся.**
- Конкурентность: `Handle` может вызываться из нескольких горутин; `WithAttrs`/`WithGroup`
  должны возвращать новый handler, а не мутировать общий; `Record.Clone` нужен, если
  запись сохраняется после `Handle`.
- `ReplaceAttr` для редактирования/удаления полей (пароли, токены, `source`).
- Ошибки: `!BADKEY`, непарные аргументы, `slog.Any` с несериализуемым значением,
  `LogValuer` с паникой, `SetDefault` и глобальный логгер.
- Сравнение с `log`: уровни, атрибуты, handler; с zap/zerolog — только обзор, без добавления
  зависимости.

#### Что добавить

Внутри §3.10 — три подблока (можно `####`, не меняя нумерацию §3.x):

1. **«API: Logger, Level, Attr».** Таблица «метод → что делает → когда использовать»;
   уровни; `With`/`WithGroup`; `LogAttrs` для типизированных атрибутов; `Enabled` для
   дорогих вычислений.
2. **«Handler: контракт и подключение».** Схема `Logger → Handler.Enabled → Handler.Handle →
   Writer`; четыре метода; `Record`; `HandlerOptions`; JSON vs Text; `AddSource`; кастомный
   handler.
3. **«Что видит handler».** Явно: `Level`, `Message`, `Time`, `PC`, атрибуты. Нельзя узнать
   `Info` vs `InfoContext`; можно сравнить уровень и восстановить caller по `PC`. Если нужен
   именно метод — оборачивать вызов на стороне кода, а не читать его в handler. Таблица:

   | Что сравнить | Как | Зачем |
   |---|---|---|
   | уровень | `r.Level == slog.LevelError`, `>= slog.LevelWarn` | фильтр, маршрутизация |
   | сообщение | `switch r.Message`, `strings.Contains` | особые события |
   | caller | `runtime.CallersFrames([]uintptr{r.PC})` | файл/функция/строка |
   | атрибуты | `r.Attrs(func(a slog.Attr) bool { ... })` | редактирование, redaction |
   | имя метода | нельзя | в `Record` не передаётся |

#### Примеры кода

1. **Базовый JSON-логгер** (verified, stdlib): `slog.New(slog.NewJSONHandler(os.Stdout,
   &slog.HandlerOptions{Level: slog.LevelInfo, AddSource: true}))`, `logger.With("request_id",
   id)`, `logger.WithGroup("http").Info("request", "method", r.Method, "path", r.URL.Path,
   "status", 200)`. Показать вывод `text`-блоком.
2. **Кастомный handler** (verified, stdlib): структура с `io.Writer` и `minLevel`;
   `Enabled` сравнивает уровень; `Handle` проверяет `r.Level`, достаёт caller через
   `runtime.CallersFrames([]uintptr{r.PC})`, перебирает `r.Attrs`, редактирует/скрывает
   ключ `password`, пишет строку; `WithAttrs` и `WithGroup` возвращают копию с добавленными
   полями. Показать, что `WithGroup` не теряет вложенность.
3. **Опционально:** `LogValuer` для типа `Secret`, который печатает `"***"`; `ReplaceAttr`
   для удаления `source` в проде.

Не добавлять пример с `slog.SetDefault` в библиотеке — только в `main`, иначе тесты
становятся зависимыми от глобального состояния.

#### Связность

- §3.2: middleware logging вызывает `logger.Info` с `request_id`; ссылка на L-03, не
  дублировать middleware.
- §3.9: не логировать `Authorization`, токены, пароли; ссылка на PII-абзац.
- §3.7: в CI логи — JSON, чтобы их можно было парсить; ссылка на workflow L-07.
- 03 §3.2: gRPC interceptors логируют по тем же правилам; кросс-ссылка.
- 05 §3.8: трейсы и логи; `trace_id` — следующий уровень, не смешивать с `request_id`.
- `GLOSSARY.md`: добавить `Handler`, `Record`, `Attr`, `LogValuer`, если они используются в
  тексте; `slog` уже есть.
- `docs/CONCEPT-MAP.md` §2.1: поднять глубину `slog` с 2 до 3.

#### Источники

- `pkg.go.dev/log/slog` — API, `Handler`, `Record`, `HandlerOptions`.
- `go.dev/blog/slog` — официальный обзор структурированного логирования.
- `go.dev/doc` / release notes Go 1.21 — появление `slog`.
- `pkg.go.dev/runtime#CallersFrames` — восстановление caller по `PC`.

#### Acceptance

- [ ] Таблица покрывает все методы `Logger`, которые есть в Go 1.27.
- [ ] Объяснены четыре метода `Handler` и поля `Record`.
- [ ] Кастомный handler компилируется и не теряет атрибуты при `WithAttrs`/`WithGroup`.
- [ ] Явно сказано: имя метода логирования handler не видит; сравнивать можно уровень,
      сообщение, атрибуты и `PC`.
- [ ] Нет дубля request ID middleware; есть ссылка на L-03.
- [ ] Примеры не логируют секреты; `LogValuer`/`ReplaceAttr` упомянуты.
- [ ] Все новые термины — в `GLOSSARY.md`.

---

### L-02. JWT: назначение, функции, API и пример

**Приоритет:** P0 · **Пакет:** C (M3) · **Куда:** `projects/01-taskflow/PROJECT.md` §3.9
«Аутентификация и авторизация» · **Объём:** 600–800 слов, 2 примера кода.

#### Сейчас

В §3.9 есть: структура `header.claims.signature`, claims `sub/exp/iss/aud/kid`, белый список
`alg`, отзыв, короткий TTL + refresh, RBAC-матрица, tenant isolation, failure modes,
trade-offs. Нет:

- списка функций, которые нужно реализовать в сервисе;
- таблицы методов библиотеки `golang-jwt/jwt/v5`;
- примера выпуска и проверки токена;
- разбора refresh/revocation и хранения токена на клиенте.

#### Цель

Читатель должен уметь:

1. объяснить, зачем JWT и чем он отличается от session;
2. реализовать `IssueAccess`, `IssueRefresh`, `ParseAccess`, `Refresh`, `Revoke` и
   middleware;
3. проверить `alg`, `exp`, `iss`, `aud`, `kid` и подпись;
4. понять, где JWT не подходит (мгновенный отзыв, длинные сессии, хранение в localStorage);
5. не допустить `alg: none`, подмены ключа и утечки секрета.

#### Что исследовать

- RFC 7519: структура, claims, `typ`, `alg`; base64url — это кодирование, не шифрование.
- RFC 8725 (JWT BCP): алгоритмная путаница, `none`, key confusion, ограничения.
- `golang-jwt/jwt/v5` (точные сигнатуры проверить на pkg.go.dev):
  - `NewWithClaims(method, claims, opts ...TokenOption) *Token`;
  - `Token.SignedString(key) (string, error)`;
  - `Parse(tokenString, keyFunc, opts...) (*Token, error)`;
  - `ParseWithClaims(tokenString, claims, keyFunc, opts...) (*Token, error)`;
  - `ParserOption`: `WithValidMethods`, `WithIssuer`, `WithAudience`, `WithSubject`,
    `WithExpirationRequired`, `WithIssuedAt`, `WithNotBeforeRequired`, `WithLeeway`,
    `WithTimeFunc`, `WithoutClaimsValidation`;
  - `RegisteredClaims`, `NewNumericDate`, `SigningMethodHS256`, `SigningMethodRS256`,
    `SigningMethodEdDSA`;
  - ошибки: `ErrTokenExpired`, `ErrTokenMalformed`, `ErrTokenSignatureInvalid`,
    `ErrTokenNotValidYet`, `ErrTokenInvalidAudience`, `ErrTokenInvalidIssuer`,
    `ErrTokenRequiredClaimMissing`.
- HS256 vs RS256/EdDSA: один сервис vs несколько сервисов, обмен публичным ключом,
  `kid` и ротация.
- Claims: `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, `jti`; `WithLeeway` для часового
  расхождения.
- Отзыв: короткий TTL + refresh; stateful denylist по `jti`; таблица `sessions`/`refresh_tokens`
  (согласовать с `BOOK_CONTEXT.md` §3.2, не выдумывать сущность).
- Refresh: opaque-токен в БД (хеш) vs JWT-refresh; ротация при каждом refresh; reuse detection.
- Хранение на клиенте: `Authorization: Bearer` в памяти; httpOnly+Secure cookie и CSRF;
  почему localStorage уязвим к XSS.
- Тестирование: фиксированное время (`jwt.WithTimeFunc`), expired/wrong alg/wrong aud/
  tampered signature; table-driven.

#### Что добавить

1. **«Зачем и где используется».** Login выдаёт access + refresh; middleware проверяет
   access; refresh продлевает; logout отзывает. Одна схема потока.
2. **«Структура и claims».** Таблица claim → смысл → обязателен ли → что будет, если не
   проверить.
3. **«Функции сервиса».** Таблица:

   | Функция | Вход | Выход | Ошибки |
   |---|---|---|---|
   | `IssueAccess` | user, team, role, TTL | подписанный JWT | ошибка подписи |
   | `IssueRefresh` | user, session ID, TTL | opaque/refresh | ошибка записи |
   | `ParseAccess` | token, ожидаемые `iss/aud` | claims | expired/invalid/malformed |
   | `Refresh` | refresh, session ID | новая пара | revoked/expired/reuse |
   | `Revoke` | session ID / `jti` | — | not found |
   | `AuthMiddleware` | `http.Handler` | `http.Handler` | 401 |
   | `RequireRole` | роль | middleware | 403 |

4. **«Библиотека: методы».** Таблица методов `golang-jwt/jwt/v5` с назначением; отдельно
   `ParserOption`, которые включают проверки.
5. **«Пример».** Сначала stdlib-реализация HS256 (verified) — как устроены три части,
   подпись и проверка `exp`; затем production-пример на `golang-jwt` (не verified).
6. **«Refresh и отзыв».** Почему access короткий; как хранить refresh; что делать при
   компрометации; почему JWT не умеет мгновенный отзыв без состояния.
7. **«Хранение на клиенте».** Bearer в памяти vs cookie; XSS/CSRF; не логировать токен.

#### Примеры кода

1. **stdlib HS256 (verified, `package main`):**
   - header `{"alg":"HS256","typ":"JWT"}`;
   - claims `sub`, `exp`, `iat`, `iss`, `aud`;
   - `base64.RawURLEncoding` для header/payload;
   - `hmac.New(sha256.New, secret)`, `hmac.Equal` для сравнения;
   - проверка `exp` и `alg`; вернуть ошибку.
   Пометить «упрощение»: нет `kid`, ротации, refresh, полноценной библиотеки.
2. **`golang-jwt/jwt/v5` (не verified):**
   - `jwt.NewWithClaims(jwt.SigningMethodHS256, claims)`;
   - `token.SignedString([]byte(secret))`;
   - `jwt.ParseWithClaims(raw, &Claims{}, keyFunc, jwt.WithValidMethods([]string{"HS256"}),
     jwt.WithIssuer("taskflow"), jwt.WithAudience("taskflow-api"),
     jwt.WithExpirationRequired())`;
   - `errors.Is(err, jwt.ErrTokenExpired)`;
   - `token.Header["kid"]` и выбор ключа.
3. **Middleware (не verified):** `Authorization: Bearer`, ровно один заголовок, `401` с
   `WWW-Authenticate: Bearer`, claims в context, отказ при ошибке; не логировать токен.

#### Связность

- §3.2 / L-03: middleware auth встаёт после recovery/request ID и до rate limit/handler;
  ссылка на порядок.
- §3.9 RBAC: claims `role`/`team_id` — вход для матрицы; не дублировать матрицу.
- §3.10 / L-01: не логировать `Authorization`, `password`, `refresh_token`.
- 03 §3.2: auth-сервис и интерсепторы; JWT как вариант между сервисами.
- 07 §3.2: mTLS vs JWT; не смешивать транспортную и пользовательскую аутентификацию.
- `GLOSSARY.md`: `JWT`, `access token`, `refresh token`, `claims`, `kid` — проверить и
  дополнить определения.
- `BOOK_CONTEXT.md` §3.2: если вводится `sessions`/`refresh_tokens`, добавить сущность
  только с разрешения и с именем в `snake_case`.

#### Источники

- RFC 7519 (JWT), RFC 8725 (JWT BCP).
- `pkg.go.dev/github.com/golang-jwt/jwt/v5` — точные сигнатуры и ошибки.
- OWASP: JWT/authentication cheat sheets, password storage.
- `pkg.go.dev/crypto/hmac`, `crypto/sha256`, `encoding/base64` — для stdlib-примера.

#### Acceptance

- [ ] Таблица функций сервиса заполнена: вход, выход, ошибки.
- [ ] Таблица методов библиотеки соответствует v5 (сигнатуры проверены).
- [ ] stdlib-пример собирается и действительно проверяет подпись/`exp`.
- [ ] Явно: `alg` из белого списка, `exp`, `iss`, `aud`, `kid`; `none` отвергается.
- [ ] Объяснены refresh, отзыв и хранение на клиенте.
- [ ] Нет реальных секретов; токен не попадает в логи.
- [ ] Есть 3–5 тест-кейсов (expired, wrong alg, wrong aud, tampered, valid).

---

### L-03. Middleware: recovery, logging и другие

**Приоритет:** P0 · **Пакет:** B (M1) · **Куда:** `projects/01-taskflow/PROJECT.md` §3.2
«HTTP-сервер, который не падает» · **Объём:** 500–700 слов, 2 примера кода.

#### Сейчас

В §3.2 есть одно предложение: «Порядок: recover → request ID → logging → auth → rate limit →
handler» и одна фраза про stack/500. Нет:

- определения middleware и сигнатуры;
- списка middleware и их задач;
- примера recovery;
- объяснения порядка и того, что ломается при неверном порядке.

#### Цель

Читатель должен уметь:

1. объяснить, что handler — конечная точка, а middleware — обёртка;
2. написать `func(http.Handler) http.Handler` и собрать цепочку;
3. реализовать recovery, request ID, logging;
4. выбрать порядок под задачу (per-IP vs per-user rate limit, CORS preflight);
5. не потерять `http.Flusher`/`Hijacker` при обёртке `ResponseWriter`.

#### Что исследовать

- `http.Handler`, `http.HandlerFunc`, `ServeHTTP`; сигнатура middleware и chain-helper.
- Стандартные обёртки: `http.StripPrefix`, `http.TimeoutHandler`, `http.MaxBytesHandler`
  (проверить, с какой версии Go), `http.RedirectHandler`.
- Список middleware и задача каждого:
  - **recovery** — panic → stack в лог → 500 без деталей;
  - **request ID** — принять/сгенерировать `X-Request-Id`, положить в context и ответ;
  - **logging** — метод, путь, статус, длительность, байты, request ID; без тел и PII;
  - **auth** — Bearer/JWT, claims в context;
  - **rate limit** — per-IP/per-user/per-route, 429 + `Retry-After`;
  - **CORS** — preflight `OPTIONS`, allow-origin/methods/headers, credentials;
  - **timeout** — `http.TimeoutHandler` или context deadline; помнить о буферизации;
  - **body limit** — `MaxBytesReader` на входе;
  - **security headers** — HSTS, `X-Content-Type-Options`, CSP;
  - **metrics/tracing** — позже, главы 03/05;
  - **gzip** — сжатие, но не для секретов/уже сжатого.
- Порядок и причина:
  - recovery — снаружи, чтобы ловить паники всех внутренних;
  - request ID — до logging, чтобы лог был коррелирован;
  - CORS — до auth, чтобы preflight не требовал токен;
  - auth — до rate limit, если лимит per-user; после, если per-IP;
  - timeout — вокруг handler, не вокруг recovery;
  - body limit — как можно раньше до чтения тела.
- `ResponseWriter` wrapper: сохранение `WriteHeader`, `Write`, `Flush`, `Hijack`, `Push`,
  `ReadFrom`; `http.ResponseController` для таймаутов/стриминга.
- `http.ErrAbortHandler`: не логировать как ошибку, не писать 500.
- Panic в отдельной горутине не ловится middleware — нужен свой recover в горутине.
- Chi vs stdlib: `chi.Use`, группы, `middleware.Recoverer`; не добавлять зависимость без
  объяснения.

#### Что добавить

1. **«Handler и middleware: разница».** Схема «луковицы»:
   `handler = recovery(requestID(logging(auth(rateLimit(mux)))))`.
2. **«Сигнатура и цепочка».** Пример `type Middleware func(http.Handler) http.Handler` и
   `chain(h, mw...)` (verified).
3. **«Таблица middleware».** Название → задача → место в цепочке → что ломается без него.
4. **«Recovery».** Verified-пример: `defer recover`, `debug.Stack()`, `slog.Error`,
   `http.Error(500)`, обработка `http.ErrAbortHandler`.
5. **«Request ID + logging».** Verified-пример: генерация ID (или приём `X-Request-Id`),
   context key, `slog.With`, wrapper для статуса/байтов; ответ с тем же заголовком.
6. **«Порядок».** Таблица «сценарий → правильный порядок → почему».
7. **«Ошибки».** Двойной `WriteHeader`, потеря `Flusher`, auth после recovery, CORS после
   auth, паника в горутине, логирование тела.

#### Примеры кода

1. **Chain + recovery (verified):**
   ```go
   type Middleware func(http.Handler) http.Handler

   func chain(h http.Handler, mw ...Middleware) http.Handler {
       for i := len(mw) - 1; i >= 0; i-- {
           h = mw[i](h)
       }
       return h
   }

   func recovery(next http.Handler) http.Handler {
       return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
           defer func() {
               if rec := recover(); rec != nil {
                   if rec == http.ErrAbortHandler {
                       panic(rec)
                   }
                   slog.Error("panic", "err", rec, "stack", string(debug.Stack()))
                   http.Error(w, "internal error", http.StatusInternalServerError)
               }
           }()
           next.ServeHTTP(w, r)
       })
   }
   ```
   Оформить как полный `package main` с импортами, чтобы пример прошёл `check_go_examples.py`.
2. **Request ID + logging (verified):** context key, `X-Request-Id`, `slog.With`, wrapper
   `statusWriter` с `WriteHeader`/`Write`; логирование `method`, `path`, `status`, `duration`.
   Показать, что wrapper не ломает `http.Flusher` (или честно сказать, что для SSE нужен
   `http.ResponseController`).
3. **Опционально:** CORS preflight и rate limit — только схема/таблица, без полной
   реализации (rate limit уже в §3.6).

#### Связность

- §3.2: встроить вместо одного абзаца, не ломая порядок §3.2 (таймауты → HTTP-семантика →
  routing → middleware → JSON → context → shutdown).
- §3.6: rate limit — ссылка, не дублировать алгоритм token bucket.
- §3.9: auth middleware — ссылка на L-02, не дублировать JWT.
- §3.10 / L-01: logging middleware использует `slog`; один канонический request ID.
- 03 §3.2: gRPC interceptors — та же идея, другой интерфейс; кросс-ссылка.
- 07 §3.5: CORS/security headers — ссылка, не дублировать.

#### Источники

- `pkg.go.dev/net/http` — `Handler`, `HandlerFunc`, `ServeMux`, `ResponseController`,
  `ErrAbortHandler`, `MaxBytesReader`/`MaxBytesHandler`.
- `pkg.go.dev/runtime/debug#Stack`.
- `pkg.go.dev/log/slog` — для logging middleware.
- OWASP CORS/security headers cheat sheets.

#### Acceptance

- [ ] Определение middleware и сигнатура даны до примеров.
- [ ] Цепочка собирается и компилируется; recovery возвращает 500 и логирует stack.
- [ ] Request ID есть и в логе, и в ответе; ссылка на §3.10.
- [ ] Таблица порядка объясняет, почему auth/rate limit/CORS стоят именно так.
- [ ] Упомянуты `Flusher`/`Hijacker`/`ResponseController` и `ErrAbortHandler`.
- [ ] Нет дубля rate limit и JWT; только ссылки.

---

### L-04. Graceful shutdown: смысл и пример

**Приоритет:** P1 · **Пакет:** B (M1) · **Куда:** `projects/01-taskflow/PROJECT.md` §3.2,
блок «Graceful shutdown» · **Объём:** 300–450 слов, существующий verified-пример.

#### Сейчас

Есть полный verified-пример с `signal.NotifyContext`, `ListenAndServe`, `errCh`, `Shutdown`,
`10*time.Second`, `os.Exit(1)` и пояснениями про `stop()`. Не хватает:

- явного определения «graceful vs forced»;
- последовательности шагов и того, что происходит с in-flight запросами;
- budget/timeout и связи с Kubernetes/Compose;
- `Shutdown` vs `Close`;
- теста и типичных ошибок.

#### Цель

Читатель должен уметь:

1. объяснить, что делает `srv.Shutdown(ctx)` и чем он отличается от `Close`;
2. выстроить порядок: readiness → stop accepting → drain → close DB → exit;
3. выбрать таймаут меньше, чем даёт оркестратор;
4. написать тест на shutdown;
5. не потерять in-flight запросы и не повесить деплой.

#### Что исследовать

- `http.Server.Shutdown(ctx)`: перестаёт принимать новые соединения, закрывает idle,
  ждёт активные; возвращает ошибку контекста при таймауте; `Close` рвёт всё сразу.
- `http.ErrServerClosed` — нормальное завершение `ListenAndServe`.
- `signal.NotifyContext` и `SIGINT`/`SIGTERM`; второй сигнал.
- Порядок завершения: снять readiness, остановить listener, дождаться in-flight, закрыть
  `pgxpool`, сбросить логи/трейсы, вернуть код 0.
- Бюджет: HTTP shutdown 10 с; Kubernetes `terminationGracePeriodSeconds` (по умолчанию 30 с)
  + `preStop`; Compose `stop_grace_period`.
- Долгие запросы: SSE/WebSocket/hijacked connections; `RegisterOnShutdown`;
  `http.ResponseController`.
- Тест: `httptest.NewServer` или `net.Listen(":0")`, блокирующий handler, `Shutdown`,
  проверка, что запрос завершился, а новый не принимается.
- Ошибки: `Shutdown` без таймаута; `Close` до `Shutdown`; `os.Exit` в handler; закрытие БД
  раньше in-flight; игнорирование ошибки `ListenAndServe`; отсутствие readiness.

#### Что добавить

1. **Определение.** Graceful shutdown — контролируемое завершение: новые запросы не
   принимаются, текущие доигрываются, ресурсы закрываются, процесс выходит с кодом 0.
2. **Схема/таймлайн.** `SIGTERM → readiness=false → listener closed → drain → DB close →
   exit 0`; при истечении бюджета — `Close` и exit 1.
3. **Разбор существующего примера** построчно: `NotifyContext`, `errCh`, `select`,
   `Shutdown`, `defer cancel`, почему `defer stop()` важен.
4. **`Shutdown` vs `Close`** — таблица.
5. **Бюджет времени** — таблица «HTTP / Compose / Kubernetes / что выбрать».
6. **Что добавить в код в реальном сервисе:** `pool.Close()` после `Shutdown`, readiness
   flip, `RegisterOnShutdown` для фоновых задач.
7. **Тест** — описание кейса, без большого кода.
8. **Failure modes** — причина → симптом → фикс.

#### Примеры кода

- Сохранить существующий verified-пример без изменения семантики; добавить комментарии
  только там, где объясняют шаг.
- Если добавляется `pool.Close()`, показать фрагмент отдельно (не ломая `package main`),
  с пометкой, что это иллюстрация с `pgxpool`.
- Не дублировать пример в `reference/go-cheatsheet.html`; там уже есть краткий вариант.

#### Связность

- §3.6: health/readiness — ссылка; readiness должен стать false до `Shutdown`.
- §3.7 / L-05: `stop_grace_period` в Compose; `docker compose down` не должен рвать запросы.
- 03 §3.2: `GracefulStop()` gRPC — та же идея; сравнение.
- 07 §3.7: graceful reload — не путать с shutdown (reload не завершает процесс).
- `lessons/0010-qa.html` уже содержит короткий ответ; не дублировать, а сослаться.

#### Источники

- `pkg.go.dev/net/http#Server.Shutdown`, `#Server.Close`, `#Server.RegisterOnShutdown`.
- `pkg.go.dev/os/signal#NotifyContext`.
- Kubernetes docs: Pod lifecycle, `terminationGracePeriodSeconds`, `preStop`.
- Docker Compose docs: `stop_grace_period`.

#### Acceptance

- [ ] Определение и таймлайн даны до кода.
- [ ] `Shutdown` vs `Close` — явно.
- [ ] Пример остаётся `// verified: go build`.
- [ ] Объяснён бюджет и связь с K8s/Compose.
- [ ] Есть тест-кейс и failure modes.
- [ ] Нет дубля с cheatsheet/Q&A.

---

### L-05. `docker-compose.yml`: ключи и запуск

**Приоритет:** P1 · **Пакет:** A (M0) · **Куда:** `projects/01-taskflow/PROJECT.md` §3.7
«Docker и CI» · **Объём:** 500–700 слов, 1 yaml.

#### Сейчас

Есть полный compose-пример: `postgres`, one-shot `migrate`, `api`, `healthcheck`,
`depends_on`, volume, комментарий про `${DATABASE_URL}`. Нет:

- объяснения структуры файла и ключей;
- минимального скелета;
- `.env` и интерполяции;
- команд `up/ps/logs/exec/down/config`;
- `restart`, `profiles`, `stop_grace_period`, `init`;
- типичных ошибок (порт, volume, `localhost`, секреты).

#### Цель

Читатель должен уметь:

1. прочитать и объяснить существующий compose-файл;
2. написать минимальный `docker-compose.yml` для одного сервиса;
3. подключить `.env`, healthcheck, volume, depends_on;
4. запускать и диагностировать (`config`, `ps`, `logs`, `exec`, `down`);
5. не коммитить секреты и не путать имя сервиса с `localhost`.

#### Что исследовать

- Compose Spec: `version` устарел в Compose v2; `name`, `services`, `networks`, `volumes`,
  `secrets`, `configs`.
- Ключи сервиса: `image`, `build` (`context`, `dockerfile`, `args`, `target`), `command`,
  `entrypoint`, `environment`, `env_file`, `ports`, `expose`, `volumes`, `depends_on`,
  `healthcheck`, `restart`, `networks`, `profiles`, `deploy.resources`, `logging`,
  `stop_grace_period`, `init`, `user`, `working_dir`, `platform`, `read_only`.
- `healthcheck`: `test`, `interval`, `timeout`, `retries`, `start_period`, `start_interval`,
  `disable`.
- `depends_on`: короткая форма vs long с `condition` (`service_started`, `service_healthy`,
  `service_completed_successfully`).
- Интерполяция: `${VAR}`, `${VAR:-default}`, `${VAR:?error}`, `$$`; `.env` по умолчанию,
  `--env-file`, приоритет shell > `.env`.
- `volumes`: named vs bind; `:ro`; где хранятся данные; `down -v` удаляет.
- Сеть: сервисы видят друг друга по имени; `localhost` внутри контейнера — это сам контейнер.
- Секреты: `.env` + `.env.example`; не коммитить; Docker secrets — не в standalone Compose
  без Swarm.
- Команды: `docker compose config`, `up -d`, `ps`, `logs -f`, `exec`, `down`, `down -v`,
  `pull`, `build`, `restart`.
- `restart: unless-stopped` и почему `always` не всегда нужен.
- `init: true` и `stop_grace_period` для корректного SIGTERM.
- `profiles` для опциональных сервисов (adminer, pgadmin, load test).

#### Что добавить

1. **«Зачем compose».** Один файл = сеть, тома, порядок запуска, healthcheck.
2. **«Минимальный скелет».** Один сервис `postgres` (или `api`), 10–15 строк, с комментариями.
3. **«Ключи».** Таблица: ключ → зачем → значение по умолчанию/пример.
4. **«Разбор существующего файла».** Ссылки на строки/сервисы, не переписывать пример
   целиком; объяснить `migrate`, `depends_on`, `healthcheck`, volume.
5. **«`.env` и интерполяция».** Пример `.env.example`, предупреждение про `${...}` в
   `command` и подстановку на хосте.
6. **«Команды».** Таблица «команда → что делает → когда».
7. **«Ошибки».** Порт занят, старый volume, пароль меняется только при первом init,
   `localhost` вместо имени сервиса, `depends_on` без healthcheck, секрет в git, `latest`.
8. **«Compose vs локальная установка vs K8s».** Краткая таблица trade-offs.

#### Примеры кода

- Минимальный `docker-compose.yml` (yaml) с `services`, `image`, `environment`, `ports`,
  `healthcheck`, `volumes`.
- `.env.example` (bash/text) с `POSTGRES_*`, `DATABASE_URL`, `JWT_SECRET` (плейсхолдер).
- Существующий полный пример не дублировать; дать ссылку на §3.7 и объяснить отличия.
- Все YAML-блоки — с языком `yaml`.

#### Связность

- L-06: БД внутри compose — следующий шаг; не дублировать `postgres`-сервис, а расширить.
- §3.7 Dockerfile: multi-stage, distroless, non-root; ссылка.
- §3.5 testcontainers: альтернатива compose для тестов; ссылка.
- 02/04: многокомпонентный compose (Kafka/Redis/ClickHouse); ссылка на паттерн.
- §3.2 / L-04: `stop_grace_period` и SIGTERM.
- `reference/go-cheatsheet.html`: есть Dockerfile, нет compose; вынести туда краткий
  скелет отдельным проходом (не `book-editor`).

#### Источники

- `docs.docker.com/compose/compose-file/` — спецификация.
- `docs.docker.com/compose/how-tos/environment-variables/` — `.env`, интерполяция.
- `docs.docker.com/reference/cli/docker/compose/` — команды.
- `hub.docker.com/_/postgres` — переменные образа (для L-06).

#### Acceptance

- [ ] Объяснены все ключи, которые есть в примере §3.7.
- [ ] Минимальный скелет валиден и запускается.
- [ ] Есть `.env.example` и предупреждение о секретах.
- [ ] Есть команды диагностики, а не только `up`.
- [ ] Нет дубля полного compose-примера; текст ссылается на него.
- [ ] Ошибки описаны триадой «причина → симптом → фикс».

---

### L-06. PostgreSQL в compose: запуск БД

**Приоритет:** P1 · **Пакет:** A (M0) · **Куда:** `projects/01-taskflow/PROJECT.md` §3.7 и
M0/M2 · **Объём:** 350–500 слов, 1 yaml.

#### Сейчас

В compose-примере есть `postgres:19-alpine`, `POSTGRES_*`, `ports`, `healthcheck` с
`pg_isready`, volume. В M0 — «`docker-compose.yml` с PostgreSQL 19», acceptance — «`docker
compose up -d` поднимает БД». В M2 — `pgxpool` и `DATABASE_URL`. Нет отдельного объяснения:

- какие env обязательны и когда они применяются;
- как проверить готовность БД;
- почему `localhost` внутри `api` не работает;
- как связаны миграции и старт API;
- что делать с существующим volume.

#### Цель

Читатель должен уметь:

1. поднять PostgreSQL одной командой и проверить готовность;
2. подключиться к нему из `api` по имени сервиса;
3. понять, когда применяются `POSTGRES_*` и почему смена пароля не работает на старом volume;
4. накатить миграции один раз до старта API;
5. не публиковать БД в интернет и не коммитить пароль.

#### Что исследовать

- Официальный образ `postgres`: `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`,
  `POSTGRES_INITDB_ARGS`, `PGDATA`; init-скрипты в `/docker-entrypoint-initdb.d`.
- `pg_isready` и healthcheck: `interval`, `timeout`, `retries`, `start_period`.
- Volume: named volume, данные переживают `down`, но не `down -v`; bind mount и права.
- Порты: `5432:5432` vs `127.0.0.1:5432:5432`; конфликт с локальным PostgreSQL.
- DSN: `postgres://user:pass@postgres:5432/db?sslmode=disable`; хост = имя сервиса;
  `sslmode` локально vs прод.
- Миграции: one-shot `goose up`; `service_completed_successfully`; advisory lock; почему
  не из каждой реплики API.
- Readiness: `/readyz` пингует БД с таймаутом; `/healthz` не зависит от БД.
- Секреты: `.env`, не коммитить; `POSTGRES_PASSWORD` применяется только при инициализации.
- Альтернатива для тестов: testcontainers; ссылка на §3.5.

#### Что добавить

1. **«Минимум для БД».** YAML-скелет только `postgres` + volume + healthcheck.
2. **«Env».** Таблица переменных: обязательна/опциональна, что делает, когда применяется.
3. **«Готовность».** `pg_isready`, `depends_on: condition: service_healthy`, `start_period`.
4. **«DSN и сеть».** Схема `api → postgres:5432`; почему не `localhost`; `sslmode`.
5. **«Миграции».** One-shot `migrate`; порядок `postgres healthy → migrate completed → api`;
   почему не в API.
6. **«Проверка».** Команды: `docker compose up -d postgres`, `docker compose ps`,
   `docker compose exec postgres pg_isready -U taskflow`, `psql`.
7. **«Ошибки».** `connection refused`, `password authentication failed`, старый volume,
   порт занят, миграция из двух реплик, `down -v` удалил данные.

#### Примеры кода

- YAML: `postgres`-сервис с `image: postgres:19-alpine`, env, `ports`, `healthcheck`,
  `volumes`.
- Bash: команды проверки.
- Если показывается `DATABASE_URL`, использовать плейсхолдеры и `sslmode=disable` только
  для локального запуска.

#### Связность

- L-05: синтаксис compose — там; здесь только БД и wiring.
- §3.4: `pgxpool`, `MaxConns`, `23505`; ссылка.
- §3.7: полный пример с `migrate`; не дублировать.
- M0: acceptance «`docker compose up -d` поднимает БД» — уточнить, что проверяется
  `pg_isready`, а не только `ps`.
- M2: `DATABASE_URL` и пул — ссылка.
- `reference/research/postgresql/README.md` — практика на Docker; ссылка.

#### Источники

- `hub.docker.com/_/postgres` — env, init scripts, PGDATA.
- `postgresql.org/docs/current/app-pg-isready.html`.
- `docs.docker.com/compose/compose-file/` — healthcheck/depends_on/volumes.
- `github.com/pressly/goose` — CLI и переменные.

#### Acceptance

- [ ] Минимальный YAML поднимает БД и проходит healthcheck.
- [ ] Объяснено, когда применяются `POSTGRES_*`.
- [ ] DSN использует имя сервиса, не `localhost`.
- [ ] Показан порядок миграций и почему one-shot.
- [ ] Есть команды проверки и failure modes.
- [ ] Секреты не в git.

---

### L-07. GitHub Actions: заготовка и первый CI

**Приоритет:** P1 · **Пакет:** A (M0) · **Куда:** `projects/01-taskflow/PROJECT.md` §3.7 и
M0 · **Объём:** 400–550 слов, 1 yaml.

#### Сейчас

В §3.7 есть полный CI YAML: `test` (checkout, setup-go, vet, lint, test, coverage) и `build`
(needs test, buildx, build-push). В M0 — «Заготовка GitHub Actions workflow: job `build` на
`push` и `pull_request`, без шагов сборки». Нет:

- объяснения, что такое workflow/job/step/runner;
- где лежит файл и как он валидируется;
- минимальной заготовки, соответствующей M0;
- перехода от заготовки к полному CI;
- security-правил и кэша.

#### Цель

Читатель должен уметь:

1. объяснить, что такое workflow, job, step, runner, trigger;
2. создать `.github/workflows/ci.yml` с job `build` на `push`/`pull_request`;
3. понять, почему пустой job — это нормальная заготовка, дающая зелёный статус;
4. постепенно добавить checkout, setup-go, vet, lint, test, build;
5. не слить секреты и не дать лишние permissions.

#### Что исследовать

- Синтаксис workflow: `name`, `on`, `permissions`, `env`, `defaults`, `concurrency`,
  `jobs`, `runs-on`, `steps`, `uses`, `run`, `with`, `needs`, `strategy.matrix`,
  `services`, `timeout-minutes`, `if`.
- Триггеры: `push` (branches/paths), `pull_request`, `workflow_dispatch`, `schedule`.
- `actions/checkout@v4`, `actions/setup-go@v5` (`go-version`, `go-version-file`, `cache`).
- Заготовка: job `build`, `runs-on: ubuntu-latest`, один `checkout`, без сборки; зелёный
  статус и место для будущих шагов.
- Полный CI: vet, golangci-lint, `go test -race -count=1`, coverage gate, build image.
- Кэш: `setup-go` cache, Docker GHA cache (`cache-from: type=gha`, `cache-to: type=gha,mode=max`).
- Security: `permissions: contents: read`; pin third-party actions to SHA; не использовать
  `pull_request_target` с недоверенным кодом; fork PR не получает секреты; `GITHUB_TOKEN`
  минимальные права; environment protection для deploy.
- YAML-грабли: отступы, `on` как ключ, `${{ }}`, `run: |`, `working-directory`.
- Локальная проверка: `act` (опционально), `actionlint`, `yamllint`; не путать с `go test`.

#### Что добавить

1. **«Зачем CI».** Воспроизводимость, branch protection, раннее обнаружение.
2. **«Модель».** event → workflow → job → runner → step; схема.
3. **«Заготовка M0».** Полный минимальный YAML:

   ```yaml
   name: ci
   on:
     push:
       branches: [main]
     pull_request:
   permissions:
     contents: read
   jobs:
     build:
       runs-on: ubuntu-latest
       steps:
         - uses: actions/checkout@v4
   ```

   Пояснить: job зелёный, шагов сборки нет; это место для следующих шагов. В полном CI
   (существующий YAML в §3.7) `build` — уже сборка образа; в M0 это только заготовка.
4. **«Анатомия».** Таблица ключей: `name`, `on`, `permissions`, `jobs`, `runs-on`, `steps`,
   `uses`, `run`, `with`, `needs`.
5. **«От заготовки к CI».** Добавить setup-go, vet, lint, test; показать, что полный YAML
   уже есть в §3.7, и не дублировать его.
6. **«Кэш и матрица».** Зачем `cache: true`; когда нужна матрица Go/OS.
7. **«Security».** Минимальные permissions, пиннинг, секреты, fork PR.
8. **«Ошибки».** Отступы, неверный `on`, нет checkout, нет кэша, секрет в YAML, `latest`,
   тесты без `-count=1`, job `build` не запускается.

#### Примеры кода

- YAML заготовки (полный файл).
- Фрагмент полного CI — только ссылка на существующий блок §3.7, не копировать целиком.
- Bash/текст: как проверить YAML локально (`actionlint`, `act` — опционально).

#### Связность

- §3.7: полный CI уже есть; заготовка — его начало, не альтернатива.
- M0: checklist и acceptance; после карточки они должны совпадать с текстом.
- `DEPLOY.md`: workflow деплоя сайта; не путать с CI приложения.
- 06 §3.8: GitOps/Argo CD — CI собирает, CD доставляет; ссылка.
- `reference/go-cheatsheet.html`: есть фрагмент CI; обновить отдельным проходом.

#### Источники

- `docs.github.com/en/actions/using-workflows/workflow-syntax-for-github-actions`.
- `docs.github.com/en/actions/security-guides/security-hardening-for-github-actions`.
- `github.com/actions/checkout`, `github.com/actions/setup-go`.
- `github.com/golangci/golangci-lint-action`.
- `docs.docker.com/build/ci/github-actions/` — cache.

#### Acceptance

- [ ] Заготовка ровно соответствует M0: job `build`, `push`/`pull_request`, без сборки.
- [ ] Объяснены workflow/job/step/runner/trigger.
- [ ] Полный CI не дублируется; есть ссылка на §3.7.
- [ ] Есть `permissions` и security-правила.
- [ ] Упомянуты кэш и `-count=1`.
- [ ] YAML валиден; ошибки описаны.

---

## 7. Шаблон новой карточки

Скопировать в §6 и заполнить. Если данных нет — оставить `TBD` и вернуться после ресёрча.

```markdown
### L-NN. <Тема одной строкой>

**Приоритет:** P0/P1/P2 · **Пакет:** A/B/C · **Куда:** `projects/NN-*/PROJECT.md` §X.Y ·
**Объём:** N–M слов, K примеров.

#### Сейчас

Что уже есть в главе: абзацы, примеры, источники. Чего не хватает.

#### Цель

3–5 умений читателя после раздела. Начинать с «Читатель должен уметь…».

#### Что исследовать

- Вопросы к первоисточникам (API, поведение, версии, ограничения).
- Спорные места и что считать доказательством.
- Что проверить в `BOOK_CONTEXT.md` / `GLOSSARY.md`.

#### Что добавить

1. Подраздел/абзац.
2. ...
3. ...

#### Примеры кода

- verified stdlib / не verified иллюстрация / YAML / bash.
- Что показать на входе и выходе.

#### Связность

- Соседние §3.x и ссылки.
- Термины в `GLOSSARY.md`.
- Что не дублировать.

#### Источники

- Первоисточник 1.
- Первоисточник 2.

#### Acceptance

- [ ] ...
- [ ] ...
```

---

## 8. Промпт запуска агента

Скопировать целиком, заменить `<...>`.

```text
Ты — исследователь и технический редактор книги «Middle Go: восемь production-like проектов».
Работай по плану docs/LITERATURE-PLAN.md.

Прочитай до первой правки:
- BOOK_CONTEXT.md (стиль, стек, версии, глоссарий);
- docs/STYLE-GUIDE.md (контракт §3.x);
- docs/AI-WORKFLOW.md (проверяемые примеры);
- OUTLINE.md (место раздела);
- GLOSSARY.md;
- целевой projects/01-taskflow/PROJECT.md.

Возьми карточки: <L-03, L-04, L-01>.
Для каждой:
1. зафиксируй текущее состояние раздела;
2. проведи ресёрч по первоисточникам (go.dev, pkg.go.dev, rfc-editor.org, postgresql.org,
   docs.docker.com, docs.github.com и README проектов);
3. напиши research-заметку в reference/research/ с датой и ссылками;
4. встрой материал в канонический Markdown по шаблону «Зачем → Mental model → Механика →
   Worked example → Failure modes → Trade-offs → Проверь себя → Источники»;
5. свяжи с соседними разделами, убери дубли, добавь термины в GLOSSARY.md;
6. проверь примеры: stdlib-only — с `// verified: go build`; внешние библиотеки — без маркера;
7. не редактируй theory.html/plan.html руками; не меняй нумерацию §3.x и M0–M6 без
   разрешения.

Ограничения:
- не выдумывай API, флаги, поля и поведение; если не подтверждено — ослабь формулировку;
- версии — по BOOK_CONTEXT.md §2.1; числа — с условиями и источником;
- секреты — только плейсхолдеры;
- объём: ключевой подраздел 250–400 слов; полные таблицы — в research/cheatsheet, не в главу.

В конце верни отчёт из шести блоков: что сделано, источники, изменения, связность, риски,
требует проверки (команды).
```

Если нужен только один пакет, заменить список карточек на `L-05, L-06, L-07` (A),
`L-03, L-04, L-01` (B) или `L-02` (C).

---

## 9. Definition of Done

Карточка считается закрытой, когда выполнено всё:

- [ ] Research-заметка существует, датирована, содержит ссылки и выводы.
- [ ] Текст встроен в канонический Markdown, а не в сгенерированный HTML.
- [ ] Раздел собран по шаблону: зачем, mental model, механика, worked example, failure
      modes, trade-offs, проверь себя, источники.
- [ ] Каждое ключевое утверждение подтверждено или помечено «мнение»/«упрощение».
- [ ] Код: stdlib-пример компилируется и маркирован `// verified: go build`; внешние
      библиотеки — без маркера.
- [ ] Добавлены переходы и кросс-ссылки; дублей с соседними разделами нет.
- [ ] Новые термины добавлены в `GLOSSARY.md`; глубина в `docs/CONCEPT-MAP.md` обновлена.
- [ ] M0–M6 и acceptance не противоречат тексту.
- [ ] `python3 scripts/build_theory.py`, `build_glossary.py`, `check_links.py`,
      `check_go_examples.py` проходят (или вынесены в «требует проверки» с причиной).
- [ ] Отчёт из шести блоков приложен.
- [ ] Нет секретов, реальных токенов и паролей.

---

## 10. Журнал выполнения

| Дата | Карточка | Агент | Что сделано | Проверки | Заметки |
|---|---|---|---|---|---|
| 11.12.2026 | — | — | План создан, 7 карточек | — | Ожидает запуска |
| 11.12.2026 | L-01–L-07 | DeepSeek | §3.2 (middleware, shutdown), §3.7 (compose, PostgreSQL, Actions), §3.9 (JWT), §3.10 (`slog`); GLOSSARY, CONCEPT-MAP, research 01/02/11/12; M0/M3 | `build_theory`, `build_glossary`, `build_reading_time`, `build_site_meta`, `check_links`, `check_shell`, `check_lessons`, `check_go_examples` (21/21), JS | Глава 01: 12 490 слов, 40 блоков кода, ~82,5 мин чтения |
| | | | | | |

---

## 11. Риски и открытые вопросы

| Риск | Вероятность | Что делать |
|---|---|---|
| Глава 01 выйдет за бюджет 4 000 слов | средняя | Полные таблицы — в research/cheatsheet; в главе — только механика и один пример |
| `book-editor` не имеет доступа к `docs.docker.com`/`docs.github.com` | высокая | Расширить allowlist или запустить L-05–L-07 общим агентом |
| `book-editor` не запускает shell | высокая | Сборку и проверки вынести в «требует проверки»; прогнать основным агентом |
| Версии `golang-jwt`/Compose/Actions устареют | средняя | Фиксировать дату ресёрча; проверять `pkg.go.dev` и docs перед публикацией |
| Дублирование request ID/логов в §3.2, §3.7, §3.10 | высокая | Один канонический дом: §3.10 для `slog`, §3.2 для middleware; остальное — ссылки |
| JWT-пример на stdlib примут за production-код | средняя | Пометить «упрощение» и явно перечислить, чего нет |
| Compose-пример с секретами попадёт в git | низкая | Только `.env.example` и плейсхолдеры; проверка в acceptance |
| Новый §3.x сломает ссылки/нумерацию | низкая | По умолчанию не добавлять §3.x; если нужно — обновить OUTLINE и проверить якоря |

**Открытые вопросы к пользователю:**

1. Нужны ли полные таблицы API в главе или достаточно компактной таблицы + research-заметка?
2. Можно ли расширить allowlist `book-editor` на `docs.docker.com`, `docs.github.com`,
   `hub.docker.com`?
3. Нужно ли обновлять `reference/go-cheatsheet.html` и `lessons/0010-qa.html` в этом же
   проходе или отдельным?
4. Какой объём главы 01 считать предельным: 4 000 слов (как в OUTLINE) или можно 4 500?
