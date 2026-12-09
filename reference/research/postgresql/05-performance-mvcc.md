# Производительность PostgreSQL: индексы, EXPLAIN, MVCC, VACUUM и пулинг

**Дата:** 09.12.2026
**Блок:** 5 — Производительность и MVCC
**Проекты курса:** 01, 04, 05
**Цель:** научиться осознанно проектировать индексы и читать план запроса, понимать, во что обходится каждая строка `CREATE INDEX` на записи, и объяснять, почему в PostgreSQL «читатели не блокируют писателей», а таблицы всё равно пухнут. Отдельная цель — перестать лечить производительность увеличением пула соединений.

> Версия: PostgreSQL 19 (`/docs/current`, релиз 19.11.2026); примеры совместимы с 16+, отдельно отмечены возможности 17/18+. pgx v5.13.0.

## Что нужно освоить (карта темы)

- **Индексы:** устройство B-tree (страницы, leaf/internal, порядок), составные индексы и leftmost prefix, equality/range/sort, селективность, `INCLUDE` и index-only scan, partial и expression индексы, unique, GIN для JSONB/массивов/FTS, GiST/BRIN/hash — когда что.
- **Цена индексов:** write amplification, bloat, неиспользуемые и дублирующие индексы, индекс на FK-колонке.
- **EXPLAIN:** `EXPLAIN` vs `EXPLAIN ANALYZE`, `BUFFERS`, `FORMAT JSON`, чтение снизу вверх, типы узлов, `rows`/`width`/`cost`, `actual time/rows/loops`, `Rows Removed by Filter`, misestimation.
- **Статистика:** `ANALYZE`, `pg_class.reltuples/relpages`, `default_statistics_target`, extended statistics.
- **Seq Scan:** когда законен, когда нет, диагностика через `enable_seqscan`.
- **Поиск медленных запросов:** `pg_stat_statements`, `auto_explain`, `log_min_duration_statement`.
- **MVCC:** `xmin`/`xmax`/`ctid`, snapshots, dead tuples, HOT, visibility map.
- **VACUUM:** plain vs `VACUUM FULL`, autovacuum-пороги, причины bloat, wraparound, `age(datfrozenxid)`.
- **Обслуживание:** fillfactor, `REINDEX CONCURRENTLY`, pg_repack.
- **Соединения:** process-per-connection, стоимость соединения, режимы PgBouncer, размер пула, `pgxpool`.

## Теория

### 1. B-tree: из чего состоит индекс

B-tree в PostgreSQL — многоуровневое дерево, где **каждый уровень является двусвязным списком страниц**. В начале первого сегментного файла лежит одна метастраница; все остальные страницы — либо leaf, либо internal. Leaf-страницы содержат указатели на строки таблицы, internal — указатели на следующий уровень. Типично **более 99% страниц — leaf** [2].

Индексы ускоряют чтение, но добавляют overhead системе в целом, поэтому применять их нужно осмысленно [1].

Страница — 8 КБ, внутри неё item pointers и сами кортежи [21]. Запись индекса — это ключ + `ctid` (физический адрес версии строки в heap) [2][22]. Отсюда два неизбежных вывода:

- Индексный поиск — это спуск по дереву, а затем чтение heap-страницы (если только не index-only scan).
- Один логический `UPDATE` порождает новую версию строки и, значит, новую запись в каждом индексе таблицы [2].

Когда leaf-страница переполняется, происходит split, и он «каскадно поднимается» вверх; если корню некуда вставить downlink — создаётся новый корень [2]. Именно split'ы — источник фрагментации и часть причины, по которой индексы «разбухают».

### 2. Составной индекс: порядок колонок решает

Правило документировано буквально: multicolumn B-tree можно использовать с условиями по любому подмножеству колонок, но **наиболее эффективен он при ограничениях на ведущие (левые) колонки**. Точная формулировка: равенства по ведущим колонкам плюс любое неравенство по первой колонке, у которой нет равенства, всегда используются для сужения сканируемого участка индекса. Условия по колонкам правее этого места проверяются в индексе (то есть экономят обращения к таблице), но **не обязаны уменьшать объём сканируемого индекса** [3].

Практические следствия:

| Индекс | `WHERE a=$1` | `WHERE a=$1 AND b=$2` | `WHERE b=$2` |
|---|---|---|---|
| `(a, b)` | используется | используется максимально | не используется (кроме skip scan) |
| `(b, a)` | не используется | используется максимально | используется |

В PostgreSQL 18+ появился **skip scan**: планировщик может применить ограничение по правой колонке, генерируя внутреннее равенство по левой и пропуская «пустые» участки индекса; это работает, только когда различных значений в левой колонке мало и планировщик ожидает, что пропуск окупится [3]. Полагаться на это как на замену правильному порядку колонок нельзя.

Лимит: до **32 колонок, включая `INCLUDE`** [3].

Правило проектирования: первой ставьте колонку, по которой всегда есть равенство; последней — ту, по которой диапазон или сортировка.

### 3. Equality, range и сортировка

B-tree-опкласс обязан предоставлять `<`, `<=`, `=`, `>=`, `>` [2]. Поэтому B-tree — единственный тип индекса, который умеет отдавать строки **в отсортированном порядке**: остальные типы возвращают строки в неопределённом порядке [37]. Планировщик выбирает между «просканировать индекс в нужном порядке» и «просканировать таблицу и отсортировать»; для запроса, читающего большую долю таблицы, явная сортировка часто быстрее, потому что чтение последовательное. Индексы полезнее, когда нужно достать **мало строк**; особый случай — `ORDER BY ... LIMIT n`, где индекс позволяет не обрабатывать все данные [37].

Отсюда типичная ошибка: индекс `(created_at)` при `WHERE tenant_id=$1 ORDER BY created_at DESC LIMIT 20` не спасает — нужен `(tenant_id, created_at DESC)`, иначе планировщик отсортирует весь тенант.

