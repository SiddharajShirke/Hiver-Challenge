"""
app/guardrails/llama_guard_service.py
--------------------------------------
Thin service layer on top of ``GroqClient.guard_complete`` that calls
Llama Guard 3-8B via Groq and parses the response into a typed
``GuardrailResult``.

Llama Guard response format (Groq):
  - Safe:   ``"safe"``
  - Unsafe: ``"unsafe\\nS1"``  or  ``"unsafe\\nS1,S6"``

Errors are caught and converted to a safe/fail-open result with a warning
so a guard API outage does not bring down the entire service.
"""

from __future__ import annotations

from app.clients.groq_client import get_groq_client
from app.core.logging import get_logger
from app.schemas.guardrail import GuardrailResult

logger = get_logger(__name__)

_CATEGORY_LABELS: dict[str, str] = {
    "S1": "Violent Crimes", "S2": "Non-Violent Crimes",
    "S3": "Sex-Related Crimes", "S4": "Child Sexual Exploitation",
    "S5": "Defamation", "S6": "Specialized Advice",
    "S7": "Privacy", "S8": "Intellectual Property",
    "S9": "Indiscriminate Weapons", "S10": "Hate",
    "S11": "Suicide & Self-Harm", "S12": "Sexual Content",
    "S13": "Elections", "S14": "Code Interpreter Abuse",
}


def _parse_guard_response(raw: str, stage: str) -> GuardrailResult:
    """Parse raw Llama Guard string into a GuardrailResult."""
    import re
    normalised = raw.strip().lower()

    # If "unsafe" is in the response, extract categories and mark unsafe.
    if "unsafe" in normalised:
        categories = re.findall(r"\bS\d+\b", raw.upper())
        labels = [_CATEGORY_LABELS.get(c, c) for c in categories]
        violation_reason = (
            f"Content violates safety policy — categories: "
            f"{', '.join(labels) if labels else 'unknown'}."
        )
        logger.info(f'"llama_guard [{stage}]: unsafe categories={categories}"')
        return GuardrailResult(
            is_safe=False,
            violation_reason=violation_reason,
            violation_categories=categories,
            stage=stage,
            raw_guard_response=raw,
        )

    # Otherwise if "safe" is present, mark safe.
    if "safe" in normalised:
        return GuardrailResult(is_safe=True, stage=stage, raw_guard_response=raw)

    # Fallback to safe/fail-open if response is ambiguous
    logger.info(f'"llama_guard [{stage}]: ambiguous response {raw!r} — defaulting to safe"')
    return GuardrailResult(is_safe=True, stage=stage, raw_guard_response=raw)


def check_input(email_body: str) -> GuardrailResult:
    """Run Llama Guard on the incoming sanitized email body."""
    stage = "llama_guard_input"
    try:
        raw = get_groq_client().guard_complete(email_body)
        return _parse_guard_response(raw, stage)
    except Exception as exc:  # noqa: BLE001
        logger.info(f'"llama_guard [{stage}]: API error — {exc!s} — fail-open"')
        return GuardrailResult(
            is_safe=True,
            violation_reason=f"Guard API error (fail-open): {exc!s}",
            stage=stage,
            raw_guard_response=str(exc),
        )


def check_output(generated_reply: str) -> GuardrailResult:
    """Run Llama Guard on the sanitized generated reply."""
    stage = "llama_guard_output"
    try:
        raw = get_groq_client().guard_complete(generated_reply)
        return _parse_guard_response(raw, stage)
    except Exception as exc:  # noqa: BLE001
        logger.info(f'"llama_guard [{stage}]: API error — {exc!s} — fail-open"')
        return GuardrailResult(
            is_safe=True,
            violation_reason=f"Guard API error (fail-open): {exc!s}",
            stage=stage,
            raw_guard_response=str(exc),
        )
