# Research: финтех, ledger и сверка

**Дата:** 08.12.2026
**Проекты:** 04 (Ledger)
**Статус:** draft

## Вопросы

1. Как представлять деньги и валюты без ошибок округления?
2. Какие инварианты double-entry нужно проверять?
3. Как устроены счета, проводки и закрытие периода?
4. Какие транзакционные гарантии нужны для переводов?
5. Как делать сверку, компенсации и антифрод?

## Факты

- ISO 4217 задаёт не только коды, но и **minor unit** (exponent): у JPY 0 знаков, у KWD/BHD/TND 3,
  у большинства — 2. Правило «всегда 2 знака» — упрощение.
  Источник: [ISO 4217](https://www.iso.org/iso-4217-currency-codes.html).
- `int64` minor units подходит для сумм, но нужна проверка переполнения при сложении/умножении;
  для FX/процентов используйте `numeric`/`math/big` и явную политику округления.
- Double-entry: каждая транзакция имеет равные дебет и кредит; сумма проводок по транзакции = 0.
  Проводки неизменяемы; исправление — компенсирующая транзакция.
- Chart of accounts: типы счетов (asset/liability/equity/revenue/expense), normal balance,
  trial balance. Без этого «баланс» — просто число.
- Suspense account — временный счёт для невыясненных сумм; не «место, где можно оставить мусор».
- Chargeback/refund/partial capture — отдельные состояния и проводки, а не `UPDATE` исходной.
- PostgreSQL: `SERIALIZABLE` использует SSI и `40001`; retry — всей транзакции. `FOR UPDATE`/
  `FOR NO KEY UPDATE` — точечные блокировки; `23P01` — exclusion constraint; `40P01` — deadlock;
  `23505` — unique violation.
  Источник: [Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html),
  [Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html).
- Идемпотентность: уникальный ключ `(client_id, idempotency_key)` + хеш тела + сохранённый ответ;
  конкурентные запросы сериализуются уникальным индексом; TTL обязателен.
- Сверка: сравнение ledger с выпиской провайдера по `(provider_ref, amount, currency)`; расхождения
  не «чинятся» автоматически, а попадают в отчёт/incident.
- Аудит: кто/что/когда/request_id/версия кода; tamper-evident log (hash chain) для критичных операций;
  retention определяется регуляторикой; PII маскируется.
- PCI DSS — для карточных данных; PSD2/SCA — для платежей в ЕС; AML/KYC — отдельный контур.
  Источники: [PCI DSS](https://www.pcisecuritystandards.org/), [PSD2](https://www.eba.europa.eu/regulation-and-policy/payment-services-and-electronic-money/revised-payment-services-directive-psd2).

## Mental models

- **Деньги — это тип, а не число.** Валюта, minor unit и округление — часть значения.
- **Ledger — источник истины, баланс — производная.** Кэшированный баланс можно пересчитать.
- **Ошибка не исправляется `UPDATE`.** Она исправляется компенсацией и аудитом.
- **Сверка — детектор, а не автопочинка.** Расхождение — инцидент, а не routine.

## Следствия для 04

- Уточнить ISO 4217: не все валюты имеют 2 знака.
- Добавить проверку overflow и `numeric` для FX.
- Добавить chart of accounts, normal balance, trial balance, suspense.
- Добавить chargeback/refund/partial capture.
- Добавить SSI/`40001`, lock-моды, `23P01`/`40P01`/`23505`.
- Добавить конкурентную идемпотентность и TTL.
- Добавить tamper-evident audit и retention.

## Заблуждения

- «Все валюты имеют 2 знака после запятой». Нет.
- «Double-entry — это просто два UPDATE». Нет, это инвариант и неизменяемые проводки.
- «Можно исправить баланс UPDATE'ом». Нет, только компенсацией.
- «Сверка автоматически чинит расхождения». Нет, это incident.
- «Антифрод можно держать в критическом пути без fallback». Нет.

## Источники

- [ISO 4217](https://www.iso.org/iso-4217-currency-codes.html)
- [PostgreSQL: Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
- [PostgreSQL: Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html)
- [PCI DSS](https://www.pcisecuritystandards.org/)
- [PSD2](https://www.eba.europa.eu/regulation-and-policy/payment-services-and-electronic-money/revised-payment-services-directive-psd2)
