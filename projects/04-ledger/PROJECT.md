# Проект 04 — Ledger: финтех-ядро

> Часть курса «Middle Go». Миссия: [MISSION.md](../../MISSION.md).
> Брифинг: [урок 0004](../../lessons/0004-project-ledger.html).
> **Уровень:** middle+ · **Время:** 50–60 ч · **Предпосылки:** проекты 01–02 (SQL, транзакции, Kafka, тесты).

## Содержание

- [1. Цель и контекст рынка](#1-цель-и-контекст-рынка)
- [2. Что вы освоите](#2-что-вы-освоите)
- [3. Теория](#3-теория)
  - [3.1. Деньги — это целые числа](#31-деньги--это-целые-числа)
  - [3.2. Double-entry: инвариант важнее кода](#32-double-entry-инвариант-важнее-кода)
  - [3.3. Транзакции, изоляция, аномалии](#33-транзакции-изоляция-аномалии)
  - [3.4. Блокировки и дедлоки](#34-блокировки-и-дедлоки)
  - [3.5. Идемпотентность денежной операции](#35-идемпотентность-денежной-операции)
  - [3.6. Состояния, компенсации, сверка](#36-состояния-компенсации-сверка)
  - [3.7. Антифрод](#37-антифрод)
  - [3.8. Аналитика и аудит](#38-аналитика-и-аудит)
  - [3.9. Архитектура, trade-offs, ошибки](#39-архитектура-trade-offs-ошибки)
- [4. План реализации](#4-план-реализации)
- [5. Definition of Done](#5-definition-of-done)
- [6. Self-review и вопросы на интервью](#6-self-review-и-вопросы-на-интервью)
- [7. Источники](#7-источники)

## 1. Цель и контекст рынка

Построить **Ledger** — ядро платежей: счета, переводы, двойная запись, идемпотентность, антифрод-правила,
сверка с внешним провайдером и аналитика в ClickHouse.

Зачем это рынку: финтех — один из самых высокооплачиваемых доменов для Go (антифрод, биллинг, платёжные шлюзы
из §4 анализа). PostgreSQL требуется в 43–44% вакансий, но здесь вы учитесь не «использовать Postgres», а
**доказывать инварианты** под конкурентной нагрузкой. Это проект, который на интервью отделяет Middle от
«писателя CRUD».

**Главный win:** вы можете объяснить, почему деньги нельзя хранить в `float`, как работает write skew и почему
`40001` — это не баг, а приглашение повторить транзакцию.

## 2. Что вы освоите

| Тема | Теория | Практика | Доказательство |
|---|---|---|---|
| Деньги | §3.1 | minor units, валюта, округление | `money` пакет |
| Double-entry | §3.2 | проводки, инвариант sum=0 | `entries` |
| Изоляция | §3.3 | RC/RR/Serializable, retry 40001 | `transfer.go` |
| Блокировки | §3.4 | FOR UPDATE, advisory, порядок | `lock.go` |
| Идемпотентность | §3.5 | ключ + хеш + unique | `transfers` |
| Сверка | §3.6 | state machine, reconciliation | `reconcile` |
| Антифрод | §3.7 | velocity, risk score, review | `fraud` |
| Аналитика | §3.8 | ClickHouse, audit | `analytics` |

## 3. Теория

> **Веб-версия этого раздела:** [theory.html](./theory.html) — с навигацией, подсветкой кода
> и кнопкой «скопировать код». Markdown ниже остаётся каноническим исходником.

### 3.1. Деньги — это целые числа

`float64` не представляет 0.1 точно. В финансовой системе это недопустимо: ошибки округления накапливаются,
а аудит не сходится. Храните **минимальные единицы** валюты в `int64`:

- RUB — копейки (1 ₽ = 100),
- USD — центы,
- KZT — тиыны.

```go
type Money struct {
    AmountMinor int64
    Currency    string // ISO 4217: "RUB", "USD"
}

func (m Money) Add(other Money) (Money, error) {
    if m.Currency != other.Currency {
        return Money{}, ErrCurrencyMismatch
    }
    return Money{AmountMinor: m.AmountMinor + other.AmountMinor, Currency: m.Currency}, nil
}
```

Правила:

- Не смешивайте валюты без явного FX-курса и фиксации курса в проводке.
- Округление — только в момент конвертации, с явной политикой (half-up/half-even) и записью в аудит.
- Не используйте `int` для сумм: на 32-битной платформе он переполнится. `int64` обязателен.
- В JSON отдавайте строку или minor units, но не float.

### 3.2. Double-entry: инвариант важнее кода

Каждая операция — это транзакция с двумя и более проводками, сумма которых равна нулю:

```
transfer 100 ₽ from A to B:
  entry A: -10000
  entry B: +10000
  sum = 0
```

Схема:

```sql
create table accounts (
    id            bigserial primary key,
    owner_id      bigint not null,
    kind          text not null default 'user' check (kind in ('user','external')),
    currency      char(3) not null,
    balance_minor bigint not null default 0,
    version       bigint not null default 1,
    status        text not null default 'active'
);

create table transfers (
    id               uuid primary key,
    client_id        bigint not null,
    idempotency_key  text not null,
    request_hash     bytea not null,
    from_account_id  bigint not null references accounts(id),
    to_account_id    bigint not null references accounts(id),
    amount_minor     bigint not null check (amount_minor > 0),
    currency         char(3) not null,
    status           text not null check (status in ('pending','posted','settled','failed')),
    provider_ref     text unique,
    response         jsonb,
    created_at       timestamptz not null default now(),
    unique (client_id, idempotency_key)
);

create table ledger_transactions (
    id          uuid primary key,
    transfer_id uuid not null unique references transfers(id),
    status      text not null check (status in ('pending','posted','failed')),
    created_at  timestamptz not null default now()
);

create table entries (
    id           bigserial primary key,
    tx_id        uuid not null references ledger_transactions(id),
    account_id   bigint not null references accounts(id),
    amount_minor bigint not null check (amount_minor <> 0),
    created_at   timestamptz not null default now()
);

create index entries_tx_idx on entries (tx_id);
create index entries_account_idx on entries (account_id, created_at desc);
```

Инварианты, которые нужно проверять тестами и периодической job'ой:

1. Для каждой транзакции `sum(amount_minor) = 0`.
2. `accounts.balance_minor = sum(entries.amount_minor)` по счёту.
3. Нет отрицательного баланса там, где это запрещено.
4. Проводки неизменяемы: нет `UPDATE entries` и `DELETE entries`.

Исправление — не `UPDATE`, а **компенсирующая транзакция** с противоположными знаками и ссылкой на исходную.

Пополнение и вывод не создают деньги из воздуха: нужен системный счёт `kind='external'`. Пополнение на 100 ₽ —
это две проводки: `external -10000` и `user +10000`. Тогда `sum(entries)=0` и `balance=sum(entries)` держатся
и для внешних операций.

### 3.3. Транзакции, изоляция, аномалии

ACID — не лозунг, а набор гарантий. В PostgreSQL уровни изоляции ведут себя так:

| Уровень | Dirty read | Non-repeatable read | Phantom | Lost update | Write skew |
|---|---|---|---|---|---|
| Read Committed | нет | да | да | да | да |
| Repeatable Read | нет | нет | нет* | нет | **да** |
| Serializable | нет | нет | нет | нет | нет |

\* PostgreSQL RR сильнее стандарта и не допускает фантомы, но всё равно допускает write skew.

**Write skew** — главная ловушка. Пример: правило «хотя бы один врач на дежурстве». Две транзакции читают
«сейчас двое», каждая снимает одного, обе проходят проверку — на дежурстве ноль. Ни одна строка не пересеклась,
поэтому обычные блокировки не помогают. Решения:

- `SERIALIZABLE` + retry на `40001`;
- явная блокировка «якорной» строки (`SELECT ... FOR UPDATE`);
- advisory lock на бизнес-ключ;
- constraint/триггер, который проверяет инвариант в БД.

**Retry.** При `40001` (serialization failure) транзакция не применена; её нужно выполнить целиком заново с
новым снимком. Не retry'те `23505` (unique violation) вслепую: часто это идемпотентный повтор того же
запроса, а не конфликт.
Экспоненциальный backoff + jitter + лимит попыток.

### 3.4. Блокировки и дедлоки

- `SELECT ... FOR UPDATE` — блокирует строку до конца транзакции. Хорошо для «прочитать и изменить».
- `FOR NO KEY UPDATE` — слабее, не блокирует FK-проверки.
- `advisory lock` (`pg_advisory_xact_lock`) — блокировка по числовому ключу, удобна для бизнес-сущностей.
- `SKIP LOCKED` — для очередей, не для денег.
- **Порядок блокировок** должен быть одинаковым во всех транзакциях (например, всегда меньший `account_id`
  первым), иначе дедлок.
- Дедлок обычно означает, что транзакции захватывают блокировки в разном порядке. Это ошибка дизайна,
  а не сбой PostgreSQL. Ловите `40P01`, повторяйте с backoff.

Для перевода:

```go
// Блокируем счета в детерминированном порядке, чтобы не поймать дедлок.
ids := []int64{fromID, toID}
sort.Slice(ids, func(i, j int) bool { return ids[i] < ids[j] })
for _, id := range ids {
    // SELECT ... FOR UPDATE
}
```

### 3.5. Идемпотентность денежной операции

Клиент может повторить запрос из-за таймаута. Без идемпотентности получится два перевода.

Схема `transfers` уже показана в §3.2: она хранит ключ, хеш тела, `response` и `provider_ref`. Алгоритм:

1. Начать транзакцию.
2. `INSERT INTO transfers (...) VALUES (...) ON CONFLICT (client_id, idempotency_key) DO NOTHING RETURNING id`.
3. Если строка не вставилась — прочитать существующую по `(client_id, idempotency_key)`.
   - тот же `request_hash` → вернуть сохранённый `response` (200); если `response` ещё пуст — собрать его
     из `transfer` и его проводок;
   - другой хеш → 409.
4. Если вставка успешна — создать `ledger_transactions`, проводки, обновить балансы и сохранить `response`.
5. Закоммитить.

`ON CONFLICT` не прерывает транзакцию, в отличие от простого `23505`. Ключ уникален **в рамках клиента**:
`unique (client_id, idempotency_key)`. Хеш должен покрывать все семантически значимые поля, иначе подмена
суммы с тем же ключом пройдёт как «повтор».

### 3.6. Состояния, компенсации, сверка

Машина состояний перевода:

```
pending → posted → settled
   │         │
   └─────────┴──► failed (с компенсацией)
```

- `pending` — запрос принят, но внешний провайдер ещё не подтвердил.
- `posted` — проводки в ledger выполнены.
- `settled` — провайдер подтвердил расчёт.
- `failed` — операция не состоялась; если деньги уже списаны, создаётся компенсация.

**Сверка (reconciliation):** ежедневно сравнивайте ledger с выпиской провайдера по
`(provider_ref, amount_minor, currency)`:

- есть в ledger, нет у провайдера → подозрение на потерянный платёж;
- есть у провайдера, нет в ledger → пропущенное начисление;
- сумма/валюта не совпадают → инцидент.

Расхождения не «чинятся» автоматически: создаётся отчёт, инженер/финансист принимает решение, исправление
фиксируется отдельной проводкой.

### 3.7. Антифрод

Простейший rule engine:

- **Velocity**: не более N переводов за M минут с одного счёта/устройства/IP.
- **Порог суммы**: крупная сумма → ручная проверка.
- **География/устройство**: смена страны за короткое время.
- **Списки**: заблокированные счета, подозрительные merchant'ы.
- **Risk score**: сумма правил → 0–100; выше порога — hold.

Реализация: лимиты по состоянию в БД проверяйте в транзакции; velocity в Redis — приблизительный счётчик,
не атомарный с переводом. Тяжёлые проверки выполняйте асинхронно через Kafka. Не делайте антифрод единственной
точкой отказа: если сервис правил недоступен, решите заранее — fail-open или fail-closed (для денег обычно
fail-closed с очередью на ручную проверку).

### 3.8. Аналитика и аудит

ClickHouse — для отчётов, а не для источника истины:

```sql
create table ledger_events (
    event_id    UUID,
    tx_id       UUID,
    account_id  Int64,
    amount_minor Int64,
    currency    LowCardinality(String),
    event_type  LowCardinality(String),
    occurred_at DateTime64(3)
)
engine = MergeTree
partition by toYYYYMM(occurred_at)
order by (account_id, occurred_at, tx_id);
```

Аудит: кто, что, когда, с какого IP, какой `request_id`, какая версия кода. Логи финансовых операций нельзя
удалять; retention определяется регуляторикой. PII — маскировать.

```sql
create table audit_log (
    id         bigserial primary key,
    actor_id   bigint,
    action     text not null,
    entity     text not null,
    entity_id  text not null,
    request_id text not null,
    payload    jsonb not null,
    created_at timestamptz not null default now()
);

create index audit_log_entity_idx on audit_log (entity, entity_id, created_at desc);
```

### 3.9. Архитектура, trade-offs, ошибки

```
client → API → transfer service → PostgreSQL (ledger, source of truth)
                    │                     │
                    ├── outbox ──► Kafka ──► fraud / notifications
                    │                     └─► ClickHouse (analytics)
                    └── reconciliation job ◄── provider settlement file
```

| Решение | Плюсы | Минусы | Когда |
|---|---|---|---|
| Derive balance from entries | всегда сходится | дороже читать | аудит, маленький объём |
| Cached balance + entries | быстро | нужен invariant check | прод |
| SERIALIZABLE | сильные гарантии | aborts, retry | деньги |
| SELECT FOR UPDATE | предсказуемо | блокировки, дедлоки | точечные операции |
| События через outbox | надёжно | задержка | интеграции |
| ClickHouse | быстрые отчёты | eventual | аналитика |

Частые ошибки:

- `float64` для денег.
- `UPDATE accounts SET balance = ...` без проверки строк и инварианта.
- Идемпотентность в памяти или без хеша тела.
- Retry неидемпотентной операции.
- `SERIALIZABLE` без retry на `40001`.
- Разный порядок блокировок → дедлоки.
- Автоматическая «починка» расхождений без аудита.
- Антифрод в критическом пути без fallback.
- `DELETE`/`UPDATE` проводок.

## 4. План реализации

### M0. Схема и инфраструктура — 6 ч

- [ ] PostgreSQL + Kafka + ClickHouse в compose.
- [ ] Миграции: accounts, ledger_transactions, entries, transfers.
- [ ] Пакет `money`, тесты на переполнение и валюты.
- [ ] Инвариант-чекер: sum(entries)=0, balance=sum(entries).

**Acceptance:** миграции с нуля; чекер находит искусственно сломанный баланс.

### M1. Счета и двойная запись — 8 ч

- [ ] Создание счёта, пополнение (из «внешнего» счёта).
- [ ] Проводки с signed amount, транзакция.
- [ ] Запрет отрицательного баланса (check/conditional update).
- [ ] Тест: после 1000 случайных операций инварианты держатся.

**Acceptance:** сумма всех проводок = 0; баланс сходится с проводками.

### M2. Переводы и идемпотентность — 10 ч

- [ ] `POST /transfers` с `Idempotency-Key`.
- [ ] Уникальный ключ + хеш тела, повтор возвращает результат.
- [ ] Разный хеш с тем же ключом → 409.
- [ ] Сохранение ответа для повтора.
- [ ] Тест: 100 параллельных одинаковых запросов → один перевод.

**Acceptance:** повтор не создаёт дубль; конкурентные запросы не ломают баланс.

### M3. Изоляция и конкурентность — 8 ч

- [ ] Перевод под `SERIALIZABLE` + retry на `40001`.
- [ ] Детерминированный порядок блокировок.
- [ ] Advisory lock (`pg_advisory_xact_lock`) для бизнес-ключа; освобождается при commit/rollback.
- [ ] Тест на write skew (правило «хотя бы один»).
- [ ] Тест на дедлок и успешный retry.
- [ ] Метрика `transfer_retries_total`.

Основной путь — `SERIALIZABLE`; `FOR UPDATE` и advisory lock — альтернативы для сравнения в README.

**Acceptance:** под нагрузкой нет потерянных обновлений; при конфликте транзакция повторяется.

### M4. Антифрод и события — 8 ч

- [ ] Velocity-правила (Redis), порог суммы, риск-скор.
- [ ] Hold на ручную проверку.
- [ ] Outbox → Kafka события `transfer.posted`.
- [ ] Идемпотентный консьюмер уведомлений.

**Acceptance:** серия быстрых переводов уходит в hold; событие публикуется атомарно с эффектом (outbox).

### M5. Сверка и аналитика — 8 ч

- [ ] Импорт settlement-файла провайдера.
- [ ] Отчёт: missing/extra/mismatch.
- [ ] ClickHouse-таблица и батчевая вставка.
- [ ] Audit log: кто, что, когда, `request_id`; без PII.
- [ ] Ежедневная job'а сверки + алерт.

**Acceptance:** искусственное расхождение попадает в отчёт, а не «исчезает»; по audit log можно восстановить
историю операции.

### M6. Тесты и документация — 8 ч

- [ ] Property-based тесты (rapid) на инварианты.
- [ ] Fuzz на парсер сумм/валют.
- [ ] Chaos: kill -9 в середине транзакции, проверка сходимости.
- [ ] README: архитектура, API, runbook инцидента.
- [ ] Mock-интервью: изоляция, идемпотентность, сверка.

**Acceptance:** после хаос-теста инварианты сходятся; runbook описывает действия при расхождении.

## 5. Definition of Done

- Деньги только в `int64` minor units; валюты не смешиваются без FX.
- Инвариант `sum(entries)=0` и `balance=sum(entries)` проверяется тестом и job'ой.
- Идемпотентность работает под конкурентной нагрузкой.
- `SERIALIZABLE` + retry; дедлоки обрабатываются.
- Проводки неизменяемы; исправления — компенсации.
- Сверка с провайдером даёт отчёт, а не молчаливое исправление.
- Аудит и логи содержат `request_id`, но не PII.
- Есть property-based и chaos-тесты.

## 6. Self-review и вопросы на интервью

- Почему деньги не хранят в `float64`?
- Что такое double-entry и какие инварианты он даёт?
- Чем write skew отличается от lost update?
- Почему Repeatable Read в PostgreSQL не спасает от write skew?
- Что делать при `40001` и почему нельзя retry'ить всё подряд?
- Как избежать дедлоков при переводах?
- Как сделать перевод идемпотентным?
- Чем компенсация отличается от отката?
- Как вы сверяете ledger с внешним провайдером?
- Что делать, если антифрод недоступен?

## 7. Источники

- [PostgreSQL: Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
- [PostgreSQL: Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html)
- [Use The Index, Luke!](https://use-the-index-luke.com/)
- [Designing Data-Intensive Applications](https://dataintensive.net/) — главы про транзакции и консистентность.
- [ClickHouse Docs](https://clickhouse.com/docs)
- [OWASP Top 10](https://owasp.org/www-project-top-ten/) — контекст безопасности веб-приложений.
- [Go: math/big](https://pkg.go.dev/math/big) — если нужна десятичная арифметика.
