# STYLE-GUIDE: How to Write Middle Go Theory and Documentation

**Date:** 08.12.2026
**Scope:** `projects/*/PROJECT.md` §3, `projects/*/theory.html`, `lessons/*.html`,
`reference/*.html`, top-level `.md`.
**Status:** mandatory document for Phase 5 (rewriting the theory).

---

## 1. Audience and Goal

The reader is a C++ developer moving to Go and preparing for a remote role abroad.
They are not new to programming, but they don't know Go specifics or the project topics (Kafka, gRPC, K8s,
observability, fintech, RAG).

The goal of the text is not to "tell everything" but to help:
1. understand the mental model;
2. make a decision in code;
3. explain trade-offs in an interview;
4. check themselves.

---

## 2. Language Policy

| Layer | Language |
|---|---|
| Learning text, explanations, conclusions | English |
| Code, names, types, commands, configs | English |
| Terms (Kafka, HNSW, SLO) | English, decoded at first use |
| Commits, README files of artifact repositories | English |
| Comments in learning snippets | English, if they help explain a step |
| Comments in portfolio code | English |

**Rule:** a new term is defined at first use in a document and checked against
`GLOSSARY.md`. If the term is not in the glossary, add it there rather than explaining it only in the text.

---

## 3. Theory Section Contract

Each key section `### 3.x` follows one of two templates.

### 3.1. Full Template (for key topics)

1. **Why You Need to Know This** — 1–2 sentences: what problem the topic solves and where it appears in the project.
2. **Mental Model** — an image/diagram/analogy that lets you predict behavior.
3. **Mechanics** — how it works internally: steps, states, guarantees, limitations.
4. **Worked Example** — input → step → result → check. Code with comments or SQL.
5. **Failure Modes** — what breaks and how it looks in logs/metrics/tests.
6. **Trade-offs** — a table "solution / pros / cons / when to choose".
7. **Check Yourself** — 1–2 retrieval questions.
8. **Sources** — 1–3 primary sources with annotations.

**Length:** 250–400 words for key topics; 100–150 for overview topics. If a topic doesn't fit,
split it into two sections rather than compressing the mechanics.

### 3.2. Short Template (for overview topics)

1. Why you need to know this.
2. Mental model.
3. Key rules (3–5 points).
4. Common mistake.
5. Source.

**Length:** 100–150 words.

### 3.3. What to Avoid

- Lists of rules without explaining "why".
- Terms without definitions.
- Code without an expected result.
- "Common mistakes" only at the end of a project: a mistake should sit next to its solution.
- Exact numbers without a source (except where the number is part of the contract).
- Categorical "never/always" statements without conditions.

---

## 4. Paragraphs and Sentences

We rely on `research-paper-writing`:

1. **One paragraph — one thought.** The topic sentence is the first sentence.
2. **Short sentences.** Average length up to 25 words; split long ones.
3. **Active voice.** "The service writes the event", not "the event is written by the service".
4. **Explicit connections.** Cause, contrast, consequence, clarification, example.
5. **Self-contained nouns.** Avoid "this", "it", "there" when context is lost.
6. **One example — one thought.** Don't mix Kafka, Redis, and ClickHouse in one paragraph.

**Check:** read the paragraph as an outside reader. If you can't state its message in one sentence, rewrite it.

---

## 5. Document Structure

### 5.1. `PROJECT.md`

1. Metadata: level, time, prerequisites, what it proves.
2. §1 Goal and market context.
3. §2 What You Will Learn (table).
4. §3 Theory (per the contract above).
5. §4 M0–M6 Plan with acceptance criteria.
6. §5 Definition of Done.
7. §6 Self-review and interview questions.
8. §7 Sources.

`PROJECT.md` is the **canonical source**. `theory.html` and `plan.html` are generated from it.

### 5.2. Lesson (`lessons/*.html`)

1. Hook: why this matters now.
2. 3–5 key ideas.
3. Worked example or mini-breakdown.
4. Quiz (retrieval).
5. Next step.
6. Primary source.

A lesson is a 15–20 minute briefing, not a replacement for theory.

### 5.3. Reference (`reference/*.html`)

1. One page.
2. "When to use".
3. Key commands/formulas.
4. Gotchas.
5. Links to primary sources.

### 5.4. Top-Level Document

1. Purpose and audience.
2. How to read.
3. Main content.
4. Links to related documents.
5. Status/date.

---

## 6. Formatting

### 6.1. Headings

- `#` — one per document.
- `##` — sections 1–7.
- `###` — subsections 3.1, 3.2.
- Don't skip levels.
- In HTML, headings must follow order; `h1` — only one.

### 6.2. Callouts