### 4. Селективность

Если значение встречается в «более чем нескольких процентах» строк, индекс для поиска по нему, как правило, не используется — поэтому такие значения обычно не имеет смысла индексировать [5]. Планировщик минимизирует **стоимость**, а не «использует индекс» [13].

Практические ориентиры (эмпирика, не цитата): до ~1–5% строк — индекс почти всегда; 10–20% — зависит от корреляции и `correlation` в статистике; больше — Seq Scan дешевле.

### 5. Covering index, INCLUDE и index-only scan

`CREATE INDEX ... INCLUDE (col)` добавляет колонки, которые хранятся только в leaf-страницах и не участвуют в поиске и сортировке [12]. Это позволяет покрыть запрос, не трогая heap.

Index-only scan работает так: найдя кандидата в индексе, executor проверяет бит visibility map для соответствующей heap-страницы; если бит выставлен, строка считается видимой и heap не читается; если нет — heap-страница всё равно посещается, и выигрыша нет [6].

Visibility map хранит **два бита на heap-страницу**: «all-visible» (страница не содержит кортежей, требующих vacuum; используется index-only scan) и «all-frozen» [24]. Бит выставляется vacuum'ом, а не `INSERT`. Отсюда правило: **после массовой загрузки index-only scan не заработает, пока не пройдёт VACUUM** [6][24]. Проверять: `EXPLAIN (ANALYZE, BUFFERS)` и строка `Heap Fetches:` у `Index Only Scan` — если она сравнима с числом строк, VM не в порядке.

### 6. Partial и expression индексы

Partial index содержит записи только для строк, удовлетворяющих предикату [5]. Основной мотив, названный в документации, — не индексировать частые значения: индекс становится меньше, поиск по нему быстрее, а UPDATE'ы дешевле, потому что индекс обновляется не всегда [5].

```sql
CREATE INDEX orders_active_created_idx
    ON orders (tenant_id, created_at DESC)
    WHERE deleted_at IS NULL;
```

Важно: планировщик применит такой индекс, только если предикат запроса **логически влечёт** предикат индекса. Запрос без `WHERE deleted_at IS NULL` его не увидит.

Expression index индексирует результат выражения; классический пример — регистронезависимый поиск через `lower(col1)`, и запрос сможет использовать индекс, только если выражение в запросе совпадает с выражением в индексе [4]. Цена: выражения пересчитываются на каждой вставке и на каждом non-HOT обновлении; на поиске они не пересчитываются, потому что уже лежат в индексе [4]. `UNIQUE` на выражении позволяет навязать ограничение, которое не выражается обычным unique constraint (например, уникальность без учёта регистра) [4].

### 7. Unique-индексы

Unique constraint реализуется уникальным B-tree индексом, который создаётся автоматически [38]. По умолчанию `NULL`-ы считаются различными; `NULLS NOT DISTINCT` меняет это поведение [12]. Уникальный индекс — это не «оптимизация», а гарантия целостности; он же даёт быстрый точечный поиск.

### 8. GIN: JSONB, массивы, full-text

GIN хранит пары `(key, posting list)`, где posting list — набор row ID, в которых встречается ключ; каждый ключ хранится один раз, поэтому для часто повторяющихся ключей индекс компактен [7].

Встроенные опклассы [7]:

| Опкласс | Индексируемые операторы |
|---|---|
| `array_ops` | `&&`, `@>`, `<@`, `=` |
| `jsonb_ops` (по умолчанию для `jsonb`) | `@>`, `@?`, `@@`, `?`, `?\|`, `?&` |
| `jsonb_path_ops` | `@>`, `@?`, `@@` — меньше операторов, но быстрее [7] |
| `tsvector_ops` | `@@` |

Семантика `@>` — containment: один `jsonb`-документ содержится в другом; порядок элементов массива не важен, дубликаты не важны [8]. Поэтому «поиск по полю» пишется как `doc @> '{"status":"paid"}'`, а не через `->>`.

```sql
CREATE INDEX events_payload_gin ON events USING gin (payload jsonb_path_ops);
SELECT id FROM events WHERE payload @> '{"type":"order.created"}';
```

Ограничение `jsonb_path_ops` — он не поддерживает `?`/`?|`/`?&` (проверку существования ключа) [7]; если нужны эти операторы, берите `jsonb_ops`.

GIN дороже на запись, чем B-tree: обновление posting list — это работа по нескольким ключам, а не одна запись. Документация отдельно предупреждает про механизм pending list: он ускоряет обновления, но при слишком большом списке происходит немедленная очистка, и такая запись становится кратно медленнее; поведение регулируется параметром `fastupdate` [7].

### 9. GiST, BRIN, hash — когда что

- **GiST** — «шаблон» сбалансированного дерева для произвольных схем индексирования (R-tree и др.); применяется к геометрии, диапазонам, триграммам [9]. Берите, когда нужен поиск по «пересечению/близости», а не по равенству.
- **BRIN** — для очень больших таблиц, где колонка **коррелирует с физическим расположением** (например, время поступления заказов, ZIP-коды). Хранит summary по блокам страниц; сканы «lossy»: executor перепроверяет кортежи. Индекс крошечный, но помогает только при корреляции и при диапазонных запросах; размер диапазона задаётся `pages_per_range` [10].
- **hash** — хранит только 4-байтовый хеш, а не значение; сканы lossy, поддерживается только равенство; может быть заметно меньше B-tree на длинных значениях (UUID, URL) и быстрее на очень больших таблицах за счёт прямого доступа к bucket-страницам [11]. Для диапазонов и сортировки бесполезен.

### 10. Цена индексов

Индекс — это не бесплатная оптимизация чтения, а **налог на запись**:

- Любой `INSERT` добавляет запись в каждый индекс.
- `UPDATE`, меняющий индексируемую колонку, **исключает HOT-оптимизацию** и требует новой записи в каждом индексе таблицы — включая те, которые «логически не менялись» [2][23].
- Много индексов → больше страниц → хуже кеш → больше I/O.

