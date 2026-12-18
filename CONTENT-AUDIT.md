# Content audit: theory and project plans 01–08

**Date:** 07.12.2026
**Scope:** `PROJECT.md` §3 "Theory" and §4 "Implementation plan", as well as the generated `theory.html`.
**Method:** manual reading, two independent audits, cross-checking against official documentation for Go/PostgreSQL/Kafka/gRPC/
Kubernetes/Terraform/Go `crypto/tls` and the Go sources. Found errors were fixed in Markdown; theory HTML for
02–08 was rebuilt, theory 01 was updated manually.

## What was fixed

| Project | Actual fixes | Clarity and plan |
|---|---|---|
| 01 TaskFlow | `ListenAndServe` no longer loses the error; index for keyset with `id` tiebreaker; `pgx.ErrNoRows` instead of `sql.ErrNoRows`; `citext` requires `create extension`; Go version 1.27 | Clarified that a named `Status` does not catch typos in literals; fixed "different body"; M0/M1 acceptance separated; added retry helper; TTL for idempotency keys |
| 02 Pulse | `SKIP LOCKED` does not guarantee no duplicates after a failure; ClickHouse MV does not backfill history; `23505` requires rollback before offset commit; exactly-once is limited by the Kafka transaction; `MaxPollRecords` in franz-go; DLQ is not an `events` branch; added `events` DDL; `singleflight` works by key | Diagram fixed; `make demo` added to Makefile; ClickHouse `events_raw` separated from PostgreSQL `events`; point updates clarified |
| 03 Mesh | `requests` are not required to start, but needed for QoS/HPA; `grpc.NewClient` with ClusterIP does not load balance — headless needed; retry on `DeadlineExceeded` is limited by budget; HPA in kind requires metrics-server and requests; `buf breaking` requires `fetch-depth: 0`; `sint32`/`sint64` are not wire-compatible with `int32`/`int64` | Added headless Service, Makefile, bulkhead/load shedding; noted that a shared DB is a simplification; HPA by RPS — via adapter |
| 04 Ledger | `23505` aborts the transaction — replaced with `ON CONFLICT DO NOTHING`; added `response` and `provider_ref`; single owner of the idempotency key; system account `kind='external'` for top-ups; Redis velocity is not atomic with the transfer; advisory lock is released on commit/rollback; `Int64` instead of `UInt64` | Removed ambiguity of "globally unique per client"; clarified competing M3 strategies; added audit log; fixed OWASP label |
| 05 Beacon | `block`/`mutex` profiles are off by default; pprof on `DefaultServeMux` can leak to a public port; closed model underestimates the tail; k6 needs `maxVUs`; HTTP client leak — unclosed `Body`; burn rate 14.4×/6×/1×; `b.ReportMetric` does not replace a sink; slice growth ≈2×/1.25×; escape analysis clarified | Separated `-count` and `-cpu`; SLO acceptance clarified; added GC/escape tasks; SQL/JSON optics tied to project 01 |
| 06 Operator | Finalizer now deletes a real external resource (S3 prefix in LocalStack); Terraform state — S3 + `use_lockfile`; EKS removed from the LocalStack scheme; SSA requires `client.FieldOwner`; webhook checks an allow-list instead of duplicating `maximum`; `message`, `lastTransitionTime`, `observedGeneration` added to status schema | Clarified that the controller compares spec with the actual state of child objects; added tasks on conversion webhook and SSA |
| 07 Gate | Revocation is not part of the TLS handshake and is not checked automatically by Go; mTLS is per-listener/SNI, not per-route; Redis `INCR+EXPIRE` is a fixed window, not a token bucket; on handshake failure there is no HTTP 495/400 — only a TLS alert; request smuggling is an attack, not a "protection"; hedged requests do not double the load; eBPF 4.19+ for kprobe, 5.2+ for CO-RE | Added WebSocket and revocation to the plan; fixed mTLS acceptance; added an optional eBPF trace |
| 08 Sage | `ts_rank_cd` is not BM25; filters in pgvector require iterative scan/partial index; a filter after ANN yields fewer `k`, not necessarily empty; cosine and inner product cannot be mixed without choosing a strategy; `tenant_id`/`source` moved into columns; recall@k is not hit rate@1 | Golden set split between M3 (seed) and M5 (50+); added a Go/Python eval task; rerank explicitly optional in M3 and mandatory in M5; fixed the phrase "from the vacancy" |

## Checked and left unchanged

- Go 1.22 `ServeMux` patterns, `http.MaxBytesReader`, `signal.NotifyContext`, `pgx` transactions.
- Kafka: partitions, ordering within a partition, consumer groups, `acks=all`, idempotent producer,
  outbox + `SKIP LOCKED`, Redlock caveat.
