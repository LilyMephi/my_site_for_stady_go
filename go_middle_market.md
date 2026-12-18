# Middle Go Developer: job market (Russia and abroad)

> **Snapshot:** 04.12.2026. This is a snapshot, not live data: vacancies live for 2–6 weeks, salary ranges change.
> Before using it in a resume or choosing a project, check the date and update it according to the instructions at the end.

**Collection date:** December 4, 2026.
**Method:** direct requests to job pages and public JSON endpoints (hh.ru, Habr Career, LinkedIn Jobs,
golangprojects.com, HN Firebase API, Jobicy), plus primary surveys (Go Developer Survey 2025, Stack Overflow Survey 2025).
Vacancy texts were read in full; tags and salary ranges were counted by a script over saved pages.

**Limitations (important):**
- hh.ru serves search through a regional mirror (`odintsovo.hh.ru`); the official API (`api.hh.ru`) returns 403 without a token.
- LinkedIn — guest search/job pages only; this is a **biased sample** (search for the word "Golang", EU/US, top 48 pages).
- Blocked/unavailable: Indeed (403), Wellfound (403), Djinni (0 bytes), DOU.ua (TLS), getmatch.ru (Yandex Captcha), Telegram channels (timeout).
- Salary ranges in vacancies are what the employer wrote; some amounts are "gross", some "net". Anything that is not a quote from a vacancy/report is marked as **synthesis**.
- Vacancies live for 2–6 weeks: the numbers are a snapshot as of December 4, 2026.

---

## 1. Russian market

### 1.1. Supply volume (fact)

