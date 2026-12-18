# AUDIT_REPORT — completeness, logic, and coherence

> **Date:** 10.12.2026
> **Scope:** `OUTLINE.md`, `BOOK_CONTEXT.md`, `projects/01..08/PROJECT.md`, the PostgreSQL section
> (`reference/research/postgresql/*.md`, `postgresql/init/01-schema.sql`), chapter 00
> (`lessons/0000-course-map.html`).
> **Method:** full read-through; verification against the chapter contract (`BOOK_CONTEXT.md` §1.4–1.6, `docs/STYLE-GUIDE.md`);
> word count of §3; search for cross-references, terms, versions, and schema discrepancies; verification of code for
> reproducibility and consistency with the text.
> **Out of scope:** fact-checking external sources, HTML/layout audit, copy editing. Where a question
> is factual, there is a "verify" note.

**Abbreviations:** `01/PROJECT.md` = `projects/01-taskflow/PROJECT.md`; `PG/` =
`reference/research/postgresql/`; `CM` = `docs/CONCEPT-MAP.md`.

---

## 0. Summary

### 0.1. Verdict

The book's framework is strong: eight projects, a unified structure, good mental models and failure modes,
a deep PostgreSQL section. But as a **textbook under the stated contract**, the manuscript is not ready.

Four reasons:

1. **Volume.** Four of the eight chapters are below the minimum of 2,500 words of theory (05–08); in total, §3 of the chapters is
   about 29.2k words against the contract of 20–32k from `BOOK_CONTEXT.md` §1.5 (8 chapters × 2,500–4,000;
   in `OUTLINE.md` 28–32k already includes the PostgreSQL section). Chapter 03 was closed on 10.12.2026: 3,713 words;
   chapter 04 was rewritten on 10.12.2026: 5,991 tokens in §3, of which 4,608 words are prose without code (the user's
   allowance of +500–800 words of text). The deficit in the remaining chapters is not "style" but uncovered
   topics that are visible in the milestones.
2. **Coherence.** Chapters 01–04 received §8 "What's next" (10.12.2026); in 05–08
   the canonical `PROJECT.md` still has no transition to the next chapter. The HTML has a generic
   "What's next" block, but it leads to practice, not to the next chapter. The prerequisites in `OUTLINE`,
   `PROJECT.md`, `CM`, and `BOOK_CONTEXT` contradict each other; the reading paths violate
   their own prerequisites.
3. **Logic and schemas.** There are at least eight places where the text, example, or diagram contradict each other:
   reconcile in chapter 06, BM25 in chapter 08, replay code in chapter 04 (closed on 10.12.2026), hot reload
   of certificates in chapter 07, PostgreSQL/pgx/Go versions, `outbox` (02 and PG use different schemas),
   `idempotency_keys` (closed on 10.12.2026: the canonical form is a separate table), and two money models
   (reconciled by a 04↔PG mapping table). In chapters 01–02, `idempotency_keys`, outbox, and the PostgreSQL
   version were fixed (§3.6, §3.3, M0); in chapter 04, the schema, `idempotency_keys`, replay, and FX are brought
   to a single model (§6.2). A global grep across the remaining chapters still finds conflicts.
4. **Self-sufficiency.** Key terms are introduced without definitions (`ETag`, `ISR`, `traceparent`,
   `coordinated omission`, `CEL`, `CT/ECH`, `BM25`), and examples sometimes cannot be reproduced
   without external context (`target` in chapter 07). In chapter 01, `srv`, `ETag`, `SSE`, `slowloris`,
   `JWT`, `RBAC`, `pgxpool`, and `slog` are defined on first use; in chapter 04, an
   explanation of `suspense`, chart of accounts, FX, and `idempotency_keys` was added, and the terms were added to `GLOSSARY.md`.

At the same time, **there is no need to rewrite everything**. Targeted P0 fixes (see §13) resolve the blocking
contradictions; P1 fills in volume and transitions; P2 removes duplication and style violations.

### 0.2. Scale

The assessment is expert judgment, not a formal metric. It is needed to prioritize fixes.

| Score | Completeness | Coherence | Self-sufficiency |
|---:|---|---|---|
| 5 | All topics of the contract and milestones are covered, with boundaries and edge cases | There is a bridge, back-references, and no duplication | All terms and examples are explained or linked to the glossary |
| 4 | One or two topics are covered superficially | A bridge exists but is implicit | Rare terms without definitions |
| 3 | Key topics are present, but 2–3 blocks are not covered | The transition is formal ("move on to practice") | Some terms assume external knowledge |
| 2 | Several milestones are not supported by theory | The chapter starts "from scratch", with no connection | Examples require unavailable context |
| 1 | A topic is claimed but not explained | There is no connection | The reader cannot reproduce the example |

### 0.3. Summary table

| Section | Theory, words | Completeness | Coherence | Self-sufficiency | Blocking risk |
|---|---:|---:|---:|---:|---|
| 00 + front matter | — | 2 | 2 | 3 | Diagnostics has 6 questions instead of 10; no 0.3–0.5; rhythm is present, progress/DoD is not |
| 01 TaskFlow | 7,190 | 4 | 3 | 4 | §3 is above the upper bound of 4,000 words (see §1.1); `pgxpool` sizing and rate limit are given as rules of thumb, without measurement |
| 02 Pulse | 4,580 | 4 | 3 | 4 | §3 is above the upper bound of 4,000; no compose file and no load scenario of 1k events/s (M0, M5) |
| 03 Mesh | 3,713 | 4 | 4 | 4 | Manifests and the Helm chart were not run on a live `kind`; Go snippets with external dependencies were not compiled |
| 04 Ledger | 5,991 (4,608 prose) | 4 | 4 | 4 | Schema, replay, and FX are brought to a single model; residual risk — triggers and Go examples were not run against a live DB |
| 05 Beacon | 1,798 | 2 | 2 | 2 | No derivation of burn rate and the GC formula; p99 targets of 200 and 300 ms contradict each other |
| 06 Operator | 2,064 | 2 | 2 | 2 | The reconcile example skips child resources; EKS in the diagram and "EKS outside the project" |
| 07 Gate | 1,839 | 2 | 2 | 2 | Prerequisites 01 vs 01+03; the certStore example is not hot-reloadable; `target` is not declared |
| 08 Sage | 2,322 | 3 | 2 | 2 | BM25 vs `ts_rank_cd`; filter `chunks.active` without `documents.active`; the chunking example is not recursive |
| IX PostgreSQL | ~29,000 | 4 | 3 | 4 | Versions 19/18/17; the mini-ledger schema diverges from chapter 04; seed violates `balance = sum(entries)` |

---

## 1. Cross-cutting findings

### 1.1. Theory volume

Counted from §3 "Theory" (including headings, tables, and code; approximate, ±10%). Contract:
`BOOK_CONTEXT.md` §1.5 — 2,500–4,000 words per chapter.

| Chapter | Words in §3 | Deviation from the 2,500 minimum |
|---|---:|---:|
| 01 | 7,190 | +4,690 over minimum; +3,190 over the 4,000 maximum |
| 02 | 4,580 | +2,080 over minimum; +580 over the 4,000 maximum |
| 03 | 3,713 | +1,213 over minimum; within the 2,500–4,000 contract |
| 04 | 5,991 (4,608 prose) | +3,491 over minimum; 1,991 tokens over maximum, of which ≈1,400 is code; prose is within the +608 allowance |
| 05 | 1,798 | −702 |
| 06 | 2,064 | −436 |
| 07 | 1,839 | −661 |
| 08 | 2,322 | −178 |
| **Total** | **29,406** | **9,406 above the 20,000 minimum; within the 20,000–32,000 contract** |

Conclusion: 03 and 04 are within the contract by prose; 05, 06, 07, 08 are below the contract; 01 and 02 after editing
are above the upper bound (see below). Chapter 04 after the 10.12.2026 edit exceeded the upper bound
by the "including code" counter (5,991), but its prose is 4,608 words, i.e., within the user's allowance
(+500–800 of text); the excess comes from three new Go examples and SQL triggers. The deficit in the remaining
chapters matches the topics from sections 5–10; volume should be added not through an introduction but through settings,
examples, and edge cases.
Chapter 01 after the 10.12.2026 edit exceeded the upper bound: the audit required §3.9 at 500–700 words
(authentication) and §3.10 (config/logging) given the original 3,793 words, so exceeding 4,000 was
built into the spec itself. The decision on the limit needs to be made separately — either raise the ceiling for chapters
with additional P0 subsections, or shorten the overview §3.1/§3.8 by 300–400 words. The deficit
in the remaining chapters matches the topics from sections 4–10; volume should be added not through an introduction,
but through settings, examples, and edge cases.

### 1.2. Coherence and transitions

**Fact:** in `PROJECT.md` §3 there is not a single reference to the previous or next chapter. There are only
"Prerequisites" lines in the metadata. Check:

```bash
grep -RniE "in chapter 0[0-9]|in project 0[0-9]|what's next" projects/*/PROJECT.md
# 0 matches in §3
```

**Update 10.12.2026:** chapter 01 received §8 "What's next" following the template below and one mention
of "in chapters 02–05" in §3.10. This does not make §3 coherent: there is still no explicit transition at the end of §3,
and the other seven chapters have neither §8 nor cross-references.

**Fact:** the HTML has a "What's next" block, but it is generic and identical for 02, 03, 06:

> "The theory is read — move on to practice. Don't try to remember everything…"
> — `projects/02-pulse/theory.html`, `projects/03-mesh/theory.html`, `projects/06-operator/theory.html`

Problem: the block does not name the next chapter, does not say what carries over from it, and is absent
from the canonical Markdown. If the HTML is rebuilt from `PROJECT.md`, the block disappears; if the HTML is edited,
it diverges from the canon.

**What to add to each chapter** (template, not text):

```text
8. What's next
- You already know: 3–5 points.
- The next chapter adds: 3–5 points.
- Take with you: files/patterns/schemas.
- Do not carry over: what is not used in the next chapter.
- Check before starting: 3 commands/questions.
```

This closes both "transition" and "self-sufficiency": the reader sees which prerequisites are real.

### 1.3. Prerequisites and paths contradict each other

This is the most serious methodological defect: the reader cannot understand what to read before what.

| Chapter | `OUTLINE.md` | `PROJECT.md` | `CM` §5 | `BOOK_CONTEXT` §4.2 | Comment |
|---|---|---|---|---|---|
| 03 | 01–02 (`OUTLINE.md:111`) | 01–02 (`03/PROJECT.md:5`) | 01 (HTTP/DB/Docker) | 01 | 02 is not used in the text of 03 |
| 04 | 01–02 (`OUTLINE.md:130`) | 01–02 (`04/PROJECT.md:5`) | 01 | 01 | 02 is needed for outbox/Kafka in M4 |
| 07 | 01, 03 (`OUTLINE.md:190`) | 01 (`07/PROJECT.md:5`) | 06 | 03, 05 | four different sets |
| 08 | 01–07 (`OUTLINE.md:210`) | 01–07 (`08/PROJECT.md:5`) | 04, 05 | 02, 04, 05 | three different sets |

The paths in `OUTLINE.md` §5 violate these same prerequisites:

- "Fundamentals in 3 months: 00 → 01 → IX → 04 → 05" — but 04 requires 02 (Kafka/outbox) and builds an
  outbox in M4; without 02 the milestone cannot be completed.
- "Platform: 00 → 01 → 03 → 06 → 07" — but 03 in its own metadata requires 01–02.
- "Capstone: 00 → 01 → 02 → 08 (with returns to 04, 05)" — but 08 requires 01–07; for the capstone
  03/06 (Helm/kind) and 05 (OTel/SLO) are actually needed, and they are not in the path; 04/07 are not used
  in the text of 08.

**What to do:** a single canonical prerequisites table in `OUTLINE.md` §3 with three columns:
`must know` / `helpful` / `not used`. All other documents reference it rather than repeating it.
Paths are assembled from `must know`; if a path skips a chapter, this is stated explicitly
("M4 of chapter 04 requires 02; in the 'Fundamentals' path, replace M4 with a simplified variant").

### 1.4. Stack versions diverge

`BOOK_CONTEXT.md` §2.1 is the single source of versions, but the text has at least five conflicts.

| Parameter | Canon | Where different | What to do |
|---|---|---|---|
| PostgreSQL | **19** (`BOOK_CONTEXT.md:149`) | 01: fixed to 19 (10.12.2026); PG compose: `postgres:18-alpine`; PG/06: `postgres:17-alpine`; `STYLE-GUIDE.md` §6.3 — fixed | Bring to 19; if 18+, one caveat and one compose, not four versions |
| pgx | **v5.11** (`BOOK_CONTEXT.md:150`) | PG/01, PG/03–06: "pgx v5.13.0"; `OUTLINE.md:372` already records the fix task | Replace with v5.11 or update the canon; check `pkg.go.dev` links |
| Go | **1.27** (`BOOK_CONTEXT.md:148`) | PG/03, PG/06: "Go 1.25+" | Replace with 1.27 |
| Kafka | Apache Kafka 4.x, KRaft (`BOOK_CONTEXT.md:152`) | 02: Redpanda (`02/PROJECT.md:530`) | Either change the canon to Redpanda, or state explicitly: "Redpanda is a Kafka-API-compatible broker; verify transactions/ISR separately" |
| Helm / k6 / Terraform | 4.3 / 2.4 / 1.17 | versions are not specified in chapters 03, 05, 06 | Add to chapter metadata; in the text — without a number if it does not change behavior |

Additionally: `STYLE-GUIDE.md` §6.3 itself showed `postgres:16` as an example — this contradicted
the canon and provoked further drift; **fixed on 10.12.2026** (`postgres:19`, reference to
`BOOK_CONTEXT.md` §2.1). Chapter metadata has no version block, although `BOOK_CONTEXT.md` §2.1 says
that the version is specified in the chapter metadata; the reader cannot see which version to test the examples on.
In chapter 01, the "Stack" line was added, in the other chapters — not.

**What to do:** add a `grep` check for versions to docs-CI; all numbers — only from
`BOOK_CONTEXT.md` §2.1. This is cheaper than catching discrepancies manually.

### 1.5. Terms and glossary

`GLOSSARY.md` contains 62 terms, `OUTLINE.md:250` promises 61, `NOTES.md:42` — 60. This is a minor thing,
but it shows that the counter is not maintained.

More importantly: the rule in `STYLE-GUIDE.md` §2 — "a new term is defined on first use and
checked against the glossary" — is not followed. Not in the glossary and not defined in the text:

- finance: `suspense`, `trial balance`, `chart of accounts`, `chargeback`, `refund`,
  `partial capture`, `hold`, `AML/KYC`, `sanctions screening`, `fail-open/fail-closed`,
  `hash chain`, `tamper-evident`;
- distributed systems: `CDC`, `Redlock`, `schema registry`, `ISR` (the expansion is only
  in chapter 02 §3.9), `static membership`, `cooperative sticky`;
