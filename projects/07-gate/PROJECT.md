# Project 07 — Gate: TLS/PKI and high-load gateway

> Part of the Middle Go course. Course mission: [MISSION.md](../../MISSION.md).
> Briefing: [lesson 0007](../../lessons/0007-project-gate.html).
> **Level:** middle+ · **Time:** 50–60 h · **Prerequisites:** project 01 (HTTP), basic Linux, Docker.
> **Stack:** Go 1.27 · crypto/tls · crypto/x509 · Redis · Linux.

## Application Skeleton

### 1. Overview and Scope

Gate is a TLS-terminating reverse proxy and edge gateway. It terminates TLS (SNI-based certificate selection, mTLS with client certificate verification), proxies HTTP to upstreams via `httputil.ReverseProxy` with timeouts and body limits, and enforces rate limiting and circuit breaking per upstream. The gateway is configured from YAML/env, supports hot reload of config and certificates via SIGHUP without dropping connections, and exposes metrics, traces, and pprof behind auth. No PostgreSQL or ClickHouse; Redis is used for cluster-wide rate limiting.

The theory supports milestones M0–M6:

- **M0 (HTTP proxy):** config from YAML/env, host/path routing, `ReverseProxy`, timeouts, body limit, WebSocket hijack, access logs, health/readiness.
- **M1 (TLS + PKI):** own CA + server/client certificates, TLS termination, SNI routing, HTTP/2, mTLS, chain/expiry validation, revocation.
- **M2 (rate limit + resilience):** token bucket per route/IP, Redis Lua cluster-wide counter, circuit breaker per upstream, retry budget, load shedding, `429` + `Retry-After`.
- **M3 (graceful reload + Linux):** SIGHUP atomic config/cert reload, config-error resilience, systemd unit, `ulimit`, runbook (`ss`, `tcpdump`, `strace`).
- **M4 (observability):** metrics (RPS, latency, 4xx/5xx, upstream/handshake errors), traces (proxy + upstream), pprof behind auth, dashboard.
- **M5 (security + load):** security headers/HSTS/header limits, request-smuggling checks, k6 5k RPS p99, TLS handshake benchmark, 10k idle connections.
- **M6 (documentation):** PKI runbook, incident runbook, architecture/trade-offs, mock interview.

Key terms and mental model:

- **TLS termination:** the gateway decrypts TLS at the edge and forwards plain (or re-encrypted) HTTP to upstreams. Clients trust the gateway's certificate; the gateway trusts client certificates in mTLS.
- **SNI routing:** during the TLS handshake the client sends the hostname (SNI); `tls.Config.GetCertificate` selects the matching leaf certificate so one gateway serves many domains.
- **mTLS = authentication, not authorization:** `tls.RequireAndVerifyClientCert` proves the client holds a leaf signed by the trusted CA; authorization (RBAC/OPA) is out of scope.
- **Certificate chain:** server sends leaf + intermediate (not root); client verifies chain to the trusted root CA. SAN must match the domain; CN is deprecated.
- **Reverse proxy:** `httputil.ReverseProxy` rewrites the request URL, sets `X-Forwarded-*` headers, forwards via a pooled `http.Transport`, and returns `502` on upstream failure via `ErrorHandler`.
- **Rate limit + circuit breaker:** token bucket per route/IP (Redis Lua for cluster-wide shared state); circuit breaker per upstream (closed → open → half-open); load shedding returns fast `503`/`429` instead of queuing.
- **Hot reload:** SIGHUP parses + validates YAML, then atomically swaps config/cert pointers; on error the old config stays active (never crash on reload).

### 2. Textual Explanation of How It Works

**TLS handshake and certificate selection.** The client connects to `:4443` with TLS. During the handshake it sends SNI (the hostname). The gateway's `tls.Config.GetCertificate(hello *tls.ClientHelloInfo)` looks up `hello.ServerName` in the certificate store and returns the matching `*tls.Certificate` (leaf + intermediate). With mTLS (`ClientAuth: tls.RequireAndVerifyClientCert`), the gateway also verifies the client's certificate chain against `ClientCAs` (expiry + chain). `NextProtos: []string{"h2", "http/1.1"}` negotiates HTTP/2 or HTTP/1.1 via ALPN.

