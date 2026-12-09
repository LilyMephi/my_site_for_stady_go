# Транзакции и конкурентность в PostgreSQL

**Дата:** 09.12.2026
**Блок:** 3 — Транзакции
**Проекты курса:** 01 TaskFlow, 02 Pulse, 04 Ledger
**Цель:** Научиться писать транзакции, корректные при параллельных запросах и сбоях: уровни изоляции, пессимистичные и оптимистичные блокировки, обработка `40001`/`40P01`, аккуратная работа с транзакцией в Go через pgx/v5.

> Версия: PostgreSQL 19 (`/docs/current`, релиз 19.11.2026) [1]; примеры совместимы с 18+, отличия отмечены (`transaction_timeout` — 17+). pgx v5.13.0, Go 1.25+ [17].

## Что нужно освоить (карта темы)

- **ACID и транзакция** — WAL/MVCC, `BEGIN`/`COMMIT`/`ROLLBACK`, savepoints, `25P02` (§1–2).
- **Изоляция** — RC по умолчанию, RR, Serializable, таблица аномалий (§3).
- **Блокировки** — 4 режима `FOR ...`, `NOWAIT`, `SKIP LOCKED`, `version`-колонка, retry (§4–5).
- **Дедлоки, advisory locks, долгие транзакции** — `40P01`, порядок захвата, bloat, таймауты (§6–8).
- **Go + pgx** — `pgx.Tx`, `defer Rollback`, retry helper, `pgxpool` (§9).

## Теория

### 1. ACID в PostgreSQL: где живёт каждая буква

ACID — четыре разных механизма, а не один.

| Свойство | Механизм | Что ломает |
|---|---|---|
| Atomicity | WAL + MVCC: незавершённые версии строк невидимы, при сбое всё вне WAL отбрасывается | `COMMIT` не дошёл до WAL |
| Consistency | Ограничения (`CHECK`, `UNIQUE`, `FK`), триггеры, типы | Логика приложения вне БД |
| Isolation | MVCC: у транзакции свой снимок | Выбранный уровень изоляции |
| Durability | WAL сбрасывается до ответа клиенту (`synchronous_commit = on`) | `synchronous_commit = off` [9] |

**Atomicity + Durability — это WAL.** Страницы данных пишутся на диск только после того, как в журнал попали записи об изменениях; при сбое СУБД «докручивает» (redo) WAL и отбрасывает всё, чего в нём нет [8]. Значит, `COMMIT` — не «записать таблицу», а «сбросить WAL-запись и получить подтверждение»: поэтому он дешёвый, и один `fsync` закрывает много мелких транзакций [8].

**Isolation — это MVCC, а не блокировки чтения.** Читатель видит снимок и не блокирует писателя; старые версии строк живут, пока их может увидеть хоть одна транзакция, поэтому долгая транзакция мешает `VACUUM` (§8).

**Durability имеет переключатель.** При `synchronous_commit = off` сервер не ждёт `fsync` WAL: подтверждение быстрее, но последние транзакции могут потеряться при падении сервера (не клиента) [9]; для метрик допустимо, для денег — нет.

**Запомнить:** последовательности (`serial`, `nextval`) не транзакционны — значение видно другим сессиям сразу и не откатывается при `ROLLBACK` [2]. Дыры в `id` — норма.

### 2. Управление транзакцией

#### 2.1. Autocommit и неявные транзакции

Вне блока `BEGIN` PostgreSQL работает в autocommit: **каждый оператор — отдельная транзакция**, commit выполняется неявно в конце успешного оператора, rollback — при ошибке [4]. Поэтому `INSERT`, за которым идёт `UPDATE` без `BEGIN`, — две независимые транзакции, и падение между ними оставит данные наполовину изменёнными.

В Go autocommit — тоже поведение по умолчанию: `pool.Exec` без `Begin` выполняет оператор в собственной транзакции.

#### 2.2. `COMMIT`, `ROLLBACK` и aborted state

```sql
BEGIN;
UPDATE accounts SET balance = balance - 100 WHERE id = 1;
UPDATE accounts SET balance = balance + 100 WHERE id = 2;
COMMIT;
```

