# Research: fintech, ledger, and reconciliation

**Date:** 08.12.2026
**Projects:** 04 (Ledger)
**Status:** draft

## Questions

1. How do you represent money and currencies without rounding errors?
2. Which double-entry invariants must be checked?
3. How are accounts, entries, and period closing structured?
4. Which transactional guarantees are needed for transfers?
5. How do you do reconciliation, compensations, and anti-fraud?

## Facts

- ISO 4217 defines not only codes but also the **minor unit** (exponent): JPY has 0 decimal places, KWD/BHD/TND have 3,
  most currencies have 2. The "always 2 decimal places" rule is a simplification.
  Source: [ISO 4217](https://www.iso.org/iso-4217-currency-codes.html).
- `int64` minor units work for amounts, but you need overflow checks when adding/multiplying;
  for FX/interest use `numeric`/`math/big` and an explicit rounding policy.
- Double-entry: every transaction has equal debit and credit; the sum of entries per transaction = 0.
  Entries are immutable; a correction is a compensating transaction.
- Chart of accounts: account types (asset/liability/equity/revenue/expense), normal balance,
  trial balance. Without this, "balance" is just a number.
- A suspense account is a temporary account for unresolved amounts; not "a place where you can leave garbage".
- Chargeback/refund/partial capture are separate states and entries, not an `UPDATE` of the original.
- PostgreSQL: `SERIALIZABLE` uses SSI and `40001`; retry the whole transaction. `FOR UPDATE`/
  `FOR NO KEY UPDATE` are targeted locks; `23P01` is an exclusion constraint; `40P01` is a deadlock;
  `23505` is a unique violation.
  Source: [Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html),
  [Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html).
- Idempotency: a unique key `(client_id, idempotency_key)` + body hash + saved response;
  concurrent requests are serialized by a unique index; a TTL is mandatory.
- Reconciliation: comparing the ledger with the provider's statement by `(provider_ref, amount, currency)`; discrepancies
  aren't "fixed" automatically but go into a report/incident.
- Audit: who/what/when/request_id/code version; a tamper-evident log (hash chain) for critical operations;
  retention is defined by regulation; PII is masked.
- PCI DSS is for card data; PSD2/SCA is for payments in the EU; AML/KYC is a separate loop.
  Sources: [PCI DSS](https://www.pcisecuritystandards.org/), [PSD2](https://www.eba.europa.eu/regulation-and-policy/payment-services-and-electronic-money/revised-payment-services-directive-psd2).

## Mental models

- **Money is a type, not a number.** Currency, minor unit, and rounding are part of the value.
- **The ledger is the source of truth, the balance is derived.** A cached balance can be recomputed.
- **An error isn't fixed with `UPDATE`.** It's fixed with a compensation and an audit.
- **Reconciliation is a detector, not auto-repair.** A discrepancy is an incident, not routine.

## Implications for 04

- Clarify ISO 4217: not all currencies have 2 decimal places.
- Add overflow checks and `numeric` for FX.
- Add chart of accounts, normal balance, trial balance, suspense.
- Add chargeback/refund/partial capture.
- Add SSI/`40001`, lock modes, `23P01`/`40P01`/`23505`.
- Add concurrent idempotency and TTL.
- Add tamper-evident audit and retention.

## Misconceptions

- "All currencies have 2 decimal places." No.
- "Double-entry is just two UPDATEs." No, it's an invariant and immutable entries.
- "You can fix a balance with an UPDATE." No, only with a compensation.
- "Reconciliation automatically fixes discrepancies." No, it's an incident.
- "Anti-fraud can be kept on the critical path without a fallback." No.

## Sources

- [ISO 4217](https://www.iso.org/iso-4217-currency-codes.html)
- [PostgreSQL: Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
- [PostgreSQL: Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html)
- [PCI DSS](https://www.pcisecuritystandards.org/)
- [PSD2](https://www.eba.europa.eu/regulation-and-policy/payment-services-and-electronic-money/revised-payment-services-directive-psd2)