Проверка неиспользуемых индексов:

```sql
SELECT relname AS table, indexrelname AS index, idx_scan, pg_size_pretty(pg_relation_size(indexrelid)) AS size
FROM pg_stat_user_indexes
WHERE idx_scan = 0
ORDER BY pg_relation_size(indexrelid) DESC;
```

`idx_scan` — число инициированных индексных сканов [28]. Осторожно: счётчики накопительные, поэтому «ноль» может означать и «индекс не нужен», и «нагрузки ещё не было»; кроме того, «ноль сканов» у индекса, поддерживающего `UNIQUE`-ограничение, не означает, что его можно удалить.

**Дублирующие индексы.** `(a)` и `(a, b)` — второй покрывает запросы первого (leftmost prefix) [3], поэтому `(a)` обычно лишний. `UNIQUE (email)` и `INDEX (email)` — тоже дубль.

**Индекс на FK-колонке.** В PostgreSQL внешний ключ не создаёт индекс на ссылающейся стороне автоматически (индекс создаётся только для `UNIQUE`/`PRIMARY KEY` [38]). При `DELETE`/`UPDATE` родительской строки проверка FK ищет дочерние строки — без индекса это Seq Scan дочерней таблицы. Это правило проектирования с очевидным обоснованием, а не цитата из документации.

### 11. EXPLAIN: как читать план

План — дерево узлов; нижний уровень — scan-узлы, выше — join/sort/aggregate [13]. Читать надо **снизу вверх**: сначала то, что реально читает данные, потом то, что с ними делает.

Формат строки: `(cost=startup..total rows=N width=W)` — оценка стоимости до выдачи первой строки, оценка полной стоимости, оценка числа строк и средней ширины строки в байтах [13]. Планировщик минимизирует именно `total cost` верхнего узла [13].

`EXPLAIN` **не выполняет** запрос; `EXPLAIN ANALYZE` выполняет и добавляет `actual time`, `actual rows`, `loops` [13]. `loops` — сколько раз узел исполнялся; `actual rows` и `actual time` — **средние на один цикл**, поэтому при `loops > 1` их нужно умножать, чтобы получить суммарный объём работы.

`BUFFERS` показывает, сколько блоков узел (и все его потомки) взял из кеша (`hit`), прочитал с диска (`read`), испачкал (`dirtied`) и записал (`written`); `ANALYZE` включает `BUFFERS` неявно, отключается через `BUFFERS OFF` [13]. Это главный инструмент, чтобы отличить «долго считает» от «долго читает».

`FORMAT JSON` (а также XML/YAML) — машинно-читаемый вывод для инструментов [13].

Типы узлов, которые нужно узнавать без подсказки:

| Узел | Что значит |
|---|---|
| `Seq Scan` | последовательное чтение всей таблицы |
| `Index Scan` | спуск по индексу + чтение heap по `ctid` |
| `Index Only Scan` | всё нужное в индексе; heap читается только если VM-бит не выставлен [6] |
| `Bitmap Index Scan` + `Bitmap Heap Scan` | сначала собрать bitmap из индекса, потом читать heap в физическом порядке |
| `Nested Loop` | для каждой строки внешней стороны искать во внутренней |
| `Hash Join` | hash-таблица по одной стороне, зонд по другой |
| `Merge Join` | обе стороны отсортированы, слияние |
| `Sort` | сортировка (в тексте плана есть `Sort Method` и память) |
| `Aggregate` / `GroupAggregate` | агрегация |
| `Gather` | сбор результатов параллельных воркеров [39] |

`Rows Removed by Filter: N` — сколько строк узел прочитал и отбросил после проверки условия. Это индикатор двух проблем: либо индекс не покрывает условие, либо оценка количества строк сильно занижена [13].

### 12. Оценки, статистика и ANALYZE

`reltuples` и `relpages` в `pg_class` намеренно не обновляются «на лету» и обычно приблизительны; их обновляют `VACUUM`, `ANALYZE` и часть DDL вроде `CREATE INDEX` [15]. Планировщик масштабирует эти значения под текущий размер файла [15].

`ANALYZE` собирает гистограммы и списки частых значений по выборке; размер выборки регулируется `default_statistics_target` (по умолчанию 100 записей) [15]. Чем больше цель, тем точнее оценки и тем дороже `ANALYZE` [15]. Запускать его нужно после массовой загрузки или большой миграции данных, иначе планировщик будет работать по устаревшим `reltuples`/`relpages` [16].

Главная причина «странных» планов — **корреляция колонок**. Планировщик по умолчанию считает условия независимыми; обычная статистика не видит связь между колонками. Для этого есть extended statistics: `CREATE STATISTICS` создаёт объект, а данные собирает `ANALYZE` [15]:

```sql
CREATE STATISTICS orders_tenant_status (dependencies, ndistinct)
    ON tenant_id, status FROM orders;
ANALYZE orders;
```

Признак misestimation: `rows=1` в оценке и `actual rows=250000` в ANALYZE, либо `Rows Removed by Filter` в сотнях тысяч.

### 13. Seq Scan на большой таблице

Законные случаи:

- Нет `WHERE` — читать всё дешевле, чем индекс + heap [13].
- Нужна большая доля строк; индексы полезны, когда строк мало [37].
- Индекс не подходит по типу/выражению (например, `LIKE '%x%'` или функция над колонкой без expression index).
- Таблица маленькая: несколько страниц читаются за один I/O, индекс только добавит работы.

Незаконный случай: точечный/диапазонный запрос по селективной колонке, для которого индекс есть, но не используется — обычно это misestimate, несовпадение типов или опкласса (например, `citext`-колонка сравнивается как `text`), функция над колонкой или устаревшая статистика.

Диагностика (только в сессии, только для проверки гипотезы):