Если второй `UPDATE` упадёт (например, `CHECK (balance >= 0)`), транзакция переходит в **aborted state**: все команды, кроме `COMMIT` и `ROLLBACK`, отклоняются, причём `COMMIT` ведёт себя как `ROLLBACK` [7]. Клиент получает `25P02` (`in_failed_sql_transaction`) [10]. Вывод: после ошибки нужен `ROLLBACK`, а не «попробую ещё один запрос».

#### 2.3. Savepoints

Вложенных транзакций нет, но есть savepoints — точка внутри транзакции, к которой можно откатиться, не теряя всю транзакцию [5].

```sql
BEGIN;
INSERT INTO transfers (from_account_id, to_account_id, amount) VALUES (1, 2, 100);

SAVEPOINT sp_bonus;
UPDATE accounts SET balance = balance + 10 WHERE id = 2;  -- необязательная часть
ROLLBACK TO SAVEPOINT sp_bonus;                            -- откатили только её

COMMIT;  -- применилось всё, кроме бонуса
```

- `ROLLBACK TO SAVEPOINT` **не закрывает** транзакцию — это единственный способ выйти из aborted state, не откатывая всё [7].
- `RELEASE SAVEPOINT` уничтожает точку, сохраняя эффект команд после неё; одноимённый старый savepoint снова станет доступен [5].
- Блокировки, взятые после savepoint, освобождаются при откате к нему [3].

#### 2.4. Статус, `READ ONLY`, `DEFERRABLE`

Соединение имеет статус `I` (вне транзакции), `T` (в транзакции) или `E` (failed/aborted); в pgx — `conn.PgConn().TxStatus()` [18]. В состоянии `E` бессмысленно слать SQL.

`SET TRANSACTION READ ONLY` запрещает `INSERT`/`UPDATE`/`DELETE`/`MERGE`, DDL и `COPY FROM` в нетемпорарные таблицы, но это «высокоуровневое» понятие: оно не запрещает все записи на диск [6]. `DEFERRABLE` работает только с `SERIALIZABLE READ ONLY` — транзакция ждёт на старте безопасный снимок и дальше не рискует получить `40001` [6].

### 3. Уровни изоляции

PostgreSQL реализует три уровня: `READ UNCOMMITTED` работает как `READ COMMITTED` [2]. Уровень задаётся в `BEGIN`/`SET TRANSACTION` и **не меняется после первого запроса** транзакции [6].

#### 3.1. Таблица аномалий (Table 13.1)

| Уровень | Dirty read | Nonrepeatable read | Phantom read | Serialization anomaly |
|---|---|---|---|---|
| Read uncommitted | допускается (в PG — нет) | возможен | возможен | возможен |
| Read committed (default) | нет | **возможен** | **возможен** | **возможен** |
| Repeatable read | нет | нет | допускается (в PG — нет) | **возможен** |
| Serializable | нет | нет | нет | нет |

Источник: Table 13.1 [2]. RR в PostgreSQL не допускает phantom read — это сильнее стандарта, и стандарт это разрешает [2]. Что реально болит в коде:

| Аномалия | Суть | RC | RR | Serializable |
|---|---|---|---|---|
| Lost update | два read-modify-write перезаписали друг друга | да | нет (ценой `40001`) | нет |
| Write skew | обе транзакции прочитали инвариант и обе его нарушили | да | **да** | нет |
| Phantom | повторный запрос вернул другой набор строк | да | нет | нет |

#### 3.2. Read Committed: снимок на каждый оператор

Каждый `SELECT` видит данные, закоммиченные **до начала этого запроса**; два соседних `SELECT` в одной транзакции могут увидеть разное [2].

`UPDATE`/`DELETE` ищут строки по снимку на начало команды, но если строка уже обновлена конкурентом — ждут завершения его транзакции, а после коммита **перечитывают новую версию и заново проверяют `WHERE`** [2]. Поэтому `UPDATE accounts SET balance = balance + 100` не теряет обновление, а read-modify-write в приложении — теряет.

#### 3.3. Repeatable Read: снимок на транзакцию

Снимок берётся на первом нетранзакционном операторе и держится до конца транзакции [2]. Если транзакция пытается изменить строку, которую конкурент изменил после начала снимка, сервер прерывает её:

```text
ERROR:  could not serialize access due to concurrent update
```

