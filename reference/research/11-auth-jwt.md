# Research: JWT и аутентификация

**Дата:** 11.12.2026
**Проекты:** 01 (TaskFlow), 03 (auth-сервис), 07 (JWT vs mTLS)
**Статус:** applied to 01 §3.9
**Версия:** `golang-jwt/jwt/v5` v5.4.0 (pkg.go.dev, 30.11.2026).

## Вопросы

1. Из чего состоит JWT и что именно подписывается?
2. Какие claims обязательны и что будет, если их не проверять?
3. Какие методы даёт `golang-jwt/jwt/v5` и какие опции включают проверки?
4. Чем HS256 отличается от RS256/EdDSA и когда какой выбирать?
5. Как работает refresh, rotation и отзыв access-токена?
6. Где хранить токен на клиенте и какие риски у каждого варианта?

## Факты

### Структура

- JWT — три base64url-части: `header.payload.signature`. Header задаёт `alg` (и `kid`), payload —
  claims, signature — подпись. Источник: [RFC 7519 §3](https://www.rfc-editor.org/rfc/rfc7519.html#section-3).
- Base64url — кодирование, не шифрование: payload читается без ключа. Секреты и PII в claims не
  кладут. Источник: RFC 7519 §3, §4.
- Стандартные claims: `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, `jti`.
  Источник: [RFC 7519 §4.1](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1).
- `alg: none` и алгоритмная путаница (key confusion) — известные атаки; алгоритм проверяют по
  белому списку, а не по значению из токена.
  Источник: [RFC 8725 §2.1, §3.1](https://www.rfc-editor.org/rfc/rfc8725.html).

### `golang-jwt/jwt/v5`

- `NewWithClaims(method, claims, opts ...TokenOption) *Token` — создать токен;
  `Token.SignedString(key)` — подписать.
  Источник: [pkg.go.dev/golang-jwt/jwt/v5](https://pkg.go.dev/github.com/golang-jwt/jwt/v5#NewWithClaims).
- `ParseWithClaims(tokenString, claims, keyFunc, opts ...ParserOption)` — разобрать и проверить;
  `Parse` — то же в `MapClaims`.
  Источник: [pkg.go.dev ParseWithClaims](https://pkg.go.dev/github.com/golang-jwt/jwt/v5#ParseWithClaims).
- `ParserOption`: `WithValidMethods`, `WithIssuer`, `WithAudience`, `WithSubject`,
  `WithExpirationRequired`, `WithIssuedAt`, `WithNotBeforeRequired`, `WithLeeway`, `WithTimeFunc`,
  `WithoutClaimsValidation`.
  Источник: [pkg.go.dev ParserOption](https://pkg.go.dev/github.com/golang-jwt/jwt/v5#ParserOption).
- Ошибки: `ErrTokenExpired`, `ErrTokenMalformed`, `ErrTokenSignatureInvalid`, `ErrTokenNotValidYet`,
  `ErrTokenInvalidAudience`, `ErrTokenInvalidIssuer`, `ErrTokenRequiredClaimMissing`.
  Источник: [pkg.go.dev Variables](https://pkg.go.dev/github.com/golang-jwt/jwt/v5#pkg-variables).
- `jwt.WithTimeFunc` фиксирует время в тестах; `jwt.WithLeeway` задаёт допуск на расхождение часов.
  Источник: pkg.go.dev ParserOption.

### HS256 vs RS256/EdDSA

- HS256 — один общий секрет; подходит для одного сервиса.
- RS256/EdDSA — приватный ключ подписывает, публичный проверяет; удобно для нескольких сервисов и
  ротации через `kid`. Источник: RFC 7519 §3.1, RFC 8725 §3.1.

### Refresh и отзыв

- Access-токен короткоживущий (15–30 минут); refresh — долгоживущий, хранится в БД хешем и
  ротируется при каждом обновлении.
- JWT не умеет мгновенный отзыв без состояния: нужен denylist по `jti` до `exp` или таблица
  `sessions.revoked_at`.
- Повторное использование старого refresh — сигнал компрометации; сессия отзывается.

### Хранение на клиенте

- `Authorization: Bearer` в памяти вкладки не переживает перезагрузку, но недоступен XSS через
  `localStorage`.
- `httpOnly` + `Secure` cookie защищает от XSS, но требует CSRF-защиты.
- `localStorage` доступен любому скрипту на странице; для админки — плохой выбор.

## Следствия для проектов

### 01 TaskFlow

- §3.9: таблица функций `IssueAccess`, `IssueRefresh`, `ParseAccess`, `Refresh`, `Revoke`,
  `AuthMiddleware`, `RequireRole`.
- §3.9: таблица методов `golang-jwt/jwt/v5` и `ParserOption`.
- §3.9: verified-пример HS256 на stdlib (упрощение) и production-фрагмент на библиотеке.
- §3.9: middleware с `Authorization: Bearer`, `401` + `WWW-Authenticate`, claims в context.
- M3: refresh в БД с rotation и logout/revoke; access TTL 15–30 минут.

### 03 Mesh / 07 Gate

- 03: auth-сервис может выпускать JWT; интерсепторы проверяют его между сервисами.
- 07: JWT — пользовательская аутентификация; mTLS — транспортная. Не смешивать.

## Заблуждения

- «JWT зашифрован». Нет, payload только закодирован.
- «Подписи достаточно». Нужны `alg`, `exp`, `iss`, `aud`, `kid`.
- «JWT можно мгновенно отозвать». Только с stateful denylist/session.
- «Refresh можно не ротировать». Тогда украденный refresh живёт долго.
- «`localStorage` безопасен». XSS читает его.

## Источники

- [RFC 7519: JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519.html)
- [RFC 8725: JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html)
- [golang-jwt/jwt/v5](https://pkg.go.dev/github.com/golang-jwt/jwt/v5)
- [OWASP JWT Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Cheat_Sheet.html)
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
