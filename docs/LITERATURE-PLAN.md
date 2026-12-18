# LITERATURE-PLAN: plan for expanding the Middle Go theory

**Date:** 11.12.2026
**Status:** working plan. Replenished with user topics; one topic = one card.
**Scope:** `projects/01-taskflow/PROJECT.md` §3 and M0–M3, `GLOSSARY.md`, `docs/CONCEPT-MAP.md`,
`reference/research/*.md`; if needed — `lessons/0010-qa.html` and
`reference/go-cheatsheet.html` (in a separate pass, see §4.6).
**Related documents:** [`BOOK_CONTEXT.md`](../BOOK_CONTEXT.md) (source of truth),
[`docs/STYLE-GUIDE.md`](./STYLE-GUIDE.md) (section contract),
[`docs/AI-WORKFLOW.md`](./AI-WORKFLOW.md) (prompt and verifiable examples),
[`OUTLINE.md`](../OUTLINE.md) (structure), [`GLOSSARY.md`](../GLOSSARY.md) (terms),
[`docs/CONCEPT-MAP.md`](./CONCEPT-MAP.md) (topic depth), [`AUDIT_REPORT.md`](../AUDIT_REPORT.md)
(gap history).

---

## 0. Quick start

1. The user adds a topic to §2.3.
2. The agent turns it into a card using the §7 template and puts it in the §5 backlog.
3. To start, choose a package: `A` (M0) — `L-05, L-06, L-07`; `B` (M1) — `L-03, L-04,
   L-01`; `C` (M3) — `L-02`.
4. Insert the prompt from §8 and replace the list of cards.
5. Accept the work according to §9 and record the result in the §10 log.

If you are unsure where to start, pick package `B`: it gives the biggest improvement for chapter 01
(middleware, shutdown, `slog`).

---

## 1. Purpose

This document is a **technical specification for a research agent**, not a finished chapter.
The user adds a topic, and the agent:

1. conducts research using primary sources;
2. writes a research note with a date and links;
3. integrates the material into the chapter's canonical Markdown;
4. links the new text with neighboring sections and terms;
5. rebuilds the HTML and runs checks;
6. returns a report: what changed, which sources were used, what risks exist.

**What this plan does not do:** it does not rewrite the chapter wholesale, does not change the numbering of §1–§7 and
M0–M6, does not edit the generated `theory.html`/`plan.html` by hand, and does not add
entities or dependencies that do not exist in `BOOK_CONTEXT.md`.

**Success criterion:** after reading a section, the reader can explain the mechanics, reproduce the example,
name the failure modes, and answer the question "why this way and not otherwise"; every claim
is backed by a source or marked as a simplification.

---

## 2. How to replenish the plan

### 2.1. Minimum input

The user can send a topic as a single line, for example:

> "add something about `log/slog` and a custom handler"

The agent must:

1. find the topic in the §5 backlog;
2. if there is no card — create one using the §7 template and assign the next `L-NN`;
3. clarify only what is necessary to write: chapter, section, audience, scope;
4. not start research until "Where" and "Acceptance" are fixed.

### 2.2. Replenishment rules

- **IDs are not reused.** A new topic gets the next free number, even if an old one
  is closed or canceled.
- **One card — one atomic pass.** If a topic splits into two (for example, "JWT" and
  "refresh/revocation"), two cards are created with links to each other.
- **Priority:** `P0` — blocks a milestone; `P1` — needed for chapter completeness; `P2` — improvement.
- **Package** — a set of cards that edit neighboring sections and are done in one pass
  to avoid merge conflicts: `A` (M0, infrastructure), `B` (M1, HTTP skeleton), `C` (M3, auth).
- **Dependencies** are recorded explicitly: `L-06` depends on `L-05`; `L-01` and `L-03` share the request ID.
- **Statuses:** `idea` → `ready` → `in-progress` → `review` → `done` → `blocked`.
- **Markdown is the source of truth.** HTML is generated; edits to HTML will be lost.

### 2.3. Incoming topics

The user adds new topics here before they become cards:

| № | User topic | Date | Status |
|---:|---|---|---|
| 1 | `log/slog`: methods, example, handler, what to compare inside | 11.12.2026 | → L-01 |
| 2 | JWT: functions, purpose, methods, example | 11.12.2026 | → L-02 |
| 3 | Middleware beyond handler: recovery, logging, and others | 11.12.2026 | → L-03 |
| 4 | Graceful shutdown: meaning and simple example | 11.12.2026 | → L-04 |
| 5 | `docker-compose.yml`: what to specify and which parameters | 11.12.2026 | → L-05 |
| 6 | Starting the DB: what needs to be added | 11.12.2026 | → L-06 |
| 7 | GitHub Actions workflow skeleton: what it is and what is needed | 11.12.2026 | → L-07 |

---

## 3. Agent operating procedure

### 3.1. Step 0. Read the canon

Mandatory, before the first edit:

1. `BOOK_CONTEXT.md` — style, stack, versions, glossary, entities.
2. `docs/STYLE-GUIDE.md` — §3.x contract, scope, language, claim-evidence.
3. `OUTLINE.md` — where the section sits in the chapter and its links to neighbors.
4. `GLOSSARY.md` — how to name terms.
5. The target `projects/NN-*/PROJECT.md` — current text, neighboring §3.x, M-plan.
6. `docs/CONCEPT-MAP.md` — current topic depth and gaps.

If a topic is already closed in `AUDIT_REPORT.md` as `closed`, that does not mean "do not touch": the card
may require **deepening** (depth 2 → 3/4) rather than re-creation.

### 3.2. Step 1. Record the current state

In the report and in the research note, state:

- what already exists (paragraphs, examples, sources);
- what is missing relative to the card;
- which neighboring sections will be affected;
- which terms will need to be added to the glossary.

This protects against duplicates: chapter 01 already has graceful shutdown, compose, CI, and basic JWT.
The task is not to rewrite from scratch, but to **supplement and link**.

### 3.3. Step 2. Research

1. Sources — primary sources only: `go.dev`, `pkg.go.dev`, `rfc-editor.org`,
   `postgresql.org`, `docs.docker.com`, `docs.github.com`, project READMEs.
2. One fact — one source; the link sits next to the claim, not "somewhere at the end".
3. Versions are recorded per `BOOK_CONTEXT.md` §2.1 and checked on the research date:
   Go 1.27, PostgreSQL 19, `golang-jwt/jwt/v5`, Compose v2, GitHub Actions.
4. If an API/flag/behavior is not confirmed — the wording is weakened or removed.
5. The research note is written to `reference/research/`:
   - L-01, L-03, L-04 → a section in `01-go-runtime.md` or `02-http-api.md`;
   - L-02 → a section in `02-http-api.md` (auth) or a new `11-auth-jwt.md`;
   - L-05–L-07 → a new `12-infra-ci.md`.
   In the note: date, question, short answers, links, implications for the chapter, open questions.
   `reference/research/index.md` is updated if a new file appears.
6. Blog retellings, Stack Overflow, and compilation articles are not sources. They can only
   suggest what to look for.

#### 3.3.1. Research note format

```markdown
## <Topic>

- **Date:** DD.MM.YYYY
- **Question:** what exactly are we checking.
- **Short answer:** 2–4 sentences.
- **Details:** signatures, behavior, versions, limitations.
- **Implications for the chapter:** what to add, what to remove, where to link.
- **Sources:** link 1 (what it confirms), link 2.
- **Open questions:** what remains unconfirmed.
```

### 3.4. Step 3. Section draft

Every key §3.x is assembled using the full `STYLE-GUIDE.md` §3.1 template:

1. **Why you need to know this** — the problem and its place in the project.
2. **Mental model** — an image you can use to predict behavior.
3. **Mechanics** — steps, states, guarantees, limitations.
4. **Worked example** — input → step → result → verification.
5. **Failure modes** — cause → symptom → how to fix.
6. **Trade-offs** — "solution / pros / cons / when to choose" table.
7. **Check yourself** — 1–2 retrieval questions.
8. **Sources** — 1–3 annotated primary sources.

