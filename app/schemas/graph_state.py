"""
app/schemas/graph_state.py
---------------------------
LangGraph state schema for the email reply agent.

``EmailAgentState`` is a TypedDict — LangGraph requires this type for its
StateGraph nodes.  The schema exactly matches section 6 of PLAN.md.

Design notes:
- All Optional fields are None by default so nodes can safely inspect them
  without KeyError.
- Boolean flags with defaults (regeneration_attempted, template_rewrite_attempted,
  eligible_for_evaluation) are explicitly set to False/False/False at graph
  entry so every conditional edge can rely on them being present.
"""

from typing import List, Optional
from typing_extensions import TypedDict


class EmailAgentState(TypedDict, total=False):
    """
    Shared mutable state threaded through every LangGraph node.

    Fields
    ------
    thread_id : str
        Unique session identifier — used as the LangGraph checkpointer key.
    email_body : str
        The (potentially sanitized / PII-redacted) text of the incoming email.
    category : Optional[str]
        Inferred or caller-supplied intent category (e.g. "billing").

    is_input_safe : Optional[bool]
        Set by ``llama_guard_input_check`` node.
        True  → proceed to generation.
        False → route to ``flagged_response`` → END.
    input_violation_reason : Optional[str]
        Human-readable description from the Llama Guard response.

    generated_reply : Optional[str]
        Draft reply produced by ``generate_reply`` node.
    generation_source : Optional[str]
        Which model produced the reply: ``"groq"`` | ``"nim"``.

    is_output_safe : Optional[bool]
        Set by ``llama_guard_output_check`` node.
    output_violation_reason : Optional[str]
        Human-readable description from the Llama Guard output check.
    output_violation_categories : List[str]
        Llama Guard category codes (e.g. ["S1", "S6"]) from the output check.

    regeneration_attempted : bool
        True after the first ``targeted_correction_retry`` pass completes.
        Checked by the conditional edge on node 3b to decide whether to
        escalate to ``constrained_template_rewrite``.
    template_rewrite_attempted : bool
        True after the ``constrained_template_rewrite`` pass completes.
        Checked by the conditional edge to decide whether to route to
        ``generic_fallback``.

    final_reply : Optional[str]
        The reply returned to the caller.  Set by whichever terminal node
        runs last (happy-path sanitizer, flagged_response, or generic_fallback).
    eligible_for_evaluation : bool
        False for blocked / fallback replies — they must never enter the
        evaluation pipeline (per PLAN.md §9 and §12).
    flag_reason : Optional[str]
        Set when the request ends in a blocked / fallback state, so that
        ``guardrail_report.json`` has a human-readable audit trail.
    """

    thread_id: str
    email_body: str
    category: Optional[str]

    is_input_safe: Optional[bool]
    input_violation_reason: Optional[str]

    generated_reply: Optional[str]
    generation_source: Optional[str]

    is_output_safe: Optional[bool]
    output_violation_reason: Optional[str]
    output_violation_categories: List[str]

    regeneration_attempted: bool
    template_rewrite_attempted: bool

    final_reply: Optional[str]
    eligible_for_evaluation: bool
    flag_reason: Optional[str]