- PostgreSQL: isolation table (RC/RR/Serializable), write skew, `40001`/`40P01`/`23505`.
- gRPC: `grpc-timeout`, `GracefulStop`, `grpc_health_v1`, interceptors, status codes.
- Kubernetes: readiness ≠ liveness, probes, PDB, ownerReferences, CRD status subresource.
- pprof: CPU/heap/allocs/goroutine; HNSW `m`/`ef_construction`/`ef_search`; RRF `k≈60`.
- TLS 1.2/1.3 handshake, SNI, ALPN, 0-RTT replay, `Rewrite` + `SetXForwarded` in Go 1.20+.

## Deliberate simplifications and opinions

- "GORM is not for prod", "ClickHouse is not for payments", "70% coverage for a service" are methodological recommendations,
  not hard facts.
- The 5k RPS goal in project 07 depends on hardware; the plan now requires recording a baseline.
- eBPF, multi-version CRD, conversion webhook, and SSA are optional tracks, marked in the plan.
- Markdown files on GitHub Pages are served as text; the main learning content is HTML.

## How it was verified

```bash
python3 scripts/build_theory.py
node --check assets/progress.js
node --check assets/code.js
node --check assets/quiz.js
python3 -m http.server 8000
```

Additionally: two independent audits (01–04 and 05–08), cross-checking contentious claims against documentation and
Go source code. Local links and HTML structure were verified by script; external links — selectively with `curl`.

---

## Update 08.12.2026: P0 fixes after `docs/DOC-AUDIT.md`

Critical audit items that did not require a full rewrite of the theory were closed.

| What | Was | Became |
|---|---|---|
| Go version | `golang:1.26`, "current 1.26+" | `golang:1.27`, "current 1.27.x"; Go 1.27.4 — as of 10.11.2026 |
| Theory 01 | manual `theory.html`, diverged from `PROJECT.md` | generated from `PROJECT.md`; Dockerfile and notes moved to Markdown |
| Theories | 02–08 were generated, 01 — manually | all 01–08 are generated; `python3 scripts/build_theory.py --check` |
| Plans on the site | links to raw `PROJECT.md` | `projects/*/plan.html` — the entire `PROJECT.md` in HTML |
| Market and mission | links to `.md` | `reference/market.html`, `reference/mission.html` |
| Glossary | 23 terms in MD, 27 in HTML, discrepancies | 60 terms; `GLOSSARY.md` is the source, `reference/glossary.html` is generated |
| Language policy | "English by default: README and documentation in English" | Russian learning text + English code/terms/commits |
| Documentation | no style guide | `docs/DOC-AUDIT.md`, `docs/STYLE-GUIDE.md` |

**Verified:**

```bash
python3 scripts/build_theory.py --check
python3 scripts/build_glossary.py --check
node --check assets/*.js
```

- 34 HTML pages; 0 broken internal links and anchors.
- 0 local links to `.md` from HTML (external links to GitHub are not counted).
- All 34 HTML pages have a single `h1`, `lang`, and `viewport`; no duplicate `id`s.
- Build of theories, plans, market, and mission is idempotent.

**Not part of P0:** theory depth (P1), inline quotes, new sections, docs-CI.
These are the next phases.

---

## P1: deepening theory (first pass complete, 08.12.2026)

**Done:**

- `reference/research/` — an index and 9 notes on primary sources: Go/runtime, HTTP, PostgreSQL,
  Kafka, gRPC/K8s, fintech, observability, TLS/PKI, RAG/eval.
- Project 01 theory rewritten per the `docs/STYLE-GUIDE.md` contract: **1,392 → 3,449 words**.
- Deep-dive sections added in projects 02–08:
  - 02 §3.9 — ISR/`acks`/idempotent producer/transactions/rebalance/lag;
  - 03 §3.9 — HTTP/2 limits, resolver/balancer, retry/hedging, error details;
  - 04 §3.10 — ISO 4217 minor units, overflow, chart of accounts, suspense, SSI/locks;
  - 05 §3.10 — SLI/SLO, burn rate, histogram caveats, OTel, runtime metrics;
  - 06 §3.10 — informers/cache, `observedGeneration`, SSA, conversion/CEL, envtest, GitOps;
  - 07 §3.10 — TLS 1.2/1.3, CT/OCSP/ECH, `x509`, PKI constraints, transport defaults, eBPF;
  - 08 §3.12 — precision/recall/nDCG/MAP, LLM-judge bias, BM25/RRF, pgvector tuning.
- **Theory: 8,187 → 14,028 words** after P1; after Phase 5 (02) — **14,796 words**.
  Added mental models, failure modes, "Check yourself", and inline links in new sections.
- Facts fixed: franz-go `PollRecords(ctx, N)`, eBPF >=4.4/BTF, pgvector 0.8.x vs 1.0.
- `RESOURCES.md` supplemented with GC guide, memory model, RFC 9111/9457, MVCC/locking/index types,
  `pg_stat_statements`, `database/sql`, `pgxpool`; added a Research notes section.

