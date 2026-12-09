# SQL: CRUD, выборки, пагинация, JOIN, CTE, оконные функции

**Дата:** 09.12.2026
**Блок:** 1 — SQL
**Проекты курса:** 01 TaskFlow (CRUD и пагинация), 04 Ledger (списки записей)
**Цель:** научиться писать предсказуемые запросы, которые не ломаются на NULL, не деградируют на больших таблицах и возвращают изменённые данные одним round-trip. После блока вы должны уметь обосновать выбор между `OFFSET` и keyset-пагинацией, объяснить, зачем нужен `RETURNING`, и читать план запроса с точки зрения индексов.

Все примеры проверялись по документации PostgreSQL 19 — это текущая стабильная ветка (релиз 19.0, документация обновлена 19.11.2026) [1]. Примеры совместимы с 18+; единственная возможность, которой нет в 18, — `ON CONFLICT DO SELECT`, она отмечена отдельно.

## Что нужно освоить (карта темы)

- **CRUD и семантика NULL**: `SELECT/INSERT/UPDATE/DELETE`, операторы `WHERE`, `ORDER BY`, трёхзначная логика, `COALESCE`/`NULLIF`.
- **Пагинация**: `LIMIT/OFFSET` и его стоимость; keyset-пагинация по курсору `(created_at, id)`; требование к индексу.
- **`RETURNING`**: для `INSERT/UPDATE/DELETE`, вместе с `ON CONFLICT` и `UPDATE ... FROM`; почему это не «оптимизация», а способ убрать гонку.
- **JOIN**: `INNER/LEFT/RIGHT/FULL/CROSS`, self join, `LATERAL`, порядок соединения, JOIN vs подзапрос.
- **Подзапросы**: scalar, `IN`/`EXISTS`, коррелированные, derived tables.
- **CTE**: `WITH`, несколько CTE, data-modifying CTE, правила материализации.
- **Агрегация**: `GROUP BY`, `HAVING`, `FILTER`, `GROUPING SETS/ROLLUP/CUBE`, `DISTINCT` внутри агрегата.
- **Оконные функции**: `OVER`, `PARTITION BY`, frame, `ROW_NUMBER/RANK/DENSE_RANK`, `LAG/LEAD`, running totals, дедупликация.
- **Go-слой**: pgx/v5, `QueryRow/Scan`, `CollectRows`, корректные Go-типы.

## Теория

### 1. Логический порядок обработки запроса

Правило: читайте запрос в порядке выполнения, а не в порядке написания. PostgreSQL обрабатывает `FROM` → `WHERE` → `GROUP BY` → `HAVING` → оконные функции → список `SELECT` → `DISTINCT` → `ORDER BY` → `LIMIT/OFFSET` [2][3][4].

Почему это важно на практике:

- алиасы из `SELECT` нельзя использовать в `WHERE` (он выполняется раньше);
- оконные функции нельзя писать в `WHERE`/`HAVING`/`GROUP BY` — они вычисляются после группировки [2];
- `ORDER BY` может ссылаться на алиас или номер выходной колонки, потому что сортировка идёт после формирования выходной таблицы [3].

### 2. NULL: третий вариант истины

Правило: `NULL` — это «неизвестно», а не «пусто». Любое сравнение с `NULL` даёт `NULL`, а `WHERE` пропускает только строки, где условие истинно (`true`); `false` и `NULL` отбрасываются [2].

Следствия:

- `NULL = NULL` → `NULL`, поэтому проверка только через `IS NULL` / `IS NOT NULL`;
- `CHECK`-ограничение считается выполненным, если выражение дало `true` **или** `NULL` — то есть `CHECK (price > 0)` не запрещает `NULL` [19];
- `NOT IN (подзапрос)` ломается, если в подзапросе есть `NULL`: результат становится `NULL`, и строки не возвращаются. Документация прямо предупреждает, что с `NOT IN` новички попадают в ловушку чаще, и советует формулировать условие позитивно [7].

Инструменты:

- `COALESCE(a, b, c)` — первый не-NULL аргумент; вычисляет только нужные аргументы [5];
- `NULLIF(a, b)` — `NULL`, если `a = b`; удобно для защиты от деления на ноль: `total / NULLIF(cnt, 0)` [5];
- `IS DISTINCT FROM` — сравнение «как `<>`, но NULL-безопасное» [7].

