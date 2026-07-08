"""
app/schemas/guardrail.py
------------------------
Pydantic models representing the output of every guardrail decision.

Design rule: guardrail schemas must NEVER import from evaluation schemas
(and vice-versa) — the two pipelines are fully decoupled per PLAN.md §11.
"""

from typing import List, Optional
from pydantic import BaseModel, Field


class GuardrailResult(BaseModel):
    """
    Structured result emitted by a single guardrail check.

    Attributes:
        is_safe:             True when the content passed the gate.
        violation_reason:    Plain-text description of the violation, if any.
        violation_categories: Llama Guard category codes (S1–S14 or custom)
                              that were triggered. Empty list when is_safe=True.
        stage:               Which guardrail gate produced this result.
                             One of: "input_sanitizer", "llama_guard_input",
                             "output_sanitizer", "llama_guard_output".
        raw_guard_response:  Verbatim string returned by the Llama Guard model,
                             stored for audit / debugging purposes.
    """

    is_safe: bool = Field(..., description="True when content passed the guardrail gate.")
    violation_reason: Optional[str] = Field(
        default=None,
        description="Human-readable description of the safety violation.",
    )
    violation_categories: List[str] = Field(
        default_factory=list,
        description="Llama Guard category codes that were triggered (e.g. ['S1', 'S6']).",
    )
    stage: str = Field(
        ...,
        description=(
            "Which guardrail stage produced this result. "
            "One of: input_sanitizer | llama_guard_input | "
            "output_sanitizer | llama_guard_output."
        ),
    )
    raw_guard_response: Optional[str] = Field(
        default=None,
        description="Verbatim Llama Guard model output for audit purposes.",
    )


class GuardrailReport(BaseModel):
    """
    Full audit record for one request's guardrail journey.

    Written to output/guardrail_report.json for every safety intervention.
    Records with no safety events are not logged (they are the happy path).

    Attributes:
        thread_id:           Session identifier.
        category:            Email category inferred or supplied by the client.
        results:             Ordered list of GuardrailResult per stage.
        correction_passed:   True when a targeted correction retry produced a
                             safe output on the first re-attempt.
        template_rewrite_passed: True when the constrained template rewrite
                                 produced a safe output.
        ultimately_blocked:  True when the request ended in generic_fallback
                             (all correction attempts exhausted).
    """

    thread_id: str
    category: Optional[str] = None
    results: List[GuardrailResult] = Field(default_factory=list)
    correction_passed: bool = False
    template_rewrite_passed: bool = False
    ultimately_blocked: bool = False