- observability: `coordinated omission`, `burn rate`, `exemplars`, `native histograms`,
  `head/tail sampling`, `k6`, `goleak`;
- Kubernetes: `CEL`, `envtest`, `ApplicationSet`, `sync waves`, `prune`, `selfHeal`, `Kustomize`;
- TLS/PKI: `CT`, `ECH`, `OCSP`, `SPIFFE/SPIRE`, `BTF`, `CO-RE`, `XDP`, `CAP_BPF`;
- RAG: `ANN`, `BM25`, `cross-encoder`, `MRR`, `nDCG`, `MAP`, `LLM-as-judge`, `OCR`, `ONNX`,
  `sidecar`, `SSE`.

Not all are required to be in the glossary (products and commands can be explained inline). Some terms
are in the glossary (`singleflight`, `goleak`, `MVCC`, `SSI`, `RRF`, `recall@k`), but the chapter does not
reference it on first use; the rule in `STYLE-GUIDE.md` §2 is to define or link. Examples of violations:

- `01/PROJECT.md:174` — `ETag`/`If-Match` without a definition;
- `02/PROJECT.md:322` — `cache stampede`, `penetration`, `avalanche` as known terms;
- `03/PROJECT.md:146` — `traceparent` without format and purpose;
- `04/PROJECT.md:236` — `chart of accounts`, `normal balance`, `trial balance`, `suspense account`
  are named but not explained;
- `05/PROJECT.md:283` — `coordinated omission` without a definition;
- `06/PROJECT.md:330` — `CEL` without an expansion;
- `07/PROJECT.md:119` — `CT`, `OCSP stapling`, `ECH` without an expansion;
- `08/PROJECT.md:282` — `BM25` and `cross-encoder` without definitions.

**What to do:** add 12–15 cross-cutting terms to `GLOSSARY.md`; for the rest — the rule
"first use = expansion + 1 sentence of mechanics". This will not increase the chapters much,
but it will close self-sufficiency.

### 1.6. The §3.x contract is followed unevenly

`BOOK_CONTEXT.md` §1.4 requires each §3.x to have: why → mental model → mechanics → worked example →
failure modes → trade-offs → "Check yourself" → sources. In practice:

| Chapter | §3.x | "Worked example" | "Trade-off" | "Sources" (occurrences) |
|---|---:|---:|---:|---:|
| 01 | 8 | 3 | 2 | 3 |
| 02 | 9 | 1 | 3 | 11 |
| 03 | 9 | 1 | 2 | 12 |
| 04 | 10 | 1 | 2 | 13 |
| 05 | 10 | 1 | 2 | 15 |
| 06 | 10 | 1 | 2 | 13 |
| 07 | 10 | **0** | 3 | 13 |
| 08 | 12 | 2 | 3 | 15 |

The numbers are approximate (some sections use a table without the word "trade-off"), but the conclusion
is robust: **a worked example and trade-off appear in 1–3 sections out of 8–12**, not in every one. Especially
notable in chapter 07: not a single section formatted as a worked example, although there is code in §3.3–3.4.

Deep sections §3.9/3.10/3.12 often start immediately with `**Mental model.**` without "Why you need to know this"
and without a worked example:

- `03/PROJECT.md:447` — "**Mental model.** A gRPC connection is a long-lived HTTP/2 stream…";
- `05/PROJECT.md:416` — "**Mental model.** SLO is an answer to 'what is good for the user?'…";
- `06/PROJECT.md:487` — "**Mental model.** Cache/informer is a read optimization…";
- `07/PROJECT.md:411` — "**Mental model.** TLS authenticates the channel, not the user…";
- `08/PROJECT.md:508` — "**Mental model.** RAG is a funnel…".

Problem: such sections read like lecture notes rather than a teaching section; the §3.x contract is not
applied to them. If these are intentional "deep dives", they should be named differently and not required to follow the full
template; if they are regular §3.x sections, add the missing elements.

**What to do:** introduce a "contract card" in each chapter (a table of §3.x × elements) and close
the gaps only in key sections. There is no need to mechanically add a trade-off to every overview
section — the §1.4 contract allows a brief variant for overview topics.

### 1.7. Code: "verified" does not mean "correct"

10 examples with `// verified` compile (checked by `scripts/check_go_examples.py`), but
compilation does not catch semantic errors:

| Where | What is wrong | Why it matters |
|---|---|---|
| `01/PROJECT.md:260–290` | `run()` uses `srv.ListenAndServe()`, but `srv` is not declared; `slog` is not imported | The example cannot be copied; the reader does not see how `srv` and `run()` are connected |
| `07/PROJECT.md:208–213` | `Rewrite` uses `target`, but the variable is not declared | The ReverseProxy example cannot be reproduced |
| `06/PROJECT.md:100–111` | Reconcile returns `nil` if `Generation == ObservedGeneration`, without checking child resources | Teaches the wrong thing: drift/deletion of a Deployment will not be corrected |
| `07/PROJECT.md:153–163` | `certStore` is a plain map, without `atomic.Pointer`/mutex | The text says "update atomically", but the example does not show this |
| `08/PROJECT.md:144–161` | `chunkRunes` is fixed-size, although §3.3 recommends recursive | The worked example demonstrates a baseline that it itself criticizes |
| `02/PROJECT.md:183–190, 210–230` | SQL selects `key`, Go code does not | The relay loses the partition key; per-aggregate ordering breaks |
| `03/PROJECT.md:255–284` | `retryIdempotent` retries any error except `context`; a gRPC deadline arrives as `codes.DeadlineExceeded`, not `context.DeadlineExceeded` | Contradicts the text "retry only for idempotent operations and Unavailable" |

**What to do:** for each `verified` example, add semantic acceptance: input → step →
result → check; a test that fails if the teaching point is removed. Examples that show an
anti-pattern should be marked `bad example` and accompanied by a corrected variant.

Separately: **a cross-cutting contradiction about a transaction and an external call.** `03/PROJECT.md:448` teaches:

> "A transaction during an HTTP call. While an external request is in progress, locks and a snapshot are held…
> Gather data → close → call → open a new one."

But `PG/04-idempotency-outbox.md:443` and `02/PROJECT.md` (the relay) publish to Kafka **inside**
the transaction:

> "`Publish` is called inside the transaction: the connection is busy, so the batch is small…"

This is not necessarily an error (for outbox it is a deliberate compromise), but the reader sees two
opposite rules without an explanation of when each applies. An explicit callout is needed:
"Simplification: the outbox relay holds the transaction while publishing; in a high-load variant,
rows are first 'claimed' with a separate `UPDATE ... RETURNING`, published outside the transaction, and marked
again" — plus a reference from chapter 03 to this exception.

### 1.8. Duplication

`CM` §4 already acknowledges: "Duplicated: Outbox (02/04), idempotency (01/04), SLO (05/07) —
keep one canonical section + links". This has not been done. There is also the line "Contradicts — no
obvious ones after P0/P1"; after this audit it is false: see §1.7, §1.9 and chapters 04, 06, 08.

| Topic | Where | Problem |
|---|---|---|
| Outbox | 02 §3.3; `PG/04`; 04 M4 | Three descriptions, two different schemas (`key/topic/payload` vs `aggregate_type/aggregate_id/event_type`), no theory in 04 |
| Idempotency | 01 §3.6; 04 §3.5; `PG/04` | **Reconciled on 10.12.2026:** the canonical form is a separate `idempotency_keys` table; `transfers.idempotency_key` in the mini-ledger is marked as a simplification without TTL (PG/04 §4.4) |
| Money/double-entry | 04 §3.2; `PG/01`, `PG/04`, `PG/PRACTICE` | **Reconciled on 10.12.2026:** `bigint` minor units vs `numeric(20,2)` — deliberate models, a mapping table and the ×100 rule in `PG/02` |
| SLO | 05 §3.7/3.10; 08 M6 | Different depth, no link to the canonical section |
| Kafka guarantees | 02 §3.2 and §3.9 | §3.9 adds ISR/transactions but does not reference §3.2 |

Separately: the deep sections 03 §3.9, 05 §3.10, 06 §3.10, 07 §3.10, 08 §3.12 largely
repeat previous sections rather than adding anything new:

- `03/PROJECT.md:454` — "**Balancing.** Headless + `round_robin`/`pick_first`; `dns:///`…" —
  a repeat of §3.3 with no new details;
- `03/PROJECT.md:464` — "**Kubernetes details.** `EndpointSlice`, `NetworkPolicy`, QoS, PDB" —
  a repeat of §3.6;
- `06/PROJECT.md:487–508` — a repeat of CRD/webhooks/Terraform/Argo;
- `07/PROJECT.md:411–435` — a repeat of TLS/PKI/transport/Linux/eBPF;
- `08/PROJECT.md:508–534` — a repeat of metrics/pgvector/BM25/RRF/injection.

**What to do:** keep one canonical section per topic; in the others — 2–3 sentences and
a link to `§3.x`. Rewrite the deep dive so that it adds **settings, numbers, edge cases,
and failure modes** rather than retelling what has already been said.

### 1.9. Cross-cutting entities: three schemas for the same tables

This is a blocking problem for practice: the reader builds one schema in chapter 01/04, and in the
PostgreSQL section sees another.

#### `idempotency_keys`

| Field | 01 §3.6 | `PG/04` | `PG/init/01-schema.sql` |
|---|---|---|---|
| `user_id` | `bigint` | `uuid` | `uuid` |
| `key` | `text` | `text` | `text` |
| `request_hash` | `bytea` | `text` | `text` |
| `status` | no | `in_progress/completed/failed` | `in_progress/completed/failed` |
| `status_code` | `int not null` | `response_code` nullable | `response_code` nullable |
| `response` | `jsonb not null` | `response_body` nullable | `response_body` nullable |
| `expires_at` | no | yes | yes |

Consequence: in chapter 01, a key cannot be inserted before a response is received (`status_code` and `response`
are mandatory), but in the PostgreSQL section it can. This is not a "simplification", this is a different model.

#### `outbox`

| Field | 02 §3.3 | `PG/04` | `PG/init` |
|---|---|---|---|
| `id` | `bigserial` | `bigint identity` | `bigint identity` |
| `topic` | yes | no | no |
| `key` | yes | no | no |
| `aggregate_type` | no | yes | yes |
| `aggregate_id` | no | yes | yes |
| `event_type` | no | yes | yes |
| `payload` | `jsonb` | `jsonb` | `jsonb` |
| `attempts` | no | yes | yes |

Consequence: the relay in chapter 02 cannot use the schema from the PG section without a rewrite; and
`key` (partition key) in chapter 02 is lost in the Go example.

#### Money and ledger

| Entity | 04 | `PG/init` |
|---|---|---|
| Account | `accounts(owner_id, kind, account_type, currency, balance_minor bigint, version, status)` | `accounts(user_id, currency, balance numeric(20,2), version, created_at)` |
| Transaction | `ledger_transactions(id, transfer_id, kind, ref_tx_id, status, created_at)` | none; `transfers` is linked directly to `ledger_entries` |
| Entry | `entries(tx_id, account_id, amount_minor bigint, currency)` | `ledger_entries(transfer_id, account_id, amount numeric(20,2))` |
| Statuses | `pending/posted/settled/failed/reversed` | `pending/completed/failed` |
| Entry currency | `entries.currency` | none (taken from the account) |
| System account | `kind='external'` and `kind='suspense'` | none |

Consequence: `BOOK_CONTEXT.md` §4.1 says the PG section "does not introduce new entities", but
in fact it introduces `ledger_entries` instead of `entries`, `amount` instead of `amount_minor`, `balance`
instead of `balance_minor`, and a different set of statuses. The reader cannot transfer SQL from chapter 04
to PRACTICE without edits.

**Worse:** the PG seed data violates the invariant `balance = sum(entries)`, which chapter 04 declares
primary. In `PG/init/01-schema.sql`, accounts have balances of 900/550/50, while `ledger_entries` contain
only two pairs of entries; there are no opening entries. `PG/PRACTICE.md:66–68` suggests computing
`opening_balance = balance - SUM(amount)`, i.e., it acknowledges that the invariant does not hold.
This is acceptable as a teaching device ("explain why an opening entry is needed"), but then
chapter 04 must not claim `balance = sum(entries)` without a caveat about the initial balance.

**Decision 10.12.2026:** the second option was chosen — the PG schema remains a simplified teaching model,
but the discrepancy is no longer only "in words". In `reference/research/postgresql/02-schema-design.md`, a
mapping table was added for every field (accounts, transfers, `ledger_transactions` → `transfers`,
`entries` → `ledger_entries`, units, statuses, idempotency, outbox) along with transfer rules:
×100 for amounts, `posted`/`settled` → `completed`, `balance - opening = SUM(amount)`. In chapter 04
§3.2, instead of a caveat there is a link to this table and a brief summary. The idempotency
recommendation is unified: the canonical form is a separate `idempotency_keys` table, and `transfers.idempotency_key`
in the mini-ledger is marked as a simplification without TTL (PG/04 §4.4). `BOOK_CONTEXT.md` §4.1 no longer
promises "not to introduce new entities" but references the mapping. The first option was rejected:
it requires rewriting 44 PRACTICE tasks, the CHEATSHEET, and all SQL examples, and removes the lesson about
`numeric` — the cost outweighs the benefit, while the mapping table covers query transfer.

### 1.10. The file structure diverges from `OUTLINE.md`

- `OUTLINE.md` §7 promises `chapters/00-route/`, `chapters/NN-slug/`; there is no `chapters/` directory,
  the canonical text lives in `projects/NN-slug/PROJECT.md`.
- Chapter 00 has no `PROJECT.md`; there is only `lessons/0000-course-map.html`. For a book where
  "`PROJECT.md` is the canonical source", this exception is not described.
- Section IX in `OUTLINE.md` §7 is listed as `postgresql/`; the canonical Markdown lives in
  `reference/research/postgresql/`, while `postgresql/` contains HTML and `init/`.
- `postgresql/init/01-schema.sql` and `reference/research/postgresql/init/01-schema.sql` are
  two copies; any edit to one diverges from the other.

**What to do:** either update `OUTLINE.md` §7 to match the actual structure, or create
`chapters/` and move the canon there; for chapter 00, create a `PROJECT.md` (can be short) and
generate HTML from it. For the two `init` files — a symlink or a CI identity check.

Separately: `OUTLINE.md` §8 puts ✅ on all chapters, but under the §1.5/§1.6 contract this is not true —
six chapters are below the volume, there are no transitions, and chapter 07 has not a single worked example. The readiness
status must be recalculated after P0/P1, otherwise it is misleading.

---

## 2. Chapter 00 and front matter

**Fact:** the chapter exists only as `lessons/0000-course-map.html`; there is no `PROJECT.md`.

### 2.1. What is not covered

