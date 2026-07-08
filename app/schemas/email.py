"""
app/schemas/email.py
--------------------
Pydantic models for the email input / output boundary.

These are the public-facing API shapes — every field that crosses the
FastAPI layer must be declared and validated here.
"""

from typing import Optional
from pydantic import BaseModel, Field, field_validator


class EmailInput(BaseModel):
    """
    Payload accepted by POST /generate-reply.

    Attributes:
        thread_id:  Unique session identifier (one per email conversation).
                    Used as the LangGraph checkpointer key so full state
                    history is isolated per thread.
        email_body: Raw text of the incoming email to respond to.
        category:   Optional human-supplied intent category
                    (e.g. "billing", "support", "complaint").
                    If omitted the generator will infer it from context.
        use_nim:    When True, the NIM generator model is used instead of
                    the default Groq brain model.
    """

    thread_id: str = Field(
        ...,
        min_length=1,
        max_length=256,
        description="Unique session/thread identifier.",
        examples=["thread-abc-001"],
    )
    email_body: str = Field(
        ...,
        min_length=10,
        max_length=8_000,
        description="Full text of the incoming email.",
    )
    category: Optional[str] = Field(
        default=None,
        max_length=64,
        description="Optional intent category hint (e.g. 'billing', 'support').",
        examples=["billing"],
    )
    use_nim: bool = Field(
        default=False,
        description="Use NVIDIA NIM generator instead of Groq brain model.",
    )

    @field_validator("email_body", mode="before")
    @classmethod
    def strip_email_body(cls, value: str) -> str:
        """Strip leading/trailing whitespace from the email body."""
        if isinstance(value, str):
            return value.strip()
        return value


class SuggestedReply(BaseModel):
    """
    Response returned by POST /generate-reply.

    Attributes:
        thread_id:               Echoed from the input for correlation.
        final_reply:             The generated (and guardrail-passed) reply text.
        generation_source:       Which model produced the reply: "groq" | "nim".
        is_safe:                 True when the reply passed all guardrail gates.
        eligible_for_evaluation: False if the reply was blocked/fallback — such
                                 responses must NOT enter the evaluation pipeline.
        flag_reason:             Human-readable description of why the reply was
                                 blocked (only present when is_safe=False).
        regeneration_attempted:  Whether a targeted correction retry was triggered.
        template_rewrite_attempted: Whether the constrained template rewrite was
                                    triggered.
    """

    thread_id: str
    final_reply: str
    generation_source: Optional[str] = None
    is_safe: bool
    eligible_for_evaluation: bool
    flag_reason: Optional[str] = None
    regeneration_attempted: bool = False
    template_rewrite_attempted: bool = False
