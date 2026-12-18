# Research: HTTP, API, and reliability

**Date:** 08.12.2026
**Projects:** 01 (main), 07 (proxy)
**Status:** draft

## Questions

1. Which methods are safe/idempotent, and what does each status code mean?
2. How do `ETag`/`If-Match`/`If-None-Match` and caching work?
3. Which timeouts are mandatory for `http.Server`?
4. How do you make an idempotent POST and a correct retry?
5. Which limits and security headers does an API need?

## Facts

### Methods and codes

- **Safe** methods don't change state: `GET`, `HEAD`, `OPTIONS`, `TRACE`.
  **Idempotent** methods produce the same effect on repeat: `GET`, `HEAD`, `PUT`, `DELETE`, `OPTIONS`, `TRACE`.
  `POST` is neither safe nor idempotent. Source: [RFC 9110 §9](https://www.rfc-editor.org/rfc/rfc9110.html#name-method-definitions).
- `201 Created` is usually accompanied by `Location`; `202 Accepted` means the work is accepted but not finished;
  `204 No Content` means success with no body. Source: [RFC 9110 §15](https://www.rfc-editor.org/rfc/rfc9110.html#name-status-codes).
- `401 Unauthorized` means no/invalid authentication; `403 Forbidden` means authenticated but not permitted;
  `404 Not Found` means the resource doesn't exist (or we hide its existence); `409 Conflict` means a state/version conflict;
  `422 Unprocessable Content` means syntax is valid but semantics are not; `429 Too Many Requests` means rate limit.
  Source: RFC 9110 §15.
- `Retry-After` is allowed in `429` and `503`; it's a hint to the client, not a guarantee.
  Source: [RFC 9110 §10.2.3](https://www.rfc-editor.org/rfc/rfc9110.html#name-retry-after).

### Caching and conditional requests

- `ETag` is a resource version validator; `If-None-Match` allows returning `304 Not Modified`;
  `If-Match` protects against lost updates (optimistic concurrency).
  Source: [RFC 9110 §8.8](https://www.rfc-editor.org/rfc/rfc9110.html#name-validators), §13.
- `Cache-Control` (`max-age`, `no-store`, `private`, `public`), `Vary`, and `Expires` control caching.
  Source: [RFC 9111](https://www.rfc-editor.org/rfc/rfc9111.html).
- `304` must not contain a body; `ETag` must be stable for a single version of a resource.

### Timeouts and shutdown

- `http.Server` uses `ReadHeaderTimeout` against slowloris, `ReadTimeout` for reading the request,
  `WriteTimeout` for writing the response, `IdleTimeout` for keep-alive, and `MaxHeaderBytes` for headers.
  Source: [net/http Server](https://pkg.go.dev/net/http#Server).
- `WriteTimeout` limits the entire response write time; for SSE/streaming it must be larger
  or managed via `ResponseController`. Source: `net/http` docs, `ResponseController`.
- `Shutdown(ctx)` stops accepting new connections and waits for in-flight requests; after `ctx` expires,
  call `Close()`. Source: [net/http Server.Shutdown](https://pkg.go.dev/net/http#Server.Shutdown).
- `signal.NotifyContext` links SIGINT/SIGTERM to a context. Source: [os/signal](https://pkg.go.dev/os/signal#NotifyContext).
- The shutdown budget must be less than `terminationGracePeriodSeconds` in Kubernetes and
  `stop_grace_period` in Compose; readiness is removed before `Shutdown`.
  Source: [Kubernetes Pod lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/),
  [Compose stop_grace_period](https://docs.docker.com/compose/compose-file/).

### Middleware

- Middleware is `func(http.Handler) http.Handler`; the chain is assembled outside-in, and the response flows
  back out. Source: [net/http Handler](https://pkg.go.dev/net/http#Handler).
- Recovery catches a panic, writes the stack, and returns `500`; `http.ErrAbortHandler` is an intentional abort,
  and it isn't logged as an error. Source: [net/http ErrAbortHandler](https://pkg.go.dev/net/http#pkg-variables),
  [runtime/debug.Stack](https://pkg.go.dev/runtime/debug#Stack).
- A `ResponseWriter` wrapper must preserve `Flusher`, `Hijacker`, and `Pusher`; for timeouts and
  streaming there is `http.ResponseController`.
  Source: [net/http ResponseController](https://pkg.go.dev/net/http#ResponseController).
- Order: recovery on the outside, request ID before logging, CORS before auth (preflight), rate limit before or
  after auth depending on the key (IP vs user).

### JSON and limits

- `http.MaxBytesReader` limits the request body; `json.Decoder.DisallowUnknownFields` catches typos;
  `Content-Type` must be checked, and `id` should come from the path, not the body.
  Source: [net/http MaxBytesReader](https://pkg.go.dev/net/http#MaxBytesReader), [encoding/json](https://pkg.go.dev/encoding/json#Decoder).
- `http.MaxBytesReader` returns an error when exceeded; it must be mapped to `413`.
- For responses, use a stable JSON contract and `Problem Details` (RFC 9457) if you need a
  standardized error format. Source: [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html).

### Idempotency

- `Idempotency-Key` is a client key; the server stores the key, the body hash, and the saved response.
  A retry with the same key and body returns the same response; a different body returns `409`.
- Concurrent requests with the same key must be serialized by a unique index on
  `(user_id, key)`; `ON CONFLICT DO NOTHING RETURNING` doesn't return a row on conflict.
- A TTL for keys is mandatory: otherwise the table grows faster than useful retries arrive.

### Retry, rate limit, circuit breaker

- Retry only for idempotent operations and transient errors (network, `5xx`, `429` with `Retry-After`);
  exponential backoff + jitter + an attempt budget.
- Token bucket allows bursts; fixed window is simpler but has a window boundary; sliding window is more accurate
  but more expensive. In a cluster you need a shared store (Redis + Lua) or a gateway.
- `429` + `Retry-After`; don't retry `400/401/403/404/422`.
- A circuit breaker is not a retry: it stops attempts after a series of errors and tries half-open.

### Security

- CORS is a browser policy, not authentication; CSRF is for cookie-based sessions; JWT must be verified
  by `alg`, `exp`, `iss`, `aud`, key, and rotation.
- Security headers: `Strict-Transport-Security`, `X-Content-Type-Options`, `Content-Security-Policy`,
  `Referrer-Policy`. Source: [OWASP Secure Headers](https://owasp.org/www-project-secure-headers/).
- Passwords use bcrypt/argon2id with an adequate cost; not MD5/SHA-1.
- Limit the body, headers, and read time; don't trust `X-Forwarded-For` from the client.

## Mental models

- **HTTP is a contract, not an RPC.** Method, status code, headers, and body are parts of a single meaning.
- **Idempotency is a property of the operation, not the transport.** Retry doesn't make POST idempotent.
- **A timeout is a budget.** A parent's timeout must be greater than a child's timeout, otherwise you will cancel
  useful work.
- **A cache is a version.** `ETag`/`If-None-Match` is cheaper than re-sending the body.

## Implications for projects

### 01 TaskFlow

- Add a "method → safe/idempotent → retry" table.
- Add `ETag`/`If-Match` for `PATCH /tasks/{id}`; `409` on version mismatch.
- Separate `ReadHeaderTimeout`/`ReadTimeout`/`WriteTimeout`/`IdleTimeout` and explain that
  `WriteTimeout` breaks SSE.
- Add `413` for `MaxBytesReader`, `415` for `Content-Type`, `422` for validation.
- Add a status code table and an error example.
- Add security headers and CORS as a separate item.
- In §3.2 add middleware: signature, chain, recovery, request ID, logging, order.
- In §3.2 add `Shutdown` vs `Close`, the budget, and a shutdown test.

### 07 Gate

- Go deeper on `ReverseProxy`: `Rewrite`, `SetXForwarded`, `FlushInterval`, `ResponseHeaderTimeout`,
  `MaxIdleConnsPerHost`, `ForceAttemptHTTP2`.
- Explain request smuggling: `Content-Length` + `Transfer-Encoding`, header limits.
- Rate limit: token bucket vs fixed/sliding window, Redis Lua.

## Misconceptions

- "POST can be retried if it 'usually' doesn't create a duplicate." No, only with an idempotency key.
- "401 and 403 are the same thing." No: authentication vs authorization.
- "`WriteTimeout` can be set small for all handlers." For streaming, it cannot.
- "CORS protects the API." No, CORS is a browser policy.
- "Signing a JWT is enough." You must verify the algorithm, expiry, issuer, audience, and keys.

## Open questions

- Does project 01 need a full OpenAPI-first approach, or is OpenAPI at the end enough?
- Use `Problem Details` (RFC 9457) or a custom error format?
- Is `ETag` needed for the task list, or only for a single task?

## Sources

- [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9111: HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html)
- [RFC 9457: Problem Details](https://www.rfc-editor.org/rfc/rfc9457.html)
- [net/http](https://pkg.go.dev/net/http)
- [net/http/httptest](https://pkg.go.dev/net/http/httptest)
- [net/http ResponseController](https://pkg.go.dev/net/http#ResponseController)
- [runtime/debug](https://pkg.go.dev/runtime/debug)
- [encoding/json](https://pkg.go.dev/encoding/json)
- [os/signal](https://pkg.go.dev/os/signal)
- [Kubernetes Pod lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
- [Docker Compose file](https://docs.docker.com/compose/compose-file/)
- [OWASP Secure Headers](https://owasp.org/www-project-secure-headers/)
