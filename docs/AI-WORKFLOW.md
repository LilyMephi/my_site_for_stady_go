# AI-WORKFLOW: Skills, Prompt, and Verified Examples

**Date:** 09.12.2026
**Scope:** an AI agent's work on the theory in `projects/*/PROJECT.md`, the HTML layer, research notes, and
verified code examples.
**Status:** working contract. Complements [`STYLE-GUIDE.md`](./STYLE-GUIDE.md) and [`DOC-AUDIT.md`](./DOC-AUDIT.md).

---

## 1. Purpose

This document answers three questions:

1. which skills are available to the agent and which of them are actually needed in this repository;
2. which prompt to give the agent so it doesn't "improve" the text at random;
3. how to add code examples so they are a verified artifact rather than an illustration.

Rule: **a skill is not a ritual.** If the task can be solved by reading `STYLE-GUIDE.md` and running checks,
a skill is not needed. A skill is applied when it changes the quality of the decision: it provides a method,
criteria, or primary sources.

---

## 2. Skill Inventory

The catalog contains about 105 skills. Most are ML training, inference, quantization, robotics, and
academic papers; they are not needed for a Go course. Below is the full map by group and the verdict for this
repository.

### 2.1. Core: Use Regularly

| Skill | What It Provides | When to Invoke | Verdict |
|---|---|---|---|
| `research` | Collecting facts from primary sources into a Markdown note | New topic, controversial claim, fact-checking versions and APIs | **Core** |
| `research-paper-writing` | Section structure, claim-evidence, readability | Rewriting §3 theory, auditing argumentation | **Core** |
| `karpathy-guidelines` | Minimal surgical edits, explicit assumptions, verifiable criteria | Any code/doc edit | **Core** |
| `opencode` | OpenCode internals, sessions, config, tools, harness debugging | A tool broke or agent behavior is unclear | Targeted |
| `build-website` | UX, responsiveness, accessibility, performance, SEO | Edits to `lessons/*.html`, `reference/*.html`, `assets/course.css` | Targeted |
| `grilling` | Rigorous review of a plan and decisions | Before a major rewrite or a change to the course architecture | Targeted |

### 2.2. Research and Methodology: Apply as Needed

| Skill | When It Is Useful | Verdict |
|---|---|---|
| `brainstorming-research-ideas` | Choosing a new project or topic for the course | Rarely |
| `creative-thinking-for-research` | Finding a non-obvious angle when a topic is "worn out" | Rarely |
| `0-autoresearch-skill` | Multi-iteration autonomous research loop | Not for a single edit |
| `compiler` | Building an ARA artifact from a PDF/repository/logs | Only if ARA is needed |
| `research-manager` | Provenance of a research session | Only for the ARA process |
| `rigor-reviewer` | Epistemic review of an ARA | Only for the ARA process |
| `report` | Reporting an OpenCode bug via `gh` | Only on a tool bug |
| `academic-plotting` | Plots for an ML paper | Not needed |
| `ml-paper-writing` | A paper for an ML conference | Not needed |
| `systems-paper-writing` | A paper for OSDI/SOSP/ASPLOS | Not needed |
| `presenting-conference-talks` | Slides and a talk about a paper | Not needed |

### 2.3. RAG/LLM: Only as a Research Base for Project 08

The course writes theory and Go code, not a Python pipeline. These skills are useful for verifying facts and
trade-offs, not for adding dependencies to the project.

| Skill | What to Check in Project 08 |
|---|---|
| `sentence-transformers` | Embedding model selection, normalization, batching |
| `huggingface-tokenizers`, `sentencepiece` | Tokens vs runes, context budget, chunk overlap |
| `lm-evaluation-harness`, `nemo-evaluator`, `bigcode-evaluation-harness` | Eval metrics and reproducibility |
| `faiss`, `qdrant`, `pinecone`, `chroma` | Comparing ANN indexes and filtering |
| `langchain`, `llamaindex`, `dspy` | Pipeline and eval patterns, not the course runtime |
| `guidance`, `outlines`, `instructor` | Structured output and validation |
| `langsmith`, `phoenix` | RAG tracing and eval |
| `prompt-guard`, `llamaguard`, `nemo-guardrails`, `constitutional-ai` | Prompt injection and guardrails |
| `whisper` | Audio ingestion and transcripts |
| `clip`, `blip-2`, `llava`, `segment-anything`, `stable-diffusion`, `audiocraft` | Multimodality, overview only |

