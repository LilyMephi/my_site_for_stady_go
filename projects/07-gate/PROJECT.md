# Проект 07 — Gate: TLS/PKI и highload gateway

> Часть курса «Middle Go». Миссия: [MISSION.md](../../MISSION.md).
> Брифинг: [урок 0007](../../lessons/0007-project-gate.html).
> **Уровень:** middle+ · **Время:** 50–60 ч · **Предпосылки:** проект 01 (HTTP), базовый Linux, Docker.

## Содержание

- [1. Цель и контекст рынка](#1-цель-и-контекст-рынка)
- [2. Что вы освоите](#2-что-вы-освоите)
- [3. Теория](#3-теория)
  - [3.1. TLS: handshake и сертификаты](#31-tls-handshake-и-сертификаты)
  - [3.2. PKI и mTLS](#32-pki-и-mtls)
  - [3.3. crypto/tls в Go](#33-cryptotls-в-go)
  - [3.4. Reverse proxy](#34-reverse-proxy)
  - [3.5. Rate limiting и защита](#35-rate-limiting-и-защита)
  - [3.6. Отказоустойчивость и пулы соединений](#36-отказоустойчивость-и-пулы-соединений)
  - [3.7. Graceful reload и Linux-эксплуатация](#37-graceful-reload-и-linux-эксплуатация)
  - [3.8. eBPF: обзор и границы](#38-ebpf-обзор-и-границы)
  - [3.9. Архитектура, trade-offs, ошибки](#39-архитектура-trade-offs-ошибки)
- [4. План реализации](#4-план-реализации)
- [5. Definition of Done](#5-definition-of-done)
- [6. Self-review и вопросы на интервью](#6-self-review-и-вопросы-на-интервью)
- [7. Источники](#7-источники)

## 1. Цель и контекст рынка

Построить **Gate** — TLS-терминирующий reverse proxy: SNI-роутинг, mTLS, rate limiting, circuit breaker,
hot reload конфигурации и сертификатов, метрики и трейсы. Опционально — eBPF-наблюдаемость.

Зачем это рынку: сетевой/системный Go — ниша с высокой ценой (Cloudflare, PKI, высоконагруженные прокси;
в РФ — TLS/ГОСТ, «Гарда», НЛМК). Это также лучший способ понять, что происходит «под капотом» HTTPS, чем
отличается mTLS и почему прокси — не просто `httputil.ReverseProxy` в три строки.

**Главный win:** вы можете развернуть gateway с собственным CA, объяснить TLS handshake по шагам и показать
нагрузочный тест с p99.

## 2. Что вы освоите

| Тема | Теория | Практика | Доказательство |
|---|---|---|---|
| TLS | §3.1 | termination, SNI, HTTP/2 | `internal/tls` |
| PKI/mTLS | §3.2 | CA, leaf, rotation | `pki/` |
| crypto/tls | §3.3 | `GetCertificate`, `ClientAuth` | `tls.go` |
| Reverse proxy | §3.4 | `Rewrite`, Transport, WS | `internal/proxy` |
| Rate limit | §3.5 | token bucket, Redis Lua | `internal/limit` |
| Resilience | §3.6 | circuit breaker, pooling | `internal/upstream` |
| Reload | §3.7 | SIGHUP, atomic config | `main.go` |
| Linux | §3.7 | `ss`, `tcpdump`, `strace` | runbook |
| eBPF | §3.8 | обзор, опционально | `ebpf/` |

## 3. Теория

> **Веб-версия этого раздела:** [theory.html](./theory.html) — с навигацией, подсветкой кода
> и кнопкой «скопировать код». Markdown ниже остаётся каноническим исходником.

### 3.1. TLS: handshake и сертификаты

TLS 1.3 handshake (упрощённо):

1. ClientHello: версии, cipher suites, SNI, ALPN, key share.
2. ServerHello: выбранная версия/cipher, key share.
3. Сертификат сервера и доказательство владения ключом.
4. Проверка цепочки до доверенного CA, срока и SAN. Revocation TLS handshake не проверяет — в Go её нужно
   реализовать отдельно (см. §3.2).
5. Установка сессионных ключей, encrypted application data.

Ключевые понятия:

- **Certificate** — публичный ключ + identity + подпись CA.
- **Chain** — leaf → intermediate → root. Сервер должен отдавать всю цепочку, кроме root.
- **SAN** — список доменов/IP, для которых сертификат валиден. CN устарел.
- **SNI** — клиент сообщает домен в ClientHello; сервер выбирает сертификат. Один IP — много доменов.
- **ALPN** — согласование протокола (`h2`, `http/1.1`).
- **Session resumption / 0-RTT** — ускорение повторных соединений; 0-RTT имеет риски replay, не для
  неидемпотентных запросов.

### 3.2. PKI и mTLS

Своя PKI для курса:

```
root CA (offline, 10 лет)
  └── intermediate CA (online, 1–3 года)
        ├── server leaf: gateway.local (90 дней)
        └── client leaf: service-a (90 дней)
```

- **CSR** — запрос на сертификат с публичным ключом и identity.
- **Rotation** — короткоживущие leaf-сертификаты, автоматическое обновление (ACME, cert-manager, step-ca).
- **Revocation** — CRL или OCSP; в mTLS проверяйте, иначе украденный клиентский сертификат живёт до истечения.
  Go не делает этого сам: нужен `VerifyConnection`/`VerifyPeerCertificate` с `x509.ParseRevocationList` или
  короткоживущие сертификаты (90 дней) с автоматической ротацией.
- **mTLS** — сервер требует клиентский сертификат (`ClientAuth: RequireAndVerifyClientCert`) и проверяет
  цепочку. Это аутентификация сервиса, но не авторизация: RBAC по identity — отдельно.
- **Private key** — никогда в git; права `0600`, желательно HSM/KMS для прода.

### 3.3. crypto/tls в Go

```go
cfg := &tls.Config{
    MinVersion: tls.VersionTLS12, // TLS 1.3 предпочтительнее
    GetCertificate: func(hello *tls.ClientHelloInfo) (*tls.Certificate, error) {
        return certStore.Get(hello.ServerName)
    },
    ClientAuth: tls.RequireAndVerifyClientCert,
    ClientCAs:  clientCAPool,
    NextProtos: []string{"h2", "http/1.1"},
}
```

- `GetCertificate` может вызываться на каждый handshake — держите сертификаты в памяти, обновляйте атомарно.
- `GetConfigForClient` позволяет менять конфиг по SNI (например, разные mTLS-политики).
- `VerifyPeerCertificate` — дополнительная проверка (pin, allowlist), но не отменяйте стандартную.
- Не ставьте `InsecureSkipVerify: true` в проде. Для тестов — отдельный флаг.
- HTTP/2 включается автоматически при `NextProtos` и `ListenAndServeTLS`; за прокси — `h2c` только внутри
  доверенной сети.

### 3.4. Reverse proxy

```go
proxy := &httputil.ReverseProxy{
    Rewrite: func(r *httputil.ProxyRequest) {
        r.SetURL(target)
        r.SetXForwarded()
        r.Out.Host = target.Host
    },
    Transport: &http.Transport{
        MaxIdleConns:        1000,
        MaxIdleConnsPerHost: 100,
        IdleConnTimeout:     90 * time.Second,
        ResponseHeaderTimeout: 30 * time.Second,
    },
    FlushInterval: 100 * time.Millisecond,
    ErrorHandler: func(w http.ResponseWriter, r *http.Request, err error) {
        http.Error(w, "bad gateway", http.StatusBadGateway)
    },
}
```

Важно:

- `Rewrite` (Go 1.20+) вместо устаревшего `Director`; не теряйте path/query.
- `FlushInterval` для streaming/SSE; `-1` — flush после каждого write.
- WebSocket требует hijack; стандартный ReverseProxy умеет, но проверьте таймауты.
- Ограничивайте тело (`MaxBytesReader`), заголовки, время чтения.
- Не доверяйте `X-Forwarded-For` от клиента: очищайте и заполняйте сами.
- Таймауты транспорта обязательны, иначе медленный upstream держит соединение.

### 3.5. Rate limiting и защита

- **Token bucket** — средняя скорость + burst. В одном процессе — `x/time/rate`.
- **Fixed window** в Redis — `INCR` + `EXPIRE` (EXPIRE ставьте только при создании ключа, иначе окно
  сдвигается). Это не token bucket, а более грубый счётчик.
- **Distributed token bucket** — Redis + Lua: в hash храните `{tokens, timestamp}` и атомарно пересчитывайте
  токены. Ключ — IP/user/route.
- **Sliding window** — точнее, дороже; для API-лимитов часто достаточно token bucket.
- **429** + `Retry-After` + `X-RateLimit-*`.
- **Защита**: лимит заголовков, лимит тела, таймауты, запрет опасных методов на публичных маршрутах,
  HSTS, security headers, защита от request smuggling (не принимайте запросы с одновременно
  `Content-Length` и `Transfer-Encoding`; `net/http` уже отклоняет такие).
- **DDoS** — rate limit не спасёт от объёмной атаки; нужен upstream-фильтр/CDN.

### 3.6. Отказоустойчивость и пулы соединений

- **Circuit breaker**: closed → open после N ошибок → half-open с пробным запросом. Не путайте с retry.
- **Retry budget**: ограничьте долю retry, иначе шторм.
- **Hedged requests**: второй запрос через p95; добавляет нагрузку пропорционально доле медленных запросов,
  только для идемпотентных.
- **Connection pooling**: `MaxIdleConnsPerHost` под нагрузку; слишком мало — новые TCP/TLS handshake,
  слишком много — память и файловые дескрипторы.
- **Keep-alive** и `IdleConnTimeout` должны быть согласованы с upstream.
- **Load shedding**: при перегрузке быстро отдавать 503/429, а не копить очередь.

### 3.7. Graceful reload и Linux-эксплуатация

Hot reload:

- **Сертификаты**: `GetCertificate` читает из atomic pointer; watcher обновляет при изменении файлов.
- **Конфиг**: парсите новый конфиг, валидируйте, затем атомарно подменяйте указатель. Ошибка — оставить старый.
- **SIGHUP**: триггер reload, не рестарт процесса.
- **SO_REUSEPORT** / systemd socket activation — альтернатива для zero-downtime смены бинарника.
- **Graceful shutdown**: перестать принимать, дождаться in-flight, закрыть пулы.

Linux-инструменты:

```bash
ss -s                       # сводка сокетов
ss -lntp                    # слушающие порты
tcpdump -i any -nn port 443 # трафик
strace -p <pid> -f -e trace=network
lsof -p <pid> | wc -l       # файловые дескрипторы
ulimit -n                   # лимит
sysctl net.core.somaxconn   # очередь accept
```

Частые прод-проблемы: `too many open files`, `connection reset by peer`, `i/o timeout`, `no route to host`.
Runbook должен объяснять, что смотреть в каждом случае.

### 3.8. eBPF: обзор и границы

eBPF позволяет запускать программы в ядре на события (kprobe, tracepoint, XDP) без модулей ядра. На Go —
`cilium/ebpf`. Применения: latency-трейсинг syscall'ов, счётчики по соединениям, XDP-фильтрация.

Ограничения: 4.19+ для базовых kprobe-программ, 5.2+ для CO-RE/BTF; права root/CAP_BPF, сложная отладка. В курсе —
опциональный трек: посчитать latency `accept`/`read` или drops. Не тащите eBPF в MVP gateway.

### 3.9. Архитектура, trade-offs, ошибки

```
client ──TLS──► Gate (SNI, mTLS, rate limit)
                  │
                  ├── upstream A (HTTP/2)
                  ├── upstream B
                  └── metrics/traces
```

| Решение | Плюсы | Минусы | Когда |
|---|---|---|---|
| Go ReverseProxy | контроль, просто | меньше фич | свой gateway |
| Envoy/Nginx | проверено, фичи | конфиг, зависимость | прод |
| mTLS | сильная аутентификация | ротация сертификатов | service-to-service |
| JWT | проще | revocation, секреты | внешний API |
| Redis rate limit | общий на кластер | сеть, атомарность | несколько инстансов |
| eBPF | глубокая наблюдаемость | сложность, права | ниша |

Частые ошибки:

- `InsecureSkipVerify: true`.
- Сервер отдаёт только leaf без intermediate → клиенты не строят цепочку.
- `ClientAuth` без проверки revocation.
- Сертификаты читаются с диска на каждый handshake.
- Нет таймаутов транспорта → медленный upstream вешает gateway.
- Доверие `X-Forwarded-For` от клиента.
- Rate limit в памяти при нескольких репликах.
- Reload через рестарт → обрыв соединений.
- Нет лимита тела/заголовков → memory exhaustion.

## 4. План реализации

### M0. HTTP-proxy — 6 ч

- [ ] Конфиг из YAML/env, роутинг по host/path.
- [ ] `httputil.ReverseProxy`, таймауты, лимит тела.
- [ ] WebSocket upgrade (hijack) + таймауты.
- [ ] Access-логи, request ID.
- [ ] Health/readiness.

**Acceptance:** проксирует два upstream'а; при недоступном upstream — 502 за timeout, а не зависание.

### M1. TLS и PKI — 8 ч

- [ ] Свой CA (step-ca или openssl-скрипт), server/client сертификаты.
- [ ] TLS termination, SNI-роутинг, HTTP/2.
- [ ] mTLS на отдельном listener'е или SNI через `GetConfigForClient`; для route-level — `RequestClientCert`
  и проверка `r.TLS.PeerCertificates` в handler'е.
- [ ] Проверка цепочки и срока; тест с истёкшим сертификатом.
- [ ] Проверка revocation через `VerifyConnection` + CRL или короткоживущие сертификаты.

**Acceptance:** `curl --cacert` работает; без клиентского сертификата handshake завершается TLS alert
(`curl` exit 35/56). HTTP 400 возможен только при `RequestClientCert` + проверке в handler'е.

### M2. Rate limit и resilience — 10 ч

- [ ] Token bucket на маршрут/IP.
- [ ] Redis Lua для кластера.
- [ ] Circuit breaker на upstream.
- [ ] Retry budget, load shedding.
- [ ] 429 с `Retry-After`.

**Acceptance:** при 2x лимите — 429; упавший upstream открывает breaker и восстанавливается после half-open.

### M3. Graceful reload и Linux — 8 ч

- [ ] SIGHUP: перечитать конфиг и сертификаты атомарно.
- [ ] Ошибка конфига не роняет процесс.
- [ ] systemd unit, `ulimit`, `Restart=on-failure`.
- [ ] Runbook: `ss`, `tcpdump`, `strace`, file descriptors.

**Acceptance:** reload без обрыва in-flight запросов; невалидный конфиг оставляет старый.

### M4. Observability — 8 ч

- [ ] Метрики: RPS, latency, 4xx/5xx, upstream errors, handshake errors.
- [ ] Трейсы: span на прокси и upstream.
- [ ] pprof за auth.
- [ ] Дашборд.

**Acceptance:** по метрикам видно, какой upstream деградирует; трейс показывает обе стороны.

### M5. Security и нагрузка — 10 ч

- [ ] Security headers, HSTS, лимиты заголовков.
- [ ] Проверка на request smuggling.
- [ ] k6: 5k RPS, p99; TLS handshake benchmark. Цель зависит от железа — зафиксируйте baseline.
- [ ] Тест с 10k idle connections.
- [ ] Опционально: eBPF-трейс `accept`/`read` или счётчик drops.

**Acceptance:** p99 стабилен на 5k RPS (цель — < 100 мс на вашем железе); нет роста памяти и файловых
дескрипторов.

### M6. Документация — 7 ч

- [ ] PKI runbook: выпуск, ротация, отзыв.
- [ ] Incident runbook: 502, handshake failure, file descriptors.
- [ ] Архитектура и trade-offs.
- [ ] Mock-интервью.

**Acceptance:** ротация сертификата по runbook занимает < 15 минут без простоя.

## 5. Definition of Done

- TLS 1.2+ (предпочтительно 1.3), корректная цепочка, SNI, HTTP/2.
- mTLS проверяет клиентскую цепочку и срок.
- Rate limit работает в кластере (Redis), 429 с `Retry-After`.
- Circuit breaker и таймауты не дают каскадного отказа.
- Hot reload конфига и сертификатов без обрыва соединений.
- Метрики и трейсы покрывают handshake и upstream.
- Нагрузочный тест 5k RPS с p99 на вашем железе и отсутствием утечек.
- Runbook описывает ротацию и три инцидента.

## 6. Self-review и вопросы на интервью

- Что происходит в TLS 1.3 handshake по шагам?
- Чем SNI помогает хостить много доменов?
- Зачем intermediate CA и что сервер отдаёт клиенту?
- Чем mTLS отличается от JWT и когда что выбирать?
- Как организовать ротацию сертификатов без простоя?
- Почему `InsecureSkipVerify` опасен?
- Как работает `httputil.ReverseProxy` и что делает `Rewrite`?
- Как ограничить rate limit в кластере?
- Чем circuit breaker отличается от retry?
- Что смотреть, если gateway упёрся в file descriptors?

## 7. Источники

- [Package `crypto/tls`](https://pkg.go.dev/crypto/tls)
- [Package `crypto/x509`](https://pkg.go.dev/crypto/x509)
- [Package `net/http/httputil`](https://pkg.go.dev/net/http/httputil#ReverseProxy)
- [Cloudflare Blog: TLS/PKI](https://blog.cloudflare.com/)
- [OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x11-t10/)
- [cilium/ebpf](https://github.com/cilium/ebpf)
- [RFC 8446: TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446)
- [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
