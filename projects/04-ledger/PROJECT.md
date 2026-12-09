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
  - [3.10. Деньги, счета и сверка: чего не хватает в конспекте](#310-деньги-счета-и-сверка-чего-не-хватает-в-конспекте)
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
> и печатной вёрсткой. Markdown ниже остаётся каноническим исходником.

### 3.1. Деньги — это целые числа

**Зачем это знать.** `float64` не представляет 0.1 точно. В финансовой системе ошибки округления
накапливаются, аудит не сходится, а «копейка» превращается в инцидент.

**Mental model.** Деньги — это тип «сумма + валюта + точность». Сумма хранится в minor units
(копейки/центы), валюта — ISO 4217, точность — exponent. Не все валюты имеют 2 знака: у JPY 0,
у KWD/BHD/TND 3. Источник: [ISO 4217](https://www.iso.org/iso-4217-currency-codes.html).

**Worked example.** Полный минимальный тип с проверкой overflow и инвариантом double-entry.
Пример собирается `go build`; `main` пустой, потому что это библиотечный контракт, а не CLI.

```go
// verified: go build
package main

import (
    "errors"
    "fmt"
    "math"
)

var (
    ErrCurrencyMismatch = errors.New("currency mismatch")
    ErrOverflow         = errors.New("amount overflow")
    ErrUnbalanced       = errors.New("entries do not sum to zero")
)

type Money struct {
    AmountMinor int64
    Currency    string // ISO 4217: "RUB", "USD"
    Exponent    int8   // 2 для RUB/USD, 0 для JPY, 3 для KWD
}

func (m Money) Add(other Money) (Money, error) {
    if m.Currency != other.Currency || m.Exponent != other.Exponent {
        return Money{}, ErrCurrencyMismatch
    }
    sum, ok := addInt64(m.AmountMinor, other.AmountMinor)
    if !ok {
        return Money{}, ErrOverflow
    }
    return Money{AmountMinor: sum, Currency: m.Currency, Exponent: m.Exponent}, nil
}

func addInt64(a, b int64) (int64, bool) {
    switch {
    case b > 0 && a > math.MaxInt64-b:
        return 0, false
    case b < 0 && a < math.MinInt64-b:
        return 0, false
    default:
        return a + b, true
    }
}

type Entry struct {
    AccountID int64
    Amount    Money
}

func ValidateEntries(entries []Entry) error {
    if len(entries) < 2 {
        return fmt.Errorf("%w: need at least two entries", ErrUnbalanced)
    }
    currency, exponent := entries[0].Amount.Currency, entries[0].Amount.Exponent

    var sum int64
    for _, entry := range entries {
        if entry.Amount.Currency != currency || entry.Amount.Exponent != exponent {
            return ErrCurrencyMismatch
        }
        var ok bool
        if sum, ok = addInt64(sum, entry.Amount.AmountMinor); !ok {
            return ErrOverflow
        }
    }
    if sum != 0 {
        return fmt.Errorf("%w: sum=%d", ErrUnbalanced, sum)
    }
    return nil
}

func main() {}
```

**Правила.**

- Не смешивайте валюты без явного FX-курса и фиксации курса в проводке.
- Округление — только в момент конвертации, с явной политикой (half-up/half-even) и записью в аудит.
- Не используйте `int` для сумм: на 32-битной платформе он переполнится. `int64` обязателен,
  но проверяйте overflow.
- Для FX/процентов/комиссий используйте `numeric`/`math/big`, а не `float64`.
- В JSON отдавайте строку или minor units, но не float.

**Failure modes.**

- `float64` для денег — 0.1 + 0.2 ≠ 0.3.
- «Все валюты имеют 2 знака» — ошибки в JPY/KWD.
- `int64` без проверки overflow — тихое переполнение.
- Округление без политики — расхождения в сверке.

**Проверь себя.** Сколько знаков у JPY и KWD? Почему `int64` недостаточно без проверки? Когда нужен
`numeric`? Почему нельзя отдавать деньги float'ом?

**Источники:** [ISO 4217](https://www.iso.org/iso-4217-currency-codes.html).

### 3.2. Double-entry: инвариант важнее кода

**Зачем это знать.** Если баланс — это просто число, которое можно `UPDATE`, ошибка становится
невидимой. Double-entry делает ошибку обнаружимой: сумма проводок не сходится.

**Mental model.** Каждая операция — транзакция с двумя и более проводками, сумма которых равна нулю.
Ledger — источник истины, баланс — производная. Проводки неизменяемы; исправление — компенсация.

```text
transfer 100 ₽ from A to B:
  entry A: -10000
  entry B: +10000
  sum = 0
```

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

**Инварианты.**

1. Для каждой транзакции `sum(amount_minor) = 0`.
2. `accounts.balance_minor = sum(entries.amount_minor)` по счёту.
3. Нет отрицательного баланса там, где это запрещено.
4. Проводки неизменяемы: нет `UPDATE entries` и `DELETE entries`.

Пополнение/вывод не создают деньги из воздуха: нужен системный счёт `kind='external'`.
Пополнение 100 ₽ — две проводки: `external -10000` и `user +10000`.

**Chart of accounts.** Для полноты нужны типы счетов (asset/liability/equity/revenue/expense),
normal balance, trial balance и suspense account для невыясненных сумм. Без этого «баланс» — просто
число, а не учёт.

**Failure modes.**

- `UPDATE accounts SET balance = ...` без проводок — баланс врёт.
- `DELETE`/`UPDATE` проводок — аудит теряется.
- Нет системного external-счёта — деньги «из воздуха».
- Нет trial balance — расхождение не видно.
- Suspense account используют как свалку.

**Проверь себя.** Почему сумма проводок = 0? Зачем external-счёт? Почему проводки неизменяемы?
Что такое suspense account?

**Источники:** [PostgreSQL: Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html).

### 3.3. Транзакции, изоляция, аномалии

**Зачем это знать.** Деньги — это инвариант, который должен держаться при конкурентных переводах.
Уровень изоляции определяет, какие аномалии возможны.

**Mental model.** ACID — набор гарантий, а не лозунг. PostgreSQL использует MVCC; уровень изоляции
выбирает, какие аномалии допустимы. Write skew — главная ловушка для инвариантов.

| Уровень | Dirty read | Non-repeatable read | Phantom | Serialization anomaly |
|---|---|---|---|---|
| Read Committed | нет | да | да | да |
| Repeatable Read | нет | нет | нет* | **да** |
| Serializable | нет | нет | нет | нет |

\* PostgreSQL RR сильнее стандарта и не допускает фантомы, но допускает write skew и другие
serialization anomalies. Источник:
[Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html).

**Write skew.** Пример: «хотя бы один врач на дежурстве». Две транзакции читают «сейчас двое»,
каждая снимает одного, обе проходят проверку — на дежурстве ноль. Строки не пересеклись, обычные
блокировки не помогают. Решения: `SERIALIZABLE` + retry, якорная строка `FOR UPDATE`, advisory lock,
constraint/триггер.

**Retry.** При `40001` транзакция не применена; выполняйте **всю транзакцию** заново с новым снимком.
Не retry'те `23505` вслепую: это может быть идемпотентный повтор. Backoff + jitter + лимит попыток.

**Sequence.** `nextval` не транзакционен: значение не откатывается. Не используйте sequence как
бизнес-идентификатор, если нужна атомарность.

**Failure modes.**

- `Read Committed` для инварианта — write skew.
- `SERIALIZABLE` без retry — ошибки пользователю.
- Retry только части транзакции — грязный снимок.
- Sequence как бизнес-ID — дыры/неатомарность.

**Проверь себя.** Почему PostgreSQL RR не допускает phantom, но допускает write skew? Что делать при
`40001`? Почему sequence не транзакционен?

**Источники:** [Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html).

### 3.4. Блокировки и дедлоки

**Зачем это знать.** Даже при Serializable иногда нужны явные блокировки. Неправильный порядок
захвата даёт дедлоки, которые валят переводы.

**Mental model.** Блокировка — это обещание «я изменю эту строку». `FOR UPDATE` — сильнее,
`FOR NO KEY UPDATE` — слабее, `FOR SHARE`/`FOR KEY SHARE` — разделяемые. Порядок захвата должен быть
одинаковым.

- `SELECT ... FOR UPDATE` — блокирует строку до конца транзакции.
- `FOR NO KEY UPDATE` — слабее, не блокирует FK-проверки.
- `FOR SHARE`/`FOR KEY SHARE` — разделяемые блокировки.
- `advisory lock` (`pg_advisory_xact_lock`) — по числовому ключу; освобождается при commit/rollback.
- `SKIP LOCKED` — для очередей, не для денег.
- Порядок блокировок одинаковый (меньший `account_id` первым), иначе дедлок.
- Дедлок — ошибка дизайна; ловите `40P01`, повторяйте с backoff.

```go
// Блокируем счета в детерминированном порядке, чтобы не поймать дедлок.
ids := []int64{fromID, toID}
sort.Slice(ids, func(i, j int) bool { return ids[i] < ids[j] })
for _, id := range ids {
    // SELECT ... FOR UPDATE
}
```

**Failure modes.**

- Разный порядок блокировок — дедлок.
- `SKIP LOCKED` для денег — потеря порядка.
- `FOR UPDATE` на долгую транзакцию — блокировки.
- Advisory lock на session-level — не освобождается при rollback.

**Проверь себя.** Чем `FOR UPDATE` отличается от `FOR NO KEY UPDATE`? Почему порядок важен? Почему
`SKIP LOCKED` не для денег? Что делать при `40P01`?

**Источники:** [Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html).

### 3.5. Идемпотентность денежной операции

**Зачем это знать.** Клиент может повторить запрос из-за таймаута. Без идемпотентности получится
два перевода, и никакой retry-политикой это не исправить.

**Mental model.** Идемпотентность — это уникальный ключ + хеш тела + сохранённый ответ. Ключ
уникален в рамках клиента; хеш покрывает все семантически значимые поля.

Алгоритм:

1. Начать транзакцию.
2. `INSERT INTO transfers (...) VALUES (...) ON CONFLICT (client_id, idempotency_key) DO NOTHING RETURNING id`.
3. Если строка не вставилась — прочитать существующую:
   - тот же `request_hash` → вернуть сохранённый `response` (200);
   - другой хеш → `409`.
4. Если вставка успешна — создать `ledger_transactions`, проводки, обновить балансы, сохранить `response`.
5. Закоммитить.

`ON CONFLICT` не прерывает транзакцию, в отличие от простого `23505`. Конкурентные запросы с одним
ключом сериализуются уникальным индексом. TTL ключей обязателен: иначе таблица растёт.

**Failure modes.**

- Ключ без хеша тела — подмена суммы пройдёт как повтор.
- Ключ глобальный, а не per-client — коллизии.
- TTL нет — рост таблицы.
- `23505` не обработан — 500 вместо 409.
- Сохранённый ответ неполный — повтор возвращает не то.

**Проверь себя.** Зачем хеш тела? Почему `ON CONFLICT` лучше `23505`? Что вернуть при другом теле?
Зачем TTL?

**Источники:** [PostgreSQL: INSERT](https://www.postgresql.org/docs/current/sql-insert.html).

### 3.6. Состояния, компенсации, сверка

**Зачем это знать.** Перевод — это не одно мгновенное событие, а машина состояний. Провайдер может
подтвердить, отклонить или зависнуть; деньги уже могут быть списаны.

**Mental model.** Состояние — это факт; переход — это операция. Ошибка не «откатывается» `UPDATE`:
она компенсируется обратной проводкой. Сверка — детектор, а не автопочинка.

```text
pending → posted → settled
   │         │
   └─────────┴──► failed (с компенсацией)
```

- `pending` — запрос принят, провайдер не подтвердил.
- `posted` — проводки в ledger выполнены.
- `settled` — провайдер подтвердил расчёт.
- `failed` — операция не состоялась; если деньги списаны — компенсация.

**Сверка.** Ежедневно сравнивайте ledger с выпиской провайдера по
`(provider_ref, amount_minor, currency)`:

- есть в ledger, нет у провайдера → потерянный платёж;
- есть у провайдера, нет в ledger → пропущенное начисление;
- сумма/валюта не совпадают → инцидент.

Расхождения не «чинятся» автоматически: отчёт, решение, отдельная проводка. Suspense account помогает
не потерять сумму, но не заменяет разбор.

**Failure modes.**

- `UPDATE` статуса без проводки — состояние врёт.
- Автоматическая «починка» расхождений — аудит теряется.
- Нет компенсации — деньги списаны, но операция failed.
- Сверка по одному полю — ложные совпадения.

**Проверь себя.** Чем `posted` отличается от `settled`? Когда нужна компенсация? Почему сверка не
чинит автоматически? Зачем suspense?

**Источники:** [ISO 20022](https://www.iso20022.org/),
[PostgreSQL: Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html).

### 3.7. Антифрод

**Зачем это знать.** Деньги — привлекательная цель. Антифрод снижает риск, но не должен стать
единственной точкой отказа.

**Mental model.** Правила — это фильтры, а не приговор. Velocity/порог/география/списки дают risk
score; выше порога — hold/ручная проверка. Redis-счётчик приблизительный, не атомарный с переводом.

- **Velocity**: N переводов за M минут с счёта/устройства/IP.
- **Порог суммы**: крупная сумма → ручная проверка.
- **География/устройство**: смена страны за короткое время.
- **Списки**: заблокированные счета/merchant'ы.
- **Risk score**: сумма правил → 0–100.
- **Fallback**: fail-open или fail-closed; для денег обычно fail-closed + очередь.

AML/KYC, sanctions screening, chargebacks, PCI DSS/PSD2 — отдельные контуры; не смешивайте их
с rule engine. Источники: [PCI DSS](https://www.pcisecuritystandards.org/),
[PSD2](https://www.eba.europa.eu/regulation-and-policy/payment-services-and-electronic-money/revised-payment-services-directive-psd2).

**Failure modes.**

- Антифрод в критическом пути без fallback.
- Velocity в Redis считают атомарным с переводом — нет.
- Нет ручной очереди — fail-closed блокирует всё.
- Нет chargeback-процесса — потери.

**Проверь себя.** Почему Redis-velocity не атомарен? Что выбрать: fail-open или fail-closed? Зачем
ручная очередь? Чем AML отличается от антифрода?

**Источники:** [PCI DSS](https://www.pcisecuritystandards.org/),
[PSD2](https://www.eba.europa.eu/regulation-and-policy/payment-services-and-electronic-money/revised-payment-services-directive-psd2).

### 3.8. Аналитика и аудит

**Зачем это знать.** Отчёты нужны бизнесу, аудит — регулятору. Если аналитика станет источником
истины, деньги будут «сходиться» в отчёте, но не в ledger.

**Mental model.** PostgreSQL — источник истины; ClickHouse — аналитика; audit log — доказательство.
PII маскируется, retention определяется регуляторикой.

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

Для критичных операций — tamper-evident log (hash chain). Логи финансовых операций нельзя удалять;
PII — маскировать.

**Failure modes.**

- ClickHouse как источник истины — eventual/потери.
- Нет audit trail — нельзя доказать операцию.
- PII в логах — утечка.
- Retention не определён — удаление/рост.

**Проверь себя.** Почему ClickHouse не источник истины? Что делает audit log? Зачем hash chain?
Какой retention?

**Источники:** [ClickHouse Docs](https://clickhouse.com/docs),
[PCI DSS](https://www.pcisecuritystandards.org/).

### 3.9. Архитектура, trade-offs, ошибки

**Mental model.** API → transfer service → PostgreSQL (ledger). Outbox → Kafka → fraud/notifications;
ClickHouse — аналитика; reconciliation job — выписка провайдера.

```text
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
| `SELECT FOR UPDATE` | предсказуемо | блокировки, дедлоки | точечные операции |
| События через outbox | надёжно | задержка | интеграции |
| ClickHouse | быстрые отчёты | eventual | аналитика |

**Частые ошибки.**

- `float64` для денег.
- `UPDATE accounts SET balance = ...` без проверки строк и инварианта.
- Идемпотентность в памяти или без хеша тела.
- Retry неидемпотентной операции.
- `SERIALIZABLE` без retry на `40001`.
- Разный порядок блокировок → дедлоки.
- Автоматическая «починка» расхождений без аудита.
- Антифрод в критическом пути без fallback.
- `DELETE`/`UPDATE` проводок.

**Проверь себя.** Где источник истины? Почему cached balance опасен? Когда нужен Serializable?
Почему ClickHouse не для платежей?

**Источники:** [PostgreSQL Docs](https://www.postgresql.org/docs/current/),
[ClickHouse Docs](https://clickhouse.com/docs).

### 3.10. Деньги, счета и сверка: детали

**Mental model.** Деньги — тип «сумма + валюта + точность». Ledger — источник истины, баланс —
производная. Ошибка исправляется компенсацией и аудитом, а не `UPDATE`.

**Валюты и точность.** ISO 4217 minor units: JPY 0, KWD/BHD/TND 3, большинство 2. Храните exponent
или фиксируйте его в `Money`. `int64` проверяйте на overflow; для FX/процентов — `numeric`/`math/big`.
Источник: [ISO 4217](https://www.iso.org/iso-4217-currency-codes.html).

**Счета и проводки.** Double-entry — инвариант: сумма проводок = 0, баланс = сумма проводок,
проводки неизменяемы. Нужны chart of accounts, normal balance, trial balance, suspense account.

**Состояния и операции.** Chargeback, refund, partial capture, hold — отдельные состояния и проводки,
а не `UPDATE` исходной. Компенсация ссылается на исходную транзакцию и имеет audit trail.

**Транзакции и блокировки.** `SERIALIZABLE` + retry `40001` или явные блокировки в детерминированном
порядке. `FOR UPDATE`/`FOR NO KEY UPDATE` — точечные; `SKIP LOCKED` — для очередей, не для денег.
`23P01` — exclusion constraint, `40P01` — deadlock, `23505` — unique violation.

**Идемпотентность.** Уникальный `(client_id, idempotency_key)` + хеш + response; конкурентные
запросы сериализуются индексом; TTL обязателен.

**Сверка.** Сравнение по `(provider_ref, amount, currency)`; расхождения — incident, не автопочинка.
Suspense помогает не потерять сумму, но не заменяет разбор.

**Аудит.** Кто/что/когда/request_id/версия кода; tamper-evident log для критичных операций; retention
по регуляторике; PII маскируется. PCI DSS — карты, PSD2/SCA — ЕС, AML/KYC — отдельный контур.

**Failure modes.**

- «Все валюты имеют 2 знака» — JPY/KWD.
- `int64` overflow.
- `UPDATE balance` без инварианта.
- `UPDATE`/`DELETE` проводок.
- `SKIP LOCKED` для денег.
- Idempotency без TTL.
- Сверка «чинит» без аудита.
- Антифрод без fallback.

**Проверь себя.** Сколько знаков у JPY и KWD? Зачем chart of accounts? Что делать при `40001`?
Почему `SKIP LOCKED` не для денег? Чем chargeback отличается от refund?

**Источники:** [ISO 4217](https://www.iso.org/iso-4217-currency-codes.html),
[PostgreSQL: Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html),
[PostgreSQL: Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html).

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
