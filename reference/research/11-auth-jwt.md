# Research: JWT and authentication

**Date:** 11.12.2026
**Projects:** 01 (TaskFlow), 03 (auth service), 07 (JWT vs mTLS)
**Status:** applied to 01 §3.9
**Version:** `golang-jwt/jwt/v5` v5.4.0 (pkg.go.dev, 30.11.2026).

## Questions

1. What is a JWT made of and what exactly gets signed?
2. Which claims are required and what happens if they are not verified?
3. Which methods does `golang-jwt/jwt/v5` provide and which options enable checks?
4. How does HS256 differ from RS256/EdDSA and when to choose which?
5. How do refresh, rotation, and access-token revocation work?
6. Where to store the token on the client and what are the risks of each option?

## Facts

### Structure

- A JWT has three base64url parts: `header.payload.signature`. The header sets `alg` (and `kid`), the payload
  holds claims, and the signature is the signature. Source: [RFC 7519 §3](https://www.rfc-editor.org/rfc/rfc7519.html#section-3).
- Base64url is encoding, not encryption: the payload is readable without the key. Do not put secrets or PII
  in claims. Source: RFC 7519 §3, §4.
- Standard claims: `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, `jti`.
  Source: [RFC 7519 §4.1](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1).
- `alg: none` and algorithm confusion (key confusion) are well-known attacks; verify the algorithm
  against an allowlist, not against the value from the token.
  Source: [RFC 8725 §2.1, §3.1](https://www.rfc-editor.org/rfc/rfc8725.html).

### `golang-jwt/jwt/v5`

- `NewWithClaims(method, claims, opts ...TokenOption) *Token` — create a token;
  `Token.SignedString(key)` — sign it.
  Source: [pkg.go.dev/golang-jwt/jwt/v5](https://pkg.go.dev/github.com/golang-jwt/jwt/v5#NewWithClaims).
- `ParseWithClaims(tokenString, claims, keyFunc, opts ...ParserOption)` — parse and verify;
  `Parse` — the same into `MapClaims`.
  Source: [pkg.go.dev ParseWithClaims](https://pkg.go.dev/github.com/golang-jwt/jwt/v5#ParseWithClaims).
- `ParserOption`: `WithValidMethods`, `WithIssuer`, `WithAudience`, `WithSubject`,
  `WithExpirationRequired`, `WithIssuedAt`, `WithNotBeforeRequired`, `WithLeeway`, `WithTimeFunc`,
  `WithoutClaimsValidation`.
  Source: [pkg.go.dev ParserOption](https://pkg.go.dev/github.com/golang-jwt/jwt/v5#ParserOption).
- Errors: `ErrTokenExpired`, `ErrTokenMalformed`, `ErrTokenSignatureInvalid`, `ErrTokenNotValidYet`,
  `ErrTokenInvalidAudience`, `ErrTokenInvalidIssuer`, `ErrTokenRequiredClaimMissing`.
  Source: [pkg.go.dev Variables](https://pkg.go.dev/github.com/golang-jwt/jwt/v5#pkg-variables).
- `jwt.WithTimeFunc` fixes time in tests; `jwt.WithLeeway` sets the clock-skew tolerance.
  Source: pkg.go.dev ParserOption.

### HS256 vs RS256/EdDSA

- HS256 — a single shared secret; suitable for a single service.
- RS256/EdDSA — the private key signs, the public key verifies; convenient for multiple services and
  rotation via `kid`. Source: RFC 7519 §3.1, RFC 8725 §3.1.

### Refresh and revocation

- The access token is short-lived (15–30 minutes); the refresh token is long-lived, stored in the DB as a hash, and
  rotated on every refresh.
- JWT cannot do instant stateless revocation: you need a denylist by `jti` until `exp` or a
  `sessions.revoked_at` table.
- Reuse of an old refresh token is a sign of compromise; the session is revoked.

### Client-side storage

- `Authorization: Bearer` in tab memory does not survive a reload, but is inaccessible to XSS via
  `localStorage`.
- An `httpOnly` + `Secure` cookie protects against XSS, but requires CSRF protection.
- `localStorage` is accessible to any script on the page; a bad choice for an admin panel.

## Implications for projects

### 01 TaskFlow

- §3.9: table of functions `IssueAccess`, `IssueRefresh`, `ParseAccess`, `Refresh`, `Revoke`,
  `AuthMiddleware`, `RequireRole`.
- §3.9: table of `golang-jwt/jwt/v5` methods and `ParserOption`.
- §3.9: verified HS256 example on stdlib (simplified) and a production snippet using the library.
- §3.9: middleware with `Authorization: Bearer`, `401` + `WWW-Authenticate`, claims in context.
- M3: refresh in the DB with rotation and logout/revoke; access TTL 15–30 minutes.

### 03 Mesh / 07 Gate

- 03: the auth service can issue JWTs; interceptors verify them between services.
- 07: JWT is user authentication; mTLS is transport authentication. Do not mix them.

## Misconceptions

- "JWT is encrypted." No, the payload is only encoded.
- "The signature is enough." You need `alg`, `exp`, `iss`, `aud`, `kid`.
- "A JWT can be revoked instantly." Only with a stateful denylist/session.
- "The refresh token does not need rotation." Then a stolen refresh token lives long.
- "`localStorage` is safe." XSS can read it.

## Sources

- [RFC 7519: JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519.html)
- [RFC 8725: JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html)
- [golang-jwt/jwt/v5](https://pkg.go.dev/github.com/golang-jwt/jwt/v5)
- [OWASP JWT Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Cheat_Sheet.html)
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
