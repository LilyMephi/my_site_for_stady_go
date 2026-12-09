# AI-WORKFLOW: скиллы, промпт и проверяемые примеры

**Дата:** 09.12.2026
**Область:** работа ИИ-агента над теорией `projects/*/PROJECT.md`, HTML-слоем, research-заметками и
проверяемыми примерами кода.
**Статус:** рабочий контракт. Дополняет [`STYLE-GUIDE.md`](./STYLE-GUIDE.md) и [`DOC-AUDIT.md`](./DOC-AUDIT.md).

---

## 1. Назначение

Этот документ отвечает на три вопроса:

1. какие скиллы доступны агенту и какие из них реально нужны в этом репозитории;
2. какой промпт давать агенту, чтобы он не «улучшал» текст наугад;
3. как добавлять примеры кода, чтобы они были не иллюстрацией, а проверяемым артефактом.

Правило: **скилл — не ритуал.** Если задача решается чтением `STYLE-GUIDE.md` и запуском проверок,
скилл не нужен. Скилл подключается, когда он меняет качество решения: даёт метод, критерии или
первоисточники.

---

## 2. Инвентаризация скиллов

В каталоге около 105 скиллов. Большая часть — ML-обучение, инференс, квантизация, робототехника и
научные статьи; для курса по Go они не нужны. Ниже — полная карта по группам и вердикт для этого
репозитория.

### 2.1. Ядро: использовать регулярно

| Скилл | Что даёт | Когда вызывать | Вердикт |
|---|---|---|---|
| `research` | Сбор фактов из первоисточников в Markdown-заметку | Новая тема, спорное утверждение, фактчек версий и API | **Ядро** |
| `research-paper-writing` | Структура раздела, claim-evidence, читаемость | Переписывание §3 теории, аудит аргументации | **Ядро** |
| `karpathy-guidelines` | Минимальные хирургические правки, явные допущения, проверяемые критерии | Любая правка кода/документа | **Ядро** |
| `opencode` | Устройство OpenCode, сессии, конфиг, инструменты, отладка харнесса | Сломался инструмент или непонятно поведение агента | Точечно |
| `build-website` | UX, адаптивность, доступность, производительность, SEO | Правки `lessons/*.html`, `reference/*.html`, `assets/course.css` | Точечно |
| `grilling` | Жёсткая проверка плана и решений | Перед крупным rewrite или сменой архитектуры курса | Точечно |

### 2.2. Research и методология: подключать по задаче

| Скилл | Когда полезен | Вердикт |
|---|---|---|
| `brainstorming-research-ideas` | Выбор нового проекта или темы для курса | Редко |
| `creative-thinking-for-research` | Поиск неочевидного угла, если тема «выгорела» | Редко |
| `0-autoresearch-skill` | Многоитерационный автономный research-loop | Не для одной правки |
| `compiler` | Сборка ARA-артефакта из PDF/репозитория/логов | Только если нужен ARA |
| `research-manager` | Провенанс research-сессии | Только для ARA-процесса |
| `rigor-reviewer` | Эпистемическая рецензия ARA | Только для ARA-процесса |
| `report` | Сообщить о баге OpenCode через `gh` | Только при баге инструмента |
| `academic-plotting` | Графики для ML-статьи | Не нужен |
| `ml-paper-writing` | Статья на ML-конференцию | Не нужен |
| `systems-paper-writing` | Статья на OSDI/SOSP/ASPLOS | Не нужен |
| `presenting-conference-talks` | Слайды и доклад по статье | Не нужен |

### 2.3. RAG/LLM: только как research-база для проекта 08

Курс пишет теорию и Go-код, а не Python-пайплайн. Эти скиллы полезны, чтобы проверить факты и
trade-offs, но не чтобы добавлять зависимости в проект.

| Скилл | Что проверить в проекте 08 |
|---|---|
| `sentence-transformers` | Выбор embedding-модели, нормализация, batch |
| `huggingface-tokenizers`, `sentencepiece` | Токены vs руны, бюджет контекста, chunk overlap |
| `lm-evaluation-harness`, `nemo-evaluator`, `bigcode-evaluation-harness` | Метрики и воспроизводимость eval |
| `faiss`, `qdrant`, `pinecone`, `chroma` | Сравнение ANN-индексов и фильтрации |
| `langchain`, `llamaindex`, `dspy` | Паттерны pipeline и eval, не runtime курса |
| `guidance`, `outlines`, `instructor` | Структурированный вывод и валидация |
| `langsmith`, `phoenix` | Трейсинг RAG и eval |
| `prompt-guard`, `llamaguard`, `nemo-guardrails`, `constitutional-ai` | Prompt injection и guardrails |
| `whisper` | Аудио-ingestion и транскрипты |
| `clip`, `blip-2`, `llava`, `segment-anything`, `stable-diffusion`, `audiocraft` | Мультимодальность, только обзор |