An overview topic uses the short §3.2 template (100–150 words). A key topic uses 250–400 words per
subsection; if it does not fit, split it into two subsections rather than compressing the mechanics.

### 3.5. Step 4. Coherence

This is a mandatory part, not "polish":

- **Transitions.** Every new subsection starts with one sentence that explains
  why it follows the previous one (cause, contrast, consequence, limitation). Do not start
  with "Now let's look at".
- **Cross-links.** New text links to related sections and accepts links from them:
  §3.2 (HTTP/middleware) ↔ §3.9 (auth) ↔ §3.10 (logs) ↔ §3.7 (Docker/CI).
- **One canonical section.** If a topic already exists elsewhere, do not copy it: link to it
  and add a short clarification. For example, request ID lives in §3.10, and middleware only calls
  `slog.With`.
- **Terms.** A new term is defined on first use and checked against `GLOSSARY.md`;
  if it is not there — add a row to the relevant table rather than explaining it only in the chapter.
- **Consistent naming.** `handler`, `middleware`, `Handler`, `Record`, `claims`, `service`,
  `healthcheck` — as in `BOOK_CONTEXT.md` §3 and the existing text.
- **No code duplicates.** The same example should not appear in §3.2, §3.7, and §3.10 in three
  variants. Pick a home, and make the rest a link.

### 3.6. Step 5. Code examples

- A full `package main` using stdlib only; the first line is `// verified: go build` or
  `// verified: go test`. Such an example must build in `scripts/check_go_examples.py`.
- A snippet with an external package (`golang-jwt`, `pgx`, `chi`, `kgo`, `grpc`,
  `controller-runtime`) is not marked `verified`: it is an illustration, not a verifiable artifact.
- If a topic needs "how it works under the hood", you may give a stdlib implementation
  (for example, HS256 JWT using `crypto/hmac`), but mark it as a "simplification" and explain what it lacks.
- No invented functions, flags, or fields. If a signature is not confirmed — give
  pseudocode with a note or only a textual description.
- Secrets — placeholders only (`<secret>`, `${JWT_SECRET}`), never real values.
- Error/command output — in a separate `text` block, with the expected result.

### 3.7. Step 6. Related updates

| Document | When to update | What exactly |
|---|---|---|
| `GLOSSARY.md` | new term | row `Term / how we write it / definition / do not confuse with` |
| `BOOK_CONTEXT.md` §3.2 | new project entity | only if it actually appears in the text |
| `docs/CONCEPT-MAP.md` | topic became deeper | raise the depth score and remove the gap |
| `OUTLINE.md` | new §3.x | add a row to the chapter table (only with permission) |
| `AUDIT_REPORT.md` | gap closed/deepened | status + evidence, do not delete rows |
| `lessons/0010-qa.html` | question became typical | separate pass; HTML is not generated from Markdown |
| `reference/go-cheatsheet.html` | quick snippet needed | separate pass; `book-editor` does not write to `reference/*.html` |

### 3.8. Step 7. Build and checks

```bash
python3 scripts/build_theory.py            # theory.html and plan.html from PROJECT.md
python3 scripts/build_glossary.py          # reference/glossary.html
python3 scripts/build_reading_time.py      # docs/READING-TIME.md
python3 scripts/check_links.py             # local links and anchors
python3 scripts/check_go_examples.py       # compile verified examples
python3 scripts/build_site_meta.py         # search-index, sitemap, robots, 404
python3 scripts/check_shell.py             # header, meta, one h1
node --check assets/*.js
```

If the agent is not allowed to run a shell (for example, `book-editor`), it must put these
commands in the "Needs verification" section of the report rather than claim everything is green.

### 3.9. Step 8. Report

Format — six blocks, no introductions:

1. **What was done** — cards, sections, scope.
2. **Sources** — one per key claim, with a date.
3. **Changes** — what was → what became, by subsection.
4. **Coherence** — which links were added, which duplicates were removed.
5. **Risks** — versions, links, HTML, unconfirmed facts.
6. **Needs verification** — commands and places that the main agent must run.

---

## 4. Canon, style, and constraints

### 4.1. Files

- **Canon:** `projects/01-taskflow/PROJECT.md` (Markdown).
- **Generated:** `projects/01-taskflow/theory.html`, `plan.html` — do not edit.
- **Reference docs:** `reference/go-cheatsheet.html`, `lessons/*.html` — hand-written HTML; only
  someone with permission writes there. For `book-editor` this is forbidden (§7 of its prompt).
- **Research:** `reference/research/*.md` — allowed and encouraged; this is the evidence base.

### 4.2. Versions

| Technology | Version | Where to check |
|---|---|---|
| Go | 1.27 | `BOOK_CONTEXT.md` §2.1, `go.dev/dl` |
| `log/slog` | stdlib Go 1.21+ | `pkg.go.dev/log/slog` |
| `golang-jwt/jwt` | v5 (confirm patch) | `pkg.go.dev/github.com/golang-jwt/jwt/v5` |
| PostgreSQL | 19 (`postgres:19-alpine`) | `BOOK_CONTEXT.md` §2.1, Docker Hub |
| Compose | v2, Compose Spec | `docs.docker.com/compose/compose-file/` |
| GitHub Actions | current syntax | `docs.github.com/en/actions` |

Include a version in the text only if it changes behavior. Otherwise — "current stable" and a link.

### 4.3. Language and scope

- Text — Russian; code, names, commands, configs — English.
- One paragraph — one idea; average sentence length < 25 words; no more than 6 sentences.
- Chapter 01 is already close to the upper scope limit. Therefore:
  - in `PROJECT.md` — mental model, mechanics, one worked example, failure modes, trade-offs;
  - full API tables and "cheat sheet" lists — in `reference/go-cheatsheet.html` or in a
    research note, with a link from the chapter;
  - do not duplicate the same code across three sections.
- If new material does not fit the chapter budget — propose splitting: a new `§3.x`
  with an `OUTLINE.md` update rather than bloating the existing section.

### 4.4. Claim-evidence

| Claim type | How to format |
|---|---|
| Fact from a specification | inline link to RFC/docs + paraphrase |
| Library behavior | `pkg.go.dev` + version |
| Number/benchmark | measurement conditions + source + date |
| Opinion/recommendation | "opinion" note + why |
| Course simplification | "simplification" note + what exactly is simplified |

If a claim cannot be confirmed — weaken or remove it.

### 4.5. Terminological precision

User wording may be imprecise; the agent must bring it to the canon:

- "methods besides handlers" → **middleware** (a wrapper around `http.Handler`); recovery and
  logging are middleware. In gRPC the analogue is an **interceptor**.
- "handler" → `http.Handler`/`HandlerFunc` (endpoint) vs `slog.Handler` (log
  sink). These are different interfaces; do not confuse them.
- "JWT functions" → service functions (`IssueAccess`, `ParseAccess`, …) vs library methods
  (`NewWithClaims`, `ParseWithClaims`, …). Distinguish them in the text.
- "workflow skeleton" → a workflow file with a `build` job that runs on `push` and
  `pull_request` but does not yet contain build steps; it must produce a green status.

### 4.6. Tool limitations

- `book-editor` can `webfetch` only domains from its allowlist. For L-05–L-07 you need
  `docs.docker.com`, `docs.github.com`, `hub.docker.com`; they are not on the list. Options:
  1. extend the agent's allowlist (a deliberate config change);
  2. run these cards with a general agent that has `webfetch`;
  3. collect facts manually and pass them to the agent as a research note.
- `book-editor` does not run a shell. Builds and checks are performed by the main agent or a human.
- If `reference/go-cheatsheet.html` or `lessons/0010-qa.html` is edited, that is a separate
  pass with a different agent/permission; state in the report what remains.

---

## 5. Backlog

### 5.1. Current cards

