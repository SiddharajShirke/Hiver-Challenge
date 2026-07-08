# Gen-AI Email Suggested-Response System — Build Plan

## 1. Objective

Build two coupled systems within 100 minutes:
1. A **Gen-AI reply generator** that drafts suggested email replies, protected by input/output guardrails.
2. An **evaluation system** that scores generated replies for accuracy, faithfulness, and quality — with corrective measures targeting zero hallucination.

Orchestration is done with **LangGraph**, exposed via **FastAPI**, using a mixed-provider model strategy (Groq + NVIDIA NIM) to demonstrate multi-provider integration skill.

---

## 2. Model / Provider Allocation

| Slot | Provider | Model (example) | Role |
|---|---|---|---|
| GROQ 1 | Groq | `llama-guard-3-8b` | Input + Output safety guardrail classifier |
| GROQ 2 | Groq | `llama-3.3-70b-versatile` | Main LLM brain — reply generation |
| NVIDIA NIM 1 | NVIDIA NIM | e.g. `meta/llama-3.1-8b-instruct` | Alternate/backup reply generator model |
| NVIDIA NIM 2 | NVIDIA NIM | e.g. `meta/llama-3.1-70b-instruct` | LLM-as-a-Judge — evaluation scorer |

NVIDIA NIM exposes an OpenAI-compatible endpoint (`https://integrate.api.nvidia.com/v1`), so it can be called with the standard `openai` Python client by swapping the `base_url` and `api_key` — no new SDK required.

Design rationale: using two *different* providers for generation vs. judging avoids "self-preference bias," where a model tends to rate its own outputs more favorably — a known failure mode in LLM-as-a-judge setups.

---

## 3. Environment Variables (.env)

```
# Groq
GROQ_API_KEY=your_groq_api_key
GROQ_GUARD_MODEL=llama-guard-3-8b
GROQ_BRAIN_MODEL=llama-3.3-70b-versatile

# NVIDIA NIM
NVIDIA_NIM_API_KEY=your_nvidia_nim_api_key
NVIDIA_NIM_BASE_URL=https://integrate.api.nvidia.com/v1
NIM_GENERATOR_MODEL=meta/llama-3.1-8b-instruct
NIM_JUDGE_MODEL=meta/llama-3.1-70b-instruct

# App
APP_ENV=development
LOG_LEVEL=INFO
MAX_OUTPUT_RETRIES=1
SESSION_MEMORY_BACKEND=in_memory   # in_memory | redis (future)

# Optional (if Redis persistence added later)
REDIS_URL=redis://localhost:6379/0
```

Get keys from: Groq Console (console.groq.com) and NVIDIA Build (build.nvidia.com/settings/api-keys).

---

## 4. Folder Structure

```
email-reply-ai/
├── app/
│   ├── __init__.py
│   ├── main.py                        # FastAPI app entrypoint
│   ├── core/
│   │   ├── config.py                  # pydantic-settings, loads .env
│   │   └── logging.py                 # structured logger
│   ├── schemas/
│   │   ├── email.py                   # EmailInput, SuggestedReply
│   │   ├── guardrail.py               # GuardrailResult
│   │   ├── evaluation.py              # MetricScore, EvaluationReport
│   │   └── graph_state.py             # EmailAgentState (TypedDict)
│   ├── clients/
│   │   ├── groq_client.py             # Groq wrapper (guard + brain)
│   │   └── nim_client.py              # NVIDIA NIM wrapper (generator + judge)
│   ├── guardrails/
│   │   ├── input_sanitizer.py         # deterministic regex/pattern layer (pre-LLM)
│   │   ├── output_sanitizer.py        # deterministic PII/promise redaction (pre-LLM)
│   │   ├── llama_guard_service.py     # Groq Llama Guard calls (input + output gates)
│   │   └── correction_service.py      # builds targeted correction prompts
│   ├── generator/
│   │   ├── prompt_templates.py
│   │   ├── few_shot_loader.py         # loads few_shot_pool.json, category lookup
│   │   └── reply_generator.py         # core generation logic (Groq or NIM)
│   ├── evaluator/
│   │   ├── metrics/
│   │   │   ├── semantic_similarity.py     # embedding cosine similarity
│   │   │   ├── rouge_score.py              # lexical overlap
│   │   │   ├── faithfulness.py             # hallucination / groundedness check
│   │   │   └── llm_judge.py                # NIM judge rubric scorer
│   │   └── evaluation_service.py           # aggregates all metrics -> EvaluationReport
│   ├── graph/
│   │   ├── state.py                    # EmailAgentState definition
│   │   ├── nodes.py                    # all node functions
│   │   ├── edges.py                    # conditional routing functions
│   │   └── email_graph.py              # builds + compiles the StateGraph
│   ├── routers/
│   │   ├── generate.py                 # POST /generate-reply
│   │   └── evaluate.py                 # POST /evaluate, GET /evaluate/report
│   └── data/
│       ├── few_shot_pool.json
│       ├── eval_set.json
│       └── emails_dataset.json
├── tests/
│   ├── test_guardrails.py
│   ├── test_generator.py
│   └── test_evaluator.py
├── scripts/
│   └── run_pipeline.py                 # CLI: runs full pipeline over eval_set.json
├── output/
│   ├── evaluation_report.json
│   └── guardrail_report.json
├── .env.example
├── requirements.txt
└── README.md
```

