# Gate

TLS-терминирующий reverse proxy: SNI, mTLS, rate limiting, circuit breaker, hot reload и наблюдаемость.

## Запуск

```bash
make pki           # создать CA и сертификаты
make run           # gateway на :8443
curl --cacert pki/ca.crt https://gateway.local:8443/healthz
make loadtest      # k6
```

## Документация

- **[PROJECT.md](./PROJECT.md)** — теория TLS/PKI, reverse proxy, rate limit и план по milestone'ам.
- **[theory.html](./theory.html)** — та же теория в виде отдельного сайта: навигация, подсветка кода, кнопка «скопировать код».
- [Брифинг проекта](../../lessons/0007-project-gate.html) — урок с quiz.
- [Словарь](../../reference/glossary.html) — mTLS и другие термины.

## Стек

Go · crypto/tls · crypto/x509 · httputil.ReverseProxy · Redis · Prometheus · OpenTelemetry · k6 · Linux.

## Статус

- [ ] M0. HTTP-proxy
- [ ] M1. TLS и PKI
- [ ] M2. Rate limit и resilience
- [ ] M3. Graceful reload и Linux
- [ ] M4. Observability
- [ ] M5. Security и нагрузка
- [ ] M6. Документация

## Definition of Done

TLS 1.3, SNI, mTLS с проверкой цепочки; rate limit в кластере; hot reload без обрыва; 5k RPS с p99; runbook
ротации. Полный чек-лист — в [PROJECT.md §5](./PROJECT.md#5-definition-of-done).