**HTTP proxying.** After TLS termination, the gateway matches the request to a route (host → upstream URL map), wraps it in `httputil.ReverseProxy` with `Rewrite` (sets target URL) and `SetXForwarded` (clears and sets `X-Forwarded-For` itself — never trusts client-supplied values), and forwards via a pooled `Transport` (`MaxIdleConns: 1000`, `MaxIdleConnsPerHost: 100`, `IdleConnTimeout: 90s`, `ResponseHeaderTimeout: 30s`). Upstream failures or timeouts → `ErrorHandler` → `502 Bad Gateway`.

**Rate limiting.** Token bucket per route/IP (average rate + burst). In a cluster, Redis Lua keeps a shared counter; in-memory only works for a single instance. Exceeded → `429` + `Retry-After`. Circuit breaker per upstream trips on repeated failures (open → fast `503`), recovers via half-open probes; retry budget limits retry share so retries don't amplify overload.

**Configuration and hot reload.** Config is loaded from YAML/env at startup. On `SIGHUP`: parse + validate YAML, then atomically swap a `*config.Config` pointer (and the TLS certificate store). In-flight connections keep using the old config; new handshakes use the new one. On validation error, keep the old config and log — never crash.

**Health and readiness.** `/healthz` → `200 {"status":"up"}` when the process is alive. `/readyz` → `200 {"status":"ready"}` when TLS certificates are loaded and upstreams are reachable (TCP dial); `503` otherwise.

**Graceful shutdown.** On `SIGTERM`/`SIGINT`: stop accepting new connections, drain in-flight requests (≤ 10 s), close listeners and transport, exit 0.

### 3. Implementation Guide

Implement in this order:

1. **M0 HTTP proxy.** `cmd/gateway/main.go` entry point; config from YAML/env (host/path routing); `httputil.ReverseProxy` with `Rewrite`, `SetXForwarded`, `Transport` timeouts, body limit, `ErrorHandler` → `502`; WebSocket upgrade (hijack) + timeouts; access logs with request ID; health/readiness. Verify: proxies two upstreams; upstream unavailable → `502` after timeout, not a hang.
2. **M1 TLS + PKI.** Generate own CA (step-ca or openssl script) + server/client leaf certificates (90-day). `internal/tls/`: certificate store (`GetCertificate` by SNI), CA loading, mTLS client CA pool. TLS termination with `tls.Config{MinVersion: TLS12, GetCertificate, ClientAuth: RequireAndVerifyClientCert, ClientCAs, NextProtos: [h2, http/1.1]}`. Chain + expiry validation; test with expired certificate; revocation via `VerifyConnection` + short-lived certs. Verify: `curl --cacert` works; without client cert → TLS alert (exit 35/56).
3. **M2 rate limit + resilience.** Token bucket per route/IP; Redis Lua for cluster-wide counter (`429` + `Retry-After`); circuit breaker per upstream (closed → open → half-open); retry budget; load shedding. Verify: at 2× limit → `429`; failed upstream opens breaker and recovers after half-open.
4. **M3 graceful reload + Linux.** SIGHUP atomically reloads config + certificates; config error keeps old config; systemd unit with `ulimit`, `Restart=on-failure`; runbook (`ss`, `tcpdump`, `strace`, file descriptors). Verify: reload without dropping in-flight requests; invalid config keeps old one.
5. **M4 observability.** Metrics: RPS, latency, 4xx/5xx, upstream errors, handshake errors. Traces: span for proxy + upstream (OTel). pprof behind auth (`localhost` only). Dashboard. Verify: metrics show which upstream is degrading; trace shows both sides.
6. **M5 security + load.** Security headers (HSTS), header limits, request-smuggling checks (reject both `Content-Length` and `Transfer-Encoding`). k6: 5k RPS, p99; TLS handshake benchmark baseline. 10k idle-connection test. Verify: p99 stable at 5k RPS (< 100 ms target); no memory/file-descriptor growth.
7. **M6 documentation.** PKI runbook (issuance, rotation, revocation); incident runbook (502, handshake failure, file descriptors); architecture/trade-offs; mock interview. Verify: certificate rotation per runbook < 15 min with no downtime.

**Minimal runnable example (TLS config + GetCertificate):**