| Metric | Value | Source |
|---|---|---|
| hh.ru, query `golang`, no region filter (RU + KZ/BY) | **254** vacancies | [hh.ru search](https://odintsovo.hh.ru/search/vacancy?text=golang) |
| hh.ru, query `go developer`, region RU | **335** vacancies | [hh.ru search](https://odintsovo.hh.ru/search/vacancy?text=go+%D1%80%D0%B0%D0%B7%D1%80%D0%B0%D0%B1%D0%BE%D1%82%D1%87%D0%B8%D0%BA&area=113) |
| hh.ru, of which with a listed salary | **52** (~20%) | [hh.ru, only_with_salary](https://odintsovo.hh.ru/search/vacancy?text=golang&only_with_salary=true) |
| hh.ru, "Middle" (1–3 years experience) + salary | **4** | [hh.ru, experience filter](https://odintsovo.hh.ru/search/vacancy?text=golang&experience=between1And3&only_with_salary=true) |
| Habr Career, "Go developer" catalog | **14** vacancies | [career.habr.com/vacancies/go_razrabotchik](https://career.habr.com/vacancies/go_razrabotchik) |
| Habr Career, total vacancies on the site / responses per vacancy | 1,901 / average 27 | [same, footer](https://career.habr.com/vacancies/go_razrabotchik) |

Conclusion: on hh.ru "Middle" is almost never labeled — the level is determined by experience "from 2–3 years", and salary is published
in only one in five vacancies. Habr Career, on the contrary, labels the level (Junior/Middle/Senior/Lead) and gives
a predicted range even where the salary is not stated.

### 1.2. Salaries: explicitly stated in vacancies (fact, snapshot 27.11–04.12.2026)

| Company / vacancy | Level | Range | Link |
|---|---|---|---|
| Ozon Tech, Go developer (Product Fulfillment) | Middle | from 365,000 ₽ | [Habr](https://career.habr.com/vacancies/1000167228) |
| Vin In, Go developer | Middle/Middle+ | 300,000 ₽ | [hh.ru](https://odintsovo.hh.ru/search/vacancy?text=golang&only_with_salary=true) |
| Netopia, Golang developer | n/a (1–3 years experience) | 200,000–250,000 ₽ | [hh.ru](https://odintsovo.hh.ru/search/vacancy?text=golang&only_with_salary=true) |
| evrone.ru, Middle/Middle+ Golang | Middle+ | from 150,000 ₽ | [hh.ru](https://odintsovo.hh.ru/search/vacancy?text=golang&only_with_salary=true) |
| TransnaviSoft, Backend (Go, PostgreSQL, ClickHouse) | Senior | 220,000 ₽ | [hh.ru](https://odintsovo.hh.ru/search/vacancy?text=golang&only_with_salary=true) |
| Live Typing, Senior Golang | Senior | 220,000–280,000 ₽ | [hh.ru](https://odintsovo.hh.ru/search/vacancy?text=golang&only_with_salary=true) |
| Unified Trade Aggregator, Senior Golang | Senior | 300,000–350,000 ₽ | [hh.ru](https://odintsovo.hh.ru/search/vacancy?text=golang&only_with_salary=true) |
| SearchInform, Senior Golang (3 cities) | Senior | 350,000–450,000 ₽ | [hh.ru](https://odintsovo.hh.ru/search/vacancy?text=golang&only_with_salary=true) |
| SALAIR, Senior Golang (Backend) | Senior | 400,000 ₽ | [hh.ru](https://odintsovo.hh.ru/search/vacancy?text=golang&only_with_salary=true) |
| Clearway, Tech Lead Go (PKI, TLS/GOST) | Lead | 350,000–450,000 ₽ | [hh.ru](https://odintsovo.hh.ru/search/vacancy?text=golang&only_with_salary=true) |
| ITK academy, Junior Go | Junior | 75,000–125,000 ₽ | [Habr](https://career.habr.com/vacancies/1000168365) |

**Salary range forecast from Habr Career** (for vacancies without a salary; methodology — the service's "salary calculator"):

| Vacancy | Forecast | Link |
|---|---|---|
| Cloud.ru, Middle/Senior Golang (CNAPP) | 234,000 – 380,000 ₽ | [Habr](https://career.habr.com/vacancies/1000167179) |
| Yandex, Go for LLM projects (Senior) | 348,000 – 461,000 ₽ | [Habr](https://career.habr.com/vacancies/1000161457) |
| RWB, Golang for the Ad Platform (Senior) | 350,000 – 468,000 ₽ | [Habr](https://career.habr.com/vacancies/1000170103) |
| Senior Go in anti-fraud | 379,000 – 562,000 ₽ | [Habr](https://career.habr.com/vacancies/1000169722) |

For context (fact, [Habr Career calculator](https://career.habr.com/salaries), snapshot 04.12.2026, all IT specialties):
median **Middle — 166,666 ₽** (n = 18,692 responses), **Senior — 281,666 ₽** (n = 9,964), across all IT — 180,833 ₽ (n = 42,689).

**Synthesis:** across 11 explicit ranges and 4 forecasts, the benchmark for **Middle Go in Russia is 200,000–350,000 ₽/month**,
with a typical center of 250–300k. Product companies in e-commerce/fintech and "infrastructure" roles
(Kubernetes, PKI, platform) pay much more; outsourcing/integrators and "Go + PHP/Laravel" roles pay less.

### 1.3. What they require (fact: 14 vacancies in the "Go developer" catalog, tags)

| Tag | Share |
|---|---|
| Golang | 14/14 |
| PostgreSQL | 6/14 (43%) |
| Apache Kafka | 6/14 (43%) |
| Docker | 4/14 (29%) |
| gRPC | 4/14 (29%) |
| Kubernetes | 3/14 (21%) |
| ClickHouse | 3/14 (21%) |
| Redis / Elasticsearch | 2/14 each (14%) |
| "High-load systems" | 2/14 (14%) |
| Prometheus / Grafana | 1/14 each (7%) |

A broader sample (25 cards for the query "go", including adjacent roles) gives the same picture: PostgreSQL 36%,
Kafka 32%, Kubernetes 28%, gRPC 24%, Docker 24%, CI/CD 16%.

Typical responsibility wording (quotes):
- Ozon: "develop existing services, improve their **fault tolerance and sustainable load capacity**", stack —
  "Go, PostgreSQL, Elasticsearch, ClickHouse, Redis, Kafka, Prometheus, Grafana, Graylog, GitLab CI/CD, Docker, Kubernetes" ([vacancy](https://career.habr.com/vacancies/1000167228)).
- Cloud.ru (CNAPP): "experience developing Golang products… that are deployed in **Kubernetes**", "hands-on experience
  with **gRPC**", "understanding of **observability** approaches: metrics, logs, traces", "confident Linux skills" ([vacancy](https://career.habr.com/vacancies/1000167179)).
- BUREAU 1440 (PaaS): "Go 2+ years, 5+ years of experience", "**distributed systems** (microservices, service discovery)",
  "Postgres, Kafka, Docker, Kubernetes, gRPC + protobuf", "load balancers and rate limiters" ([vacancy](https://career.habr.com/vacancies/1000166881)).
- Yandex (LLM B2B): Go as the primary language + Python, RAG/vector search, "knowledge of relational databases" ([vacancy](https://career.habr.com/vacancies/1000161457)).

A separate branch of the Russian market — **import substitution and infrastructure**: vacancies with "Astra Linux", "TLS/GOST", PKI,
"Garda", NAMI, Red Soft, Bazis. There Go coexists with C/C++ and system Linux rather than with the cloud.

English is listed **1 time out of 25** in the sample — for Russia it is almost never a filter.

---

## 2. Foreign market

### 2.1. Volume and structure (fact)

- LinkedIn, counter for the word "Golang" — **9,000+ vacancies** globally ([search](https://www.linkedin.com/jobs/search?keywords=Golang)).
- In a sample of 48 unique vacancies (EU + US, LinkedIn guest pages): **31 of 48 are Senior/Staff/Lead in the title,
  0 — Middle/Junior**. The seniority skew is the main difference from Russia.
- golangprojects.com (a niche Go board, running since 2014): 10–15 active postings, some with a direct USD range ([all vacancies](https://golangprojects.com/)).

### 2.2. Salaries (fact, published ranges)

**US, annual base (LinkedIn, November–December 2026):**

| Company / role | Range | Link |
|---|---|---|
| Tata Consultancy Services, Senior GoLang Programmer (Mason, OH) | $95,000 – 145,000 | [LinkedIn](https://www.linkedin.com/jobs/view/senior-golang-programmer-at-tata-consultancy-services-4453262246) |
| Shipt, Senior Engineer, Core Services (Minneapolis) | $95,800 – 119,000 | [LinkedIn](https://www.linkedin.com/jobs/view/senior-engineer-core-services-backend-at-shipt-4483315073) |
| Mastercard, Senior SWE (O'Fallon, MO) | $115,000 – 184,000 | [LinkedIn](https://www.linkedin.com/jobs/view/senior-software-engineer-at-mastercard-4477006887) |
| NBCUniversal, Sr. SWE (NYC) | $120,000 – 170,000 | [LinkedIn](https://www.linkedin.com/jobs/view/sr-software-engineer-at-nbcuniversal-4492708624) |
| CrowdStrike, Backend Engineer III (NG-SIEM) | $120,000 – 185,000 | [LinkedIn](https://www.linkedin.com/jobs/view/backend-engineer-iii-data-onboarding-ng-siem-hybrid-at-crowdstrike-4487181593) |
| Cloudera, Senior Backend (San Jose) | $152,000 – 190,000 | [LinkedIn](https://www.linkedin.com/jobs/view/senior-backend-engineer-anywhere-cloud-at-cloudera-4496943938) |
| SailPoint, Senior SWE FedRAMP (US remote) | $112,500 – 189,626 | [LinkedIn](https://www.linkedin.com/jobs/view/senior-software-engineer-fedramp-at-sailpoint-4443383903) |
| Salesforce, Senior Performance Engineer (NY/Boston) | $148,500 – 246,000 | [LinkedIn](https://www.linkedin.com/jobs/view/senior-performance-engineer-at-salesforce-4480303139) |
| Compass, Sr SWE AI DevEx (Boca Raton) | $176,000 – 196,100 | [LinkedIn](https://www.linkedin.com/jobs/view/sr-software-engineer-ai-devex-at-compass-4492203073) |
| AT&T, Software Engineer II (Dallas/Denver) — lower market bound | $70,000 – 116,000 | [LinkedIn](https://www.linkedin.com/jobs/view/software-engineer-ii-location-is-hybrid-in-either-dallas-tx-or-denver-co-at-at-t-4482519936) |

**golangprojects.com (postings September–October 2026):** Prenosis, remote US — $120–150k; Brivo, Austin — $180–200k;
Motive, SF — $164–236k; ngrok, SF — $165.5–247.5k; Notion, NYC (Go Lead) — $299–352k ([board](https://golangprojects.com/)).

**EU:** Cloudflare, Senior SWE (Go/Rust), remote/EU — **€66,000 – 91,000** ([LinkedIn](https://www.linkedin.com/jobs/view/senior-software-engineer-network-connectivity-go-rust-at-cloudflare-4477392613)).
Caveat: the same range is duplicated in a US posting, which looks like a global template — treat it as a benchmark, not a market fact.

**Synthesis:** in the US, an "average" Go developer without a senior grade earns ~$100–140k, senior — $150–200k, staff/lead at
product companies — $200–350k. In the EU, the benchmark for senior is €65–95k (strongly depends on the country: Germany/Netherlands
higher, Spain/Portugal/Poland lower). There are almost no direct "middle" ranges: abroad a Go role is senior by default.

### 2.3. What they require (fact: 48 unique vacancies, mention share)

| Requirement | Share |
|---|---|
| AWS | 58% |
| Observability (Prometheus/Grafana/OTel) | 58% |
| Kubernetes | 56% |
| CI/CD (GitHub Actions, ArgoCD) | 48% |
| PostgreSQL | 44% |
| GCP | 35% |
| Microservices | 29% |
| Azure | 27% |
| Docker | 25% |
| Event-driven / event streaming | 25% |
| Kafka | 21% |
| Redis | 17% |
| Terraform | 15% |
| ClickHouse | 12% |
| gRPC | 6% |

Typical text (SumUp, Berlin, Senior Backend Go): "Our tech stack includes **Go, AWS, Kafka, PostgreSQL, Kubernetes**,
supported by a strong **observability** toolchain with Prometheus, Grafana and Honeycomb"; requirements — "distributed and
event-driven systems", "Kafka", "AWS + Docker/Kubernetes", "SQL and NoSQL", "CI/CD like GitHub Actions or ArgoCD"
([vacancy](https://de.linkedin.com/jobs/view/senior-backend-engineer-golang-business-account-at-sumup-4495712036)).

Work format: in the EU — hybrid/office with relocation (SumUp: "office-first", Berlin), in the US — remote/hybrid with ranges by
state. In HN "Who is hiring" (December 2026), Go more often appears as "one of", next to Python/Rust, and almost always with
"REMOTE (US/Canada only)" or "ONSITE + visa" ([thread](https://news.ycombinator.com/item?id=50716606)).

---

## 3. Commonalities and differences

**Common (fact across both samples):**
- The stack core is the same: **Go + PostgreSQL + Kafka + Docker + Kubernetes + CI/CD + Linux**.
- Everywhere they ask for "distributed systems", tests, readable code, 2–3+ years of experience specifically in Go.
- Everywhere Go is the language of "infrastructure and backend", not a UI product.

**Differences:**

| Aspect | Russia | Abroad |
|---|---|---|
| Emphasis | highload, fault tolerance, "sustainable load", ClickHouse | cloud-native: AWS, Kubernetes, Terraform, observability |
| Cloud | own/on-prem, Yandex Cloud, VK Cloud, Astra Linux | AWS (58%), GCP (35%), Azure (27%) |
| Observability | Prometheus/Grafana as a tag on some vacancies | a mandatory item (58%), OTel, Honeycomb, on-call |
| gRPC/protobuf | 24–29% of vacancies, often explicit | 6% in the sample (more often "REST + protobuf" inside platforms) |
| Levels | explicitly has Middle, Middle+ | almost only Senior/Staff; middle is rare |
| English | 1 of 25 vacancies | de facto mandatory (interviews, team, documentation) |
| Format | remote/hybrid within Russia, offices in Moscow/St. Petersburg | relocation + visa or "remote in your region" |
| Pay | "net", fixed range in ₽ | base + equity/bonus, range depends on state/country |
| Import substitution | a separate large segment (GOST, PKI, domestic OSes) | absent |

---

## 4. Short list of Middle Go skills

### Must-have
- **Go:** goroutines and channels, `context`, `sync`/`atomic`, error handling and `errors.Is/As`, interfaces and composition,
  `net/http`, project structure, `go mod`, `go test` (table-driven, `httptest`, mocks), benchmarks.
- **SQL/PostgreSQL:** schema, indexes, EXPLAIN, transactions and isolation levels, N+1, migrations.
- **HTTP/REST API:** idempotency, response codes, validation, versioning, timeouts and retry.
- **Docker + basic Kubernetes:** Dockerfile, images, pod/deployment/service, configmaps/secrets, resources and probes.
- **Linux and operations:** logs, `systemctl`, networking (`ss`, `curl`, `tcpdump`), understanding what happens in production.
- **Git, code review, CI** (GitHub Actions/GitLab CI): build, tests, linters (`golangci-lint`).
- **Testing:** unit tests as the norm, understanding where integration tests are needed.

### Strong plus
- **Kafka** (or NATS/RabbitMQ): delivery guarantees, partitions, consumer groups, idempotent consumer.
- **gRPC + protobuf**, code generation, contract compatibility.
- **Observability:** Prometheus metrics, structured logs (`slog`), traces (OpenTelemetry), Grafana dashboards.
- **Redis**: cache, TTL, distributed lock, rate limiting.
- **Profiling and optimization:** `pprof` (CPU/heap/block/mutex), escape analysis, allocations, `GOMEMLIMIT`.
- **Go internals:** GMP scheduler, how GC works, map/slice internals, `sync.Pool`, goroutine leaks.
- **ClickHouse / Elasticsearch** — typical for Russian products with analytics.
- **English B2+** — mandatory for the foreign market.

### Niche (high price, narrow demand)
- **Platform development:** operators/CRDs, controller-runtime, service mesh, writing your own controllers.
- **Network/system Go:** eBPF, netlink, TLS/PKI, GOST cryptography (Russia), high-load proxies.
- **IaC:** Terraform providers, Ansible.
- **Financial domain:** billing, anti-fraud, payment gateways, idempotency of money operations.
- **AI/LLM integrations:** RAG, vector DBs (YDB/ClickHouse), inference pipelines — a growing segment both in Russia and abroad.

---

## 5. Where to go deeper

| Direction | Specifically what | Who pays |
|---|---|---|
| **Concurrency internals** | GMP scheduler, `context` trees, `errgroup`, worker pool/fan-in-fan-out patterns, leak hunting | everywhere; Russian interviews ask about it almost always |
| **Profiling** | `pprof`, benchstat, allocations, latency budgets | Russia (highload) + abroad (performance roles: Salesforce $148–246k) |
| **Kubernetes in depth** | operators, Helm, probes, HPA, debugging OOM/CrashLoop | abroad (56% of vacancies) and Russian platforms (Cloud.ru, Bazis, Ozon) |
| **Observability** | OTel SDK, tracing, SLO/error budget, alerts | abroad — an almost mandatory item (58%); in Russia — a plus |
| **Kafka/event-driven** | exactly-once, outbox, schema registry, rebalances | both Russia (43% of vacancies) and abroad (21%) |
| **PostgreSQL** | query plans, locks, replication, partitioning | universal: 43% RU / 44% abroad |
| **gRPC/protobuf** | streaming, interceptors, contract backward-compat | Russia (29%), platforms/infra |
| **English + distributed systems** | interviews in English, CAP/consistency, idempotency | abroad only; without it the market is closed |
| **Cloud (AWS)** | IAM, EKS, S3, queues, cost-awareness | abroad (58%); in Russia useful for relocation |

**Priority synthesis:**
1. If the goal is **Russia**: concurrency + PostgreSQL + Kafka + highload profiling + ClickHouse. That is enough for
   250–350k ₽; beyond that — platform/Kubernetes or the fintech domain.
2. If the goal is **abroad**: Kubernetes + AWS + observability + Terraform + English B2. Go knowledge is the entry ticket,
   the differentiator is cloud-native infrastructure and the ability to own a service in production (on-call, SLO).
3. The **universal core** that pays off in both markets: goroutines/context, PostgreSQL, Kafka, Docker/K8s,
   tests, reading someone else's code. That is 80% of the requirements in both samples.

---

## 6. Sources

**Russia**
- Habr Career, search and catalog: https://career.habr.com/vacancies?q=golang&type=all · https://career.habr.com/vacancies/go_razrabotchik
- Habr Career, salary calculator: https://career.habr.com/salaries (snapshot 04.12.2026)
- Vacancies: [Ozon](https://career.habr.com/vacancies/1000167228) · [Cloud.ru CNAPP](https://career.habr.com/vacancies/1000167179) · [BUREAU 1440](https://career.habr.com/vacancies/1000166881) · [Yandex LLM](https://career.habr.com/vacancies/1000161457) · [RWB](https://career.habr.com/vacancies/1000170103)
- hh.ru (mirror): https://odintsovo.hh.ru/search/vacancy?text=golang · https://odintsovo.hh.ru/search/vacancy?text=golang&only_with_salary=true
- Trudvsem (government portal, extra check): https://opendata.trudvsem.ru/api/v1/vacancies?text=golang — 10 vacancies

**Abroad**
- LinkedIn Jobs: https://www.linkedin.com/jobs/search?keywords=Golang (9,000+ vacancies, snapshot 04.12.2026)
- Examples: [SumUp Berlin](https://de.linkedin.com/jobs/view/senior-backend-engineer-golang-business-account-at-sumup-4495712036) · [Cloudflare Go/Rust](https://www.linkedin.com/jobs/view/senior-software-engineer-network-connectivity-go-rust-at-cloudflare-4477392613) · [Mastercard](https://www.linkedin.com/jobs/view/senior-software-engineer-at-mastercard-4477006887) · [Salesforce](https://www.linkedin.com/jobs/view/senior-performance-engineer-at-salesforce-4480303139)
- golangprojects.com: https://golangprojects.com/
- HN "Who is hiring?" (December 2026): https://news.ycombinator.com/item?id=50716606
- Jobicy (remote, tag golang): https://jobicy.com/api/v2/remote-jobs?tag=golang

**Surveys**
- Go Developer Survey 2025 (published 21.01.2026): https://go.dev/blog/survey2025
  — 91% are satisfied with Go; top cases: CLI and API services; deployment: Linux/containers 96%, AWS 46%, GCP 26%.
- Stack Overflow Developer Survey 2025: https://survey.stackoverflow.co/2025/technology
  — Go: 16.4% use it, 19.4% want to, 56.5% "admired".

**Unavailable (recorded as a limitation):** Indeed, Wellfound, Djinni, DOU.ua, getmatch.ru, Telegram channels, api.hh.ru.

---

## 7. How to update the snapshot

1. Record the date and method at the top of the file; do not mix old and new data.
2. Repeat the queries: hh.ru (region RU), Habr Career, LinkedIn (guest search), golangprojects.com,
   HN "Who is hiring?".
3. Count tags over saved pages, not "by eye"; keep the sample.
4. Separate fact (a vacancy quote) from synthesis; mark "synthesis".
5. Update `reference/market.html` with the `python3 scripts/build_theory.py` command and check the links.
6. If the sample is small (n < 20), do not draw strong conclusions about the market.