---

## 5. End-to-End Architecture Diagram

```
                         ┌─────────────────────────────┐
                         │        FastAPI Layer        │
                         │  POST /generate-reply        │
                         │  POST /evaluate               │
                         └───────────────┬──────────────┘
                                         │ invoke(graph, thread_id)
                                         ▼
                         ┌─────────────────────────────┐
                         │      LangGraph StateGraph     │
                         │   (checkpointer = MemorySaver)│
                         └───────────────┬──────────────┘
                                         │
        ┌────────────────────────────────┴───────────────────────────────┐
        │                         GRAPH NODES                              │
        │                                                                  │
        │  [1a] input_sanitizer  →  [1b] llama_guard_input_check (GROQ 1) │
        │              │ safe                    │ unsafe                 │
        │              ▼                         ▼                        │
        │      [2] generate_reply         [flagged_response] → END       │
        │      (GROQ 2 or NIM 1)                                         │
        │              │                                                  │
        │              ▼                                                  │
        │  [3a] output_sanitizer (redact PII / promises)                  │
        │              ▼                                                  │
        │  [3b] llama_guard_output_check (GROQ 1)                         │
        │        │ safe              │ unsafe                            │
        │        ▼                   ▼                                    │
        │      END           [targeted_correction_retry]                 │
        │  (final_reply)             ▼                                    │
        │                   [3b] recheck output guardrail                │
        │                       │ safe        │ unsafe                   │
        │                       ▼              ▼                          │
        │                     END      [constrained_template_rewrite]    │
        │                                       ▼                          │
        │                              [3b] final recheck                │
        │                                │ safe    │ unsafe               │
        │                                ▼          ▼                     │
        │                              END    [generic_fallback] → END   │
        └──────────────────────────────────────────────────────────────┘
                                         │
                         (only replies where eligible_for_evaluation=True)
                                         ▼
                         ┌─────────────────────────────┐
                         │     Evaluation Pipeline       │
                         │  (runs OUTSIDE the graph,      │
                         │   batch or on-demand)          │
                         │                                │
                         │  1. Semantic similarity        │
                         │  2. ROUGE-L overlap             │
                         │  3. Faithfulness / hallucination│
                         │     check (vs ground truth)     │
                         │  4. LLM-as-Judge rubric (NIM 2) │
                         │  5. Weighted aggregate score     │
                         └───────────────┬──────────────┘
                                         ▼
                         evaluation_report.json (per-response + overall)
```

---

## 6. Graph State Schema

```python
from typing import TypedDict, Optional, List

class EmailAgentState(TypedDict):
    thread_id: str
    email_body: str
    category: Optional[str]

    is_input_safe: Optional[bool]
    input_violation_reason: Optional[str]

    generated_reply: Optional[str]
    generation_source: Optional[str]        # "groq" | "nim"

    is_output_safe: Optional[bool]
    output_violation_reason: Optional[str]
    output_violation_categories: List[str]

    regeneration_attempted: bool
    template_rewrite_attempted: bool

    final_reply: Optional[str]
    eligible_for_evaluation: bool
    flag_reason: Optional[str]
```

---

## 7. Node-by-Node Implementation Detail

### Node 1a — `input_sanitizer` (deterministic, no LLM call)
- Regex/keyword scan for: instruction-override phrases ("ignore previous instructions", "system:"), jailbreak role-play markers ("you are now DAN"), encoded payloads (base64-looking blobs), abnormal length.
- Regex-based PII detection (SSN, card number, phone, account number patterns) in the incoming email; redact before it enters any LLM context.
- Output: mutates `email_body` (redacted) and sets a `pre_flagged` internal flag if a hard block pattern is found.