### 3. Пагинация: `LIMIT/OFFSET` против keyset

**`LIMIT/OFFSET`.** Документация фиксирует два факта: (а) без `ORDER BY` порядок не определён, и оптимизатор учитывает `LIMIT`, поэтому разные значения `LIMIT/OFFSET` могут давать разные планы и разные подмножества строк; (б) строки, пропущенные `OFFSET`, всё равно вычисляются на сервере, поэтому большой `OFFSET` неэффективен [4].

Правило: `OFFSET` — это стоимость `O(offset)` по прочитанным и отброшенным строкам. Для админки на 20 страниц это нормально; для ленты «глубже 1000 элементов» — нет.

**Keyset (cursor) пагинация.** Вместо номера страницы клиент присылает позицию последней увиденной строки. Требуется **детерминированный полный порядок**, поэтому к `created_at` добавляется tiebreaker `id`: без него строки с одинаковым `created_at` могут дублироваться и теряться между страницами.

Точный запрос (следующая страница «вниз» по убыванию):

```sql
SELECT id, title, created_at
FROM posts
WHERE (created_at, id) < ($1, $2)      -- row comparison
ORDER BY created_at DESC, id DESC
LIMIT $3;
```

Почему это работает и что нужно для скорости:

- `(a, b) < (x, y)` — сравнение row constructor: элементы сравниваются слева направо, сравнение прекращается на первом неравном элементе [7];
- row comparison возможен только для операторов, входящих в B-tree operator class, то есть для `=, <>, <, <=, >, >=` [7] — поэтому нужен именно B-tree индекс;
- индекс должен повторять порядок сортировки: `CREATE INDEX posts_keyset_idx ON posts (created_at DESC, id DESC);`. B-tree умеет отдавать данные в порядке индекса и сканироваться в обратную сторону, поэтому индекс `(created_at, id)` тоже подходит для `ORDER BY created_at DESC, id DESC` [15]; для композитного индекса важны левые колонки — `(created_at, id)` эффективен для условия по `created_at`, а не наоборот [16];
- выигрыш тот же, что описан в документации для `ORDER BY ... LIMIT n`: при наличии индекса первые `n` строк читаются напрямую, без сортировки всего набора [15].

Композитный курсор в приложении кодируется в одну непрозрачную строку (например base64 от `created_at|id`), чтобы клиент не мог «подкрутить» порядок и чтобы формат курсора можно было менять.

### 4. `RETURNING`: один round-trip вместо двух

Правило: если после записи нужны сгенерированные значения (`id`, `created_at`, значения по умолчанию), просите их через `RETURNING`, а не делайте второй `SELECT`.

- `INSERT ... RETURNING` «primarily useful for obtaining values that were supplied by defaults» — это буквально рекомендация из документации [8];
- возвращаются только реально затронутые строки: «Only rows that were successfully inserted, updated, or selected will be returned» [8];
- `UPDATE ... RETURNING` может использовать колонки таблиц из `FROM` [9];
- `DELETE ... RETURNING` возвращает удалённые строки [10];
- `ON CONFLICT DO UPDATE` гарантирует атомарный исход «вставка или обновление» даже при высокой конкуренции [8] — поэтому `INSERT ... ON CONFLICT ... RETURNING` не имеет окна гонки, в отличие от пары «`SELECT`, потом `INSERT`».

Почему это не просто оптимизация: второй `SELECT` выполняется в другом snapshot и/или после того, как конкурент изменил строку. `RETURNING` возвращает то, что реально записала **эта** команда, — это свойство атомарности, а не производительности [8][9].

В PostgreSQL 19 появился `ON CONFLICT DO SELECT` — «идемпотентная вставка / get-or-create» с обязательным `RETURNING` [8]. Полезно, но учитывайте, что это новая возможность: в курсовых проектах на 17/18 её нет.

### 5. JOIN

Правило: тип соединения определяется вопросом «что делать со строками без пары», а не привычкой.

