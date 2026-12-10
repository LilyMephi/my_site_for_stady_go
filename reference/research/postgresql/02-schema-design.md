# Проектирование схемы: типы, ограничения, индексы, миграции

**Дата:** 09.12.2026
**Блок:** 2 — DDL
**Проекты курса:** 01 TaskFlow (схема, миграции), 04 Ledger (деньги, версионирование)
**Цель:** научиться выбирать типы и ограничения так, чтобы корректность обеспечивала база, а не код на Go. После блока вы должны уметь спроектировать таблицу с аудит-колонками, объяснить разницу `timestamptz`/`timestamp` и `numeric`/`float`, и провести миграцию без блокировки продакшена.

Версия: PostgreSQL 19 — текущая стабильная ветка (релиз 19.0, документация обновлена 19.11.2026) [1]. Курс работает на 18+, поэтому отдельно сверены API, которые используются в примерах: `uuidv7()` доступен и в 18 [29], правило «generated column по умолчанию виртуальная» в 18 такое же [30].

## Что нужно освоить (карта темы)

- **Типы**: `uuid`, `timestamptz` vs `timestamp`, `numeric` vs `float`, `jsonb` vs `json`, массивы, `enum` vs `CHECK` vs lookup-таблица, generated columns, identity vs serial, `text` vs `varchar(n)`.
- **Ограничения**: `PRIMARY KEY`, `FOREIGN KEY` + `ON DELETE`, `DEFERRABLE`, `NOT NULL`, `UNIQUE` (и NULL внутри уникальности), `CHECK`, `EXCLUDE`; именование ограничений.
- **Индексы от ограничений**: PK/UNIQUE создают B-tree; FK индекс **не** создаёт.
- **Паттерны**: нормализация vs денормализация, soft delete + partial unique index, аудит-колонки, оптимистичная версия.
- **Миграции**: forward-only, expand/contract, транзакционность DDL, `CREATE INDEX CONCURRENTLY`, блокировки `ALTER TABLE`, инструменты goose / golang-migrate / atlas.
- **Go-слой**: сканирование `uuid`/`timestamptz`/`numeric`/`jsonb`/массивов в pgx/v5, встраивание миграций.

## Теория

### 1. `uuid`: генерация и хранение

Правило: `uuid` — 128-битный идентификатор по RFC 9562; в PostgreSQL 19 есть встроенные генераторы `uuidv4()`/`gen_random_uuid()` (случайный) и `uuidv7()` (time-ordered) [2][3].

```sql
SELECT gen_random_uuid();   -- v4
SELECT uuidv7();            -- v7, время + случайность
```

Что важно знать про историю и экосистему:

- `gen_random_uuid()` теперь **ядровая** функция; одноимённая функция в `pgcrypto` помечена как «Obsolete, this function internally calls the core function of the same name» [4]. То есть расширение `pgcrypto` для UUID больше не нужно.
- Модуль `uuid-ossp` по-прежнему предоставляет «additional functions that implement other standard algorithms» [3] — он нужен только если вам зачем-то v1/v3/v5-генерация в БД.
- `uuidv7()` появился как штатная функция; `uuid_extract_timestamp()` умеет вытащить время из v1/v7 [3].

Правило выбора места генерации:

| Где генерируем | Плюсы | Минусы |
|---|---|---|
| В БД (`DEFAULT uuidv7()`) | одна точка правды, id есть в `RETURNING` | id неизвестен до `INSERT` |
| В приложении | id известен заранее (идемпотентность, ретраи, batch) | нужна дисциплина: формат и версия на клиенте |

Практическое следствие для v7: значения монотонно растут во времени, поэтому вставки идут в правый край B-tree, а не в случайные страницы, как у v4. Это влияние на локальность индекса, а не документированная гарантия PostgreSQL.

### 2. `timestamptz` vs `timestamp`

Правило: для моментов времени в приложении — **всегда** `timestamptz`.

Что говорит документация:

- `timestamp with time zone` и `timestamp without time zone` занимают по 8 байт [5];
- для `timestamptz` ввод с указанием зоны конвертируется в UTC; если зона не указана — берётся `TimeZone` сессии; «the value is stored internally as UTC. The originally stated or assumed time zone is not retained and cannot be retrieved later» [5];
- на выводе значение конвертируется из UTC в текущую `TimeZone` сессии [5];
- у `timestamp without time zone` любой указанный при вводе offset **молча игнорируется** [5].

Отсюда два практических правила:

1. Храните UTC (`timestamptz`), а часовой пояс применяйте на границе: в API/UI. «Часовой пояс, в котором пользователь ввёл время» — это отдельная колонка (например `timezone text`), если он вам реально нужен, потому что `timestamptz` его не помнит [5].
2. Не полагайтесь на `TimeZone` сервера: он влияет на текстовый вывод, а не на хранимое значение [5]. В приложении фиксируйте зону явно (`SET TIME ZONE 'UTC'` на сессии или конвертация в Go).

В pgx: `time.Time` соответствует `date`/`timestamp`/`timestamptz` [22]; для nullable-колонок — `pgtype.Timestamptz{Time, Valid}` [22]. Отдельная ловушка: `pgtype.Timestamp` (без зоны) документирован как «Time zone will be ignored when encoding to PostgreSQL» [22] — то есть перепутать тип легко и молча.

### 3. `numeric` vs `float` (и почему не `money`)

Правило: деньги и любые точные десятичные величины — `numeric`.