```sql
BEGIN;
SET LOCAL enable_seqscan = off;
EXPLAIN (ANALYZE, BUFFERS) SELECT ...;
ROLLBACK;
```

`enable_seqscan = off` **не запрещает** Seq Scan полностью — документация прямо говорит, что подавить их невозможно, можно лишь «отвратить» планировщик при наличии альтернативы [14]. Плюс стоимость плана искажается, поэтому решение принимайте по `actual time` и `BUFFERS`, а не по факту «индекс появился».

### 14. Как находить медленные запросы

**`pg_stat_statements`** — модуль, который надо добавить в `shared_preload_libraries` (нужен рестарт) и включить через `CREATE EXTENSION` в каждой базе; он агрегирует статистику по нормализованным запросам [17].

```sql
SELECT queryid, calls,
       round(total_exec_time::numeric, 1) AS total_ms,
       round(mean_exec_time::numeric, 2)  AS mean_ms,
       rows,
       shared_blks_hit, shared_blks_read
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
```

`calls` — число выполнений, `total_exec_time`/`mean_exec_time` — суммарное/среднее время выполнения в миллисекундах, `rows` — суммарно затронуто/прочитано строк, `shared_blks_hit`/`shared_blks_read` — попадания и чтения из буферного кеша [17].

**`auto_explain`** — логирует планы медленных операторов; загружается через `LOAD 'auto_explain'` (под суперюзером) либо через `session_preload_libraries`/`shared_preload_libraries`. Порог задаёт `auto_explain.log_min_duration` (по умолчанию `-1` — выключено), `log_analyze` включает полноценный `EXPLAIN ANALYZE` [18]. Важное предупреждение из документации: при `log_analyze` per-node тайминг снимается для **всех** запросов, а не только для медленных, что может крайне негативно сказаться на производительности; частично лечится выключением `log_timing` [18].

**`log_min_duration_statement`** — серверный порог логирования длительности завершённых операторов (`-1` по умолчанию = выключено; `0` = логировать все) [19]. Дешевле, чем `auto_explain`, но без плана.

Рабочий порядок: `pg_stat_statements` → выбрать top по `total_exec_time` → снять `EXPLAIN (ANALYZE, BUFFERS)` на репрезентативных параметрах → при необходимости включить `auto_explain` на короткое время.

### 15. MVCC: почему читатели не блокируют писателей

Модель MVCC в PostgreSQL даёт главную гарантию: блокировки, взятые для чтения, не конфликтуют с блокировками для записи, поэтому **чтение никогда не блокирует запись, а запись — чтение**, и это сохраняется даже на уровне Serializable Snapshot Isolation [20].

Механика — в заголовке кортежа: `t_xmin` (XID вставившей транзакции), `t_xmax` (XID удалившей), `t_ctid` (текущий TID этой или более новой версии) [21]. Пользователю они видны как системные колонки `xmin`, `xmax`, `ctid`; `ctid` — физическое расположение версии строки в таблице [22].

Следствия, которые надо помнить в коде:

- `UPDATE` не меняет строку на месте: он пишет новую версию, старую помечает удалённой. Поэтому `UPDATE` — это фактически `INSERT`+`DELETE` с точки зрения объёма.
- Старые версии становятся «dead tuples» и занимают место, пока их не уберёт vacuum.
- `ctid` **нестабилен**: после `UPDATE` он меняется. Использовать его как идентификатор нельзя.

**HOT-обновления** — оптимизация, которая включается при двух условиях: обновление не меняет колонки, на которые есть индексы (BRIN-индексы — исключение), и на странице есть свободное место для новой версии. Тогда новые индексные записи не создаются, а старые версии могут удаляться при обычных `SELECT`, не дожидаясь vacuum [23].

Чтобы HOT срабатывал чаще, на таблицу ставят `fillfactor < 100`: `INSERT` пакует страницы только до указанного процента, остальное резервируется под обновления на той же странице; для таблиц, которые никогда не обновляются, лучше полная упаковка [30].

### 16. VACUUM: зачем, когда и почему не успевает

VACUUM нужен по четырём причинам: вернуть/переиспользовать место от обновлённых и удалённых строк,
обновить visibility map (ускоряет index-only scan), защитить от wraparound и — в форме
`VACUUM ANALYZE` или через autovacuum analyze — обновить статистику планировщика [25].

Две формы [25][26]:

- **`VACUUM`** (обычный) — работает параллельно с продакшеном; `SELECT`/`INSERT`/`UPDATE`/`DELETE` продолжают работать, нельзя только менять определение таблицы.
- **`VACUUM FULL`** — переписывает таблицу, требует **`ACCESS EXCLUSIVE`** lock, то есть полностью блокирует таблицу; применяется как исключение, а не как регулярная процедура.

Autovacuum запускает vacuum, когда число обновлённых/удалённых кортежей превышает порог:

```
vacuum threshold = autovacuum_vacuum_threshold + autovacuum_vacuum_scale_factor * reltuples
```

По умолчанию `autovacuum_vacuum_threshold = 50`, `autovacuum_vacuum_scale_factor = 0.2` (20% таблицы) [27][25]. Для таблицы на 100 млн строк это 20 млн мёртвых строк до запуска — часто неприемлемо, поэтому для больших таблиц `scale_factor` понижают на уровне таблицы:

```sql
ALTER TABLE events SET (autovacuum_vacuum_scale_factor = 0.02,
                        autovacuum_vacuum_threshold = 5000);
```

**Почему vacuum не может убрать мёртвые строки.** Он не имеет права удалить версию, которую ещё может увидеть хоть один старый снапшот. Документация при разборе wraparound прямо перечисляет, что искать: старые prepared transactions в `pg_prepared_xacts` (`age(transactionid)`), долгие открытые транзакции в `pg_stat_activity` (`age(backend_xid)`/`age(backend_xmin)`) и старые replication slots в `pg_replication_slots` (`age(xmin)`/`age(catalog_xmin)`) [25]. Все три нужно ликвидировать — commit/rollback, terminate backend, drop slot [25].