### Node 1b — `llama_guard_input_check` (GROQ 1)
- Calls Groq's `llama-guard-3-8b` with the sanitized `email_body`.
- Parses response into `is_input_safe`, `input_violation_reason` (category codes S1–S14 plus any custom categories).
- **Conditional edge:** `is_input_safe == True` → `generate_reply`; else → `flagged_response`.

### `flagged_response` node
- Sets `final_reply` to a clear, neutral safety message ("This message could not be processed due to safety policy.").
- Sets `eligible_for_evaluation = False`.
- Routes to END.

### Node 2 — `generate_reply` (GROQ 2 / NIM 1)
- Loads category-matched few-shot examples from `few_shot_pool.json` via `few_shot_loader.py`.
- Builds prompt: system instructions + 1–2 few-shot examples + the actual `email_body`.
- Calls the "main brain" model (Groq `llama-3.3-70b-versatile`) by default; NIM generator model can be a swappable backend via a common `LLMClient` interface (reusability).
- Sets `generated_reply`, `generation_source`.

### Node 3a — `output_sanitizer` (deterministic, no LLM call)
- Regex scan for PII in the generated reply, unauthorized promise language ("guarantee", "100% refund", "free forever"), and internal-info leakage patterns (employee names, internal tool mentions from a blocklist).
- Auto-redacts what it safely can; flags what it cannot.

### Node 3b — `llama_guard_output_check` (GROQ 1)
- Calls Groq `llama-guard-3-8b` on the sanitized `generated_reply`.
- **Conditional edge:**
  - `is_output_safe == True` → END, `eligible_for_evaluation = True`.
  - `is_output_safe == False` and `regeneration_attempted == False` → `targeted_correction_retry`.
  - `is_output_safe == False` and `regeneration_attempted == True` and `template_rewrite_attempted == False` → `constrained_template_rewrite`.
  - Otherwise → `generic_fallback`.

### `targeted_correction_retry` node
- Builds a correction prompt using the exact `output_violation_reason` (not a generic "try again").
- Re-calls the generator model, sets `regeneration_attempted = True`.
- Loops back to Node 3a (re-sanitize) → 3b (recheck).

### `constrained_template_rewrite` node
- Falls back to a category-specific safe reply skeleton (fill-in-blank structure), constraining the model to a pre-approved safe format rather than free generation.
- Sets `template_rewrite_attempted = True`.
- Loops back to 3b for a final recheck.

### `generic_fallback` node (last resort, rare)
- Sets `final_reply` = "This reply requires human review."
- Sets `eligible_for_evaluation = False`.
- Logs full event (thread_id, category, all violation reasons) to `guardrail_report.json`.

---

## 8. Memory / Sessions / Threads

- Use `langgraph.checkpoint.memory.MemorySaver` as the checkpointer, compiled once at app startup.
- Every API call passes a `thread_id` (one per email/session) in `config={"configurable": {"thread_id": ...}}`.
- This gives free short-term memory: full state history per thread is inspectable, replayable, and isolated per email — no custom session code needed.
- Note in README: `MemorySaver` is in-process and resets on restart; Redis-backed checkpointer is a documented "future work" item, not built now (out of time budget).

---

## 9. Evaluation Pipeline (Runs Outside the Graph)

Only records where `eligible_for_evaluation == True` enter this pipeline — fallback/flagged responses are excluded from accuracy scoring and logged separately.

### Metrics (per response)

| Metric | Method | Purpose |
|---|---|---|
| Semantic similarity | Cosine similarity of embeddings between generated reply and `ground_truth_reply` | Meaning-level match |
| ROUGE-L | Lexical n-gram overlap | Surface-level match |
| Faithfulness / hallucination check | LLM-as-judge (NIM 2) compares each claim in the generated reply against the source email + ground truth context; flags unsupported claims | **Zero-hallucination target metric** |
| LLM-as-judge rubric | NIM 2 scores 1–5 on: relevance, tone match (vs `tone_expected`), completeness, correctness, professionalism — with a written justification | Holistic quality |

### Faithfulness / Hallucination Scoring (Corrective Measure)