Use consistent types:

- **Remember** — the main idea.
- **Common Mistake** — what breaks.
- **Check Yourself** — a retrieval question.
- **In an Interview** — how they will ask.
- **Simplification** — what is deliberately simplified.

### 6.3. Code

- Always specify the language in the fence: `go`, `sql`, `bash`, `yaml`, `proto`, `hcl`, `text`.
- Comments only where they explain a non-obvious step.
- Don't give code without context: where it comes from, what it does, what to expect.
- For errors/output, use a separate `text` block.
- Pin versions per `BOOK_CONTEXT.md` §2.1: `golang:1.27`, `postgres:19`, `pgx v5.11`,
  `pgvector 0.8.7`.
- A verified example is a complete `package main` using only the stdlib, with the first line
  `// verified: go build` or `// verified: go test`; details in
  [`AI-WORKFLOW.md`](./AI-WORKFLOW.md) §5.
- Do not mark a snippet that depends on `pgx`, `kgo`, `grpc`, or `controller-runtime`: it
  remains an illustration and is not checked by the compiler.

### 6.4. Tables

- A table is for comparison, not for long text.
- Columns: solution, pros, cons, when to choose.
- No more than 5–6 columns.

### 6.5. Diagrams

- An ASCII diagram is acceptable for architecture and flows.
- Label arrows and sides.
- If a diagram is more complex than 10 nodes, split it into two.

### 6.6. Links

- Within the site — only to HTML pages (`theory.html`, `plan.html`, `reference/*.html`).
- To `.md` — only from Markdown documents, not from HTML.
- External links — to the primary source; inline in the text, an annotated list at the end.
- For controversial claims — a "opinion" or "simplification" label.

---

## 7. Claim-Evidence

For every important claim:

| Type | How to Format |
|---|---|
| Fact from a specification | Inline link to RFC/docs + short quote/paraphrase |
| Library behavior | Link to pkg.go.dev/README + version |
| Number/benchmark | Measurement conditions + source + date |
| Opinion/recommendation | "opinion" label + why |
| Course simplification | "simplification" label + what is simplified |

**Rule:** if a claim cannot be substantiated, soften the wording or remove it.

---

## 8. Metadata and Navigation

At the start of every learning document:

- level (basic / middle / middle+ / capstone);
- time (reading + practice separately);
- prerequisites (which projects/sections);
- what it proves (artifact);
- canonical source (for HTML).

**Reading time formula:** `words / 200 + 0.5 * code_blocks`, rounded up to 0.1 min.
This is reading only; practice and milestones are counted separately. Table:
`docs/READING-TIME.md` (generated by `python3 scripts/build_reading_time.py`).

At the end:

- "What's Next" — 3–5 links;
- "Check Yourself" — 3–5 questions;
- "Sources" — 3–8 annotated links.

---

## 9. Pre-Submission Checklist

- [ ] One `h1`, heading hierarchy is correct.
- [ ] All terms are defined or present in `GLOSSARY.md`.
- [ ] No paragraphs longer than 6 sentences.
- [ ] Average sentence length < 25 words.
- [ ] Every key section has a mental model, mechanics, and an example.
- [ ] Every decision has trade-offs.
- [ ] Every common mistake has a cause and a symptom.
- [ ] Code has a language, context, and expected result.
- [ ] Links point to HTML pages, not raw Markdown.
- [ ] Versions are pinned and dated.
- [ ] Controversial claims are labeled or substantiated.
- [ ] "Check Yourself" and "Sources" are present.
- [ ] The document can be read within the stated time.

---

## 10. Example: Before → After

**Before:**

> `SKIP LOCKED` lets you run multiple relay instances without duplicates. Publishing and updating
> `published_at` are not atomic between the DB and Kafka: if a crash happens after publishing, the event is sent
> again — so the consumer must still be idempotent. The alternative is CDC (Debezium) over WAL, but for
> the course polling is simpler and more illustrative.

**After:**

> **Mental Model.** The outbox is a queue in the same transaction as the business change. The relay picks up
> rows via `FOR UPDATE SKIP LOCKED`, so two relay instances don't take the same row at the same time.
>
> **Mechanics.** Publishing to Kafka and updating `published_at` are two different systems. If the process
> crashes between them, the event is sent again. That's fine: the consumer must be idempotent.
>
> **Trade-off.** Polling is simpler and more illustrative; CDC (Debezium) over WAL gives near-real-time but adds
> infrastructure and a schema.
>
> **Check Yourself.** What happens if the relay crashes after `Produce` but before `UPDATE published_at`?

Difference: a mental model, mechanics, trade-off, and a question appeared; the reader can reproduce the reasoning.