- `numeric` хранит точное значение с заданными precision/scale; «especially recommended for storing monetary amounts and other quantities where exactness is required» [6];
- `real`/`double precision` — inexact IEEE 754: «If you require exact storage and calculations (such as for monetary amounts), use the numeric type instead» [6];
- вычисления на `numeric` заметно медленнее целочисленных и float — это осознанный размен точности на скорость [6];
- `numeric(12,2)` округлит лишние дробные знаки и упадёт, если целая часть не влезает в `precision - scale` [6]; максимум явной precision — 1000, scale — от -1000 до 1000 [6].

Про `money`: тип существует, но его дробная точность определяется `lc_monetary`, а вывод локале-зависим, из-за чего дампы переносимы только между БД с одинаковой локалью; преобразование `float8 -> money` документация называет не рекомендуемым [7]. **Важно:** в документации `money` не объявлен deprecated — утверждение «money официально устарел» я проверить не смог (**не проверено**). Корректная формулировка: `money` не рекомендуется для переносимых приложений, официальная рекомендация — `numeric` [6][7].

Альтернатива для денег: целые копейки (`bigint`). Тогда `numeric` не нужен вовсе, арифметика точная и быстрая, а форматирование — задача представления.

### 4. `jsonb` vs `json`

Правило: по умолчанию `jsonb`; `json` — только если нужен точный исходный текст.

Разница по документации: `json` хранит точную копию ввода и перепарсивает её при каждом обращении; `jsonb` хранит разобранный бинарный формат, медленнее на входе, быстрее на обработке и **поддерживает индексы**; `jsonb` не сохраняет пробелы и порядок ключей и отбрасывает дубликаты ключей (остаётся последний) [8].

Индексация: GIN-индекс по `jsonb` поддерживает операторы существования ключа (`?`, `?|`, `?&`), containment (`@>`) и jsonpath (`@?`, `@@`); альтернативный opclass `jsonb_path_ops` меньше и быстрее для `@>`, но не поддерживает операторы существования ключа [8].

```sql
CREATE INDEX articles_meta_gin ON articles USING GIN (meta);
SELECT id FROM articles WHERE meta @> '{"lang": "ru"}';
```

Дисциплина: «Although storing large documents is practicable, keep in mind that any update acquires a row-level lock on the whole row» — то есть обновление одного ключа переписывает всю строку; документация советует держать документы разумного размера [8]. Правило: `jsonb` — для действительно schema-less атрибутов, а не как способ не проектировать таблицы.

### 5. Массивы

Правило: массив — это денормализация; берите его, когда элементы не нужно запрашивать по отдельности.

- размер и число измерений в объявлении **не проверяются** — `integer[3][3]` ведёт себя как массив без ограничений [9];
- нумерация с 1; выход за границы возвращает `NULL`, а не ошибку [9];
- поиск по элементам: `= ANY(arr)`, пересечение `&&` (индексируется GIN) [9];
- прямая рекомендация документации: «Arrays are not sets; searching for specific array elements can be a sign of database misdesign» — лучше отдельная таблица [9].

Практика: `text[]` для тегов/меток, где выборка идёт «целиком», — нормально. Если нужны «все статьи с тегом X» и статистика по тегам — нужна таблица `tags` + `article_tags`.

### 6. `enum` vs `CHECK` vs lookup-таблица

| Подход | Когда | Ограничения |
|---|---|---|
| `enum` | закрытый, стабильный набор (дни недели, пол) | значения нельзя удалить и нельзя изменить порядок, только добавить/переименовать [10] |
| `CHECK (col IN (...))` | набор меняется миграцией, но остаётся «в коде» | изменение = `ALTER TABLE ... DROP/ADD CONSTRAINT` |
| lookup-таблица | набор данных, нужны метаданные, переводы, сортировка, FK | +1 join |

Факты по `enum`: значение занимает 4 байта, порядок сравнения — порядок объявления, метки регистрозависимы, длина метки ограничена `NAMEDATALEN` (обычно 63 байта) [10]; добавить значение можно `ALTER TYPE ... ADD VALUE`, удалить существующее — нельзя [10].

Правило для курса: статусы (`draft/published/archived`) — `text` + `CHECK` (просто менять) либо `enum` (жёстче типизация). Справочники с атрибутами (`categories`) — отдельная таблица с FK.

### 7. Identity vs serial

Правило: новые таблицы — `GENERATED ... AS IDENTITY`, не `serial`.

- `serial` — не тип, а «notational convenience»: создаётся последовательность + `DEFAULT nextval(...)` + `NOT NULL` [6];
- identity-колонка использует неявную последовательность, автоматически `NOT NULL`, но **не гарантирует уникальность** — уникальность обеспечивается `PRIMARY KEY`/`UNIQUE` [12];
- `GENERATED ALWAYS` запрещает вставлять своё значение без `OVERRIDING SYSTEM VALUE`, `BY DEFAULT` — разрешает [12];
- и serial, и identity могут иметь «дыры»: значение из последовательности считается использованным, даже если транзакция откатилась [6].

Про переполнение: `serial` — это `integer` (до 2 147 483 647); если ожидается больше идентификаторов за жизнь таблицы, нужен `bigserial`/`bigint` [6]. На практике `bigint` дешевле, чем инцидент.

### 8. Generated columns

Правило: вычисляемое значение, которое должно быть всегда согласовано, — generated column; значение, зависящее от времени/случайности, — нет.

- в PostgreSQL 19 generated column **по умолчанию виртуальная** (`VIRTUAL`); чтобы значение хранилось на диске, указывайте `STORED` [13];
- генерационное выражение может использовать только immutable-функции, не может содержать подзапросы, ссылаться на другие generated-колонки и на system columns кроме `tableoid` [13];
- писать в generated-колонку напрямую нельзя, но можно указать `DEFAULT` [13].