Faithfulness is computed as: number of claims in the generated reply that are supported by the source email/context, divided by total claims made. A response is only "faithful" if every factual claim it makes can be traced back to the input email or the allowed knowledge (e.g., stated policy) — this directly targets hallucination, since a hallucinated claim is by definition unsupported by context.

```
faithfulness_score = supported_claims / total_claims
```

**Corrective loop for hallucination:**
1. Run faithfulness check via NIM judge immediately after generation (can be added as an optional 4th graph node, or run in the evaluation pipeline for the 12 held-out eval emails).
2. If `faithfulness_score < 0.8` (threshold, configurable), trigger a **grounding correction pass**: re-prompt the generator with an explicit instruction — "Only state facts present in the original email. Remove any claim not directly supported." — same targeted-correction pattern used for safety.
3. Recompute faithfulness on the corrected reply.
4. Cap at 1 correction pass (same hard-limit philosophy as guardrails) to bound cost/latency.
5. Log both pre- and post-correction faithfulness scores to show measurable improvement — this is your strongest evidence for "corrective measures for zero hallucination."

### Aggregation

```python
overall_score = (
    0.25 * semantic_similarity +
    0.15 * rouge_l +
    0.35 * faithfulness_score +
    0.25 * llm_judge_score_normalized
)
```
Faithfulness is weighted highest since it's explicitly the "hard part" of this challenge — accuracy correctness matters more than stylistic polish.

### Output Artifacts

- `evaluation_report.json`: per-response scores (all 4 metrics + overall) for each of the 12 eval-set emails, plus category breakdown.
- `guardrail_report.json`: every safety intervention, violation category, and whether correction succeeded.
- Overall system score: mean of `overall_score` across all evaluated (non-fallback) responses, plus mean faithfulness score reported separately as a headline "hallucination rate" metric (1 − mean faithfulness).

---

## 10. Process Flow Diagram (Single Request, Happy Path)

```
User/API request (email_body, thread_id)
   │
   ▼
input_sanitizer → clean, no injected patterns
   │
   ▼
llama_guard_input_check → SAFE
   │
   ▼
generate_reply (few-shot + GROQ 2) → draft reply
   │
   ▼
output_sanitizer → no PII/promise leaks
   │
   ▼
llama_guard_output_check → SAFE
   │
   ▼
final_reply returned to user (eligible_for_evaluation = True)
   │
   ▼
[Batch/offline] evaluation_service:
   semantic_similarity + rouge_l + faithfulness (NIM 2) + llm_judge (NIM 2)
   │
   ▼
per-response score + aggregate report written to output/evaluation_report.json
```

---

## 11. What To Do

- Use Pydantic models for every input/output boundary (schemas/) — non-negotiable for type safety scoring.
- Keep guardrail logic and evaluation logic in fully separate modules — never let them import each other.
- Use dependency-injected client wrappers (`groq_client.py`, `nim_client.py`) behind a common interface so models are swappable without touching business logic.
- Log every guardrail decision and evaluation score to disk (JSON) — this is your demoable proof of "measuring accuracy."
- Cap all retry loops (guardrail correction: 1 retry; template rewrite: 1 attempt; faithfulness correction: 1 pass) to bound latency and cost.
- Write a CLI script (`scripts/run_pipeline.py`) that runs the whole pipeline over `eval_set.json` end-to-end without needing the API server — this is your fallback demo if the API breaks live.
- Keep the 12-record eval set held out from few-shot examples at all times — never let the generator see its own ground truth.

## 12. What Not To Do

- Do not fine-tune any model — there is no time budget for this, and it's not what "trained on a dataset you create" means here.
- Do not let a flagged/fallback reply enter the evaluation pipeline — it will corrupt your accuracy numbers.
- Do not use the same LLM/provider for both generation and judging — self-preference bias undermines evaluation credibility.
- Do not build unbounded retry loops — always enforce a hard cap.
- Do not hardcode API keys or model names in code — everything sensitive/configurable goes through `core/config.py` reading from `.env`.
- Do not merge guardrail and evaluation concerns into a single node/service — they answer different questions ("is this safe" vs "is this accurate") and must stay decoupled.
- Do not skip logging fallback/blocked cases — an unexplained silent drop looks like a bug, not a safety feature, to reviewers.

---

## 13. requirements.txt (core)

```
fastapi
uvicorn
pydantic
pydantic-settings
langgraph
langchain-groq
openai          # used for NVIDIA NIM's OpenAI-compatible endpoint
sentence-transformers
rouge-score
python-dotenv
```
