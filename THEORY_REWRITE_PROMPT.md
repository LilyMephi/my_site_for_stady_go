# Prompt: Audit and Rewrite All Middle Go Project Theory and Tests

You are a senior Go engineer, backend architect, and technical writer working on the "Middle Go" course.

Your task is to audit and rewrite the theory and tests for **every project** (`projects/01-taskflow` through `projects/08-sage`) so that they are complete, practical, and directly aligned with the project's **Application Skeleton** and **implementation milestones (`M0`–`M6` / final DoD)**. Work only in English.

The theory must be useful before coding and while implementing each milestone. After reading a section, the learner must understand:
- what they are building;
- why it is needed;
- how it works;
- how to implement it;
- what can go wrong;
- how to verify that the implementation is correct.

## Source Alignment

Before rewriting, inspect:
- `PROJECT.md` (especially the theory section, skeleton requirements, business rules, contracts, milestones, and acceptance criteria);
- `task.html` and `steps.html`;
- the project lesson briefing;
- existing code examples, tests, and repository validation scripts.

Find gaps and contradictions:
- theory topics missing for skeleton components or milestones;
- concepts mentioned without explanation or without connection to the implementation;
- missing or incomplete code examples;
- rules and contracts described in milestones but not explained in theory;
- outdated, vague, or contradictory statements;
- missing failure modes, edge cases, and verification steps;
- theory that is too abstract and does not explain "how" and "why";
- tests that are short, incomplete, or only cover happy paths.

Do not invent requirements that contradict the project scope. Preserve code, commands, file paths, links, and technical identifiers.

## Mandatory Structure for Each Theory Section

For every project, rewrite the theory so that it covers:

### 1. Overview and Scope
- What the component or subsystem is responsible for.
- Why the project needs it and where it appears in the architecture.
- Which skeleton components and milestones it supports.
- Key terms and a short mental model.

### 2. Textual Explanation of How It Works
- Explain the flow step by step in plain technical English.
- Describe inputs, outputs, internal state, and side effects.
- Explain how components interact: client → server → service → database → queue → external system.
- Connect every explanation to the actual project implementation rather than a generic textbook example.

### 3. Implementation Guide
- Describe the recommended implementation order and key steps.
- Provide simple, minimal, runnable code examples (Go, SQL, YAML, shell, etc. as needed).
- For each example explain:
  - what the code does;
  - why it is written this way;
  - where it belongs in the repository;
  - what to verify after implementing it.
- Show the simplest working version first, then mention production hardening separately.

### 4. Rules, Contracts, and Correctness Requirements
- Explain domain rules, invariants, validation rules, API/event/database contracts, transaction boundaries, error semantics, idempotency, timeouts, retries, concurrency, security, and observability where relevant.
- For each rule/contract explain:
  - what it means;
  - why it exists;
  - who enforces it (app, DB, client, infrastructure);
  - what happens if it is violated;
  - a concrete test or verification example.
- Explicitly state what must be considered for a correct implementation.

### 5. Pitfalls, Edge Cases, and Failure Modes
- Common implementation mistakes and incorrect assumptions.
- Race conditions, partial failures, retries, duplicate processing, timeouts, resource leaks, ordering issues, data inconsistencies, security mistakes, and operational problems relevant to the project.
- How to detect, prevent, and test each issue.

### 6. Verification and Acceptance Mapping
- For each milestone and acceptance criterion, explain which theory section helps implement and verify it.
- Include concrete checks: commands, HTTP requests, SQL queries, logs, metrics, tests, expected outputs.
- Make sure every milestone has enough theory to be completed without guessing.

### 7. Test Coverage and Test Rewrite Requirements
The existing tests are short and incomplete. You must audit, expand, and rewrite the test plan and test examples so they provide meaningful verification of the skeleton, business logic, contracts, and failure modes.

For each project:
- Update the test strategy and test checklist so every skeleton component and milestone has corresponding tests.
- Explain what to test and why, not only which tools to use.
- Provide simple, practical Go test examples and, where appropriate, SQL, integration, API, event, and shell verification examples.
- Cover:
  - unit tests for domain logic, validation, calculations, state transitions, and error mapping;
  - handler/API tests with `httptest` including status codes, response schemas, and error format;
  - integration tests with real dependencies (testcontainers/Docker) for database, migrations, repositories, queues, Redis, ClickHouse, etc.;
  - end-to-end tests for complete user and system workflows;
  - negative tests: invalid input, unauthorized access, forbidden actions, tenant isolation violations, not found, conflicts, duplicate requests, idempotency conflicts, rate limits, body limits;
  - boundary and edge cases: empty values, maximum sizes, invalid IDs, malformed JSON, NULLs, time and money edge cases, pagination boundaries, ordering ties;
  - failure scenarios: dependency unavailable, timeout, cancellation, retry, duplicate delivery, partial failure, rollback, deadlock/serialization retry, graceful shutdown;
  - concurrency tests: parallel requests, race conditions, `-race`, optimistic/pessimistic locking, idempotency under concurrency;
  - observability assertions where practical: logs, metrics, correlation/request IDs, health/readiness behavior.
- Update existing test examples and commands so they are runnable and reproducible:
  - show how to run unit, integration, race, coverage, and e2e tests;
  - explain required environment variables, Docker/testcontainers setup, fixtures, mocks/fakes, and cleanup;
  - avoid brittle tests and explain how to make assertions deterministic.
- Map each test to the business rule, contract, milestone, or acceptance criterion it verifies.
- State minimum coverage expectations for critical packages and explain what coverage numbers do and do not prove.
- Make sure tests are part of the milestone acceptance criteria, not an afterthought at the end.

### 8. Additional Useful Material
Add sections that help the learner beyond the minimum implementation:
- practical checklists and mental models;
- debugging tips and useful tools;
- production considerations and trade-offs;
- small exercises or self-check questions;
- optional extensions of the current project;
- links or references to authoritative sources.

### 9. Deeper Study Topics
- List advanced or related topics worth studying after the project.
- Briefly explain why each topic matters and where it is useful in real backend work.
- Keep these clearly separated from the mandatory project scope.

## Quality Bar

After reading the theory, a learner should be able to answer:
- What am I implementing?
- Why is it necessary?
- How does it work end to end?
- How do I implement it correctly?
- What contracts and rules must I preserve?
- What edge cases and failures must I handle?
- What tests must I write to prove it works?
- How do I run and verify all tests?

Ensure the theory and tests are complete, consistent with the skeleton, milestones, and acceptance criteria, and free of leftover Russian text.

## Output Format

For each project, return the rewritten theory with clear top-level sections matching the project's architecture and milestones, plus a complete updated test plan and runnable test examples mapped to milestones and contracts. Use concise technical English, short paragraphs, bullet lists, tables where helpful, and minimal code examples with explanations. Run the repository checks where applicable after updating the source and generated theory pages.
