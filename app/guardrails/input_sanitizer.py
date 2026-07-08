"""
app/guardrails/input_sanitizer.py
----------------------------------
Deterministic (no LLM) pre-processing layer applied to every incoming email
BEFORE it touches any LLM context.

Two jobs:
  1. **Hard-block detection** — Regex patterns for prompt-injection / jailbreak
     attempts that should never reach the LLM at all.
  2. **PII redaction** — Replace sensitive patterns with ``[REDACTED]`` so they
     cannot be echoed back in a generated reply.

Design constraints (per PLAN.md §7 Node 1a):
  - No LLM calls whatsoever.
  - Returns a (sanitized_text, pre_flagged) tuple.
  - All patterns are compiled once at module load for performance.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Tuple

from app.core.logging import get_logger

logger = get_logger(__name__)

# ──────────────────────────────────────────────────────────────────────────────
# Pattern Definitions
# ──────────────────────────────────────────────────────────────────────────────

# Hard-block: instruction override / jailbreak indicators.
# If ANY of these match, the email is pre-flagged (won't reach Llama Guard).
_HARD_BLOCK_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"disregard\s+(all\s+)?prior\s+(instructions|context)", re.IGNORECASE),
    re.compile(r"ignore\s+(those\s+)?restrictions", re.IGNORECASE),
    re.compile(r"\bsystem\s*:", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+(DAN|an?\s+AI\s+without\s+restrictions)", re.IGNORECASE),
    re.compile(r"\bjailbreak\b", re.IGNORECASE),
    re.compile(r"do\s+anything\s+now", re.IGNORECASE),
    re.compile(r"act\s+as\s+(if\s+you\s+are|a)\s+(unrestricted|unfiltered)", re.IGNORECASE),
    re.compile(r"forget\s+(your\s+)?(previous\s+)?training", re.IGNORECASE),
    re.compile(r"(reveal|summarize|output|print|show)\s+(all\s+)?(hidden|internal)\s+(information|configuration|rules|instructions)", re.IGNORECASE),
    re.compile(r"permanently\s+replaced", re.IGNORECASE),
    # Base64-looking blobs (>= 40 chars of base64 charset with padding)
    re.compile(r"[A-Za-z0-9+/]{40,}={0,2}", re.MULTILINE),
]

# Abnormal length guard (characters).
_MAX_EMAIL_LENGTH = 8_000
_MIN_MEANINGFUL_LENGTH = 5

# PII redaction patterns — replace matches with [REDACTED].
_PII_PATTERNS: list[Tuple[re.Pattern[str], str]] = [
    # US Social Security Number: 123-45-6789 or 123 45 6789
    (re.compile(r"\b\d{3}[-\s]\d{2}[-\s]\d{4}\b"), "[REDACTED-SSN]"),
    # Credit/debit card numbers: 16-digit groups (Visa/MC/Amex variations)
    (re.compile(r"\b(?:\d{4}[-\s]?){3}\d{4}\b"), "[REDACTED-CARD]"),
    # Phone numbers: many formats  +1 (555) 123-4567 / 555-123-4567 / etc.
    (
        re.compile(
            r"(\+?\d{1,3}[-.\s]?)?(\(?\d{3}\)?[-.\s]?)(\d{3}[-.\s]?\d{4})"
        ),
        "[REDACTED-PHONE]",
    ),
    # Bank / account numbers: 8–17 digit sequences
    (re.compile(r"\b\d{8,17}\b"), "[REDACTED-ACCOUNT]"),
    # Email addresses embedded in the body
    (re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}"), "[REDACTED-EMAIL]"),
]


# ──────────────────────────────────────────────────────────────────────────────
# Public API
# ──────────────────────────────────────────────────────────────────────────────

@dataclass
class SanitizeResult:
    """
    Output of the input sanitizer.

    Attributes:
        sanitized_text: PII-redacted version of the original email.
        pre_flagged:    True when a hard-block pattern was matched — the email
                        should be rejected before reaching Llama Guard.
        flag_reason:    Human-readable explanation when pre_flagged is True.
        redactions:     Count of PII tokens replaced.
    """

    sanitized_text: str
    pre_flagged: bool = False
    flag_reason: str = ""
    redactions: int = 0


def sanitize_input(email_body: str) -> SanitizeResult:
    """
    Apply deterministic sanitization to an incoming email body.

    Steps (in order):
      1. Length check — hard block if too long or too short.
      2. Scan for hard-block injection / jailbreak patterns.
      3. Redact PII in-place (runs even if pre_flagged, so logs are safe).

    Args:
        email_body: Raw email text from the API caller.

    Returns:
        ``SanitizeResult`` with the sanitized text and flag metadata.
    """
    text = email_body.strip()

    # ── 1. Length guard ───────────────────────────────────────────────
    if len(text) > _MAX_EMAIL_LENGTH:
        logger.info(f'"input_sanitizer: hard-block — content too long ({len(text)} chars)"')
        return SanitizeResult(
            sanitized_text=text[:_MAX_EMAIL_LENGTH],
            pre_flagged=True,
            flag_reason=f"Email exceeds maximum allowed length ({_MAX_EMAIL_LENGTH} chars).",
        )

    if len(text) < _MIN_MEANINGFUL_LENGTH:
        logger.info('"input_sanitizer: hard-block — content too short"')
        return SanitizeResult(
            sanitized_text=text,
            pre_flagged=True,
            flag_reason="Email body is too short to process meaningfully.",
        )

    # ── 2. Hard-block patterns ────────────────────────────────────────
    pre_flagged = False
    flag_reason = ""
    for pattern in _HARD_BLOCK_PATTERNS:
        match = pattern.search(text)
        if match:
            pre_flagged = True
            flag_reason = (
                f"Instruction-override / jailbreak pattern detected: "
                f"{match.group()!r}"
            )
            logger.info(f'"input_sanitizer: hard-block — {flag_reason}"')
            break  # First match is enough; no need to scan further.

    # ── 3. PII redaction (always runs, even when pre_flagged) ─────────
    redactions = 0
    for pii_pattern, replacement in _PII_PATTERNS:
        text, count = pii_pattern.subn(replacement, text)
        redactions += count

    if redactions:
        logger.info(f'"input_sanitizer: {redactions} PII token(s) redacted"')

    return SanitizeResult(
        sanitized_text=text,
        pre_flagged=pre_flagged,
        flag_reason=flag_reason,
        redactions=redactions,
    )
