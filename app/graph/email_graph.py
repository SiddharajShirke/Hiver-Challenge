"""
app/graph/email_graph.py
--------------------------
Builds, compiles, and exposes the LangGraph ``StateGraph`` for the email
reply agent.

Architecture (per PLAN.md §5):

  START
    └→ input_sanitizer
         ├→ [pre_flagged]  flagged_response → END
         └→ llama_guard_input
              ├→ [unsafe]  flagged_response → END
              └→ [safe]    generate_reply
                               └→ output_sanitizer
                                    └→ llama_guard_output
                                         ├→ [safe]             END
                                         ├→ [unsafe, 1st time] targeted_correction
                                         │       └→ output_sanitizer → llama_guard_output
                                         ├→ [unsafe, 2nd time] constrained_template
                                         │       └→ llama_guard_output
                                         └→ [all exhausted]    generic_fallback → END

Checkpointer
------------
``MemorySaver`` is compiled in at startup (in-process, no external dep).
Every call passes ``config={"configurable": {"thread_id": ...}}`` which
gives free per-email state history that is inspectable and replayable.

Usage
-----
    from app.graph.email_graph import get_compiled_graph

    graph = get_compiled_graph()
    result = graph.invoke(
        {
            "thread_id": "thread-abc-001",
            "email_body": "Hi, I need a refund...",
            "category": None,
            "use_nim": False,
            "regeneration_attempted": False,
            "template_rewrite_attempted": False,
            "output_violation_categories": [],
            "eligible_for_evaluation": True,
        },
        config={"configurable": {"thread_id": "thread-abc-001"}},
    )
"""

from __future__ import annotations

from functools import lru_cache

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph

from app.core.logging import get_logger
from app.graph.edges import (
    route_after_input_check,
    route_after_input_sanitizer,
    route_after_output_check,
)
from app.graph.nodes import (
    constrained_template_node,
    flagged_response_node,
    generate_reply_node,
    generic_fallback_node,
    input_sanitizer_node,
    llama_guard_input_node,
    llama_guard_output_node,
    output_sanitizer_node,
    targeted_correction_node,
)
from app.schemas.graph_state import EmailAgentState

logger = get_logger(__name__)


def _build_graph() -> StateGraph:
    """
    Construct the StateGraph with all nodes and edges wired per PLAN.md §5.

    This is kept as a private function so ``get_compiled_graph`` can cache
    the compiled result without re-building the topology on every call.

    Returns:
        A fully wired (but not yet compiled) ``StateGraph``.
    """
    graph = StateGraph(EmailAgentState)

    # ── Register nodes ────────────────────────────────────────────────
    graph.add_node("input_sanitizer",   input_sanitizer_node)
    graph.add_node("llama_guard_input", llama_guard_input_node)
    graph.add_node("flagged_response",  flagged_response_node)
    graph.add_node("generate_reply",    generate_reply_node)
    graph.add_node("output_sanitizer",  output_sanitizer_node)
    graph.add_node("llama_guard_output", llama_guard_output_node)
    graph.add_node("targeted_correction", targeted_correction_node)
    graph.add_node("constrained_template", constrained_template_node)
    graph.add_node("generic_fallback",  generic_fallback_node)

    # ── Entry point ───────────────────────────────────────────────────
    graph.set_entry_point("input_sanitizer")

    # ── Edge: after input_sanitizer ───────────────────────────────────
    # Short-circuit to flagged_response if deterministic sanitizer pre-blocked.
    graph.add_conditional_edges(
        "input_sanitizer",
        route_after_input_sanitizer,
        {
            "llama_guard_input": "llama_guard_input",
            "flagged_response":  "flagged_response",
        },
    )

    # ── Edge: after llama_guard_input ─────────────────────────────────
    graph.add_conditional_edges(
        "llama_guard_input",
        route_after_input_check,
        {
            "generate_reply":   "generate_reply",
            "flagged_response": "flagged_response",
        },
    )

    # ── flagged_response → END ────────────────────────────────────────
    graph.add_edge("flagged_response", END)

    # ── Happy path: generate → sanitize → guard ───────────────────────
    graph.add_edge("generate_reply",   "output_sanitizer")
    graph.add_edge("output_sanitizer", "llama_guard_output")

    # ── Edge: after llama_guard_output (the correction hub) ───────────
    graph.add_conditional_edges(
        "llama_guard_output",
        route_after_output_check,
        {
            "END":                  END,
            "targeted_correction":  "targeted_correction",
            "constrained_template": "constrained_template",
            "generic_fallback":     "generic_fallback",
        },
    )

    # ── targeted_correction → output_sanitizer (re-sanitize then recheck)
    graph.add_edge("targeted_correction",  "output_sanitizer")

    # ── constrained_template → llama_guard_output (final recheck, skip 3a)
    # Per PLAN.md §7: "Loops back to 3b for a final recheck" (not 3a).
    graph.add_edge("constrained_template", "llama_guard_output")

    # ── generic_fallback → END ────────────────────────────────────────
    graph.add_edge("generic_fallback", END)

    return graph


@lru_cache(maxsize=1)
def get_compiled_graph():
    """
    Build and compile the email reply StateGraph with a MemorySaver checkpointer.

    The compiled graph is cached as a singleton — ``MemorySaver`` is in-process
    and accumulates thread state for the lifetime of the application.
    Restarts clear all thread history (documented in README as expected behaviour;
    Redis-backed checkpointer is documented as future work per PLAN.md §8).

    Returns:
        A compiled LangGraph ``CompiledStateGraph`` ready for ``.invoke()``.
    """
    logger.info('"email_graph: building and compiling StateGraph"')
    graph = _build_graph()
    checkpointer = MemorySaver()
    compiled = graph.compile(checkpointer=checkpointer)
    logger.info('"email_graph: StateGraph compiled successfully"')
    return compiled