Это `40001` (`serialization_failure`) [10]. Документация предписывает прервать транзакцию и **повторить целиком**: при повторном запуске снимок уже включает чужое изменение [2]. Read-only транзакции на RR таких ошибок не получают [2].

Про write skew документация говорит аккуратно: снимок RR «не обязательно согласован с каким-либо последовательным выполнением», поэтому бизнес-правила «скорее всего не будут работать корректно без явных блокировок» [2]. Каждая транзакция по отдельности права, вместе — инвариант нарушен.

#### 3.4. Serializable: SSI

Serializable = Repeatable Read + отслеживание read/write-зависимостей (Serializable Snapshot Isolation) [2]. Дополнительных блокировок нет, есть overhead на мониторинг, а при потенциальной аномалии одна транзакция прерывается:

```text
ERROR:  could not serialize access due to read/write dependencies among transactions
```

Тоже `40001` [2][10]. Механика — predicate locks (`SIReadLock` в `pg_locks`), которые **не блокируют** и потому не могут вызвать дедлок [2]. Следствие: данные, прочитанные в Serializable-транзакции, валидны только после успешного коммита [2]. Цена: последовательный скан берёт predicate lock на всю таблицу и повышает частоту `40001` [2].

**Запомнить:** `40001` — штатный сигнал «повтори». Ретраится **вся транзакция с новым снимком**, а не отдельный оператор: частичный ретрай уже видит противоречивое состояние.

### 4. Пессимистичные блокировки

#### 4.1. Четыре режима

`SELECT ... FOR <mode>` блокирует найденные строки до конца транзакции [3][11].

| Режим | Блокирует | Не блокирует | Кто берёт неявно |
|---|---|---|---|
| `FOR UPDATE` | `UPDATE`, `DELETE`, все `FOR ...` | обычный `SELECT` | `DELETE`; `UPDATE` ключевых колонок |
| `FOR NO KEY UPDATE` | `UPDATE`, `FOR UPDATE/SHARE/NO KEY UPDATE` | `FOR KEY SHARE` | обычный `UPDATE` |
| `FOR SHARE` | `UPDATE`, `DELETE`, `FOR UPDATE/NO KEY UPDATE` | `FOR SHARE`, `FOR KEY SHARE` | — |
| `FOR KEY SHARE` | `DELETE`, `UPDATE` ключа | остальные `UPDATE` | проверки FK |

Источник: Table 13.3 [3]. Блокировки строк **не влияют на чтение** — обычный `SELECT` их игнорирует; держатся до конца транзакции или до отката к savepoint; число строк не ограничено, но `FOR UPDATE` может писать на диск, помечая строки [3]. В RR/Serializable попытка заблокировать изменённую строку даёт `40001`, а не ожидание [3].

#### 4.2. `NOWAIT` и `SKIP LOCKED`

```sql
SELECT * FROM jobs WHERE id = $1 FOR UPDATE NOWAIT;   -- 55P03 вместо ожидания
SELECT * FROM jobs WHERE status = 'queued'
ORDER BY run_at, id
FOR UPDATE SKIP LOCKED LIMIT 10;                       -- «кто успел, тот взял»
```

`NOWAIT` возвращает ошибку, если строку нельзя заблокировать сразу (`55P03 lock_not_available`) [11][10]; `SKIP LOCKED` такие строки пропускает. Документация про `SKIP LOCKED` говорит прямо: пропуск заблокированных строк **даёт несогласованный взгляд на данные**, поэтому это не для общей работы, а для снятия конкуренции при нескольких потребителях queue-like таблицы [11].

#### 4.3. Очередь на `SKIP LOCKED`

```sql
BEGIN;

WITH claimed AS (
    SELECT id FROM jobs
    WHERE status = 'queued' AND run_at <= now()
    ORDER BY run_at, id
    FOR UPDATE SKIP LOCKED
    LIMIT $1
)
UPDATE jobs j
SET status = 'running', locked_at = now(), attempts = j.attempts + 1
FROM claimed c
WHERE j.id = c.id
RETURNING j.id, j.kind, j.payload;

COMMIT;
```

`FOR UPDATE` в CTE захватывает строки, `SKIP LOCKED` исключает уже взятые другим воркером, `UPDATE` фиксирует «взятие» в той же транзакции — два воркера не получат одну строку.

