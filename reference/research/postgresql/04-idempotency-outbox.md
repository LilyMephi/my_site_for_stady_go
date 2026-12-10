# Идемпотентность и Transactional Outbox

**Дата:** 09.12.2026
**Блок:** 4 — Идемпотентность
**Проекты курса:** 01 TaskFlow, 02 Pulse, 04 Ledger
**Цель:** Сделать повторный HTTP-запрос и повторную доставку события безопасными. Освоить ключи идемпотентности в PostgreSQL, атомарный захват через `ON CONFLICT`, таблицу `outbox` и релей, который публикует события без потери и без «фантомных» записей.

> Версия: PostgreSQL 19 (`/docs/current`, релиз 19.11.2026) [19]; pgx v5.13.0 [14]. Примеры рассчитаны на 18+ и опираются на схему `reference/research/postgresql/init/01-schema.sql`.

## Что нужно освоить (карта темы)

- **Ретраи** — почему ответ «неизвестно» неизбежен, что дают at-most/at-least/exactly-once (§1).
- **Дизайн ключа** — кто генерирует, scope, payload hash, TTL, состояния (§2).
- **Схема** `idempotency_keys` — `UNIQUE`, `CHECK`, хранение ответа (§3).
- **Захват ключа** — `INSERT ... ON CONFLICT`, `RETURNING`, takeover, race-free (§4).
- **Одна транзакция** — бизнес-запись, ключ и outbox коммитятся вместе (§5).
- **SQLSTATE** — `23505`, `40001`, `40P01`, `pgconn.PgError` (§6).
- **Outbox** — dual write, релей, `SKIP LOCKED`, CDC, порядок (§7).
- **Retention** — батчи, партиции, autovacuum, `pg_cron` (§8).

## Теория

### 1. Почему ретраи неизбежны

Любой сетевой вызов может закончиться так, что клиент не узнает результат: таймаут, разрыв, падение процесса после записи в БД, но до ответа. Клиент видит «неизвестно» и обязан повторить, иначе рискует не выполнить операцию вообще. Значит, повтор должен быть безопасным на сервере.

| Гарантия | Что значит | Кто даёт |
|---|---|---|
| At most once | может потеряться, но не доставится дважды | RabbitMQ без ack [10] |
| At least once | не теряется, но может доставиться повторно | RabbitMQ с ack [10]; Kafka без идемпотентного продюсера [9] |
| Exactly once | обработано ровно один раз | Kafka: идемпотентный продюсер + транзакции, но только внутри Kafka [9] |

Kafka с 0.11 дедуплицирует повторную отправку по producer id + sequence и умеет транзакции на несколько партиций [9], но запись в вашу БД это не покрывает: атомарности между Kafka и PostgreSQL нет.

**Правило:** «at-least-once доставка + идемпотентная обработка»; «exactly once» — свойство **эффекта**, а не транспорта: дубль доставки допустим, дубль эффекта — нет.

### 2. Ключ идемпотентности: дизайн

Ключ — значение, которое **генерирует клиент**; сервер хранит его и состояние обработки, а при повторе возвращает сохранённый результат вместо повторного выполнения [8].

```http
POST /transfers HTTP/1.1
Idempotency-Key: 0ccb7813-e63d-4377-93c5-476cb93038f3
```

`Idempotency-Key` — пока **черновик** IETF (`draft-ietf-httpapi-idempotency-key-header-09`), не RFC [12]; де-факто стандарт введён Stripe и разобран у Brandur [8].

1. **Генерирует клиент**, а не сервер: серверный ключ на каждый запрос бесполезен, повтор придёт с новым. Формат — UUID или длинная случайная строка с `CHECK (char_length(key) <= 255)`.
2. **Scope.** `UNIQUE (user_id, key)` не даёт занять чужой ключ [8]; при глобальном PK всё равно проверяйте `user_id` при чтении.
3. **Payload hash.** Тот же ключ с другим телом — ошибка клиента: `409 Conflict` [8][11]. Без хеша сервер молча вернёт ответ на другой запрос.
4. **TTL.** Ключи нужны на горизонте ретраев: ~24–72 часа и процесс-«reaper» [8]; `expires_at` разрешает переиспользование после истечения.
5. **Состояния** `in_progress` → `completed` | `failed`; `failed` и истёкшие забираются повторно.
6. **Ответ целиком:** код, тело (JSONB) и заголовки — повтор должен вернуть то же, что первый клиент.