- **Diagnostics.** `OUTLINE.md:65` promises 10 questions on Go, SQL, HTTP, Linux; the lesson has
  6 questions, and none on SQL, HTTP, or Linux. This changes calibration: a reader with weak SQL
  will not learn about it until chapter 01 §3.4.
- **0.1 "How to read the book".** There is the sequence "briefing → theory → milestones → check",
  but there is no "theory → code → test" rule and no explanation of how to use `theory.html`/`plan.html`
  together with `PROJECT.md`.
- **0.2 "For whom and why".** There is an introductory paragraph about C++ → Go, but no reader profile and no
  explanation of what a C++ background provides (and where the analogies break down).
- **0.3 "What is not in the book".** No frontend, C++/Rust, GOST cryptography, LeetCode marathon.
  This is important: otherwise the reader expects the wrong things from the book.
- **0.4 "Conventions".** There is no section explaining callouts, the `verified` label,
  `§` references, and versions; they exist in the HTML, but the reader does not know what they mean.
- **0.5 "English track and mock interviews".** There is a paragraph "English mock from project 03", but no
  30–45 min/day track and no mock schedule after every two chapters.
- **00.5 "Rhythm and progress".** There is "Rhythm of the day", but no link to progress export/import and
  no "do not skip DoD" rule (perhaps this is in the "Site Guide" — then a link is needed).
- **00.6 "First step".** There is a link to the briefing of 01, but no exact M0 commands: repository,
  `go mod init`, compose.

### 2.2. Where the logic is broken

> "Answer six questions without peeking." — `lessons/0000-course-map.html`
> (section "Diagnostics")

Problem: `OUTLINE.md` promises 10 questions, while the questions cover Go, errors, N+1, Kafka,
readiness, pprof. There is no SQL, HTTP, or Linux — that is, precisely the topics that chapter 01 considers
prerequisites. The result "0–2 / 3–4 / 5–6" cannot calibrate the start by SQL.

> "0–2 correct: start with project 01 and do not skip M0–M2… 3–4: project 01 can be completed
> faster… 5–6: start with M2 of project 01…"

Problem: for 5–6 there is no reference to SQL/HTTP; a reader with 6/6 on Go but zero SQL will receive
the recommendation "start with M2" and land in M2 (schema and data access) without the basics. A
separate score for SQL/HTTP/Linux or an explicit caveat is needed.

### 2.3. Self-sufficiency

The lesson assumes the reader knows what `context.WithTimeout`, `errors.Is`, N+1,
consumer group, readiness probe, and pprof heap are. For the audience "C++ developer who does not
know Go specifics", this is normal as diagnostics, but not as instruction. The problem is not the questions, but that
the lesson does not explain what to do with wrong answers other than "start with 01".

### 2.4. Specification for revision

**P0**
- [ ] Add 4 questions: SQL (`EXPLAIN`, NULL/`NOT IN`), HTTP (`401/403`, `409/422`), Linux
  (`ulimit`/`ss`), Go (`defer`/`panic`). Total 10, as in `OUTLINE.md`.
- [ ] Add sections 0.1–0.5 to the `PROJECT.md` of chapter 00 and generate HTML from it.
- [ ] Add "What should be on the machine": Go 1.27, Docker/compose, `make`, `git`, `curl`,
  `k6`/`hey` (`BOOK_CONTEXT.md` §2.2).

**P1**
- [ ] Add a table "diagnostic score → starting milestone → expected time" with separate
  columns for Go/SQL/HTTP/Linux.
- [ ] Add the paths from `OUTLINE.md` §5 and the rule "if a chapter is skipped, which milestones
  to replace".
- [ ] Add progress export/import and the rule "DoD is not skipped".

---

## 3. Chapter 01 — TaskFlow

**Metric:** 3,793 words in §3 (within contract), §3.1–3.8, 50 hours of practice.

### 3.1. What is not covered

| Plan requirement | Where | What is missing in the theory | Status |
|---|---|---|---|
| M3: registration/login, bcrypt/argon2id, JWT, RBAC | `01/PROJECT.md:735–744` | There is not a single §3.x on authentication/authorization; terms only in M3 and §3.8 | `closed` — §3.9 "Authentication and authorization" (~560 words): KDF, JWT, RBAC matrix, tenant isolation, failure modes, trade-offs |
| M4: Idempotency-Key, TTL, retry with a different body | `01/PROJECT.md:748–757` | The schema does not allow a claim before a response; no status/expires_at; no cleanup | `closed` — §3.6: `status`, nullable `response_*`, `expires_at`, canonical `request_hash`, 5 algorithm branches, cleanup |
| M1: config from env, `slog`, request ID | `01/PROJECT.md:716–723` | No env parsing/validation, log schema, request ID propagation | `closed` — §3.10 "Config, logging, observability" (~420 words) + `loadConfig` worked example |
| M2: migrations, `pgxpool`, EXPLAIN | `01/PROJECT.md:727–733` | No migration file, `pgxpool` sizing, `pgx.ErrNoRows` example | `closed` — §3.4: goose file with `NO TRANSACTION`, rule `instances × MaxConns < max_connections`, `23505`/`unique_violation` |
| M5: testcontainers, `httptest`, `-race`, CI | `01/PROJECT.md:761–768` | No testcontainers setup, `TestMain`, `httptest` example, CI YAML | `closed` — §3.5: `TestMain` testcontainers, `httptest`, fuzz, service coverage gate, CI step |
| M6: OpenAPI, runbook, benchmark | `01/PROJECT.md:772–778` | No OpenAPI, error format, runbook template | `closed` — §3.3: OpenAPI 3.1 (`Problem`, `Task`, `Idempotency-Key`) + 5 curl; runbook/benchmark — artifacts of §4 M6, not theory |
| DoD: `compose up`, migrations automatically | `01/PROJECT.md:780–789` | No compose, healthcheck, running migrations on startup | `closed` — §3.7: compose with `healthcheck`, one-shot `migrate`, `api` with `depends_on`, Makefile, workflow |

Specific questions the reader will not find an answer to (checked on 10.12.2026):

| Question | Where the answer is |
|---|---|
| How to store a password: bcrypt cost, argon2id parameters, pepper? Where to compare? | §3.9: cost 10–12, OWASP `m=19 MiB, t=2, p=1`, `CompareHashAndPassword`, pepper as an option |
| How to validate JWT: `alg`, `exp`, `iss`, `aud`, `kid`, key rotation, revocation? | §3.9: `alg` allowlist, all claims, `kid` for rotation, revocation via `sessions.revoked_at` or short TTL |
| How is RBAC owner/admin/member structured and where are permissions checked? | §3.9: action matrix and the rule "`team_id` from JWT, not from the body" |
| How does `pgxpool` work and how many connections should be set? | §3.4: `MaxConns`/`MinConns`/`MaxConnLifetime`/`HealthCheckPeriod` and the formula from `max_connections` |
| How to apply migrations and roll back locally? | §3.4: `goose up`/`down` and an example of a reversible file |
| How to test with a real DB and not make CI flaky? | §3.5: test levels, testcontainers is named, but there is no setup code (`partial`) |
| What is the unified error format and how to document it in OpenAPI? | §3.3: Problem Details RFC 9457; no binding to OpenAPI (`partial`) |
| How to limit rate limit in a cluster? | §3.6: explicit caveat that the in-memory variant is single-instance; no Redis variant |
| How to clean up idempotency keys? | §3.6: `expired`/takeover branch and background cleanup by `expires_at` |
| How do `ETag`/`If-Match` work and how do they differ from `version`? | §3.2: selection table and the decision "`version` for TaskFlow" |

### 3.2. Where the logic is broken

> "`status_code int not null`, `response jsonb not null`" — `01/PROJECT.md:581–589`
>
> "Algorithm: `INSERT ... ON CONFLICT DO NOTHING RETURNING`; if there is no row, read the
> existing one…" — `01/PROJECT.md:592`

Problem: to "claim" a key, a row must be inserted **before** the operation is performed, but the schema
requires `status_code` and `response` already at insert time. There is no `status` (`in_progress/completed/failed`),
no `expires_at`, although the text requires TTL. As a result:
- it is impossible to distinguish "key is claimed, operation is in progress" from "operation is completed";
- it is impossible to insert a key without a fake response;
- there is nothing to implement TTL with;
- on conflict and a subsequent `SELECT`, there is no branch for "the row is still absent" (the key was removed by cleanup
  or by a concurrent transaction); the algorithm assumes the row is always present.

> "`{"empty title", CreateTask{}, ErrValidation}`" — `01/PROJECT.md:536`
>
> "`ValidationError` must implement `Error()` and, if necessary, `Unwrap()`" —
> `01/PROJECT.md:339`

Problem: in §3.3 the taxonomy is `ValidationError` (typed), while in the test it is `ErrValidation` (sentinel).
`errors.Is(err, ErrValidation)` will not work if the service returns `ValidationError`.
Either add a sentinel or test via `errors.As`.

> "`srv.ListenAndServe()`" — `01/PROJECT.md:267`, while `srv` is declared only in
> a separate snippet in §3.2 (`01/PROJECT.md:125`), and `slog` is not imported.

Problem: the graceful shutdown worked example cannot be reproduced as a single file. For a chapter
that teaches "starts with one command", this is a bad signal.

> "`docker-compose.yml` with PostgreSQL 16." — `01/PROJECT.md:708`

Problem: the canon is PostgreSQL 19 (`BOOK_CONTEXT.md:149`); the PG section uses 18, testcontainers —
17, the style guide — 16. The reader gets four versions in one course.

> "For `PATCH /tasks/{id}`, use `ETag`/`If-Match` or the `version` field." —
> `01/PROJECT.md:174–176`

Problem: two mechanisms, neither is explained; M4 implements only `version`. The reader does not
understand why `ETag` is needed when there is `version`, and vice versa. A selection table and an explicit decision
for the project are needed.

> "`mapError`" handles only `ErrNotFound`, `ErrConflict`, `ErrForbidden`
> (`01/PROJECT.md:321–332`), while the table below promises `ValidationError`, `ErrUnauthenticated`,
> `ErrRateLimited` (`01/PROJECT.md:343–351`).

Problem: the table and the function diverge; the reader does not know which variant is canonical.

**Status on 10.12.2026:** all seven items are closed in `projects/01-taskflow/PROJECT.md`:
`idempotency_keys` was reworked (§3.6, branches `in_progress`/`completed`/`failed`/`expired`),
`ErrValidation` was replaced with `ValidationError` + `errors.As` (§3.5), the shutdown example was assembled as
a single file `// verified: go build` (§3.2), PostgreSQL 16 → 19 in M0, `ETag`/`version` received
a selection table and an explicit decision (§3.2), `mapError` was expanded to six outcomes and matches the table
(§3.3). Check: `python3 scripts/check_go_examples.py` — 13/13 ok.

### 3.3. Self-sufficiency

Without definitions on first use: `pgx`/`pgxpool`, `ETag`, `If-Match`, `slowloris`,
`SSE`, `MVCC`, `SSI`, `write skew`, `23505`, `bcrypt`/`argon2id`, `JWT`, `RBAC`,
`testcontainers`, `OpenAPI`, `runbook`, `token bucket`, `slog`.

Especially:
- `MVCC` is introduced as "PostgreSQL is an MVCC database" (`01/PROJECT.md:373`), but there is no expansion and no
  snapshot mechanism; `write skew` appears in a footnote of the isolation table (`:431`) without
  a definition, and chapter 04 explains it later.
- `23505` appears in failure modes (`:499`) without the name `unique_violation`.
- `bcrypt`/`argon2id` and `JWT` — only in M3 and §3.8; for a C++ developer this is not basic knowledge.

**Status on 10.12.2026:** `partial`. Defined on first use: `slowloris`, `SSE`,
`ETag`/`If-Match`, `pgx`/`pgxpool`, `SQLSTATE` + `unique_violation`, `bcrypt`/`argon2id`, `JWT`,
`RBAC`, `slog`, request ID, testcontainers, OpenAPI. Still without expansion: `MVCC`/`write skew`
(deliberately deferred to §3.4 of chapter 04, but there is no link from chapter 01), `runbook`, and `token bucket`.
New terms were added to `GLOSSARY.md` and `BOOK_CONTEXT.md` §3.

### 3.4. Specification for revision

**P0**
- [x] Add §3.9 "Authentication and authorization" (500–700 words): password storage
  (bcrypt cost / argon2id), JWT (structure, `alg`, `exp`, `iss`, `aud`, `kid`, rotation,
  revocation), RBAC matrix owner/admin/member, tenant isolation, failure modes, trade-offs.
  **Done 10.12.2026:** §3.9, ~560 words, references to RFC 7519, OWASP Password Storage, `bcrypt`.
- [x] Rework `idempotency_keys`: `status` (`in_progress/completed/failed`), nullable
  `response_code`/`response_body`, `expires_at`, `request_hash` with JSON canonicalization; algorithm
  with branches `in_progress` → `409 + Retry-After`, `completed` → replay, `failed/expired` →
  takeover; background cleanup. **Done 10.12.2026:** §3.6, schema + 5 algorithm branches.
- [x] Fix the examples: declare `srv`, import `slog`, replace `ErrValidation` with
  `ValidationError` or add a sentinel, expand `mapError` to match the table.
  **Done 10.12.2026:** §3.2 (`// verified: go build`), §3.3 (6 outcomes), §3.5 (`errors.As`).
- [x] Add §3.9/§3.10 "Config, logging, observability": env parsing/validation, JSON `slog`,
  request ID in logs and response, PII, log levels.
  **Done 10.12.2026:** §3.10, ~420 words, `loadConfig` worked example with a list of required env vars.
- [x] Add a migration worked example: `goose` file, `-- +goose Up/Down`,
  `CREATE INDEX CONCURRENTLY` + `NO TRANSACTION`, CI check.
  **Done 10.12.2026:** §3.4; `NO TRANSACTION` syntax verified against the pressly/goose README.

**P1**
- [x] Add testcontainers/`httptest`/fuzz examples and a service coverage gate.
  **Done 10.12.2026:** §3.5 — `TestMain` testcontainers (`postgres:19-alpine`), `httptest`
  (`newRouter`, code/body checks), `FuzzValidateTitle` (invariant, not output), 70% gate
  via `go tool cover -func` + `awk`.
- [x] Add OpenAPI + a unified error format (e.g., RFC 9457) and 5 curl examples.
  **Done 10.12.2026:** §3.3 — OpenAPI 3.1 (`Problem` RFC 9457, `version`/`ETag` in `Task`,
  `Idempotency-Key`), 5 curl with expected codes, a paragraph on syncing the spec with code.
- [x] Add `pgxpool` sizing: `instances × MaxConns < max_connections`, `MinConns`,
  `MaxConnLifetime`, `HealthCheckPeriod`. **Done 10.12.2026:** §3.4, rule + source.
- [x] Add a Redis rate limit or explicitly limit the in-memory variant to a single instance.
  **Done 10.12.2026:** §3.6, explicit single-process limitation.