```go
type certStore struct {
	mu   sync.RWMutex
	certs map[string]*tls.Certificate // SNI → certificate
}

func (s *certStore) GetCertificate(hello *tls.ClientHelloInfo) (*tls.Certificate, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	cert, ok := s.certs[hello.ServerName]
	if !ok {
		return nil, tls.ErrNoCertificates
	}
	return cert, nil
}

func tlsConfig(store *certStore, clientCAs *x509.CertPool) *tls.Config {
	return &tls.Config{
		MinVersion:   tls.VersionTLS12,
		GetCertificate: store.GetCertificate,
		ClientAuth:   tls.RequireAndVerifyClientCert,
		ClientCAs:    clientCAs,
		NextProtos:   []string{"h2", "http/1.1"},
	}
}
```

*What it does:* selects a TLS certificate by SNI from an atomic store; enforces mTLS and TLS 1.2+.
*Where it belongs:* `internal/tls/tls.go`.
*Verify after implementing:* `curl --cacert pki/ca.crt https://localhost:4443/healthz` → `200`; mTLS `curl` with client cert → `200`; without client cert → TLS alert.

### 4. Rules, Contracts, and Correctness Requirements

| Rule / contract | What it means | Why it exists | Who enforces it | Violated → | Verification |
|---|---|---|---|---|---|
| TLS 1.2+ | `MinVersion: tls.VersionTLS12` (prefer 1.3) | Avoid weak protocol versions | `tls.Config` | TLS < 1.2 → handshake rejected | `curl --tls-max 1.1` fails |
| Full chain | Server sends leaf + intermediate, not root | Client can verify to root | `tls.Certificate` | Chain incomplete → verification failure | `curl --cacert` verifies chain |
| SAN matches domain | Certificate SAN contains the domain; CN deprecated | Prevent domain mismatch | CA + `tls.Config` | SAN mismatch → `cert verify error` | `openssl verify` / curl |
| mTLS client verification | `RequireAndVerifyClientCert` + `ClientCAs`; expiry + chain checked | Client authentication | Gateway TLS config | No/invalid client cert → TLS alert | curl without cert → exit 35/56 |
| SNI selection | `GetCertificate` picks cert by `hello.ServerName` | Multi-domain on one IP/port | Gateway | Wrong cert served → name mismatch | curl to each SNI host → correct cert |
| X-Forwarded handling | Clear client `X-Forwarded-For`; `SetXForwarded` populates | Prevent request spoofing | `ReverseProxy` | Trust client header → spoofed IP | Header set by gateway, not client |
| Request smuggling | Reject requests with both `Content-Length` and `Transfer-Encoding` | Prevent smuggling attacks | Gateway | Smuggling → request routing abuse | Malformed request → `400` |
| Body limit | `MaxBytesReader` → `413` | DoS protection | Gateway | Oversized body → resource exhaustion | POST > 1 MiB → `413` |
| Rate limit | Token bucket per route/IP; Redis Lua cluster-wide; `429` + `Retry-After` | Abuse protection | Middleware + Redis | No cluster-wide limit → bypass | 2× limit → `429` |
| Circuit breaker | closed → open → half-open per upstream; retry budget | Prevent cascading failure | Gateway | Upstream failure → hang/cascade | Failed upstream → `503` fast, recovers |
| Atomic reload | SIGHUP parses+validates, swaps pointers; error keeps old config | No downtime / no crash on bad config | Gateway | Config error → crash | Invalid config → old config stays |
| Graceful shutdown | Stop accepting, drain ≤ 10 s, close listeners + transport, exit 0 | In-flight requests complete | Gateway | Forced exit → dropped requests | SIGTERM → clean exit within deadline |
| Error format | `502 Bad Gateway` when upstream fails after timeout | Consistent proxy errors | `ErrorHandler` | Hang instead of 502 | Upstream down → `502` after timeout |

### 5. Pitfalls, Edge Cases, and Failure Modes

