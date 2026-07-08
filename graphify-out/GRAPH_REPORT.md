# Graph Report - Hiver-Challenge  (2026-07-08)

## Corpus Check
- 44 files · ~18,769 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 293 nodes · 329 edges · 36 communities (29 shown, 7 thin omitted)
- Extraction: 84% EXTRACTED · 16% INFERRED · 0% AMBIGUOUS · INFERRED: 51 edges (avg confidence: 0.8)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `801de44c`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- [[_COMMUNITY_Community 0|Community 0]]
- [[_COMMUNITY_Community 1|Community 1]]
- [[_COMMUNITY_Community 2|Community 2]]
- [[_COMMUNITY_Community 3|Community 3]]
- [[_COMMUNITY_Community 4|Community 4]]
- [[_COMMUNITY_Community 5|Community 5]]
- [[_COMMUNITY_Community 6|Community 6]]
- [[_COMMUNITY_Community 7|Community 7]]
- [[_COMMUNITY_Community 8|Community 8]]
- [[_COMMUNITY_Community 9|Community 9]]
- [[_COMMUNITY_Community 10|Community 10]]
- [[_COMMUNITY_Community 11|Community 11]]
- [[_COMMUNITY_Community 12|Community 12]]
- [[_COMMUNITY_Community 13|Community 13]]
- [[_COMMUNITY_Community 14|Community 14]]
- [[_COMMUNITY_Community 15|Community 15]]
- [[_COMMUNITY_Community 16|Community 16]]
- [[_COMMUNITY_Community 17|Community 17]]
- [[_COMMUNITY_Community 18|Community 18]]
- [[_COMMUNITY_Community 19|Community 19]]
- [[_COMMUNITY_Community 31|Community 31]]
- [[_COMMUNITY_Community 32|Community 32]]
- [[_COMMUNITY_Community 33|Community 33]]
- [[_COMMUNITY_Community 34|Community 34]]

## God Nodes (most connected - your core abstractions)
1. `Gen-AI Email Suggested-Response System — Build Plan` - 14 edges
2. `evaluate_single()` - 11 edges
3. `get_groq_client()` - 10 edges
4. `7. Node-by-Node Implementation Detail` - 10 edges
5. `MetricScore` - 9 edges
6. `Gen-AI Email Suggested-Reply System` - 9 edges
7. `get_nim_client()` - 8 edges
8. `get_compiled_graph()` - 8 edges
9. `get_settings()` - 7 edges
10. `generate_reply()` - 7 edges

## Surprising Connections (you probably didn't know these)
- `run_evaluation()` --calls--> `evaluate_single()`  [INFERRED]
  scripts/run_pipeline.py → app/evaluator/evaluation_service.py
- `main()` --calls--> `evaluate_batch()`  [INFERRED]
  scripts/run_pipeline.py → app/evaluator/evaluation_service.py
- `run_generation()` --calls--> `get_compiled_graph()`  [INFERRED]
  scripts/run_pipeline.py → app/graph/email_graph.py
- `main()` --calls--> `get_compiled_graph()`  [INFERRED]
  scripts/run_pipeline.py → app/graph/email_graph.py
- `run_evaluation()` --calls--> `EvaluationInput`  [INFERRED]
  scripts/run_pipeline.py → app/schemas/evaluation.py

## Communities (36 total, 7 thin omitted)

### Community 0 - "Community 0"
Cohesion: 0.07
Nodes (28): 10. Process Flow Diagram (Single Request, Happy Path), 11. What To Do, 12. What Not To Do, 13. requirements.txt (core), 1. Objective, 2. Model / Provider Allocation, 3. Environment Variables (.env), 4. Folder Structure (+20 more)

### Community 1 - "Community 1"
Cohesion: 0.29
Nodes (6): 9. Evaluation Pipeline (Runs Outside the Graph), Aggregation, code:block5 (faithfulness_score = supported_claims / total_claims), Faithfulness / Hallucination Scoring (Corrective Measure), Metrics (per response), Output Artifacts

