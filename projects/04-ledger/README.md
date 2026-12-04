# Ledger

Финтех-ядро: счета, переводы, double-entry, идемпотентность, антифрод, сверка и аналитика в ClickHouse.

## Запуск

```bash
make up
make migrate
make run
make demo-transfer
make verify        # проверить инварианты
```

## Документация

- **[PROJECT.md](./PROJECT.md)** — теория денег, изоляции, идемпотентности и план по milestone'ам.
- **[theory.html](./theory.html)** — та же теория в виде отдельного сайта: навигация, подсветка кода, кнопка «скопировать код».
- [Брифинг проекта](../../lessons/0004-project-ledger.html) — урок с quiz.
- [Словарь](../../reference/glossary.html) — write skew, outbox, идемпотентность.

## Стек

Go · PostgreSQL (SERIALIZABLE) · Kafka · Redis · ClickHouse · rapid (property-based) · Docker.

## Статус

- [ ] M0. Схема и инфраструктура
- [ ] M1. Счета и двойная запись
- [ ] M2. Переводы и идемпотентность
- [ ] M3. Изоляция и конкурентность
- [ ] M4. Антифрод и события
- [ ] M5. Сверка и аналитика
- [ ] M6. Тесты и документация

## Definition of Done

Инварианты `sum(entries)=0` и `balance=sum(entries)` держатся под нагрузкой и после chaos-теста; повторный
перевод не создаёт дубль; расхождения с провайдером попадают в отчёт. Полный чек-лист — в
[PROJECT.md §5](./PROJECT.md#5-definition-of-done).