| ID | Topic | Where | Priority | Package | Scope | Depends on | Status |
|---|---|---|---|---|---|---|---|
| L-01 | `log/slog`: methods, handler, examples | 01 §3.10 | P0 | B (M1) | 700–900 words, 2 examples | L-03 (request ID) | done |
| L-02 | JWT: purpose, functions, API, example | 01 §3.9 | P0 | C (M3) | 600–800 words, 2 examples | L-03 (middleware) | done |
| L-03 | Middleware: recovery, logging, and others | 01 §3.2 | P0 | B (M1) | 500–700 words, 2 examples | — | done |
| L-04 | Graceful shutdown: meaning and example | 01 §3.2 | P1 | B (M1) | 300–450 words, existing example | L-03 | done |
| L-05 | `docker-compose.yml`: keys and startup | 01 §3.7 | P1 | A (M0) | 500–700 words, 1 yaml | — | done |
| L-06 | PostgreSQL in compose: starting the DB | 01 §3.7 + M0/M2 | P1 | A (M0) | 350–500 words, 1 yaml | L-05 | done |
| L-07 | GitHub Actions: skeleton and CI | 01 §3.7 + M0 | P1 | A (M0) | 400–550 words, 1 yaml | — | done |

### 5.2. Execution order

Recommended packages so you do not edit the same paragraphs twice:

1. **Package A (M0, infrastructure):** L-05 → L-06 → L-07.
   First explain compose, then the DB inside it, then the workflow. All three live in §3.7 and
   M0; one pass yields a consistent example.
2. **Package B (M1, HTTP skeleton):** L-03 → L-04 → L-01.
   First middleware (the place for recovery/logging), then shutdown (lifecycle), then
   `slog` (what exactly middleware logs). Request ID is written once in L-03/L-01.
3. **Package C (M3, auth):** L-02.
   JWT relies on the middleware from L-03; the example uses `slog` from L-01 (do not log the token).

If the user wants a quick visible result — start with L-03/L-04 (M1), then L-01.

### 5.3. Out of scope for this plan

- Rewriting chapters 02–08 (separate audits).
- New dependencies in the project (chi, zap, viper, wire).
- Replacing stdlib with frameworks.
- A full Docker/Kubernetes/GitHub Actions course: only the minimum for TaskFlow.
- Secrets, real keys, production configs.

---

## 6. Cards

### L-01. `log/slog`: methods, handler, and examples

**Priority:** P0 · **Package:** B (M1) · **Where:** `projects/01-taskflow/PROJECT.md` §3.10
"Config, logs, observability" · **Scope:** 700–900 words, 2 code examples.

#### Current state

§3.10 has: JSON as the prod mode, request ID via `slog.With`, PII/levels, a trade-offs table,
sources. Missing:

- a table of `Logger` methods and their purposes;
- the `slog.Handler` contract (four methods, `Record`, `HandlerOptions`);
- a custom handler example;
- an answer to "what can be compared inside a handler, and how to tell which method was called".

#### Goal

The reader should be able to:

1. choose `Debug/Info/Warn/Error/Log/LogAttrs` and understand how they differ;
2. wire up `slog.NewJSONHandler`/`NewTextHandler` and `slog.New`;
3. write their own `Handler` that filters, augments, or edits records;
4. understand that a handler sees `Level`, `Message`, `Time`, `PC`, and attributes — but **not the
   method name** `Info`/`InfoContext`;
5. not log secrets and not break the attribute structure.

#### What to research

- The exact set of `*slog.Logger` methods in Go 1.27: `Debug`, `Info`, `Warn`, `Error`, `Log`,
  `LogAttrs`, `DebugContext`, `InfoContext`, `WarnContext`, `ErrorContext`, `With`,
  `WithGroup`, `Enabled`, `Handler`.
- Levels: `LevelDebug` (-4), `LevelInfo` (0), `LevelWarn` (4), `LevelError` (8);
  `Leveler`, `LevelVar` (dynamic level changes).
- `Attr` and constructors: `String`, `Int`, `Int64`, `Uint64`, `Float64`, `Bool`, `Time`,
  `Duration`, `Any`, `Group`; `LogValuer` and `Value.Resolve`.
- `Handler`:

  ```go
  type Handler interface {
      Enabled(context.Context, Level) bool
      Handle(context.Context, Record) error
      WithAttrs(attrs []Attr) Handler
      WithGroup(name string) Handler
  }
  ```

- `Record`: `Time`, `Message`, `Level`, `PC`; methods `Add`, `AddAttrs`, `Attrs`, `Clone`,
  `NumAttrs`.
- `HandlerOptions`: `AddSource`, `Level`, `ReplaceAttr`; `NewJSONHandler`, `NewTextHandler`,
  `New`, `Default`, `SetDefault`.
- How a handler determines the source: `Record.PC` + `runtime.CallersFrames`; `AddSource`
  adds a `source` attribute. **The logging method name is not passed in `Record`.**
- Concurrency: `Handle` may be called from multiple goroutines; `WithAttrs`/`WithGroup`
  must return a new handler rather than mutate the shared one; `Record.Clone` is needed if
  the record is retained after `Handle`.
- `ReplaceAttr` for editing/removing fields (passwords, tokens, `source`).
- Errors: `!BADKEY`, unpaired arguments, `slog.Any` with a non-serializable value,
  a panicking `LogValuer`, `SetDefault` and the global logger.
- Comparison with `log`: levels, attributes, handler; with zap/zerolog — overview only, without adding
  a dependency.

#### What to add

Inside §3.10 — three subsections (can use `####` without changing the §3.x numbering):

1. **"API: Logger, Level, Attr".** A "method → what it does → when to use" table;
   levels; `With`/`WithGroup`; `LogAttrs` for typed attributes; `Enabled` for
   expensive computations.
2. **"Handler: contract and wiring".** The `Logger → Handler.Enabled → Handler.Handle →
   Writer` diagram; four methods; `Record`; `HandlerOptions`; JSON vs Text; `AddSource`; custom
   handler.
3. **"What a handler sees".** Explicitly: `Level`, `Message`, `Time`, `PC`, attributes. It cannot
   tell `Info` vs `InfoContext`; it can compare the level and recover the caller from `PC`. If
   the method itself is needed — wrap the call on the code side rather than trying to read it in the handler. Table:

   | What to compare | How | Why |
   |---|---|---|
   | level | `r.Level == slog.LevelError`, `>= slog.LevelWarn` | filtering, routing |
   | message | `switch r.Message`, `strings.Contains` | special events |
   | caller | `runtime.CallersFrames([]uintptr{r.PC})` | file/function/line |
   | attributes | `r.Attrs(func(a slog.Attr) bool { ... })` | editing, redaction |
   | method name | not possible | not passed in `Record` |

#### Code examples

1. **Basic JSON logger** (verified, stdlib): `slog.New(slog.NewJSONHandler(os.Stdout,
   &slog.HandlerOptions{Level: slog.LevelInfo, AddSource: true}))`, `logger.With("request_id",
   id)`, `logger.WithGroup("http").Info("request", "method", r.Method, "path", r.URL.Path,
   "status", 200)`. Show the output in a `text` block.
2. **Custom handler** (verified, stdlib): a struct with `io.Writer` and `minLevel`;
   `Enabled` compares the level; `Handle` checks `r.Level`, gets the caller via
   `runtime.CallersFrames([]uintptr{r.PC})`, iterates over `r.Attrs`, edits/hides
   the `password` key, writes a line; `WithAttrs` and `WithGroup` return a copy with the added
   fields. Show that `WithGroup` preserves nesting.
3. **Optional:** `LogValuer` for a `Secret` type that prints `"***"`; `ReplaceAttr`
   for removing `source` in prod.

Do not add a `slog.SetDefault` example in library code — only in `main`, otherwise tests
become dependent on global state.

#### Coherence

- §3.2: logging middleware calls `logger.Info` with `request_id`; link to L-03, do not
  duplicate middleware.
- §3.9: do not log `Authorization`, tokens, passwords; link to the PII paragraph.
- §3.7: in CI, logs are JSON so they can be parsed; link to workflow L-07.
- 03 §3.2: gRPC interceptors log by the same rules; cross-link.
- 05 §3.8: traces and logs; `trace_id` is the next level, do not mix it with `request_id`.
- `GLOSSARY.md`: add `Handler`, `Record`, `Attr`, `LogValuer` if they are used in
  the text; `slog` is already there.