### 2.4. Не используются

Эти группы не нужны для Go-курса; держим их в каталоге, но не подключаем:

- **Обучение и fine-tuning:** `axolotl`, `llama-factory`, `unsloth`, `peft`, `trl-fine-tuning`,
  `simpo`, `grpo-rl-training`, `verl`, `openrlhf`, `slime`, `miles`, `torchtitan`, `megatron-core`,
  `deepspeed`, `accelerate`, `pytorch-lightning`, `pytorch-fsdp2`, `ray-train`, `ray-data`,
  `skypilot`, `modal`, `lambda-labs`, `ml-training-recipes`, `nemo-curator`, `moe-training`,
  `knowledge-distillation`, `model-merging`, `model-pruning`, `torchforge`.
- **Инференс и квантизация:** `vllm`, `sglang`, `tensorrt-llm`, `llama-cpp`, `gguf`, `awq`, `gptq`,
  `hqq`, `bitsandbytes`, `flash-attention`, `long-context`, `speculative-decoding`.
- **Трекинг:** `mlflow`, `weights-and-biases`, `swanlab`, `tensorboard`.
- **Интерпретируемость и архитектуры:** `transformer-lens`, `nnsight`, `saelens`, `pyvene`, `mamba`,
  `rwkv`, `nanogpt`, `litgpt`.
- **Робототехника:** `openpi`, `cosmos-policy`, `openvla-oft`.
- **Агенты:** `autogpt`, `crewai`, `a-evolve`.

### 2.5. Пробелы каталога

1. **Нет Go-скилла.** Ни один скилл не знает идиомы Go, `context`, `pgx`, Kafka или gRPC. Поэтому
   факты берём из `reference/research/` и первоисточников, а не из «памяти модели».
2. **`teach` больше не в каталоге.** `DOC-AUDIT.md` ссылался на него; заменяем связкой
   `research` + `STYLE-GUIDE.md`.
3. **Нет скилла для docs-CI и проверки примеров.** Поэтому появился
   [`scripts/check_go_examples.py`](../scripts/check_go_examples.py) и контракт из §5.
4. **Нет отдельного technical-writing-скилла.** `research-paper-writing` покрывает структуру и
   claim-evidence; языковую политику задаёт `STYLE-GUIDE.md`.

---

## 3. Матрица «задача → скиллы»

| Задача | Скиллы | Обязательная проверка |
|---|---|---|
| Новая тема в §3 | `research` → `research-paper-writing` → `karpathy-guidelines` | `build_theory.py`, `check_links.py` |
| Фактчек версии/API | `research` | Ссылка на первоисточник + `CONTENT-AUDIT.md` |
| Переписать раздел | `research-paper-writing`, `karpathy-guidelines` | `build_theory.py`, `check_reading_time` |
| Добавить пример кода | `karpathy-guidelines` | `check_go_examples.py` + `go build`/`go test` |
| Поправить HTML/CSS сайта | `build-website`, `opencode` (при необходимости) | `check_links.py`, `node --check` |
| Спроектировать новый проект | `grilling`, `brainstorming-research-ideas` | Проверка на рынке: `go_middle_market.md` |
| Разобрать инцидент инструмента | `opencode` → `report` | Воспроизводимый шаг + версия |
| RAG-тема проекта 08 | `research` + профильный RAG-скилл из §2.3 | Первоисточник, не блог |

---

## 4. Готовый промпт

Скопируйте блок целиком и замените `<...>`. Промпт уже содержит скиллы, ограничения и критерии
готовности; не добавляйте «сделай красиво» без проверяемого результата.