**Почему не для денежных переводов:** `SKIP LOCKED` нарушает порядок (строки пропускаются) и даёт несогласованное чтение [11], а для денег нужен строгий порядок и проверка инварианта. Переводы делают через `FOR UPDATE` без `SKIP LOCKED` и с сортировкой по `id` (§6).

### 5. Оптимистичные блокировки

Идея: не блокировать строку, пока «клиент думает», а проверить в момент записи, что её никто не менял. В схеме курса у `accounts` есть `version bigint`.

```sql
UPDATE accounts
SET balance = $2, version = version + 1
WHERE id = $1 AND version = $3
RETURNING version;
```

Вернулась строка — обновление применено; строк 0 — кто-то успел раньше: перечитать, пересчитать, повторить (retry loop) или вернуть `409`.

```go
tag, err := tx.Exec(ctx, `UPDATE accounts SET balance = $2, version = version + 1
    WHERE id = $1 AND version = $3`, id, newBalance, seenVersion)
if err != nil {
    return err
}
if tag.RowsAffected() == 0 {
    return ErrConflict // конкурентное изменение: retry или 409
}
```

Пессимистичный вариант лучше на коротких транзакциях и горячих строках, но создаёт очередь и риск дедлока; оптимистичный — там, где между чтением и записью проходит время, но при высокой конкуренции даёт шторм ретраев.

### 6. Дедлоки

Дедлок — два (или более) процесса держат блокировки, которые нужны друг другу [3].

```sql
-- сессия 1                                  -- сессия 2
BEGIN;                                       BEGIN;
UPDATE accounts SET balance = balance + 100 WHERE id = 1;
                                             UPDATE accounts SET balance = balance + 100 WHERE id = 2;
UPDATE accounts SET balance = balance - 100 WHERE id = 2;  -- ждёт сессию 2
                                             UPDATE accounts SET balance = balance - 100 WHERE id = 1;  -- ждёт сессию 1
```

- Проверка на дедлок запускается не сразу, а через `deadlock_timeout` (по умолчанию `1s`), потому что она дорогая [12].
- Обнаружив цикл, сервер аварийно завершает **одну** транзакцию; какую именно — предсказать нельзя [3].
- Клиент получает `40P01 deadlock_detected` [10], в логе сервера — `deadlock detected` с «кто кого ждёт».

Профилактика: **единый порядок захвата** («если бы обе транзакции обновляли строки в одном порядке, дедлока не было бы» [3], на практике — `ORDER BY id`); сначала самый строгий режим [3]; короткие транзакции, потому что ожидание блокировки в норме бесконечно [3]; ретрай `40P01`, если порядок гарантировать нельзя [3].

```sql
-- Правильно: счета блокируются в порядке возрастания id
SELECT id, balance FROM accounts WHERE id = ANY($1) ORDER BY id FOR UPDATE;
```

### 7. Advisory locks

Advisory lock — блокировка с прикладным смыслом: сервер не проверяет, что вы защищаете, он лишь выдаёт лок по числовому ключу [3].

```sql
SELECT pg_advisory_lock(42);        -- session-level, ждёт
SELECT pg_try_advisory_lock(42);    -- session-level, сразу true/false
SELECT pg_advisory_xact_lock(42);   -- transaction-level, до COMMIT/ROLLBACK
SELECT pg_advisory_xact_lock(hashtextextended('outbox-relay', 0));
```

Session-level держится до явного unlock или конца сессии, **не освобождается при `ROLLBACK`**, а повторный захват складывается — нужно столько же unlock [3][14]. Transaction-level освобождается автоматически в конце транзакции, ручного unlock нет [3][14]; сигнатуры — Table 9.110 [14].

Когда использовать: миграции, «ровно один лидер» фонового воркера, защита внешнего ресурса, которого нет строкой в таблице. По документации это быстрее флага в таблице, не создаёт bloat и автоматически чистится сервером [3]. В запросах с `LIMIT` порядок вычисления не гарантирован: лишние локи провисят до конца сессии [3].

### 8. Долгие транзакции