### Community 2 - "Community 2"
Cohesion: 0.09
Nodes (22): evaluate_batch(), evaluate_single(), app/evaluator/evaluation_service.py -------------------------------------- Orche, Evaluate a list of records and produce an ``AggregateEvaluationReport``.      On, Serialise and write the aggregate report to disk., Re-prompt the Groq brain model with an explicit grounding instruction.      Uses, Run the full 4-metric evaluation pipeline on one record.      Includes a faithfu, _run_grounding_correction() (+14 more)

### Community 3 - "Community 3"
Cohesion: 0.33
Nodes (5): ai_stack_version, data_dir, initialized_at, isolation, project_slug

### Community 4 - "Community 4"
Cohesion: 0.10
Nodes (19): get_nim_client(), NIMClient, app/clients/nim_client.py -------------------------- Wrapper around the NVIDIA N, Run a structured evaluation completion against the NIM judge model.          Usi, Return a cached singleton ``NIMClient``.      Same caching rationale as ``get_gr, Wrapper around the NVIDIA NIM OpenAI-compatible chat completions endpoint., Run a chat completion against the NIM generator model.          Satisfies the sa, compute_faithfulness() (+11 more)

### Community 5 - "Community 5"
Cohesion: 0.11
Nodes (18): _convert_messages(), get_groq_client(), GroqClient, app/clients/groq_client.py -------------------------- Thin, dependency-injected, Run a multi-turn chat completion against the Groq brain model.          Args:, Convert OpenAI-style message dicts to LangChain message objects.      Only ``sys, Return a cached singleton ``GroqClient``.      Using ``@lru_cache`` ensures one, Wrapper around Groq's chat completion endpoint.      All model names and the API (+10 more)

### Community 6 - "Community 6"
Cohesion: 0.11
Nodes (20): health_check(), lifespan(), app/main.py ------------ FastAPI application entrypoint.  Startup sequence:   1., Returns 200 OK when the service is running.      Checks that the compiled graph, Pre-warm the LangGraph compiled graph on startup so the first request     does n, _build_graph(), get_compiled_graph(), app/graph/email_graph.py -------------------------- Builds, compiles, and expose (+12 more)

### Community 7 - "Community 7"
Cohesion: 0.12
Nodes (20): _append_guardrail_event(), constrained_template_node(), flagged_response_node(), generic_fallback_node(), llama_guard_input_node(), llama_guard_output_node(), app/graph/nodes.py ------------------- All LangGraph node functions for the emai, Call Groq Llama Guard on the sanitized email body.      State updates: ``is_inpu (+12 more)

### Community 8 - "Community 8"
Cohesion: 0.13
Nodes (16): get_few_shot_examples(), _load_pool(), app/generator/few_shot_loader.py ---------------------------------- Loads ``app/, Load and index the few-shot pool by category., Return ``max_examples`` few-shot examples matched to the given category.      Lo, _build_few_shot_block(), _build_messages(), generate_reply() (+8 more)

### Community 9 - "Community 9"
Cohesion: 0.13
Nodes (12): BaseModel, generate_reply_endpoint(), app/routers/generate.py ------------------------ FastAPI router for the email re, Invoke the LangGraph email reply pipeline and return the result.      Args:, EmailInput, app/schemas/email.py -------------------- Pydantic models for the email input /, Payload accepted by POST /generate-reply.      Attributes:         thread_id:  U, Response returned by POST /generate-reply.      Attributes:         thread_id: (+4 more)

### Community 10 - "Community 10"
Cohesion: 0.07
Nodes (26): 1. Install dependencies, 2. Configure environment, 3. Run the API server, 4. Run the offline CLI pipeline (no server needed), API Endpoints, Architecture, code:block1 (FastAPI → LangGraph StateGraph → Groq (Llama Guard + Brain) ), code:bash (pip install -r requirements.txt) (+18 more)