- [x] Add "What's next" and a link to chapter 02. **Done 10.12.2026:** §8 of the chapter.
- [x] DoD: `docker compose up` and automatic migrations on startup.
  **Done 10.12.2026:** §3.7 — compose (`healthcheck`/`pg_isready`, one-shot `migrate`,
  `api` with `depends_on: migrate: service_completed_successfully`), Makefile targets, GitHub Actions
  workflow, failure modes (migrations in two replicas, `depends_on` without healthcheck, secrets).

---

## 4. Chapter 02 — Pulse

**Metric:** 2,479 words in §3 (at the contract boundary), §3.1–3.9, 48 hours of practice.

### 4.1. What is not covered

| Plan requirement | Where | What is missing in the theory | Status |
|---|---|---|---|
| M0: compose with Kafka/Postgres/Redis/ClickHouse | `02/PROJECT.md:528–534` | No compose, no topic creation, no broker configuration | `partial` — §3.9 gives a table of Kafka settings and Java→kgo, M0 was rewritten for Kafka KRaft; no compose file and no topic creation commands |
| M2: relay, `acks=all`, idempotent producer, `outbox_unpublished` | `02/PROJECT.md:545–553` | No franz-go config, no backoff, no key in the Go example | `closed` — §3.3: `aggregate_id` in all layers, claim phase with `SKIP LOCKED`, backoff/`available_at`, `ProduceSync`; §3.9: `AllISRAcks`, idempotent producer |
| M3: consumer, `processed_events`, manual commit, DLQ, ClickHouse batch | `02/PROJECT.md:555–564` | No consumer loop, commit, batch insert, replay | `closed` — §3.2 (loop, `CommitRecords`, retention rule), §3.4 (DLQ, replay), §3.6 (batch, TTL, `ReplacingMergeTree`) |
| M4: Redis cache/lock/rate limit | `02/PROJECT.md:566–575` | No cache-aside code, singleflight, Lua, fencing | `closed` — §3.5: three cache failure modes, DB-lease with `version` as fencing token, token bucket + Lua for a cluster |
| M5: metrics, testcontainers, 1k events/s | `02/PROJECT.md:577–585` | No metric types/labels, no testcontainers | `partial` — §3.7: metric types, alerts, testcontainers for Kafka/Redis/ClickHouse; no load scenario for 1k events/s |
| M6: runbook, replay DLQ | `02/PROJECT.md:587–595` | No replay procedure and criteria | `partial` — §3.4 gives a replay procedure and the criterion `dlq_size == 0`; no runbook template |

Specific questions:

- How many partitions and replicas, what `min.insync.replicas`?
- Which `acks`, compression, linger, batch size?
- What does the consumer loop look like in franz-go: `PollFetches`, `CommitRecords`, rebalance?
- How to commit an offset after processing and not lose it on a crash?
- How does a schema registry work and how to catch incompatible changes?
- How to implement cache-aside, TTL+jitter, singleflight?
- How to make a Redis lock safe for a long-running task?
- How to batch inserts into ClickHouse and deduplicate?
- How to replay a DLQ without creating duplicates?
- What PII/retention do events have?

### 4.2. Where the logic is broken

> "`docker-compose`: Redpanda (Kafka API), PostgreSQL, Redis, ClickHouse." —
> `02/PROJECT.md:530`

Problem: the canon is Apache Kafka 4.x (KRaft), but the chapter builds the project on Redpanda. This is not just
another product: transactions, ISR, `acks`, rebalance behavior, and tooling may differ.
If Redpanda is a deliberate choice, this must be stated in §1/§3.1 and `BOOK_CONTEXT.md` updated;
if not — replace compose with Kafka KRaft and remove Redpanda from the sources.

> Relay SQL: "`select id, topic, key, payload`" (`02/PROJECT.md:183–190`), while the Go example:
> "`type outboxRow struct { ID int64; Topic string; Payload []byte }`" and
> "`SELECT id, topic, payload`" (`02/PROJECT.md:210–230`).

Problem: `key` is the partition key on which per-entity ordering depends. The Go example loses it,
so the relay publishes without a key; ordering by `aggregate_id`/`user_id` breaks.
This contradicts §3.1 ("the key sets the partition") and M2 ("publishing with the `user_id` key").

> "Relay on `database/sql`… in the project the same loop is written on `pgx`" — `02/PROJECT.md:196`

Problem: `BOOK_CONTEXT.md` §2.4 explicitly forbids `database/sql` as the main path (only
a comparison with `pgx` in chapter 01). The worked example teaches a non-canonical path; the reader will copy
`database/sql` into the project. Either rewrite it on `pgx`, or mark it as a "comparison" and provide
a `pgx` variant next to it.

> "`processed_events` also grows: clean it up by retention (7–30 days)" —
> `02/PROJECT.md:132–133`

Problem: there is no rule that deduplication retention must be **at least** the maximum Kafka
replay/retention window. If `processed_events` is cleaned up before Kafka stops storing events, then
replaying an old range will reapply the effect. The rule
`dedup_retention >= kafka_retention + safety_margin` and a replay test after cleanup are needed.

> "`SET key value NX PX ttl` + ownership check on delete (Lua). Redlock has known
> limitations…" — `02/PROJECT.md:329–330`

Problem: for a background task that may run longer than the TTL, an ownership check on delete
does not protect against two executors: the lock expired, the second worker took the task, the first is still writing.
A fencing token (a monotonic number) or a DB-lease with `locked_until`/`version` is needed; the M4 acceptance
"two workers do not take the same background task" is not guaranteed without this.

> "`enable.idempotence=true`… `transactional.id`, `initTransactions`, `beginTransaction`,
> `sendOffsetsToTransaction`, `commitTransaction`" — `02/PROJECT.md:489–496`

Problem: these are Java client configs/APIs, while the book's canon is franz-go (`kgo`). The reader cannot
transfer the names into code. A "Java concept → franz-go" table and an example in `kgo` are needed
(or an explicit caveat that §3.9 is conceptual and the code is in M2/M3).

> "For cache stampede — `singleflight`; for penetration — negative cache; for avalanche —
> jitter." — `02/PROJECT.md:322–327`

Problem: three terms are used as known ones. For an audience that does not know Redis, this
blocks understanding. One sentence is needed for each: what it is, what it looks like, and how it is treated.

### 4.3. Self-sufficiency

Without a definition: `ISR` (expansion only in §3.9), `CDC`, `Debezium`, `schema registry`,
`Redpanda`, `Redlock`, `singleflight` (in the glossary, not explained in the chapter), `cache stampede`,
`penetration`, `avalanche`, `MergeTree`, `parts explosion`, `materialized view`,
`LowCardinality`, `static membership`, `cooperative sticky`, `transactional.id`,
`sendOffsetsToTransaction`, `read_committed`, `manual commit`.

**Status on 10.12.2026:** `partial`. Defined: `ISR` and `acks` (§3.9), `cache stampede` /
`penetration` / `avalanche` (§3.5), `fencing token` and DB-lease (§3.5), `schema registry` and compatibility
modes (§3.9), `MergeTree`/`TTL`/`parts explosion` (§3.6), `cooperative sticky` and
`static membership` (§3.9), Java concepts `transactional.id`/`sendOffsetsToTransaction`/
`read_committed` are translated by a table into kgo terms (§3.9). Still without expansion: `CDC`,
`Debezium` (named as an alternative without mechanics), `Redpanda` (mentioned only in trade-off),
`manual commit` (described in words, without the term).

**Status on §4.2:** all seven items are closed in the text: Kafka instead of Redpanda (M0/M2/M4/M5, §7),
`aggregate_id` in all layers of the relay (§3.3), relay on `pgx`/`kgo` instead of `database/sql`, rule
`dedup_retention >= kafka_retention + safety_margin` (§3.2), DB-lease with fencing token instead of
"Lua + ownership check" (§3.5), "Java → kgo" table (§3.9), definitions of cache failure modes (§3.5).

### 4.4. Specification for revision

**P0**
- [x] Decide the fate of Redpanda: either Kafka KRaft in the canon or an explicit compatibility caveat and
  a check of transactions/ISR/`acks` on Redpanda; update `BOOK_CONTEXT.md` §2.1.
  **Done 10.12.2026:** the chapter is moved to Kafka 4.x KRaft (metadata, M0/M2/M4/M5, §7);
  Redpanda is no longer in the text. The canon was not changed.
- [x] Fix the outbox relay: add `key` to `outboxRow`, `SELECT id, topic, key, payload`,
  publishing with a key; add `aggregate_id`, `attempts`, `last_error`, backoff, and reclamation of
  stuck rows. **Done 10.12.2026:** §3.3, the column is named `aggregate_id` (matches the
  canonical schema of the PG section), claim phase via `UPDATE ... RETURNING`, `available_at`,
  `locked_at`, backoff with a bounded degree.
- [x] Replace the `database/sql` example with `pgx` or mark it as a comparison and provide `pgx` code.
  **Done 10.12.2026:** §3.3 rewritten on `pgx` + `kgo`, `database/sql` removed.
- [x] Add a deduplication retention vs Kafka retention rule + a replay test.
  **Done 10.12.2026:** §3.2, `dedup_retention >= kafka_retention + safety_margin` + test.
- [x] Add a fencing token/DB-lease for the background task or change the M4 acceptance.
  **Done 10.12.2026:** §3.5, `background_jobs` with `locked_until`/`locked_by`/`version`,
  takeover is recorded by version; the Redlock paragraph was rewritten.

**P1**
- [x] Add a table of Kafka settings: partitions/RF, `min.insync.replicas`, `acks`,
  compression, linger, `max.poll.records`, `max.poll.interval.ms`, session/heartbeat,
  `auto.offset.reset`. **Done 10.12.2026:** §3.9, with a column of kgo equivalents.
- [x] Add a consumer loop in franz-go: `PollFetches`, `CommitRecords`, rebalance handling,
  graceful shutdown. **Done 10.12.2026:** §3.2 (loop, `DisableAutoCommit`, `AtEnd`), §3.9
  (rebalance, `BlockRebalanceOnPoll`).
- [x] Add schema registry/contract evolution with Protobuf/Avro and CI.
  **Done 10.12.2026:** §3.9, compatibility modes + CI check.
- [x] Add ClickHouse: batch insert, dedup, TTL, materialized view, `ORDER BY` for queries.
  **Done 10.12.2026:** §3.6, DDL + batch example + dedup trade-off.
- [x] Add metric types/labels and alerts on lag/DLQ; testcontainers for Kafka/Redis/ClickHouse.
  **Done 10.12.2026:** §3.7, counter/gauge/histogram, two alerts, testcontainers.
- [x] Add "What's next" and a link to chapter 03. **Done 10.12.2026:** §8 of the chapter.

---

## 5. Chapter 03 — Mesh

**Metric:** 3,713 words in §3 (within the 2,500–4,000 contract), §3.1–3.9, 54 hours of practice.

**Status:** closed on 10.12.2026. All items in §5.1–5.4 below are the original gaps at the time of the audit;
each is closed in `projects/03-mesh/PROJECT.md`, and the web version was rebuilt into `theory.html`/`plan.html`.
The result is in §5.5.

### 5.1. What is not covered

> Line numbers in the table are from the time of the audit, before the 10.12.2026 edit; after rewriting
> §3 they shifted.

| Plan requirement | Where | What is missing in the theory |
|---|---|---|
| M0: `buf.yaml`, proto, breaking, health | `03/PROJECT.md:485–493` | No `buf` configs, well-known types, enum rules, JSON mapping |
| M1: gRPC server, interceptors, validation, bufconn | `03/PROJECT.md:495–502` | No server code, error mapping, bufconn |
| M2: CRUD, deadlines, metadata, streaming | `03/PROJECT.md:504–512` | No streaming code, client, deadline propagation |
| M3: grpc-gateway, error mapping, CORS, OpenAPI | `03/PROJECT.md:514–521` | grpc-gateway is not explained; no annotations |
| M4: kind, ingress, metrics-server, Deployment/Service/HPA/PDB, Helm | `03/PROJECT.md:523–534` | Not a single YAML; no kind/ingress/image load steps |
| M5: OTel, metrics, retry, breaker, bulkhead | `03/PROJECT.md:536–545` | No OTel setup, breaker code |
| M6: integration test, load, runbook | `03/PROJECT.md:547–555` | No test harness and no load |

Specific questions:

- How to write `buf.yaml`/`buf.gen.yaml` and what does `buf breaking` catch?
- How to evolve enum, `oneof`, `map`, `optional`, well-known types?
- What do a gRPC server and client look like, all four streaming modes?
- How to map domain errors to `codes.*` and `status.WithDetails`?
- How to pass a deadline and metadata, how to read them in an interceptor?
- How to set up OTel propagation and sampling?
- Which K8s manifests are needed and with what numbers?
- How do HPA/PDB/NetworkPolicy work and what goes in the YAML?
- How to build a Helm chart and values schema?
- How does grpc-gateway work and how to get OpenAPI from proto?
- How does `pick_first` differ from `round_robin` and when to use which?

### 5.2. Where the logic is broken

> "**Balancing.** Headless + `round_robin`/`pick_first`; `dns:///`; `grpc.NewClient`;
> `wait-for-ready`." — `03/PROJECT.md:454`
>
> "**Kubernetes details.** `EndpointSlice`, `NetworkPolicy`, QoS, PDB." —
> `03/PROJECT.md:464`

Problem: §3.9 does not add depth but repeats §3.3 and §3.6. For a "deep dive" this does not work:
a reader who understood §3.3 gets nothing new; a reader who did not understand gets no
mechanics. Either remove §3.9, or fill it with what is not in §3.3–3.6: DNS TTL,
resolver/balancer config, outlier detection, `MaxConcurrentStreams`, keepalive, flow control,
`EndpointSlice` vs `Endpoints`, NetworkPolicy examples.