```sql
CREATE TABLE order_items (
    id       bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    qty      integer NOT NULL CHECK (qty > 0),
    price    numeric(12,2) NOT NULL,
    total    numeric(14,2) GENERATED ALWAYS AS (qty * price) STORED
);
```

### 9. Ограничения (constraints)

**`PRIMARY KEY`** — уникальность + `NOT NULL`; автоматически создаёт уникальный B-tree индекс; таблица может иметь только один PK [14].

**`UNIQUE`** — тоже создаёт уникальный B-tree индекс [14]. Ключевой нюанс: по умолчанию два `NULL` **не считаются равными**, поэтому в уникальной колонке может быть много `NULL`; поведение меняется на `UNIQUE NULLS NOT DISTINCT` [14].

```sql
-- разрешает несколько NULL, но не несколько одинаковых email
ALTER TABLE users ADD CONSTRAINT users_email_key UNIQUE (email);

-- запрещает более одного NULL в col
CREATE TABLE t (col integer UNIQUE NULLS NOT DISTINCT);
```

**`FOREIGN KEY`** — значения должны существовать в referenced-таблице; ссылаться можно на PK, `UNIQUE` или колонки non-partial unique index [14]. Действия при удалении:

| Действие | Поведение |
|---|---|
| `NO ACTION` (default) | удаление разрешено, но constraint проверяется (может быть отложено, если deferrable) |
| `RESTRICT` | удаление запрещено сразу; отложить нельзя |
| `CASCADE` | удалить ссылающиеся строки |
| `SET NULL` / `SET DEFAULT` | обнулить/выставить default в ссылающихся строках |

`RESTRICT` строже `NO ACTION`: последний допускает «починку» ссылок внутри транзакции, если constraint объявлен `DEFERRABLE` [14]. `SET NULL`/`SET DEFAULT` не освобождают от соблюдения остальных ограничений — операция упадёт, если результат их нарушает [14].

Важнейший практический факт: **FK не создаёт индекс на ссылающихся колонках** — «the declaration of a foreign key constraint does not automatically create an index on the referencing columns», и документация советует индексировать их вручную, потому что `DELETE`/`UPDATE` в родителе требует сканирования дочерней таблицы [14].

**`DEFERRABLE`.** По умолчанию ограничение `IMMEDIATE` (проверяется в конце оператора). `DEFERRABLE INITIALLY DEFERRED` проверяется на коммите; переключать можно через `SET CONSTRAINTS` [18]. Отложить можно только `UNIQUE`, `PRIMARY KEY`, `REFERENCES`, `EXCLUDE`; `NOT NULL` и `CHECK` всегда проверяются сразу [18].

```sql
ALTER TABLE articles
  ADD CONSTRAINT articles_author_fk FOREIGN KEY (author_id) REFERENCES users (id)
  DEFERRABLE INITIALLY IMMEDIATE;
```

**`CHECK`.** Выполнен, если выражение дало `true` **или** `NULL`; поэтому `CHECK (price > 0)` не запрещает `NULL` — для этого нужен `NOT NULL` [14]. `CHECK` не может ссылаться на другие строки/таблицы; для межстрочных правил — `UNIQUE`/`EXCLUDE`/`FOREIGN KEY` [14]. `CHECK`, ссылающийся на пользовательскую функцию, ломает предположение о неизменности выражения при изменении функции [14].

**`EXCLUDE`** — обобщение уникальности: «любые две строки не должны пересекаться по заданному оператору», например запрет пересекающихся интервалов аренды; автоматически создаёт индекс указанного метода [14]. Для курса достаточно знать, что такой инструмент есть.

**Именование.** Правило: всегда задавайте имена (`CONSTRAINT <table>_<cols>_<kind>`). Причины: имя фигурирует в ошибках, на него ссылаются `ALTER TABLE ... DROP CONSTRAINT`, и сервер отдаёт его отдельным полем в протоколе ошибки — приложение может отличить нарушение конкретного ограничения, не разбирая локализованный текст [21][24]. В `pgconn.PgError` для этого есть поля `Code` и `ConstraintName` [24], а коды класса 23 — `23505` (unique_violation), `23503` (foreign_key_violation), `23514` (check_violation) [21].

### 10. Индексы, которые появляются «сами», и те, которых не хватает

- PK и UNIQUE → уникальный B-tree [14];
- EXCLUDE → индекс указанного метода [14];
- FK → **ничего** на дочерней стороне [14];
- partial unique index → уникальность только для подмножества строк [15].

Правило: после проектирования схемы выпишите все FK и проверьте, что для каждого есть индекс, покрывающий колонки соединения в правильном порядке.

### 11. Паттерны схемы

**Нормализация vs денормализация.** Нормализуйте по умолчанию: одна сущность — одна таблица, связи — через FK. Денормализуйте осознанно, когда есть измеренная проблема чтения (счётчики, материализованные агрегаты) — и тогда продумайте, кто и когда обновляет копию.

**Soft delete.** Вместо `DELETE` — `deleted_at timestamptz`. Тогда:

- все запросы обязаны фильтровать `WHERE deleted_at IS NULL` (лучше — через view);
- уникальность должна действовать только на живые строки, иначе удалённая запись блокирует повторное создание. Решение — **partial unique index** [15]:

```sql
CREATE UNIQUE INDEX articles_slug_active_key
    ON articles (slug)
    WHERE deleted_at IS NULL;
```

