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
  - [3.10. TLS/PKI: версии, отзыв и проверка](#310-tlspki-версии-отзыв-и-проверка)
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
> и печатной вёрсткой. Markdown ниже остаётся каноническим исходником.

### 3.1. TLS: handshake и сертификаты

**Зачем это знать.** Gate терминирует TLS и проксирует трафик. Ошибка в цепочке, SAN или версии
TLS выглядит как «curl не работает», а причина — в конфиге.

**Mental model.** TLS аутентифицирует канал и договаривается о ключах. Сертификат — identity + ключ +
подпись; цепочка — leaf → intermediate → root; SAN — список доменов/IP.

TLS 1.3 handshake (упрощённо):

1. ClientHello: версии, cipher suites, SNI, ALPN, key share.
2. ServerHello: выбранная версия/cipher, key share.
3. Сертификат сервера и доказательство владения ключом.
4. Проверка цепочки до доверенного CA, срока и SAN. Revocation handshake не проверяет — в Go
   её нужно реализовать отдельно.
5. Установка сессионных ключей, encrypted application data.

**Ключевые понятия.**

- **Certificate** — публичный ключ + identity + подпись CA.
- **Chain** — leaf → intermediate → root. Сервер отдаёт всю цепочку, кроме root.
- **SAN** — список доменов/IP; CN устарел.
- **SNI** — клиент сообщает домен в ClientHello; сервер выбирает сертификат.
- **ALPN** — согласование протокола (`h2`, `http/1.1`).
- **0-RTT** — ускоряет повторное соединение, но допускает replay; не для неидемпотентных запросов.

**Failure modes.**

- Сервер отдаёт только leaf — клиент не строит цепочку.
- SAN не совпадает с доменом.
- `MinVersion` ниже TLS 1.2.
- 0-RTT для платежей — replay.

**Проверь себя.** Что проверяет handshake? Зачем intermediate? Чем SAN отличается от CN? Почему
0-RTT опасен?

**Источники:** [RFC 8446](https://www.rfc-editor.org/rfc/rfc8446.html),
[RFC 5280](https://www.rfc-editor.org/rfc/rfc5280).

### 3.2. PKI и mTLS

**Зачем это знать.** mTLS — аутентификация сервиса, но не авторизация. Без ротации и revocation
украденный сертификат живёт до истечения.

**Mental model.** PKI — иерархия доверия. Root CA offline, intermediate online, leaf короткоживущий.
mTLS требует клиентский сертификат; RBAC/OPA решают, что можно.

```text
root CA (offline, 10 лет)
  └── intermediate CA (online, 1–3 года)
        ├── server leaf: gateway.local (90 дней)
        └── client leaf: service-a (90 дней)
```

- **CSR** — запрос на сертификат с публичным ключом и identity.
- **Rotation** — короткоживущие leaf, автоматическое обновление (ACME, cert-manager, step-ca).
- **Revocation** — CRL/OCSP; в mTLS проверяйте, иначе украденный клиентский сертификат живёт.
  Go не делает этого сам: `VerifyConnection`/`VerifyPeerCertificate` + `x509.ParseRevocationList`
  или короткоживущие сертификаты.
- **mTLS** — `ClientAuth: RequireAndVerifyClientCert`; это аутентификация, не авторизация.
- **Private key** — никогда в git; `0600`, HSM/KMS для прода.
- **SPIFFE/SPIRE** — workload identity; **CT** — публичные логи; **OCSP stapling** — меньше latency;
  **ECH** — скрывает SNI.

**Failure modes.**

- `ClientAuth` без revocation.
- Приватный ключ в git.
- mTLS считают авторизацией.
- Нет ротации — истечение в праздники.

**Проверь себя.** Чем mTLS отличается от JWT? Почему revocation не в handshake? Зачем intermediate?
Что такое SPIFFE?

**Источники:** [crypto/x509](https://pkg.go.dev/crypto/x509),
[RFC 5280](https://www.rfc-editor.org/rfc/rfc5280).

### 3.3. crypto/tls в Go

**Зачем это знать.** `tls.Config` — это не «включить TLS», а набор решений: версии, сертификаты,
проверка клиента, ALPN, revocation.

**Mental model.** `GetCertificate` выбирает сертификат по SNI; `GetConfigForClient` — конфиг по SNI;
`VerifyConnection` — дополнительная проверка после стандартной.

```go
// verified: go build
package main

import (
    "crypto/tls"
    "crypto/x509"
    "fmt"
)

type certStore struct {
    byName map[string]*tls.Certificate
}

func (s certStore) Get(serverName string) (*tls.Certificate, error) {
    cert, ok := s.byName[serverName]
    if !ok {
        return nil, fmt.Errorf("no certificate for %q", serverName)
    }
    return cert, nil
}

func serverTLSConfig(store certStore, clientCAs *x509.CertPool) *tls.Config {
    return &tls.Config{
        MinVersion: tls.VersionTLS12, // TLS 1.3 is preferred automatically
        GetCertificate: func(hello *tls.ClientHelloInfo) (*tls.Certificate, error) {
            return store.Get(hello.ServerName)
        },
        ClientAuth: tls.RequireAndVerifyClientCert, // per listener, not per route
        ClientCAs:  clientCAs,
        NextProtos: []string{"h2", "http/1.1"},
    }
}

func main() {}
```

- `GetCertificate` может вызываться на каждый handshake — держите сертификаты в памяти, обновляйте
  атомарно.
- `GetConfigForClient` — разные mTLS-политики по SNI.
- `VerifyPeerCertificate` — pin/allowlist, но не отменяйте стандартную проверку.
- `InsecureSkipVerify: true` — только для тестов.
- HTTP/2 включается при `NextProtos` + `ListenAndServeTLS`; `h2c` — только в доверенной сети.

**Failure modes.**

- `InsecureSkipVerify: true` в проде.
- Сертификат читается с диска на каждый handshake.
- `ClientAuth` без `ClientCAs`.
- `NextProtos` без `h2` — нет HTTP/2.

**Проверь себя.** Зачем `GetCertificate`? Чем `GetConfigForClient` отличается? Почему нельзя
`InsecureSkipVerify`? Как включить HTTP/2?

**Источники:** [crypto/tls](https://pkg.go.dev/crypto/tls).

### 3.4. Reverse proxy

**Зачем это знать.** Gate — reverse proxy. Ошибка в таймаутах, заголовках или body limits — это
зависшие соединения, spoofing или memory exhaustion.

**Mental model.** Proxy принимает запрос, переписывает URL/заголовки, отправляет upstream, возвращает
ответ. `Rewrite` (Go 1.20+) заменяет `Director`; `SetXForwarded` заполняет XFF.

```go
proxy := &httputil.ReverseProxy{
    Rewrite: func(r *httputil.ProxyRequest) {
        r.SetURL(target)
        r.SetXForwarded()
        r.Out.Host = target.Host
    },
    Transport: &http.Transport{
        MaxIdleConns:          1000,
        MaxIdleConnsPerHost:   100,
        IdleConnTimeout:       90 * time.Second,
        ResponseHeaderTimeout: 30 * time.Second,
    },
    FlushInterval: 100 * time.Millisecond,
    ErrorHandler: func(w http.ResponseWriter, r *http.Request, err error) {
        http.Error(w, "bad gateway", http.StatusBadGateway)
    },
}
```

- `Rewrite` вместо устаревшего `Director`; не теряйте path/query.
- `FlushInterval` для streaming/SSE; `-1` — flush после каждого write.
- WebSocket требует hijack; стандартный ReverseProxy умеет, но проверьте таймауты.
- Ограничивайте тело (`MaxBytesReader`), заголовки, время чтения.
- Не доверяйте `X-Forwarded-For` от клиента: очищайте и заполняйте сами.
- Request smuggling: не принимайте запросы с одновременно `Content-Length` и `Transfer-Encoding`.

**Failure modes.**

- Нет таймаутов — медленный upstream вешает gateway.
- Доверие XFF — spoofing.
- Нет лимита тела — memory exhaustion.
- `Director` вместо `Rewrite` — потеря path/query.

**Проверь себя.** Зачем `Rewrite`? Что делает `FlushInterval`? Почему нельзя доверять XFF? Что такое
request smuggling?

**Источники:** [httputil.ReverseProxy](https://pkg.go.dev/net/http/httputil#ReverseProxy),
[net/http](https://pkg.go.dev/net/http).

### 3.5. Rate limiting и защита

**Зачем это знать.** Rate limit защищает от abuse и перегрузки, но in-memory лимит не работает
в кластере.

**Mental model.** Token bucket — средняя скорость + burst; fixed window — простое окно; sliding
window — точнее, но дороже. В кластере нужен общий store (Redis + Lua) или gateway.

- **Token bucket** — `x/time/rate` в процессе.
- **Fixed window** — `INCR` + `EXPIRE`; EXPIRE только при создании ключа.
- **Distributed token bucket** — Redis + Lua, hash `{tokens, timestamp}`.
- **Sliding window** — точнее, дороже.
- `429` + `Retry-After` + `X-RateLimit-*`.
- **Защита**: лимит заголовков/тела, таймауты, HSTS, security headers, request smuggling.
- **DDoS** — rate limit не спасёт; нужен upstream/CDN.

**Failure modes.**

- In-memory лимит в кластере.
- `INCR` без `EXPIRE` — вечный счётчик.
- Fixed window на границе — двойной burst.
- `429` без `Retry-After`.

**Проверь себя.** Чем token bucket лучше fixed window? Почему in-memory не для кластера? Что такое
sliding window? Зачем `Retry-After`?

**Источники:** [x/time/rate](https://pkg.go.dev/golang.org/x/time/rate),
[Redis Docs](https://redis.io/docs/latest/).

### 3.6. Отказоустойчивость и пулы соединений

**Зачем это знать.** Без таймаутов и пулов gateway держит соединения и файловые дескрипторы; breaker
и load shedding предотвращают каскад.

**Mental model.** Breaker — не retry. Retry budget ограничивает долю повторов. Pool — это ограниченный
ресурс.

- **Circuit breaker**: closed → open → half-open.
- **Retry budget**: ограничьте долю retry.
- **Hedged requests**: второй запрос через p95; только идемпотентные.
- **Connection pooling**: `MaxIdleConnsPerHost` (default 2), `IdleConnTimeout` (90s),
  `ResponseHeaderTimeout`, `TLSHandshakeTimeout` (10s).
- **Load shedding**: быстро 503/429, не копить очередь.
- **Keep-alive** согласуйте с upstream.

**Failure modes.**

- `MaxIdleConnsPerHost` слишком мал — handshake на каждый запрос.
- Нет `ResponseHeaderTimeout` — зависание.
- Retry без бюджета — storm.
- Breaker и retry путают.

**Проверь себя.** Чем breaker отличается от retry? Зачем retry budget? Какие defaults у Transport?
Когда hedging оправдан?

**Источники:** [net/http Transport](https://pkg.go.dev/net/http#Transport),
[Google SRE Book](https://sre.google/books/).

### 3.7. Graceful reload и Linux-эксплуатация

**Зачем это знать.** Ротация сертификата/конфига не должна рвать соединения. Linux-инструменты
превращают «оно тормозит» в конкретную причину.

**Mental model.** Reload — атомарная подмена указателя; ошибка конфига оставляет старый. SIGHUP —
триггер, не рестарт.

Hot reload:

- Сертификаты: `GetCertificate` читает из atomic pointer; watcher обновляет.
- Конфиг: парсите, валидируйте, атомарно подменяйте; ошибка — оставить старый.
- SIGHUP — reload, не рестарт.
- `SO_REUSEPORT`/systemd socket activation — zero-downtime смены бинарника.
- Graceful shutdown: перестать принимать, дождаться in-flight, закрыть пулы.

Linux:

```bash
ss -s                       # сводка сокетов
ss -lntp                    # слушающие порты
tcpdump -i any -nn port 443 # трафик
strace -p <pid> -f -e trace=network
lsof -p <pid> | wc -l       # файловые дескрипторы
ulimit -n                   # лимит
sysctl net.core.somaxconn   # очередь accept
```

**Failure modes.**

- Reload через рестарт — обрыв.
- Невалидный конфиг роняет процесс.
- `too many open files` — нет ulimit.
- Нет runbook — инцидент дольше.

**Проверь себя.** Почему reload атомарный? Зачем SIGHUP? Что смотреть при `too many open files`?
Зачем `SO_REUSEPORT`?

**Источники:** [net/http](https://pkg.go.dev/net/http),
[systemd](https://www.freedesktop.org/software/systemd/man/).

### 3.8. eBPF: обзор и границы

**Зачем это знать.** eBPF даёт глубокую наблюдаемость, но требует прав, BTF и сложной отладки.
Это опциональный трек, не MVP.

**Mental model.** eBPF — программа в ядре на события (kprobe, tracepoint, XDP). Go-библиотека
`cilium/ebpf`; CO-RE требует BTF. Права `CAP_BPF`/root.

- `cilium/ebpf` README: >=4.4 should work; CO-RE обычно 5.2+ (BTF).
- `bpf2go`, maps, ringbuf, verifier.
- Применения: latency syscall'ов, счётчики соединений, XDP-фильтрация.
- Ограничения: права, отладка, переносимость.

**Failure modes.**

- Нет BTF — CO-RE не работает.
- Нет прав — программа не загрузится.
- Сложная отладка — не для MVP.

**Проверь себя.** Зачем BTF? Какие права? Что такое CO-RE? Почему eBPF не в MVP?

**Источники:** [cilium/ebpf](https://github.com/cilium/ebpf).

### 3.9. Архитектура, trade-offs, ошибки

**Mental model.** Client → TLS → Gate (SNI, mTLS, rate limit) → upstream A/B. Gate не бизнес-логика;
он про безопасность, лимиты и маршрутизацию.

```text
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
| mTLS | сильная аутентификация | ротация | service-to-service |
| JWT | проще | revocation, секреты | внешний API |
| Redis rate limit | общий на кластер | сеть, атомарность | несколько инстансов |
| eBPF | глубокая наблюдаемость | сложность, права | ниша |

**Частые ошибки.**

- `InsecureSkipVerify: true`.
- Сервер отдаёт только leaf.
- `ClientAuth` без revocation.
- Сертификаты с диска на каждый handshake.
- Нет таймаутов транспорта.
- Доверие `X-Forwarded-For`.
- Rate limit в памяти при нескольких репликах.
- Reload через рестарт.
- Нет лимита тела/заголовков.

**Проверь себя.** Где граница mTLS/JWT? Почему Envoy в проде? Когда eBPF оправдан? Что выбрать:
Redis rate limit или gateway?

**Источники:** [crypto/tls](https://pkg.go.dev/crypto/tls),
[OWASP API Security](https://owasp.org/API-Security/editions/2023/en/0x11-t10/).

### 3.10. TLS/PKI: версии, отзыв и проверка

**Mental model.** TLS аутентифицирует канал, не пользователя. Сертификат — identity + ключ + подпись;
проверка — SAN, цепочка, срок, usage. Отзыв — отдельный механизм.

**TLS 1.2 vs 1.3.** 1.3 — 1-RTT, forward secrecy по умолчанию, меньше cipher suites; 0-RTT — replay.
1.2 — явные cipher suites/curves, нужен для старых клиентов.

**Проверка.** `x509.VerifyOptions`: `DNSName`, `Intermediates`, `Roots`, `CurrentTime`, `KeyUsages`.
`tls.Config`: `MinVersion`, `MaxVersion`, `CipherSuites`, `CurvePreferences`, `NextProtos`,
`GetCertificate`, `GetConfigForClient`, `VerifyConnection`, `VerifyPeerCertificate`, `ClientAuth`,
`ClientCAs`, `RootCAs`. Источники: [crypto/x509](https://pkg.go.dev/crypto/x509#VerifyOptions),
[crypto/tls](https://pkg.go.dev/crypto/tls#Config).

**Отзыв/CT.** CRL/OCSP; в Go — `VerifyConnection`/`VerifyPeerCertificate` +
`x509.ParseRevocationList` или короткоживущие сертификаты. CT — публичные логи; OCSP stapling —
latency; ECH — скрывает SNI.

**PKI.** Path length, name constraints, key usage/extended key usage, policy constraints; CSR;
ACME/cert-manager/step-ca; SPIFFE/SPIRE; HSM/KMS.

**Транспорт.** `http.Transport`: `MaxIdleConnsPerHost=2`, `IdleConnTimeout=90s`,
`TLSHandshakeTimeout=10s`; для нагрузки увеличьте `MaxIdleConnsPerHost`, задайте
`ResponseHeaderTimeout`. `ReverseProxy`: `Rewrite`, `SetXForwarded`, `FlushInterval`.

**Linux/eBPF.** `ss`, `tcpdump`, `strace`, `lsof`, `ulimit`, `sysctl`; `SO_REUSEPORT`/systemd.
eBPF: >=4.4, CO-RE/BTF 5.2+, `CAP_BPF`.

**Failure modes.**

- Сервер отдаёт только leaf.
- `ClientAuth` без revocation.
- `MinVersion` ниже 1.2.
- Нет `ResponseHeaderTimeout`.
- Доверие XFF.
- eBPF без BTF/прав.

**Проверь себя.** Чем TLS 1.3 handshake отличается? Почему 0-RTT опасен? Что проверяет
`x509.VerifyOptions`? Почему revocation не в handshake? Какие defaults у Transport?

**Источники:** [RFC 8446](https://www.rfc-editor.org/rfc/rfc8446.html),
[RFC 5280](https://www.rfc-editor.org/rfc/rfc5280),
[crypto/tls](https://pkg.go.dev/crypto/tls),
[cilium/ebpf](https://github.com/cilium/ebpf).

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