> "**Retry** only for idempotent methods and `Unavailable`; `DeadlineExceeded` — only if the
> budget allows." — `03/PROJECT.md:232`
>
> "`retryIdempotent`… `err := call(ctx); if err == nil … if errors.Is(err,
> context.DeadlineExceeded) || errors.Is(err, context.Canceled) { return err }; last = err`" —
> `03/PROJECT.md:266–273`

Problem: the code retries **any** error except context deadline/cancel, including
`InvalidArgument`, `PermissionDenied`, `NotFound`. This contradicts the text and is dangerous: a retry of a
non-idempotent/incorrect operation. It must classify via `status.Code(err)`:
`Unavailable`, `ResourceExhausted` (with a caveat), `Aborted` — retryable; `InvalidArgument`,
`PermissionDenied`, `NotFound`, `FailedPrecondition` — not. Plus jitter, which is not in the code
(only `time.After((i+1)*100ms)`). Separately: a gRPC deadline arrives as
`status.Error(codes.DeadlineExceeded, ...)`, not as `context.DeadlineExceeded`; the check
`errors.Is(err, context.DeadlineExceeded)` may not fire.

> "A pod that starts locally and a pod that survives eviction, HPA, and rolling update
> are different things." — `03/PROJECT.md:336`

Problem: "a pod that starts locally" is an imprecise wording. A pod always starts
in a cluster; probably it means "a container started via `docker run`". It needs to be
rephrased, otherwise the reader confuses the levels.

> "`traceparent` links services" — `03/PROJECT.md:146`, `03/PROJECT.md:308`

Problem: `traceparent` is not defined: no W3C format, no header example, no explanation of
who sets it and how it gets into metadata. For a chapter on observability this is a key term.

> "REST gateway via grpc-gateway" — `03/PROJECT.md:28`; "Integration tests with bufconn" —
> `03/PROJECT.md:500`

Problem: `grpc-gateway` and `bufconn` appear in the plan but not in the theory. The reader does not know
what they are, why they are needed, and how to set them up; M3/M1 turn into independent research.

### 5.3. Self-sufficiency — closed

All terms below are defined on first use in §3.1–3.9 and added to `GLOSSARY.md`
(sections "gRPC, protobuf and Kubernetes" and "Distributed systems"): `buf`, `wire format`,
`zigzag`, `grpc-gateway`, `traceparent`, `OTel`, `Collector`, `Tempo/Jaeger`, `QoS`, `PDB`,
`HPA`, `metrics-server`, `EndpointSlice`, `NetworkPolicy`, `bulkhead`, `load shedding`,
`bufconn`, `grpcurl`.

### 5.4. Specification for revision — closed

**P0**
- [x] K8s worked example: Deployment, headless Service, Ingress, HPA, PDB, NetworkPolicy,
  securityContext, probes, resources — with numbers and comments (§3.6).
- [x] `kind` steps: create cluster, ingress-nginx, metrics-server, `kind load docker-image`,
  `kubectl apply`, verification (§3.7).
- [x] gRPC server/client and error mapping; all four streaming modes; deadline/metadata
  propagation (§3.2, §3.9).
- [x] `retryIdempotent` fixed: classification by `status.Code(err)`, jitter, test
  "does not retry `InvalidArgument`" (§3.4).
- [x] grpc-gateway: `google.api.http` annotations, generation, error mapping, CORS, OpenAPI (§3.8).
- [x] OTel setup and the definition of `traceparent` (§3.5).

**P1**
- [x] Protobuf: enum zero value, well-known types, JSON mapping, `oneof`/`map`, reserved ranges,
  `buf` config (§3.1).
- [x] Helm chart skeleton, `values.schema.json`, hooks; CRD — with a caveat that they are not needed in Mesh
  (§3.7).
- [x] Caveat about a shared DB and the "schema per service" alternative (§3.8).
- [x] §3.9 rewritten as a deep dive: DNS TTL, resolver/balancer, keepalive, flow control,
  `MaxConcurrentStreams`, `EndpointSlice` vs `Endpoints`, outlier detection (§3.9).
- [x] "What's next" with a link to chapter 04; prerequisites fixed to project 01 (§8, metadata).
- [x] "A pod that starts locally" replaced with "a container via `docker run`" (§3.6).

### 5.5. Result

§3 — 3,713 words (contract 2,500–4,000), 9 subsections, 23 code blocks. All P0/P1 items are closed,
the terms in §5.3 are defined. `theory.html` and `plan.html` were rebuilt by the generator; `build_theory.py
--check` without `STALE`, `check_links.py` — OK, `check_go_examples.py` — 13/13.

Residual risk: the manifests, Helm chart, and `kind` steps were not run on a live cluster, and the new
Go snippets are illustrations with external dependencies and were not compiled as `verified` examples.
Verify during the first walkthrough of M4–M6.

---

## 6. Chapter 04 — Ledger

**Metric:** 5,991 tokens in §3 (4,608 words of prose without code), §3.1–3.10, 56 hours of practice.
Status 10.12.2026: the chapter was rewritten, P0/P1 are closed; below is the original analysis and evidence.

### 6.1. What is not covered (original analysis, closed)

| Plan requirement | Where | What is missing in the theory |
|---|---|---|
| M0: schema, money, invariant checker | `04/PROJECT.md:582–589` | No chart of accounts, DB invariant, entry currency |
| M1: accounts, top-up, no negative balance, 1000 operations | `04/PROJECT.md:591–598` | No DDL for the external account, trial balance, opening entries |
| M2: transfers, idempotency, replay, 409 | `04/PROJECT.md:600–608` | No state machine, replay code, TTL model |
| M3: Serializable, lock order, advisory, write skew | `04/PROJECT.md:610–621` | No ledger write skew example, retry code |
| M4: fraud, hold, outbox | `04/PROJECT.md:623–630` | No rule engine, outbox schema |
| M5: reconciliation, ClickHouse, audit | `04/PROJECT.md:632–641` | No settlement file format, matching algorithm, hash chain |
| M6: rapid, fuzz, chaos | `04/PROJECT.md:643–651` | No examples |

Specific questions:

- How is a chart of accounts structured: types, normal balance, trial balance?
- How to enforce `sum(entries)=0` at the DB level, not just in a test?
- How to store an FX rate and perform conversion?
- What does a transfer state machine look like and who performs the transitions?
- How does compensation work and how does it differ from a rollback?
- How to reconcile the ledger with a provider: keys, duplicates, partial, timing?
- How does anti-fraud work: rules, score, hold, fallback?
- How to audit: hash chain, retention, PII?
- How to test concurrency and chaos?

### 6.2. Where the logic is broken

> **Status 10.12.2026: closed.** The `reversed`/`failed` states and refund/chargeback/partial
> capture/hold operations are described as separate ledger transactions (`kind`, `ref_tx_id`) with a reference to the original
> (§3.6). Idempotency is moved to `idempotency_keys` (TTL, `status`, `response_code`), replay
> returns `201`, `in_progress` — `409` + `Retry-After`; `transfers` is a permanent journal (§3.5).
> `ledger_transactions.transfer_id` is no longer `unique`, `kind` was added (§3.2). In `entries`, there is now
> `currency`, and the FX rate is recorded in the entry (§3.1). Invariants are enforced by deferred constraint
> triggers and a ban on `UPDATE/DELETE entries` (§3.2); chart of accounts, trial balance, and suspense —
> in the same place. The original wording below is kept as audit history.
> "`status text not null check (status in ('pending','posted','settled','failed'))`" —
> `04/PROJECT.md:200`
>
> "Chargeback, refund, partial capture, hold — separate states and entries, not an `UPDATE`
> of the original." — `04/PROJECT.md:546`

Problem: §3.10 requires states that do not exist in the schema. It is impossible to represent refund/chargeback/
partial capture/hold; any such case will require a status `UPDATE` or a separate table, which
contradicts §3.10. Either extend the enum/add an operations table, or explicitly limit the
MVP and move refund/chargeback to "what's next".

> "same `request_hash` → return the saved `response` (200)" — `04/PROJECT.md:345`
>
> "repeat after success → saved `201`" — `PG/04-idempotency-outbox.md:252`

Problem: the chapter says `200`, the PG section says `201`. In any case, replay must return
the same code as the original; otherwise the client/tests see different behavior on repeat. Need to
store `response_code` and return it unchanged.

> "TTL for keys is mandatory: otherwise the table grows." — `04/PROJECT.md:350–351`

Problem: `transfers` is itself the idempotency table (`unique (client_id,
idempotency_key)`), but it is also the financial journal. Rows cannot be deleted by TTL: audit and
reconciliation would be lost. A separate `idempotency_keys` with TTL is needed, while `transfers` is stored forever.

> "`transfer_id uuid not null unique references transfers(id)`" — `04/PROJECT.md:209`

Problem: one ledger transaction per transfer. But a transfer can generate several
ledger transactions: fee, FX, reversal, partial capture. `unique` forbids this. Either
remove `unique` and add `kind`, or explicitly say that the MVP is one-to-one and
the rest are separate transfers.

> "`entries (tx_id, account_id, amount_minor, created_at)`" — `04/PROJECT.md:214–220`

Problem: the entry has no currency/exponent. If accounts are in different currencies, `sum=0` in one currency
cannot be verified; an FX transfer is impossible. Need to add `currency`/`exponent` to the entry or
explicitly limit the ledger to one currency per transaction.

> "For completeness, account types (asset/liability/equity/revenue/expense), normal balance,
> trial balance, and suspense account are needed…" — `04/PROJECT.md:236–238`

Problem: this is stated as mandatory, but in the schema `accounts.kind` is only `user`/`external`.
There is no chart of accounts, trial balance, or suspense. The reader cannot complete M0/M1 "for real".
Either add the schema or lower the status to "overview" and remove it from the DoD.

> "For each transaction `sum(amount_minor) = 0`… `accounts.balance_minor =
> sum(entries.amount_minor)`" — `04/PROJECT.md:228–231`

Problem: the invariant is stated but not enforced by any constraint, trigger, or deferred check.
In code, entries can be inserted and the balance update forgotten; a test catches only what is covered.
A DB mechanism is needed (a deferred constraint trigger or a check in the same transaction) + a ban on
`UPDATE/DELETE entries` (trigger/privileges).

### 6.3. Self-sufficiency

**Status 10.12.2026: closed.** FX, suspense, chart of accounts, normal balance, trial balance,
chargeback, refund, partial capture, hold, AML/KYC, sanctions screening, PCI DSS/PSD2, hash chain,
tamper-evident, settlement file, fail-open/fail-closed, SSI, advisory lock, and `SKIP LOCKED` are defined
on first use and added to `GLOSSARY.md` (section "Fintech and money") and `BOOK_CONTEXT.md` §3.

Original list of terms without a definition (closed 10.12.2026): `FX`, `suspense`, `chart of accounts`, `normal balance`, `trial balance`,
`chargeback`, `refund`, `partial capture`, `hold`, `AML/KYC`, `sanctions screening`,
`PCI DSS/PSD2`, `hash chain`, `tamper-evident`, `settlement file`, `fail-open/fail-closed`,
`SSI`, `advisory lock`, `SKIP LOCKED`.

### 6.4. Specification for revision

**P0**
- [x] State machine and schema are aligned: `pending → posted → settled`, terminals `failed`/`reversed`;
  refund/chargeback/partial capture/hold — ledger transactions with `kind` and `ref_tx_id` (§3.6).
- [x] `transfers` (permanent journal) and `idempotency_keys` (TTL/status/`response_code`) are separated;
  replay returns `201`, `in_progress` → `409` + `Retry-After` (§3.5).
- [x] DB invariant: deferred constraint triggers `trg_check_tx_balanced`, `trg_check_account_balance`,
  `trg_forbid_entry_update`; test for an artificially broken balance (§3.2).
- [x] `currency` added to `entries`; FX section with rate, half-even rounding, and recording the rate
  in the entry; MVP — one currency per ledger transaction, FX — a pair of transactions (§3.1, §3.10).
- [x] Chart of accounts: `account_type`, normal balance, external/suspense, trial balance query;
  linked to `kind` (§3.2).

**P1**
- [x] Reconciliation: settlement file, matching keys, duplicates, partial, tolerance, report, suspense,
  manual queue (§3.6).
- [x] Fraud: rule engine, velocity, score, thresholds, hold, fallback, case management (§3.7).
- [x] Audit: hash chain, retention, PII, ClickHouse schema, dedup `ReplacingMergeTree` (§3.8).
- [x] Property-based/chaos examples and a discrepancy runbook (§3.9).
- [x] §8 "What's next": links 03→04 and 04→05, the "Fundamentals" path and the M4 simplification; explicitly stated that 03
  is not required.

---

## 7. Chapter 05 — Beacon

**Metric:** 1,798 words in §3 (702 below the contract), §3.1–3.10, 50 hours of practice.

### 7.1. What is not covered

| Plan requirement | Where | What is missing in the theory |
|---|---|---|
| M0: baseline, k6, Prometheus/Grafana | `05/PROJECT.md:458–465` | No install, scenario, environment, `baseline.md` |
| M1: RED, histogram, dashboard, SLO, burn-rate, promtool | `05/PROJECT.md:467–475` | No SLI spec, burn rate derivation, alert code |
| M2: pprof CPU/heap/allocs/goroutine, hotspots | `05/PROJECT.md:477–484` | No flame graph, `runtime/trace`, scheduler/GC trace |
| M3: allocations, escape, JSON/DB, index, benchstat, k6 | `05/PROJECT.md:486–495` | No end-to-end case, `benchstat` example |
| M4: OTel, Jaeger/Tempo, slog, exemplars | `05/PROJECT.md:497–504` | No setup, sampling, log schema |
| M5: 1k RPS, soak, GOGC/GOMEMLIMIT, goleak | `05/PROJECT.md:506–514` | No VU math, GC tuning procedure |
| M6: perf-report | `05/PROJECT.md:516–523` | No report template |

Specific questions:

- How to read a flame graph and a `pprof` profile?
- How to configure `GOGC`/`GOMEMLIMIT` and how do they interact?
- How to find a goroutine leak and prove it with `goleak`?
- How to build an SLO, error budget, and burn-rate alert?
- How to choose histogram buckets and not average p95?
- How to write a k6 scenario and calculate VUs?
- What is coordinated omission and how to avoid it?
- How to set up OTel sampling and link a log to a trace?
- How to perform optimization and record "before/after"?

### 7.2. Where the logic is broken

> "`http_req_duration: ["p(99)<200"]`" — `05/PROJECT.md:307`
>
> "SLO 99.9% / p99 < 300 ms" — `05/PROJECT.md:346`, `05/PROJECT.md:472`

Problem: two different p99 thresholds without explanation. These are either different endpoints (then it must be stated),
or different goals (then which of them is the SLO?). The reader does not know which threshold to set in k6 and
which SLO to protect.

> "Burn rate: 14.4× for 1 hour and 6× for 6 hours — page; 1× for 3 days — ticket." —
> `05/PROJECT.md:343`
>
> "Numbers follow from the budget, not magic." — `05/PROJECT.md:423`

Problem: the numbers are not derived. There is no formula `burn_rate = error_rate / (1 - SLO)`, no 30-day
window, no budget share (2%/5%/10%), and no multiwindow condition. The reader cannot reproduce
the alert. A worked example with numbers is needed: SLO 99.9%, budget 43.2 min/30 days, 14.4× = 2% in 1 h,
6× = 5% in 6 h, 1× = 10% in 3 days.

> "Coordinated omission underestimates the tail." — `05/PROJECT.md:283`

Problem: the term is not defined. Need to explain: a closed model waits for a response, so under
degradation it does not send additional requests; the tail is underestimated. Show with an example using `constant-vus` vs
`constant-arrival-rate`.

> "`GOGC` sets the target heap growth, `GOMEMLIMIT` is a soft limit." —
> `05/PROJECT.md:221–225`

Problem: no formula/interaction. How does `GOMEMLIMIT` override the GC goal? What happens if
`GOMEMLIMIT` is below the live heap? How to choose a value for a container with 512 MiB? Without this, M5
"compare GOGC=100 and GOMEMLIMIT" turns into guesswork.

> "p99 improved by at least 20% **or** allocs/op reduced by at least 30%" —
> `05/PROJECT.md:495`

Problem: "or" allows closing the milestone without improving latency. For a performance chapter, the main
result is p99; allocs are a means. Make p99 mandatory and allocs additional.

> "`-cpu=1,2,4` — sensitivity to `GOMAXPROCS`" (`05/PROJECT.md:100`) and the question
> "Why is `-cpu` not a stability check?" (`05/PROJECT.md:110`)

Problem: the text does not explain that `-cpu` changes `GOMAXPROCS`, so this is not a stability
check but a scaling check. The question comes before the explanation.

### 7.3. Self-sufficiency

Without a definition: `benchstat`, `goleak`, `k6`, `coordinated omission`, `RED/USE`, `burn rate`,
`exemplar`, `native histogram`, `histogram_quantile`, `head/tail sampling`, `soak`,
`GOMEMLIMIT`, `GOGC`, `OTel`, `traceparent`.

### 7.4. Specification for revision

**P0**
- [ ] Add SLO math: SLI spec, window, error budget, burn rate formula, multiwindow
  alert, `promtool test rules`; separate availability SLO and latency SLO; reconcile 200/300 ms.
- [ ] Add k6 analysis: executor, arrival rate, VU math, warmup, thresholds, `maxVUs`,
  install; open vs closed example.
- [ ] Add a GC section: `GOGC` formula, interaction with `GOMEMLIMIT`, `runtime/metrics`,
  tuning procedure, container limit.
- [ ] Add OTel setup/sampling/log correlation and define `traceparent`.
- [ ] Add `benchstat`/`runtime/trace` worked examples.

**P1**
- [ ] Define coordinated omission and show it with an example.
- [ ] Add production profiling: safety, overhead, continuous profiling.
- [ ] Add an end-to-end optimization case with numbers.
- [ ] Add "What's next" and a link to chapter 06.

---

## 8. Chapter 06 — Operator

**Metric:** 2,064 words in §3 (436 below the contract), §3.1–3.10, 54 hours of practice.

### 8.1. What is not covered

| Plan requirement | Where | What is missing in the theory |
|---|---|---|
| M0: kind, kubebuilder, LocalStack, Makefile, CI | `06/PROJECT.md:530–537` | No kind/LocalStack/scaffold steps |
| M1: CRD type, validation, status, printer, manifests | `06/PROJECT.md:539–547` | No kubebuilder markers, CEL, conversion |
| M2: Deployment/Service/ConfigMap, ownerRefs, SSA, S3, finalizer, status | `06/PROJECT.md:549–560` | No code for creating child resources, SSA, finalizer |
| M3: webhooks, RBAC, security context | `06/PROJECT.md:562–569` | No webhook code/TLS, RBAC YAML |
| M4: Helm, Terraform, remote state, plan | `06/PROJECT.md:571–578` | No chart, Terraform backend for LocalStack |
| M5: Argo CD, Application, Actions, waves, drift | `06/PROJECT.md:580–587` | No Argo config, image update |
| M6: envtest, e2e, runbook | `06/PROJECT.md:589–597` | No envtest setup |

Specific questions:

- How to write a reconciler that does not miss drift?
- How do cache/client work and why "created, but I don't see it"?
- How to do SSA and not overwrite other people's fields?
- How do finalizer and ownerReference work?
- How to configure webhook TLS and RBAC?
- How to build a Helm chart with CRDs and values schema?
- How to configure Terraform state in LocalStack?
- How do Argo CD Application/ApplicationSet/sync waves work?
- How to test envtest and e2e?

### 8.2. Where the logic is broken

> "`if obj.Generation == obj.ObservedGeneration { return nil // spec and status agree:
> nothing to do }`" — `06/PROJECT.md:105–107`
>
> "Reconcile reads the object, gets the Deployment, compares `spec.replicas`, updates only
> managed fields, writes status `Ready=True`. A repeated run in the same state does
> nothing." — `06/PROJECT.md:76–78`

Problem: the code checks only generation but **does not check child resources**. If a
Deployment is deleted, manually changed, or falls behind, `generation` does not change, and reconcile returns
`nil` — drift is not corrected. This contradicts the level-triggered model and the DoD "idempotently
brings the cluster to the desired state". Also, the code sets `ObservedGeneration` **before** applying
child resources, i.e., it marks the work as done without doing it.

Correct: always reconcile child objects (create-or-update/SSA), and update `ObservedGeneration`
only after a successful apply; `Generation == ObservedGeneration` can be
used as a fast path only if there is confidence that child resources do not drift
(e.g., there is watch/periodic resync). In a teaching example, it is better not to use this early
return at all.

> "Argo CD ──► kind/EKS" — `06/PROJECT.md:448`
>
> "Terraform ──► S3/IAM (LocalStack locally); EKS — outside this project" —
> `06/PROJECT.md:455`

Problem: the diagram promises EKS, the text says EKS is outside the project. The reader does not understand what
to deploy. Keep only kind (or explicitly add EKS as an optional track).

> "A webhook without `sideEffects: None` — admission is blocked." — `06/PROJECT.md:335`

Problem: imprecise wording. `sideEffects` is a mandatory field of the webhook configuration; without
it the config is invalid/will not be accepted, rather than "admission is blocked". State it precisely:
"without `sideEffects` the webhook config will not pass validation; specify `None` if the webhook has no
side effects".

> "What to choose: Helm or Kustomize?" — `06/PROJECT.md:478–479`

Problem: Kustomize is not introduced in the chapter. The reader cannot answer. Either add
a comparison or remove the question.

> "Remote state: S3 + `use_lockfile = true`…" — `06/PROJECT.md:575`

Problem: LocalStack needs `endpoint`, `skip_credentials_validation`,
`skip_metadata_api_check`, `force_path_style`, etc.; without them M4 will not work. A working
backend configuration example and a list of differences between LocalStack and AWS are needed.

### 8.3. Self-sufficiency

Without a definition: `controller-runtime`, `manager`, `cache`, `informer`, `workqueue`,
`leader election`, `predicates`, `SSA`, `webhook`, `admission`, `RBAC`, `CEL`, `envtest`,
`LocalStack`, `kind`, `sync waves`, `ApplicationSet`, `prune`, `selfHeal`, `Kustomize`,
`use_lockfile`, `CRD` (expansion only in YAML).

### 8.4. Specification for revision

**P0**
- [ ] Rewrite the reconcile example: always reconcile child resources; update `ObservedGeneration`
  after a successful apply; add a "Deployment deleted/manually changed" case and a test.
- [ ] Remove EKS from the diagram or make it optional; align the DoD with kind.
- [ ] Add a Terraform backend for LocalStack with endpoint/skip flags and a list of differences.
- [ ] Add envtest setup and fake client limitations.
- [ ] Add CRD schema/CEL/conversion/printer columns.

**P1**
- [ ] Add webhook TLS/rotation, `failurePolicy`, `sideEffects`, `admissionReviewVersions`,
  RBAC YAML.
- [ ] Add Helm chart skeleton, `values.schema.json`, hooks, CRD.
- [ ] Add Argo CD Application/ApplicationSet, sync waves, drift/prune/selfHeal.
- [ ] Fix the `sideEffects` wording; remove or explain Kustomize.
- [ ] Add "What's next" and a link to chapter 07.

---

## 9. Chapter 07 — Gate

**Metric:** 1,839 words in §3 (661 below the contract), §3.1–3.10, 57 hours of practice.

### 9.1. What is not covered

| Plan requirement | Where | What is missing in the theory |
|---|---|---|
| M0: config, routing, ReverseProxy, timeouts, body limit, WebSocket, logs | `07/PROJECT.md:456–464` | No config schema, WebSocket code |
| M1: CA, server/client certs, termination, SNI, HTTP/2, mTLS, chain, revocation | `07/PROJECT.md:466–476` | No CA/certificate creation commands, revocation code |
| M2: token bucket, Redis Lua, breaker, retry budget, 429 | `07/PROJECT.md:478–486` | No Redis Lua, breaker code |
| M3: SIGHUP, atomic config/certs, systemd, ulimit | `07/PROJECT.md:488–495` | No atomic code, signal code |
| M4: metrics, traces, pprof, dashboard | `07/PROJECT.md:497–504` | No OTel setup |
| M5: headers, HSTS, smuggling, 5k RPS, 10k idle, eBPF | `07/PROJECT.md:506–515` | No security config, no load |
| M6: PKI/incident runbook | `07/PROJECT.md:517–524` | No runbook template |

Specific questions:

- How to create root/intermediate/leaf and which X.509 fields are mandatory?
- How to configure mTLS and check the chain/expiry?
- How to check revocation in Go?
- How does `httputil.ReverseProxy` work and what does `Rewrite` do?
- How to do hot reload without dropping connections?
- How to rate limit in a cluster via Redis Lua?
- How to diagnose `too many open files`?
- How does eBPF work and what permissions are needed?
- How to check a TLS handshake and load?

### 9.2. Where the logic is broken

> "**Prerequisites:** project 01 (HTTP), basic Linux, Docker." — `07/PROJECT.md:5`
>
> "**Prerequisites:** chapters 01, 03." — `OUTLINE.md:190`

Problem: four different sets: the chapter — 01; `OUTLINE` — 01,03; `CM` — 06; `BOOK_CONTEXT` —
03,05. At the same time, chapter 07 does not use Kubernetes/Terraform/Argo from 03/06. The reader does not know
whether they need 03. Choose one option (most likely 01 + Linux/Docker; 03 — helpful,
not must).

> "`type certStore struct { byName map[string]*tls.Certificate }`… `GetCertificate` returns
> `store.Get(hello.ServerName)`" — `07/PROJECT.md:153–170`
>
> "`GetCertificate` may be called on every handshake — keep certificates in memory,
> update atomically." — `07/PROJECT.md:180`

Problem: the example does not show an atomic update. `certStore` is a plain map; if it is
mutated, there will be a data race; if it is not mutated, hot reload is impossible. An `atomic.Pointer[certStore]`
(or `atomic.Value`) and a watcher that builds a new map and swaps the pointer are needed. Otherwise M3
"SIGHUP: reread certificates atomically" has nothing to build on.

> "`Rewrite: func(r *httputil.ProxyRequest) { r.SetURL(target); r.SetXForwarded();
> r.Out.Host = target.Host }`" — `07/PROJECT.md:208–213`

Problem: `target` is not declared. The example cannot be reproduced; the reader does not know where the
URL comes from (config, routing by host/path). Need to declare `target *url.URL` and show how it
is selected.

> "**Fixed window** — `INCR` + `EXPIRE`; EXPIRE only when creating the key." —
> `07/PROJECT.md:256`

Problem: there is a window between `INCR` and `EXPIRE`: if the process crashes/the command does not execute, the key
remains without a TTL. A Lua script or `SET ... EX`/pipeline with a check is needed; otherwise the failure mode
"INCR without EXPIRE — a permanent counter" describes exactly what can happen with the recommended
pattern.

> "`FlushInterval: 100 * time.Millisecond`" — `07/PROJECT.md:220`

Problem: for SSE/streaming the text says `-1` (flush after every write), while the example sets
100 ms. For SSE this adds latency; for normal responses it is fine. Need to explain the choice
and show a separate example for SSE.

> "JWT | simpler | revocation, secrets | external API" — `07/PROJECT.md:387`

Problem: JWT is not explained in the chapter but appears in the trade-off table. The reader does not know what
JWT is and why it has revocation problems. Either define it or remove the row.

### 9.3. Self-sufficiency

Without a definition: `SNI`, `ALPN`, `PKI`, `CSR`, `CRL/OCSP`, `SPIFFE/SPIRE`, `CT`, `ECH`,
`HSM/KMS`, `TLS alert`, `XFF`, `request smuggling`, `h2c`, `SO_REUSEPORT`,
`systemd socket activation`, `BTF`, `CO-RE`, `kprobe`, `tracepoint`, `XDP`, `CAP_BPF`,
`step-ca`, `JWT`.

### 9.4. Specification for revision

**P0**
- [ ] Bring prerequisites to one variant in `OUTLINE`/`PROJECT.md`/`CM`/`BOOK_CONTEXT`;
  mark 03/06 as helpful.
- [ ] Add hot reload: `atomic.Pointer[certStore]`, `SIGHUP`, `signal.Notify`, validation
  of the new config/certificate before swap, test "reload without dropping in-flight".
- [ ] Add a PKI worked example: root/intermediate/leaf, SAN, EKU, CSR, rotation,
  CRL/OCSP; test with an expired/revoked certificate.
- [ ] Fix fixed-window: Lua/`SET EX`, atomicity, race test.
- [ ] Declare `target`/show upstream selection in ReverseProxy.

**P1**
- [ ] Add WebSocket/SSE/gRPC proxy and timeouts.
- [ ] Add a Redis rate limiter: keys, Lua, `429`, `Retry-After`, `X-RateLimit-*`.
- [ ] Add a Linux runbook: `ss`, `tcpdump`, `strace`, `lsof`, `ulimit`, `sysctl` with
  expected output.
- [ ] Add eBPF scope/kernel/BTF/CO-RE and boundaries.
- [ ] Add "What's next" and a link to chapter 08.

---

## 10. Chapter 08 — Sage

**Metric:** 2,322 words in §3 (178 below the contract), §3.1–3.12, 60 hours of practice.

### 10.1. What is not covered

| Plan requirement | Where | What is missing in the theory |
|---|---|---|
| M0: API, PG+pgvector, Kafka, schema, config, health, Docker | `08/PROJECT.md:556–562` | No compose/Docker, Kafka ingest schema |
| M1: ingestion, parsing, recursive chunking, content_hash, versions | `08/PROJECT.md:564–571` | No parsers, recursive chunker, deletion |
| M2: Embedder, batch, retry, cache, HNSW, backfill, model version | `08/PROJECT.md:573–580` | No code, batch/retry, backfill |
| M3: vector, filters, FTS, RRF, rerank, seed golden set, recall@5 | `08/PROJECT.md:582–589` | No FTS query, RRF integration, rerank code |
| M4: prompt, citations, refusal, SSE, injection, limit | `08/PROJECT.md:591–598` | No prompt code, streaming, injection protection |
| M5: golden 50+, recall/MRR, faithfulness, OTel, cost, CI eval, Python | `08/PROJECT.md:600–608` | No eval code, cost formula |
| M6: Helm, kind, load, SLO, runbook, demo | `08/PROJECT.md:610–618` | No Helm/load |

Specific questions:

- How to parse Markdown/HTML/PDF and where to store metadata/ACL?
- How to chunk recursive/parent-child and how to measure chunking quality?
- How to choose an embedding model, dimensionality, normalization?
- How to configure HNSW/IVFFlat and per-tenant filters?
- How to do hybrid search: BM25 or `ts_rank_cd`?
- How do RRF and rerank work, and what do they cost in latency?
- How to protect against prompt injection from documents?
- How to build a golden set and compute recall/precision/MRR/nDCG?
- How to calculate the cost of a request?
- Where is the Go/Python boundary?

### 10.2. Where the logic is broken

> "Hybrid = vector top-N + BM25 top-N + RRF" — `08/PROJECT.md:282`
>
> "`ts_rank_cd` is called BM25." — `08/PROJECT.md:333`
>
> "Full-text search (`tsvector` + `ts_rank_cd`)." — `08/PROJECT.md:585`

Problem: this is a direct contradiction. §3.6 promises BM25, §3.12 correctly says that
`ts_rank_cd` is not BM25, while M3 instructs using `ts_rank_cd`. The reader will build a "hybrid"
that is not BM25 but will call it BM25. Need to choose:
- either honestly call the lexical search `ts_rank_cd` and explain how it differs from BM25
  (cover density vs IDF/document length), without the word BM25;
- or implement real BM25 (ParadeDB/pg_search, app-side BM25) and add it to M3;
- or state explicitly: "in the course BM25 is conceptual, while practice is `ts_rank_cd`; this is a simplification".

> "normalization + `vector_ip_ops` + `<#>`" — `08/PROJECT.md:183`