Это ровно тот приём, который документация описывает как «unique index over a subset of a table» [15].

**Аудит-колонки.** `created_at`/`updated_at` с `DEFAULT now()`. `now()` — время начала транзакции [5], поэтому все строки одной транзакции получат одинаковую метку: это удобно для согласованности, но не является «временем последнего изменения строки» в смысле физического момента. `updated_at` обновляйте в приложении или триггером; автоматического «on update» в PostgreSQL нет.

**Оптимистичная блокировка.** Колонка `version integer NOT NULL DEFAULT 1`; обновление через сравнение:

```sql
UPDATE articles
SET title = $1, version = version + 1, updated_at = now()
WHERE id = $2 AND version = $3
RETURNING version;
```

Ноль строк в `RETURNING` = конфликт версий (в Go это `pgx.ErrNoRows`) [22]. Это дешевле, чем `SELECT ... FOR UPDATE`, и не держит блокировку на время «подумать».

### 12. Миграции

**Forward-only.** Правило: миграции — только вперёд; down-миграции в продакшене не выполняются (они полезны локально и в тестах). Причина практическая: rollback схемы почти всегда теряет данные, а «откатить» уже применённый к данным DDL нельзя.

**Транзакционность DDL.** goose по умолчанию выполняет каждую миграцию внутри транзакции [25]. Поэтому всё, что PostgreSQL запрещает в блоке транзакции, ломает обычную миграцию: `CREATE INDEX CONCURRENTLY` «cannot be performed within a transaction block» [17]. Для таких файлов в goose есть `-- +goose NO TRANSACTION` [25].

**Expand / contract** (паттерн, не возможность PostgreSQL). Безопасная последовательность для «переименовать/заменить колонку»:

1. *expand*: добавить новую nullable-колонку. `ADD COLUMN` с неволатильным `DEFAULT` не переписывает таблицу [16].
2. Двойная запись: приложение пишет и в старую, и в новую.
3. Бэкфилл батчами (вне схемной миграции).
4. *contract*: переключить чтение на новую, затем удалить старую (помните: `DROP COLUMN` не освобождает место сразу [16]).

**Блокировки `ALTER TABLE`.** По умолчанию `ALTER TABLE` берёт `ACCESS EXCLUSIVE` — «An ACCESS EXCLUSIVE lock is acquired unless explicitly noted» [16]; этот режим конфликтует со всеми, включая `SELECT` [19]. Что смягчает ситуацию:

- `ADD COLUMN` с неволатильным default — без перезаписи; волатильный default, `STORED` generated, identity — перезапись всей таблицы [16];
- `ADD CONSTRAINT ... NOT VALID` не сканирует таблицу, затем `VALIDATE CONSTRAINT` берёт только `SHARE UPDATE EXCLUSIVE` и не блокирует запись [16];
- `CREATE INDEX` (без `CONCURRENTLY`) берёт `SHARE`, блокируя запись, но не чтение; `CONCURRENTLY` не блокирует запись, но делает два сканирования, ждёт завершения транзакций и при сбое оставляет **INVALID** индекс [17][19];
- `SET lock_timeout` ограничивает ожидание лока: «Abort any statement that waits longer than the specified amount of time while attempting to acquire a lock» [20]. Практика: в миграционной сессии ставить `lock_timeout` (например `'3s'`), чтобы не выстроить очередь за блокировкой.

Шаблон безопасной миграции:

```sql
SET lock_timeout = '3s';
SET statement_timeout = '30s';

ALTER TABLE articles ADD COLUMN IF NOT EXISTS summary text;
ALTER TABLE articles ADD CONSTRAINT articles_summary_len
    CHECK (char_length(summary) <= 500) NOT VALID;
```

**Инструменты.**

*goose* [25]:

```bash
go install github.com/pressly/goose/v3/cmd/goose@latest
goose -dir migrations postgres "$DATABASE_URL" status
goose -dir migrations postgres "$DATABASE_URL" up
goose -dir migrations create add_articles sql
```

Файл миграции — аннотации `-- +goose Up` / `-- +goose Down`; Down опционален, Up обязателен и должен идти первым [25]. Встраивание в бинарь:

```go
//go:embed migrations/*.sql
var migrationsFS embed.FS

func Migrate(db *sql.DB) error {
	goose.SetBaseFS(migrationsFS)
	if err := goose.SetDialect("postgres"); err != nil {
		return err
	}
	return goose.Up(db, "migrations")
}
```

`Up(db, "migrations")` — именно с каталогом, потому что embed сохраняет структуру директорий [25]. Для команд вне транзакции — `-- +goose NO TRANSACTION` в начале файла [25]. В CI goose рекомендует прогонять `fix`, чтобы превратить timestamp-версии в последовательные [25].

*golang-migrate* [26]:

```bash
migrate -source file://migrations -database "$DATABASE_URL" up
migrate -source file://migrations -database "$DATABASE_URL" down 1
```

Файлы парные: `<version>_<name>.up.sql` и `<version>_<name>.down.sql` [26]. Из Go: `migrate.New(...)`, затем `m.Up()` или `m.Steps(2)` [26].

*atlas* [27][28]:

```bash
curl -sSf https://atlasgo.sh | sh
atlas migrate diff add_articles \
  --to file://schema.sql \
  --dev-url "docker://postgres/17/dev?search_path=public"
atlas migrate apply --env local
```

