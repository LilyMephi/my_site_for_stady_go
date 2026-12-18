# Mission: Remote Go Developer (C++ → Go)

> **Status:** confirmed by the user on 04.12.2026.
> Input data: `go_middle_market.md` (market snapshot 04.12.2026) + the user's answers about goals and pace.

## Why

The user works as a C++ developer in Russia and is transitioning to Go. The goal is **remote work abroad
(EU/US) in a Go role**, while current work in Russia is a bridge and a financial buffer during the transition. They don't need a course
"from scratch" but a **portfolio of large production-like projects** that proves command of the Go stack from
the market analysis: Go + PostgreSQL + Kafka + Docker/Kubernetes + observability + CI/CD + Terraform/AWS.

A C++ background gives an understanding of memory, concurrency and system design, but **does not replace**
Go-specific knowledge: goroutines/GMP, context, errors, interfaces, `net/http`, tests, idioms. These topics are not
skipped, but covered faster and deeper — through code and trade-offs.

## Success looks like

- A **remote offer or long-term contract abroad** for a Go role (EU/US, remote) is received.
- **8 projects** are collected on GitHub; each runs with a single command, has tests, CI and a README.
- For each project the user can **explain trade-offs** and defend decisions in a mock interview.
- **3 resume bullets** are written with a measurable result (latency, throughput, coverage, SLO).
- The user confidently passes **interviews in English** on Go, concurrency, PostgreSQL, Kafka, K8s.
- The capstone project is deployed, withstands a load test and has an SLO + runbook.

## Constraints

- **Pace:** 2–3 hours a day, i.e. **14–21 hours a week**. Horizon — **6–9 months** to confident
  interviews; projects can be done in parallel with work.
- **Starting level:** not a beginner. There is C++ experience, pet projects and an understanding of basic principles. At the same time,
  specific Go topics and project topics (Kafka, gRPC, K8s, observability, fintech, RAG) are not yet mastered.
- **All 8 projects and the listed topics are retained.** Nothing is dropped; only the emphasis and pace change.
- The learning language is **Russian**; code, names, terms, commits and the resume are **English**.
- Format — **large projects**, not micro-exercises. Theory and plan live in `projects/*/PROJECT.md`;
  web versions — `theory.html` (theory) and `plan.html` (the whole document).
- Each project is a **self-contained artifact** for the portfolio, not a learning sandbox.
- A laptop/PC with Linux or macOS, Docker, 8+ GB RAM. Cloud resources — free tiers / LocalStack / kind.
- For remote work abroad, a parallel **English track** is needed (B2+ → confident interview); without it the market is closed.

## Priorities for the "remote abroad" goal

1. **Universal core:** Go, PostgreSQL, Kafka, Docker, tests, Linux, CI/CD — projects 01–04.
2. **Cloud-native:** Kubernetes, Helm, Terraform, AWS concepts, GitOps — projects 03 and 06.
3. **Observability and operations:** Prometheus, OTel, SLO, on-call, pprof — projects 02, 05, 08.
4. **English and interviews:** technical English, system design, mock interviews — in parallel, starting from
   project 01.
5. **Russia-specific** (highload, ClickHouse, GOST/PKI) is retained as a fallback and as a strong plus, but does not
   determine the order of the course.

## Out of scope

- Frontend, mobile development, C++/Rust as separate tracks.
- GOST cryptography and import-substituted OSes — only an overview in project 07, without going deep.
- Certifications and a LeetCode marathon; interview prep is a separate short block inside projects.
- "Learn Go from videos" without code: every project ends with a working artifact.