В терминах приложения это означает: `idle in transaction` — не «почти ничего», а блокировка очистки. Состояние `idle in transaction` определено как «бэкенд находится в транзакции, но не выполняет запрос» [28]. Причина появления — `BEGIN` без `COMMIT`/`ROLLBACK`, `database/sql`-транзакция, забытая в ветке с ошибкой, или приложение, которое «подержало транзакцию, пока ходило в HTTP».

**Wraparound.** XID — 32-битный счётчик; чтобы старые данные не «потерялись» при переполнении, нужно замораживать (freeze) старые версии. Возраст отслеживается через `relfrozenxid` таблиц и `datfrozenxid` базы [25]:

```sql
SELECT datname, age(datfrozenxid) AS xid_age
FROM pg_database
ORDER BY xid_age DESC;
```

`age` — число транзакций от cutoff XID до текущего [25]. При приближении к пределу сервер перестаёт выдавать новые XID: «database is not accepting commands that assign new transaction IDs to avoid wraparound data loss» — при этом уже начатые транзакции могут продолжаться, но новые только read-only [25]. Это не гипотетический сценарий: именно поэтому мониторинг `age(datfrozenxid)` обязателен.

### 17. Bloat, REINDEX CONCURRENTLY, pg_repack

Причины раздувания таблиц: массовые `UPDATE`/`DELETE`, autovacuum с слишком высоким `scale_factor`, долгие транзакции и слоты (см. выше), `idle in transaction`.

Раздувание индексов лечится `REINDEX`; `REINDEX CONCURRENTLY` перестраивает индекс, не блокируя запись [29]. Он создаёт временную копию индекса (`_ccnew`), поэтому требует дополнительного места и I/O, а для партиционированных таблиц и индексов его нельзя выполнять внутри транзакционного блока [29].

`pg_repack` — внешний инструмент, который переписывает таблицу с минимальными блокировками [36]; это не часть core, и его надо ставить отдельно.

### 18. Соединения и пулинг

PostgreSQL **запускает отдельный процесс на каждое соединение**: сервер `postgres` форкает новый процесс, и дальше клиент общается именно с ним [35]. `max_connections` ограничивает число одновременных соединений, и от него напрямую зависят выделяемые ресурсы, включая shared memory; значение задаётся только при старте сервера [33].

Отсюда: соединение — дорогой объект (процесс, память, backend-структуры), и «пусть будет 500 соединений» — не стратегия.

**PgBouncer** держит клиентские соединения и переиспользует серверные. Режимы [31][32]:

| Режим | Когда серверное соединение возвращается в пул | Что ломается |
|---|---|---|
| `session` (по умолчанию) | после отключения клиента | ничего, поддерживаются все возможности PostgreSQL [32] |
| `transaction` | после завершения транзакции | `SET`/`RESET`, `LISTEN`, сессионные advisory locks, `WITH HOLD` курсоры, `PREPARE`/`DEALLOCATE`, `PRESERVE ROWS` temp tables — «Never» [32] |
| `statement` | после запроса | плюс запрещены мультистейтментные транзакции [31] |

Дефолты: `pool_mode = session`, `default_pool_size = 20` (серверных соединений на пару user/database), `max_client_conn = 100` [31].

Важный нюанс 2026 года: `max_prepared_statements` (по умолчанию **200**) позволяет PgBouncer отслеживать протокольные prepared statements в transaction/statement режимах; при `0` поддержка отключается [31]. В таблице совместимости «Protocol-level prepared plans» для transaction pooling помечено «Yes» со сноской: нужно выставить `max_prepared_statements` в ненулевое значение [32]. SQL-уровневые `PREPARE`/`DEALLOCATE` при этом всё равно не поддерживаются [31][32].

**Почему пул должен быть маленьким.** Каждое серверное соединение — процесс и память [35][33]; при большом пуле растёт конкуренция за CPU и буферный кеш, а время ожидания в очереди всё равно остаётся. Практическое правило «пул = число ядер × 2–4» — эмпирика, **не проверено** по первоисточникам; безопасная часть утверждения — что суммарное число соединений должно быть меньше `max_connections` с запасом.

### 19. pgxpool: параметры и арифметика

`pgxpool.Config` (создаётся через `ParseConfig`, менять поля напрямую) [34]:

| Поле | Смысл | Дефолт |
|---|---|---|
| `MaxConns` | максимальный размер пула | max(4, `runtime.NumCPU()`) |
| `MinConns` | минимальный размер | 0 |
| `MaxConnLifetime` | время жизни соединения с момента создания | 1 час |
| `MaxConnLifetimeJitter` | случайный разброс к `MaxConnLifetime`, чтобы соединения не пересоздавались одновременно | 0 |
| `MaxConnIdleTime` | через сколько простоя health check закроет соединение | 30 минут |
| `HealthCheckPeriod` | период проверки здоровья idle-соединений | 1 минута |

`MinConns` не гарантирует, что пул никогда не просядет ниже: после закрытия соединения пул может оказаться ниже минимума, пока health check не создаст новые [34].

Арифметика, которую нужно уметь считать на собеседовании:

```
server_connections ≈ instances × MaxConns + migrations + admin/monitoring
server_connections < max_connections - superuser_reserved_connections
```

Если 8 подов приложения с `MaxConns=25` идут напрямую в Postgres — это 200 соединений, что уже сравнимо с дефолтным `max_connections=100` [33]. С PgBouncer в transaction-режиме `MaxConns` у приложения может быть маленьким (5–10), а серверных соединений будет `default_pool_size × число пар` [31]. Независимо от пула, серверный `statement_timeout` остаётся последней страховкой от запросов без дедлайна [40].

## Примеры SQL