1. **Snapshot bloat.** Открытая транзакция удерживает горизонт видимости: `VACUUM` не может убрать версии, которые ей ещё видны, и таблица с индексами растёт [15].
2. **`idle in transaction`.** Сессия ничего не делает, но держит снимок и, возможно, блокировки; даже без блокировок это мешает vacuum [13].
3. **Очередь на блокировке.** Пока транзакция держит `ACCESS EXCLUSIVE`, остальные стоят в очереди, включая `SELECT` [3].

Виновников ищут в `pg_stat_activity` по `now() - xact_start` [16].

| Параметр | Что ограничивает | Типичное значение |
|---|---|---|
| `statement_timeout` | один оператор | 5–30 s |
| `lock_timeout` | ожидание одной блокировки | 1–3 s |
| `idle_in_transaction_session_timeout` | простой внутри транзакции | 10–60 s |
| `transaction_timeout` (17+) | всю транзакцию | 30–120 s |

`SET LOCAL statement_timeout = '5s'` и `SET LOCAL lock_timeout = '2s'` действуют до конца транзакции — удобно для request-scoped лимитов. `lock_timeout` больше `statement_timeout` ставить бессмысленно: сработает первый [13].

## Примеры SQL

**Воспроизведение `40001` на Repeatable Read.** Сессия 1 фиксирует снимок:

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT balance FROM accounts WHERE id = 1;   -- 1000.00
```

Сессия 2 меняет строку и коммитит:

```sql
UPDATE accounts SET balance = balance + 1 WHERE id = 1;
COMMIT;
```

Сессия 1 пытается изменить ту же строку:

```sql
UPDATE accounts SET balance = balance + 1 WHERE id = 1;
```

```text
ERROR:  could not serialize access due to concurrent update
```

Транзакция в состоянии `E`: остаётся `ROLLBACK` и повтор с новым снимком [2][7].

**Дедлок.** Сессии блокируют строки в противоположном порядке (`1→2` и `2→1`); через ~`deadlock_timeout` одна получит:

```text
ERROR:  deadlock detected
DETAIL:  Process 4242 waits for ShareLock on transaction 4243; blocked by process 4243.
        Process 4243 waits for ShareLock on transaction 4242; blocked by process 4242.
HINT:  See server log for query details.
```

**Диагностика блокировок** во время инцидента:

```sql
SELECT pid, locktype, mode, granted, relation::regclass
FROM pg_locks WHERE NOT granted;
```

**«Единственный лидер»:** `SELECT pg_try_advisory_lock(hashtextextended('outbox-relay', 0));` вернёт `true` первому экземпляру и `false` второму. Лок session-level — не забыть `pg_advisory_unlock` при штатном завершении [14].

## Пример на Go (pgx/v5)

### 9.1. Базовый паттерн: `defer` + `ErrTxClosed`

```go
func debit(ctx context.Context, pool *pgxpool.Pool, accountID, amount int64) error {
	tx, err := pool.Begin(ctx)
	if err != nil {
		return err
	}
	// После успешного Commit вернётся pgx.ErrTxClosed — это ожидаемо.
	defer func() { _ = tx.Rollback(ctx) }()

	if _, err := tx.Exec(ctx,
		`UPDATE accounts SET balance = balance - $2 WHERE id = $1`, accountID, amount); err != nil {
		return err
	}
	return tx.Commit(ctx)
}
```

- `Rollback` возвращает ошибку, для которой `errors.Is(err, pgx.ErrTxClosed)` истинно, если транзакция уже закрыта, «но в остальном безопасно вызывать многократно» — поэтому `defer tx.Rollback` безопасен после `Commit` [18][17]. Игнорировать все ошибки нельзя: остальные означают проблему с соединением, а `pgx.ErrTxCommitRollback` от `Commit` — признак проглоченной ранее ошибки [18].

Вместо ручного `defer` есть `pgx.BeginFunc`/`pgx.BeginTxFunc`: открывают транзакцию, вызывают функцию, коммитят при `nil` и откатывают при ошибке, игнорируя `ErrTxClosed` [18][17]; контекст там используется только для `BEGIN`/`COMMIT`/`ROLLBACK` и «не влияет на выполнение `fn`» [18].

### 9.2. Serializable-перевод с ретраем

```go
func isRetryable(err error) bool {
	var pgErr *pgconn.PgError
	if !errors.As(err, &pgErr) {
		return false
	}
	return pgErr.Code == "40001" || pgErr.Code == "40P01"
}

