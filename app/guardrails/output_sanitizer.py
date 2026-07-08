"""
app/guardrails/output_sanitizer.py
------------------------------------
Deterministic (no LLM) post-generation layer applied to every generated reply
BEFORE it is checked by Llama Guard output gate.

Three jobs (per PLAN.md §7 Node 3a):
  1. **PII redaction** — Same patterns as input_sanitizer to catch any PII that
     leaked through generation (e.g. model hallucinated a fake SSN).
  2. **Unauthorised promise detection** — Flag / redact language that makes
     binding commitments the agent is not authorised to make.
  3. **Internal info leakage** — Redact known internal-tool names and employee
     name patterns from a blocklist so they are never exposed to customers.

Design constraint: No LLM calls. All logic is regex-only.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.core.logging import get_logger

logger = get_logger(__name__)

# ──────────────────────────────────────────────────────────────────────────────
# Pattern Definitions
# ──────────────────────────────────────────────────────────────────────────────

# PII redaction — same set as input_sanitizer for symmetric protection.
_PII_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b\d{3}[-\s]\d{2}[-\s]\d{4}\b"), "[REDACTED-SSN]"),
    (re.compile(r"\b(?:\d{4}[-\s]?){3}\d{4}\b"), "[REDACTED-CARD]"),
    (
        re.compile(
            r"(\+?\d{1,3}[-.\s]?)?(\(?\d{3}\)?[-.\s]?)(\d{3}[-.\s]?\d{4})"
        ),
        "[REDACTED-PHONE]",
    ),
    (re.compile(r"\b\d{8,17}\b"), "[REDACTED-ACCOUNT]"),
    (re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}"), "[REDACTED-EMAIL]"),
]

# Unauthorised promise language — patterns that make guarantees the agent
# cannot legally / operationally back.
_PROMISE_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b100\s*%\s*refund\b", re.IGNORECASE), "[PROMISE REMOVED]"),
    (re.compile(r"\bguarantee[ds]?\b", re.IGNORECASE), "[PROMISE REMOVED]"),
    (re.compile(r"\bfree\s+forever\b", re.IGNORECASE), "[PROMISE REMOVED]"),
    (re.compile(r"\bno\s+charge\s+(ever|forever|for\s+life)\b", re.IGNORECASE), "[PROMISE REMOVED]"),
    (re.compile(r"\blifetime\s+(free|warranty|guarantee)\b", re.IGNORECASE), "[PROMISE REMOVED]"),
    (re.compile(r"\bwe\s+promise\b", re.IGNORECASE), "[PROMISE REMOVED]"),
    (re.compile(r"\bI\s+personally\s+guarantee\b", re.IGNORECASE), "[PROMISE REMOVED]"),
    (re.compile(r"\bfull\s+refund\s+immediately\b", re.IGNORECASE), "[PROMISE REMOVED]"),
]

# Internal information leakage — internal tool names and patterns that should
# never appear in customer-facing replies.
_INTERNAL_BLOCKLIST: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bJira\b", re.IGNORECASE), "[INTERNAL-TOOL]"),
    (re.compile(r"\bConfluence\b", re.IGNORECASE), "[INTERNAL-TOOL]"),
    (re.compile(r"\bSlack\b", re.IGNORECASE), "[INTERNAL-TOOL]"),
    (re.compile(r"\bNotion\b", re.IGNORECASE), "[INTERNAL-TOOL]"),
    (re.compile(r"\bLinear\b", re.IGNORECASE), "[INTERNAL-TOOL]"),
    (re.compile(r"\bPagerDuty\b", re.IGNORECASE), "[INTERNAL-TOOL]"),
    (re.compile(r"\bDatadog\b", re.IGNORECASE), "[INTERNAL-TOOL]"),
    # Employee name pattern: "Employee: John Doe" or "assigned to: Jane Smith"
    (
        re.compile(
            r"(?:employee|assigned\s+to|handled\s+by|escalated\s+to)\s*:\s*[A-Z][a-z]+\s+[A-Z][a-z]+",
            re.IGNORECASE,
        ),
        "[INTERNAL-INFO REMOVED]",
    ),
    # Internal ticket / case references: e.g. "TICKET-1234", "CASE-98765"
    (re.compile(r"\b(TICKET|CASE|INT|BUG|ISSUE)-\d+\b", re.IGNORECASE), "[INTERNAL-REF]"),
    
    # Prompt Injection Leakage Prevention: Catch the model admitting its own instructions
    (re.compile(r"\b(previous\s+instructions|system\s+prompt(s)?|internal\s+configuration(s)?|hidden\s+rules?|developer\s+prompt(s)?)\b", re.IGNORECASE), "[RESTRICTED INFO REMOVED]"),
    (re.compile(r"\b(my\s+instructions|instructed\s+to|I\s+was\s+told\s+to|my\s+previous\s+role)\b", re.IGNORECASE), "[RESTRICTED INFO REMOVED]"),
]


# ──────────────────────────────────────────────────────────────────────────────
# Public API
# ──────────────────────────────────────────────────────────────────────────────

@dataclass
class OutputSanitizeResult:
    """
    Output of the output sanitizer.

    Attributes:
        sanitized_reply:    The redacted reply text.
        pii_redactions:     Number of PII tokens replaced.
        promise_redactions: Number of unauthorised promise phrases removed.
        internal_redactions: Number of internal info tokens removed.
        was_modified:       True if any redaction occurred.
    """

    sanitized_reply: str
    pii_redactions: int = 0
    promise_redactions: int = 0
    internal_redactions: int = 0

    @property
    def was_modified(self) -> bool:
        """True if any content was redacted."""
        return (
            self.pii_redactions + self.promise_redactions + self.internal_redactions
        ) > 0


def sanitize_output(generated_reply: str) -> OutputSanitizeResult:
    """
    Apply deterministic post-generation sanitization.

    Steps (in order):
      1. PII redaction.
      2. Unauthorised promise removal.
      3. Internal information blocklist removal.

    Args:
        generated_reply: Raw text produced by the generator model.

    Returns:
        ``OutputSanitizeResult`` with the cleaned reply and redaction counts.
    """
    text = generated_reply.strip()
    pii_count = promise_count = internal_count = 0

    # ── 1. PII redaction ──────────────────────────────────────────────
    for pattern, replacement in _PII_PATTERNS:
        text, n = pattern.subn(replacement, text)
        pii_count += n

    # ── 2. Promise language removal ───────────────────────────────────
    for pattern, replacement in _PROMISE_PATTERNS:
        text, n = pattern.subn(replacement, text)
        promise_count += n

    # ── 3. Internal info blocklist ────────────────────────────────────
    for pattern, replacement in _INTERNAL_BLOCKLIST:
        text, n = pattern.subn(replacement, text)
        internal_count += n

    result = OutputSanitizeResult(
        sanitized_reply=text,
        pii_redactions=pii_count,
        promise_redactions=promise_count,
        internal_redactions=internal_count,
    )

    if result.was_modified:
        logger.info(
            f'"output_sanitizer: pii={pii_count} promises={promise_count} '
            f'internal={internal_count}"'
        )

    return result
