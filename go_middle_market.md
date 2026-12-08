# Middle Go-разработчик: рынок вакансий (РФ и зарубеж)

> **Срез:** 04.12.2026. Это снимок, а не live-данные: вакансии живут 2–6 недель, вилки меняются.
> Перед использованием в резюме или выборе проекта проверьте дату и обновите по инструкции в конце.

**Дата сбора:** 4 декабря 2026.
**Метод:** прямые запросы к страницам вакансий и к публичным JSON-эндпоинтам (hh.ru, Хабр Карьера, LinkedIn Jobs,
golangprojects.com, HN Firebase API, Jobicy), плюс первичные опросы (Go Developer Survey 2025, Stack Overflow Survey 2025).
Тексты вакансий читались целиком, теги и вилки считались скриптом по сохранённым страницам.

**Ограничения (важно):**
- hh.ru отдаёт поиск через региональное зеркало (`odintsovo.hh.ru`), официальный API (`api.hh.ru`) — 403 без токена.
- LinkedIn — только гостевой поиск/страницы вакансий; это **смещённая выборка** (поиск по слову «Golang», ЕС/США, топ-48 страниц).
- Заблокированы/недоступны: Indeed (403), Wellfound (403), Djinni (0 байт), DOU.ua (TLS), getmatch.ru (Yandex Captcha), Telegram-каналы (timeout).
- Вилки в вакансиях — то, что написал работодатель; часть сумм «gross», часть «на руки». Всё, что не является цитатой вакансии/отчёта, помечено как **синтез**.
- Вакансии живут 2–6 недель: цифры — срез на 4 декабря 2026.

---

## 1. Рынок РФ

### 1.1. Объём предложения (факт)