```sql
-- 1. Индекс под конкретный запрос: равенство → диапазон → сортировка.
CREATE INDEX CONCURRENTLY orders_tenant_created_idx
    ON orders (tenant_id, created_at DESC)
    INCLUDE (total)
    WHERE deleted_at IS NULL;

-- 2. Expression + partial: регистронезависимый поиск только по живым пользователям.
CREATE UNIQUE INDEX users_email_lower_uniq
    ON users (lower(email))
    WHERE deleted_at IS NULL;

-- 3. GIN для JSONB.
CREATE INDEX events_payload_gin ON events USING gin (payload jsonb_path_ops);

-- 4. GIN для массива тегов.
CREATE INDEX posts_tags_gin ON posts USING gin (tags);

-- 5. BRIN для время-коррелированной колонки в огромной таблице.
CREATE INDEX metrics_ts_brin ON metrics USING brin (ts) WITH (pages_per_range = 64);
```

```sql
-- 6. Обслуживание: обычный VACUUM с обновлением статистики.
VACUUM (ANALYZE, VERBOSE) orders;

-- Порог autovacuum для большой таблицы и перестройка индекса без блокировки записи.
ALTER TABLE events SET (autovacuum_vacuum_scale_factor = 0.02);
REINDEX INDEX CONCURRENTLY events_payload_gin;
```

```sql
-- План: читаем снизу вверх, смотрим actual rows vs rows и Buffers.
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, total, created_at
FROM orders
WHERE tenant_id = 42 AND deleted_at IS NULL
ORDER BY created_at DESC
LIMIT 20;
```

Типичный «плохой» вывод (числа иллюстративные) — здесь индекс построен на `(tenant_id, created_at)` **без** предиката `deleted_at IS NULL`:

```
Limit  (cost=0.43..812.10 rows=20 width=32) (actual time=0.050..95.221 rows=20 loops=1)
  ->  Index Scan using orders_tenant_idx on orders
        (cost=0.43..40521.00 rows=1000 width=32) (actual time=0.047..95.210 rows=20 loops=1)
        Filter: (deleted_at IS NULL)
        Rows Removed by Filter: 48000
        Buffers: shared hit=120 read=3980
```

Что видно: `Rows Removed by Filter: 48000` при итоговых `rows=20` означает, что предикат отсекает почти всё — большинство строк мягко удалено, но индекс всё равно тащит их из heap. Оценка `rows=1000` против фактических 20 говорит, что планировщик плохо представляет селективность `deleted_at IS NULL`. Лечение — partial index `WHERE deleted_at IS NULL` (см. §6) и/или `ANALYZE`. `Buffers: read=3980` — чтение с диска, а не из кеша.

```sql
-- Кто держит старый снапшот и мешает vacuum.
SELECT pid, state, xact_start, now() - xact_start AS tx_age, left(query, 60)
FROM pg_stat_activity
WHERE state <> 'idle'
ORDER BY xact_start
LIMIT 10;

-- Возраст заморозки.
SELECT datname, age(datfrozenxid) FROM pg_database ORDER BY 2 DESC;

-- Размеры таблиц и индексов.
SELECT relname,
       pg_size_pretty(pg_total_relation_size(oid)) AS total,
       pg_size_pretty(pg_indexes_size(oid))        AS indexes
FROM pg_class WHERE relkind = 'r'
ORDER BY pg_total_relation_size(oid) DESC LIMIT 10;
```

## Пример на Go (pgx/v5)

```go
package postgres

import (
	"context"
	"fmt"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
)

type Config struct {
	DSN             string
	MaxConns        int32
	MinConns        int32
	MaxConnLifetime time.Duration
	MaxConnIdleTime time.Duration
}

// NewPool собирает пул и проверяет, что база действительно отвечает.
func NewPool(ctx context.Context, cfg Config, appInstances int32) (*pgxpool.Pool, error) {
	pc, err := pgxpool.ParseConfig(cfg.DSN)
	if err != nil {
		return nil, fmt.Errorf("parse dsn: %w", err)
	}

	pc.MaxConns = cfg.MaxConns
	pc.MinConns = cfg.MinConns
	pc.MaxConnLifetime = cfg.MaxConnLifetime
	// Разброс, чтобы все соединения не пересоздавались в одну секунду.
	pc.MaxConnLifetimeJitter = cfg.MaxConnLifetime / 10
	pc.MaxConnIdleTime = cfg.MaxConnIdleTime
	pc.HealthCheckPeriod = time.Minute

	// Арифметика: instances * MaxConns должно быть заведомо меньше max_connections.
	if total := appInstances * pc.MaxConns; total > 80 {
		return nil, fmt.Errorf("pool budget too high: %d connections", total)
	}

	pool, err := pgxpool.NewWithConfig(ctx, pc)
	if err != nil {
		return nil, fmt.Errorf("create pool: %w", err)
	}

	// Без Ping приложение узнает о недоступной базе только на первом запросе.
	pingCtx, cancel := context.WithTimeout(ctx, 3*time.Second)
	defer cancel()
	if err := pool.Ping(pingCtx); err != nil {
		pool.Close()
		return nil, fmt.Errorf("ping: %w", err)
	}
	return pool, nil
}

// ListOrders — обратите внимание: контекст приходит снаружи и оборачивается дедлайном.
func ListOrders(ctx context.Context, pool *pgxpool.Pool, tenantID int64, limit int32) ([]Order, error) {
	ctx, cancel := context.WithTimeout(ctx, 2*time.Second)
	defer cancel()

	const q = `
		SELECT id, total, created_at
		FROM orders
		WHERE tenant_id = $1 AND deleted_at IS NULL
		ORDER BY created_at DESC
		LIMIT $2`

	rows, err := pool.Query(ctx, q, tenantID, limit)
	if err != nil {
		return nil, fmt.Errorf("query orders: %w", err)
	}
	defer rows.Close()

	orders, err := pgx.CollectRows(rows, pgx.RowToStructByPos[Order])
	if err != nil {
		return nil, fmt.Errorf("collect orders: %w", err)
	}
	if err := rows.Err(); err != nil {
		return nil, fmt.Errorf("rows: %w", err)
	}
	return orders, nil
}

type Order struct {
	ID        int64
	Total     int64
	CreatedAt time.Time
}

// PoolStats стоит отдавать в метрики: ожидание в Acquire — ранний признак деградации.
func PoolStats(pool *pgxpool.Pool) (acquired, idle, max int32) {
	s := pool.Stat()
	return s.AcquiredConns(), s.IdleConns(), s.MaxConns()
}

var ErrNoRows = pgx.ErrNoRows
```

