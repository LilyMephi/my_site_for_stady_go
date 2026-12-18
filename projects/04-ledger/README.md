# Ledger

Fintech core: accounts, transfers, double-entry, idempotency, antifraud, reconciliation, and analytics in ClickHouse.

## Running

```bash
make up
make migrate
make run
make demo-transfer
make verify        # check invariants
```

## Documentation

- **[PROJECT.md](./PROJECT.md)** — theory of money, isolation, idempotency, and the milestone plan.
- **[theory.html](./theory.html)** — the same theory as a standalone site: navigation, code highlighting, "copy code" button.
- [Project briefing](../../lessons/0004-project-ledger.html) — lesson with a quiz.
- [Glossary](../../reference/glossary.html) — write skew, outbox, idempotency.

## Stack

Go · PostgreSQL (SERIALIZABLE) · Kafka · Redis · ClickHouse · rapid (property-based) · Docker.

## Status

- [ ] M0. Schema and infrastructure
- [ ] M1. Accounts and double-entry
- [ ] M2. Transfers and idempotency
- [ ] M3. Isolation and concurrency
- [ ] M4. Antifraud and events
- [ ] M5. Reconciliation and analytics
- [ ] M6. Tests and documentation

## Definition of Done

The invariants `sum(entries)=0` and `balance=sum(entries)` hold under load and after a chaos test; a repeated
transfer does not create a duplicate; discrepancies with the provider make it into the report. The full checklist is in
[PROJECT.md §5](./PROJECT.md#5-definition-of-done).