Problem: `<#>` in pgvector is the **negative** inner product. If you normalize the vectors and
sort by `<#>` ascending, the order will be correct, but the score must be inverted:
`- (embedding <#> $1)` gives cosine similarity; `1 + <#>` is a distance, not a similarity.
The text does not mention this; the reader will get negative scores and compare them with cosine scores
from another query.

> "`chunkRunes(text, size, overlap)`" — `08/PROJECT.md:144–161`
>
> "Recursive — by headings/paragraphs/sentences; respects structure." —
> `08/PROJECT.md:129`

Problem: the worked example is fixed-size by runes, i.e., the baseline that §3.3 criticizes.
It does not show recursive/parent-child, which M1 requires. Either rename the example
to "baseline" and add recursive, or replace it.

> "`where active and tenant_id = $2`" — `08/PROJECT.md:253`

Problem: the filter checks only `chunks.active`, but not `documents.active`. If a document
is deactivated, its chunks remain active and appear in the results. A join/denormalized
`document_active` or a trigger that deactivates chunks along with the document is needed. This is also a
tenant-leak risk.

> "First recall@k is measured on a golden set, then generation." — `08/PROJECT.md:77`

Problem: according to the plan, the golden set appears only in M3 (seed ~20) and M5 (50+), after ingestion
and the index. The phrase reads as "before the whole pipeline". Rephrase: "first
retrieval is measured on a golden set, then generation is optimized; the golden set is created
in parallel with M3".