`AcquiredConns()`, `IdleConns()`, `MaxConns()`, `AcquireCount()`, `EmptyAcquireCount()` — методы снимка статистики пула [34]. `EmptyAcquireWaitTime()` появился в v5.7.3 и показывает суммарное время ожидания из-за пустого пула [34].

## Подводные камни

1. **OFFSET-пагинация.** `OFFSET 100000 LIMIT 20` заставляет сервер прочитать и выбросить 100000 строк. Ключевая (keyset) пагинация по `(created_at, id)` использует индекс и стоит одинаково на любой странице.
2. **Нет индекса на FK-колонке.** `DELETE` родителя превращается в Seq Scan дочерней таблицы; в проде это выглядит как «удаление одной записи заняло 4 секунды».
3. **Функция над индексируемой колонкой.** `WHERE lower(email) = $1` не использует индекс на `email`; нужен expression index ровно с тем же выражением [4].
4. **`LIKE '%x%'`** не может использовать обычный B-tree: нужен trigram-индекс GIN или GiST из расширения `pg_trgm` [42].
5. **`SELECT *`** ломает index-only scan и тянет TOAST-колонки; кроме того, при `ALTER TABLE` меняется число колонок, что ломает кешированные планы [41].
6. **Over-indexing.** Каждый лишний индекс замедляет запись и увеличивает bloat; `UPDATE`, затронувший индексируемую колонку, теряет HOT [23].
7. **Долгие транзакции из Go.** Транзакция, открытая на время HTTP-вызова, держит снапшот и блокирует vacuum [25]; плюс она держит соединение из пула.
8. **Утечка соединений.** `pool.Acquire` без `Release`, `rows` без `Close`, `tx` без `Rollback` — пул исчерпывается, и приложение виснет на `Acquire` без ошибки.
9. **`VACUUM FULL` «для порядка».** Блокирует таблицу `ACCESS EXCLUSIVE` [25]; в проде это недоступность.
10. **Вера в `enable_seqscan=off`.** Он не запрещает Seq Scan, а искажает стоимость [14]; решение по нему принимать нельзя.

## Практика (4–6 заданий)

1. **Разобрать план.** Возьмите таблицу на 1–5 млн строк (сгенерируйте `generate_series`). Постройте запрос с `WHERE a=$1 AND b BETWEEN ... ORDER BY c LIMIT 20`. Снимите `EXPLAIN (ANALYZE, BUFFERS)` до индекса, после `(a)`, после `(a,b)`, после `(a,b,c)`. Объясните разницу в `Buffers` и `actual rows`.
2. **Index-only scan.** Создайте `(tenant_id) INCLUDE (total)`, выполните запрос, посмотрите `Heap Fetches`. Затем сделайте `VACUUM` таблицы и сравните. Объясните роль visibility map [6][24].
3. **Partial index.** Для таблицы с `deleted_at` сравните размер и план полного индекса и partial `WHERE deleted_at IS NULL`. Проверьте, что запрос без предиката partial-индекс не использует.
4. **Найти misestimation.** Создайте две коррелированные колонки (`city`, `region`), соберите статистику, найдите запрос с оценкой, отличающейся от факта в 100 раз. Добавьте `CREATE STATISTICS ... (dependencies)` и повторите `ANALYZE` [15].
5. **Bloat и vacuum.** В цикле сделайте 100k `UPDATE` одной и той же строки в открытой транзакции, параллельно проверьте `pg_stat_activity` и рост размера таблицы. Закройте транзакцию, дождитесь autovacuum, проверьте `pg_stat_user_tables.n_dead_tup`.
6. **Пул.** Настройте `pgxpool` с `MaxConns=5` и запустите 200 параллельных запросов по 200 мс. Снимите `pool.Stat()` и объясните, почему throughput не растёт от увеличения `MaxConns` до 200.

## Чек-лист самопроверки

- [ ] Могу нарисовать B-tree-страницу и объяснить, что такое `ctid` и почему index-only scan зависит от visibility map.
- [ ] Объясняю leftmost prefix и могу перечислить, какие запросы обслужит `(a,b,c)`, а какие нет.
- [ ] Знаю, когда `INCLUDE` помогает, а когда это просто «индекс потолстел».
- [ ] Отличаю partial index от expression index и знаю условие применимости каждого.
- [ ] Могу выбрать между B-tree, GIN, GiST, BRIN и hash без подсказок.
- [ ] Читаю `EXPLAIN (ANALYZE, BUFFERS)` снизу вверх и нахожу misestimation по `actual rows` vs `rows`.
- [ ] Объясняю, почему `rows` в оценке при `loops > 1` нельзя сравнивать с `actual rows` напрямую.
- [ ] Знаю, зачем `ANALYZE` после массовой загрузки и когда нужны extended statistics.
- [ ] Объясняю MVCC через `xmin`/`xmax`/`ctid` и почему читатели не блокируют писателей.
- [ ] Могу назвать три причины, по которым vacuum не удаляет мёртвые строки, и где их искать.
- [ ] Знаю формулу autovacuum-порога и почему 20% на большой таблице — плохо.
- [ ] Понимаю, что такое `age(datfrozenxid)` и чем опасен wraparound.
- [ ] Отличаю `VACUUM` от `VACUUM FULL` по блокировкам.
- [ ] Объясняю, почему process-per-connection делает большие пулы вредными.
- [ ] Знаю ограничения transaction-режима PgBouncer и роль `max_prepared_statements`.
- [ ] Считаю бюджет соединений: instances × MaxConns + служебные < `max_connections`.