- `docs/CONCEPT-MAP.md` §2.1: raise `slog` depth from 2 to 3.

#### Sources

- `pkg.go.dev/log/slog` — API, `Handler`, `Record`, `HandlerOptions`.
- `go.dev/blog/slog` — official overview of structured logging.
- `go.dev/doc` / Go 1.21 release notes — introduction of `slog`.
- `pkg.go.dev/runtime#CallersFrames` — recovering the caller from `PC`.

#### Acceptance

- [ ] The table covers all `Logger` methods present in Go 1.27.
- [ ] The four `Handler` methods and `Record` fields are explained.
- [ ] The custom handler compiles and does not lose attributes on `WithAttrs`/`WithGroup`.
- [ ] It is stated explicitly: a handler does not see the logging method name; it can compare level,
      message, attributes, and `PC`.
- [ ] No duplicate of middleware request ID; there is a link to L-03.
- [ ] Examples do not log secrets; `LogValuer`/`ReplaceAttr` are mentioned.
- [ ] All new terms are in `GLOSSARY.md`.

---

### L-02. JWT: purpose, functions, API, and example

**Priority:** P0 · **Package:** C (M3) · **Where:** `projects/01-taskflow/PROJECT.md` §3.9
"Authentication and authorization" · **Scope:** 600–800 words, 2 code examples.

#### Current state

§3.9 has: the `header.claims.signature` structure, `sub/exp/iss/aud/kid` claims, the `alg`
whitelist, revocation, short TTL + refresh, RBAC matrix, tenant isolation, failure modes,
trade-offs. Missing:

- a list of functions that need to be implemented in the service;
- a table of `golang-jwt/jwt/v5` library methods;
- an example of issuing and verifying a token;
- a discussion of refresh/revocation and token storage on the client.

#### Goal

The reader should be able to:

1. explain why JWT exists and how it differs from a session;
2. implement `IssueAccess`, `IssueRefresh`, `ParseAccess`, `Refresh`, `Revoke`, and
   middleware;
3. verify `alg`, `exp`, `iss`, `aud`, `kid`, and the signature;
4. understand where JWT does not fit (instant revocation, long sessions, storage in localStorage);
5. prevent `alg: none`, key substitution, and secret leakage.

#### What to research

- RFC 7519: structure, claims, `typ`, `alg`; base64url is encoding, not encryption.
- RFC 8725 (JWT BCP): algorithm confusion, `none`, key confusion, limitations.
- `golang-jwt/jwt/v5` (verify exact signatures on pkg.go.dev):
  - `NewWithClaims(method, claims, opts ...TokenOption) *Token`;
  - `Token.SignedString(key) (string, error)`;
  - `Parse(tokenString, keyFunc, opts...) (*Token, error)`;
  - `ParseWithClaims(tokenString, claims, keyFunc, opts...) (*Token, error)`;
  - `ParserOption`: `WithValidMethods`, `WithIssuer`, `WithAudience`, `WithSubject`,
    `WithExpirationRequired`, `WithIssuedAt`, `WithNotBeforeRequired`, `WithLeeway`,
    `WithTimeFunc`, `WithoutClaimsValidation`;
  - `RegisteredClaims`, `NewNumericDate`, `SigningMethodHS256`, `SigningMethodRS256`,
    `SigningMethodEdDSA`;
  - errors: `ErrTokenExpired`, `ErrTokenMalformed`, `ErrTokenSignatureInvalid`,
    `ErrTokenNotValidYet`, `ErrTokenInvalidAudience`, `ErrTokenInvalidIssuer`,
    `ErrTokenRequiredClaimMissing`.
- HS256 vs RS256/EdDSA: one service vs multiple services, public key exchange,
  `kid` and rotation.