func transfer(ctx context.Context, pool *pgxpool.Pool, from, to, amount int64) error {
	const attempts = 5
	var lastErr error

	for i := 0; i < attempts; i++ {
		err := pgx.BeginTxFunc(ctx, pool,
			pgx.TxOptions{IsoLevel: pgx.Serializable},
			func(tx pgx.Tx) error {
				// Один порядок захвата для всех переводов — профилактика 40P01.
				for _, id := range []int64{min(from, to), max(from, to)} {
					var lockedID int64
					if err := tx.QueryRow(ctx,
						`SELECT id FROM accounts WHERE id = $1 FOR UPDATE`,
						id).Scan(&lockedID); err != nil {
						return err
					}
				}
				if _, err := tx.Exec(ctx,
					`UPDATE accounts SET balance = balance - $1 WHERE id = $2`, amount, from); err != nil {
					return err
				}
				if _, err := tx.Exec(ctx,
					`UPDATE accounts SET balance = balance + $1 WHERE id = $2`, amount, to); err != nil {
					return err
				}
				// Дальше в этой же транзакции — transfers и ledger_entries.
				return nil
			})
		if err == nil {
			return nil
		}
		if !isRetryable(err) {
			return err
		}
		lastErr = err

		select {
		case <-ctx.Done():
			return ctx.Err()
		case <-time.After(time.Duration(1<<i) * 50 * time.Millisecond):
		}
	}
	return fmt.Errorf("transfer: %d attempts exhausted: %w", attempts, lastErr)
}
```

Правила, без которых код бесполезен:

1. Ретраится **вся** функция `fn`, а не отдельный `UPDATE`: нужен новый снимок [2].
2. Внутри `fn` не должно быть внешних side effect (HTTP, письмо): повтор выполнит их дважды.
3. `errors.As` нужен, потому что pgx оборачивает ошибки; текст сообщений локализуется, коды стабильны [20].

### 9.3. Воркер с `SKIP LOCKED`

```go
func claimBatch(ctx context.Context, pool *pgxpool.Pool, n int) ([]Job, error) {
	var jobs []Job

	err := pgx.BeginFunc(ctx, pool, func(tx pgx.Tx) error {
		rows, err := tx.Query(ctx, `
			WITH claimed AS (
			    SELECT id FROM jobs
			    WHERE status = 'queued' AND run_at <= now()
			    ORDER BY run_at, id
			    FOR UPDATE SKIP LOCKED
			    LIMIT $1
			)
			UPDATE jobs j
			SET status = 'running', locked_at = now(), attempts = j.attempts + 1
			FROM claimed c
			WHERE j.id = c.id
			RETURNING j.id, j.kind, j.payload`, n)
		if err != nil {
			return err
		}
		defer rows.Close()

		for rows.Next() {
			var j Job
			if err := rows.Scan(&j.ID, &j.Kind, &j.Payload); err != nil {
				return err
			}
			jobs = append(jobs, j)
		}
		return rows.Err()
	})
	return jobs, err
}
```

Транзакция закрывается сразу после «взятия»: работа идёт вне транзакции, иначе получится долгая транзакция (§8) и `idle in transaction`, пока воркер ходит в сеть.

### 9.4. `pgxpool` и конкурентность

`*pgx.Conn` **не** потокобезопасен — нужен `pgxpool` [17]; `pgxpool.Pool` имеет `Begin`/`BeginTx` и подходит для `pgx.BeginFunc`/`BeginTxFunc` [19][18]. `pgx.Tx` привязан к одному соединению: в горутины его передавать нельзя. Контекст в pgx **не** откатывает транзакцию при отмене: «в отличие от `database/sql`, контекст влияет только на команду begin; автоматического rollback при отмене контекста нет» [18]. Отменённый контекст оставит транзакцию открытой, пока вы не вызовете `Rollback` (или пока не сработает `idle_in_transaction_session_timeout`).

## Подводные камни

1. **Ретрай только части транзакции.** После `40001` нужен новый снимок и повтор всей операции, иначе решение принимается на противоречивых данных [2].
2. **Транзакция во время HTTP-вызова.** Пока идёт внешний запрос, держатся блокировки и снимок; при таймауте сервиса транзакция висит минуты. Собираем данные → закрываем → вызываем → открываем новую.
3. **Горутина на транзакцию.** `pgx.Tx` — одно соединение; параллельные `Exec` дадут гонку на протоколе.
4. **Забыть `RowsAffected()`.** `UPDATE ... WHERE version = $1` без проверки числа строк превращает конфликт в «тихий успех».
5. **Разный порядок блокировок.** Самая частая причина `40P01`; лечится `ORDER BY id` [3].
6. **`SKIP LOCKED` вместо FIFO.** Порядок не гарантирован, чтение несогласованное [11]; для строгой последовательности нужен один потребитель или явная нумерация.
7. **`FOR UPDATE` без индекса.** Блокируются все просмотренные строки, а не только подходящие: тысячи блокировок и дедлоки.
8. **`SET TRANSACTION` после запроса.** Уровень изоляции уже не изменить — будет предупреждение и прежний уровень [6].
9. **`COMMIT` в aborted state.** Он не спасает транзакцию, а откатывает её [7]; приложение должно это распознать.
10. **`synchronous_commit = off` «для скорости».** Это отказ от durability последних транзакций [9]; для платежей недопустимо.

## Практика (4–6 заданий)

1. **Savepoint-сценарий.** Проведите перевод, затем попробуйте начислить бонус, нарушающий `CHECK (balance >= 0)`. Откатитесь к savepoint и завершите транзакцию успешно. *Проверка:* в `ledger_entries` две строки перевода, бонусной строки нет.
2. **Воспроизведите `40001`.** Двумя сессиями на `REPEATABLE READ` обновите одну строку, зафиксируйте текст ошибки и SQLSTATE; повторите на `READ COMMITTED` и объясните разницу. *Проверка:* два разных исхода и объяснение через «снимок на транзакцию» vs «снимок на оператор».
3. **Очередь на `SKIP LOCKED`.** Запустите двух воркеров на `jobs`; убедитесь, что ни одно задание не выдано дважды и второй воркер не ждёт первого. *Проверка:* нет двух `running` на одном `id`, `attempts` соответствует числу выдач.
4. **Оптимистичная блокировка.** Реализуйте `UPDATE ... WHERE version = $2 RETURNING version` с обработкой `0 rows` и сымитируйте двух конкурентных клиентов. *Проверка:* ровно один конфликт в логе, баланс изменился один раз.
5. **Дедлок по требованию.** Соберите две транзакции с противоположным порядком блокировки, получите `40P01`, затем перепишите с `ORDER BY id` и прогоните 10 раз. *Проверка:* до правки — ошибка в течение `deadlock_timeout`; после — 10/10 успешных прогонов.
6. **Таймауты.** С `lock_timeout = '1s'` заблокируйте строку в одной сессии и обновите её в другой; объясните, почему `statement_timeout` тут не сработал бы. *Проверка:* ошибка `55P03`, ожидание ≈ 1 s.

## Чек-лист самопроверки

- [ ] Объясняю, почему `COMMIT` дешёвый и что именно сбрасывается на диск [8].
- [ ] Называю уровень по умолчанию и то, что он даёт снимок на оператор [2].
- [ ] Знаю SQLSTATE для `40001`, `40P01`, `25P02`, `55P03` [10].
- [ ] Называю четыре режима строчных блокировок и кто их берёт неявно [3].
- [ ] Объясняю, почему `SKIP LOCKED` не подходит для денег [11].
- [ ] Объясняю, почему дедлок разрешает сервер и как его предотвратить [3].
- [ ] Помню, что `pg_advisory_lock` не освобождается при `ROLLBACK` [3].
- [ ] Пишу `defer tx.Rollback(ctx)` и объясняю роль `pgx.ErrTxClosed` [18].
- [ ] Ретраю `40001`/`40P01` целиком, с новым снимком и backoff.

## Источники

1. PostgreSQL 19, Chapter 13 «Concurrency Control» — https://www.postgresql.org/docs/current/mvcc.html — место MVCC и блокировок в архитектуре.
2. PostgreSQL 19, §13.2 «Transaction Isolation» (Table 13.1, §13.2.1–13.2.3) — https://www.postgresql.org/docs/current/transaction-iso.html — уровни, аномалии, SSI, `40001`, нетранзакционность sequence.
3. PostgreSQL 19, §13.3 «Explicit Locking» — https://www.postgresql.org/docs/current/explicit-locking.html — режимы блокировок, дедлоки, advisory locks, освобождение при откате к savepoint.
4. PostgreSQL 19, `BEGIN` — https://www.postgresql.org/docs/current/sql-begin.html — autocommit и неявная транзакция на оператор.
5. PostgreSQL 19, `SAVEPOINT`, `ROLLBACK TO`, `RELEASE` — https://www.postgresql.org/docs/current/sql-savepoint.html , https://www.postgresql.org/docs/current/sql-rollback-to.html , https://www.postgresql.org/docs/current/sql-release-savepoint.html — вложенность и одноимённые savepoints.
6. PostgreSQL 19, `SET TRANSACTION` — https://www.postgresql.org/docs/current/sql-set-transaction.html — `READ ONLY`, `DEFERRABLE`, запрет смены уровня после первого запроса.
7. PostgreSQL 19, Tutorial §3.4 «Transactions» — https://www.postgresql.org/docs/current/tutorial-transactions.html — aborted state и `ROLLBACK TO` как выход из него.
8. PostgreSQL 19, §28.3 «Write-Ahead Logging» — https://www.postgresql.org/docs/current/wal-intro.html — WAL, redo, стоимость коммита.
9. PostgreSQL 19, §28.4 «Asynchronous Commit» — https://www.postgresql.org/docs/current/wal-async-commit.html — `synchronous_commit` и потеря последних транзакций.
10. PostgreSQL 19, Appendix A «Error Codes» — https://www.postgresql.org/docs/current/errcodes-appendix.html — `40001`, `40P01`, `25P02`, `55P03`.
11. PostgreSQL 19, `SELECT`, «The Locking Clause» — https://www.postgresql.org/docs/current/sql-select.html#SQL-FOR-UPDATE-SHARE — `NOWAIT`, `SKIP LOCKED`, предупреждение о несогласованном чтении.
12. PostgreSQL 19, §19.12 «Lock Management» — https://www.postgresql.org/docs/current/runtime-config-locks.html — `deadlock_timeout`, `log_lock_waits`.
13. PostgreSQL 19, §19.11.1 «Statement Behavior» — https://www.postgresql.org/docs/current/runtime-config-client.html — `statement_timeout`, `transaction_timeout`, `lock_timeout`, `idle_in_transaction_session_timeout`.
14. PostgreSQL 19, §9.29.10 «Advisory Lock Functions» (Table 9.110) — https://www.postgresql.org/docs/current/functions-admin.html#FUNCTIONS-ADVISORY-LOCKS — сигнатуры `pg_advisory_lock*`.
15. PostgreSQL 19, §24.1 «Routine Vacuuming» — https://www.postgresql.org/docs/current/routine-vacuuming.html — почему открытая транзакция мешает vacuum.
16. PostgreSQL 19, `pg_stat_activity` — https://www.postgresql.org/docs/current/monitoring-stats.html#MONITORING-PG-STAT-ACTIVITY-VIEW — диагностика `idle in transaction` и долгих транзакций.
17. pgx v5.13.0, package docs — https://pkg.go.dev/github.com/jackc/pgx/v5 — `Begin`/`BeginTx`, `BeginFunc`/`BeginTxFunc`, `Tx`, savepoint-вложенность, потокобезопасность `pgxpool`.
18. pgx v5.13.0, `tx.go` — https://github.com/jackc/pgx/blob/v5.13.0/tx.go — `ErrTxClosed`, `ErrTxCommitRollback`, семантика `Commit`/`Rollback`, «context only affects the begin command».
19. pgx v5.13.0, `pgxpool` — https://pkg.go.dev/github.com/jackc/pgx/v5/pgxpool — `Pool.Begin`, `Pool.BeginTx`.
20. pgx v5.13.0, `pgconn.PgError` — https://pkg.go.dev/github.com/jackc/pgx/v5/pgconn#PgError — поле `Code` (SQLSTATE); Go stdlib `errors.As` — https://pkg.go.dev/errors#As — извлечение `*pgconn.PgError` из обёрнутой ошибки.