`409` означает конфликт состояния (ключ занят или тело не совпало) [11]; `Retry-After` говорит, сколько секунд ждать перед повтором [11].

### 3. Схема `idempotency_keys`

```sql
CREATE TABLE idempotency_keys (
    key              text PRIMARY KEY,
    user_id          uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    request_hash     text NOT NULL,
    status           text NOT NULL DEFAULT 'in_progress'
                     CHECK (status IN ('in_progress', 'completed', 'failed')),
    response_code    integer,
    response_body    jsonb,
    response_headers jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_at       timestamptz NOT NULL DEFAULT now(),
    expires_at       timestamptz NOT NULL DEFAULT now() + interval '24 hours',
    CONSTRAINT idempotency_keys_completed_has_response
        CHECK (status <> 'completed' OR response_code IS NOT NULL)
);

CREATE INDEX idempotency_keys_expires_idx ON idempotency_keys (expires_at);
```

- `PRIMARY KEY (key)` — уникальный индекс, нужный `ON CONFLICT (key)` как arbiter [2]; без него `ON CONFLICT` не скомпилируется.
- `CHECK` на `status` отсекает необрабатываемые состояния, `CHECK` «completed ⇒ есть код» ловит успех без ответа; `expires_at` служит для очистки и takeover.
- Альтернативный scope: `UNIQUE (user_id, key)` и `ON CONFLICT (user_id, key)` [8].

### 4. Захват ключа: `INSERT ... ON CONFLICT`

#### 4.1. Атомарный claim

```sql
INSERT INTO idempotency_keys (key, user_id, request_hash, status)
VALUES ($1, $2, $3, 'in_progress')
ON CONFLICT (key) DO NOTHING
RETURNING key;
```

Вернулась строка — ключ наш, выполняем операцию. Строк 0 — ключ существует, идём читать состояние. Если конфликтующая строка вставлена незакоммиченной транзакцией, `INSERT` дождётся её исхода [1][2], а `RETURNING` вернёт только реально вставленные строки [2].

#### 4.2. Чтение состояния под блокировкой

```sql
SELECT status, request_hash, response_code, response_body,
       expires_at <= now() AS expired
FROM idempotency_keys
WHERE key = $1 AND user_id = $2
FOR UPDATE;
```

`FOR UPDATE` сериализует повтор с транзакцией владельца: второй запрос ждёт коммита и видит финальное состояние. Без блокировки два повтора могут одновременно решить, что ключ просрочен, и оба начать работу.

| Состояние | Ответ |
|---|---|
| `request_hash` не совпал | `409` «ключ использован с другими параметрами» [8] |
| `completed` | сохранённые код, тело, заголовки |
| `in_progress`, не истёк | `409` + `Retry-After` [11] |
| `failed`/`expires_at <= now()`/строки нет | takeover или повторный `INSERT` |

#### 4.3. Takeover через `DO UPDATE ... WHERE`

```sql
INSERT INTO idempotency_keys (key, user_id, request_hash, status, expires_at)
VALUES ($1, $2, $3, 'in_progress', now() + interval '24 hours')
ON CONFLICT (key) DO UPDATE
SET status = 'in_progress', request_hash = EXCLUDED.request_hash,
    response_code = NULL, response_body = NULL,
    updated_at = now(), expires_at = now() + interval '24 hours'
WHERE idempotency_keys.status = 'failed'
   OR idempotency_keys.expires_at <= now()
RETURNING key;
```

- `ON CONFLICT DO UPDATE` гарантирует атомарный `INSERT` или `UPDATE` даже при высокой конкуренции — документированный upsert [2].
- `WHERE` видит существующую строку и `excluded`; при ложном условии строка **не возвращается**, но блокируется [2]: пустой `RETURNING` → ключ занят → `409`.
- В Read Committed `DO UPDATE` обновит строку, даже если она не видна снимку команды, но конфликтует по уникальному индексу [1].

#### 4.4. Альтернатива: `UNIQUE` в целевой таблице + `23505`

