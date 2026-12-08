# Research: TLS, PKI, proxy и Linux

**Дата:** 08.12.2026
**Проекты:** 07 (Gate), 03/06 (частично)
**Статус:** draft

## Вопросы

1. Чем TLS 1.2 отличается от 1.3 и что важно для handshake?
2. Как проверять сертификаты и отзыв в Go?
3. Какие поля `tls.Config`/`x509.VerifyOptions` обязательны?
4. Какие настройки `http.Transport`/`ReverseProxy` важны?
5. Какие требования у eBPF и что реально проверять?

## Факты

- TLS 1.3: 1-RTT handshake, forward secrecy по умолчанию, меньше cipher suites; 0-RTT ускоряет
  повторное соединение, но допускает replay — не для неидемпотентных запросов.
  Источник: [RFC 8446](https://www.rfc-editor.org/rfc/rfc8446.html).
- TLS 1.2: явный выбор cipher suites/curves; всё ещё нужен для старых клиентов.
- Цепочка: leaf → intermediate → root; сервер отдаёт leaf+intermediate, root — в trust store клиента.
  SAN — обязательный identity; CN устарел. Источник: [RFC 5280](https://www.rfc-editor.org/rfc/rfc5280).
- Отзыв: CRL/OCSP; TLS handshake сам по себе не гарантирует проверку отзыва. В Go нужен
  `VerifyConnection`/`VerifyPeerCertificate` + `x509.ParseRevocationList` или короткоживущие сертификаты.
  Источник: [crypto/x509](https://pkg.go.dev/crypto/x509).
- `x509.VerifyOptions`: `DNSName`, `Intermediates`, `Roots`, `CurrentTime`, `KeyUsages`, `MaxConstraintComparisions`.
  Источник: [x509.VerifyOptions](https://pkg.go.dev/crypto/x509#VerifyOptions).
- `tls.Config`: `MinVersion`, `MaxVersion`, `CipherSuites`, `CurvePreferences`, `NextProtos`,
  `GetCertificate`, `GetConfigForClient`, `VerifyConnection`, `VerifyPeerCertificate`, `ClientAuth`,
  `ClientCAs`, `RootCAs`, `SessionTicketsDisabled`, `KeyLogWriter`.
  Источник: [crypto/tls](https://pkg.go.dev/crypto/tls#Config).
- PKI: path length constraints, name constraints, key usage/extended key usage, policy constraints;
  CSR; ACME/cert-manager/step-ca; SPIFFE/SPIRE для workload identity; HSM/KMS для ключей.
- `http.Transport` defaults: `MaxIdleConnsPerHost=2`, `IdleConnTimeout=90s`, `TLSHandshakeTimeout=10s`,
  `ExpectContinueTimeout=1s`; для нагрузки увеличьте `MaxIdleConnsPerHost`, задайте `ResponseHeaderTimeout`.
  Источник: [net/http Transport](https://pkg.go.dev/net/http#Transport).
- `ReverseProxy`: `Rewrite` (Go 1.20+), `SetURL`, `SetXForwarded`, `FlushInterval`, `ErrorHandler`,
  `ModifyResponse`, `Transport`; не доверяйте `X-Forwarded-For` от клиента.
  Источник: [httputil.ReverseProxy](https://pkg.go.dev/net/http/httputil#ReverseProxy).
- HTTP/2: `MaxConcurrentStreams`, `InitialWindowSize`, keepalive, `GOAWAY`; для прокси важны
  `ForceAttemptHTTP2`, `TLSClientConfig`, `http2.Transport`.
- Linux: `ss`, `tcpdump`, `strace`, `lsof`, `ulimit`, `sysctl net.core.somaxconn`, `conntrack`,
  `TIME_WAIT`, ephemeral ports; `SO_REUSEPORT`/systemd socket activation для zero-downtime.
- eBPF: `cilium/ebpf` README говорит >=4.4 should work; CO-RE требует BTF (обычно 5.2+);
  права `CAP_BPF`/root; `bpf2go`, maps, ringbuf, verifier.
  Источник: [cilium/ebpf](https://github.com/cilium/ebpf).

## Mental models

- **TLS — это аутентификация канала, не авторизация пользователя.** mTLS говорит «кто», RBAC — «что можно».
- **Сертификат — это identity + ключ + подпись.** Проверяйте SAN, цепочку, срок, usage.
- **Отзыв — отдельный механизм.** Handshake не обязан ходить в OCSP/CRL.
- **Прокси — это таймауты и лимиты.** Без них upstream вешает gateway.

## Следствия для 07

- Добавить TLS 1.2 vs 1.3, 0-RTT replay, CT/OCSP stapling/ECH.
- Добавить `x509.VerifyOptions` и поля `tls.Config`.
- Добавить PKI constraints, SPIFFE/SPIRE, HSM.
- Добавить `http.Transport` defaults, `ReverseProxy` поля, request smuggling.
- Исправить eBPF: >=4.4, CO-RE/BTF 5.2+, не «4.19+ для kprobe».
- Добавить `SO_REUSEPORT`/systemd, Linux tools.

## Заблуждения

- «TLS handshake проверяет отзыв». Нет.
- «CN достаточно». Нет, нужен SAN.
- «0-RTT безопасен для платежей». Нет, replay.
- «mTLS = авторизация». Нет, только аутентификация.
- «eBPF работает на любом ядре». Нет, нужны возможности/BTF.

## Источники

- [RFC 8446: TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html)
- [RFC 5280: X.509 PKI](https://www.rfc-editor.org/rfc/rfc5280)
- [crypto/tls](https://pkg.go.dev/crypto/tls)
- [crypto/x509](https://pkg.go.dev/crypto/x509)
- [net/http Transport](https://pkg.go.dev/net/http#Transport)
- [httputil.ReverseProxy](https://pkg.go.dev/net/http/httputil#ReverseProxy)
- [cilium/ebpf](https://github.com/cilium/ebpf)
