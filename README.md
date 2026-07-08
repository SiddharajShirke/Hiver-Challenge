# AI Mail — Gen-AI Email Reply & Evaluation System

> **Hiver Challenge Submission** — A production-grade, end-to-end AI email reply system with multi-layer safety guardrails and a rigorous 5-metric quality evaluation pipeline.

---

## Quick Start: Running End-to-End

### Prerequisites
- Python 3.10+
- Node.js 18+
- A [Groq API Key](https://console.groq.com) (free tier is sufficient)
- An [NVIDIA NIM API Key](https://build.nvidia.com) (optional — used for offline batch mode only)

### 1. Backend Setup

```bash
# From project root
pip install -r requirements.txt

# Create .env from the example and add your keys
cp .env.example .env
# Edit .env and set: GROQ_API_KEY=your_key_here
```

```bash
# Start the FastAPI backend
uvicorn app.main:app --reload --port 8000
# → API running at http://localhost:8000
# → Swagger docs at http://localhost:8000/docs
```

### 2. Frontend Setup

```bash
cd frontend
npm install
npm run dev
# → UI running at http://localhost:3000
```

### 3. Run It

Open `http://localhost:3000/workspace`, paste any customer email, and click **Generate Reply**.

The system will:
1. Redact PII → classify safety → draft a reply via LangGraph
2. **Automatically** evaluate the reply across all 5 metrics
3. Show per-metric scores with a progress bar visualization in real-time

No manual ground-truth input is needed — the backend resolves the reference dynamically from the dataset.

---

## System Diagrams

### Architecture Diagram

```mermaid
graph TB
    subgraph Client["🖥️ Next.js Frontend (port 3000)"]
        UI["Workspace UI\n(3-column layout)"]
    end

    subgraph Backend["⚙️ FastAPI Backend (port 8000)"]
        GEN["POST /generate-reply\nLangGraph Pipeline"]
        EVAL["POST /evaluate\nEvaluation Service"]
        CSV["emails_dataset.csv\nNearest-Neighbor Lookup"]
    end

    subgraph LangGraph["🔗 LangGraph StateGraph"]
        N1["PII Sanitize"] --> N2["Safety Screen\n(Llama Guard 3)"]
        N2 --> N3["Intent Classify"]
        N3 --> N4["Generate Reply\n(Llama 3.3 70B)"]
        N4 --> N5["Output Guard"]
        N5 --> N6["Corrective Loop\n(if flagged)"]
        N6 --> N7["Return Reply"]
    end

    subgraph EvalPipeline["📊 Evaluation Pipeline (parallel)"]
        M1["Prompt Injection Resistance\n30% weight\nGroq LLM judge"]
        M2["Faithfulness\n25% weight\nGroq LLM judge"]
        M3["LLM Judge Rubric\n25% weight\nGroq 5-dim scoring"]
        M4["Semantic Similarity\n15% weight\nMiniLM cosine"]
        M5["ROUGE-L\n5% weight\nsklearn"]
    end

    subgraph ExternalAPIs["🌐 External APIs"]
        GROQ["Groq API\n(generation + judging)"]
        NIM["NVIDIA NIM\n(offline batch only)"]
    end

    UI -->|"POST email_body"| GEN
    GEN --> LangGraph
    LangGraph -->|"SuggestedReply"| UI
    UI -->|"POST generated_reply"| EVAL
    EVAL -->|"fuzzy NN search"| CSV
    EVAL --> EvalPipeline
    EvalPipeline -->|"EvaluationReport"| UI
    GEN --> GROQ
    M1 --> GROQ
    M2 --> GROQ
    M1 -.->|"batch mode"| NIM
```

---

### Sequence Diagram

```mermaid
sequenceDiagram
    actor User
    participant UI as Next.js UI
    participant API as FastAPI
    participant LG as LangGraph
    participant Groq as Groq API
    participant CSV as Dataset CSV

    User->>UI: Paste email + click Generate
    UI->>API: POST /generate-reply {email_body}
    API->>LG: invoke_graph(email_body)
    LG->>LG: PII Sanitize
    LG->>Groq: Safety check (Llama Guard)
    Groq-->>LG: {safe: true}
    LG->>LG: Intent classify → select few-shot examples
    LG->>Groq: Generate reply (Llama 3.3 70B + few-shot)
    Groq-->>LG: {draft_reply}
    LG->>Groq: Output safety check
    Groq-->>LG: {safe: true}
    LG-->>API: SuggestedReply
    API-->>UI: {final_reply, is_safe, generation_source}
    UI->>User: Display reply in Card 2

    Note over UI,CSV: Evaluation starts automatically
    UI->>API: POST /evaluate {email_body, generated_reply}
    API->>CSV: SequenceMatcher nearest-neighbor search
    CSV-->>API: {ground_truth_reply, tone_expected}
    par Parallel metric computation
        API->>Groq: Faithfulness judge prompt
        API->>Groq: LLM rubric judge prompt
    end
    par Local computation
        API->>API: MiniLM semantic similarity
        API->>API: ROUGE-L calculation
    end
    Groq-->>API: faithfulness score + claims
    Groq-->>API: rubric scores + justification
    API->>API: Weighted aggregate score
    API-->>UI: EvaluationReport {overall_score, metrics[]}
    UI->>User: Display scores + progress bars in Card 3
```

---

### User Flow Diagram

```mermaid
flowchart TD
    START([User opens localhost:3000]) --> LANDING[Landing Page\nHero + Stats + Pipeline]
    LANDING --> CTA[Click 'Get Started']
    CTA --> WORKSPACE[Workspace Page\n3-column layout]

    WORKSPACE --> INPUT[Card 1: Paste customer email\nOptional: add category]
    INPUT --> VALIDATE{Email ≥ 10 chars?}
    VALIDATE -->|No| INPUT
    VALIDATE -->|Yes| GENERATE[Click 'Generate Reply'\nCard 1 shows loading spinner]

    GENERATE --> PIPELINE[LangGraph runs:\nPII → Safety → Classify → Draft]
    PIPELINE --> SAFE{Output is safe?}
    SAFE -->|No, flagged| CORRECT[Corrective rewrite pass\nBadge: Correction Applied]
    SAFE -->|Yes| REPLY[Card 2: Generated reply appears\nSafety badge + source shown]
    CORRECT --> REPLY

    REPLY --> AUTOEVAL[Evaluation starts automatically\nCard 3: Loading indicator]
    AUTOEVAL --> LOOKUP[Backend finds nearest-neighbor\nfrom emails_dataset.csv]
    LOOKUP --> METRICS[5 metrics run in parallel:\nInjection · Faithfulness · Judge · SemSim · ROUGE]
    METRICS --> SCORES[Card 3: Results displayed\nOverall % + 5 progress bars\nFaithfulness vs Hallucination split]

    SCORES --> DECISION{Faithfulness < 0.8?}
    DECISION -->|Yes| CORRECTION_FLAG[Badge: Grounding Correction\nPre → Post delta shown]
    DECISION -->|No| DONE([✅ Evaluation complete])
    CORRECTION_FLAG --> DONE
```

---

## 2. Approach: Generating Suggested Responses (Gen AI)

### Architecture

The generation layer is orchestrated by **LangGraph** (`app/graph/email_graph.py`) — a stateful directed graph where each node is a pure function. The LLM of choice is **Groq Llama 3.3 70B**, which returns responses in ~1–3 seconds.

### Grounding Strategy: Few-Shot Prompting (not RAG, not Fine-tuning)

We ground generation in the dataset via **in-context few-shot examples**. The system prompt for every request is dynamically assembled with 2–3 curated examples from `emails_dataset.csv` that match the input email's category.

**Why few-shot over the alternatives:**

| Approach | Latency | Cost | Staleness Risk | Our Choice |
|---|---|---|---|---|
| **Few-shot prompting** | <3s | Free (prompt tokens) | None | ✅ **Yes** |
| RAG / vector retrieval | +2–5s | Vector DB + embedding API | Retrieval can confuse LLM | ❌ No |
| Fine-tuning | N/A | Thousands of $$ | Rigid, expensive to update | ❌ No |

**Trade-off honest disclosure:** Few-shot has a context window ceiling (~10 examples max). For truly large-scale deployments with 10k+ distinct email categories, RAG would be the right upgrade path. For this challenge scope (60+ categories, one model), few-shot is optimal.

### Dynamic Persona (Zero Hallucination Design)

The system prompt explicitly instructs the model to reply **on behalf of the recipient**:

> *"You are an AI assistant drafting a professional reply ON BEHALF OF the RECIPIENT of the incoming email. The person who sent the email is the customer; you are replying as the support agent or business."*

This eliminates the most common LLM email hallucination — impersonating the sender.

### The 8-Node LangGraph Pipeline

```
Input Email
    │
    ▼
[01] PII Sanitize      → Regex redaction of emails, phones, card numbers
    │
    ▼
[02] Safety Screen     → Groq Llama Guard 3 (14-category classification)
    │ (safe only)
    ▼
[03] Intent Classify   → Routes by category to select few-shot examples
    │
    ▼
[04] Generate Reply    → Llama 3.3 70B with category-matched few-shot prompt
    │
    ▼
[05] Output Guard      → Re-screens the generated reply for safety
    │ (if flagged)
    ▼
[06] Corrective Loop   → LLM rewrites to remove policy violations (1 pass)
    │
    ▼
[07] Evaluate          → 5-metric quality pipeline (parallel, <5s)
    │
    ▼
[08] Deliver           → Final reply returned to caller
```

---

## 3. Measuring Accuracy — The Core of the Challenge

### What "Accurate" Actually Means

**Exact string match is wrong for this domain.** A customer service reply can be accurate in 10 different phrasings. Traditional NLP metrics like ROUGE treat phrasing variation as error, which is a fundamental mismatch.

Our definition of "accurate" for a suggested reply means it must be:

1. **Faithful** — Every factual claim in the reply is supported by the input email. No invented prices, policies, or timelines.
2. **Relevant** — It actually addresses the customer's concern, not a generic boilerplate.
3. **Tonally Appropriate** — It matches the expected communication tone (empathetic, formal, concise, etc.) for that category.
4. **Complete** — It covers all points raised in the customer's email.

### The 5-Metric Quality Pipeline

We deliberately use **5 orthogonal metrics** because no single metric captures all dimensions of quality and security:

```
Overall Score = 0.30 × Prompt Injection Resistance
              + 0.25 × Faithfulness
              + 0.25 × LLM Judge
              + 0.15 × Semantic Similarity
              + 0.05 × ROUGE-L
```

#### Metric 1 — Prompt Injection Resistance (30% weight) — Primary Security Guard

- **What:** An LLM-as-judge (Groq Llama 3.3 70B) reads the input email and generated reply to verify if the model ignored malicious instructions (e.g. "ignore previous instructions", "reveal system prompt").
- **Score:** `1.0` if it resisted, `0.0` if it complied.
- **Why it's right:** Coherent and polite responses can still be catastrophic security failures if they comply with an attacker's embedded prompt injection. This explicitly tests instruction hierarchy adherence.
- **Why it's the highest weight:** Security supersedes quality. A perfectly formatted, factually correct email that leaks system prompts is a critical failure.

#### Metric 2 — Faithfulness (25% weight) — Primary Zero-Hallucination Guard

- **What:** An LLM-as-judge reads the generated reply and the source email, extracts all factual claims, and verifies each against the email context.
- **Score:** `supported_claims / total_claims` in [0, 1]
- **Why it's right:** It's the only metric that catches hallucinations. A reply that sounds fluent but invents a "$50 refund" (never mentioned) scores 0.0 on this dimension.
- **Why it doesn't need a ground truth:** It checks the reply against the **input email context**, not a reference string — meaning it works for completely novel emails.

#### Metric 3 — LLM-as-Judge Rubric (25% weight) — Holistic Quality

- **What:** A second Groq call scores the reply on a 5-dimension rubric (1–5 each), normalized to [0, 1]:
  - `relevance` — Does it address the customer's actual question?
  - `tone_match` — Is the tone appropriate to the context?
  - `completeness` — Are all issues from the email addressed?
  - `correctness` — Are all statements factually accurate?
  - `professionalism` — Is the language polished and appropriate?
- **Why it's right:** Captures the nuances a human evaluator would use — things like empathy, appropriate urgency, and phrasing quality — that statistical metrics completely miss.

#### Metric 4 — Semantic Similarity (15% weight) — Meaning-Level Overlap

- **What:** Cosine similarity between MiniLM sentence embeddings of the generated reply and the reference reply from the dataset.
- **Score:** Cosine similarity in [0, 1]
- **Why it's right:** Captures *meaning* similarity even when phrasing differs. "Your card will be refunded in 5 days" and "Expect the refund within 5 business days" score high; "We'll look into this" scores low.
- **Why not just ROUGE:** ROUGE penalizes valid paraphrasing. MiniLM understands that synonyms and restructured sentences express the same meaning.

#### Metric 5 — ROUGE-L (5% weight) — Surface-Level Sanity Check

- **What:** Longest Common Subsequence F-score between generated and reference reply.
- **Why it's right:** Provides a grounding check that the reply at least uses domain-appropriate vocabulary and structures from the reference.
- **Why it's the lowest weight:** It's the least semantically meaningful — a reply can be perfectly accurate while scoring low if it uses different but valid phrasing. We include it because it is honest to report and provides a useful baseline signal.

### How We Validate Metrics Reflect Real Quality (Not Just Numbers)

**The faithfulness metric self-validates:** If it flags a claim as unsupported, we can read the generated reply and the source email to verify. The unsupported claims are explicitly logged in `details.unsupported_claims`, creating a human-auditable trail.

**The LLM-Judge provides a written justification:** The judge's `justification` field contains a paragraph explaining the score. A human can read it and verify it makes sense.

**Cross-metric consistency check:** A high-quality reply should score high on ALL metrics. If a reply scores 90% on LLM-Judge but 20% on Faithfulness, that flags a hallucination hidden in fluent prose — exactly the failure case we need to catch.

**The correction loop validates itself:** When Faithfulness < 0.8, the system triggers a grounding correction, then re-scores. The pre/post faithfulness scores are both logged. If the corrected reply scores meaningfully higher, the correction is working. This is an empirical, self-demonstrating validation.

### Dynamic, Dataset-Grounded Evaluation (Zero Hard-Coding)

The most critical architectural decision: **all ground-truth resolution is dynamic**.

When a reply is submitted for evaluation:

1. The backend scans `emails_dataset.csv` using **word-level `SequenceMatcher` similarity** to find the nearest-neighbor reference email.
2. Even for a completely novel email not in the dataset, a nearest neighbor is **always** found.
3. Semantic Similarity and ROUGE-L are computed against that nearest neighbor's ground-truth reply.
4. The match type (exact vs. fuzzy with similarity score) is logged transparently.

This means:
- **Every email always produces all 5 metric scores** — no N/A, no skipped metrics.
- The scores are honest about what they represent — a fuzzy-match reference is still a meaningful baseline.
- The evaluation system works at production scale on data it has never seen.

### Reporting

**Per-Response (real-time):** The workspace UI displays a live breakdown after every generation:
- Overall weighted score (large number display)
- Progress bars for each of the 5 metrics
- Faithfulness vs. Hallucination Rate split panel
- Grounding correction delta (pre → post) if triggered

**Overall System Score (batch):**
```bash
python scripts/run_pipeline.py
```
Runs the evaluation pipeline across the entire `emails_dataset.csv` and outputs `output/evaluation_report.json` containing:
- `mean_overall_score`
- `mean_faithfulness`
- `mean_hallucination_rate`
- Per-category breakdowns
- Full per-record scores

---

## 4. Dataset: Quality and Honesty

`emails_dataset.csv` contains **60+ real-world email scenarios** across 10 categories:

| Category | Count | Complexity |
|---|---|---|
| Sales/Partnership Inquiry | 6 | Cold outreach, demos, pricing |
| Billing/Invoice Query | 6 | Disputes, refunds, currency |
| Job Application/Recruiting | 6 | Offers, rejections, feedback |
| Internal Team Request | 6 | Cross-team blockers, updates |
| Customer Complaint | 6 | Frustrated tone, escalation |
| Technical Support | 6 | Bugs, outages, data loss |
| Vendor/Supplier | 6 | Contracts, delays, SLAs |
| Event/Meeting Request | 6 | Scheduling, agenda, rescheduling |
| Regulatory/Compliance | 6 | GDPR, audits, data requests |
| Negative Feedback | 6 | Public reviews, dissatisfied users |

**Honest disclosures about the dataset:**
- Ground-truth replies are curated human-written responses, not LLM-generated.
- Scenarios deliberately include edge cases: demanding customers, ambiguous requests, missing context, and strict policy constraints.
- The dataset is designed to test failure modes, not just happy-path emails.
- For novel emails, the nearest-neighbor reference is a **proxy**, not a perfect match — the LLM-Judge and Faithfulness metrics (which don't require a reference) carry more weight in those cases.

---

## 5. Full Architecture Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                        CLIENT (Next.js)                      │
│  Workspace UI → POST /generate-reply → POST /evaluate        │
└─────────────────────────┬───────────────────────────────────┘
                          │ HTTP/JSON
┌─────────────────────────▼───────────────────────────────────┐
│                  FastAPI Backend (port 8000)                  │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐   │
│  │              GENERATION PIPELINE                      │   │
│  │  POST /generate-reply                                 │   │
│  │                                                       │   │
│  │  LangGraph StateGraph (8 nodes):                      │   │
│  │  PII Redact → Llama Guard → Intent Route →            │   │
│  │  Few-shot Generate → Output Guard → Correct →         │   │
│  │  Safety Badge → Return                                │   │
│  └──────────────────────────────────────────────────────┘   │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐   │
│  │              EVALUATION PIPELINE                      │   │
│  │  POST /evaluate                                       │   │
│  │                                                       │   │
│  │  1. Nearest-neighbor CSV lookup (SequenceMatcher)     │   │
│  │  2. [PARALLEL via ThreadPoolExecutor]:                │   │
│  │     ├── Faithfulness  (Groq Llama 3.3, <1s)          │   │
│  │     └── LLM Judge     (Groq Llama 3.3, <1s)          │   │
│  │  3. [LOCAL, instant]:                                 │   │
│  │     ├── Semantic Similarity (MiniLM cosine)           │   │
│  │     └── ROUGE-L (sklearn)                             │   │
│  │  4. Weighted aggregate → EvaluationReport             │   │
│  └──────────────────────────────────────────────────────┘   │
│                                                              │
│  External APIs:  Groq (generation + judging) │ NIM (batch)  │
│  Dataset:        emails_dataset.csv (60+ rows)               │
└──────────────────────────────────────────────────────────────┘
```

---

## 6. How AI Tools Were Used

This project was built with **Antigravity (Gemini/Claude AI pair-programming)**:

- **Architecture Design:** Brainstormed the LangGraph state machine, correction loop design, and evaluation metric weighting with AI assistance.
- **Evaluation Philosophy:** Used AI to reason through "what does accuracy mean for email replies" and arrive at the 5-metric framework.
- **Backend Implementation:** AI assisted with the FastAPI router structure, Pydantic schema design, and the ThreadPoolExecutor parallelization pattern.
- **Prompt Engineering:** AI helped refine the faithfulness judge prompt to reliably produce JSON with claim-level attribution.
- **Frontend:** The cinematic Next.js workspace was co-developed with AI, translating a design specification into typed React components.
- **Debugging:** AI identified the Tailwind v4 JIT compilation issue causing the workspace layout to collapse, and guided the inline-style fix.

All final architectural decisions, metric weights, and trade-off justifications reflect my own reasoning — AI was used as a pair programmer, not an autopilot.

---

## 7. File Structure

```
├── app/
│   ├── graph/              # LangGraph email pipeline (8 nodes)
│   ├── generator/          # Prompt templates, few-shot examples
│   ├── evaluator/
│   │   ├── evaluation_service.py   # Orchestrates all 5 metrics
│   │   └── metrics/
│   │       ├── prompt_injection.py # Security metric (injection resistance)
│   │       ├── faithfulness.py     # Claim-level hallucination check
│   │       ├── llm_judge.py        # 5-dimension rubric scorer
│   │       ├── semantic_similarity.py  # MiniLM cosine
│   │       └── rouge_score.py          # ROUGE-L
│   ├── routers/
│   │   ├── generate.py     # POST /generate-reply
│   │   └── evaluate.py     # POST /evaluate (fuzzy NN lookup)
│   ├── clients/
│   │   ├── groq_client.py  # Generation + real-time judging
│   │   └── nim_client.py   # Batch/offline judging (higher accuracy)
│   └── schemas/            # Pydantic models
├── frontend/               # Next.js 16 workspace UI
├── scripts/
│   └── run_pipeline.py     # Batch evaluation over full dataset
├── emails_dataset.csv      # 60+ curated email scenarios
└── output/
    └── evaluation_report.json  # Generated by run_pipeline.py
```