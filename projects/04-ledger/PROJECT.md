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
  - [3.10. Деньги, счета и сверка: детали](#310-деньги-счета-и-сверка-детали)
- [4. План реализации](#4-план-реализации)
- [5. Definition of Done](#5-definition-of-done)
- [6. Self-review и вопросы на интервью](#6-self-review-и-вопросы-на-интервью)
- [7. Источники](#7-источники)
- [8. Что дальше](#8-что-дальше)

## 1. Цель и контекст рынка

Построить **Ledger** — ядро платежей: счета с планом счетов, переводы, двойная запись, идемпотентность,
антифрод-правила, сверка с внешним провайдером и аналитика в ClickHouse.

Зачем это рынку: финтех — один из самых высокооплачиваемых доменов для Go (антифрод, биллинг, платёжные шлюзы
из §4 анализа). PostgreSQL требуется в 43–44% вакансий, но здесь вы учитесь не «использовать Postgres», а
**доказывать инварианты** под конкурентной нагрузкой: `sum(entries)=0` держится не тестом, а constraint'ом на
уровне БД. Это проект, который на интервью отделяет Middle от «писателя CRUD».

**Главный win:** вы можете объяснить, почему деньги нельзя хранить в `float`, как работает write skew, почему
`40001` — это не баг, а приглашение повторить транзакцию, и чем replay идемпотентного перевода (`201`) отличается
от «вернуть `200`».

## 2. Что вы освоите

| Тема | Теория | Практика | Доказательство |
|---|---|---|---|
| Деньги и FX | §3.1 | minor units, валюта, exponent, округление | `money` пакет |
| Double-entry | §3.2 | проводки, chart of accounts, инвариант sum=0 | `entries`, deferred-триггеры |
| Изоляция | §3.3 | RC/RR/Serializable, retry 40001 | `transfer.go` |
| Блокировки | §3.4 | FOR UPDATE, advisory lock, порядок | `lock.go` |
| Идемпотентность | §3.5 | `idempotency_keys`, replay 201, 409 | `transfers`, `idempotency_keys` |
| Состояния и сверка | §3.6 | state machine, reconciliation | `reconcile` |
| Антифрод | §3.7 | velocity, risk score, hold, fallback | `fraud` |
| Аналитика и аудит | §3.8 | ClickHouse, audit, hash chain | `analytics` |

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

**FX и конвертация.** **FX** (foreign exchange) — перевод суммы из одной валюты в другую. В MVP ledger
запрещает смешивать валюты внутри одной ledger-транзакции (см. §3.2); FX оформляется отдельной парой
транзакций, где каждая валюта сходится к нулю через промежуточный **suspense**-счёт. Курс — это не
«рыночный сейчас», а зафиксированное в момент операции число: его записывают в проводку или в метаданные
транзакции, чтобы сверка и аудит могли пересчитать сумму по тому же курсу. Рациональный курс
`rateNum/rateDen` в целых числах избегает `float64` и делает конвертацию воспроизводимой:

```go
// verified: go build
package main

import (
    "fmt"
    "math"
)

// applyRate переводит minor units по рациональному курсу rateNum/rateDen
// и округляет half-even. Округление выполняется один раз — в момент конвертации,
// а не на каждой промежуточной сумме.
func applyRate(amountMinor, rateNum, rateDen int64) (int64, bool) {
    if amountMinor > 0 && rateNum > math.MaxInt64/amountMinor {
        return 0, false // overflow
    }
    num := amountMinor * rateNum
    q := num / rateDen
    r := num % rateDen
    if r < 0 {
        r = -r
    }
    if 2*r > rateDen || (2*r == rateDen && q%2 != 0) { // half-even: 0.5 к ближайшему чётному
        if num >= 0 {
            q++
        } else {
            q--
        }
    }
    return q, true
}

func main() {
    // 100.00 USD -> RUB по курсу 82.3456 RUB/USD: 823456/10000.
    // Знаменатель 10^4, потому что exponent USD = 2 и курс задан до 4 знаков.
    got, ok := applyRate(100_00, 823_456, 10_000)
    fmt.Println(ok, got) // true 823456  → 8234.56 RUB
}
```

**Failure modes.**

- `float64` для денег — 0.1 + 0.2 ≠ 0.3.
- «Все валюты имеют 2 знака» — ошибки в JPY/KWD.
- `int64` без проверки overflow — тихое переполнение: сумма молча заворачивается в отрицательную.
- Округление без политики — расхождения в сверке: два инстанса округлят по-разному.
- Курс не зафиксирован в проводке — сверка не сможет пересчитать сумму, и аудит не сойдётся.

**Trade-off.** Хранить `int64` в minor units дешевле и точнее, чем `numeric`, но exponent нужно помнить
вне строки — иначе сумма читается как «копейки», а это рубли. Альтернатива `numeric(20,2)` хранит масштаб
в самой колонке, но медленнее и не покрывает валюты с exponent ≠ 2 без отдельной колонки.

**Проверь себя.** Сколько знаков у JPY и KWD? Почему `int64` недостаточно без проверки? Когда нужен
`numeric`/`math/big`? Почему курс фиксируют в проводке, а не читают «по рынку» при сверке?

**Источники:** [ISO 4217](https://www.iso.org/iso-4217-currency-codes.html).

### 3.2. Double-entry: инвариант важнее кода

**Зачем это знать.** Если баланс — это просто число, которое можно `UPDATE`, ошибка становится
невидимой: вы записываете «списано», забываете «начислено», и баланс молча врёт. Double-entry делает
ошибку обнаружимой — сумма проводок транзакции не сходится к нулю, и это ловит constraint на уровне БД,
а не тест, который легко не дописать. Раздел питает M0–M1 и задаёт схему, на которую опираются все
остальные разделы.

**Mental model.** Каждая операция — ledger-транзакция с двумя и более проводками (**entries**), сумма
которых равна нулю. Ledger — источник истины, баланс — производная от проводок. Проводки неизменяемы;
исправление — компенсация (обратная проводка), а не `UPDATE`.

```text
transfer 100 ₽ from A to B:
  entry A: -10000
  entry B: +10000
  sum = 0
```

Соглашение о знаке: `+` увеличивает остаток счёта, `−` уменьшает. У каждой транзакции дебеты и кредиты
равны, поэтому сумма всех проводок любой транзакции — ноль.

**Схема.** Ниже канонический DDL. Ключевые отличия от «наивной» версии: у `accounts` появились
`account_type` и `kind='suspense'`; `transfers` — вечный журнал без полей идемпотентности;
`ledger_transactions.kind` различает capture/fee/fx/refund/chargeback/reversal и не имеет `unique` на
`transfer_id`; у `entries` появилась валюта.

```sql
create table accounts (
    id            bigserial primary key,
    owner_id      bigint,               -- null для системных счетов
    kind          text not null check (kind in ('user','external','suspense')),
    account_type  text not null check (account_type in ('asset','liability','equity','revenue','expense')),
    currency      char(3) not null,
    balance_minor bigint not null default 0,
    version       bigint not null default 1,
    status        text not null default 'active' check (status in ('active','closed'))
);

create table transfers (
    id           uuid primary key,
    client_id    bigint not null,
    provider_ref text unique,           -- ссылка на провайдера для сверки; null, пока нет
    status       text not null default 'pending'
                 check (status in ('pending','posted','settled','failed','reversed')),
    response     jsonb,                 -- последний ответ провайдера
    created_at   timestamptz not null default now()
);

create table ledger_transactions (
    id          uuid primary key,
    transfer_id uuid not null references transfers(id),  -- без unique: комиссия/FX/reversal
    kind        text not null check (kind in ('capture','fee','fx','refund','chargeback','reversal')),
    ref_tx_id   uuid references ledger_transactions(id), -- компенсация ссылается на исходную
    status      text not null default 'pending' check (status in ('pending','posted','failed')),
    created_at  timestamptz not null default now()
);

create table entries (
    id           bigserial primary key,
    tx_id        uuid not null references ledger_transactions(id),
    account_id   bigint not null references accounts(id),
    amount_minor bigint not null check (amount_minor <> 0),
    currency     char(3) not null,      -- валюта проводки; в MVP одна валюта на транзакцию
    created_at   timestamptz not null default now()
);

create table idempotency_keys (
    client_id     bigint not null,
    key           text not null,
    request_hash  text not null,
    status        text not null default 'in_progress'
                  check (status in ('in_progress','completed','failed')),
    response_code integer,
    response_body jsonb,
    expires_at    timestamptz not null default now() + interval '24 hours',
    created_at    timestamptz not null default now(),
    primary key (client_id, key),
    constraint idempotency_keys_completed_has_response
        check (status <> 'completed' or response_code is not null)
);

create index entries_tx_idx on entries (tx_id);
create index entries_account_idx on entries (account_id, created_at desc);
create index idempotency_keys_expires_idx on idempotency_keys (expires_at);
```

`transfers` и `idempotency_keys` разделены намеренно: журнал финансовых операций хранится вечно, а ключи
идемпотентности — временные и удаляются по `expires_at` (см. §3.5). TTL на финансовом журнале запрещён:
сверка и аудит читают его годы спустя.

Схема выше — канон главы. Раздел PostgreSQL строит упрощённый мини-ledger: `numeric(20,2)` вместо
minor units, `ledger_entries` напрямую на `transfers`, без `ledger_transactions`, типов счетов и
компенсаций. Это не та же схема, но и не «другая вселенная»: полная таблица соответствия полей и
правил переноса — в
[`postgresql/02-schema-design.html`](../../postgresql/02-schema-design.html#соответствие-канонической-схеме-главы-04).
Коротко: суммы умножаются на 100, один перевод мини-ledger — это одна ledger-транзакция `capture`,
`posted`/`settled` свёрнуты в `completed`, а `balance` включает начальный остаток
(`balance - opening = sum(entries)`). При переносе запроса применяйте таблицу, а не переименование
колонок наугад.

**Инварианты.**

1. Для каждой транзакции `sum(amount_minor) = 0` по каждой валюте.
2. `accounts.balance_minor = sum(entries.amount_minor)` по счёту.
3. Нет отрицательного баланса там, где это запрещено.
4. Проводки неизменяемы: нет `UPDATE entries` и `DELETE entries`.

Пополнение/вывод не создают деньги из воздуха: нужен системный счёт `kind='external'`. Пополнение 100 ₽ —
две проводки: `external -10000` и `user +10000`. Начальный остаток — не исключение из инварианта, а обычная
транзакция `kind='capture'` с проводками от equity/external к счёту: без **opening entry** правило
`balance = sum(entries)` не выполняется, и первая же сверка найдёт расхождение.

**Chart of accounts.** **План счетов** (chart of accounts) — полный список счетов с их учётной
классификацией. Два измерения не путайте: `kind` отвечает «кто этот счёт в операционной модели»
(`user`/`external`/`suspense`), а `account_type` — «как он классифицируется в учёте»:

| account_type | Что это | Normal balance (знак остатка) |
|---|---|---|
| `asset` | деньги и имущество, которыми владеет ledger-владелец | положительный |
| `liability` | то, что ledger-владелец должен другим | отрицательный |
| `equity` | собственный капитал | отрицательный |
| `revenue` | доходы (комиссии) | отрицательный |
| `expense` | расходы | положительный |

**Normal balance** — ожидаемый знак остатка счёта в нашей signed-модели. Он не запрещает обратный знак
(счёт может уйти в минус по ошибке или при овердрафте), но помогает при сверке: `asset` с отрицательным
остатком — подозрение. Упрощение: в MVP счёт пользователя трактуем как `asset` с точки зрения клиента; в
полной модели депозит клиента — `liability` банка. Различие важно для trial balance, но не для механики
переводов.

**Trial balance.** Оборотно-сальдовая ведомость — отчёт, в котором сумма дебетов равна сумме кредитов.
Поскольку каждая транзакция сходится к нулю, сумма всех проводок по всем счетам — ноль; если это не так,
где-то сломан инвариант. Запрос:

```sql
select a.id, a.kind, a.account_type, a.currency,
       coalesce(sum(e.amount_minor), 0) as balance_minor
from accounts a
left join entries e on e.account_id = a.id
group by a.id
order by a.id;
```

Сумма колонки `balance_minor` по всем строкам должна быть нулём. **Suspense-счёт** (`kind='suspense'`) —
временное место для невыясненных сумм, пока их не разберут; он не может быть «свалкой», иначе trial
balance «сходится», а деньги зависли.

**DB-инвариант.** Тест ловит только то, что покрыто. Чтобы инвариант держался даже при ошибке кода, его
проверяет сама БД — deferred constraint trigger в конце транзакции:

```sql
-- 1) Проводки неизменяемы: ни UPDATE, ни DELETE.
create function forbid_entry_mutation() returns trigger as $$
begin
    raise exception 'entries are immutable: no UPDATE/DELETE';
end;
$$ language plpgsql;

create trigger trg_forbid_entry_update
    before update or delete on entries
    for each row execute function forbid_entry_mutation();

-- 2) Каждая транзакция сходится к нулю по каждой валюте (проверяется при COMMIT).
create function check_tx_balanced() returns trigger as $$
declare
    bad bigint;
begin
    select count(*) into bad
    from entries e
    where e.tx_id = new.tx_id
    group by e.currency
    having sum(e.amount_minor) <> 0;
    if bad > 0 then
        raise exception 'transaction % is not balanced', new.tx_id;
    end if;
    return new;
end;
$$ language plpgsql;

create constraint trigger trg_check_tx_balanced
    after insert on entries
    deferrable initially deferred
    for each row execute function check_tx_balanced();
```

```sql
-- 3) Баланс-кэш совпадает с суммой проводок счёта.
create function check_account_balance() returns trigger as $$
declare
    derived bigint;
    cached  bigint;
begin
    select coalesce(sum(e.amount_minor), 0) into derived
    from entries e where e.account_id = new.account_id;
    select balance_minor into cached
    from accounts where id = new.account_id;
    if cached <> derived then
        raise exception 'account % balance_minor=% does not match sum(entries)=%',
            new.account_id, cached, derived;
    end if;
    return new;
end;
$$ language plpgsql;

create constraint trigger trg_check_account_balance
    after insert on entries
    deferrable initially deferred
    for each row execute function check_account_balance();
```

`deferrable initially deferred` откладывает проверку до `COMMIT`: внутри транзакции можно сначала вставить
все проводки, потом обновить баланс. Trigger против `UPDATE`/`DELETE` защищает неизменяемость;
дополнительно отнимите права: `revoke update, delete on entries from app_user;`. Для батчей per-row проверка
избыточна — выносите в statement-level; здесь per-row ради простоты. Нарушение видно так:

```sql
begin;
insert into entries (tx_id, account_id, amount_minor, currency)
values ('00000000-0000-0000-0000-000000000001', 7, 10000, 'RUB'); -- только одна сторона
commit;
-- ERROR: transaction 00000000-0000-0000-0000-000000000001 is not balanced
```

**Failure modes.**

- `UPDATE accounts SET balance = ...` без проводок — баланс врёт.
- `DELETE`/`UPDATE` проводок — аудит теряется; trigger/privileges это блокируют.
- Нет системного external-счёта — деньги «из воздуха».
- Нет opening entry — `balance = sum(entries)` не выполняется с первой проводки.
- Нет trial balance — расхождение не видно, пока не упадёт сверка.
- Suspense account используют как свалку — суммы «висят» годами.

**Trade-off.** Держать баланс как производную (view/функция) — всегда сходится, но медленнее читается.
Кэш `balance_minor` + deferred-проверка — быстрее, но требует триггера и согласованного обновления в каждой
транзакции. Для MVP выбирайте кэш с проверкой: он и показывает «как в проде», и ловит рассинхрон.

**Проверь себя.** Почему сумма проводок = 0? Зачем external-счёт и opening entry? Чем `kind` отличается
от `account_type`? Что поймает deferred trigger, а что — нет?

**Источники:** [PostgreSQL: CREATE TRIGGER](https://www.postgresql.org/docs/current/sql-createtrigger.html),
[PostgreSQL: SET CONSTRAINTS](https://www.postgresql.org/docs/current/sql-set-constraints.html),
[ISO 4217](https://www.iso.org/iso-4217-currency-codes.html).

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

**Write skew в ledger.** Инвариант может охватывать несколько строк, и тогда проверка «каждой строки
по отдельности» его не держит. Пример: правило «суммарный остаток всех счетов клиента ≥ 0». Два перевода
с разных счетов одного клиента одновременно читают сумму 100 ₽, каждый списывает 60 ₽ со своего счёта,
обе проверки проходят — суммарный остаток −20 ₽. Строки разные, `FOR UPDATE` на своей строке не мешает
соседней транзакции. Решения: `SERIALIZABLE` + retry (SSI увидит конфликт чтения/записи), якорная строка
клиента под `FOR UPDATE`, advisory lock по `client_id` или constraint/триггер, проверяющий группу.
Если же обе транзакции пишут один и тот же `accounts.balance_minor`, это lost update, а не write skew:
условный `UPDATE ... WHERE balance_minor >= $1` или `FOR UPDATE` заставляют вторую транзакцию перечитать
строку и увидеть новый остаток.

**Retry.** При `40001` транзакция не применена; выполняйте **всю транзакцию** заново с новым снимком.
Не retry'те `23505` вслепую: это может быть идемпотентный повтор. Backoff + jitter + лимит попыток.

```go
// verified: go build
package main

import (
    "context"
    "errors"
    "fmt"
)

var errSerialization = errors.New("40001 serialization_failure")

// runSerializable повторяет fn целиком при ошибке сериализации.
// Повторяется вся транзакция с новым снимком, а не её часть.
func runSerializable(ctx context.Context, attempts int, fn func() error) error {
    for i := 0; i < attempts; i++ {
        err := fn()
        if err == nil {
            return nil
        }
        if !errors.Is(err, errSerialization) || ctx.Err() != nil {
            return err
        }
        // На практике здесь — sleep с backoff + jitter (10ms → 40ms → 160ms…).
        fmt.Println("retry:", err)
    }
    return errors.New("serializable: retries exhausted")
}

func main() {}
```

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
- **Advisory lock** (`pg_advisory_xact_lock(k)` и двухключевой `pg_advisory_xact_lock(bigint, bigint)`) —
  блокировка по произвольному числовому ключу, не привязанная к строке. Транзакционная версия (`_xact_`)
  освобождается при commit/rollback; session-level `pg_advisory_lock` висит до явного unlock и **не**
  отпускается rollback'ом. Нужна там, где нет строки для `FOR UPDATE` (например, блокировка по бизнес-ключу).
- `SKIP LOCKED` — пропустить строки, уже заблокированные другими транзакциями. Подходит для очередей
  (outbox-релей), но не для денег: перевод, пропустивший заблокированный счёт, потеряет порядок и сумму.
- Порядок блокировок одинаковый (меньший `account_id` первым), иначе дедлок.
- Дедлок — ошибка дизайна; ловите `40P01`, повторяйте с backoff.

**Worked example.** Два счёта `7` и `9` блокируются в одном порядке, независимо от направления перевода:

```sql
-- порядок фиксирован: меньший account_id первым
select * from accounts where id in (7, 9) order by id for update;
```

Транзакции A→B и B→A блокируют счета в одном порядке, поэтому вторая ждёт первую на строке, а не
пересекается с ней — дедлока нет. `pg_advisory_xact_lock` для той же задачи выглядел бы как
`select pg_advisory_xact_lock(least(a, b), greatest(a, b))`.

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
два перевода, и никакой retry-политикой это не исправить. Раздел питает M2 и задаёт протокол, который
сверка §3.6 считает само собой разумеющимся.

**Mental model.** Идемпотентность — это отдельная таблица `idempotency_keys` (ключ + хеш тела +
сохранённый ответ) с `primary key (client_id, key)`. Ключ генерирует клиент; сервер хранит состояние
обработки и при повторе возвращает сохранённый ответ вместо повторного выполнения. `transfers` при этом —
вечный журнал (см. §3.2): ключи живут по `expires_at`, а переводы — вечно.

**Механика.** Протокол из четырёх веток:

1. Начать транзакцию БД.
2. `INSERT INTO idempotency_keys (...) VALUES (...) ON CONFLICT (client_id, key) DO NOTHING RETURNING key`.
3. Строка вернулась (`INSERT 0 1`) — ключ наш: выполняем операцию, сохраняем ответ, коммитим.
4. Строка не вернулась (`INSERT 0 0`) — читаем существующую под `FOR UPDATE` и ветвим по таблице:

| Состояние ключа | Ответ |
|---|---|
| `request_hash` не совпал | `409` — тот же ключ с другим телом |
| `completed`, hash совпал | сохранённые `response_code` + `response_body` (это `201`, а не `200`) |
| `in_progress`, не истёк | `409` + `Retry-After` (модель claim, см. ниже) |
| `failed` или `expires_at <= now()` | takeover: перезаписываем ключ и выполняем заново |

Ключевое отличие от «наивной» версии: replay возвращает **сохранённый код** (`201` для успешного
перевода), а не фиксированный `200` — иначе клиент и тесты видят разное поведение при повторе. Второй
нюанс: `in_progress` — это не «выполнить заново», а `409` + `Retry-After`; повторитель ждёт, а не гоняет
ту же операцию параллельно.

```go
// Фрагмент: выбор ответа по состоянию ключа (иллюстрация, не компилируется).
switch {
case storedHash != reqHash:
    return Result{}, errKeyReuse          // 409
case status == "completed":
    return Result{Code: *code, Body: body}, nil // replay: сохранённый 201
case status == "in_progress" && !expired:
    return Result{}, errInProgress        // 409 + Retry-After
default:
    // failed / expired → takeover и повторное выполнение
}
```

`ON CONFLICT` не прерывает транзакцию, в отличие от простого `23505`; конкурентные запросы с одним
ключом сериализуются уникальным индексом `primary key (client_id, key)`.

**Две модели захвата ключа.** Их важно не смешивать, иначе `in_progress` превращается в недостижимое
состояние.

1. **Одна транзакция.** `INSERT` ключа, `transfers`, `ledger_transactions`, `entries`, обновление
   балансов и `COMMIT` — всё вместе. Атомарно: при падении откатывается и ключ, и деньги, поэтому
   «зависших» ключей нет. Конкурентный повтор ждёт блокировку уникального индекса, затем видит
   `completed` и получает replay; ветка `in_progress` здесь почти не наблюдаема.
2. **Claim отдельной транзакцией.** Короткая транзакция вставляет ключ в `in_progress` и коммитит,
   затем вторая транзакция выполняет перевод и переводит ключ в `completed`. `in_progress` виден
   конкурентам, поэтому они получают `409` + `Retry-After`; при падении процесса ключ висит до
   `expires_at`, и нужен takeover по TTL. Цена — окно, в котором ключ уже есть, а денег ещё нет.

MVP проще на одной транзакции. `409` + `Retry-After` включайте, если перешли на claim: тогда таблица
веток выше работает буквально. В обеих моделях ключ нельзя вставлять после бизнес-записи — повтор
успеет создать дубль до того, как увидит ключ.

**TTL и очистка.** Ключ нужен на горизонте ретраев — 24–72 часа. Фоновая задача удаляет строки с
`expires_at < now()` батчами; массовый `DELETE` раздувает таблицу без возврата места ОС, поэтому либо
батчи по 1–10 тыс. строк, либо партиции по дате. Это касается `idempotency_keys`, но **не** `transfers`:
финансовый журнал не удаляют.

**Failure modes.**

- Ключ без хеша тела — подмена суммы пройдёт как повтор.
- Ключ глобальный, а не per-client — коллизии между клиентами.
- `completed` без `response_code` — ловится `CHECK`, иначе replay вернёт пустоту.
- Replay жёстко закодирован как `200` — клиент видит разные коды при первом и повторном запросе.
- `in_progress` не отдаёт `409` — два параллельных повтора выполнят операцию дважды.
- TTL на `transfers` вместо `idempotency_keys` — потеря финансового журнала.

**Trade-off.** Отдельная `idempotency_keys` даёт и хранение ответа, и состояние обработки, но добавляет
таблицу и протокол выше. Один `unique` на `(client_id, idempotency_key)` прямо в `transfers` проще, но не
хранит ответ, не различает `in_progress`/`failed` и тянет TTL на финансовый журнал. Для денег выбирайте
раздельные таблицы.

**Проверь себя.** Зачем хеш тела? Почему replay возвращает `201`, а не `200`? Что вернуть при
`in_progress`? Почему TTL нельзя вешать на `transfers`?

**Источники:** [PostgreSQL: INSERT — ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html),
[RFC 9110: 409 Conflict и Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.10),
[IETF: Idempotency-Key (draft)](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/).

### 3.6. Состояния, компенсации, сверка

**Зачем это знать.** Перевод — это не одно мгновенное событие, а машина состояний: провайдер может
подтвердить, отклонить или зависнуть, деньги уже могут быть списаны. Неправильная модель состояний ведёт
к `UPDATE` статуса без проводок, и сверка вскроет это неделями позже. Раздел питает M5 и задаёт переходы,
которые выполняет код.

**Mental model.** Состояние — это факт; переход — это операция с проводками. Ошибка не «откатывается»
`UPDATE`: она компенсируется обратной проводкой. Refund, chargeback, partial capture и hold — не `UPDATE`
исходного перевода, а новые ledger-транзакции с `kind`, которые ссылаются на исходную через `ref_tx_id`
(см. §3.2). Сверка — детектор, а не автопочинка.

**State machine перевода.** Топ-уровневая операция — `transfer` (строка `transfers`). Её жизненный цикл:

| Состояние | Кто переводит | Что происходит | Проводки |
|---|---|---|---|
| `pending` | сервис | запрос принят, провайдер не подтвердил | — |
| `posted` | сервис | проводки записаны, деньги двинулись | `capture` |
| `settled` | reconciliation job | провайдер подтвердил расчёт | — |
| `failed` | сервис/провайдер | операция не состоялась | `reversal`, если деньги были списаны |
| `reversed` | сервис | возврат/chargeback завершён | `refund`/`chargeback` |

```text
pending ──► posted ──► settled
   │           │
   │           └──► refund ──► reversed
   └──► failed (с reversal, если деньги списаны)

chargeback: posted/settled ──► reversed (компенсация ссылается на исходный capture)
```

Дополнительные операции — это отдельные ledger-транзакции, а не состояния исходной:

- **Hold** (авторизация): сумма зарезервирована, но не списана; в MVP это `pending` без проводок.
  **Partial capture** — списание части зарезервированной суммы: ledger-транзакция `capture` с суммой
  меньше зарезервированной.
- **Refund** — добровольный возврат части/всей суммы: `refund`-транзакция с обратными проводками.
- **Chargeback** — принудительный возврат по инициативе эмитента карты: `chargeback`-транзакция.
  Отличается от refund тем, что инициатор и правила спора внешние.

**Компенсация ≠ откат.** Откат `DELETE`/`UPDATE` стирает историю; компенсация добавляет обратные
проводки, и оба эффекта остаются в журнале. `reversal`-транзакция имеет `ref_tx_id` на исходный `capture`,
поэтому аудитор видит цепочку «списали → вернули», а не дыру.

**Сверка (reconciliation).** Ежедневно сравнивайте ledger с **settlement-файлом** провайдера — выпиской
с внешними операциями и их идентификаторами. Формат MVP — CSV/JSON со строками
`(provider_ref, amount_minor, currency, settled_at)`. Сопоставление по ключу `provider_ref` + сумме:

- есть в ledger, нет у провайдера → потерянный платёж;
- есть у провайдера, нет в ledger → пропущенное начисление;
- сумма/валюта не совпадают → mismatch, инцидент.

Механика matching: нормализуйте строки обеих сторон по `provider_ref`, отсортируйте, слейте. **Дубли**
(один `provider_ref` дважды) — признак двойной обработки, проверяйте отдельно. **Partial** (частичное
совпадение сумм, например chargeback на часть) связывайте по `provider_ref` + комментарию, а не слепо по
сумме. **Tolerance** — допустимое расхождение в копейку из-за округления; задавайте явно (обычно 0),
иначе FX-копейки превратятся в вечные инциденты.

Расхождения не «чинятся» автоматически: отчёт → решение человека → отдельная корректирующая проводка.
Невыясненную сумму кладут на **suspense**-счёт, а не теряют; **ручная очередь** (список расхождений с
ответственным) не даёт им залежаться. Suspense — временная парковка, а не замена разбора.

**Failure modes.**

- `UPDATE` статуса без проводки — состояние врёт.
- Автоматическая «починка» расхождений — аудит теряется.
- Нет компенсации — деньги списаны, но операция failed.
- Сверка по одному полю — ложные совпадения (совпал `provider_ref`, а сумма другая).
- Нет tolerance — FX-копейки дают шум инцидентов.

**Trade-off.** Сверка по `(provider_ref, amount, currency)` ловит большинство расхождений, но не ловит
случай, когда обе стороны ошиблись одинаково. Полная сверка по всем полям надёжнее, но дороже и даёт
ложные срабатывания. Для MVP начните с ключа `(provider_ref, amount, currency)` и добавляйте поля по мере
появления реальных инцидентов.

**Проверь себя.** Чем `posted` отличается от `settled`? Чем chargeback отличается от refund? Когда нужна
компенсация? Почему сверка не чинит автоматически? Зачем suspense и ручная очередь?

**Источники:** [ISO 20022](https://www.iso20022.org/),
[PostgreSQL: Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html).

### 3.7. Антифрод

**Зачем это знать.** Деньги — привлекательная цель. Антифрод снижает риск, но, встроенный в критический
путь без fallback, сам становится точкой отказа: когда rule engine лежит, переводы встают. Раздел питает
M4 и задаёт архитектуру, где фрод-проверка не блокирует платёж без запасного сценария.

**Mental model.** Правила — это фильтры, а не приговор. Velocity, порог суммы, география и списки дают
**risk score** (0–100); выше порога операция уходит в **hold** (ручную проверку), а не отклоняется.
Redis-счётчик приблизительный: он не атомарен с переводом в PostgreSQL.

**Rule engine.** Правило — функция «контекст → (признак, вес)». Контекст: счёт, устройство, IP, сумма,
валюта, история. Примеры:

- **Velocity**: N переводов за M минут с счёта/устройства/IP. Считается в Redis (`INCR` + `EXPIRE`);
  гонка между `INCR` и переводом даёт «±1» — приемлемо для скоринга, неприемлемо для лимита денег.
- **Порог суммы**: крупная сумма → выше вес.
- **География/устройство**: смена страны за короткое время.
- **Списки**: заблокированные счета/merchant'ы.

Score — взвешенная сумма признаков. **Threshold** (порог) определяет действие: `< 30` — пропустить,
`30–70` — усиленная проверка, `> 70` — hold. Пороги настраиваются, а не зашиваются: команда антифрода
меняет их без деплоя сервиса.

**Hold и case management.** Hold — состояние `pending` без проводок (см. §3.6): деньги не списаны,
операция ждёт решения. **Case management** — очередь на ручную проверку с ответственным и SLA: заявка
не должна висеть дольше N часов. Это отдельный контур, а не «свалка» наподобие suspense-счёта.

**Fallback.** Когда rule engine недоступен, выбирайте политику: **fail-open** (пропустить с алертом) или
**fail-closed** (отклонить/в очередь). Для денег обычно fail-closed, но тогда нужна очередь: иначе
легитимные переводы встают на время инцидента. Упрощение: если операции некритичны, fail-open с
усиленным логированием снижает отток, но увеличивает риск — это решение продукта, а не инженера (мнение).

AML/KYC, sanctions screening, chargebacks, PCI DSS/PSD2 — отдельные контуры, их не смешивают с rule
engine: AML/KYC проверяет личность и происхождение средств, **sanctions screening** сверяет стороны со
списками ограничений, PCI DSS/PSD2 — требования к карточным данным и аутентификации. Источники:
[PCI DSS](https://www.pcisecuritystandards.org/),
[PSD2](https://www.eba.europa.eu/regulation-and-policy/payment-services-and-electronic-money/revised-payment-services-directive-psd2).

**Failure modes.**

- Антифрод в критическом пути без fallback — единая точка отказа.
- Velocity в Redis считают атомарным с переводом — лимит пробивается гонкой.
- Нет ручной очереди — fail-closed блокирует всё.
- Порог зашит в код — антифрод не может реагировать на новую схему без релиза.
- Нет chargeback-процесса — потери не возвращаются.

**Trade-off.** Fail-closed защищает деньги ценой доступности; fail-open сохраняет доступность ценой
риска. Выбор зависит от того, что дороже для бизнеса на этом этапе — отток клиентов или ущерб от фрода.

**Проверь себя.** Почему Redis-velocity не атомарен? Что выбрать: fail-open или fail-closed? Зачем
case management? Чем AML/KYC отличается от rule engine?

**Источники:** [PCI DSS](https://www.pcisecuritystandards.org/),
[PSD2](https://www.eba.europa.eu/regulation-and-policy/payment-services-and-electronic-money/revised-payment-services-directive-psd2).

### 3.8. Аналитика и аудит

**Зачем это знать.** Отчёты нужны бизнесу, аудит — регулятору. Если аналитика станет источником
истины, деньги будут «сходиться» в отчёте, но не в ledger.

**Mental model.** PostgreSQL — источник истины; ClickHouse — аналитика; audit log — доказательство.
PII маскируется, retention определяется регуляторикой. ClickHouse eventual и допускает потери — для
платежей это недопустимо, поэтому он не первичен.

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

**Dedup.** Вставка в ClickHouse из Kafka/outbox — at-least-once, поэтому дубли неизбежны. Дедуплицируйте
через `ReplacingMergeTree` по `event_id` (хранит последнюю версию строки) или `INSERT ... SELECT ...
GROUP BY event_id`. Без dedup один и тот же `event_id` засчитается дважды, и отчёты разойдутся с ledger.

**Hash chain.** Для критичных операций обычного журнала мало: злоумышленник с доступом к БД может
отредактировать строку, не оставив следа. **Hash chain** — каждая запись хранит хеш предыдущей
(`hash(prev_hash, payload)`), образуя цепочку, где изменение любой записи ломает все последующие хеши.
**Tamper-evident** (защищённый от подделки) — свойство такой цепочки: подделку видно, даже если сама
запись изменена. Хеш можно дублировать во внешнее WORM-хранилище или периодически публиковать «якорь»
цепочки. Логи финансовых операций нельзя удалять; PII — маскировать.

**Retention и PII.** Retention определяется регуляторикой: для карточных операций PCI DSS — минимум
12 месяцев. PII (имена, карты, телефоны) маскируется — хранят последние 4 цифры или токен, а не полное
значение. Запись в audit log пишется без PII: `request_id`, `actor_id`, `entity_id`, но не номер карты.

**Failure modes.**

- ClickHouse как источник истины — eventual/потери.
- Нет audit trail — нельзя доказать операцию.
- PII в логах — утечка.
- Retention не определён — удаление/рост.
- Нет dedup — отчёты разъезжаются с ledger.

**Trade-off.** Hash chain даёт tamper-evident ценой CPU на каждый хеш и сложности «якоря». Для MVP
начните с обычного `audit_log` + WORM-копии критичных событий; hash chain добавляйте на операции, где
регулятор требует доказуемость (мнение).

**Проверь себя.** Почему ClickHouse не источник истины? Что делает hash chain и что такое tamper-evident?
Какой retention и почему PII маскируется?

**Источники:** [ClickHouse Docs](https://clickhouse.com/docs),
[PCI DSS](https://www.pcisecuritystandards.org/).

### 3.9. Архитектура, trade-offs, ошибки

**Зачем это знать.** Разрозненные правильные куски ещё не дают рабочую систему: их нужно собрать в
архитектуру с явным источником истины и проверить конкурентность, а не поверить на слово. Раздел питает
M3 и M6 и собирает trade-offs в одном месте.

**Mental model.** API → transfer service → PostgreSQL (ledger). Outbox → Kafka → fraud/notifications;
ClickHouse — аналитика; reconciliation job — выписка провайдера.

```text
client → API → transfer service → PostgreSQL (ledger, source of truth)
                    │                     │
                    ├── outbox ──► Kafka ──► fraud / notifications
                    │                     └─► ClickHouse (analytics)
                    └── reconciliation job ◄── provider settlement file
```

Outbox и событие `transfer.posted` пишутся в той же транзакции БД, что и проводки (см. §3.5); релей
публикует их в Kafka. Упрощение: релей держит транзакцию на время публикации; в высоконагруженном
варианте строки «забирают» отдельным `UPDATE ... RETURNING`, публикуют вне транзакции и помечают
повторно — тогда возможен дубль, который гасит идемпотентный консьюмер.

| Решение | Плюсы | Минусы | Когда |
|---|---|---|---|
| Derive balance from entries | всегда сходится | дороже читать | аудит, маленький объём |
| Cached balance + entries | быстро | нужен invariant check | прод |
| SERIALIZABLE | сильные гарантии | aborts, retry | деньги |
| `SELECT FOR UPDATE` | предсказуемо | блокировки, дедлоки | точечные операции |
| События через outbox | надёжно | задержка | интеграции |
| ClickHouse | быстрые отчёты | eventual | аналитика |

**Property-based и chaos-тесты.** Unit-тест проверяет конкретные входы; **property-based** (stdlib
`testing/quick`) генерирует тысячи случайных входов и проверяет свойство, а не пример. Для Ledger свойство —
«любой набор проводок плюс его компенсация даёт ноль»:

```go
// verified: go test
package main

import (
    "testing"
    "testing/quick"
)

func TestCompensationBalances(t *testing.T) {
    // Свойство: компенсация (обратные проводки) возвращает баланс к нулю.
    f := func(amounts []int64) bool {
        var s int64
        for _, a := range amounts {
            s += a
        }
        for _, a := range amounts {
            s -= a
        }
        return s == 0
    }
    if err := quick.Check(f, nil); err != nil {
        t.Fatal(err)
    }
}
```

**Chaos** — kill `-9` процесса в середине транзакции: после рестарта инварианты должны сходиться.
PostgreSQL откатывает незакоммиченную транзакцию при падении соединения; проверьте, что повтор с тем же
`Idempotency-Key` не создал дубль, а балансы сходятся с проводками.

**Runbook расхождения.** Сверка нашла расхождение — что делает дежурный: (1) зафиксировать `provider_ref`
и суммы; (2) проверить `audit_log` по `request_id`; (3) НЕ править баланс вручную; (4) положить сумму на
suspense и создать case; (5) оповестить ответственного за провайдера. Runbook — пошаговый, а не
«разобраться».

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
- TTL на `transfers` вместо `idempotency_keys`.

**Проверь себя.** Где источник истины? Почему cached balance опасен? Когда нужен Serializable?
Что проверяет property-based тест, чего не проверяет unit-тест?

**Источники:** [PostgreSQL Docs](https://www.postgresql.org/docs/current/),
[ClickHouse Docs](https://clickhouse.com/docs),
[Go: testing/quick](https://pkg.go.dev/testing/quick).

### 3.10. Деньги, счета и сверка: детали

**Зачем это знать.** Предыдущие разделы раскрывают механику по отдельности; здесь — компактная
шпаргалка для сверки с кодом и интервью: коды ошибок, инварианты, правила округления и ключи сверки.
Раздел добавляет коды и числа, разбросанные по тексту, а не пересказывает его.

**SQLSTATE.**

| Код | Имя | Когда | Действие |
|---|---|---|---|
| `23505` | unique_violation | повтор ключа/дубль | replay или `409` |
| `23514` | check_violation | сломан `CHECK` (например, `completed` без кода) | баг схемы/логики |
| `40001` | serialization_failure | SSI-конфликт | повторить транзакцию целиком |
| `40P01` | deadlock_detected | дедлок | повторить с backoff |
| `23P01` | exclusion_violation | нарушение exclusion constraint | баг логики |

**Инварианты (проверяются deferred-триггерами §3.2).**

1. `sum(entries.amount_minor) = 0` по каждой валюте транзакции.
2. `accounts.balance_minor = sum(entries.amount_minor)`.
3. Проводки неизменяемы (`UPDATE`/`DELETE` запрещены).
4. В MVP одна валюта на ledger-транзакцию; FX — отдельная пара транзакций.

**Валюты и точность.** ISO 4217 minor units: JPY 0, KWD/BHD/TND 3, большинство 2. Exponent — свойство
валюты, хранится в пакете `money`, в БД — `currency` у проводки. `int64` проверяйте на overflow; для
FX/процентов — `numeric`/`math/big`. Округление — half-even, один раз, в момент конвертации, с записью
курса в проводку. Источник: [ISO 4217](https://www.iso.org/iso-4217-currency-codes.html).

**Состояния и операции.** `pending → posted → settled`, терминалы `failed`/`reversed`. Chargeback,
refund, partial capture, hold — новые ledger-транзакции (`kind` + `ref_tx_id`), а не `UPDATE` исходной.
Компенсация ссылается на исходную транзакцию и имеет audit trail.

**Транзакции и блокировки.** `SERIALIZABLE` + retry `40001` или явные блокировки в детерминированном
порядке. `FOR UPDATE`/`FOR NO KEY UPDATE` — точечные; `SKIP LOCKED` — для очередей, не для денег.

**Идемпотентность.** `idempotency_keys` с TTL и `status in_progress/completed/failed`; replay возвращает
сохранённый `response_code` (`201`), `in_progress` → `409` + `Retry-After`; `transfers` — вечный журнал
без TTL.

**Сверка.** Ключ matching `(provider_ref, amount, currency)`; дубли, partial и tolerance — отдельные
проверки; расхождения — incident + suspense + ручная очередь, а не автопочинка.

**Аудит.** `audit_log` (кто/что/когда/`request_id`/версия кода) без PII; hash chain для tamper-evident;
retention по регуляторике.

**Проверь себя.** Какой код при дедлоке и что делать? Чем chargeback отличается от refund? Почему replay —
`201`? Что делает deferred trigger и что он не ловит?

**Источники:** [ISO 4217](https://www.iso.org/iso-4217-currency-codes.html),
[PostgreSQL: Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html),
[PostgreSQL: Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html),
[PostgreSQL: Error Codes](https://www.postgresql.org/docs/current/errcodes-appendix.html).

## 4. План реализации

### M0. Схема и инфраструктура — 6 ч

- [ ] PostgreSQL + Kafka + ClickHouse в compose.
- [ ] Миграции: accounts (chart of accounts), ledger_transactions, entries, transfers, idempotency_keys.
- [ ] Пакет `money`, тесты на переполнение, валюты и FX-округление.
- [ ] Deferred-триггеры: sum(entries)=0, balance=sum(entries), запрет UPDATE/DELETE проводок.

**Acceptance:** миграции с нуля; чекер находит искусственно сломанный баланс.

### M1. Счета и двойная запись — 8 ч

- [ ] Создание счёта, пополнение (из «внешнего» счёта), opening entry.
- [ ] Проводки с signed amount и валютой, транзакция.
- [ ] Запрет отрицательного баланса (check/conditional update).
- [ ] Trial balance query: сумма всех счетов = 0.
- [ ] Тест: после 1000 случайных операций инварианты держатся.

**Acceptance:** сумма всех проводок = 0; баланс сходится с проводками.

### M2. Переводы и идемпотентность — 10 ч

- [ ] `POST /transfers` с `Idempotency-Key`.
- [ ] `idempotency_keys` (unique + хеш тела); replay возвращает сохранённый код (201).
- [ ] Разный хеш с тем же ключом → 409; `in_progress` → 409 + `Retry-After`.
- [ ] Сохранение ответа для повтора; TTL и фоновая очистка ключей.
- [ ] Тест: 100 параллельных одинаковых запросов → один перевод.

**Acceptance:** повтор не создаёт дубль; конкурентные запросы не ломают баланс.

### M3. Изоляция и конкурентность — 8 ч

- [ ] Перевод под `SERIALIZABLE` + retry на `40001`.
- [ ] Детерминированный порядок блокировок.
- [ ] Advisory lock (`pg_advisory_xact_lock`) для бизнес-ключа; освобождается при commit/rollback.
- [ ] Тест на write skew: два перевода с разных счетов клиента нарушают суммарный лимит.
- [ ] Тест на дедлок и успешный retry.
- [ ] Метрика `transfer_retries_total`.

Основной путь — `SERIALIZABLE`; `FOR UPDATE` и advisory lock — альтернативы для сравнения в README.

**Acceptance:** под нагрузкой нет потерянных обновлений; при конфликте транзакция повторяется.

### M4. Антифрод и события — 8 ч

- [ ] Velocity-правила (Redis), порог суммы, риск-скор.
- [ ] Hold на ручную проверку (case management).
- [ ] Fallback: fail-closed с очередью; алерт при недоступности rule engine.
- [ ] Outbox → Kafka события `transfer.posted`.
- [ ] Идемпотентный консьюмер уведомлений.

**Acceptance:** серия быстрых переводов уходит в hold; событие публикуется атомарно с эффектом (outbox).

### M5. Сверка и аналитика — 8 ч

- [ ] Импорт settlement-файла провайдера (CSV/JSON).
- [ ] Matching по (provider_ref, amount, currency); отчёт: missing/extra/mismatch.
- [ ] ClickHouse-таблица с dedup по event_id и батчевая вставка.
- [ ] Audit log: кто, что, когда, `request_id`; без PII.
- [ ] Ежедневная job'а сверки + алерт.

**Acceptance:** искусственное расхождение попадает в отчёт, а не «исчезает»; по audit log можно восстановить
историю операции.

### M6. Тесты и документация — 8 ч

- [ ] Property-based тесты (testing/quick) на инварианты.
- [ ] Fuzz на парсер сумм/валют.
- [ ] Chaos: kill -9 в середине транзакции, проверка сходимости.
- [ ] README: архитектура, API, runbook инцидента.
- [ ] Mock-интервью: изоляция, идемпотентность, сверка.

**Acceptance:** после хаос-теста инварианты сходятся; runbook описывает действия при расхождении.

## 5. Definition of Done

- Деньги только в `int64` minor units; валюты не смешиваются без FX; курс фиксируется и округляется один раз.
- Инвариант `sum(entries)=0` и `balance=sum(entries)` проверяется deferred-триггером, а не только тестом.
- Проводки неизменяемы: trigger/privileges против `UPDATE`/`DELETE`; исправления — компенсации.
- `idempotency_keys` отделена от `transfers`; replay возвращает сохранённый `201`, `in_progress` → `409` + `Retry-After`.
- Chart of accounts (`account_type` + `kind`) и trial balance сходятся к нулю.
- Идемпотентность работает под конкурентной нагрузкой.
- `SERIALIZABLE` + retry; дедлоки обрабатываются.
- Сверка с провайдером даёт отчёт, а не молчаливое исправление.
- Аудит и логи содержат `request_id`, но не PII; критичные операции — hash chain.
- Есть property-based и chaos-тесты.

## 6. Self-review и вопросы на интервью

- Почему деньги не хранят в `float64`?
- Что такое double-entry и какие инварианты он даёт?
- Чем write skew отличается от lost update?
- Почему Repeatable Read в PostgreSQL не спасает от write skew?
- Что делать при `40001` и почему нельзя retry'ить всё подряд?
- Как избежать дедлоков при переводах?
- Как сделать перевод идемпотентным?
- Почему replay возвращает сохранённый код (`201`), а не `200`?
- Почему `transfers` и `idempotency_keys` разделены?
- Чем компенсация отличается от отката?
- Чем chargeback отличается от refund и partial capture от hold?
- Что делает deferred constraint trigger и что он не ловит?
- Как вы фиксируете FX-курс и почему округляете один раз?
- Как вы сверяете ledger с внешним провайдером?
- Что делать, если антифрод недоступен?

## 7. Источники

- [PostgreSQL: Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
- [PostgreSQL: Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html)
- [PostgreSQL: CREATE TRIGGER](https://www.postgresql.org/docs/current/sql-createtrigger.html) — constraint trigger и `DEFERRABLE INITIALLY DEFERRED`
- [PostgreSQL: Error Codes](https://www.postgresql.org/docs/current/errcodes-appendix.html)
- [ISO 4217](https://www.iso.org/iso-4217-currency-codes.html) — коды валют и minor units
- [RFC 9110: 409 Conflict и Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html) — семантика кодов при повторе
- [IETF: Idempotency-Key (draft)](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/)
- [ClickHouse Docs](https://clickhouse.com/docs)
- [Designing Data-Intensive Applications](https://dataintensive.net/) — главы про транзакции и консистентность.
- [Go: math/big](https://pkg.go.dev/math/big) — если нужна десятичная арифметика.

## 8. Что дальше

- **Вы уже умеете:** держать деньги в целых minor units, доказывать `sum(entries)=0` deferred-триггером,
  а не надеждой, повторять транзакцию на `40001`, делать перевод идемпотентным через `idempotency_keys`,
  различать компенсацию и откат и сверять ledger с выпиской провайдера.
- **Откуда вы пришли:** глава 03 дала контракты, деплой и наблюдаемость. Для Ledger она не обязательна —
  достаточно 01–02; из 03 пригодятся дисциплина контрактов и `request_id`, а Kubernetes и Helm подождут
  до главы 06. Четыре главы назад та же ошибка стоила перезапуска сервиса, здесь она стоит денег.
- **Глава 05 добавляет:** измерение и оптимизацию TaskFlow — бенчмарки, pprof, k6, SLO и OTel. Это не
  продолжение Ledger: Beacon работает с сервисом главы 01.
- **Возьмите с собой:** PostgreSQL-навыки (изоляция, блокировки, deferred constraint), дисциплину тестов,
  Docker/compose и привычку фиксировать инвариант в схеме, а не только в голове проверяющего.
- **Не переносите:** ledger-схему, антифрод, сверку и ClickHouse-витрину. В главе 05 они не нужны и уводят
  от темы — производительности.
- **Почему это логично:** Ledger научил доказывать финансовую корректность, но в нём слишком много внешних
  зависимостей для чистых экспериментов с pprof. Beacon возвращается к TaskFlow, чтобы отделить
  производительность от денег: сначала baseline, потом узкое место, потом отчёт «до/после». Если TaskFlow
  не сохранился, возьмите минимальный API из главы 01.
- **Если вы шли маршрутом «База»** (00 → 01 → IX → 04 → 05), для M4 нужна Kafka: прочитайте §3.3 главы 02
  или упростите M4 до outbox-таблицы и релея без брокера — инвариант «событие пишется в той же транзакции»
  от этого не меняется.
- **Проверьте перед стартом:** `docker compose up -d` в TaskFlow, зелёный `go test -race ./...`,
  установленные `k6` (или `hey`) и `go tool pprof`.
