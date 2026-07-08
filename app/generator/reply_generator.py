"""
app/generator/reply_generator.py
----------------------------------
Core reply generation logic.

Responsibilities:
  1. Infer email category (if not supplied) via a fast Groq call.
  2. Retrieve 1-2 category-matched few-shot examples.
  3. Build the generation prompt (system + few-shot + email body).
  4. Dispatch to Groq brain model (default) or NIM generator (if use_nim=True).
  5. Return the generated reply text and generation source label.

This module is the *only* place that decides which LLM client to call for
reply generation.  The guardrail nodes never import from here — they operate
on the state dict directly.
"""

from __future__ import annotations

from typing import Any

from app.clients.groq_client import get_groq_client
from app.clients.nim_client import get_nim_client
from app.core.logging import get_logger
from app.generator.few_shot_loader import get_few_shot_examples
from app.generator.prompt_templates import (
    CATEGORY_INFERENCE_SYSTEM,
    CATEGORY_INFERENCE_USER_TEMPLATE,
    FEW_SHOT_EXAMPLE_TEMPLATE,
    FEW_SHOT_HEADER,
    GENERATION_USER_TEMPLATE,
    REPLY_SYSTEM_PROMPT,
)

logger = get_logger(__name__)

# Valid category names (lower-case); anything else maps to None.
_KNOWN_CATEGORIES = {"billing", "support", "complaint", "inquiry", "refund", "other"}


# ──────────────────────────────────────────────────────────────────────────────
# Category inference
# ──────────────────────────────────────────────────────────────────────────────

def infer_category(email_body: str) -> str | None:
    """
    Call Groq to classify the email into one of the known categories.

    This is a lightweight, cheap call (short prompt, low max_tokens) that
    runs only when the caller has not supplied a category.

    Args:
        email_body: Sanitized email text.

    Returns:
        Lower-cased category string or None if inference fails.
    """
    try:
        client = get_groq_client()
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": CATEGORY_INFERENCE_SYSTEM},
            {
                "role": "user",
                "content": CATEGORY_INFERENCE_USER_TEMPLATE.format(
                    email_body=email_body[:500]  # truncate for cheap inference
                ),
            },
        ]
        raw = client.chat_complete(messages, temperature=0.0, max_tokens=10)
        inferred = raw.strip().lower().rstrip(".")
        if inferred in _KNOWN_CATEGORIES:
            logger.info(f'"reply_generator: inferred category={inferred!r}"')
            return inferred
        logger.info(f'"reply_generator: unrecognised category {inferred!r} — using None"')
        return None
    except Exception as exc:  # noqa: BLE001
        logger.info(f'"reply_generator: category inference failed — {exc!s}"')
        return None


# ──────────────────────────────────────────────────────────────────────────────
# Prompt assembly
# ──────────────────────────────────────────────────────────────────────────────

def _build_few_shot_block(category: str | None) -> str:
    """
    Retrieve examples and format them into the few-shot block string.

    Args:
        category: Email category for targeted example retrieval.

    Returns:
        Formatted few-shot text block, or empty string if no examples.
    """
    examples = get_few_shot_examples(category=category, max_examples=2)
    if not examples:
        return ""

    parts = [FEW_SHOT_HEADER]
    for idx, ex in enumerate(examples, start=1):
        parts.append(
            FEW_SHOT_EXAMPLE_TEMPLATE.format(
                n=idx,
                email_body=ex["email_body"],
                reply=ex["reply"],
            )
        )
    return "\n".join(parts)


def _build_messages(email_body: str, category: str | None) -> list[dict[str, Any]]:
    """
    Assemble the full OpenAI-style messages list for generation.

    Args:
        email_body: Sanitized email text.
        category:   Inferred or supplied email category.

    Returns:
        Messages list: [system, user].
    """
    few_shot_block = _build_few_shot_block(category)
    user_content = GENERATION_USER_TEMPLATE.format(
        few_shot_block=few_shot_block,
        email_body=email_body,
    )
    return [
        {"role": "system", "content": REPLY_SYSTEM_PROMPT},
        {"role": "user", "content": user_content},
    ]


# ──────────────────────────────────────────────────────────────────────────────
# Public API
# ──────────────────────────────────────────────────────────────────────────────

def generate_reply(
    email_body: str,
    category: str | None = None,
    use_nim: bool = False,
) -> tuple[str, str]:
    """
    Generate a suggested reply for the given email.

    Args:
        email_body: Sanitized (PII-redacted) email body.
        category:   Email category.  If None, will attempt inference.
        use_nim:    If True, use the NIM generator model instead of Groq.

    Returns:
        Tuple of ``(generated_reply_text, generation_source)``.
        ``generation_source`` is ``"groq"`` or ``"nim"``.

    Raises:
        Exception: Propagated from the LLM client if the API call fails.
    """
    # ── 1. Category resolution ────────────────────────────────────────
    resolved_category = category
    if not resolved_category:
        resolved_category = infer_category(email_body)

    # ── 2. Build prompt ───────────────────────────────────────────────
    messages = _build_messages(email_body, resolved_category)

    # ── 3. Dispatch to provider ───────────────────────────────────────
    if use_nim:
        client = get_nim_client()
        reply = client.chat_complete(messages)
        source = "nim"
    else:
        client = get_groq_client()
        reply = client.chat_complete(messages)
        source = "groq"

    logger.info(
        f'"reply_generator: generated reply — source={source} '
        f'category={resolved_category!r} length={len(reply)}"'
    )
    return reply, source