- **Certificate chain incomplete.** Sending only the leaf (not intermediate) makes clients fail verification. *Prevention:* store leaf + intermediate in `tls.Certificate.Certificate`. *Test:* `curl --cacert` verifies; `openssl s_client -showcerts` shows chain.
- **SAN mismatch / CN-only cert.** Clients reject certs where the domain isn't in SAN. *Prevention:* generate certs with SAN; never rely on CN. *Test:* curl to each SNI domain → correct cert, no name error.
- **mTLS optional-by-default.** Forgetting `ClientAuth` means no client verification. *Prevention:* set `RequireAndVerifyClientCert` explicitly; test the negative case. *Test:* curl without client cert → TLS alert (exit 35/56).
- **Trusting client `X-Forwarded-For`.** Clients can spoof headers. *Prevention:* `SetXForwarded` clears and sets it from the remote addr. *Test:* client sends forged header → gateway value used.
- **Request smuggling.** Both `Content-Length` and `Transfer-Encoding` present. *Prevention:* reject such requests (`400`). *Test:* malformed request → `400`.
- **Rate limit split-brain.** In-memory counters don't work across gateway instances. *Prevention:* Redis Lua shared counter. *Test:* 2 instances → shared burst limit; 2× limit → `429`.
- **Circuit breaker never recovers.** Stuck open → permanent `503`. *Prevention:* half-open probes after recovery timeout. *Test:* failed upstream → breaker opens → recovers after half-open.
- **Reload crash on bad config.** Parsing failure crashes the process. *Prevention:* validate before swap; keep old config on error. *Test:* invalid YAML → old config stays active, process lives.
- **In-flight requests dropped on reload.** Atomic pointer swap lets old connections finish with old config. *Prevention:* copy-on-write config; SIGHUP doesn't close listeners. *Test:* reload during active k6 → no dropped requests.
- **TLS handshake latency.** Slow handshakes under load (CPU-bound crypto). *Prevention:* session resumption, TLS 1.3, benchmark baseline. *Test:* k6 TLS handshake p99 < target.
- **File descriptor exhaustion.** 10k idle connections + upstreams exhaust fds. *Prevention:* `ulimit`, connection pooling, `IdleConnTimeout`. *Test:* 10k idle connections → fd stable.
- **pprof information leak.** pprof exposed publicly leaks internals. *Prevention:* bind pprof to localhost only, behind auth. *Test:* remote pprof access refused.

### 6. Verification and Acceptance Mapping

| Milestone | Theory section that supports it | Concrete checks |
|---|---|---|
| M0 HTTP proxy | §2 Proxying, §3 Implementation (M0), §4 X-Forwarded/body limit/502 | Proxies two upstreams; upstream down → `502` after timeout, not hang |
| M1 TLS + PKI | §2 TLS handshake/cert selection, §4 TLS/mTLS/chain/SAN | `curl --cacert` → `200`; mTLS with client cert → `200`; without cert → TLS alert |
| M2 Rate limit + resilience | §2 Rate limiting/circuit breaker, §4 rate limit/breaker | 2× limit → `429` + `Retry-After`; failed upstream → breaker open → `503` fast |
| M3 Graceful reload + Linux | §2 Hot reload/shutdown, §4 Atomic reload/graceful shutdown | SIGHUP reload without dropped requests; invalid config keeps old one |
| M4 Observability | §2 Observability, §4 metrics/traces | Metrics show degrading upstream; trace shows proxy + upstream |
| M5 Security + load | §2 Security/load, §4 headers/smuggling/body limit | p99 stable at 5k RPS; no fd/memory growth; smuggling → `400` |
| M6 Documentation | §6 Verification, §8 Additional material | PKI rotation < 15 min, no downtime; runbook covers 502/handshake/fd |

### 7. Test Coverage and Test Rewrite Requirements

**Test strategy.** Every skeleton component and milestone has corresponding tests. Tests are part of acceptance.

**What to test and why:**

- **Unit tests:** certificate store `GetCertificate` by SNI, token bucket math, circuit breaker state transitions, `Rewrite` URL logic. *Why:* fast, deterministic for TLS/rate-limit/breaker logic.
- **Handler/proxy tests with `httptest`:** upstream routing, `502` on upstream failure, body limit `413`, `X-Forwarded-For` handling, `ErrorHandler`. *Why:* proves proxy behavior without network.
- **TLS tests:** real `tls.Dial` against the gateway; `curl --cacert` success; no-client-cert → TLS alert; expired cert → failure; SNI selects correct cert. *Why:* TLS is integration-bound; unit tests can't validate handshakes.
- **Integration tests:** Redis-backed rate limit cluster-wide; circuit breaker opens/closes; SIGHUP reload atomic. *Why:* cross-component behavior.
- **End-to-end tests:** k6 5k RPS, p99; TLS handshake benchmark; 10k idle connections; proxy + upstream trace. *Why:* verifies load and observability.
- **Negative tests:** invalid client cert → TLS alert; missing client cert → alert; oversized body → `413`; smuggling request → `400`; over limit → `429`.
- **Boundary/edge cases:** TLS 1.1 rejected; header limits; burst exactly at limit; `IdleConnTimeout` connection reuse.
- **Failure scenarios:** upstream unavailable (`502`), Redis unavailable (rate limit degrade gracefully), bad config on reload, graceful shutdown with active connections.
- **Concurrency tests:** parallel TLS handshakes, `-race`, concurrent config reload + handshakes.
- **Observability assertions:** metrics (RPS, latency, 4xx/5xx, handshake errors), traces span proxy + upstream, pprof behind auth.