### 2.4. Not Used

These groups are not needed for a Go course; we keep them in the catalog but don't apply them:

- **Training and fine-tuning:** `axolotl`, `llama-factory`, `unsloth`, `peft`, `trl-fine-tuning`,
  `simpo`, `grpo-rl-training`, `verl`, `openrlhf`, `slime`, `miles`, `torchtitan`, `megatron-core`,
  `deepspeed`, `accelerate`, `pytorch-lightning`, `pytorch-fsdp2`, `ray-train`, `ray-data`,
  `skypilot`, `modal`, `lambda-labs`, `ml-training-recipes`, `nemo-curator`, `moe-training`,
  `knowledge-distillation`, `model-merging`, `model-pruning`, `torchforge`.
- **Inference and quantization:** `vllm`, `sglang`, `tensorrt-llm`, `llama-cpp`, `gguf`, `awq`, `gptq`,
  `hqq`, `bitsandbytes`, `flash-attention`, `long-context`, `speculative-decoding`.
- **Tracking:** `mlflow`, `weights-and-biases`, `swanlab`, `tensorboard`.
- **Interpretability and architectures:** `transformer-lens`, `nnsight`, `saelens`, `pyvene`, `mamba`,
  `rwkv`, `nanogpt`, `litgpt`.
- **Robotics:** `openpi`, `cosmos-policy`, `openvla-oft`.
- **Agents:** `autogpt`, `crewai`, `a-evolve`.

### 2.5. Catalog Gaps

1. **No Go skill.** No skill knows Go idioms, `context`, `pgx`, Kafka, or gRPC. Therefore
   facts come from `reference/research/` and primary sources, not from "model memory".
2. **`teach` is no longer in the catalog.** `DOC-AUDIT.md` referenced it; we replace it with the combination
   `research` + `STYLE-GUIDE.md`.
3. **No skill for docs-CI and example checking.** That's why
   [`scripts/check_go_examples.py`](../scripts/check_go_examples.py) and the contract in §5 exist.
4. **No dedicated technical-writing skill.** `research-paper-writing` covers structure and
   claim-evidence; the language policy is set by `STYLE-GUIDE.md`.

---

## 3. "Task → Skills" Matrix

| Task | Skills | Mandatory Check |
|---|---|---|
| New topic in §3 | `research` → `research-paper-writing` → `karpathy-guidelines` | `build_theory.py`, `check_links.py` |
| Version/API fact-check | `research` | Link to primary source + `CONTENT-AUDIT.md` |
| Rewrite a section | `research-paper-writing`, `karpathy-guidelines` | `build_theory.py`, `check_reading_time` |
| Add a code example | `karpathy-guidelines` | `check_go_examples.py` + `go build`/`go test` |
| Fix site HTML/CSS | `build-website`, `opencode` (if needed) | `check_links.py`, `node --check` |
| Design a new project | `grilling`, `brainstorming-research-ideas` | Market check: `go_middle_market.md` |
| Investigate a tool incident | `opencode` → `report` | Reproducible step + version |
| RAG topic of project 08 | `research` + a relevant RAG skill from §2.3 | Primary source, not a blog |

---

## 4. Ready-to-Use Prompt

Copy the entire block and replace `<...>`. The prompt already contains skills, constraints, and readiness
criteria; don't add "make it pretty" without a verifiable result.

