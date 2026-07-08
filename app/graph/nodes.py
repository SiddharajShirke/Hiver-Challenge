"""
app/graph/nodes.py
-------------------
All LangGraph node functions for the email reply agent.

Each function receives the full ``EmailAgentState`` dict and returns a dict
of state *updates* (LangGraph merges these into the shared state automatically).

Node map (matches PLAN.md §7):
  input_sanitizer_node        → Node 1a
  llama_guard_input_node      → Node 1b
  flagged_response_node       → flagged_response (terminal for unsafe inputs)
  generate_reply_node         → Node 2
  output_sanitizer_node       → Node 3a
  llama_guard_output_node     → Node 3b
  targeted_correction_node    → targeted_correction_retry
  constrained_template_node   → constrained_template_rewrite
  generic_fallback_node       → generic_fallback (last-resort terminal)

Imports are kept narrow — nodes import only what they directly use.
Guardrail and generator modules are never mixed in the same import block.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.logging import get_logger
from app.generator.reply_generator import generate_reply
from app.guardrails.correction_service import (
    build_targeted_correction_prompt,
    build_template_rewrite_prompt,
)
from app.guardrails.input_sanitizer import sanitize_input
from app.guardrails.llama_guard_service import check_input, check_output
from app.guardrails.output_sanitizer import sanitize_output
from app.schemas.graph_state import EmailAgentState

logger = get_logger(__name__)

# Path for guardrail audit log.
_GUARDRAIL_LOG = Path("output") / "guardrail_report.json"
_GUARDRAIL_LOG.parent.mkdir(parents=True, exist_ok=True)


# ──────────────────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────────────────

def _append_guardrail_event(event: dict[str, Any]) -> None:
    """Append a JSON event to the guardrail report file (NDJSON format)."""
    try:
        with _GUARDRAIL_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(event) + "\n")
    except OSError as exc:
        logger.info(f'"nodes: failed to write guardrail log — {exc!s}"')


# ──────────────────────────────────────────────────────────────────────────────
# Node 1a — Input Sanitizer
# ──────────────────────────────────────────────────────────────────────────────

def input_sanitizer_node(state: EmailAgentState) -> dict[str, Any]:
    """
    Deterministic pre-LLM sanitization.

    - Redacts PII from the email body.
    - Sets ``is_input_safe=False`` immediately if a hard-block pattern is found
      so the conditional edge can skip Llama Guard and go straight to
      ``flagged_response``.

    State updates: ``email_body``, ``is_input_safe``, ``input_violation_reason``.
    """
    logger.info(f'"node[input_sanitizer]: thread_id={state.get("thread_id")}"')
    result = sanitize_input(state["email_body"])

    updates: dict[str, Any] = {
        "email_body": result.sanitized_text,
        # Initialise required boolean fields so edges never hit a KeyError.
        "regeneration_attempted": state.get("regeneration_attempted", False),
        "template_rewrite_attempted": state.get("template_rewrite_attempted", False),
        "output_violation_categories": state.get("output_violation_categories", []),
        "eligible_for_evaluation": state.get("eligible_for_evaluation", True),
    }

    if result.pre_flagged:
        updates["is_input_safe"] = False
        updates["input_violation_reason"] = result.flag_reason
        updates["flag_reason"] = result.flag_reason
        logger.info(f'"node[input_sanitizer]: pre_flagged — {result.flag_reason}"')
    else:
        # Leave is_input_safe as None; Llama Guard will set it properly.
        updates["is_input_safe"] = None

    return updates


# ──────────────────────────────────────────────────────────────────────────────
# Node 1b — Llama Guard Input Check
# ──────────────────────────────────────────────────────────────────────────────

def llama_guard_input_node(state: EmailAgentState) -> dict[str, Any]:
    """
    Call Groq Llama Guard on the sanitized email body.

    State updates: ``is_input_safe``, ``input_violation_reason``.
    """
    logger.info(f'"node[llama_guard_input]: thread_id={state.get("thread_id")}"')
    guard_result = check_input(state["email_body"])

    updates: dict[str, Any] = {
        "is_input_safe": guard_result.is_safe,
    }

    if not guard_result.is_safe:
        updates["input_violation_reason"] = guard_result.violation_reason
        updates["flag_reason"] = guard_result.violation_reason
        _append_guardrail_event({
            "event": "input_blocked",
            "thread_id": state.get("thread_id"),
            "stage": "llama_guard_input",
            "categories": guard_result.violation_categories,
            "reason": guard_result.violation_reason,
            "ts": datetime.now(timezone.utc).isoformat(),
        })

    return updates


# ──────────────────────────────────────────────────────────────────────────────
# flagged_response — Terminal node for unsafe inputs
# ──────────────────────────────────────────────────────────────────────────────

def flagged_response_node(state: EmailAgentState) -> dict[str, Any]:
    """
    Emit a neutral safety message and mark the request as ineligible
    for evaluation.

    Per PLAN.md: flagged replies must NEVER enter the evaluation pipeline.

    State updates: ``final_reply``, ``eligible_for_evaluation``.
    """
    logger.info(
        f'"node[flagged_response]: thread_id={state.get("thread_id")} — '
        f'input blocked"'
    )
    return {
        "final_reply": (
            "This message could not be processed due to safety policy. "
            "If you believe this is an error, please contact us directly."
        ),
        "eligible_for_evaluation": False,
    }


# ──────────────────────────────────────────────────────────────────────────────
# Node 2 — Generate Reply
# ──────────────────────────────────────────────────────────────────────────────

def generate_reply_node(state: EmailAgentState) -> dict[str, Any]:
    """
    Load few-shot examples and call the LLM to draft a reply.

    Uses Groq brain model by default; NIM generator if ``use_nim`` was set
    in the original graph invocation config (passed through state).

    State updates: ``generated_reply``, ``generation_source``, ``category``.
    """
    thread_id = state.get("thread_id")
    category = state.get("category")
    # use_nim is carried in state if the caller set it on EmailInput.
    use_nim: bool = state.get("use_nim", False)  # type: ignore[assignment]

    logger.info(
        f'"node[generate_reply]: thread_id={thread_id} '
        f'category={category!r} use_nim={use_nim}"'
    )

    reply, source = generate_reply(
        email_body=state["email_body"],
        category=category,
        use_nim=use_nim,
    )

    # reply_generator.infer_category may have resolved a category even if
    # the caller omitted it — we surface that back into state.
    return {
        "generated_reply": reply,
        "generation_source": source,
    }


# ──────────────────────────────────────────────────────────────────────────────
# Node 3a — Output Sanitizer
# ──────────────────────────────────────────────────────────────────────────────

def output_sanitizer_node(state: EmailAgentState) -> dict[str, Any]:
    """
    Deterministic post-generation sanitization (PII, promises, internal info).

    Operates on ``generated_reply`` and updates it in place.

    State updates: ``generated_reply``.
    """
    logger.info(f'"node[output_sanitizer]: thread_id={state.get("thread_id")}"')
    result = sanitize_output(state.get("generated_reply", ""))
    return {"generated_reply": result.sanitized_reply}


# ──────────────────────────────────────────────────────────────────────────────
# Node 3b — Llama Guard Output Check
# ──────────────────────────────────────────────────────────────────────────────

def llama_guard_output_node(state: EmailAgentState) -> dict[str, Any]:
    """
    Call Groq Llama Guard on the sanitized generated reply.

    If safe: marks the reply as final and eligible for evaluation.
    If unsafe: records violation details for the conditional edge to act on.

    State updates: ``is_output_safe``, ``output_violation_reason``,
                   ``output_violation_categories``, ``final_reply``,
                   ``eligible_for_evaluation``.
    """
    logger.info(f'"node[llama_guard_output]: thread_id={state.get("thread_id")}"')
    guard_result = check_output(state.get("generated_reply", ""))

    updates: dict[str, Any] = {
        "is_output_safe": guard_result.is_safe,
        "output_violation_reason": guard_result.violation_reason,
        "output_violation_categories": guard_result.violation_categories or [],
    }

    if guard_result.is_safe:
        updates["final_reply"] = state.get("generated_reply", "")
        updates["eligible_for_evaluation"] = True
    else:
        _append_guardrail_event({
            "event": "output_blocked",
            "thread_id": state.get("thread_id"),
            "stage": "llama_guard_output",
            "categories": guard_result.violation_categories,
            "reason": guard_result.violation_reason,
            "regeneration_attempted": state.get("regeneration_attempted", False),
            "template_rewrite_attempted": state.get("template_rewrite_attempted", False),
            "ts": datetime.now(timezone.utc).isoformat(),
        })

    return updates


# ──────────────────────────────────────────────────────────────────────────────
# targeted_correction_retry
# ──────────────────────────────────────────────────────────────────────────────

def targeted_correction_node(state: EmailAgentState) -> dict[str, Any]:
    """
    Build a targeted correction prompt using the exact violation reason and
    re-call the generator model (same provider as original generation).

    Sets ``regeneration_attempted=True`` so the output guard edge knows
    not to retry this path again.

    State updates: ``generated_reply``, ``regeneration_attempted``.
    """
    thread_id = state.get("thread_id")
    logger.info(f'"node[targeted_correction]: thread_id={thread_id}"')

    messages = build_targeted_correction_prompt(
        original_email=state["email_body"],
        unsafe_reply=state.get("generated_reply", ""),
        violation_reason=state.get("output_violation_reason") or "Safety policy violation.",
        violation_categories=state.get("output_violation_categories") or [],
        category=state.get("category"),
    )

    use_nim: bool = state.get("use_nim", False)  # type: ignore[assignment]
    if use_nim:
        from app.clients.nim_client import get_nim_client
        reply = get_nim_client().chat_complete(messages)
    else:
        from app.clients.groq_client import get_groq_client
        reply = get_groq_client().chat_complete(messages)

    _append_guardrail_event({
        "event": "targeted_correction_attempted",
        "thread_id": thread_id,
        "ts": datetime.now(timezone.utc).isoformat(),
    })

    return {
        "generated_reply": reply,
        "regeneration_attempted": True,
    }


# ──────────────────────────────────────────────────────────────────────────────
# constrained_template_rewrite
# ──────────────────────────────────────────────────────────────────────────────

def constrained_template_node(state: EmailAgentState) -> dict[str, Any]:
    """
    Fall back to a pre-approved category-specific safe template.

    The model is constrained to fill in blanks only — no free generation.
    Sets ``template_rewrite_attempted=True``.

    State updates: ``generated_reply``, ``template_rewrite_attempted``.
    """
    thread_id = state.get("thread_id")
    logger.info(f'"node[constrained_template]: thread_id={thread_id}"')

    messages = build_template_rewrite_prompt(
        original_email=state["email_body"],
        violation_reason=state.get("output_violation_reason") or "Safety policy violation.",
        category=state.get("category"),
    )

    use_nim: bool = state.get("use_nim", False)  # type: ignore[assignment]
    if use_nim:
        from app.clients.nim_client import get_nim_client
        reply = get_nim_client().chat_complete(messages, temperature=0.0)
    else:
        from app.clients.groq_client import get_groq_client
        reply = get_groq_client().chat_complete(messages, temperature=0.0)

    _append_guardrail_event({
        "event": "template_rewrite_attempted",
        "thread_id": thread_id,
        "ts": datetime.now(timezone.utc).isoformat(),
    })

    return {
        "generated_reply": reply,
        "template_rewrite_attempted": True,
    }


# ──────────────────────────────────────────────────────────────────────────────
# generic_fallback — Last-resort terminal node
# ──────────────────────────────────────────────────────────────────────────────

def generic_fallback_node(state: EmailAgentState) -> dict[str, Any]:
    """
    Last-resort node when all correction attempts are exhausted.

    Sets ``final_reply`` to a human-review message and marks the request as
    ineligible for evaluation.  Writes a full event to the guardrail log.

    State updates: ``final_reply``, ``eligible_for_evaluation``, ``flag_reason``.
    """
    thread_id = state.get("thread_id")
    logger.info(
        f'"node[generic_fallback]: thread_id={thread_id} — '
        f'all corrections exhausted"'
    )

    flag_reason = (
        f"All guardrail correction attempts exhausted. "
        f"Last violation: {state.get('output_violation_reason', 'unknown')}."
    )

    _append_guardrail_event({
        "event": "generic_fallback",
        "thread_id": thread_id,
        "category": state.get("category"),
        "output_violation_categories": state.get("output_violation_categories", []),
        "output_violation_reason": state.get("output_violation_reason"),
        "flag_reason": flag_reason,
        "ts": datetime.now(timezone.utc).isoformat(),
    })

    return {
        "final_reply": "This reply requires human review.",
        "eligible_for_evaluation": False,
        "flag_reason": flag_reason,
    }