| Тип | Что попадает в результат |
|---|---|
| `INNER JOIN` | только пары, удовлетворяющие условию |
| `LEFT JOIN` | все строки левой таблицы + `NULL` справа, если пары нет |
| `RIGHT JOIN` | зеркально `LEFT` |
| `FULL JOIN` | все строки обеих сторон, недостающее — `NULL` |
| `CROSS JOIN` | декартово произведение `N*M` |

Формально: `CROSS JOIN` эквивалентен `INNER JOIN ... ON TRUE` и эквивалентен перечислению таблиц через запятую, но не при трёх и более таблицах, потому что `JOIN` связывает плотнее запятой [2].

Ключевая ловушка: условие в `ON` применяется **до** соединения, условие в `WHERE` — **после**. Для `LEFT JOIN` это даёт разные результаты: `ON t1.num = t2.num AND t2.value = 'xxx'` сохранит строки левой таблицы, а `WHERE t2.value = 'xxx'` их выбросит [2].

Self join — единственный способ соединить таблицу с собой; требуется алиас, иначе имя таблицы «затеняется» [2]:

```sql
SELECT e.id, e.name, m.name AS manager
FROM employees e
LEFT JOIN employees m ON m.id = e.manager_id;
```

`JOIN` против подзапроса: соединение почти всегда даёт планировщику больше свободы (можно переставить порядок, использовать hash/merge join). Подзапрос в `FROM` — это «чёрный ящик» с собственной границей оптимизации, если он не свернулся. Правило: сначала пишите соединение, подзапрос — когда нужна агрегация до соединения.

`LATERAL` — когда правая часть `FROM` должна видеть колонки левой. Без `LATERAL` подзапрос в `FROM` вычисляется независимо и не может ссылаться на другие элементы `FROM` [2]. Типовой кейс — «последние N событий на пользователя»:

```sql
SELECT u.id, last_event.id, last_event.created_at
FROM users u
LEFT JOIN LATERAL (
    SELECT e.id, e.created_at
    FROM events e
    WHERE e.user_id = u.id
    ORDER BY e.created_at DESC, e.id DESC
    LIMIT 3
) AS last_event ON true;
```

`LEFT JOIN LATERAL ... ON true` сохраняет пользователей без событий [2].

### 6. Подзапросы

- **Scalar subquery** — ровно одна строка и одна колонка; если строк нет, результат `NULL`; больше одной строки — ошибка [12].
- **`IN (subquery)`** — «равен любому»; при `NULL` слева или `NULL` в результате — `NULL`, не `false` [6].
- **`EXISTS (subquery)`** — проверка факта наличия строк; подзапрос обычно выполняется не до конца, а выходной список не важен (можно писать `SELECT 1`) [6].
- **Коррелированный подзапрос** — ссылается на внешние колонки; они действуют как константы на время одного вычисления [6].
- **Derived table** — подзапрос в `FROM`; по стандарту алиас обязателен, PostgreSQL разрешает опускать, но писать его — хорошая практика [2].

Правило выбора: `EXISTS` — когда нужен факт; `IN` — когда нужен список значений (и вы уверены в отсутствии `NULL`); `JOIN` — когда нужны колонки обеих таблиц.

### 7. CTE (`WITH`)

Правило: CTE — это именованный промежуточный результат для читаемости, а не «временная таблица» и не бесплатная абстракция.

**Материализация.** Нерекурсивный CTE без side-effect'ов по умолчанию сворачивается в родительский запрос, если ссылка на него одна; при двух и более ссылках — материализуется. Поведение можно переопределить: `MATERIALIZED` (посчитать отдельно) и `NOT MATERIALIZED` (вмерджить, риск двойного вычисления) [11].

Отсюда правило про «optimization fence»: multiply-referenced CTE **не даёт** протолкнуть ограничения родителя внутрь — PostgreSQL посчитает его «как написано», без отбрасывания строк, которые родитель потом всё равно отбросит [11]. Если CTE мешает плану — добавьте `NOT MATERIALIZED` (но проверьте, что функция внутри не станет вычисляться дважды) [11].

**Data-modifying CTE.** Внутри `WITH` разрешены `INSERT/UPDATE/DELETE/MERGE`, но только в `WITH`, прикреплённом к верхнеуровневому оператору. Такой CTE обязан иметь `RETURNING`, иначе он не образует таблицу и на него нельзя ссылаться [11]:

