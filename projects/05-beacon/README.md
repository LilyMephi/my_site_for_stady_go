# Beacon

Лаборатория производительности и наблюдаемости: baseline, pprof, бенчмарки, метрики, трейсы, SLO и нагрузочные
тесты на сервисе из проекта 01.

## Запуск

```bash
make up            # сервис + Prometheus + Grafana + Jaeger
make baseline      # k6, записать baseline
make profile-cpu   # снять 30-секундный CPU-профиль
make bench         # микробенчмарки
```

## Документация

- **[PROJECT.md](./PROJECT.md)** — теория pprof, аллокаций, GC, SLO и план по milestone'ам.
- **[theory.html](./theory.html)** — та же теория в виде отдельного сайта: навигация, подсветка кода, кнопка «скопировать код».
- [Брифинг проекта](../../lessons/0005-project-beacon.html) — урок с quiz.
- [Шпаргалка](../../reference/go-cheatsheet.html) — команды pprof и тестов.

## Стек

Go · pprof · benchstat · k6 · Prometheus · Grafana · OpenTelemetry · Jaeger · Docker.

## Статус

- [ ] M0. Baseline
- [ ] M1. Метрики и SLO
- [ ] M2. Профилирование
- [ ] M3. Оптимизация
- [ ] M4. Трейсы и логи
- [ ] M5. Нагрузка и soak
- [ ] M6. Отчёт и защита

## Definition of Done

Есть baseline и повторяемый k6-сценарий; оптимизация доказана `benchstat` и графиком p99; soak-тест не
показывает утечек; отчёт содержит «до/после». Полный чек-лист — в
[PROJECT.md §5](./PROJECT.md#5-definition-of-done).