### Community 11 - "Community 11"
Cohesion: 0.18
Nodes (9): BaseSettings, get_settings(), app/core/config.py ------------------ Centralised application settings loaded fr, Return a cached singleton Settings instance.      Using @lru_cache means the .en, All settings are loaded from environment variables.     A `.env` file is automat, Settings, get_logger(), app/core/logging.py ------------------- Structured logger factory.  Reads LOG_LE (+1 more)

### Community 12 - "Community 12"
Cohesion: 0.25
Nodes (7): output_sanitizer_node(), Deterministic post-generation sanitization (PII, promises, internal info)., OutputSanitizeResult, app/guardrails/output_sanitizer.py ------------------------------------ Determin, Apply deterministic post-generation sanitization.      Steps (in order):       1, Output of the output sanitizer.      Attributes:         sanitized_reply:    The, sanitize_output()

### Community 13 - "Community 13"
Cohesion: 0.25
Nodes (7): app/graph/edges.py ------------------- Conditional routing functions for the ema, Short-circuit to ``flagged_response`` when the deterministic sanitizer     has a, Route to generation when input is safe; otherwise terminate via     ``flagged_re, The primary routing hub for the output correction loop.      Decision tree (exac, route_after_input_check(), route_after_input_sanitizer(), route_after_output_check()

### Community 14 - "Community 14"
Cohesion: 0.29
Nodes (7): input_sanitizer_node(), Deterministic pre-LLM sanitization.      - Redacts PII from the email body., app/guardrails/input_sanitizer.py ---------------------------------- Determinist, Output of the input sanitizer.      Attributes:         sanitized_text: PII-reda, Apply deterministic sanitization to an incoming email body.      Steps (in order, sanitize_input(), SanitizeResult

### Community 15 - "Community 15"
Cohesion: 0.40
Nodes (5): compute_semantic_similarity(), _get_model(), app/evaluator/metrics/semantic_similarity.py -----------------------------------, Lazy-load the sentence transformer model (singleton)., Compute cosine similarity between the two reply embeddings.      Args:         g

### Community 16 - "Community 16"
Cohesion: 0.40
Nodes (4): EmailAgentState, app/schemas/graph_state.py --------------------------- LangGraph state schema fo, Shared mutable state threaded through every LangGraph node.      Fields     ----, TypedDict

## Knowledge Gaps
- **43 isolated node(s):** `ai_stack_version`, `project_slug`, `data_dir`, `initialized_at`, `isolation` (+38 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **7 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `get_groq_client()` connect `Community 5` to `Community 8`, `Community 2`, `Community 7`?**
  _High betweenness centrality (0.113) - this node is a cross-community bridge._
- **Why does `get_nim_client()` connect `Community 4` to `Community 8`, `Community 7`?**
  _High betweenness centrality (0.111) - this node is a cross-community bridge._
- **Why does `evaluate_single()` connect `Community 2` to `Community 4`, `Community 6`, `Community 15`?**
  _High betweenness centrality (0.085) - this node is a cross-community bridge._
- **Are the 7 inferred relationships involving `evaluate_single()` (e.g. with `compute_semantic_similarity()` and `compute_rouge()`) actually correct?**
  _`evaluate_single()` has 7 INFERRED edges - model-reasoned connections that need verification._
- **Are the 7 inferred relationships involving `get_groq_client()` (e.g. with `_run_grounding_correction()` and `infer_category()`) actually correct?**
  _`get_groq_client()` has 7 INFERRED edges - model-reasoned connections that need verification._
- **Are the 6 inferred relationships involving `MetricScore` (e.g. with `compute_faithfulness()` and `_parse_faithfulness_response()`) actually correct?**
  _`MetricScore` has 6 INFERRED edges - model-reasoned connections that need verification._
- **What connects `ai_stack_version`, `project_slug`, `data_dir` to the rest of the system?**
  _144 weakly-connected nodes found - possible documentation gaps or missing edges._