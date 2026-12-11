# Research: HTTP, API и надёжность

**Дата:** 08.12.2026
**Проекты:** 01 (основной), 07 (proxy)
**Статус:** draft

## Вопросы

1. Какие методы safe/idempotent и какие коды что значат?
2. Как работают `ETag`/`If-Match`/`If-None-Match` и кэширование?
3. Какие таймауты обязательны для `http.Server`?
4. Как сделать идемпотентный POST и корректный retry?
5. Какие лимиты и security headers нужны API?

## Факты

### Методы и коды

- **Safe** методы не меняют состояние: `GET`, `HEAD`, `OPTIONS`, `TRACE`.
  **Idempotent** методы дают тот же эффект при повторе: `GET`, `HEAD`, `PUT`, `DELETE`, `OPTIONS`, `TRACE`.
  `POST` не safe и не idempotent. Источник: [RFC 9110 §9](https://www.rfc-editor.org/rfc/rfc9110.html#name-method-definitions).
- `201 Created` обычно сопровождается `Location`; `202 Accepted` — работа принята, но не завершена;
  `204 No Content` — успех без тела. Источник: [RFC 9110 §15](https://www.rfc-editor.org/rfc/rfc9110.html#name-status-codes).
- `401 Unauthorized` — нет/невалидна аутентификация; `403 Forbidden` — аутентификация есть, прав нет;
  `404 Not Found` — ресурса нет (или скрываем существование); `409 Conflict` — конфликт состояния/версии;
  `422 Unprocessable Content` — синтаксис валиден, семантика нет; `429 Too Many Requests` — rate limit.
  Источник: RFC 9110 §15.
- `Retry-After` допустим в `429` и `503`; это подсказка клиенту, а не гарантия.
  Источник: [RFC 9110 §10.2.3](https://www.rfc-editor.org/rfc/rfc9110.html#name-retry-after).

### Кэширование и условные запросы

- `ETag` — валидатор версии ресурса; `If-None-Match` позволяет вернуть `304 Not Modified`;
  `If-Match` защищает от потерянных обновлений (optimistic concurrency).
  Источник: [RFC 9110 §8.8](https://www.rfc-editor.org/rfc/rfc9110.html#name-validators), §13.
- `Cache-Control` (`max-age`, `no-store`, `private`, `public`), `Vary`, `Expires` управляют кэшем.
  Источник: [RFC 9111](https://www.rfc-editor.org/rfc/rfc9111.html).
- `304` не должен содержать тело; `ETag` должен быть стабильным для одной версии ресурса.

### Таймауты и shutdown

- `http.Server` использует `ReadHeaderTimeout` против slowloris, `ReadTimeout` на чтение запроса,
  `WriteTimeout` на запись ответа, `IdleTimeout` для keep-alive, `MaxHeaderBytes` для заголовков.
  Источник: [net/http Server](https://pkg.go.dev/net/http#Server).
- `WriteTimeout` ограничивает всё время записи ответа; для SSE/streaming он должен быть больше
  или управляться через `ResponseController`. Источник: `net/http` docs, `ResponseController`.
- `Shutdown(ctx)` перестаёт принимать новые соединения и ждёт in-flight запросы; после `ctx` —
  `Close()`. Источник: [net/http Server.Shutdown](https://pkg.go.dev/net/http#Server.Shutdown).
- `signal.NotifyContext` связывает SIGINT/SIGTERM с context. Источник: [os/signal](https://pkg.go.dev/os/signal#NotifyContext).
- Бюджет shutdown должен быть меньше `terminationGracePeriodSeconds` в Kubernetes и
  `stop_grace_period` в Compose; readiness снимается до `Shutdown`.
  Источник: [Kubernetes Pod lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/),
  [Compose stop_grace_period](https://docs.docker.com/compose/compose-file/).

### Middleware

- Middleware — `func(http.Handler) http.Handler`; цепочка собирается снаружи внутрь, ответ идёт
  обратно. Источник: [net/http Handler](https://pkg.go.dev/net/http#Handler).
- Recovery ловит panic, пишет stack и отдаёт `500`; `http.ErrAbortHandler` — намеренный обрыв,
  его не логируют как ошибку. Источник: [net/http ErrAbortHandler](https://pkg.go.dev/net/http#pkg-variables),
  [runtime/debug.Stack](https://pkg.go.dev/runtime/debug#Stack).
- Обёртка `ResponseWriter` должна сохранять `Flusher`, `Hijacker`, `Pusher`; для таймаутов и
  streaming есть `http.ResponseController`.
  Источник: [net/http ResponseController](https://pkg.go.dev/net/http#ResponseController).
- Порядок: recovery снаружи, request ID до logging, CORS до auth (preflight), rate limit до или
  после auth в зависимости от ключа (IP vs user).

### JSON и лимиты

- `http.MaxBytesReader` ограничивает тело запроса; `json.Decoder.DisallowUnknownFields` ловит опечатки;
  `Content-Type` нужно проверять, а `id` брать из path, не из body.
  Источник: [net/http MaxBytesReader](https://pkg.go.dev/net/http#MaxBytesReader), [encoding/json](https://pkg.go.dev/encoding/json#Decoder).
- `http.MaxBytesReader` возвращает ошибку при превышении; её нужно маппить в `413`.
- Для ответов используйте стабильный JSON-контракт и `Problem Details` (RFC 9457), если нужен
  стандартизированный формат ошибок. Источник: [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html).

### Идемпотентность

- `Idempotency-Key` — клиентский ключ; сервер хранит ключ, хеш тела и сохранённый ответ.
  Повтор с тем же ключом и телом возвращает тот же ответ; другое тело — `409`.
- Конкурентные запросы с одним ключом должны сериализоваться уникальным индексом
  `(user_id, key)`; `ON CONFLICT DO NOTHING RETURNING` не возвращает строку при конфликте.
- TTL ключей обязателен: иначе таблица растёт быстрее, чем приходят полезные повторы.

### Retry, rate limit, circuit breaker

- Retry — только для идемпотентных операций и временных ошибок (сеть, `5xx`, `429` с `Retry-After`);
  exponential backoff + jitter + бюджет попыток.
- Token bucket допускает burst; fixed window проще, но имеет границу окна; sliding window точнее,
  но дороже. В кластере нужен общий store (Redis + Lua) или gateway.
- `429` + `Retry-After`; не retry'те `400/401/403/404/422`.
- Circuit breaker — не retry: он прекращает попытки после серии ошибок и пробует half-open.

### Безопасность

- CORS — политика браузера, не аутентификация; CSRF — для cookie-based сессий; JWT нужно проверять
  по `alg`, `exp`, `iss`, `aud`, ключу и rotation.
- Security headers: `Strict-Transport-Security`, `X-Content-Type-Options`, `Content-Security-Policy`,
  `Referrer-Policy`. Источник: [OWASP Secure Headers](https://owasp.org/www-project-secure-headers/).
- Пароли — bcrypt/argon2id с адекватной стоимостью; не MD5/SHA-1.
- Ограничивайте тело, заголовки, время чтения; не доверяйте `X-Forwarded-For` от клиента.

## Mental models

- **HTTP — контракт, а не RPC.** Метод, код, заголовки и тело — части одного смысла.
- **Идемпотентность — свойство операции, а не транспорта.** Retry не делает POST идемпотентным.
- **Таймаут — бюджет.** Таймаут родителя должен быть больше таймаута ребёнка, иначе вы отмените
  полезную работу.
- **Кэш — это версия.** `ETag`/`If-None-Match` дешевле, чем повторная передача тела.

## Следствия для проектов

### 01 TaskFlow

- Добавить таблицу «метод → safe/idempotent → retry».
- Добавить `ETag`/`If-Match` для `PATCH /tasks/{id}`; `409` при несовпадении версии.
- Разделить `ReadHeaderTimeout`/`ReadTimeout`/`WriteTimeout`/`IdleTimeout` и объяснить, что
  `WriteTimeout` ломает SSE.
- Добавить `413` для `MaxBytesReader`, `415` для `Content-Type`, `422` для валидации.
- Добавить таблицу кодов и пример ошибки.
- Добавить security headers и CORS как отдельный пункт.
- В §3.2 добавить middleware: сигнатура, цепочка, recovery, request ID, logging, порядок.
- В §3.2 добавить `Shutdown` vs `Close`, бюджет и тест на shutdown.

### 07 Gate

- Углубить `ReverseProxy`: `Rewrite`, `SetXForwarded`, `FlushInterval`, `ResponseHeaderTimeout`,
  `MaxIdleConnsPerHost`, `ForceAttemptHTTP2`.
- Объяснить request smuggling: `Content-Length` + `Transfer-Encoding`, лимиты заголовков.
- Rate limit: token bucket vs fixed/sliding window, Redis Lua.

## Заблуждения

- «POST можно retry, если он “обычно” не создаёт дубль». Нет, только с idempotency key.
- «401 и 403 — одно и то же». Нет: аутентификация vs авторизация.
- «`WriteTimeout` можно ставить маленьким для всех ручек». Для streaming — нельзя.
- «CORS защищает API». Нет, CORS — политика браузера.
- «JWT достаточно подписать». Нужно проверять алгоритм, срок, issuer, audience и ключи.

## Открытые вопросы

- Нужен ли в проекте 01 полноценный OpenAPI-first подход или достаточно OpenAPI в конце?
- Использовать `Problem Details` (RFC 9457) или собственный формат ошибок?
- Нужен ли `ETag` для списка задач или только для одной задачи?

## Источники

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
