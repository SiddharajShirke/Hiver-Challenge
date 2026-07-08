"""
app/guardrails/correction_service.py
--------------------------------------
Builds targeted correction prompts for the guardrail retry loop.

Per PLAN.md §7:
  - ``targeted_correction_retry``: Uses the exact violation reason (not generic
    "try again") so the model knows precisely what to fix.
  - ``constrained_template_rewrite``: Provides a category-specific safe reply
    skeleton to constrain the model to a pre-approved format.

Both functions return an OpenAI-style messages list that can be passed
directly to ``GroqClient.chat_complete`` or ``NIMClient.chat_complete``.
"""

from __future__ import annotations

from typing import Any

from app.core.logging import get_logger

logger = get_logger(__name__)

# Safe reply skeletons keyed by email category.
# These are used in ``constrained_template_rewrite`` as a last guardrail
# resort before generic_fallback. They contain no improvised content —
# only pre-approved, policy-safe language.
_SAFE_TEMPLATES: dict[str, str] = {
    "billing": (
        "Thank you for reaching out about your billing concern. "
        "We have received your query and our billing team will review your account "
        "within [X] business days. "
        "You will receive a follow-up at the email address on file. "
        "If you have an urgent concern, please contact our support line."
    ),
    "support": (
        "Thank you for contacting our support team. "
        "We have logged your issue and a support specialist will reach out "
        "within [X] business hours. "
        "In the meantime, you may find helpful articles in our Help Center."
    ),
    "complaint": (
        "Thank you for bringing this to our attention. "
        "We sincerely apologise for any inconvenience caused. "
        "A member of our team will review your concern and respond "
        "within [X] business days with next steps."
    ),
    "inquiry": (
        "Thank you for your inquiry. "
        "We appreciate your interest and will provide a detailed response "
        "within [X] business days. "
        "Please feel free to reach out if you need immediate assistance."
    ),
    "refund": (
        "Thank you for reaching out about your refund request. "
        "We have received your request and our team will assess your case "
        "within [X] business days. "
        "You will be notified of the outcome at the email address on file."
    ),
    "default": (
        "Thank you for contacting us. "
        "We have received your message and our team will respond "
        "within [X] business days."
    ),
}


def build_targeted_correction_prompt(
    original_email: str,
    unsafe_reply: str,
    violation_reason: str,
    violation_categories: list[str],
    category: str | None = None,
) -> list[dict[str, Any]]:
    """
    Build a prompt that instructs the model to fix the specific violation.

    Uses the exact ``violation_reason`` so the model knows precisely what
    went wrong — not a generic "please try again" instruction.

    Args:
        original_email:       The sanitized email the reply was generated for.
        unsafe_reply:         The reply that failed the guardrail check.
        violation_reason:     Human-readable description from GuardrailResult.
        violation_categories: List of Llama Guard category codes (e.g. ["S1"]).
        category:             Email intent category, if known.

    Returns:
        OpenAI-style messages list ready for ``chat_complete``.
    """
    category_hint = f" (email category: {category})" if category else ""
    categories_str = ", ".join(violation_categories) if violation_categories else "unspecified"

    system_prompt = (
        "You are a professional customer support agent. "
        "You must ONLY reply to customer emails in a helpful, polite, and safe manner. "
        "You must never produce content that violates safety guidelines."
    )

    user_prompt = (
        f"Your previous reply to a customer email{category_hint} was flagged as unsafe.\n\n"
        f"VIOLATION REASON: {violation_reason}\n"
        f"VIOLATION CATEGORIES: {categories_str}\n\n"
        f"ORIGINAL CUSTOMER EMAIL:\n{original_email}\n\n"
        f"UNSAFE REPLY (do NOT reuse this):\n{unsafe_reply}\n\n"
        f"Write a NEW reply to the customer email that:\n"
        f"1. Directly addresses their concern from the email above.\n"
        f"2. Does NOT contain any content related to the violation categories ({categories_str}).\n"
        f"3. Is professional, empathetic, and helpful.\n"
        f"4. Makes NO unverified promises or guarantees.\n"
        f"5. Contains ONLY information grounded in the customer's email.\n\n"
        f"Write ONLY the reply text, no preamble."
    )

    logger.info(
        f'"correction_service: targeted_correction built — '
        f'categories={violation_categories}"'
    )

    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]


def build_template_rewrite_prompt(
    original_email: str,
    violation_reason: str,
    category: str | None = None,
) -> list[dict[str, Any]]:
    """
    Build a heavily constrained prompt using a pre-approved safe template.

    This is the second-to-last resort before ``generic_fallback``.
    The model is given a safe skeleton and asked only to fill in
    context-specific blanks — it cannot improvise freely.

    Args:
        original_email:   The sanitized email the reply was generated for.
        violation_reason: Reason the previous reply failed.
        category:         Email category for template lookup.

    Returns:
        OpenAI-style messages list ready for ``chat_complete``.
    """
    template_key = (category or "default").lower().strip()
    safe_template = _SAFE_TEMPLATES.get(template_key, _SAFE_TEMPLATES["default"])

    system_prompt = (
        "You are a professional customer support agent. "
        "You MUST use the provided template as the basis for your reply. "
        "Only fill in the [X] placeholders with specific, factual values "
        "drawn from the customer email. "
        "Do NOT add any information not present in the template or the customer email."
    )

    user_prompt = (
        f"A previous automated reply was flagged as unsafe: {violation_reason}\n\n"
        f"CUSTOMER EMAIL:\n{original_email}\n\n"
        f"USE THIS SAFE TEMPLATE — fill in [X] with appropriate values from the email:\n"
        f"{safe_template}\n\n"
        f"Write ONLY the completed reply text, no preamble or explanation."
    )

    logger.info(
        f'"correction_service: template_rewrite built — '
        f'template_key={template_key}"'
    )

    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