- Claims: `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, `jti`; `WithLeeway` for clock
  skew.
- Revocation: short TTL + refresh; stateful denylist by `jti`; a `sessions`/`refresh_tokens` table
  (agree with `BOOK_CONTEXT.md` §3.2, do not invent an entity).
- Refresh: opaque token in the DB (hash) vs JWT refresh; rotation on every refresh; reuse detection.
- Client-side storage: `Authorization: Bearer` in memory; httpOnly+Secure cookie and CSRF;
  why localStorage is vulnerable to XSS.
- Testing: fixed time (`jwt.WithTimeFunc`), expired/wrong alg/wrong aud/
  tampered signature; table-driven.

#### What to add

1. **"Why and where it is used".** Login issues access + refresh; middleware verifies
   access; refresh extends; logout revokes. One flow diagram.
2. **"Structure and claims".** Table: claim → meaning → required? → what happens if not
   checked.
3. **"Service functions".** Table:

   | Function | Input | Output | Errors |
   |---|---|---|---|
   | `IssueAccess` | user, team, role, TTL | signed JWT | signing error |
   | `IssueRefresh` | user, session ID, TTL | opaque/refresh | write error |
   | `ParseAccess` | token, expected `iss/aud` | claims | expired/invalid/malformed |
   | `Refresh` | refresh, session ID | new pair | revoked/expired/reuse |
   | `Revoke` | session ID / `jti` | — | not found |
   | `AuthMiddleware` | `http.Handler` | `http.Handler` | 401 |
   | `RequireRole` | role | middleware | 403 |

4. **"Library: methods".** A table of `golang-jwt/jwt/v5` methods with their purposes; separately,
   the `ParserOption`s that enable checks.
5. **"Example".** First a stdlib HS256 implementation (verified) — how the three parts,
   signature, and `exp` check work; then a production example using `golang-jwt` (not verified).
6. **"Refresh and revocation".** Why access is short-lived; how to store refresh; what to do on
   compromise; why JWT cannot do instant revocation without state.
7. **"Client-side storage".** Bearer in memory vs cookie; XSS/CSRF; do not log the token.

#### Code examples

1. **stdlib HS256 (verified, `package main`):**
   - header `{"alg":"HS256","typ":"JWT"}`;
   - claims `sub`, `exp`, `iat`, `iss`, `aud`;
   - `base64.RawURLEncoding` for header/payload;
   - `hmac.New(sha256.New, secret)`, `hmac.Equal` for comparison;
   - check `exp` and `alg`; return an error.
   Mark as "simplification": no `kid`, rotation, refresh, or full library.
2. **`golang-jwt/jwt/v5` (not verified):**
   - `jwt.NewWithClaims(jwt.SigningMethodHS256, claims)`;
   - `token.SignedString([]byte(secret))`;
   - `jwt.ParseWithClaims(raw, &Claims{}, keyFunc, jwt.WithValidMethods([]string{"HS256"}),
     jwt.WithIssuer("taskflow"), jwt.WithAudience("taskflow-api"),
     jwt.WithExpirationRequired())`;
   - `errors.Is(err, jwt.ErrTokenExpired)`;
   - `token.Header["kid"]` and key selection.
3. **Middleware (not verified):** `Authorization: Bearer`, exactly one header, `401` with
   `WWW-Authenticate: Bearer`, claims in context, reject on error; do not log the token.

#### Coherence

- §3.2 / L-03: auth middleware sits after recovery/request ID and before rate limit/handler;
  link to the ordering.
- §3.9 RBAC: claims `role`/`team_id` — input for the matrix; do not duplicate the matrix.
- §3.10 / L-01: do not log `Authorization`, `password`, `refresh_token`.
- 03 §3.2: auth service and interceptors; JWT as an option between services.
- 07 §3.2: mTLS vs JWT; do not mix transport and user authentication.
- `GLOSSARY.md`: `JWT`, `access token`, `refresh token`, `claims`, `kid` — check and
  expand definitions.
- `BOOK_CONTEXT.md` §3.2: if `sessions`/`refresh_tokens` is introduced, add the entity
  only with permission and with a `snake_case` name.

#### Sources

- RFC 7519 (JWT), RFC 8725 (JWT BCP).
- `pkg.go.dev/github.com/golang-jwt/jwt/v5` — exact signatures and errors.
- OWASP: JWT/authentication cheat sheets, password storage.
- `pkg.go.dev/crypto/hmac`, `crypto/sha256`, `encoding/base64` — for the stdlib example.

#### Acceptance

- [ ] The service function table is filled in: input, output, errors.
- [ ] The library method table matches v5 (signatures verified).
- [ ] The stdlib example builds and actually verifies the signature/`exp`.
- [ ] Explicit: `alg` from the whitelist, `exp`, `iss`, `aud`, `kid`; `none` is rejected.
- [ ] Refresh, revocation, and client-side storage are explained.
- [ ] No real secrets; the token does not end up in logs.
- [ ] There are 3–5 test cases (expired, wrong alg, wrong aud, tampered, valid).

---

### L-03. Middleware: recovery, logging, and others

**Priority:** P0 · **Package:** B (M1) · **Where:** `projects/01-taskflow/PROJECT.md` §3.2
"HTTP server that does not crash" · **Scope:** 500–700 words, 2 code examples.

#### Current state

§3.2 has one sentence: "Order: recover → request ID → logging → auth → rate limit →
handler" and one phrase about stack/500. Missing:

- the middleware definition and signature;
- a list of middleware and their tasks;
- a recovery example;
- an explanation of the order and what breaks with the wrong order.

#### Goal

The reader should be able to:

1. explain that a handler is an endpoint and middleware is a wrapper;
2. write `func(http.Handler) http.Handler` and assemble a chain;
3. implement recovery, request ID, logging;
4. choose the order for the task (per-IP vs per-user rate limit, CORS preflight);
5. not lose `http.Flusher`/`Hijacker` when wrapping `ResponseWriter`.

#### What to research

- `http.Handler`, `http.HandlerFunc`, `ServeHTTP`; middleware signature and chain helper.
- Standard wrappers: `http.StripPrefix`, `http.TimeoutHandler`, `http.MaxBytesHandler`
  (check which Go version it appeared in), `http.RedirectHandler`.
- The middleware list and each one's task:
  - **recovery** — panic → stack to log → 500 without details;
  - **request ID** — accept/generate `X-Request-Id`, put it in context and the response;
  - **logging** — method, path, status, duration, bytes, request ID; no bodies or PII;
  - **auth** — Bearer/JWT, claims in context;
  - **rate limit** — per-IP/per-user/per-route, 429 + `Retry-After`;
  - **CORS** — preflight `OPTIONS`, allow-origin/methods/headers, credentials;
  - **timeout** — `http.TimeoutHandler` or context deadline; keep buffering in mind;
  - **body limit** — `MaxBytesReader` on input;
  - **security headers** — HSTS, `X-Content-Type-Options`, CSP;
  - **metrics/tracing** — later, chapters 03/05;
  - **gzip** — compression, but not for secrets/already compressed data.
- Order and rationale:
  - recovery — on the outside to catch panics from everything inside;
  - request ID — before logging so logs are correlated;
  - CORS — before auth so preflight does not require a token;
  - auth — before rate limit if the limit is per-user; after if per-IP;
  - timeout — around the handler, not around recovery;
  - body limit — as early as possible, before reading the body.
- `ResponseWriter` wrapper: preserve `WriteHeader`, `Write`, `Flush`, `Hijack`, `Push`,
  `ReadFrom`; `http.ResponseController` for timeouts/streaming.
- `http.ErrAbortHandler`: do not log it as an error, do not write 500.
- A panic in a separate goroutine is not caught by middleware — you need your own recover in the goroutine.
- Chi vs stdlib: `chi.Use`, groups, `middleware.Recoverer`; do not add a dependency without
  justification.

#### What to add

1. **"Handler and middleware: the difference".** The "onion" diagram:
   `handler = recovery(requestID(logging(auth(rateLimit(mux)))))`.
2. **"Signature and chain".** Example of `type Middleware func(http.Handler) http.Handler` and
   `chain(h, mw...)` (verified).
3. **"Middleware table".** Name → task → position in the chain → what breaks without it.
4. **"Recovery".** Verified example: `defer recover`, `debug.Stack()`, `slog.Error`,
   `http.Error(500)`, handling `http.ErrAbortHandler`.
5. **"Request ID + logging".** Verified example: ID generation (or accepting `X-Request-Id`),
   context key, `slog.With`, wrapper for status/bytes; response with the same header.
6. **"Order".** Table: "scenario → correct order → why".
7. **"Mistakes".** Double `WriteHeader`, losing `Flusher`, auth after recovery, CORS after
   auth, panic in a goroutine, logging the body.

#### Code examples

1. **Chain + recovery (verified):**
   ```go
   type Middleware func(http.Handler) http.Handler

   func chain(h http.Handler, mw ...Middleware) http.Handler {
       for i := len(mw) - 1; i >= 0; i-- {
           h = mw[i](h)
       }
       return h
   }

   func recovery(next http.Handler) http.Handler {
       return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
           defer func() {
               if rec := recover(); rec != nil {
                   if rec == http.ErrAbortHandler {
                       panic(rec)
                   }
                   slog.Error("panic", "err", rec, "stack", string(debug.Stack()))
                   http.Error(w, "internal error", http.StatusInternalServerError)
               }
           }()
           next.ServeHTTP(w, r)
       })
   }
   ```
   Format it as a full `package main` with imports so the example passes `check_go_examples.py`.
2. **Request ID + logging (verified):** context key, `X-Request-Id`, `slog.With`, `statusWriter`
   wrapper with `WriteHeader`/`Write`; logging `method`, `path`, `status`, `duration`.
   Show that the wrapper does not break `http.Flusher` (or honestly say that SSE needs
   `http.ResponseController`).
3. **Optional:** CORS preflight and rate limit — diagram/table only, without a full
   implementation (rate limit is already in §3.6).

#### Coherence

- §3.2: integrate in place of a single paragraph without breaking the §3.2 order (timeouts → HTTP semantics →
  routing → middleware → JSON → context → shutdown).
- §3.6: rate limit — link, do not duplicate the token bucket algorithm.
- §3.9: auth middleware — link to L-02, do not duplicate JWT.
- §3.10 / L-01: logging middleware uses `slog`; one canonical request ID.
- 03 §3.2: gRPC interceptors — the same idea, a different interface; cross-link.
- 07 §3.5: CORS/security headers — link, do not duplicate.

#### Sources

- `pkg.go.dev/net/http` — `Handler`, `HandlerFunc`, `ServeMux`, `ResponseController`,
  `ErrAbortHandler`, `MaxBytesReader`/`MaxBytesHandler`.
- `pkg.go.dev/runtime/debug#Stack`.
- `pkg.go.dev/log/slog` — for logging middleware.
- OWASP CORS/security headers cheat sheets.

#### Acceptance

- [ ] The middleware definition and signature are given before the examples.
- [ ] The chain assembles and compiles; recovery returns 500 and logs the stack.
- [ ] Request ID is present both in the log and in the response; link to §3.10.
- [ ] The order table explains why auth/rate limit/CORS are positioned this way.
- [ ] `Flusher`/`Hijacker`/`ResponseController` and `ErrAbortHandler` are mentioned.
- [ ] No duplication of rate limit or JWT; links only.

---

### L-04. Graceful shutdown: meaning and example

**Priority:** P1 · **Package:** B (M1) · **Where:** `projects/01-taskflow/PROJECT.md` §3.2,
"Graceful shutdown" block · **Scope:** 300–450 words, existing verified example.

#### Current state

There is a full verified example with `signal.NotifyContext`, `ListenAndServe`, `errCh`, `Shutdown`,
`10*time.Second`, `os.Exit(1)`, and explanations about `stop()`. Missing:

- an explicit "graceful vs forced" definition;
- the sequence of steps and what happens to in-flight requests;
- budget/timeout and the connection to Kubernetes/Compose;
- `Shutdown` vs `Close`;
- a test and typical mistakes.

#### Goal

The reader should be able to:

1. explain what `srv.Shutdown(ctx)` does and how it differs from `Close`;
2. lay out the order: readiness → stop accepting → drain → close DB → exit;
3. choose a timeout shorter than what the orchestrator allows;
4. write a shutdown test;
5. not lose in-flight requests and not hang the deploy.