```text
You are a technical writer and Go developer who runs the Middle Go course.
Repository: /home/chernikova/go_project.
The canonical source of theory is projects/<id>/PROJECT.md §3; theory.html and plan.html are generated.

Load the skills (in this order):
1. research — collect primary sources and verify facts.
2. research-paper-writing — section structure and claim-evidence.
3. karpathy-guidelines — minimal edits and verifiable criteria.

Task: <what exactly to change and in which files>.
Context: the reader is a C++ developer moving to Go; level — middle.

Mandatory rules:
- English learning text; English code, names, terms, commands, commits.
- Follow docs/STYLE-GUIDE.md: mental model → mechanics → worked example → failure modes →
  trade-offs → "Check Yourself" → sources.
- A new term goes into GLOSSARY.md first, then into the text.
- Don't invent APIs, versions, or numbers. If something is uncertain, put it in reference/research/ with a "unverified" label.
- Don't rewrite neighboring sections "while you're at it". One task — one diff.
- A code example is a partial implementation or minimal usage, not a full project.
- A verified example: complete package main, only stdlib, first line
  // verified: go build  or  // verified: go test.
- If an example needs pgx/kgo/grpc/controller-runtime, leave it as a snippet without a marker
  and explain why it doesn't compile standalone.

Checks (run and show the output):
python3 scripts/check_go_examples.py
python3 scripts/build_theory.py
python3 scripts/build_glossary.py        # if you changed GLOSSARY.md
python3 scripts/build_progress.py        # if you changed §4
python3 scripts/build_reading_time.py
python3 scripts/check_links.py
python3 scripts/check_lessons.py
node --check assets/*.js

Done when:
- all commands above are green;
- theory.html/plan.html are rebuilt and idempotent;
- every new fact has a link to a primary source;
- every new example has context, an expected result, and a verification marker;
- the report lists the files, checks, and residual risks.
```

---

## 5. Verified Examples Contract

### 5.1. Markers

The marker goes on the first line inside the fence:

| Marker | What It Means | What the Script Does |
|---|---|---|
| `// verified: go build` | Complete `package main`, stdlib only | `go build` + `go vet` in an isolated module |
| `// verified: go test` | Complete test/benchmark `package main` | `go test -run . -bench . -benchtime=1x` |

An example without a marker is a learning snippet. It may reference `srv`, `mux`, `certStore` from
the environment and is not required to compile standalone.

### 5.2. Rules

1. Complete file: `package main`, all imports, all types. No "borrowed" variables.
2. Standard library only. With `GOPROXY=off`, an example with an external package will fail.
3. `func main() {}` at the end for `go build`; for `go test` — a test or benchmark.
4. An example shows **one nuance**, not the whole project: 20–70 lines.
5. Next to it — what the example does, what to expect, and why it matters.
6. Do not mark a snippet that depends on `pgx`, `kgo`, `grpc`, or `controller-runtime`:
   it remains an illustration, not a false guarantee.

### 5.3. How to Add

```bash
# 1. Insert the fence into projects/<id>/PROJECT.md §3.
# 2. Check the examples.
python3 scripts/check_go_examples.py

# 3. Rebuild the HTML and metrics.
python3 scripts/build_theory.py
python3 scripts/build_reading_time.py

# 4. Check links and structure.
python3 scripts/check_links.py
python3 scripts/check_lessons.py
```

Docs-CI runs `check_go_examples.py` on every push/PR: an example that doesn't compile won't reach the site.

---

## 6. Definition of Done for an AI Edit

- [ ] The task is stated as a verifiable result, not "improve the text".
- [ ] Only the necessary skills were applied; no extras were invoked.
- [ ] Facts are substantiated by a primary source or labeled as a simplification/opinion.
- [ ] Terms are checked against `GLOSSARY.md`.
- [ ] New examples compile or are explicitly marked as snippets.
- [ ] `theory.html` and `plan.html` are rebuilt; `--check` is idempotent.
- [ ] `check_links.py`, `check_lessons.py`, `check_go_examples.py` are green.
- [ ] The report covers what changed, how it was verified, what remains risky.

---

## 7. Related Documents

- [STYLE-GUIDE](./STYLE-GUIDE.md) — theory section contract and language.
- [DOC-AUDIT](./DOC-AUDIT.md) — metrics, gaps, and backlog.
- [CONTENT-AUDIT](../CONTENT-AUDIT.md) — history of factual corrections.
- [INDEX](./INDEX.md) — documentation map.
- [RESOURCES](../RESOURCES.md) — primary sources and communities.
- [Research notes](../reference/research/index.md) — evidence base.
- [check_go_examples.py](../scripts/check_go_examples.py) — example verification.