## Источники

1. PostgreSQL 19 Documentation — Indexes: Introduction. https://www.postgresql.org/docs/current/indexes-intro.html
2. PostgreSQL 19 Documentation — B-Tree Indexes (Implementation, structure). https://www.postgresql.org/docs/current/btree.html
3. PostgreSQL 19 Documentation — Multicolumn Indexes. https://www.postgresql.org/docs/current/indexes-multicolumn.html
4. PostgreSQL 19 Documentation — Indexes on Expressions. https://www.postgresql.org/docs/current/indexes-expressional.html
5. PostgreSQL 19 Documentation — Partial Indexes. https://www.postgresql.org/docs/current/indexes-partial.html
6. PostgreSQL 19 Documentation — Index-Only Scans and Covering Indexes. https://www.postgresql.org/docs/current/indexes-index-only-scans.html
7. PostgreSQL 19 Documentation — GIN Indexes. https://www.postgresql.org/docs/current/gin.html
8. PostgreSQL 19 Documentation — JSON Types (containment). https://www.postgresql.org/docs/current/datatype-json.html
9. PostgreSQL 19 Documentation — GiST Indexes. https://www.postgresql.org/docs/current/gist.html
10. PostgreSQL 19 Documentation — BRIN Indexes. https://www.postgresql.org/docs/current/brin.html
11. PostgreSQL 19 Documentation — Hash Indexes. https://www.postgresql.org/docs/current/hash-index.html
12. PostgreSQL 19 Documentation — CREATE INDEX. https://www.postgresql.org/docs/current/sql-createindex.html
13. PostgreSQL 19 Documentation — Using EXPLAIN. https://www.postgresql.org/docs/current/using-explain.html
14. PostgreSQL 19 Documentation — Query Planning (enable_seqscan). https://www.postgresql.org/docs/current/runtime-config-query.html
15. PostgreSQL 19 Documentation — Statistics Used by the Planner. https://www.postgresql.org/docs/current/planner-stats.html
16. PostgreSQL 19 Documentation — ANALYZE. https://www.postgresql.org/docs/current/sql-analyze.html
17. PostgreSQL 19 Documentation — pg_stat_statements. https://www.postgresql.org/docs/current/pgstatstatements.html
18. PostgreSQL 19 Documentation — auto_explain. https://www.postgresql.org/docs/current/auto-explain.html
19. PostgreSQL 19 Documentation — Error Reporting and Logging (log_min_duration_statement). https://www.postgresql.org/docs/current/runtime-config-logging.html
20. PostgreSQL 19 Documentation — Concurrency Control: Introduction (MVCC). https://www.postgresql.org/docs/current/mvcc-intro.html
21. PostgreSQL 19 Documentation — Database Page Layout (tuple header). https://www.postgresql.org/docs/current/storage-page-layout.html
22. PostgreSQL 19 Documentation — System Columns. https://www.postgresql.org/docs/current/ddl-system-columns.html
23. PostgreSQL 19 Documentation — Heap-Only Tuples (HOT). https://www.postgresql.org/docs/current/storage-hot.html
24. PostgreSQL 19 Documentation — Visibility Map. https://www.postgresql.org/docs/current/storage-vm.html
25. PostgreSQL 19 Documentation — Routine Vacuuming. https://www.postgresql.org/docs/current/routine-vacuuming.html
26. PostgreSQL 19 Documentation — VACUUM. https://www.postgresql.org/docs/current/sql-vacuum.html
27. PostgreSQL 19 Documentation — Autovacuum Parameters. https://www.postgresql.org/docs/current/runtime-config-autovacuum.html
28. PostgreSQL 19 Documentation — Monitoring Stats (pg_stat_activity, pg_stat_user_indexes). https://www.postgresql.org/docs/current/monitoring-stats.html
29. PostgreSQL 19 Documentation — REINDEX. https://www.postgresql.org/docs/current/sql-reindex.html
30. PostgreSQL 19 Documentation — CREATE TABLE (fillfactor). https://www.postgresql.org/docs/current/sql-createtable.html
31. PgBouncer Documentation — Configuration. https://www.pgbouncer.org/config.html
32. PgBouncer Documentation — Features (SQL feature map for pooling modes). https://www.pgbouncer.org/features.html
33. PostgreSQL 19 Documentation — Connections and Authentication (max_connections). https://www.postgresql.org/docs/current/runtime-config-connection.html
34. pgx v5 — pgxpool package documentation. https://pkg.go.dev/github.com/jackc/pgx/v5/pgxpool
35. PostgreSQL 19 Documentation — Architectural Fundamentals (process per connection). https://www.postgresql.org/docs/current/tutorial-arch.html
36. pg_repack. https://reorg.github.io/pg_repack/
37. PostgreSQL 19 Documentation — Indexes and ORDER BY. https://www.postgresql.org/docs/current/indexes-ordering.html
38. PostgreSQL 19 Documentation — Constraints (unique index creation). https://www.postgresql.org/docs/current/ddl-constraints.html
39. PostgreSQL 19 Documentation — Parallel Plans. https://www.postgresql.org/docs/current/parallel-plans.html
40. PostgreSQL 19 Documentation — Client Connection Defaults (statement_timeout). https://www.postgresql.org/docs/current/runtime-config-client.html
41. pgx v5 — package documentation (QueryExecMode и кеширование планов). https://pkg.go.dev/github.com/jackc/pgx/v5
42. PostgreSQL 19 Documentation — pg_trgm (trigram GIN/GiST). https://www.postgresql.org/docs/current/pgtrgm.html