#### What to research

- `http.Server.Shutdown(ctx)`: stops accepting new connections, closes idle ones,
  waits for active ones; returns a context error on timeout; `Close` tears everything down at once.
- `http.ErrServerClosed` — normal termination of `ListenAndServe`.
- `signal.NotifyContext` and `SIGINT`/`SIGTERM`; a second signal.
- Shutdown order: clear readiness, stop the listener, wait for in-flight requests, close
  `pgxpool`, flush logs/traces, return exit code 0.
- Budget: HTTP shutdown 10 s; Kubernetes `terminationGracePeriodSeconds` (default 30 s)
  + `preStop`; Compose `stop_grace_period`.
- Long requests: SSE/WebSocket/hijacked connections; `RegisterOnShutdown`;
  `http.ResponseController`.
- Test: `httptest.NewServer` or `net.Listen(":0")`, blocking handler, `Shutdown`,
  check that the request completed and a new one is not accepted.
- Mistakes: `Shutdown` without a timeout; `Close` before `Shutdown`; `os.Exit` in a handler; closing the DB
  before in-flight requests finish; ignoring the `ListenAndServe` error; no readiness.

#### What to add

1. **Definition.** Graceful shutdown — controlled termination: new requests are not
   accepted, current ones finish, resources are closed, and the process exits with code 0.
2. **Diagram/timeline.** `SIGTERM → readiness=false → listener closed → drain → DB close →
   exit 0`; when the budget expires — `Close` and exit 1.
3. **Line-by-line walkthrough of the existing example:** `NotifyContext`, `errCh`, `select`,
   `Shutdown`, `defer cancel`, why `defer stop()` matters.
4. **`Shutdown` vs `Close`** — table.
5. **Time budget** — "HTTP / Compose / Kubernetes / what to choose" table.
6. **What to add to the code in a real service:** `pool.Close()` after `Shutdown`, readiness
   flip, `RegisterOnShutdown` for background tasks.
7. **Test** — a case description, without a lot of code.
8. **Failure modes** — cause → symptom → fix.

#### Code examples

- Keep the existing verified example without changing its semantics; add comments
  only where they explain a step.
- If `pool.Close()` is added, show the snippet separately (without breaking `package main`),
  noting that it is an illustration using `pgxpool`.
- Do not duplicate the example in `reference/go-cheatsheet.html`; a short version is already there.

#### Coherence

- §3.6: health/readiness — link; readiness must become false before `Shutdown`.
- §3.7 / L-05: `stop_grace_period` in Compose; `docker compose down` must not sever requests.
- 03 §3.2: gRPC `GracefulStop()` — the same idea; comparison.
- 07 §3.7: graceful reload — do not confuse it with shutdown (reload does not terminate the process).
- `lessons/0010-qa.html` already contains a short answer; do not duplicate it, link to it instead.

#### Sources

- `pkg.go.dev/net/http#Server.Shutdown`, `#Server.Close`, `#Server.RegisterOnShutdown`.
- `pkg.go.dev/os/signal#NotifyContext`.
- Kubernetes docs: Pod lifecycle, `terminationGracePeriodSeconds`, `preStop`.
- Docker Compose docs: `stop_grace_period`.

#### Acceptance

- [ ] The definition and timeline are given before the code.
- [ ] `Shutdown` vs `Close` — explicit.
- [ ] The example stays `// verified: go build`.
- [ ] The budget and the connection to K8s/Compose are explained.
- [ ] There is a test case and failure modes.
- [ ] No duplication with the cheatsheet/Q&A.

---

### L-05. `docker-compose.yml`: keys and startup

**Priority:** P1 · **Package:** A (M0) · **Where:** `projects/01-taskflow/PROJECT.md` §3.7
"Docker and CI" · **Scope:** 500–700 words, 1 yaml.

#### Current state

There is a full compose example: `postgres`, one-shot `migrate`, `api`, `healthcheck`,
`depends_on`, a volume, and a comment about `${DATABASE_URL}`. Missing:

- an explanation of the file structure and keys;
- a minimal skeleton;
- `.env` and interpolation;
- the `up/ps/logs/exec/down/config` commands;
- `restart`, `profiles`, `stop_grace_period`, `init`;
- typical mistakes (port, volume, `localhost`, secrets).

#### Goal

The reader should be able to:

1. read and explain the existing compose file;
2. write a minimal `docker-compose.yml` for a single service;
3. wire up `.env`, healthcheck, volume, depends_on;
4. run and diagnose (`config`, `ps`, `logs`, `exec`, `down`);
5. not commit secrets and not confuse the service name with `localhost`.

#### What to research

- Compose Spec: `version` is deprecated in Compose v2; `name`, `services`, `networks`, `volumes`,
  `secrets`, `configs`.
- Service keys: `image`, `build` (`context`, `dockerfile`, `args`, `target`), `command`,
  `entrypoint`, `environment`, `env_file`, `ports`, `expose`, `volumes`, `depends_on`,
  `healthcheck`, `restart`, `networks`, `profiles`, `deploy.resources`, `logging`,
  `stop_grace_period`, `init`, `user`, `working_dir`, `platform`, `read_only`.
- `healthcheck`: `test`, `interval`, `timeout`, `retries`, `start_period`, `start_interval`,
  `disable`.
- `depends_on`: short form vs long form with `condition` (`service_started`, `service_healthy`,
  `service_completed_successfully`).
- Interpolation: `${VAR}`, `${VAR:-default}`, `${VAR:?error}`, `$$`; `.env` by default,
  `--env-file`, precedence shell > `.env`.
- `volumes`: named vs bind; `:ro`; where data is stored; `down -v` deletes it.
- Network: services see each other by name; `localhost` inside a container is the container itself.
- Secrets: `.env` + `.env.example`; do not commit; Docker secrets — not in standalone Compose
  without Swarm.
- Commands: `docker compose config`, `up -d`, `ps`, `logs -f`, `exec`, `down`, `down -v`,
  `pull`, `build`, `restart`.
- `restart: unless-stopped` and why `always` is not always needed.
- `init: true` and `stop_grace_period` for proper SIGTERM.
- `profiles` for optional services (adminer, pgadmin, load test).

#### What to add

1. **"Why compose".** One file = network, volumes, startup order, healthcheck.
2. **"Minimal skeleton".** One service `postgres` (or `api`), 10–15 lines, with comments.
3. **"Keys".** Table: key → why → default/example value.
4. **"Walkthrough of the existing file".** References to lines/services, do not rewrite the example
   wholesale; explain `migrate`, `depends_on`, `healthcheck`, volume.
5. **"`.env` and interpolation".** An `.env.example` example, a warning about `${...}` in
   `command` and host-side substitution.
6. **"Commands".** Table: "command → what it does → when".
7. **"Mistakes".** Port in use, old volume, password only changes on first init,
   `localhost` instead of the service name, `depends_on` without healthcheck, secret in git, `latest`.
8. **"Compose vs local install vs K8s".** A brief trade-offs table.

#### Code examples

- A minimal `docker-compose.yml` (yaml) with `services`, `image`, `environment`, `ports`,
  `healthcheck`, `volumes`.
- `.env.example` (bash/text) with `POSTGRES_*`, `DATABASE_URL`, `JWT_SECRET` (placeholder).
- Do not duplicate the existing full example; link to §3.7 and explain the differences.
- All YAML blocks use the `yaml` language.

#### Coherence

- L-06: the DB inside compose is the next step; do not duplicate the `postgres` service, extend it.
- §3.7 Dockerfile: multi-stage, distroless, non-root; link.
- §3.5 testcontainers: an alternative to compose for tests; link.
- 02/04: multi-component compose (Kafka/Redis/ClickHouse); link to the pattern.
- §3.2 / L-04: `stop_grace_period` and SIGTERM.
- `reference/go-cheatsheet.html`: has a Dockerfile, no compose; move a short
  skeleton there in a separate pass (not `book-editor`).

#### Sources