```text
Ты — технический писатель и Go-разработчик, который ведёт курс Middle Go.
Репозиторий: /home/chernikova/go_project.
Канонический источник теории — projects/<id>/PROJECT.md §3; theory.html и plan.html генерируются.

Загрузи скиллы (в этом порядке):
1. research — собери первоисточники и проверь факты.
2. research-paper-writing — структура раздела и claim-evidence.
3. karpathy-guidelines — минимальные правки и проверяемые критерии.

Задача: <что именно изменить и в каких файлах>.
Контекст: читатель — C++-разработчик, переходящий на Go; уровень — middle.

Обязательные правила:
- Русский учебный текст; английский код, имена, термины, команды, коммиты.
- Следуй docs/STYLE-GUIDE.md: mental model → механика → worked example → failure modes →
  trade-offs → «Проверь себя» → источники.
- Новый термин сначала в GLOSSARY.md, потом в тексте.
- Не выдумывай API, версии и цифры. Спорное — в reference/research/ с пометкой «не подтверждено».
- Не переписывай соседние разделы «заодно». Одна задача — один дифф.
- Пример кода — частичная реализация или минимальный usage, не полный проект.
- Проверяемый пример: полный package main, только stdlib, первая строка
  // verified: go build  или  // verified: go test.
- Если примеру нужны pgx/kgo/grpc/controller-runtime, оставь его как фрагмент без маркера
  и объясни, почему он не компилируется отдельно.

Проверка (выполнить и показать результат):
python3 scripts/check_go_examples.py
python3 scripts/build_theory.py
python3 scripts/build_glossary.py        # если менял GLOSSARY.md
python3 scripts/build_progress.py        # если менял §4
python3 scripts/build_reading_time.py
python3 scripts/check_links.py
python3 scripts/check_lessons.py
node --check assets/*.js

Готово, когда:
- все команды выше зелёные;
- theory.html/plan.html пересобраны и идемпотентны;
- у каждого нового факта есть ссылка на первоисточник;
- у каждого нового примера есть контекст, ожидаемый результат и маркер проверки;
- в отчёте перечислены файлы, проверки и остаточные риски.
```

---

## 5. Контракт проверяемых примеров

### 5.1. Маркеры

Маркер ставится первой строкой внутри fence:

| Маркер | Что означает | Что делает скрипт |
|---|---|---|
| `// verified: go build` | Полный `package main`, только stdlib | `go build` + `go vet` в изолированном модуле |
| `// verified: go test` | Полный тест/бенчмарк `package main` | `go test -run . -bench . -benchtime=1x` |

Пример без маркера — учебный фрагмент. Он может ссылаться на `srv`, `mux`, `certStore` из
окружения и не обязан компилироваться отдельно.

### 5.2. Правила

1. Полный файл: `package main`, все imports, все типы. Никаких «достающих» переменных.
2. Только стандартная библиотека. `GOPROXY=off` — пример с внешним пакетом упадёт.
3. `func main() {}` в конце для `go build`; для `go test` — тест или бенчмарк.
4. Пример показывает **один нюанс**, а не весь проект: 20–70 строк.
5. Рядом — что делает пример, что ожидать и почему это важно.
6. Не маркируйте фрагмент, который зависит от `pgx`, `kgo`, `grpc` или `controller-runtime`:
   он останется иллюстрацией, а не ложной гарантией.

### 5.3. Как добавить

```bash
# 1. Вставьте fence в projects/<id>/PROJECT.md §3.
# 2. Проверьте примеры.
python3 scripts/check_go_examples.py

# 3. Пересоберите HTML и метрики.
python3 scripts/build_theory.py
python3 scripts/build_reading_time.py

# 4. Проверьте ссылки и структуру.
python3 scripts/check_links.py
python3 scripts/check_lessons.py
```

Docs-CI выполняет `check_go_examples.py` на каждом push/PR: пример без компиляции не попадёт на сайт.

---

## 6. Definition of Done для ИИ-правки

- [ ] Задача сформулирована как проверяемый результат, а не «улучшить текст».
- [ ] Подключены только нужные скиллы; лишние не вызывались.
- [ ] Факты подтверждены первоисточником или помечены как упрощение/мнение.
- [ ] Термины сверены с `GLOSSARY.md`.
- [ ] Новые примеры компилируются или явно помечены как фрагменты.
- [ ] `theory.html` и `plan.html` пересобраны; `--check` идемпотентен.
- [ ] `check_links.py`, `check_lessons.py`, `check_go_examples.py` зелёные.
- [ ] В отчёте — что изменено, чем проверено, что осталось рискованным.

---

## 7. Связанные документы

- [STYLE-GUIDE](./STYLE-GUIDE.md) — контракт раздела теории и язык.
- [DOC-AUDIT](./DOC-AUDIT.md) — метрики, пробелы и бэклог.
- [CONTENT-AUDIT](../CONTENT-AUDIT.md) — история фактических исправлений.
- [INDEX](./INDEX.md) — карта документации.
- [RESOURCES](../RESOURCES.md) — первоисточники и сообщества.
- [Research notes](../reference/research/index.md) — доказательная база.
- [check_go_examples.py](../scripts/check_go_examples.py) — проверка примеров.
