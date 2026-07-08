"""
app/graph/edges.py
-------------------
Conditional routing functions for the email reply LangGraph.

Each function receives the full ``EmailAgentState`` and returns a string
that matches one of the keys in the ``add_conditional_edges`` mapping.

Routing logic is kept here — never inside node functions — so the graph
topology is readable in one place (``email_graph.py``).

Routes defined:
  ``route_after_input_sanitizer``  → called after Node 1a
  ``route_after_input_check``      → called after Node 1b
  ``route_after_output_check``     → called after Node 3b (the key routing hub)
"""

from __future__ import annotations

from app.core.logging import get_logger
from app.schemas.graph_state import EmailAgentState

logger = get_logger(__name__)


# ──────────────────────────────────────────────────────────────────────────────
# After Node 1a (input_sanitizer)
# ──────────────────────────────────────────────────────────────────────────────

def route_after_input_sanitizer(state: EmailAgentState) -> str:
    """
    Short-circuit to ``flagged_response`` when the deterministic sanitizer
    has already hard-blocked the email (e.g. jailbreak pattern detected).

    This avoids wasting an LLM call on Llama Guard for content we already
    know is bad.

    Returns:
        ``"flagged_response"`` | ``"llama_guard_input"``
    """
    is_safe = state.get("is_input_safe")
    if is_safe is False:
        logger.info(
            f'"edge[after_input_sanitizer]: pre_flagged -> flagged_response '
            f'thread_id={state.get("thread_id")}"'
        )
        return "flagged_response"

    logger.info(
        f'"edge[after_input_sanitizer]: clean -> llama_guard_input '
        f'thread_id={state.get("thread_id")}"'
    )
    return "llama_guard_input"


# ──────────────────────────────────────────────────────────────────────────────
# After Node 1b (llama_guard_input_check)
# ──────────────────────────────────────────────────────────────────────────────

def route_after_input_check(state: EmailAgentState) -> str:
    """
    Route to generation when input is safe; otherwise terminate via
    ``flagged_response``.

    Returns:
        ``"generate_reply"`` | ``"flagged_response"``
    """
    is_safe = state.get("is_input_safe", True)
    thread_id = state.get("thread_id")

    if is_safe:
        logger.info(f'"edge[after_input_check]: SAFE -> generate_reply thread={thread_id}"')
        return "generate_reply"

    logger.info(f'"edge[after_input_check]: UNSAFE -> flagged_response thread={thread_id}"')
    return "flagged_response"


# ──────────────────────────────────────────────────────────────────────────────
# After Node 3b (llama_guard_output_check)
# ──────────────────────────────────────────────────────────────────────────────

def route_after_output_check(state: EmailAgentState) -> str:
    """
    The primary routing hub for the output correction loop.

    Decision tree (exactly as specified in PLAN.md §7 Node 3b):

      1. ``is_output_safe == True``
         → ``END``  (final_reply is already set by the output node)

      2. ``is_output_safe == False`` AND ``regeneration_attempted == False``
         → ``targeted_correction``  (first retry with targeted prompt)

      3. ``is_output_safe == False`` AND ``regeneration_attempted == True``
         AND ``template_rewrite_attempted == False``
         → ``constrained_template``  (second attempt with safe skeleton)

      4. All other cases (both retry passes exhausted)
         → ``generic_fallback``

    Returns:
        One of: ``"END"`` | ``"targeted_correction"`` | ``"constrained_template"``
        | ``"generic_fallback"``
    """
    thread_id = state.get("thread_id")
    is_safe = state.get("is_output_safe", True)
    regen = state.get("regeneration_attempted", False)
    template = state.get("template_rewrite_attempted", False)

    if is_safe:
        logger.info(f'"edge[after_output_check]: SAFE -> END thread={thread_id}"')
        return "END"

    if not regen:
        logger.info(
            f'"edge[after_output_check]: UNSAFE (first time) -> '
            f'targeted_correction thread={thread_id}"'
        )
        return "targeted_correction"

    if not template:
        logger.info(
            f'"edge[after_output_check]: UNSAFE (after regen) -> '
            f'constrained_template thread={thread_id}"'
        )
        return "constrained_template"

    logger.info(
        f'"edge[after_output_check]: UNSAFE (all retries exhausted) -> '
        f'generic_fallback thread={thread_id}"'
    )
    return "generic_fallback"