- `docs.docker.com/compose/compose-file/` — specification.
- `docs.docker.com/compose/how-tos/environment-variables/` — `.env`, interpolation.
- `docs.docker.com/reference/cli/docker/compose/` — commands.
- `hub.docker.com/_/postgres` — image variables (for L-06).

#### Acceptance

- [ ] All keys present in the §3.7 example are explained.
- [ ] The minimal skeleton is valid and runs.
- [ ] There is a `.env.example` and a warning about secrets.
- [ ] Diagnostic commands are present, not just `up`.
- [ ] No duplication of the full compose example; the text links to it.
- [ ] Mistakes are described as "cause → symptom → fix".

---

### L-06. PostgreSQL in compose: starting the DB

**Priority:** P1 · **Package:** A (M0) · **Where:** `projects/01-taskflow/PROJECT.md` §3.7 and
M0/M2 · **Scope:** 350–500 words, 1 yaml.

#### Current state

The compose example has `postgres:19-alpine`, `POSTGRES_*`, `ports`, `healthcheck` with
`pg_isready`, and a volume. In M0 — "`docker-compose.yml` with PostgreSQL 19", acceptance — "`docker
compose up -d` starts the DB". In M2 — `pgxpool` and `DATABASE_URL`. Missing a separate explanation:

- which env vars are required and when they are applied;
- how to check DB readiness;
- why `localhost` inside `api` does not work;
- how migrations and API startup are related;
- what to do with an existing volume.

#### Goal

The reader should be able to:

1. start PostgreSQL with one command and check readiness;
2. connect to it from `api` by service name;
3. understand when `POSTGRES_*` are applied and why changing the password does not work on an old volume;
4. apply migrations once before starting the API;
5. not expose the DB to the internet and not commit the password.

#### What to research

- The official `postgres` image: `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`,
  `POSTGRES_INITDB_ARGS`, `PGDATA`; init scripts in `/docker-entrypoint-initdb.d`.
- `pg_isready` and healthcheck: `interval`, `timeout`, `retries`, `start_period`.
- Volume: named volume, data survives `down` but not `down -v`; bind mount and permissions.
- Ports: `5432:5432` vs `127.0.0.1:5432:5432`; conflict with a local PostgreSQL.
- DSN: `postgres://user:pass@postgres:5432/db?sslmode=disable`; host = service name;
  `sslmode` locally vs prod.
- Migrations: one-shot `goose up`; `service_completed_successfully`; advisory lock; why
  not from every API replica.
- Readiness: `/readyz` pings the DB with a timeout; `/healthz` does not depend on the DB.
- Secrets: `.env`, do not commit; `POSTGRES_PASSWORD` is applied only during initialization.
- Alternative for tests: testcontainers; link to §3.5.

#### What to add

1. **"DB minimum".** A YAML skeleton with only `postgres` + volume + healthcheck.
2. **"Env".** A variables table: required/optional, what it does, when it is applied.
3. **"Readiness".** `pg_isready`, `depends_on: condition: service_healthy`, `start_period`.
4. **"DSN and network".** The `api → postgres:5432` diagram; why not `localhost`; `sslmode`.
5. **"Migrations".** One-shot `migrate`; order `postgres healthy → migrate completed → api`;
   why not inside the API.
6. **"Verification".** Commands: `docker compose up -d postgres`, `docker compose ps`,
   `docker compose exec postgres pg_isready -U taskflow`, `psql`.
7. **"Mistakes".** `connection refused`, `password authentication failed`, old volume,
   port in use, migration from two replicas, `down -v` deleted the data.

#### Code examples

- YAML: the `postgres` service with `image: postgres:19-alpine`, env, `ports`, `healthcheck`,
  `volumes`.
- Bash: verification commands.
- If `DATABASE_URL` is shown, use placeholders and `sslmode=disable` only
  for local runs.

#### Coherence

- L-05: compose syntax is there; here only the DB and wiring.
- §3.4: `pgxpool`, `MaxConns`, `23505`; link.
- §3.7: full example with `migrate`; do not duplicate.
- M0: acceptance "`docker compose up -d` starts the DB" — clarify that `pg_isready` is what is checked,
  not just `ps`.
- M2: `DATABASE_URL` and the pool — link.
- `reference/research/postgresql/README.md` — Docker practice; link.

#### Sources

- `hub.docker.com/_/postgres` — env, init scripts, PGDATA.
- `postgresql.org/docs/current/app-pg-isready.html`.
- `docs.docker.com/compose/compose-file/` — healthcheck/depends_on/volumes.
- `github.com/pressly/goose` — CLI and variables.

#### Acceptance

- [ ] The minimal YAML starts the DB and passes healthcheck.
- [ ] It is explained when `POSTGRES_*` are applied.
- [ ] The DSN uses the service name, not `localhost`.
- [ ] The migration order is shown and why it is one-shot.
- [ ] Verification commands and failure modes are present.
- [ ] Secrets are not in git.

---

### L-07. GitHub Actions: skeleton and first CI

**Priority:** P1 · **Package:** A (M0) · **Where:** `projects/01-taskflow/PROJECT.md` §3.7 and
M0 · **Scope:** 400–550 words, 1 yaml.

#### Current state

§3.7 has a full CI YAML: `test` (checkout, setup-go, vet, lint, test, coverage) and `build`
(needs test, buildx, build-push). In M0 — "GitHub Actions workflow skeleton: a `build` job on
`push` and `pull_request`, without build steps". Missing:

- an explanation of what workflow/job/step/runner is;
- where the file lives and how it is validated;
- a minimal skeleton matching M0;
- the transition from the skeleton to full CI;
- security rules and caching.

#### Goal

The reader should be able to:

1. explain what a workflow, job, step, runner, and trigger are;
2. create `.github/workflows/ci.yml` with a `build` job on `push`/`pull_request`;
3. understand why a job without build steps is a normal skeleton that yields a green status;
4. gradually add checkout, setup-go, vet, lint, test, build;
5. not leak secrets and not grant excess permissions.

#### What to research

- Workflow syntax: `name`, `on`, `permissions`, `env`, `defaults`, `concurrency`,
  `jobs`, `runs-on`, `steps`, `uses`, `run`, `with`, `needs`, `strategy.matrix`,
  `services`, `timeout-minutes`, `if`.
- Triggers: `push` (branches/paths), `pull_request`, `workflow_dispatch`, `schedule`.
- `actions/checkout@v4`, `actions/setup-go@v5` (`go-version`, `go-version-file`, `cache`).
- Skeleton: a `build` job, `runs-on: ubuntu-latest`, one `checkout`, no build; a green
  status and a place for future steps.
- Full CI: vet, golangci-lint, `go test -race -count=1`, coverage gate, build image.
- Cache: `setup-go` cache, Docker GHA cache (`cache-from: type=gha`, `cache-to: type=gha,mode=max`).
- Security: `permissions: contents: read`; pin third-party actions to SHA; do not use
  `pull_request_target` with untrusted code; a fork PR does not receive secrets; `GITHUB_TOKEN`
  minimal permissions; environment protection for deploy.
- YAML pitfalls: indentation, `on` as a key, `${{ }}`, `run: |`, `working-directory`.
- Local validation: `act` (optional), `actionlint`, `yamllint`; do not confuse with `go test`.

#### What to add

1. **"Why CI".** Reproducibility, branch protection, early detection.
2. **"Model".** event → workflow → job → runner → step; diagram.
3. **"M0 skeleton".** Full minimal YAML:

   ```yaml
   name: ci
   on:
     push:
       branches: [main]
     pull_request:
   permissions:
     contents: read
   jobs:
     build:
       runs-on: ubuntu-latest
       steps:
         - uses: actions/checkout@v4
   ```

   Explain: the job is green, there are no build steps; this is a place for the next steps. In full CI
   (the existing YAML in §3.7), `build` is already building the image; in M0 it is only a skeleton.
4. **"Anatomy".** A key table: `name`, `on`, `permissions`, `jobs`, `runs-on`, `steps`,
   `uses`, `run`, `with`, `needs`.
5. **"From skeleton to CI".** Add setup-go, vet, lint, test; show that the full YAML
   already exists in §3.7 and do not duplicate it.