В учебной схеме курса `transfers.idempotency_key` объявлен `UNIQUE`: повтор даёт `23505`
(`unique_violation`) [3], после чего читаем существующую запись. Это упрощение для одной операции —
оно атомарно «бесплатно», но не хранит ответ, не различает `in_progress`/`failed` и не оставляет
места для TTL: удалять строки финансового журнала нельзя.

Канон главы 04 — отдельная `idempotency_keys`: она хранит ответ, состояние и `expires_at`, а
`transfers` остаётся вечным журналом. Колонка `transfers.idempotency_key` в мини-ledger оставлена,
чтобы показать альтернативу и разобрать `NULL` в задании 1.10; если совмещаете оба механизма,
`idempotency_keys` всё равно нужна для ответа и состояния, а `transfers` не очищается по TTL.
Полное соответствие схем — в [02-schema-design.md](02-schema-design.md#соответствие-канонической-схеме-главы-04).

### 5. Exactly-once effect внутри одной транзакции

Ключ бесполезен, если пишется отдельно от бизнес-изменения:

```sql
BEGIN;
INSERT INTO transfers (...) VALUES (...) RETURNING id;   -- бизнес-запись
INSERT INTO outbox (aggregate_type, aggregate_id, event_type, payload)
VALUES ('transfer', $1, 'transfer.completed', $2);         -- событие
UPDATE idempotency_keys
SET status = 'completed', response_code = 201, response_body = $3
WHERE key = $4;                                        -- результат
COMMIT;
```

Возможны ровно два исхода: «есть платёж, событие и ответ» или «нет ничего»; состояния «платёж есть, ключа нет» не существует. Так же работает идемпотентный consumer: обработчик вставляет id сообщения в таблицу обработанных **внутри той же транзакции**, и конфликт первичного ключа означает «уже обработано» [7].

**Нельзя** коммитить бизнес-запись до вставки ключа: падение между ними оставляет платёж без ключа, и повтор создаст второй.

### 6. SQLSTATE и обработка в Go

| Код | Имя | Когда |
|---|---|---|
| `23505` | `unique_violation` | повтор ключа, дубль в таблице [3] |
| `40001` | `serialization_failure` | SSI/конкурентное обновление: повторить транзакцию [3] |
| `40P01` | `deadlock_detected` | дедлок: повторить транзакцию [3] |

```go
func sqlState(err error) string {
	var pgErr *pgconn.PgError
	if errors.As(err, &pgErr) {
		return pgErr.Code
	}
	return ""
}
```

`pgconn.PgError` содержит `Code` (SQLSTATE) и метод `SQLState()` [15]; `errors.As` нужен, потому что pgx оборачивает ошибки. Сравнивать текст сообщений нельзя — он локализуется.

### 7. Transactional Outbox

#### 7.1. Проблема dual write

Два независимых действия неатомарны: отправили событие, а транзакция откатилась — потребители увидели несуществующее состояние; закоммитили и упали до отправки — событие потеряно. 2PC недоступен или нежелателен, а отправка «в середине транзакции» не гарантирует коммит [5].

#### 7.2. Решение

Событие пишется в ту же таблицу и ту же транзакцию, что и бизнес-изменение; отдельный процесс (relay) читает `outbox` и публикует [5].

```sql
CREATE TABLE outbox (
    id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    aggregate_type text NOT NULL,
    aggregate_id   uuid NOT NULL,
    event_type     text NOT NULL,
    payload        jsonb NOT NULL,
    created_at     timestamptz NOT NULL DEFAULT now(),
    published_at   timestamptz,
    attempts       integer NOT NULL DEFAULT 0
);

CREATE INDEX outbox_unpublished_idx
    ON outbox (created_at, id) WHERE published_at IS NULL;
```

Гарантии: сообщение уйдёт тогда и только тогда, когда закоммичена транзакция; порядок событий агрегата сохраняется; relay может опубликовать сообщение **более одного раза** (упал после публикации, но до отметки) — поэтому consumer должен быть идемпотентным [5].

#### 7.3. Два способа доставки

- **Polling publisher** — воркер опрашивает `outbox` и публикует: любая SQL-БД, но «tricky to publish events in order» [6].
- **CDC (Debezium)** — коннектор читает WAL, SMT `outbox event router` превращает строку в событие: нет polling-задержки, нужен Kafka Connect [13].

#### 7.4. Релей на `SKIP LOCKED`

```sql
SELECT id, aggregate_type, aggregate_id, event_type, payload
FROM outbox
WHERE published_at IS NULL
ORDER BY created_at, id
FOR UPDATE SKIP LOCKED
LIMIT $1;
```

`ORDER BY created_at, id` совпадает с частичным индексом и порядком вставки; `SKIP LOCKED` позволяет запустить несколько релеев, не блокируя друг друга [4].

Стратегии отметки: **отметить до публикации** — падение после `UPDATE` теряет событие; **опубликовать, затем отметить в той же транзакции** — падение даёт дубль, который переживает идемпотентный consumer [5][7]. Второй вариант предпочтителен.

**Нельзя** полагаться на то, что `producer.Flush()` или Kafka-транзакция станут частью транзакции PostgreSQL: это разные системы [5][9]. Порядок: ключ партиции в Kafka — `aggregate_id`, тогда события агрегата идут в одну партицию. Несколько релеев обгоняют друг друга, поэтому глобальный порядок не гарантируется — только внутри агрегата [5]; polling publisher предупреждает, что порядок даётся сложно [6].

### 8. Retention и очистка

`outbox` и `idempotency_keys` растут монотонно. Массовый `DELETE` — плохая идея: обычный `VACUUM` (и autovacuum) не возвращает место ОС (кроме пустых страниц в конце таблицы), а `VACUUM FULL` переписывает таблицу, требует времени и дополнительного диска [17]. Варианты:

1. **Батчи** по 1–10 тыс. строк: короткие транзакции, меньше WAL.
2. **Партиции по дате** (`PARTITION BY RANGE (created_at)`): старую партицию дешевле отсоединить/удалить, и это «also entirely avoid the VACUUM overhead caused by a bulk DELETE» [16].
3. **Планировщик:** `pg_cron` — `cron.schedule('nightly-cleanup', '30 3 * * *', $$...$$)` [18]; либо свой воркер.

```sql
-- PK обязан включать ключ партиционирования: PRIMARY KEY (id, created_at)
CREATE TABLE outbox (...) PARTITION BY RANGE (created_at);
CREATE TABLE outbox_2026_12 PARTITION OF outbox
    FOR VALUES FROM ('2026-12-01') TO ('2027-01-01');
```

PK и уникальные ограничения на партиционированной таблице должны включать все колонки ключа партиционирования [16].

### 9. API `POST /transfers`: state machine

Жизненный цикл ключа: `in_progress` → `completed` (повтор = replay) или `failed` (повтор разрешён); истёкший ключ забирается через takeover.

| Вход | Состояние ключа | Ответ |
|---|---|---|
| новый ключ | — | выполняем, `201` |
| повтор после успеха | `completed`, hash совпал | сохранённый `201` |
| повтор во время работы | `in_progress` | `409` + `Retry-After` |
| тот же ключ, другое тело | любой | `409`, не выполняем |
| повтор после `failed`/истечения | `failed`/`expired` | takeover, заново |

## Примеры SQL

**Claim и повтор.** Первый запрос:

```sql
INSERT INTO idempotency_keys (key, user_id, request_hash, status)
VALUES ('0ccb7813-e63d-4377-93c5-476cb93038f3',
        '11111111-1111-4111-8111-111111111111', 'sha256:...', 'in_progress')
ON CONFLICT (key) DO NOTHING
RETURNING key;
```

Первый запрос вернёт строку, повтор того же оператора — `INSERT 0 0`: строка не вставлена, ключ уже есть [2].

Takeover — `INSERT ... DO UPDATE ... WHERE` из §4.3: пустой `RETURNING` означает «ключ занят», отвечаем `409`.

**Очистка батчем:**

```sql
DELETE FROM outbox
WHERE id IN (
    SELECT id FROM outbox
    WHERE published_at < now() - interval '7 days'
    ORDER BY id
    LIMIT 1000
);
```

## Пример на Go (pgx/v5)

### Захват, выполнение и сохранение результата

```go
type Result struct {
	Code    int
	Body    []byte
	Headers map[string]string // сохраняем, чтобы replay был идентичным
}

func (s *Service) Pay(ctx context.Context, key string, req PayRequest, raw []byte) (Result, error) {
	sum := sha256.Sum256(raw)
	reqHash := hex.EncodeToString(sum[:])

	tx, err := s.pool.Begin(ctx)
	if err != nil {
		return Result{}, err
	}
	defer func() { _ = tx.Rollback(ctx) }() // после Commit вернёт pgx.ErrTxClosed [14]

	tag, err := tx.Exec(ctx, `
		INSERT INTO idempotency_keys (key, user_id, request_hash, status)
		VALUES ($1, $2, $3, 'in_progress')
		ON CONFLICT (key) DO NOTHING`,
		key, req.UserID, reqHash)
	if err != nil {
		return Result{}, err
	}

	if tag.RowsAffected() == 1 { // ключ наш: платёж + outbox + completed в одной tx
		res, err := s.execute(ctx, tx, key, req)
		if err != nil {
			return Result{}, err
		}
		return res, tx.Commit(ctx)
	}

	// Ключ уже есть: читаем под блокировкой строки, чтобы не гоняться с владельцем.
	var (
		status, storedHash string
		code               *int
		body               []byte
		expired            bool
	)
	err = tx.QueryRow(ctx, `
		SELECT status, request_hash, response_code, response_body, expires_at <= now()
		FROM idempotency_keys WHERE key = $1 AND user_id = $2
		FOR UPDATE`, key, req.UserID).Scan(&status, &storedHash, &code, &body, &expired)
	if err != nil {
		return Result{}, err
	}
	if storedHash != reqHash {
		return Result{}, ErrKeyReuse // 409
	}

	switch {
	case status == "completed":
		return Result{Code: *code, Body: body}, nil // replay
	case status == "in_progress" && !expired:
		return Result{}, ErrInProgress // 409 + Retry-After
	}
	// failed или истёк: забираем ключ; пустой RETURNING = кто-то успел раньше.
	tag, err = tx.Exec(ctx, `
		UPDATE idempotency_keys
		SET status = 'in_progress', request_hash = $2, response_code = NULL,
		    response_body = NULL, updated_at = now(), expires_at = now() + interval '24 hours'
		WHERE key = $1 AND (status = 'failed' OR expires_at <= now())`, key, reqHash)
	if err != nil {
		return Result{}, err
	}
	if tag.RowsAffected() == 0 {
		return Result{}, ErrInProgress
	}

	res, err := s.execute(ctx, tx, key, req)
	if err != nil {
		return Result{}, err
	}
	return res, tx.Commit(ctx)
}
```

`execute` делает бизнес-запись, кладёт событие в `outbox` и переводит ключ в `completed` — только через переданный `tx`, без собственного `Begin`.

### Релей outbox

```go
func (r *Relay) publishBatch(ctx context.Context) (int, error) {
	var n int

	err := pgx.BeginFunc(ctx, r.pool, func(tx pgx.Tx) error {
		rows, err := tx.Query(ctx, `
			SELECT id, aggregate_type, aggregate_id, event_type, payload
			FROM outbox
			WHERE published_at IS NULL
			ORDER BY created_at, id
			FOR UPDATE SKIP LOCKED
			LIMIT $1`, r.batchSize)
		if err != nil {
			return err
		}

		var events []Event
		for rows.Next() {
			var e Event
			if err := rows.Scan(&e.ID, &e.AggregateType, &e.AggregateID, &e.Type, &e.Payload); err != nil {
				rows.Close()
				return err
			}
			events = append(events, e)
		}
		rows.Close()
		if err := rows.Err(); err != nil {
			return err
		}

		// Публикуем до отметки: сбой даст дубль (at-least-once) [5].
		for _, e := range events {
			if err := r.publisher.Publish(ctx, e); err != nil {
				return err
			}
		}
		if len(events) == 0 {
			return nil
		}

		ids := make([]int64, len(events))
		for i, e := range events {
			ids[i] = e.ID
		}
		n = len(ids)
		_, err = tx.Exec(ctx, `
			UPDATE outbox SET published_at = now(), attempts = attempts + 1
			WHERE id = ANY($1)`, ids)
		return err
	})
	return n, err
}
```

Цикл релея: вызывать `publishBatch`, пока он возвращает `n > 0`, иначе спать секунду:

```go
func (r *Relay) Run(ctx context.Context) error {
	for ctx.Err() == nil {
		n, err := r.publishBatch(ctx)
		if err != nil {
			return err
		}
		if n == 0 {
			time.Sleep(time.Second) // проверка ctx — на следующей итерации
		}
	}
	return ctx.Err()
}
```

`Publish` вызывается внутри транзакции: соединение занято, поэтому батч маленький, а у продюсера свой таймаут. Отметка `published_at` и публикация не атомарны между системами — защита только идемпотентный consumer [5][7]. `pgx.BeginFunc` коммитит при `nil` и откатывает при ошибке [14].

## Подводные камни

1. **Ключ генерирует сервер на каждый запрос.** Повтор получит новый ключ, дедупликации не будет: ключ всегда от клиента [8].
2. **Две отдельные транзакции.** Ключ и бизнес-запись в разных транзакциях дают окно «платёж без ключа» — повтор создаст дубль [7].
3. **Ключ пишется после бизнес-записи.** То же окно с другой стороны: сбой после `COMMIT` — ключа нет.
4. **`DO UPDATE` без `WHERE`.** Затрёт `completed` пустым ответом; клиент увидит ошибку на успешной операции.
5. **Неограниченная таблица.** Без TTL и cleanup `idempotency_keys` и `outbox` растут вечно, а массовый `DELETE` раздувает таблицу без возврата места [17].
6. **Публикация до коммита.** Событие ушло, транзакция откатилась — потребители увидели несуществующее состояние [5].
7. **Надежда на Kafka-транзакции.** Они покрывают записи в Kafka, а не вашу БД [9].
8. **`SKIP LOCKED` без `ORDER BY`.** Порядок внутри агрегата теряется; сортируйте по `created_at, id` и ключуйте партицию по `aggregate_id` [4][5].
9. **Игнорирование `RowsAffected()`.** Пустой `RETURNING` — не «успех», а «ключ занят»: иначе два воркера выполнят одну операцию.

## Практика (4–6 заданий)

1. **Схема и состояния.** Создайте `idempotency_keys` с `CHECK` на статус и «completed ⇒ есть код»; вставьте некорректную строку. *Проверка:* `23514` при `status='completed'` без `response_code`.
2. **Два одновременных запроса.** Двумя сессиями выполните `INSERT ... ON CONFLICT (key) DO NOTHING`. *Проверка:* один `INSERT 0 1`, один `INSERT 0 0`.
3. **Takeover.** Доведите ключ до `failed`, захватите его через `DO UPDATE ... WHERE`, затем повторите с `status='in_progress'`. *Проверка:* takeover только для `failed`/`expired`, иначе пустой `RETURNING`.
4. **Outbox без потерь.** В одной транзакции вставьте перевод и событие; откатите — события нет; закоммитьте — релей его прочитал. *Проверка:* число событий равно числу закоммиченных переводов.
5. **Два релея.** Запустите два экземпляра на одном `outbox` с `SKIP LOCKED`. *Проверка:* нет пропусков; дубли возможны только при сбое, и consumer их отбрасывает.

## Чек-лист самопроверки

- [ ] Объясняю, почему at-least-once — норма, а exactly-once — свойство эффекта [9][10].
- [ ] Ключ генерирует клиент; серверный ключ на каждый запрос бесполезен [8].
- [ ] Знаю, зачем `request_hash` и какой код вернуть при несовпадении [8][11].
- [ ] В схеме есть `UNIQUE`/PK на ключе — иначе `ON CONFLICT` не сработает [2].
- [ ] Различаю `INSERT 0 1` и `INSERT 0 0` и правильно ветвлю логику [2].
- [ ] Знаю, зачем `WHERE` в `DO UPDATE` и что означает пустой `RETURNING` [2].
- [ ] Ключ, бизнес-запись и `outbox` коммитятся одной транзакцией [7].
- [ ] Различаю `23505`, `40001`, `40P01` и достаю код через `errors.As` [15].
- [ ] Объясняю, почему публикация до `COMMIT` запрещена [5].
- [ ] Релей использует `SKIP LOCKED` + `ORDER BY created_at, id` [4].
- [ ] Consumer идемпотентен: хранит id обработанных сообщений в той же транзакции [7].
- [ ] У `outbox` и `idempotency_keys` есть TTL/партиции и план очистки [16][17].

## Источники

1. PostgreSQL 19, §13.2 «Transaction Isolation» — https://www.postgresql.org/docs/current/transaction-iso.html — поведение `ON CONFLICT` при невидимых конфликтах в Read Committed.
2. PostgreSQL 19, `INSERT`, «ON CONFLICT Clause» — https://www.postgresql.org/docs/current/sql-insert.html — arbiter-индекс, `DO NOTHING`/`DO UPDATE`, `RETURNING`, блокировка строк при ложном `WHERE`.
3. PostgreSQL 19, Appendix A «Error Codes» — https://www.postgresql.org/docs/current/errcodes-appendix.html — `23505`, `40001`, `40P01`.
4. PostgreSQL 19, `SELECT`, «The Locking Clause» — https://www.postgresql.org/docs/current/sql-select.html#SQL-FOR-UPDATE-SHARE — `SKIP LOCKED` и предупреждение о несогласованном чтении.
5. microservices.io, «Pattern: Transactional outbox» — https://microservices.io/patterns/data/transactional-outbox.html — dual write, гарантии, повторная публикация, порядок.
6. microservices.io, «Pattern: Polling publisher» — https://microservices.io/patterns/data/polling-publisher.html — опрос outbox-таблицы и сложность порядка.
7. microservices.io, «Pattern: Idempotent consumer» — https://microservices.io/patterns/communication-style/idempotent-consumer.html — таблица обработанных сообщений в той же транзакции.
8. Brandur Leach, «Implementing Stripe-like Idempotency Keys in Postgres» — https://brandur.org/idempotency-keys — клиентский ключ, scope `(user_id, key)`, `409` при другом теле, TTL и reaper.
9. Apache Kafka, «Message Delivery Semantics» — https://kafka.apache.org/documentation/#semantics ; исходник: https://github.com/apache/kafka/blob/trunk/docs/design/design.md — at-most/at-least/exactly-once, идемпотентный продюсер, транзакции.
10. RabbitMQ, «Reliability Guide» — https://www.rabbitmq.com/docs/reliability — ack ⇒ at-least-once, без ack ⇒ at-most-once, дубли и идемпотентные потребители.
11. RFC 9110, §15.5.10 `409 Conflict` и §10.2.3 `Retry-After` — https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.10 , https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3 — семантика кода и заголовка.
12. IETF, `draft-ietf-httpapi-idempotency-key-header-09` — https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/ — черновик, не RFC.
13. Debezium, «Outbox Event Router» — https://debezium.io/documentation/reference/stable/transformations/outbox-event-router.html — CDC-вариант: захват outbox-таблицы + SMT.
14. pgx v5.13.0, package docs и `tx.go` — https://pkg.go.dev/github.com/jackc/pgx/v5 , https://github.com/jackc/pgx/blob/v5.13.0/tx.go — `BeginFunc`, `ErrTxClosed`, семантика `Commit`/`Rollback`.
15. pgx v5.13.0, `pgconn.PgError` — https://pkg.go.dev/github.com/jackc/pgx/v5/pgconn#PgError — поле `Code`; Go stdlib `errors.As` — https://pkg.go.dev/errors#As.
16. PostgreSQL 19, §5.13 «Table Partitioning» — https://www.postgresql.org/docs/current/ddl-partitioning.html — удаление партиций вместо `DELETE`; PK должен включать ключ партиционирования.
17. PostgreSQL 19, §24.1 «Routine Vacuuming» — https://www.postgresql.org/docs/current/routine-vacuuming.html — `VACUUM` не возвращает место ОС, `VACUUM FULL` переписывает таблицу.
18. pg_cron, README — https://github.com/citusdata/pg_cron — `cron.schedule(name, schedule, command)`.
19. PostgreSQL 19.0 Documentation (титульная страница, версия и дата релиза) — https://www.postgresql.org/docs/current/