> "A span for each stage; attributes `top_k`, `model`, `prompt_tokens`, `completion_tokens`,
> `cost_usd`, `cache_hit`." — `08/PROJECT.md:418–419`

Problem: `cost_usd` has no formula/price source. `BOOK_CONTEXT.md` §2.1 says the
model is not pinned, and the request cost is in the report. Need to define a contract: `cost = prompt_tokens *
price_in + completion_tokens * price_out`, where prices come from env/table, with a date.

> "`score = Σ IDF(qi) * (tf*(k1+1)) / (tf + k1*(1-b+b*|d|/avgdl))`" —
> `08/PROJECT.md:527`

Problem: the symbols `IDF`, `tf`, `|d|`, `avgdl`, `k1`, `b` are not defined. For a reader who
does not know BM25, the formula is useless; for an interview, one must be able to explain each term.

### 10.3. Self-sufficiency

Without a definition: `RAG` (no expansion), `ANN`, `BM25`, `RRF`, `cross-encoder`, `MRR`,
`nDCG`, `MAP`, `LLM-as-judge`, `SSE`, `pgvector`, HNSW parameters (`m`, `ef_construction`,
`ef_search`), `tenant_id`, `ACL`, `ONNX`, `Ollama`, `sidecar`, `token_count`, `OCR`,
`Confluence/Notion`, `content_hash`, `golden set`.

### 10.4. Specification for revision

**P0**
- [ ] Decide BM25: either real BM25, or honestly call it `ts_rank_cd` and explain the difference;
  bring §3.6, §3.12, and M3 to one variant.
- [ ] Add a recursive/parent-child chunker; mark `chunkRunes` as baseline.
- [ ] Fix tenant/ACL: join `documents.active`, tenant filter before ANN, partial index/
  partition; test for leakage of a deactivated document.
- [ ] Add an eval harness: golden set schema, recall/precision/MRR/nDCG, LLM-judge
  calibration, CI threshold, cost formula.
- [ ] Add prompt injection protection: delimiters, instruction hierarchy, output
  validation, tool restrictions, test with an injection document.

**P1**
- [ ] Add ingestion: Markdown/HTML/PDF, OCR, metadata, ACL, deletion/reindex.
- [ ] Add pgvector tuning: `m`, `ef_construction`, `ef_search`, `maintenance_work_mem`,
  build time, halfvec/quantization.
- [ ] Add hybrid/rerank code and measure latency/cost.
- [ ] Add OTel spans per stage, token accounting, cost per request.
- [ ] Add "What's next" and a link to section IX/portfolio.

---

## 11. Section IX — PostgreSQL

**Metric:** six blocks + PRACTICE + CHEATSHEET; ~29k words; 24–36 h. This is the strongest
section of the book in depth and sources. The problems are not in the mechanics but in consistency with the chapters
and versions.

### 11.1. What is not covered

- **Link to chapter 04.** The section promises a mini-ledger for 04 but uses a different schema
  (`ledger_entries` vs `entries`, `amount` vs `amount_minor`, `balance numeric` vs
  `balance_minor bigint`, `completed` vs `posted/settled`). See §1.9.
- **Opening balances.** `PG/PRACTICE.md:66–68` acknowledges `opening_balance`, but the schema does not
  contain opening entries/an external account; `balance = sum(entries)` does not hold.
- **RLS/multi-tenancy.** For chapter 08 (tenant isolation), there is no section on Row Level Security,
  policies, `current_setting`, tests; this is an important gap.
- **`pgvector`.** The section explicitly excludes pgvector, but `OUTLINE.md:232` says it is useful
  for 08; an explicit boundary is needed: "pgvector — in chapter 08, here only GIN/JSONB".
- **Migrations.** Block 2 explains goose, but there is no complete migration file with `-- +goose Up/Down`,
  `NO TRANSACTION`, CI check; PRACTICE 2.5 asks to do this, the theory does not show it.
- **`sqlc`.** Block 6 explains config and annotations, but there is no example of generated code and
  no "manual pgx vs sqlc" comparison on a specific query.
- **`pg_dump`/restore, roles/grants, backup/PITR** — explicitly out of scope; this is fine, but it should be
  repeated in the README so the reader does not search for it.

### 11.2. Where the logic is broken

> "PostgreSQL 19.0… 15–19 are supported; the course and `compose.yaml` use **18+**…" —
> `PG/README.md:6–9`
>
> `image: postgres:18-alpine` — `PG/compose.yaml:3`
>
> "`postgres:17-alpine`" — `PG/06-go-ecosystem.md:409`

Problem: the README says 19, compose — 18, testcontainers — 17, chapter 01 — 16. For a course
that teaches "the version lives in `BOOK_CONTEXT.md`", these are four versions. Bring to 19
(or 18+ with one caveat) and update testcontainers/Atlas.

> "pgx v5.13.0, Go 1.25+" — `PG/03-transactions-concurrency.md:8`,
> `PG/06-go-ecosystem.md:8`
>
> Canon: pgx v5.11, Go 1.27 — `BOOK_CONTEXT.md:148–150`

Problem: a direct discrepancy with the canon; `OUTLINE.md:372` already lists this as an open
task. Replace and check the links.

> "For production, the minimum is `require`, the norm is `verify-full` with `sslrootcert`." —
> `PG/06-go-ecosystem.md:65`

Problem: `sslmode=require` encrypts but **does not verify** the server certificate; MITM is possible.
For production, the minimum is `verify-full` (or `verify-ca` + hostname check), while `require` —
only locally/in a trusted network. This contradicts chapter 07, which teaches chain verification.
Fix the wording.

> "`time.Sleep(time.Second)`" in the relay loop — `PG/04-idempotency-outbox.md:436`

Problem: the sleep is not interrupted by the context; on shutdown the relay waits up to a second. A minor thing, but in a
textbook on context/graceful shutdown this is a bad example. Need `select { case <-ctx.Done():
return ctx.Err(); case <-time.After(time.Second): }`.

> "`Publish` is called inside the transaction: the connection is busy…" —
> `PG/04-idempotency-outbox.md:443`

Problem: this contradicts the rule in chapter 03 "do not hold a transaction during an external call".
A caveat is needed: "this is a deliberate outbox simplification; in a high-load variant — claim,
publish outside the transaction, mark; see §7.2". Otherwise the reader learns mutually exclusive rules.

> "publish, then mark in the same transaction — a crash gives a duplicate" —
> `PG/04-idempotency-outbox.md:224`

Problem: "in the same transaction" is impossible between Kafka and PostgreSQL; it means "in the same
DB transaction after publishing". The wording is confusing. Need: "publish, then mark
`published_at` in a DB transaction; there is no atomicity between Kafka and PG".

> `if total := appInstances * pc.MaxConns; total > 80 { ... }` —
> `PG/05-performance-mvcc.md:455`

Problem: the magic number 80 has no relation to `max_connections`/`superuser_reserved_connections`.
In a teaching example, it is better to calculate the budget explicitly and pass the limit rather than hardcode it.

### 11.3. Self-sufficiency

The section is generally strong: terms are defined, sources are annotated, examples are verifiable. The main
gaps are product/version-related: `pgx` vs `database/sql`, `goose` vs `atlas`, `PgBouncer`
modes, `RLS`, `pgvector` (out of scope). For chapters 01/04, it must be stated explicitly which tool is
canonical and which is an alternative.

### 11.4. Specification for revision

**P0**
- [ ] Bring versions to canon: PostgreSQL 19, pgx v5.11, Go 1.27; update compose,
  testcontainers, Atlas dev-url, links.
- [ ] Align the schema with chapter 04 or add a mapping table; remove
  `ledger_entries`/`amount`/`balance` as "new entities" if it was promised not to introduce them.
- [ ] Fix seed/invariant: add opening entries or an external account; explain
  `opening_balance` and do not claim `balance = sum(entries)` without a caveat.
- [ ] Fix `sslmode`: `verify-full` is the minimum for production; `require` only locally.
- [ ] Fix the relay: context-aware sleep; caveat about publish inside transaction.
- [ ] Update the README: 44 tasks (not 30+), pgvector/RLS boundaries, links to chapters.

**P1**
- [ ] Add RLS/multi-tenancy for 08.
- [ ] Add a complete goose migration example with `NO TRANSACTION` and CI.
- [ ] Add `sqlc` generated code + comparison with manual pgx.
- [ ] Add `pg_dump`/restore/roles/grants to "what's next" or explicitly move them out.
- [ ] Remove duplication of `postgresql/init` and `reference/research/postgresql/init` (symlink/CI).

---

## 12. Transitions between chapters

Below are specific specs for the "bridge". Format: what already exists → what the next chapter adds → what
to carry over → what not to carry over. This can be inserted at the end of each chapter as §8 "What's next".

### 12.1. [Chapter 00 → Chapter 01]

- **Already exists:** diagnostics, a map of eight projects, a rhythm of 2–3 h/day.
- **01 adds:** the first artifact, Go specifics, HTTP/SQL/tests/Docker/CI.
- **Carry over:** the diagnostic result (especially SQL/Linux), installed tools,
  the "theory → code → test" rule.
- **Do not carry over:** nothing; 01 is the entry point.
- **What to add to the text:** a table "score → starting milestone" with separate columns
  Go/SQL/HTTP/Linux; exact M0 commands; a link to `BOOK_CONTEXT.md` §2.2.
- **Acceptance:** a reader with 0–2 on SQL starts with §3.4, not M2; a reader with 5–6 on Go
  still does M0–M1.

**Status 10.12.2026:** `open`. The edit belongs to the introductory chapter 00 (the path and the table
"score → starting milestone"); in chapter 01 only the "Stack" line was added to the metadata.

### 12.2. [Chapter 01 → Chapter 02]

- **Already exists:** repository skeleton, layers, `pgx`, migrations, tests, Docker, CI, idempotency,
  request ID, graceful shutdown.
- **02 adds:** a second process (relay/consumer), a second store (ClickHouse), a broker
  (Kafka), a cache (Redis), outbox, delivery guarantees.
- **Carry over:** the `cmd/`/`internal/` structure, `Makefile`, the compose approach, `pgxpool`,
  request ID, testcontainers, CI.
- **Do not carry over:** auth/RBAC, the TaskFlow schema; 02 has a different event schema.
- **What to add to the text:** a paragraph "Why it makes sense to move from a single service to a
  distributed system: TaskFlow already has idempotency, but it has one writer; Pulse
  adds a second writer and a broker, so an outbox is needed". A checklist "take from 01".
- **Acceptance:** the reader understands that 02 is not "another CRUD" but a continuation of the
  idempotency line; M1 of 02 starts from an already familiar skeleton.

**Status 10.12.2026:** `closed` on the side of chapter 01 — §8 "What's next" contains the paragraph "Why
this is logical" (one writer → outbox), the checklist "Take with you"/"Do not carry over", and pre-start
check commands. Chapter 02 does not yet have its own §8.

### 12.3. [Chapter 02 → Chapter 03]

- **Already exists:** Kafka, outbox, consumer, Redis, ClickHouse, pipeline observability.
- **03 adds:** synchronous contracts (protobuf/gRPC), multiple services, K8s/Helm,
  OTel, deadlines.
- **Carry over:** Docker/CI, idempotency, request ID, metrics, testing discipline.
- **Do not carry over:** Kafka/Redis/ClickHouse; they are not used in 03 (apart from
  background examples). This must be stated explicitly.
- **What to add to the text:** "Pulse showed asynchronous exchange; Mesh adds a synchronous
  contract and deployment. Kafka remains in the portfolio but is not needed in Mesh; if you skipped 02,
  01 + Docker/HTTP/SQL is enough for 03".
- **Acceptance:** prerequisites of 03 are reduced to 01 (+ helpful 02); the "Platform" path does not
  require 02.

**Status 10.12.2026:** `closed` on the side of chapter 02 — §8 "What's next" contains the list
"take/do not carry over", the warning "for 03, 01 + Docker/HTTP/SQL is enough", and pre-start
check commands. The prerequisites of chapter 03 in `OUTLINE.md` have not yet been reduced.

### 12.4. [Chapter 03 → Chapter 04]