6. **"Cache and matrix".** Why `cache: true`; when a Go/OS matrix is needed.
7. **"Security".** Minimal permissions, pinning, secrets, fork PRs.
8. **"Mistakes".** Indentation, wrong `on`, no checkout, no cache, secret in YAML, `latest`,
   tests without `-count=1`, the `build` job not running.

#### Code examples

- The skeleton YAML (full file).
- A snippet of full CI — just a link to the existing §3.7 block, do not copy it wholesale.
- Bash/text: how to validate YAML locally (`actionlint`, `act` — optional).

#### Coherence

- §3.7: full CI already exists; the skeleton is its beginning, not an alternative.
- M0: checklist and acceptance; after the card they must match the text.
- `DEPLOY.md`: the site deploy workflow; do not confuse it with the application CI.
- 06 §3.8: GitOps/Argo CD — CI builds, CD delivers; link.
- `reference/go-cheatsheet.html`: has a CI snippet; update in a separate pass.

#### Sources

- `docs.github.com/en/actions/using-workflows/workflow-syntax-for-github-actions`.
- `docs.github.com/en/actions/security-guides/security-hardening-for-github-actions`.
- `github.com/actions/checkout`, `github.com/actions/setup-go`.
- `github.com/golangci/golangci-lint-action`.
- `docs.docker.com/build/ci/github-actions/` — cache.

#### Acceptance

- [ ] The skeleton exactly matches M0: `build` job, `push`/`pull_request`, without a build.
- [ ] workflow/job/step/runner/trigger are explained.
- [ ] Full CI is not duplicated; there is a link to §3.7.
- [ ] `permissions` and security rules are present.
- [ ] Cache and `-count=1` are mentioned.
- [ ] YAML is valid; mistakes are described.

---

## 7. New card template

Copy into §6 and fill out. If data is missing — leave `TBD` and come back after research.

```markdown
### L-NN. <Topic in one line>

**Priority:** P0/P1/P2 · **Package:** A/B/C · **Where:** `projects/NN-*/PROJECT.md` §X.Y ·
**Scope:** N–M words, K examples.

#### Current state

What already exists in the chapter: paragraphs, examples, sources. What is missing.

#### Goal

3–5 reader skills after the section. Start with "The reader should be able to…".

#### What to research

- Questions for primary sources (API, behavior, versions, limitations).
- Disputed points and what counts as evidence.
- What to check in `BOOK_CONTEXT.md` / `GLOSSARY.md`.

#### What to add

1. Subsection/paragraph.
2. ...
3. ...

#### Code examples

- verified stdlib / non-verified illustration / YAML / bash.
- What to show on input and output.

#### Coherence

- Neighboring §3.x and links.
- Terms in `GLOSSARY.md`.
- What not to duplicate.

#### Sources

- Primary source 1.
- Primary source 2.

#### Acceptance

- [ ] ...
- [ ] ...
```

---

## 8. Agent launch prompt

Copy in full, replace `<...>`.

```text
You are a researcher and technical editor of the book "Middle Go: Eight production-like projects".
Work according to the plan docs/LITERATURE-PLAN.md.

Read before the first edit:
- BOOK_CONTEXT.md (style, stack, versions, glossary);
- docs/STYLE-GUIDE.md (§3.x contract);
- docs/AI-WORKFLOW.md (verifiable examples);
- OUTLINE.md (where the section goes);
- GLOSSARY.md;
- the target projects/01-taskflow/PROJECT.md.

Take the cards: <L-03, L-04, L-01>.
For each one:
1. record the current state of the section;
2. research using primary sources (go.dev, pkg.go.dev, rfc-editor.org, postgresql.org,
   docs.docker.com, docs.github.com, and project READMEs);
3. write a research note in reference/research/ with a date and links;
4. integrate the material into the canonical Markdown using the template "Why → Mental model → Mechanics →
   Worked example → Failure modes → Trade-offs → Check yourself → Sources";
5. link with neighboring sections, remove duplicates, add terms to GLOSSARY.md;
6. verify examples: stdlib-only — with `// verified: go build`; external libraries — without the marker;
7. do not edit theory.html/plan.html by hand; do not change the §3.x and M0–M6 numbering without
   permission.

Constraints:
- do not invent APIs, flags, fields, or behavior; if unconfirmed — weaken the wording;
- versions — per BOOK_CONTEXT.md §2.1; numbers — with conditions and a source;
- secrets — placeholders only;
- scope: a key subsection is 250–400 words; full tables — in research/cheatsheet, not in the chapter.

At the end, return a six-block report: what was done, sources, changes, coherence, risks,
needs verification (commands).
```

If only one package is needed, replace the card list with `L-05, L-06, L-07` (A),
`L-03, L-04, L-01` (B), or `L-02` (C).

---

## 9. Definition of Done

A card is considered closed when everything is complete:

- [ ] A research note exists, is dated, and contains links and conclusions.
- [ ] The text is integrated into the canonical Markdown, not the generated HTML.
- [ ] The section is assembled per the template: why, mental model, mechanics, worked example, failure
      modes, trade-offs, check yourself, sources.
- [ ] Every key claim is confirmed or marked "opinion"/"simplification".
- [ ] Code: the stdlib example compiles and is marked `// verified: go build`; external
      libraries — without the marker.
- [ ] Transitions and cross-links are added; there are no duplicates with neighboring sections.
- [ ] New terms are added to `GLOSSARY.md`; depth in `docs/CONCEPT-MAP.md` is updated.
- [ ] M0–M6 and acceptance do not contradict the text.
- [ ] `python3 scripts/build_theory.py`, `build_glossary.py`, `check_links.py`,
      `check_go_examples.py` pass (or are listed under "needs verification" with a reason).
- [ ] The six-block report is attached.
- [ ] There are no secrets, real tokens, or passwords.

---

## 10. Execution log

| Date | Card | Agent | What was done | Checks | Notes |
|---|---|---|---|---|---|
| 11.12.2026 | — | — | Plan created, 7 cards | — | Awaiting launch |
| 11.12.2026 | L-01–L-07 | DeepSeek | §3.2 (middleware, shutdown), §3.7 (compose, PostgreSQL, Actions), §3.9 (JWT), §3.10 (`slog`); GLOSSARY, CONCEPT-MAP, research 01/02/11/12; M0/M3 | `build_theory`, `build_glossary`, `build_reading_time`, `build_site_meta`, `check_links`, `check_shell`, `check_lessons`, `check_go_examples` (21/21), JS | Chapter 01: 12 490 words, 40 code blocks, ~82.5 min read |
| | | | | | |

---

## 11. Risks and open questions

| Risk | Likelihood | What to do |
|---|---|---|
| Chapter 01 exceeds the 4,000-word budget | medium | Full tables — in research/cheatsheet; in the chapter — only mechanics and one example |
| `book-editor` has no access to `docs.docker.com`/`docs.github.com` | high | Extend the allowlist or run L-05–L-07 with the general agent |
| `book-editor` does not run a shell | high | Move build and checks to "needs verification"; run them with the main agent |
| `golang-jwt`/Compose/Actions versions go stale | medium | Record the research date; check `pkg.go.dev` and docs before publishing |
| Duplication of request ID/logs in §3.2, §3.7, §3.10 | high | One canonical home: §3.10 for `slog`, §3.2 for middleware; the rest — links |
| The stdlib JWT example is mistaken for production code | medium | Mark as "simplification" and explicitly list what is missing |
| A Compose example with secrets ends up in git | low | Only `.env.example` and placeholders; check in acceptance |
| A new §3.x breaks links/numbering | low | By default do not add §3.x; if needed — update OUTLINE and check anchors |

**Open questions for the user:**

1. Do full API tables belong in the chapter, or is a compact table + research note enough?
2. Can the `book-editor` allowlist be extended to `docs.docker.com`, `docs.github.com`,
   `hub.docker.com`?
3. Should `reference/go-cheatsheet.html` and `lessons/0010-qa.html` be updated in the same
   pass or a separate one?
4. What should be considered the maximum scope of chapter 01: 4,000 words (as in OUTLINE) or is 4,500 acceptable?