**Runnable test examples:**

```go
// GetCertificate selects cert by SNI
func TestCertStoreSelectsBySNI(t *testing.T) {
	store := &certStore{certs: map[string]*tls.Certificate{"example.com": certA, "other.com": certB}}
	got, err := store.GetCertificate(&tls.ClientHelloInfo{ServerName: "example.com"})
	if err != nil || got != certA {
		t.Fatalf("wrong cert for example.com: %v %v", got, err)
	}
	_, err = store.GetCertificate(&tls.ClientHelloInfo{ServerName: "unknown.com"})
	if err != tls.ErrNoCertificates {
		t.Fatalf("want ErrNoCertificates, got %v", err)
	}
}
```

*Run:* `go test -race -count=1 ./internal/tls/...`

```go
// ReverseProxy returns 502 when upstream is down
func TestProxyUpstreamDownReturns502(t *testing.T) {
	// httptest server that never responds; proxy → 502 after ErrorHandler timeout
}
```

*Run:* `go test -race -count=1 ./internal/proxy/...`

**Test environment:** real TLS via `crypto/tls` `tls.Dial` in tests; Redis (testcontainers) for rate-limit tests; httptest for upstreams; env vars `TLS_ADDR`, `HTTP_ADDR`, `CERT_DIR`, `UPSTREAM_A`, `UPSTREAM_B`, `MTLS`; deterministic assertions.

**Run commands:**

```bash
make test              # go test -race -count=1 ./...
make test-tls          # go test -race -count=1 ./internal/tls/...
make test-proxy        # go test -race -count=1 ./internal/proxy/...
make test-race         # go test -race -count=1 ./...
make cover             # go test -coverprofile=coverage.out ./... && go tool cover -func=coverage.out
```

**Minimum coverage:** tls + proxy + middleware packages ≥ 70%. Coverage proves exercised lines, not correctness — pair with handshake/proxy behavior assertions.

### 8. Additional Useful Material

**Checklist before marking a milestone done:**
- [ ] All acceptance items checked off.
- [ ] TLS 1.2+ (prefer 1.3); correct chain; SNI; HTTP/2.
- [ ] mTLS verifies client chain + expiry.
- [ ] Rate limiting cluster-wide (Redis), `429` with `Retry-After`.
- [ ] Circuit breaker + timeouts prevent cascading failure.
- [ ] Hot reload without dropped connections; bad config keeps old config.
- [ ] Metrics and traces cover handshake + upstream.
- [ ] k6 5k RPS with p99 target; no leaks.
- [ ] PKI rotation < 15 min, no downtime.

**Debugging tips and tools:**
- `curl --cacert pki/ca.crt https://localhost:4443/healthz` — TLS + health.
- `curl --cacert ... --cert pki/client.crt --key pki/client.key ...` — mTLS.
- `openssl s_client -connect localhost:4443 -showcerts` — inspect certificate chain.
- `ss -tlnp` — listening sockets; `ss -tanp | grep :4443` — connections.
- `tcpdump -i any port 4443` — TLS handshake traffic.
- `strace -p <pid>` — syscalls during reload/handshake.
- `docker compose logs` — upstream/gateway logs.
- `go test -race -v` — race detection.
- `pprof` on localhost:6060 — CPU/heap profiles.

**Production considerations and trade-offs:**
- Terminating TLS at the gateway simplifies upstreams (plain HTTP) but means upstreams see the gateway as the client (use `X-Forwarded-For`, PROXY protocol if needed).
- mTLS is strong service-to-service auth but adds operational complexity (cert issuance/rotation); JWT is an alternative for user-facing traffic.
- Redis Lua rate limiting is cluster-wide but adds a dependency; in-memory is simpler but single-instance only.
- Circuit breakers prevent cascades but add tuning (thresholds, recovery timeouts).
- Atomic config swap avoids downtime but requires copy-on-write config structures.

**Self-check questions:**
1. What does `GetCertificate` use to pick a certificate?
2. What is mTLS authenticating, and what is it NOT doing?
3. Why must the gateway clear `X-Forwarded-For` from the client?
4. How does hot reload avoid dropping in-flight connections?
5. What happens when the circuit breaker is open?