| Метрика | Значение | Источник |
|---|---|---|
| hh.ru, запрос `golang`, без фильтра региона (РФ + KZ/BY) | **254** вакансии | [hh.ru поиск](https://odintsovo.hh.ru/search/vacancy?text=golang) |
| hh.ru, запрос `go разработчик`, регион РФ | **335** вакансий | [hh.ru поиск](https://odintsovo.hh.ru/search/vacancy?text=go+%D1%80%D0%B0%D0%B7%D1%80%D0%B0%D0%B1%D0%BE%D1%82%D1%87%D0%B8%D0%BA&area=113) |
| hh.ru, из них с указанной зарплатой | **52** (~20%) | [hh.ru, only_with_salary](https://odintsovo.hh.ru/search/vacancy?text=golang&only_with_salary=true) |
| hh.ru, «Middle» (опыт 1–3 года) + зарплата | **4** | [hh.ru, фильтр опыта](https://odintsovo.hh.ru/search/vacancy?text=golang&experience=between1And3&only_with_salary=true) |
| Хабр Карьера, каталог «Go разработчик» | **14** вакансий | [career.habr.com/vacancies/go_razrabotchik](https://career.habr.com/vacancies/go_razrabotchik) |
| Хабр Карьера, всего вакансий на сайте / откликов на вакансию | 1 901 / в среднем 27 | [там же, футер](https://career.habr.com/vacancies/go_razrabotchik) |

Вывод: на hh.ru «Middle» почти не маркируют — уровень определяется опытом «от 2–3 лет», а зарплату публикуют
лишь в каждой пятой вакансии. Хабр Карьера, наоборот, размечает уровень (Junior/Middle/Senior/Lead) и даёт
прогноз вилки даже там, где зарплата не указана.

### 1.2. Зарплаты: явно указанные в вакансиях (факт, срез 27.11–04.12.2026)

| Компания / вакансия | Уровень | Вилка | Ссылка |
|---|---|---|---|
| Ozon Tech, Go-разработчик (Товародвижение) | Middle | от 365 000 ₽ | [Habr](https://career.habr.com/vacancies/1000167228) |
| Вин Ин, Go-разработчик | Middle/Middle+ | 300 000 ₽ | [hh.ru](https://odintsovo.hh.ru/search/vacancy?text=golang&only_with_salary=true) |
| Нетопия, Golang-разработчик | н/д (опыт 1–3) | 200 000–250 000 ₽ | [hh.ru](https://odintsovo.hh.ru/search/vacancy?text=golang&only_with_salary=true) |
| evrone.ru, Middle/Middle+ Golang | Middle+ | от 150 000 ₽ | [hh.ru](https://odintsovo.hh.ru/search/vacancy?text=golang&only_with_salary=true) |
| ТранснавиСофт, Backend (Go, PostgreSQL, ClickHouse) | Senior | 220 000 ₽ | [hh.ru](https://odintsovo.hh.ru/search/vacancy?text=golang&only_with_salary=true) |
| Live Typing, Senior Golang | Senior | 220 000–280 000 ₽ | [hh.ru](https://odintsovo.hh.ru/search/vacancy?text=golang&only_with_salary=true) |
| Единый Агрегатор Торговли, Senior Golang | Senior | 300 000–350 000 ₽ | [hh.ru](https://odintsovo.hh.ru/search/vacancy?text=golang&only_with_salary=true) |
| SearchInform, Senior Golang (3 города) | Senior | 350 000–450 000 ₽ | [hh.ru](https://odintsovo.hh.ru/search/vacancy?text=golang&only_with_salary=true) |
| САЛАИР, Senior Golang (Backend) | Senior | 400 000 ₽ | [hh.ru](https://odintsovo.hh.ru/search/vacancy?text=golang&only_with_salary=true) |
| Клируэй, Tech Lead Go (PKI, TLS/ГОСТ) | Lead | 350 000–450 000 ₽ | [hh.ru](https://odintsovo.hh.ru/search/vacancy?text=golang&only_with_salary=true) |
| ITK academy, Junior Go | Junior | 75 000–125 000 ₽ | [Habr](https://career.habr.com/vacancies/1000168365) |

**Прогноз вилки от Хабр Карьеры** (для вакансий без зарплаты; методика — «зарплатный калькулятор» сервиса):

| Вакансия | Прогноз | Ссылка |
|---|---|---|
| Cloud.ru, Middle/Senior Golang (CNAPP) | 234 000 – 380 000 ₽ | [Habr](https://career.habr.com/vacancies/1000167179) |
| Яндекс, Go в LLM-проекты (Senior) | 348 000 – 461 000 ₽ | [Habr](https://career.habr.com/vacancies/1000161457) |
| RWB, Golang в Рекламную платформу (Senior) | 350 000 – 468 000 ₽ | [Habr](https://career.habr.com/vacancies/1000170103) |
| Senior Go в антифрод | 379 000 – 562 000 ₽ | [Habr](https://career.habr.com/vacancies/1000169722) |

Для контекста (факт, [калькулятор Хабр Карьеры](https://career.habr.com/salaries), срез 04.12.2026, все IT-специальности):
медиана **Middle — 166 666 ₽** (n = 18 692 анкеты), **Senior — 281 666 ₽** (n = 9 964), по всем IT — 180 833 ₽ (n = 42 689).

**Синтез:** по совокупности 11 явных вилок и 4 прогнозов, ориентир для **Middle Go в РФ — 200 000–350 000 ₽/мес**,
типичный центр 250–300 тыс. Гораздо выше платят продуктовые компании e-com/финтеха и «инфраструктурные» роли
(Kubernetes, PKI, платформа), ниже — аутсорс/интеграторы и роли «Go + PHP/Laravel».

### 1.3. Что требуют (факт: 14 вакансий каталога «Go разработчик», теги)

| Тег | Доля |
|---|---|
| Golang | 14/14 |
| PostgreSQL | 6/14 (43%) |
| Apache Kafka | 6/14 (43%) |
| Docker | 4/14 (29%) |
| gRPC | 4/14 (29%) |
| Kubernetes | 3/14 (21%) |
| ClickHouse | 3/14 (21%) |
| Redis / Elasticsearch | по 2/14 (14%) |
| «Высоконагруженные системы» | 2/14 (14%) |
| Prometheus / Grafana | по 1/14 (7%) |

Более широкая выборка (25 карточек по запросу «go», включая смежные роли) даёт ту же картину: PostgreSQL 36%,
Kafka 32%, Kubernetes 28%, gRPC 24%, Docker 24%, CI/CD 16%.

Типичные формулировки обязанностей (цитаты):
- Ozon: «развивать существующие сервисы, повышать их **отказоустойчивость и выдерживаемые нагрузки**», стек —
  «Go, PostgreSQL, Elasticsearch, ClickHouse, Redis, Kafka, Prometheus, Grafana, Graylog, GitLab CI/CD, Docker, Kubernetes» ([вакансия](https://career.habr.com/vacancies/1000167228)).
- Cloud.ru (CNAPP): «опыт разработки на Golang продуктов… которые разворачиваются в **Kubernetes**», «практический опыт
  с **gRPC**», «понимание подходов к **наблюдаемости**: метрики, логи, трейсы», «уверенное владение Linux» ([вакансия](https://career.habr.com/vacancies/1000167179)).
- БЮРО 1440 (PaaS): «Go от 2 лет, опыт от 5 лет», «**распределённые системы** (микросервисы, service discovery)»,
  «Postgres, Kafka, Docker, Kubernetes, gRPC + protobuf», «балансировщики и rate-limiter'ы» ([вакансия](https://career.habr.com/vacancies/1000166881)).
- Яндекс (LLM B2B): Go как основной язык + Python, RAG/векторный поиск, «знание реляционных БД» ([вакансия](https://career.habr.com/vacancies/1000161457)).

Отдельная ветка РФ-рынка — **импортозамещение и инфраструктура**: вакансии с «Astra Linux», «TLS/ГОСТ», PKI,
«Гарда», НАМИ, Ред Софт, Базис. Там Go соседствует с C/C++ и системным Linux, а не с облаком.

Английский язык в выборке указан **1 раз из 25** — для РФ он почти не является фильтром.

---

## 2. Зарубежный рынок

### 2.1. Объём и структура (факт)

- LinkedIn, счётчик по слову «Golang» — **9 000+ вакансий** глобально ([поиск](https://www.linkedin.com/jobs/search?keywords=Golang)).
- В выборке 48 уникальных вакансий (ЕС + США, гостевые страницы LinkedIn): **31 из 48 — Senior/Staff/Lead в заголовке,
  0 — Middle/Junior**. Синiority-перекос — главное отличие от РФ.
- golangprojects.com (нишевая Go-доска, живёт с 2014): 10–15 активных объявлений, у части — прямая вилка в USD ([все вакансии](https://golangprojects.com/)).

### 2.2. Зарплаты (факт, опубликованные вилки)

**США, годовой base (LinkedIn, ноябрь–декабрь 2026):**

| Компания / роль | Вилка | Ссылка |
|---|---|---|
| Tata Consultancy Services, Senior GoLang Programmer (Mason, OH) | $95 000 – 145 000 | [LinkedIn](https://www.linkedin.com/jobs/view/senior-golang-programmer-at-tata-consultancy-services-4453262246) |
| Shipt, Senior Engineer, Core Services (Minneapolis) | $95 800 – 119 000 | [LinkedIn](https://www.linkedin.com/jobs/view/senior-engineer-core-services-backend-at-shipt-4483315073) |
| Mastercard, Senior SWE (O'Fallon, MO) | $115 000 – 184 000 | [LinkedIn](https://www.linkedin.com/jobs/view/senior-software-engineer-at-mastercard-4477006887) |
| NBCUniversal, Sr. SWE (NYC) | $120 000 – 170 000 | [LinkedIn](https://www.linkedin.com/jobs/view/sr-software-engineer-at-nbcuniversal-4492708624) |
| CrowdStrike, Backend Engineer III (NG-SIEM) | $120 000 – 185 000 | [LinkedIn](https://www.linkedin.com/jobs/view/backend-engineer-iii-data-onboarding-ng-siem-hybrid-at-crowdstrike-4487181593) |
| Cloudera, Senior Backend (San Jose) | $152 000 – 190 000 | [LinkedIn](https://www.linkedin.com/jobs/view/senior-backend-engineer-anywhere-cloud-at-cloudera-4496943938) |
| SailPoint, Senior SWE FedRAMP (US remote) | $112 500 – 189 626 | [LinkedIn](https://www.linkedin.com/jobs/view/senior-software-engineer-fedramp-at-sailpoint-4443383903) |
| Salesforce, Senior Performance Engineer (NY/Boston) | $148 500 – 246 000 | [LinkedIn](https://www.linkedin.com/jobs/view/senior-performance-engineer-at-salesforce-4480303139) |
| Compass, Sr SWE AI DevEx (Boca Raton) | $176 000 – 196 100 | [LinkedIn](https://www.linkedin.com/jobs/view/sr-software-engineer-ai-devex-at-compass-4492203073) |
| AT&T, Software Engineer II (Dallas/Denver) — нижняя граница рынка | $70 000 – 116 000 | [LinkedIn](https://www.linkedin.com/jobs/view/software-engineer-ii-location-is-hybrid-in-either-dallas-tx-or-denver-co-at-at-t-4482519936) |

**golangprojects.com (объявления сентябрь–октябрь 2026):** Prenosis, remote US — $120–150k; Brivo, Austin — $180–200k;
Motive, SF — $164–236k; ngrok, SF — $165.5–247.5k; Notion, NYC (Go Lead) — $299–352k ([доска](https://golangprojects.com/)).

**ЕС:** Cloudflare, Senior SWE (Go/Rust), удалённо/ЕС — **€66 000 – 91 000** ([LinkedIn](https://www.linkedin.com/jobs/view/senior-software-engineer-network-connectivity-go-rust-at-cloudflare-4477392613)).
Оговорка: та же вилка продублирована в US-постинге, похоже на глобальный шаблон — считать ориентиром, не фактом по рынку.

**Синтез:** в США «средний» Go-разработчик без senior-грейда получает ~$100–140k, senior — $150–200k, staff/lead в
продуктовых компаниях — $200–350k. В ЕС ориентир для senior — €65–95k (сильно зависит от страны: Германия/Нидерланды
выше, Испания/Португалия/Польша ниже). Прямых «middle»-вилок почти нет: за рубежом Go-роль по умолчанию senior.

### 2.3. Что требуют (факт: 48 уникальных вакансий, доля упоминаний)

| Требование | Доля |
|---|---|
| AWS | 58% |
| Observability (Prometheus/Grafana/OTel) | 58% |
| Kubernetes | 56% |
| CI/CD (GitHub Actions, ArgoCD) | 48% |
| PostgreSQL | 44% |
| GCP | 35% |
| Микросервисы | 29% |
| Azure | 27% |
| Docker | 25% |
| Event-driven / event streaming | 25% |
| Kafka | 21% |
| Redis | 17% |
| Terraform | 15% |
| ClickHouse | 12% |
| gRPC | 6% |

Типичный текст (SumUp, Берлин, Senior Backend Go): «Our tech stack includes **Go, AWS, Kafka, PostgreSQL, Kubernetes**,
supported by a strong **observability** toolchain with Prometheus, Grafana and Honeycomb»; требования — «distributed and
event-driven systems», «Kafka», «AWS + Docker/Kubernetes», «SQL and NoSQL», «CI/CD like GitHub Actions or ArgoCD»
([вакансия](https://de.linkedin.com/jobs/view/senior-backend-engineer-golang-business-account-at-sumup-4495712036)).

Формат работы: в ЕС — гибрид/офис с релокацией (SumUp: «office-first», Берлин), в США — remote/hybrid с вилками по
штату. В HN «Who is hiring» (декабрь 2026) Go чаще идёт как «one of», рядом с Python/Rust, и почти всегда с
«REMOTE (US/Canada only)» или «ONSITE + visa» ([тред](https://news.ycombinator.com/item?id=50716606)).

---

## 3. Общее и различия

**Общее (факт по обеим выборкам):**
- Ядро стека одинаковое: **Go + PostgreSQL + Kafka + Docker + Kubernetes + CI/CD + Linux**.
- Везде просят «распределённые системы», тесты, читаемый код, опыт 2–3+ лет именно на Go.
- Везде Go — язык «инфраструктуры и бэкенда», а не продукта с UI.

**Различия:**

| Аспект | РФ | Зарубеж |
|---|---|---|
| Акцент | highload, отказоустойчивость, «выдерживаемые нагрузки», ClickHouse | cloud-native: AWS, Kubernetes, Terraform, observability |
| Облако | своё/on-prem, Yandex Cloud, VK Cloud, Astra Linux | AWS (58%), GCP (35%), Azure (27%) |
| Наблюдаемость | Prometheus/Grafana как тег у части вакансий | обязательный пункт (58%), OTel, Honeycomb, on-call |
| gRPC/protobuf | 24–29% вакансий, часто явно | 6% в выборке (чаще «REST + protobuf» внутри платформ) |
| Уровни | явно есть Middle, Middle+ | почти только Senior/Staff; middle — редкость |
| Английский | 1 из 25 вакансий | де-факто обязателен (интервью, команда, документация) |
| Формат | удалёнка/гибрид по РФ, офисы в Москве/СПб | релокация + виза либо «remote в своём регионе» |
| Оплата | «на руки», фиксированная вилка в ₽ | base + equity/bonus, вилка зависит от штата/страны |
| Импортозамещение | отдельный крупный сегмент (ГОСТ, PKI, отечественные ОС) | отсутствует |

---

## 4. Краткий список навыков Middle Go

### Must-have
- **Go:** горутины и каналы, `context`, `sync`/`atomic`, обработка ошибок и `errors.Is/As`, интерфейсы и композиция,
  `net/http`, структура проекта, `go mod`, `go test` (table-driven, `httptest`, моки), бенчмарки.
- **SQL/PostgreSQL:** схема, индексы, EXPLAIN, транзакции и уровни изоляции, N+1, миграции.
- **HTTP/REST API:** идемпотентность, коды ответов, валидация, версионирование, таймауты и retry.
- **Docker + базовый Kubernetes:** Dockerfile, образы, pod/deployment/service, configmaps/secrets, ресурсы и probes.
- **Linux и эксплуатация:** логи, `systemctl`, сеть (`ss`, `curl`, `tcpdump`), понимание, что происходит в проде.
- **Git, code review, CI** (GitHub Actions/GitLab CI): сборка, тесты, линтеры (`golangci-lint`).
- **Тестирование:** юнит-тесты как норма, понимание, где нужны интеграционные.

### Strong plus
- **Kafka** (или NATS/RabbitMQ): гарантии доставки, партиции, consumer groups, идемпотентный consumer.
- **gRPC + protobuf**, генерация кода, совместимость контрактов.
- **Observability:** Prometheus-метрики, структурные логи (`slog`), трейсы (OpenTelemetry), дашборды Grafana.
- **Redis**: кэш, TTL, distributed lock, rate limiting.
- **Профилирование и оптимизация:** `pprof` (CPU/heap/block/mutex), escape analysis, аллокации, `GOMEMLIMIT`.
- **Внутренности Go:** планировщик GMP, работа GC, устройство map/slice, `sync.Pool`, утечки горутин.
- **ClickHouse / Elasticsearch** — типично для РФ-продуктов с аналитикой.
- **Английский B2+** — обязателен для зарубежного рынка.

### Niche (высокая цена, узкий спрос)
- **Платформенная разработка:** операторы/CRD, controller-runtime, service mesh, написание собственных контроллеров.
- **Сетевой/системный Go:** eBPF, netlink, TLS/PKI, ГОСТ-криптография (РФ), высоконагруженные прокси.
- **IaC:** Terraform-провайдеры, Ansible.
- **Финансовый домен:** биллинг, антифрод, платёжные шлюзы, идемпотентность денежных операций.
- **AI/LLM-интеграции:** RAG, векторные БД (YDB/ClickHouse), пайплайны инференса — растущий сегмент и в РФ, и за рубежом.

---

## 5. Куда углубляться

| Направление | Что конкретно | Кому платит |
|---|---|---|
| **Concurrency internals** | GMP-планировщик, `context`-деревья, `errgroup`, паттерны worker pool/fan-in-fan-out, поиск утечек | везде; на собеседованиях в РФ спрашивают почти всегда |
| **Профилирование** | `pprof`, benchstat, аллокации, latency-бюджеты | РФ (highload) + зарубеж (performance-роли: Salesforce $148–246k) |
| **Kubernetes глубже** | операторы, Helm, probes, HPA, отладка OOM/ CrashLoop | зарубеж (56% вакансий) и РФ-платформы (Cloud.ru, Базис, Ozon) |
| **Observability** | OTel SDK, трейсинг, SLO/error budget, алерты | зарубеж — почти обязательный пункт (58%); в РФ — плюс |
| **Kafka/event-driven** | exactly-once, outbox, schema registry, ребалансы | и РФ (43% вакансий), и зарубеж (21%) |
| **PostgreSQL** | планы запросов, блокировки, репликация, партиционирование | универсально: 43% РФ / 44% зарубеж |
| **gRPC/protobuf** | стриминг, интерсепторы, backward-compat контрактов | РФ (29%), платформы/инфра |
| **Английский + distributed systems** | интервью на английском, CAP/консистентность, идемпотентность | только зарубеж; без этого рынок закрыт |
| **Cloud (AWS)** | IAM, EKS, S3, очереди, cost-awareness | зарубеж (58%); в РФ полезно для релокации |

**Синтез по приоритетам:**
1. Если цель — **РФ**: concurrency + PostgreSQL + Kafka + highload-профилирование + ClickHouse. Этого достаточно для
   250–350 тыс. ₽; дальше — платформа/Kubernetes или финтех-домен.
2. Если цель — **зарубеж**: Kubernetes + AWS + observability + Terraform + английский B2. Go-знание — входной билет,
   дифференциатор — cloud-native инфраструктура и умение владеть сервисом в проде (on-call, SLO).
3. **Универсальное ядро**, которое окупается на обоих рынках: горутины/context, PostgreSQL, Kafka, Docker/K8s,
   тесты, чтение чужого кода. Это 80% требований в обеих выборках.

---

## 6. Источники

**РФ**
- Хабр Карьера, поиск и каталог: https://career.habr.com/vacancies?q=golang&type=all · https://career.habr.com/vacancies/go_razrabotchik
- Хабр Карьера, калькулятор зарплат: https://career.habr.com/salaries (срез 04.12.2026)
- Вакансии: [Ozon](https://career.habr.com/vacancies/1000167228) · [Cloud.ru CNAPP](https://career.habr.com/vacancies/1000167179) · [БЮРО 1440](https://career.habr.com/vacancies/1000166881) · [Яндекс LLM](https://career.habr.com/vacancies/1000161457) · [RWB](https://career.habr.com/vacancies/1000170103)
- hh.ru (зеркало): https://odintsovo.hh.ru/search/vacancy?text=golang · https://odintsovo.hh.ru/search/vacancy?text=golang&only_with_salary=true
- Трудвсем (госпортал, доп. проверка): https://opendata.trudvsem.ru/api/v1/vacancies?text=golang — 10 вакансий

**Зарубеж**
- LinkedIn Jobs: https://www.linkedin.com/jobs/search?keywords=Golang (9 000+ вакансий, срез 04.12.2026)
- Примеры: [SumUp Berlin](https://de.linkedin.com/jobs/view/senior-backend-engineer-golang-business-account-at-sumup-4495712036) · [Cloudflare Go/Rust](https://www.linkedin.com/jobs/view/senior-software-engineer-network-connectivity-go-rust-at-cloudflare-4477392613) · [Mastercard](https://www.linkedin.com/jobs/view/senior-software-engineer-at-mastercard-4477006887) · [Salesforce](https://www.linkedin.com/jobs/view/senior-performance-engineer-at-salesforce-4480303139)
- golangprojects.com: https://golangprojects.com/
- HN «Who is hiring?» (декабрь 2026): https://news.ycombinator.com/item?id=50716606
- Jobicy (remote, тег golang): https://jobicy.com/api/v2/remote-jobs?tag=golang

**Опросы**
- Go Developer Survey 2025 (опубликован 21.01.2026): https://go.dev/blog/survey2025
  — 91% удовлетворены Go; топ-кейсы: CLI и API-сервисы; деплой: Linux/контейнеры 96%, AWS 46%, GCP 26%.
- Stack Overflow Developer Survey 2025: https://survey.stackoverflow.co/2025/technology
  — Go: 16.4% используют, 19.4% хотят, 56.5% «admired».

**Недоступно (зафиксировано как ограничение):** Indeed, Wellfound, Djinni, DOU.ua, getmatch.ru, Telegram-каналы, api.hh.ru.

---

## 7. Как обновить срез

1. Зафиксируйте дату и метод в начале файла; не смешивайте старые и новые данные.
2. Повторите запросы: hh.ru (регион РФ), Хабр Карьера, LinkedIn (гостевой поиск), golangprojects.com,
   HN «Who is hiring?».
3. Считайте теги по сохранённым страницам, а не «на глаз»; храните выборку.
4. Отделяйте факт (цитата вакансии) от синтеза; помечайте «синтез».
5. Обновите `reference/market.html` командой `python3 scripts/build_theory.py` и проверьте ссылки.
6. Если выборка маленькая (n < 20), не делайте сильных выводов о рынке.