Atlas предлагает два workflow: declarative (диф текущего состояния БД с желаемым) и versioned (каталог миграций как source of truth) [27]. В versioned-режиме `migrate diff` генерирует SQL по `schema.sql`, а `atlas.sum` защищает каталог от изменения уже применённых файлов [28]. Проверка миграций (в том числе деструктивных изменений и блокировок) встраивается в CI [27].

## Соответствие канонической схеме главы 04

Мини-ledger в [`init/01-schema.sql`](init/01-schema.sql) — упрощённая модель для SQL-практики,
а не копия схемы `projects/04-ledger/PROJECT.md`. Ниже —
соответствие по каждому полю: по нему запросы переносятся в обе стороны без догадок.

| Глава 04 | Мини-ledger | Правило переноса |
|---|---|---|
| `accounts.id` | `accounts.id` | surrogate key; в 04 `bigserial`, здесь identity |
| `accounts.owner_id` | `accounts.user_id` | клиент главы 04 → пользователь мини-ledger |
| `accounts.kind` | — | в мини-ledger только пользовательские счета; `external`/`suspense` не моделируются |
| `accounts.account_type` | — | chart of accounts вне охвата мини-ledger |
| `accounts.currency char(3)` | `accounts.currency text` + `CHECK (~ '^[A-Z]{3}$')` | одно и то же значение |
| `accounts.balance_minor bigint` | `accounts.balance numeric(20,2)` | умножить или разделить на 100 (exponent 2); в 04 minor units, здесь точный decimal |
| `accounts.version` | `accounts.version` | optimistic locking, семантика та же |
| `accounts.status` | — | закрытие счёта — задание 2.1 |
| — | `accounts.created_at` | дополнительная колонка мини-ledger |
| `transfers.id` | `transfers.id` | uuid |
| `transfers.created_at` | `transfers.created_at` | то же |
| `transfers.client_id` | `accounts.user_id` через `from_account_id` | клиент вычисляется |
| `transfers.provider_ref`, `response` | — | интеграция с провайдером вне мини-ledger |
| `transfers.status`: `pending/posted/settled/failed/reversed` | `pending/completed/failed` | `posted` и `settled` свёрнуты в `completed`; `reversed` не моделируется |
| `ledger_transactions.id`, `kind`, `ref_tx_id`, `status` | — | один перевод = одна ledger-транзакция, её роль играет `transfers`; fee/fx/refund/chargeback/reversal не моделируются |
| `entries.tx_id` | `ledger_entries.transfer_id` | FK напрямую на `transfers`, без промежуточной таблицы |
| `entries.account_id` | `ledger_entries.account_id` | то же |
| `entries.id` | `ledger_entries.id` | surrogate key |
| `entries.amount_minor bigint` | `ledger_entries.amount numeric(20,2)` | ×100; знак сохраняется |
| `entries.currency` | `accounts.currency` | валюта выводится из счёта; одна валюта на счёт |
| `entries.created_at` | `ledger_entries.created_at` | то же |
| `idempotency_keys (client_id, key)` | `idempotency_keys.key` + `user_id` | в 04 составной ключ, здесь глобальный ключ плюс `user_id` в запросах; альтернатива — `UNIQUE (user_id, key)` |
| `idempotency_keys.response_code/body` | те же + `response_headers`, `updated_at` | заголовки и `updated_at` — расширение мини-ledger |
| `idempotency_keys.expires_at` | `expires_at` | TTL только на ключах; `transfers` не очищается |
| `transfers.idempotency_key` | `transfers.idempotency_key UNIQUE` | упрощение мини-ledger: альтернатива отдельной таблице; TTL к журналу не применяется, канон — `idempotency_keys` |
| `outbox` | `outbox` | те же `aggregate_type`, `aggregate_id`, `event_type`, `payload`, `published_at` |
| `audit_log`, ClickHouse | — | аудит и аналитика вне мини-ledger |

**Инварианты.**

- Сумма проводок по переводу равна нулю — в обеих моделях.
- `accounts.balance = sum(entries)` — в главе 04 с opening entry; в мини-ledger `balance` включает
  начальный остаток, поэтому `balance - opening = SUM(ledger_entries.amount)`. Задание 1.6 как раз
  показывает, зачем нужна проводка открытия, а не «магическое» число в колонке.
- В главе 04 одна валюта на ledger-транзакцию; в мини-ledger — одна валюта на счёт.

**Что канон.** Для денег, состояний и аудита канон — глава 04: `bigint` minor units, отдельная
`idempotency_keys`, `ledger_transactions` со ссылкой на исходную операцию. Мини-ledger остаётся
полигоном для SQL: `numeric`, простые переводы, один слой проводок. При переносе запроса сначала
примените правила из таблицы, потом проверьте инвариант на данных.

## Примеры SQL