**Optional extensions:** WAF rules, OAuth/OIDC (alternative to mTLS for users), eBPF tracing of `accept`/`read`, QUIC/HTTP/3, mutual TLS with short-lived certs via cert-manager, gRPC proxying.

**Authoritative sources:** Go `crypto/tls` and `net/http/httputil` docs, RFC 8446 (TLS 1.3), RFC 7540 (HTTP/2), "Bulletproof SSL and TLS", `httputil.ReverseProxy` docs, Redis Lua scripting, circuit breaker pattern (Release It!).

### 9. Deeper Study Topics

- **Mutual TLS at scale:** cert-manager, short-lived certificates, rotation automation (builds on Project 07 PKI).
- **OAuth/OIDC and JWT:** user-facing authentication as an alternative to mTLS (relates to TaskFlow/Mesh JWT).
- **Service mesh (Envoy/Linkerd/istio):** L7 routing, mTLS, observability at the infrastructure layer (contrast with this hand-built gateway).
- **QUIC / HTTP/3:** lower latency, connection migration, 0-RTT (with replay caveats).
- **WAF and bot detection:** signature-based and behavioral protection at the edge.
- **eBPF:** tracing `accept`/`read`, drops, and TCP retransmits without application changes.
- **Load balancing algorithms:** round_robin, least_request, consistent hashing for upstream selection.

---

## Business Logic, Rules, and Contracts

## Business Logic, Rules, and Contracts

### Domain model, entities, fields, relationships, invariants

- Routes: `host` → `upstream URL` map (SNI routing).
- Certificates: `serverName → *tls.Certificate` store (updated atomically on reload).
- Upstreams: name + URL + health state.
- Invariant: a config error keeps the old configuration (atomic pointer swap, never crash on reload).

### Main workflows and state transitions

- Client TLS handshake → SNI → `GetCertificate` selects leaf → mTLS `ClientAuth` verifies client chain → HTTP request → `ReverseProxy.Rewrite` sets target URL + X-Forwarded-For → transport forwards → response returned.
- Config reload: SIGHUP → parse + validate YAML → atomic swap; on error keep old config.
- Certificate rotation: watcher updates `GetCertificate` store atomically; handshakes use new cert without restart.

### Tenant isolation, authentication, authorization, and ownership rules

- **mTLS = authentication, not authorization.** `RequireAndVerifyClientCert` proves the client holds a leaf signed by the trusted CA. RBAC/OPA (authorization) is out of scope.
- Client certificate subject/organization can be inspected in the handler (`r.TLS.PeerCertificates`) for route-level decisions (M1).
- No JWT in MVP (JWT belongs to TaskFlow/Mesh/Gate later stages).

### Validation rules and edge cases

- TLS 1.2+ (preferably 1.3); `MinVersion` below 1.2 is a failure.
- SAN must match the domain; CN is deprecated.
- Server must send the full chain (leaf + intermediate, not root).
- Reject requests with both `Content-Length` and `Transfer-Encoding` (request smuggling).
- Do not trust `X-Forwarded-For` from the client: clear and populate it yourself (`SetXForwarded`).
- Body limit (`MaxBytesReader`) → `413`; header limits.
- `0-RTT` is not used for non-idempotent requests (replay risk).

### API, database, event, and messaging contracts

**HTTP (reverse proxy):**

| Method | Path | Behavior |
|---|---|---|
| `*` | `/healthz` | `200` (local) |
| `*` | `/readyz` | `200`/`503` (local) |
| `*` | `/{anything}` | proxy to upstream by SNI/route |

**TLS contract:** SNI selects certificate; ALPN negotiates `h2`/`http/1.1`; mTLS verifies client chain + expiry.

**Error format:** plain text or JSON `{error, code}` for proxy errors (`502 Bad Gateway` when upstream fails after timeout).

### Rate limiting and protection contracts (M2+)

- Token bucket per route/IP (average rate + burst); `429` + `Retry-After`.
- Redis Lua for cluster-wide shared counter (in-memory does not work in a cluster).
- Fixed window: `INCR` + `EXPIRE` (EXPIRE only on key creation); boundary double-burst is a known edge case.
- Circuit breaker per upstream: closed → open → half-open; retry budget limits retry share.
- Load shedding: fast `503`/`429`, do not build a queue.