**Left for Phase 5:** full paragraph-by-paragraph rewrite of old sections 02–08 and per-section
"Check yourself" in all old sections. Currently depth is covered by targeted deep-dive sections.

---

## P2: site and processes (first pass, 08.12.2026)

**Done:**

- **Docs-CI:** `.github/workflows/docs.yml` — `build_theory.py --check`, `build_glossary.py --check`,
  `check_links.py`, `node --check`.
- **Link checking:** `scripts/check_links.py` — 34 HTML, 39 Markdown, 2,208 local links;
  checks targets, anchors, and forbids local `.md` links from HTML.
- **Documentation index:** `docs/INDEX.md` — quick start, theories/plans, references, research,
  meta-documents, build commands.
- **Accessibility:** `aria-label` on main navigation and `lesson-nav`; global `:focus-visible`.
- **Dark theme:** `prefers-color-scheme: dark` in `assets/course.css`.
- **`index.html`:** added `h1` and `viewport`.

- **Code fences:** unfilled blocks marked up (39 blocks in 11 files): `text`, `bash`, `sql`,
  `go`, `yaml`, `dockerfile`.
- **Milestones:** `assets/progress-data.js` generated from `PROJECT.md` (`scripts/build_progress.py`);
  `progress.js` no longer stores milestones.
- **Reading time:** `docs/READING-TIME.md` and the formula `words/200 + 0.5*code_blocks`
  (`scripts/build_reading_time.py`).

**P2 closed within the scope of the first pass.**

---

## Phase 5: full theory rewrite (in progress, 08.12.2026)

- **02 Pulse** — §3.1–3.9: **1,444 → 2,185 words**.
- **03 Mesh** — §3.1–3.9: **1,426 → 1,864 words**.
- **04 Ledger** — §3.1–3.10: **1,817 → 2,399 words**.
- **05 Beacon** — §3.1–3.10: **1,397 → 1,805 words**.
- **06 Operator** — §3.1–3.10: **1,417 → 2,040 words**.
- **07 Gate** — §3.1–3.10: **1,457 → 1,825 words**.
- **08 Sage** — §3.1–3.12: **1,637 → 1,995 words**.
- Added mental models, worked examples, failure modes, trade-offs, "Check yourself",
  inline sources.
- **Phase 5 complete.** All 8 projects rewritten; total theory: **17,563 words**.

---

## Phase 6: lessons and references (verified, 08.12.2026)

- 8 briefings: mandatory sections `why/learn/theory/plan/quiz/source`, 3 quiz questions each, primary source.
- Test: 24 questions; Q&A: 34 answers.
- References: stack, glossary (60 terms), Go cheat sheet, site guide.
- Navigation/aria-label, print CSS, mobile table scrolling — from P2.
- Added `scripts/check_lessons.py` and a check in docs-CI.

No structural rewrites of lessons were required: they already match the plan template.

---

## Phase 7: final verification (08.12.2026)

- `build_theory.py --check`, `build_glossary.py --check`, `build_progress.py --check`,
  `build_reading_time.py --check` — OK.
- `check_links.py`: 34 HTML, 43 Markdown, 2,514 local links, 0 errors.
- `check_lessons.py`: 8 briefings, 24 test questions, 34 Q&A — OK.
- `node --check assets/*.js`, `py_compile scripts/*.py`, YAML workflow — OK.
- Smoke test of the local server: 10 pages (`/`, roadmap, lesson, test, Q&A, theory, plan,
  glossary, market, mission) — all `200`.
- Final theory: **17,563 words**.
- Changes in the working tree; no commit made.

---

## Phase 8: verifiable code examples (09.12.2026)

- Added **10 verifiable examples** in `projects/*/PROJECT.md` §3 — one or two per project:
  HTTP body limits (01), outbox relay (02), retry budget (03), money overflow and double-entry (04),
  benchmark with sink and pprof on a separate mux (05), `observedGeneration` (06), TLS/mTLS (07),
  chunking by runes and RRF (08).
- Contract: full `package main`, stdlib only, marker `// verified: go build|go test` on the first
  line; fragments with `pgx`/`kgo`/`grpc`/`controller-runtime` stay without the marker.
- Added `scripts/check_go_examples.py`: extracts marked blocks, builds each in an
  isolated module with `GOPROXY=off`, runs `go build` + `go vet` or `go test -bench`.
- Docs-CI installs Go 1.27 and runs the check; the command is added to `docs/INDEX.md`.
- Created `docs/AI-WORKFLOW.md`: skills inventory, "task → skills" matrix, ready prompt,
  examples contract, and Definition of Done.

**Verified:**

```bash
python3 scripts/check_go_examples.py     # 10/10 ok
python3 scripts/build_theory.py --check
python3 scripts/build_glossary.py --check
python3 scripts/build_progress.py --check
python3 scripts/build_reading_time.py --check
python3 scripts/check_links.py
python3 scripts/check_lessons.py
node --check assets/*.js
```