```sql
-- users: UUID PK, аудит, оптимистичная версия
CREATE TABLE users (
    id         uuid PRIMARY KEY DEFAULT uuidv7(),
    email      text        NOT NULL,
    name       text        NOT NULL CHECK (char_length(btrim(name)) > 0),
    version    integer     NOT NULL DEFAULT 1,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    deleted_at timestamptz,
    CONSTRAINT users_email_key UNIQUE (email)
);

-- articles: FK с RESTRICT, numeric для денег, jsonb, массив, частичный уникальный индекс
CREATE TABLE articles (
    id         uuid PRIMARY KEY DEFAULT uuidv7(),
    author_id  uuid        NOT NULL,
    slug       text        NOT NULL,
    title      text        NOT NULL,
    price      numeric(12,2) NOT NULL,
    status     text        NOT NULL DEFAULT 'draft',
    tags       text[]      NOT NULL DEFAULT '{}',
    meta       jsonb       NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    deleted_at timestamptz,
    CONSTRAINT articles_author_fk FOREIGN KEY (author_id)
        REFERENCES users (id) ON DELETE RESTRICT,
    CONSTRAINT articles_price_nonneg CHECK (price >= 0),
    CONSTRAINT articles_status_valid CHECK (status IN ('draft','published','archived'))
);

-- FK без индекса на дочерней стороне — добавляем руками
CREATE INDEX articles_author_idx ON articles (author_id);

-- уникальность slug только среди живых строк (soft delete)
CREATE UNIQUE INDEX articles_slug_active_key ON articles (slug) WHERE deleted_at IS NULL;

-- GIN по jsonb и по массиву тегов
CREATE INDEX articles_meta_gin ON articles USING GIN (meta);
CREATE INDEX articles_tags_gin ON articles USING GIN (tags);

-- уникальность с NULL-политикой
CREATE TABLE invites (
    id    bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email text,
    CONSTRAINT invites_email_key UNIQUE NULLS NOT DISTINCT (email)
);
```

Проверка ограничений:

```sql
-- упадёт: 23514 (check_violation)
INSERT INTO articles (author_id, slug, title, price)
VALUES ((SELECT id FROM users LIMIT 1), 'a', 'A', -1);

-- упадёт: 23503 (foreign_key_violation)
INSERT INTO articles (author_id, slug, title, price)
VALUES (gen_random_uuid(), 'b', 'B', 10);

-- упадёт: 23505 (unique_violation) на articles_slug_active_key
INSERT INTO articles (author_id, slug, title, price)
VALUES ((SELECT id FROM users LIMIT 1), 'a', 'A2', 10);
```

## Пример на Go (pgx/v5)

Соответствия типов проверены по `pgtype` [22]: `uuid` → `pgtype.UUID{Bytes [16]byte, Valid bool}`, `timestamptz` → `time.Time`/`pgtype.Timestamptz`, `numeric` → `pgtype.Numeric{Int *big.Int, Exp int32, Valid bool}`, массивы сканируются в Go-слайс [23], `json`/`jsonb` — в структуру через `encoding/json`-теги (пример `Json` в документации pgtype) [22].

```go
package repo

import (
	"context"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgtype"
)

type Article struct {
	ID        pgtype.UUID    `db:"id"`
	AuthorID  pgtype.UUID    `db:"author_id"`
	Slug      string         `db:"slug"`
	Title     string         `db:"title"`
	Price     pgtype.Numeric `db:"price"`
	Status    string         `db:"status"`
	Tags      []string       `db:"tags"`
	Meta      Meta           `db:"meta"`
	CreatedAt time.Time      `db:"created_at"`
	UpdatedAt time.Time      `db:"updated_at"`
}

// Meta — обычная Go-структура: pgx сканирует jsonb в неё через encoding/json.
type Meta struct {
	Lang     string   `json:"lang"`
	Keywords []string `json:"keywords"`
}

const articleColumns = `
	id, author_id, slug, title, price, status, tags, meta, created_at, updated_at`

func GetArticle(ctx context.Context, conn *pgx.Conn, id pgtype.UUID) (Article, error) {
	var a Article
	err := conn.QueryRow(ctx, `
		SELECT `+articleColumns+`
		FROM articles
		WHERE id = $1 AND deleted_at IS NULL`, id,
	).Scan(&a.ID, &a.AuthorID, &a.Slug, &a.Title, &a.Price, &a.Status,
		&a.Tags, &a.Meta, &a.CreatedAt, &a.UpdatedAt)
	return a, err
}

// Publish — оптимистичная блокировка: 0 строк => pgx.ErrNoRows.
func Publish(ctx context.Context, conn *pgx.Conn, id pgtype.UUID, version int32) (int32, error) {
	var next int32
	err := conn.QueryRow(ctx, `
		UPDATE articles
		SET status = 'published', version = version + 1, updated_at = now()
		WHERE id = $1 AND version = $2 AND deleted_at IS NULL
		RETURNING version`, id, version,
	).Scan(&next)
	return next, err
}
```

Тонкости:

- UUID из домена в `pgtype.UUID` конвертируется через `copy(u.Bytes[:], raw[:])` — поле `Bytes` фиксированной длины `[16]byte` [22];
- `pgtype.Numeric` не является `float64`: чтобы не потерять точность, форматируйте его на выходе (`MarshalJSON` у типа есть) [22], а не приводите к `float64`;
- `[]string` для `text[]` — штатное сканирование массивов [23]; для `NULL`-массивов используйте `pgtype.Array[string]` с `Valid` [22];
- `jsonb` в структуру работает для чтения; для записи передавайте структуру параметром — кодек JSON есть в pgtype [22].

Миграции в `main` (goose, embed — по документации goose [25]; импорты опущены):

```go
//go:embed migrations/*.sql
var migrationsFS embed.FS

func runMigrations(db *sql.DB) error {
	goose.SetBaseFS(migrationsFS)
	if err := goose.SetDialect("postgres"); err != nil {
		return err
	}
	return goose.Up(db, "migrations")
}
```

## Подводные камни