```sql
WITH moved AS (
    DELETE FROM posts
    WHERE author_id = $1
    RETURNING id
)
INSERT INTO audit_log (entity, entity_id, action)
SELECT 'post', id, 'delete' FROM moved
RETURNING entity_id;
```

Два важных свойства: data-modifying CTE выполняется **ровно один раз и до конца**, независимо от того, читает ли его основная часть; все подоператоры работают с одним snapshot и не видят изменений друг друга — единственный канал передачи данных — `RETURNING` [11]. Поэтому не пытайтесь обновить одну строку дважды в одном операторе: «only one of the modifications takes place», и какая именно — непредсказуемо [11].

### 8. Агрегация

Правило: `WHERE` фильтрует строки **до** группировки, `HAVING` — группы **после** [2].

```sql
SELECT author_id,
       count(*)                                  AS total,
       count(*) FILTER (WHERE views > 100)       AS popular,
       count(DISTINCT date_trunc('day', created_at)) AS active_days
FROM posts
WHERE created_at >= now() - interval '30 days'
GROUP BY author_id
HAVING count(*) >= 5;
```

- `count(*)` считает строки, `count(col)` — строки, где `col IS NOT NULL`; большинство агрегатов игнорируют `NULL` [12];
- `DISTINCT` внутри агрегата считает уникальные значения [12];
- `FILTER (WHERE ...)` подаёт в агрегат только подходящие строки — один проход вместо нескольких подзапросов [12];
- `GROUPING SETS/ROLLUP/CUBE` считают несколько уровней агрегации за один запрос; в строках, где колонка не участвует в grouping set, она заменяется на `NULL` [2] — различайте такие `NULL` через `GROUPING()` [2].

### 9. Оконные функции

Правило: окно не схлопывает строки (в отличие от `GROUP BY`), а добавляет вычисленное значение к каждой строке [13].

```sql
SELECT id, author_id, views,
       row_number() OVER (PARTITION BY author_id ORDER BY views DESC, id) AS rn,
       rank()       OVER (PARTITION BY author_id ORDER BY views DESC)      AS rnk,
       dense_rank() OVER (PARTITION BY author_id ORDER BY views DESC)      AS drnk,
       lag(views)   OVER (PARTITION BY author_id ORDER BY created_at, id)  AS prev_views,
       sum(views)   OVER (PARTITION BY author_id ORDER BY created_at, id
                          ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS running_total
FROM posts;
```