### Observability contracts

- Metrics: RPS, latency, 4xx/5xx, upstream errors, TLS handshake errors.
- Traces: span for the proxy + upstream (OTel).
- pprof behind auth (`localhost` only).
- Structured logs with request ID; no PII.

### Money, time, and precision rules

Not applicable (no money). TLS handshake latency measured in milliseconds.

### Explicit out-of-scope items and non-goals

- No PostgreSQL, no ClickHouse.
- No gRPC business API.
- No OAuth/OIDC (mTLS + JWT are alternatives; mTLS chosen for service-to-service).
- No eBPF in MVP (optional track).
- No WAF; rate limiting does not replace upstream/CDN DDoS protection.

---

## Acceptance Criteria

### M0. HTTP proxy — 6 h

- [ ] Config from YAML/env, host/path routing.
- [ ] `httputil.ReverseProxy`, timeouts, body limit.
- [ ] WebSocket upgrade (hijack) + timeouts.
- [ ] Access logs, request ID.
- [ ] Health/readiness.
- [ ] **Verification:** proxies two upstreams; when an upstream is unavailable → `502` after the timeout, not a hang.

### M1. TLS and PKI — 8 h

- [ ] Your own CA (step-ca or openssl script), server/client certificates.
- [ ] TLS termination, SNI routing, HTTP/2.
- [ ] mTLS on a separate listener or by SNI via `GetConfigForClient`; route-level via `RequestClientCert` + verifying `r.TLS.PeerCertificates`.
- [ ] Chain and expiry validation; a test with an expired certificate.
- [ ] Revocation verification via `VerifyConnection` + CRL or short-lived certificates.
- [ ] **Verification:** `curl --cacert` works; without a client certificate the handshake ends with a TLS alert (`curl` exit 35/56). HTTP `400` is possible only with `RequestClientCert` + verification in the handler.

### M2. Rate limit and resilience — 10 h

- [ ] Token bucket per route/IP.
- [ ] Redis Lua for the cluster.
- [ ] Circuit breaker per upstream.
- [ ] Retry budget, load shedding.
- [ ] `429` with `Retry-After`.
- [ ] **Verification:** at 2× the limit → `429`; a failed upstream opens the breaker and recovers after half-open.

### M3. Graceful reload and Linux — 8 h

- [ ] SIGHUP: atomically reload config and certificates.
- [ ] A config error does not crash the process.
- [ ] systemd unit, `ulimit`, `Restart=on-failure`.
- [ ] Runbook: `ss`, `tcpdump`, `strace`, file descriptors.
- [ ] **Verification:** reload without dropping in-flight requests; an invalid config keeps the old one.

### M4. Observability — 8 h

- [ ] Metrics: RPS, latency, 4xx/5xx, upstream errors, handshake errors.
- [ ] Traces: a span for the proxy and the upstream.
- [ ] pprof behind auth.
- [ ] Dashboard.
- [ ] **Verification:** metrics show which upstream is degrading; a trace shows both sides.

### M5. Security and load — 10 h

- [ ] Security headers, HSTS, header limits.
- [ ] Request smuggling checks.
- [ ] k6: 5k RPS, p99; TLS handshake benchmark (baseline recorded).
- [ ] A test with 10k idle connections.
- [ ] Optional: an eBPF trace of `accept`/`read` or a drops counter.
- [ ] **Verification:** p99 stable at 5k RPS (target < 100 ms on your hardware); no growth in memory or file descriptors.

### M6. Documentation — 7 h

- [ ] PKI runbook: issuance, rotation, revocation.
- [ ] Incident runbook: 502, handshake failure, file descriptors.
- [ ] Architecture and trade-offs.
- [ ] Mock interview.
- [ ] **Verification:** certificate rotation following the runbook takes < 15 minutes with no downtime.

### Definition of Done

- [ ] TLS 1.2+ (preferably 1.3), a correct chain, SNI, HTTP/2.
- [ ] mTLS verifies the client chain and expiry.
- [ ] Rate limiting works in a cluster (Redis), `429` with `Retry-After`.
- [ ] The circuit breaker and timeouts prevent cascading failure.
- [ ] Hot reload of config and certificates without dropping connections.
- [ ] Metrics and traces cover the handshake and upstream.
- [ ] A load test at 5k RPS with p99 on your hardware and no leaks.
- [ ] The runbook describes rotation and three incidents.