- **Already exists:** gRPC, protobuf, K8s, Helm, OTel, deadlines, fault tolerance.
- **04 adds:** money, double-entry, isolation, money idempotency, reconciliation, audit.
- **Carry over:** contract discipline, OTel, Docker, tests; K8s/Helm are not needed.
- **Do not carry over:** gRPC code, K8s manifests; 04 is again a single service + PostgreSQL.
- **What to add to the text:** "Mesh gave contracts and deployment; Ledger changes the data type: now
  an error costs money. From 03 we take contract discipline and observability; infrastructure
  can wait until 06. If you followed the 'Fundamentals' path, M4 (outbox/Kafka) requires 02 — either
  read 02 §3.3 or simplify M4".
- **Acceptance:** the reader does not expect gRPC in 04; the "Fundamentals" path explicitly covers M4.

**Status 10.12.2026:** `closed` — §8 "What's next" contains what we take from 03 (contract discipline,
`request_id`), what we do not carry over (K8s/Helm until 06), and a caveat about the "Fundamentals" path and M4.

### 12.5. [Chapter 04 → Chapter 05]

- **Already exists:** ledger, transactions, locks, idempotency, audit.
- **05 adds:** measurement and optimization of TaskFlow (not Ledger): pprof, k6, SLO, OTel.
- **Carry over:** PostgreSQL skills, tests, Docker, observability; not the financial logic.
- **Do not carry over:** the ledger schema, antifraud, reconciliation; 05 works with TaskFlow.
- **What to add to the text:** "Beacon returns to TaskFlow to separate performance
  from financial correctness. Ledger remains an interview artifact but is not a testing ground for
  pprof: there are too many external dependencies there. If TaskFlow was not preserved, take
  the minimal API from 01".
- **Acceptance:** the reader understands why TaskFlow follows Ledger; there is no expectation that
  05 will optimize the ledger.

**Status 10.12.2026:** `closed` — §8 explains the transition to Beacon, lists what we carry over
(PostgreSQL skills, tests, Docker), what we do not carry over (ledger schema, antifraud, reconciliation), and gives
pre-start check commands.

### 12.6. [Chapter 05 → Chapter 06]

- **Already exists:** baseline, pprof, metrics, SLO, OTel, k6.
- **06 adds:** operator, CRD, controller-runtime, Terraform, Argo CD.
- **Carry over:** metrics/health/probes, Docker/CI, K8s from 03, observability.
- **Do not carry over:** pprof/SLO code; 06 is about platform automation, not profiling.
- **What to add to the text:** "Beacon taught you to measure; Operator automates what you
  measure. From 05 we take health/metrics and SLO discipline; from 03 — K8s/Helm. If 03 was not
  read, M0–M1 of 06 will be heavy: start with kind/Helm".
- **Acceptance:** prerequisites of 06 — 03 (must), 05 (helpful); the reader knows that SLO is not
  required for reconcile.

### 12.7. [Chapter 06 → Chapter 07]

- **Already exists:** operator, CRD, Helm, Terraform, Argo CD, GitOps.
- **07 adds:** TLS/PKI, mTLS, reverse proxy, rate limit, Linux, eBPF.
- **Carry over:** Helm/kind, Docker, CI, observability; Terraform/Argo are not needed.
- **Do not carry over:** CRD/controller-runtime; 07 is about traffic and identity.
- **What to add to the text:** "Operator brought the platform to GitOps; Gate is the next layer:
  who enters the platform and how. From 06 we take Helm/kind and deployment discipline; Terraform/Argo
  remain in the portfolio but not in Gate code. 03 is useful for K8s, but Gate can be done locally
  on Docker".
- **Acceptance:** prerequisites of 07 — 01 + Linux/Docker (must), 03/06 (helpful); the
  "Platform" path is not broken.

### 12.8. [Chapter 07 → Chapter 08]

- **Already exists:** TLS/PKI, mTLS, proxy, rate limit, Linux, eBPF.
- **08 adds:** RAG, pgvector, hybrid search, eval, cost; assembles API + Kafka +
  PostgreSQL + OTel + Helm.
- **Carry over:** HTTP/API, PostgreSQL, Kafka (02), OTel/SLO (05), Helm/kind (03/06);
  TLS/mTLS (07) — optional if the API is exposed externally.
- **Do not carry over:** the ledger schema (04), eBPF (07), Terraform/Argo (06); they are not needed for
  the capstone.
- **What to add to the text:** "Sage is the capstone: it does not add new infrastructure but
  assembles already familiar parts. From 07 we optionally take TLS/mTLS for the external API; from 05 — SLO
  and cost; from 03/06 — Helm/kind; from 02 — Kafka ingest. If 04 was not read, PostgreSQL/pgvector is enough
  for Sage; the ledger is not required".
- **Acceptance:** prerequisites of 08 are reduced to specific ones: 01, 02, 03 (Helm), 05 (OTel);
  04/06/07 — helpful.

### 12.9. [Chapter 08 → Section IX]

- **Already exists:** RAG pipeline, pgvector, eval, cost, Helm deployment.
- **IX adds:** a systematic base of SQL/DDL/transactions/idempotency/performance/Go.
- **Carry over:** the pgvector schema, queries, tenant filters; in IX — practice on a mini-ledger.
- **Do not carry over:** RAG code; IX is separate training.
- **What to add to the text:** "If after Sage you want to close SQL gaps, section IX
  offers 44 tasks on a mini-ledger. It does not replace chapter 04, but it explains why pgvector
  queries look the way they do. Read IX in parallel with 01/04/08; for Sage, blocks 1, 5, 6 are enough".
- **Acceptance:** the reader understands that IX is not "one more chapter" but a workshop; the link to 08
  through pgvector/indexes is explicitly named.

---

## 13. Prioritized backlog

### 13.1. P0 — blocking (before publication)

| ID | Where | Problem | Action | Acceptance |
|---|---|---|---|---|
| P0-01 | 01 §3 | No auth/authz theory with a 10 h M3 | Add §3.9 (passwords, JWT, RBAC, tenant) | M3 DoD passes; there are JWT/RBAC tests |
| P0-02 | 01 §3.6 | The idempotency schema does not allow a claim before a response | `status`, nullable response, `expires_at`, cleanup | 100 concurrent POSTs → one effect; replay of the same code |
| P0-03 | 06 §3.1 | Reconcile misses child resource drift | Always reconcile children; `observedGeneration` after apply | Test: delete Deployment → reconcile restores it |
| P0-04 | 08 §3.6/3.12/M3 | BM25 vs `ts_rank_cd` | Choose one variant and align text/plan | Text and M3 use one term; the hybrid metric is reproducible |
| P0-05 | 04 §3.5/3.10 | Replay 200 vs 201; TTL on transfers; no in-progress | Separate `idempotency_keys`, code replay, states — **done 10.12.2026** | 100 repeats → one transfer; replay = 201; TTL does not delete transfers |
| P0-06 | Globally | PostgreSQL/pgx/Go/Kafka versions | Bring to `BOOK_CONTEXT` §2.1 | `grep` finds no conflicts |
| P0-07 | 02 §3.3 | The outbox relay loses the key | `aggregate_id` in Go/SQL, publishing with a key — **done 10.12.2026** | Key reaches Kafka; ordering test with one relay per aggregate/partition |
| P0-08 | 07 §3.3/3.7 | certStore is not hot-reloadable | `atomic.Pointer`, SIGHUP, validation, reload test | Reload without dropping in-flight; no data race |
| P0-09 | 04/PG | The ledger schemas diverge | **Done 10.12.2026:** a mapping table for all fields in `PG/02`, a link and summary in 04 §3.2, a unified idempotency recommendation (PG/04 §4.4), `BOOK_CONTEXT` §4.1 fixed | SQL from 04 works in PRACTICE without edits, or the mapping covers all fields |
| P0-10 | All | No transitions between chapters | Add §8 "What's next" + cross-references — **01–04 ready; 05–08 open** | Each chapter has a next step and a list of what carries over |

### 13.2. P1 — contract and completeness

| ID | Where | Action |
|---|---|---|
| P1-01 | 05, 06, 07, 08 | Bring the theory to 2,500+ words in §3 (settings, examples, boundaries), not through an introduction. 02 closed 10.12.2026 (4,580 words), 03 — 10.12.2026 (3,713 words), 04 — 10.12.2026 (4,608 words of prose; 5,991 with code) |
| P1-02 | All | Add missing worked examples/trade-offs to key §3.x |
| P1-03 | 00 | 10 diagnostic questions, sections 0.1–0.5, `PROJECT.md` |
| P1-04 | 03 | K8s manifests, kind steps, gRPC code, grpc-gateway — **done 10.12.2026** |
| P1-05 | 05 | SLO math, k6 VUs, GC formula, OTel |
| P1-06 | 06 | Terraform LocalStack, envtest, webhook TLS, Argo CD |
| P1-07 | 07 | PKI commands, hot reload, Redis Lua, Linux runbook |
| P1-08 | 08 | Ingestion, recursive chunking, pgvector tuning, eval harness |
| P1-09 | PG | RLS, migrations, sqlc, `sslmode`, README |
| P1-10 | All | 12–15 terms in `GLOSSARY.md`; first uses — with an expansion |
| P1-11 | All | Links to `go_middle_market.md` for all market figures |
| P1-12 | All | Remove deep-dive duplication; one canonical section + links |

### 13.3. P2 — quality and structure

| ID | Where | Action |
|---|---|---|
| P2-01 | All | Remove the stop phrases "just", "obviously", "so" where they violate the style guide (examples: `01/PROJECT.md:505`, `03/PROJECT.md:424`, `07/PROJECT.md:384`) |
| P2-02 | 03/05/06/07/08 | Rewrite the deep dive as "what was left out" rather than a summary |
| P2-03 | 01/02/05/07 | Fix/extend code examples (`srv`, `target`, outbox key, certStore); retry in 03 fixed on 10.12.2026 |
| P2-04 | `OUTLINE.md` §7 | Align the file structure with reality or create `chapters/` |
| P2-05 | `postgresql/init` | Remove the duplicate or add a CI identity check |
| P2-06 | `GLOSSARY.md`/`NOTES.md`/`OUTLINE.md` | Reconcile the number of terms (60/61/62) |

**Status on 10.12.2026:** `P0-01`, `P0-02`, `P0-07` are closed (chapters 01 and 02); `P0-06` — `partial`:
chapters 01–02 and `docs/STYLE-GUIDE.md` §6.3 are brought to canon (Go 1.27, PostgreSQL 19, pgx v5.11),
the other chapters and the PostgreSQL section are not; `P0-09` is closed: a 04↔PG mapping table for all fields
(PG/02), a unified idempotency recommendation (PG/04 §4.4), a link from 04 §3.2; `P0-10` —
`partial`: §8 "What's next" exists in chapters 01–04. P1 of chapter 01 is closed: testcontainers/`httptest`/fuzz and a coverage gate (§3.5),
OpenAPI + 5 curl (§3.3), compose/migrate-on-start + CI workflow (§3.7). Chapter 03 is closed
10.12.2026: §3.1–3.9, all P0/P1 from §5.4, 3,713 words.

---

## 14. What not to touch

So that the edits do not break the strengths:

- **Mental models and failure modes.** They are present in almost every §3.x and work: the reader can
  predict behavior and recognize the symptom. Do not replace them with "another list of rules".
- **Trade-off tables** in §3.8/3.9/3.10 are a good format; they should be added to, not rewritten.
- **The PostgreSQL section** is the best part of the book: `EXPLAIN (ANALYZE, BUFFERS)`, MVCC/VACUUM,
  `pgxpool`, SQLSTATE, PRACTICE. Edits should be targeted (versions, schema, `sslmode`),
  not a rewrite.
- **The verifiable-examples infrastructure** (`scripts/check_go_examples.py`, `// verified`) is
  a good idea; it should be strengthened with semantic acceptance, not canceled.
- **The "project = chapter = artifact" structure** is maintained; do not break it for the sake of "academic rigor".
- **The C++ bridge** is used in moderation and with caveats; this matches the audience.

---

## 15. Appendix: measurements and checks

### 15.1. Commands

```bash
# Volume of §3
for f in projects/*/PROJECT.md; do
  awk '/^## 3\. Theory/{flag=1;next}/^## 4\. Plan/{flag=0}flag' "$f" | wc -w
done

# Cross-references/transitions
grep -RniE "in chapter 0[0-9]|in project 0[0-9]|what's next" projects/*/PROJECT.md

# Versions
grep -RnoE "PostgreSQL [0-9]+|postgres:[0-9]+|pgx v[0-9.]+|Go 1\.[0-9]+" \
  projects reference/research/postgresql docs/STYLE-GUIDE.md

# Schemas
grep -RniE "create table (outbox|idempotency_keys|accounts|transfers|entries|ledger_entries|ledger_transactions)" \
  --include=*.md --include=*.sql .
```

### 15.2. Audit limitations

- Word counts are approximate: they include headings, tables, and code; comparison with the contract
  is still robust (a 500–700 word gap is not explained by the methodology).
- External sources were not verified; factual claims are marked "verify" only where
  they affect the logic. `scripts/check_go_examples.py` was not re-run: the conclusion about
  compilation relies on `CONTENT-AUDIT.md` and `// verified` markers, while semantic errors
  were found by reading the code.
- HTML versions were not audited separately; discrepancies are noted where the HTML contains a block
  missing from `PROJECT.md` (an example is "What's next"). The briefings `lessons/0001–0008` and
  `projects/*/README.md` are not part of the chapter text and were not audited separately.
- Scores 1–5 are expert prioritization, not a formal metric; they should not be published
  as a "rating", but are convenient for planning edits.

### 15.3. Files read for the audit

- `OUTLINE.md`, `BOOK_CONTEXT.md`, `MISSION.md`, `NOTES.md`, `CONTENT-AUDIT.md`,
  `docs/STYLE-GUIDE.md`, `docs/CONCEPT-MAP.md`, `docs/READING-TIME.md`.
- `projects/01-taskflow/PROJECT.md` … `projects/08-sage/PROJECT.md`.
- `reference/research/postgresql/README.md`, `01-sql-basics.md`, `02-schema-design.md`,
  `03-transactions-concurrency.md`, `04-idempotency-outbox.md`, `05-performance-mvcc.md`,
  `06-go-ecosystem.md`, `PRACTICE.md`.
- `reference/research/postgresql/init/01-schema.sql`, `postgresql/init/01-schema.sql`,
  `compose.yaml`.
- `lessons/0000-course-map.html`; selectively `projects/*/theory.html` to check the
  "What's next" block.

---

**Summary:** the manuscript does not need a full rewrite. It needs to close 10 P0 contradictions,
fill in the volume of six chapters on the specific topics from sections 3–10, add transitions, and bring
versions and schemas to a single canon. After that, the book will match its own
"middle Go" contract and the promise that "every project can be defended in an interview".