1. **`timestamp` вместо `timestamptz`.** Ввод с offset молча теряет зону [5], а `pgtype.Timestamp` при кодировании игнорирует зону [22]. Симптом: «в проде время сдвинуто на 3 часа».
2. **`float` для денег.** Документация прямо не рекомендует; используйте `numeric` или целые копейки [6].
3. **`money`.** Локаль-зависимый вывод и `lc_monetary` ломают переносимость дампов [7]. Официального статуса «deprecated» нет — не утверждайте его (**не проверено**).
4. **`jsonb` вместо схемы.** Любое обновление одного ключа блокирует всю строку [8]; плюс невозможны FK и `CHECK` на вложенные поля.
5. **`varchar(n)` «на всякий случай».** Ограничение вызывает ошибку при превышении [11], а выигрыша в производительности нет: «There is no performance difference among these three types» [11]. Берите `text` + `CHECK`, если нужен предел по смыслу.
6. **Нет индекса на FK.** `ON DELETE CASCADE`/`RESTRICT` будет сканировать дочернюю таблицу [14].
7. **Переполнение `serial`.** `serial` — это `integer` [6]; для долгоживущих таблиц — `bigint`/identity.
8. **Уникальность и `NULL`.** По умолчанию несколько `NULL` допустимы [14]; если это не то, что нужно, — `NULLS NOT DISTINCT`.
9. **Soft delete без partial unique index.** Удалённая строка держит `slug`/`email` занятыми; partial unique index решает это [15].
10. **`ALTER TABLE` без `lock_timeout`.** `ACCESS EXCLUSIVE` конфликтует даже с `SELECT` [19]; миграция встанет в очередь и заблокирует чтения.
11. **`CREATE INDEX CONCURRENTLY` внутри транзакции.** Нельзя [17]; при сбое остаётся INVALID-индекс, который нужно удалить и пересоздать [17].
12. **Часовой пояс «в приложении» vs «в БД».** `timestamptz` не хранит исходную зону [5]. Если бизнес-логика зависит от локального времени пользователя — храните зону отдельной колонкой.
13. **`now()` — это начало транзакции**, а не момент выполнения оператора [5]. Для «времени события» используйте `clock_timestamp()` осознанно.

## Практика (4–6 заданий)

1. **Типы под задачу.** Спроектируйте таблицу `payments`: UUID PK, сумма, валюта, статус, время создания/обновления, мягкое удаление. Обоснуйте каждый тип одной строкой: почему `uuidv7`, почему `numeric(12,2)`, почему `timestamptz`, почему статус — `text + CHECK`, а не `enum`.
2. **Ограничения и их имена.** Для `articles` добавьте: FK на `users` с `ON DELETE RESTRICT`, `CHECK` на длину `title`, `CHECK` на допустимые статусы, partial unique index на `slug` среди живых строк. Все ограничения — с явными именами. Затем вызовите каждое нарушение и проверьте `SQLSTATE` (23503/23514/23505).
3. **Мягкое удаление.** Реализуйте «удалить статью» как `UPDATE ... SET deleted_at = now()`. Докажите, что после удаления можно создать статью с тем же `slug`, и что повторное создание с `slug` живой статьи падает.
4. **Аудит и версия.** Добавьте `version` и `updated_at`. Напишите `UPDATE` с оптимистичной блокировкой и обработайте в Go случай «0 строк» как конфликт (не как 500).
5. **Безопасная миграция.** Напишите миграцию, добавляющую в `articles` колонку `summary text` с `CHECK (char_length(summary) <= 500)`: сначала `NOT VALID`, затем отдельной миграцией `VALIDATE CONSTRAINT`. В первой миграции выставьте `lock_timeout`. Объясните, почему `VALIDATE` не блокирует запись.
6. **Инструменты.** Настройте каталог миграций (goose или golang-migrate), встройте его в Go-бинарь и прогоните `up` на чистой БД в CI. Отдельной миграцией создайте индекс с `CONCURRENTLY`, убедившись, что она помечена как не-транзакционная.

## Чек-лист самопроверки

- [ ] Я выбираю `timestamptz` для моментов времени и могу объяснить, что зона не сохраняется.
- [ ] Я знаю, что `timestamp` молча игнорирует offset при вводе, а `pgtype.Timestamp` — при кодировании.
- [ ] Я использую `numeric` (или целые копейки) для денег и не использую `float`.
- [ ] Я знаю, почему `money` не рекомендуется, и не называю его «официально deprecated».
- [ ] Я выбираю `jsonb` осознанно и помню, что апдейт ключа блокирует всю строку.
- [ ] Я знаю, что массивы не проверяют размер и что поиск по элементам — сигнал денормализации.
- [ ] Я знаю, чем `enum` хуже/лучше `CHECK` и lookup-таблицы, и что значения enum нельзя удалять.
- [ ] Я использую identity-колонки и `bigint` там, где возможен рост.
- [ ] Я понимаю, что `UNIQUE` по умолчанию допускает несколько `NULL`.
- [ ] Я знаю, что FK не создаёт индекс на дочерней стороне, и добавляю его вручную.
- [ ] Я умею сделать уникальность только для живых строк через partial unique index.
- [ ] Я знаю, что `DEFERRABLE` работает только для UNIQUE/PK/FK/EXCLUDE.
- [ ] Я могу назвать минимум три способа снизить влияние `ALTER TABLE` (NOT VALID, lock_timeout, CONCURRENTLY/expand-contract).
- [ ] Я знаю, что `CREATE INDEX CONCURRENTLY` нельзя выполнять в транзакции и что при сбое остаётся INVALID-индекс.
- [ ] Я умею сканировать `uuid`, `timestamptz`, `numeric`, `jsonb` и массивы в pgx/v5 без потери точности.
- [ ] Я умею встроить миграции в бинарь и прогнать их в CI.

## Источники