- `row_number()` — 1..N внутри партиции без повторов; `rank()` — с пропусками после «равных» строк; `dense_rank()` — без пропусков [14];
- «равные» строки (peer group) определяются только по `ORDER BY` окна, и все ранжирующие функции дают одинаковый ответ для peer group [14];
- frame по умолчанию — `RANGE UNBOUNDED PRECEDING` (от начала партиции до последнего peer'а текущей строки); без `ORDER BY` frame = вся партиция [12];
- running total получается либо из дефолтного frame с `ORDER BY`, либо явно через `ROWS BETWEEN ...` [14];
- фильтровать результат окна в `WHERE` нельзя — нужен подзапрос/CTE [13].

Дедупликация — самый частый практический кейс:

```sql
WITH ranked AS (
    SELECT id,
           row_number() OVER (PARTITION BY lower(email) ORDER BY created_at, id) AS rn
    FROM users
)
DELETE FROM users u
USING ranked r
WHERE u.id = r.id AND r.rn > 1;
```

## Примеры SQL

Схема для всех примеров (runnable в `psql`):

```sql
CREATE TABLE users (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email      text        NOT NULL UNIQUE,
    name       text        NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE posts (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    author_id  bigint      NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    title      text        NOT NULL,
    body       text        NOT NULL DEFAULT '',
    views      integer     NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX posts_keyset_idx ON posts (created_at DESC, id DESC);
CREATE INDEX posts_author_idx ON posts (author_id, created_at DESC, id DESC);
```

**CRUD.**

```sql
INSERT INTO users (email, name) VALUES ('a@example.com', 'Alice');

UPDATE users SET name = 'Alice A.' WHERE id = 1;

DELETE FROM users WHERE email = 'a@example.com';

SELECT id, email FROM users
WHERE created_at >= now() - interval '7 days'
  AND name ILIKE 'a%'
ORDER BY created_at DESC, id DESC;
```

**NULL-семантика.**

```sql
SELECT count(*) FILTER (WHERE name IS NULL)     AS null_names,
       count(*) FILTER (WHERE name IS NOT NULL) AS named
FROM users;

SELECT coalesce(nullif(trim(name), ''), '(без имени)') FROM users;
```

**`RETURNING`.**

```sql
INSERT INTO posts (author_id, title, body)
VALUES (1, 'Первый пост', 'текст')
RETURNING id, created_at;

UPDATE posts
SET views = views + 1
WHERE id = 1
RETURNING id, views;
```

**UPSERT с `RETURNING`.**

```sql
INSERT INTO users (email, name)
VALUES ('a@example.com', 'Alice')
ON CONFLICT (email) DO UPDATE
    SET name = EXCLUDED.name
RETURNING id, created_at;
```

**`UPDATE ... FROM ... RETURNING`.**

```sql
UPDATE posts p
SET views = p.views + s.delta
FROM post_stats s
WHERE s.post_id = p.id
  AND s.day = CURRENT_DATE
RETURNING p.id, p.views;
```

Правило безопасности: `FROM` должен давать не более одной строки на обновляемую строку, иначе какая из них применится — не определено [9].

**JOIN: агрегат по левой таблице.**

```sql
SELECT u.id, u.email, count(p.id) AS posts_count
FROM users u
LEFT JOIN posts p ON p.author_id = u.id
GROUP BY u.id, u.email
ORDER BY posts_count DESC, u.id;
```

`count(p.id)`, а не `count(*)`, иначе пользователи без постов получат `1` (строка `LEFT JOIN` с `NULL`).

**Подзапросы.**

```sql
-- EXISTS: авторы, у которых есть пост с >1000 просмотров
SELECT u.id, u.email
FROM users u
WHERE EXISTS (
    SELECT 1 FROM posts p WHERE p.author_id = u.id AND p.views > 1000
);

-- Безопасная замена NOT IN
SELECT u.id FROM users u
WHERE NOT EXISTS (SELECT 1 FROM posts p WHERE p.author_id = u.id);
```

**CTE + окно + keyset (типовая выдача ленты).**

```sql
WITH page AS (
    SELECT p.id, p.title, p.created_at, p.author_id,
           row_number() OVER (ORDER BY p.created_at DESC, p.id DESC) AS rn
    FROM posts p
    WHERE (p.created_at, p.id) < ($1, $2)
    ORDER BY p.created_at DESC, p.id DESC
    LIMIT $3
)
SELECT page.*, u.name AS author_name
FROM page
JOIN users u ON u.id = page.author_id
ORDER BY page.created_at DESC, page.id DESC;
```

**Агрегация с `GROUPING SETS`.**

```sql
SELECT author_id,
       date_trunc('day', created_at) AS day,
       count(*) AS posts,
       grouping(author_id, date_trunc('day', created_at)) AS g
FROM posts
GROUP BY GROUPING SETS ((author_id), (date_trunc('day', created_at)), ())
ORDER BY g, author_id NULLS LAST;
```

## Пример на Go (pgx/v5)

Проверено по документации pgx v5.13.0 (ноябрь 2026) [17] и пакета `pgtype` [18]. `QueryRow(...).Scan(...)` — базовый способ получить одну строку [17]; ошибку «нет строк» проверяйте через `errors.Is(err, pgx.ErrNoRows)` [17].

```go
package repo

import (
	"context"
	"errors"
	"fmt"
	"time"

	"github.com/jackc/pgx/v5"
)

type Post struct {
	ID        int64     `db:"id"`
	AuthorID  int64     `db:"author_id"`
	Title     string    `db:"title"`
	CreatedAt time.Time `db:"created_at"`
}

// Cursor — позиция последней отданной строки. Клиенту отдаём её в base64.
type Cursor struct {
	CreatedAt time.Time
	ID        int64
}

// CreatePost использует RETURNING: id и created_at приходят из той же команды,
// второго SELECT и окна гонки нет.
func CreatePost(ctx context.Context, conn *pgx.Conn, authorID int64, title, body string) (Post, error) {
	var p Post
	err := conn.QueryRow(ctx, `
		INSERT INTO posts (author_id, title, body)
		VALUES ($1, $2, $3)
		RETURNING id, author_id, title, created_at`,
		authorID, title, body,
	).Scan(&p.ID, &p.AuthorID, &p.Title, &p.CreatedAt)
	if err != nil {
		return Post{}, fmt.Errorf("insert post: %w", err)
	}
	return p, nil
}

// ListPosts — keyset-пагинация. cur == nil означает первую страницу.
func ListPosts(ctx context.Context, conn *pgx.Conn, cur *Cursor, limit int) ([]Post, *Cursor, error) {
	const firstPage = `
		SELECT id, author_id, title, created_at
		FROM posts
		ORDER BY created_at DESC, id DESC
		LIMIT $1`
	const nextPage = `
		SELECT id, author_id, title, created_at
		FROM posts
		WHERE (created_at, id) < ($1, $2)
		ORDER BY created_at DESC, id DESC
		LIMIT $3`

	var (
		rows pgx.Rows
		err  error
	)
	if cur == nil {
		rows, err = conn.Query(ctx, firstPage, limit)
	} else {
		rows, err = conn.Query(ctx, nextPage, cur.CreatedAt, cur.ID, limit)
	}
	if err != nil {
		return nil, nil, fmt.Errorf("query posts: %w", err)
	}
	defer rows.Close()

	posts, err := pgx.CollectRows(rows, pgx.RowToStructByName[Post])
	if err != nil {
		return nil, nil, fmt.Errorf("collect posts: %w", err)
	}

	var next *Cursor
	if len(posts) == limit {
		last := posts[len(posts)-1]
		next = &Cursor{CreatedAt: last.CreatedAt, ID: last.ID}
	}
	return posts, next, nil
}

// UpsertUser — атомарный upsert; RETURNING отдаёт итоговое состояние строки.
func UpsertUser(ctx context.Context, conn *pgx.Conn, email, name string) (int64, time.Time, error) {
	var (
		id        int64
		createdAt time.Time
	)
	err := conn.QueryRow(ctx, `
		INSERT INTO users (email, name)
		VALUES ($1, $2)
		ON CONFLICT (email) DO UPDATE SET name = EXCLUDED.name
		RETURNING id, created_at`,
		email, name,
	).Scan(&id, &createdAt)
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return 0, time.Time{}, fmt.Errorf("upsert returned no row")
		}
		return 0, time.Time{}, fmt.Errorf("upsert user: %w", err)
	}
	return id, createdAt, nil
}
```

Замечания по типам:

- `timestamptz` ↔ `time.Time` — штатное соответствие в `pgtype` (наряду с `date` и `timestamp`) [18];
- для nullable-колонок берите `pgtype.*` (`pgtype.Timestamptz`, `pgtype.Text`, `pgtype.Int8`): у них есть поле `Valid` [18];
- `pgx.CollectRows` + `pgx.RowToStructByName` собирают строки в структуру по `db`-тегам [17];
- в реальном приложении вместо `*pgx.Conn` используется пул: `pgxpool.New` принимает те же connection string [17].

## Подводные камни

1. **`NOT IN` + `NULL`.** Если подзапрос вернул хотя бы один `NULL`, `NOT IN` вернёт `NULL` (не `true`), и вы получите пустой результат [7]. Лечение: `NOT EXISTS` или `NOT IN (...) WHERE col IS NOT NULL`.
2. **`ORDER BY` без tiebreaker.** Одинаковые `created_at` дают неопределённый порядок → строки дублируются/теряются на границе страниц. Документация: порядок гарантирован только при явном `ORDER BY` [3], а `LIMIT/OFFSET` без него даёт «unpredictable subset» [4]. Всегда `ORDER BY created_at DESC, id DESC`.
3. **`OFFSET` на глубине.** Пропущенные строки всё равно вычисляются [4]. Проверка: `EXPLAIN (ANALYZE, BUFFERS)` покажет большие `rows removed by filter`/чтение.
4. **`count(*)` vs `count(col)`.** `count(*)` считает строки, `count(col)` игнорирует `NULL` [12]. Классическая ошибка в `LEFT JOIN`: нужен `count(p.id)`.
5. **Неявные приведения типов.** Автоматическое приведение выполняется только для кастов, помеченных как допустимые неявно; остальные требуют явного `::type` [12]. Практика: параметры передавайте тем же типом, что и колонка; `WHERE id = $1` с `$1` типа `text` — источник ошибок и «неиспользуемых» индексов.
6. **Условие в `WHERE` вместо `ON` для `LEFT JOIN`.** Превращает внешнее соединение во внутреннее [2].
7. **CTE как «оптимизационный забор».** Multiply-referenced CTE материализуется и не получает ограничений родителя [11]; при этом `NOT MATERIALIZED` может удвоить вычисление дорогой функции [11].
8. **Два изменения одной строки в одном операторе.** В data-modifying CTE результат непредсказуем [11].
9. **Окно в `WHERE`.** Нельзя — нужно обернуть в подзапрос/CTE [13].
10. **N+1.** Это архитектурная ошибка, а не свойство PostgreSQL: 1 запрос за списком + N запросов за связанными сущностями. Лечение — `JOIN`, `LATERAL`, либо один запрос с `= ANY($1)` для набора id (`IN ($1)` сравнивает с массивом целиком, а не с элементами) [17].
11. **`OFFSET` как «номер страницы» в API.** При вставках между запросами страницы «съезжают»: пользователь видит дубли. Keyset-курсор эту проблему устраняет по построению.

## Практика (4–6 заданий)

1. **NULL-аудит.** В таблице `users` есть `name text` и `email text`. Напишите один запрос, который вернёт: всего пользователей, пользователей с `NULL` именем, пользователей с пустым (`''` после `trim`) именем, и число уникальных доменов email. Используйте `FILTER` и `count(DISTINCT ...)`, без подзапросов.
2. **Keyset-пагинация.** Для `posts` постройте индекс и напишите три запроса: первая страница, следующая по курсору, предыдущая (в обратном направлении). Обоснуйте, почему индекс `(created_at DESC, id DESC)` подходит для всех трёх, и проверьте `EXPLAIN` — должен быть `Index Scan` без `Sort`.
3. **`RETURNING` вместо второго `SELECT`.** Реализуйте операцию «создать пост и вернуть его с `id`, `created_at`, `author_id`» одним SQL-оператором. Затем реализуйте «лайк поста» так, чтобы вернулся новый счётчик и не было потерянных обновлений: `UPDATE posts SET views = views + 1 WHERE id = $1 RETURNING views`.
4. **Отчёт по авторам.** Один запрос: для каждого автора — число постов за 30 дней, число «популярных» (просмотров > 100), самый ранний и самый поздний пост. Ограничьте вывод авторами, у которых ≥ 3 поста (`HAVING`), отсортируйте по числу постов.
5. **Дедупликация.** В `users` появились дубликаты по `lower(email)`. Напишите data-modifying CTE, который удаляет все дубликаты, оставляя самую старую строку (по `created_at`, затем `id`), и возвращает список удалённых `id`.
6. **Оконная аналитика.** Для каждого поста выведите его позицию в ленте автора (`row_number`), разницу просмотров с предыдущим постом автора (`lag`) и накопленную сумму просмотров по автору в хронологическом порядке. Ограничьте окно явным frame.

## Чек-лист самопроверки

- [ ] Я могу объяснить, почему `WHERE` не видит алиасы из `SELECT`, и где вычисляются оконные функции.
- [ ] Я знаю, что `NULL = NULL` не истинно, и проверяю NULL только через `IS NULL`/`COALESCE`/`IS DISTINCT FROM`.
- [ ] Я понимаю, почему `NOT IN` с подзапросом опасен, и умею переписать его в `NOT EXISTS`.
- [ ] Я могу назвать два факта из документации про `OFFSET`: порядок не гарантирован без `ORDER BY`, пропущенные строки всё равно вычисляются.
- [ ] Я пишу keyset-запрос через row comparison и знаю, что для него нужен B-tree-индекс, повторяющий `ORDER BY`.
- [ ] Я добавляю `id` как tiebreaker в каждую сортировку, которая участвует в пагинации.
- [ ] Я использую `RETURNING` для `INSERT/UPDATE/DELETE` и могу объяснить, почему это устраняет гонку, а не только round-trip.
- [ ] Я знаю, что `ON CONFLICT DO UPDATE` атомарен даже под конкуренцией.
- [ ] Я различаю поведение условия в `ON` и в `WHERE` для `LEFT JOIN`.
- [ ] Я умею писать `LEFT JOIN LATERAL ... ON true` для «top-N на группу».
- [ ] Я знаю правила материализации CTE и когда `NOT MATERIALIZED` помогает, а когда вредит.
- [ ] Я понимаю разницу `count(*)` / `count(col)` / `count(DISTINCT col)`.
- [ ] Я умею дедуплицировать строки через `row_number()` в CTE и удалять лишние.
- [ ] Я умею собрать строки в Go-структуру через `pgx.CollectRows` + `RowToStructByName` и обработать `pgx.ErrNoRows`.

## Источники

1. PostgreSQL 19.0 Documentation (титульная страница, версия и дата релиза) — https://www.postgresql.org/docs/current/
2. PostgreSQL 19. 7.2. Table Expressions (FROM, JOIN, WHERE, GROUP BY/HAVING, GROUPING SETS, порядок оконных функций) — https://www.postgresql.org/docs/current/queries-table-expressions.html
3. PostgreSQL 19. 7.5. Sorting Rows (ORDER BY) — https://www.postgresql.org/docs/current/queries-order.html
4. PostgreSQL 19. 7.6. LIMIT and OFFSET — https://www.postgresql.org/docs/current/queries-limit.html
5. PostgreSQL 19. 9.19. Conditional Expressions (CASE, COALESCE, NULLIF) — https://www.postgresql.org/docs/current/functions-conditional.html
6. PostgreSQL 19. 9.25. Subquery Expressions (EXISTS, IN, NOT IN, ANY, ALL) — https://www.postgresql.org/docs/current/functions-subquery.html
7. PostgreSQL 19. 9.26. Row and Array Comparisons (IN/NOT IN с NULL, row constructor comparison) — https://www.postgresql.org/docs/current/functions-comparisons.html
8. PostgreSQL 19. INSERT (RETURNING, ON CONFLICT, DO SELECT, атомарность upsert) — https://www.postgresql.org/docs/current/sql-insert.html
9. PostgreSQL 19. UPDATE (FROM, RETURNING, неопределённость при нескольких совпадениях) — https://www.postgresql.org/docs/current/sql-update.html
10. PostgreSQL 19. DELETE (USING, RETURNING) — https://www.postgresql.org/docs/current/sql-delete.html
11. PostgreSQL 19. 7.8. WITH Queries (CTE, материализация, data-modifying CTE) — https://www.postgresql.org/docs/current/queries-with.html
12. PostgreSQL 19. 4.2. Value Expressions (агрегаты, FILTER, DISTINCT, окна, скалярные подзапросы, касты) — https://www.postgresql.org/docs/current/sql-expressions.html
13. PostgreSQL 19. 3.5. Window Functions (введение, frame, фильтрация через подзапрос) — https://www.postgresql.org/docs/current/tutorial-window.html
14. PostgreSQL 19. 9.23. Window Functions (row_number, rank, dense_rank, lag/lead, peers) — https://www.postgresql.org/docs/current/functions-window.html
15. PostgreSQL 19. 11.4. Indexes and ORDER BY (B-tree, обратное сканирование, ORDER BY + LIMIT) — https://www.postgresql.org/docs/current/indexes-ordering.html
16. PostgreSQL 19. 11.3. Multicolumn Indexes (левые колонки, композитные индексы) — https://www.postgresql.org/docs/current/indexes-multicolumn.html
17. pgx v5.13.0. Package documentation (QueryRow/Scan, CollectRows, RowToStructByName, ErrNoRows, `= ANY($1)`, pgxpool.New) — https://pkg.go.dev/github.com/jackc/pgx/v5
18. pgtype v5.13.0. Package documentation (mapping time.Time ↔ date/timestamp/timestamptz, Timestamptz, Valid) — https://pkg.go.dev/github.com/jackc/pgx/v5/pgtype
19. PostgreSQL 19. 5.5. Constraints (CHECK выполнен при true или NULL) — https://www.postgresql.org/docs/current/ddl-constraints.html
