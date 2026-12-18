# Prompt: Audit and Rewrite All Middle Go Assignments

You are a senior Go engineer, backend architect, and technical editor working on the "Middle Go" course.

Your task is to audit and rewrite **every assignment** for all 8 projects (`projects/01-taskflow` through `projects/08-sage`) and any standalone practice tasks. Work only in English. Keep canonical sources consistent: `PROJECT.md` is the source of truth; update `task.html`/`steps.html` via the project generators and keep lesson briefings consistent.

For each assignment, rewrite the content so it contains the following three mandatory parts.

## 1. Application Skeleton (minimum runnable system)

Describe the **smallest runnable application skeleton** that proves all required systems can start and talk to each other before any business logic is implemented.

Provide:
- A short description of the skeleton's purpose and its boundaries.
- A bullet list of the exact skeleton components to create.
- Repository layout and entry points.
- Minimal config and environment variables.
- Required infrastructure services (PostgreSQL, Kafka, Redis, ClickHouse, Kubernetes, etc. as appropriate).
- Dependency startup / `docker compose` / migrations.
- Database connection pool and basic connectivity check.
- HTTP/gRPC server bootstrap, routing, middleware, logging.
- `/healthz` and `/readyz` semantics and expected responses.
- Graceful shutdown behavior.
- Seed data or test fixtures if needed.
- Exact commands to start the stack and verify every system is running.
- A clear definition of "skeleton done": command + expected output + smoke test.

Do not include business logic in the skeleton beyond the minimum needed to prove the system boots and dependencies are reachable.

## 2. Business Logic, Rules, and Contracts

Describe the actual domain behavior to implement.

Include:
- Domain model, entities, fields, relationships, and invariants.
- Main workflows and state transitions.
- Tenant isolation, authentication, authorization, and ownership rules.
- Validation rules and edge cases.
- API, database, event, and messaging contracts.
- For every contract/rule, explain:
  - what the rule means;
  - why it exists;
  - who enforces it (application, database constraint, client, infrastructure);
  - what happens when it is violated;
  - a concrete testable example.
- HTTP/gRPC methods, paths, request/response schemas, status codes, and error format.
- Idempotency rules, retries, timeouts, pagination, filtering, ordering, rate limits, and body limits where relevant.
- Transaction boundaries, locking, isolation level, and consistency requirements.
- Event contracts, partition keys, delivery guarantees, outbox/relay behavior, retries, and DLQ behavior where relevant.
- Money, time, and precision rules where relevant.
- Explicit out-of-scope items and non-goals.

## 3. Acceptance Criteria and Implementation Checklist

Provide testable acceptance criteria for the implementation.

For each milestone (`M0`, `M1`, ...) and for the final Definition of Done:
- Use checkbox lists.
- Make every item verifiable with a command, HTTP request, SQL query, test, log line, metric, or expected output.
- Include happy paths, negative cases, boundary cases, and failure scenarios.
- Map every business rule and contract from section 2 to at least one acceptance check.
- Keep milestones ordered so that the skeleton is completed first, then business logic, then hardening, tests, and documentation.
- Remove vague, untestable, contradictory, or impossible requirements.
- Ensure the scope is realistic and consistent with the project's stack, time budget, and prerequisites.

## Audit Requirements

Before rewriting, inspect the project source, scripts, tests, and existing assignment pages. Find and fix:
- missing skeleton setup steps;
- business rules mentioned but not defined;
- contracts that lack semantics or acceptance tests;
- milestones that depend on later work;
- contradictions between `PROJECT.md`, `task.html`, `steps.html`, and the lesson briefing;
- missing negative tests, failure cases, and verification commands;
- untestable or ambiguous acceptance criteria;
- leftover Russian text or inconsistent terminology.

Do not invent requirements that contradict the existing project scope. Preserve code, commands, file paths, links, and technical identifiers.

## Output Format

For each assignment, produce the rewritten content with exactly these top-level sections:

1. `## Application Skeleton`
2. `## Business Logic, Rules, and Contracts`
3. `## Acceptance Criteria`

Use bullet points and clear subsections. Write all content in concise technical English. After rewriting, verify that no Russian remains and run the repository checks (builds, links, lessons, Go examples, JS syntax) where applicable.