1. PostgreSQL 19.0 Documentation (титульная страница, версия и дата релиза) — https://www.postgresql.org/docs/current/
2. PostgreSQL 19. 8.12. UUID Type (128 бит, RFC 9562, версии UUID) — https://www.postgresql.org/docs/current/datatype-uuid.html
3. PostgreSQL 19. 9.15. UUID Functions (gen_random_uuid, uuidv4, uuidv7, uuid_extract_timestamp, uuid-ossp) — https://www.postgresql.org/docs/current/functions-uuid.html
4. PostgreSQL 19. F.26. pgcrypto (gen_random_uuid помечен Obsolete, вызывает ядровую функцию) — https://www.postgresql.org/docs/current/pgcrypto.html
5. PostgreSQL 19. 8.5. Date/Time Types (хранение в UTC, потеря зоны, timestamp без зоны, now()) — https://www.postgresql.org/docs/current/datatype-datetime.html
6. PostgreSQL 19. 8.1. Numeric Types (numeric для денег, precision/scale, float inexact, serial) — https://www.postgresql.org/docs/current/datatype-numeric.html
7. PostgreSQL 19. 8.2. Monetary Types (lc_monetary, локаль-зависимый вывод, не рекомендован float→money) — https://www.postgresql.org/docs/current/datatype-money.html
8. PostgreSQL 19. 8.14. JSON Types (json vs jsonb, GIN, jsonb_path_ops, блокировка строки) — https://www.postgresql.org/docs/current/datatype-json.html
9. PostgreSQL 19. 8.15. Arrays (размеры не проверяются, нумерация с 1, ANY/&&, «arrays are not sets») — https://www.postgresql.org/docs/current/arrays.html
10. PostgreSQL 19. 8.7. Enumerated Types (порядок, ALTER TYPE, ограничения, 4 байта) — https://www.postgresql.org/docs/current/datatype-enum.html
11. PostgreSQL 19. 8.3. Character Types (text/varchar/char, отсутствие разницы в производительности) — https://www.postgresql.org/docs/current/datatype-character.html
12. PostgreSQL 19. 5.3. Identity Columns (GENERATED ALWAYS/BY DEFAULT, NOT NULL, отсутствие гарантии уникальности) — https://www.postgresql.org/docs/current/ddl-identity-columns.html
13. PostgreSQL 19. 5.4. Generated Columns (VIRTUAL по умолчанию, STORED, immutable-выражения) — https://www.postgresql.org/docs/current/ddl-generated-columns.html
14. PostgreSQL 19. 5.5. Constraints (PK/UNIQUE/NULLS NOT DISTINCT/FK actions/CHECK/EXCLUDE, отсутствие индекса для FK) — https://www.postgresql.org/docs/current/ddl-constraints.html
15. PostgreSQL 19. 11.8. Partial Indexes (partial unique index для подмножества строк) — https://www.postgresql.org/docs/current/indexes-partial.html
16. PostgreSQL 19. ALTER TABLE (ACCESS EXCLUSIVE по умолчанию, перезапись таблицы, NOT VALID/VALIDATE, DROP COLUMN) — https://www.postgresql.org/docs/current/sql-altertable.html
17. PostgreSQL 19. CREATE INDEX (CONCURRENTLY, два сканирования, INVALID-индекс, запрет в транзакции) — https://www.postgresql.org/docs/current/sql-createindex.html
18. PostgreSQL 19. SET CONSTRAINTS (DEFERRABLE, какие типы ограничений откладываются) — https://www.postgresql.org/docs/current/sql-set-constraints.html
19. PostgreSQL 19. 13.3. Explicit Locking (режимы блокировок, ACCESS EXCLUSIVE, SHARE для CREATE INDEX) — https://www.postgresql.org/docs/current/explicit-locking.html
20. PostgreSQL 19. 19.11.1. Statement Behavior (lock_timeout, statement_timeout) — https://www.postgresql.org/docs/current/runtime-config-client.html
21. PostgreSQL 19. Appendix A. PostgreSQL Error Codes (23505, 23503, 23514, 40001) — https://www.postgresql.org/docs/current/errcodes-appendix.html
22. pgtype v5.13.0. Package documentation (UUID/Timestamptz/Numeric/Array, маппинг time.Time, Example Json) — https://pkg.go.dev/github.com/jackc/pgx/v5/pgtype
23. pgx v5.13.0. Package documentation (сканирование массивов в Go-слайс, CollectRows, ErrNoRows) — https://pkg.go.dev/github.com/jackc/pgx/v5
24. pgconn v5.13.0. Package documentation (PgError: Code, ConstraintName) — https://pkg.go.dev/github.com/jackc/pgx/v5/pgconn
25. pressly/goose. README (install, аннотации Up/Down, NO TRANSACTION, embed, fix в CI) — https://github.com/pressly/goose
26. golang-migrate/migrate. README (CLI, up/down файлы, migrate.New/Up/Steps) — https://github.com/golang-migrate/migrate
27. Atlas Documentation (declarative и versioned workflow, установка, проверки в CI) — https://atlasgo.io/docs
28. Atlas. Introduction to Versioned Migrations (migrate diff, --dev-url, atlas.sum, migrate apply) — https://atlasgo.io/versioned/intro
29. PostgreSQL 18. 9.14. UUID Functions (uuidv4/uuidv7 доступны в 18) — https://www.postgresql.org/docs/18/functions-uuid.html
30. PostgreSQL 18. 5.4. Generated Columns (VIRTUAL по умолчанию в 18) — https://www.postgresql.org/docs/18/ddl-generated-columns.html
