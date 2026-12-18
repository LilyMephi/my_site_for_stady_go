# Gate

A TLS-terminating reverse proxy: SNI, mTLS, rate limiting, circuit breaker, hot reload, and observability.

## Getting started

```bash
make pki           # create CA and certificates
make run           # gateway on :8443
curl --cacert pki/ca.crt https://gateway.local:8443/healthz
make loadtest      # k6
```

## Documentation

- **[PROJECT.md](./PROJECT.md)** — TLS/PKI theory, reverse proxy, rate limiting, and the milestone plan.
- **[theory.html](./theory.html)** — the same theory as a standalone site: navigation, code highlighting, and a "copy code" button.
- [Project briefing](../../lessons/0007-project-gate.html) — a lesson with a quiz.
- [Glossary](../../reference/glossary.html) — mTLS and other terms.

## Stack

Go · crypto/tls · crypto/x509 · httputil.ReverseProxy · Redis · Prometheus · OpenTelemetry · k6 · Linux.

## Status

- [ ] M0. HTTP proxy
- [ ] M1. TLS and PKI
- [ ] M2. Rate limiting and resilience
- [ ] M3. Graceful reload and Linux
- [ ] M4. Observability
- [ ] M5. Security and load
- [ ] M6. Documentation

## Definition of Done

TLS 1.3, SNI, mTLS with chain verification; rate limiting in the cluster; hot reload without drops; 5k
RPS with p99; a rotation runbook. The full checklist is in
[PROJECT.md §5](./PROJECT.md#5-definition-of-done).
