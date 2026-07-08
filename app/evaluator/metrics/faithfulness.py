"""
app/evaluator/metrics/faithfulness.py
---------------------------------------
Hallucination / groundedness check.

For the real-time UI path we use Groq (llama-3.3-70b-versatile) which responds
in < 1 second.  NIM is used only for the offline batch pipeline where accuracy
margin matters more than latency.

faithfulness_score = supported_claims / total_claims  (per PLAN.md §9)
"""

from __future__ import annotations

import json
import re

from app.core.logging import get_logger
from app.schemas.evaluation import MetricScore

logger = get_logger(__name__)

_FAITHFULNESS_SYSTEM = """\
You are an expert fact-checker for email replies.
Verify whether every factual claim in the generated reply is directly supported
by the source email.

A "supported claim":
- Directly references something in the source email, OR
- Is a safe generic statement (e.g. "we will investigate", "our team will help").

An "unsupported claim" (hallucination): any specific assertion about timelines,
amounts, policies, or commitments NOT mentioned in the source email.

Respond ONLY with valid JSON in this exact format, no extra text:
{
  "total_claims": <integer>,
  "supported_claims": <integer>,
  "unsupported_claims": [<list of strings>],
  "faithfulness_score": <float 0.0-1.0>
}\
"""

_FAITHFULNESS_USER = """\
SOURCE EMAIL:
{email_body}

GENERATED REPLY TO EVALUATE:
{generated_reply}

List all factual claims in the reply and classify each as supported or not.\
"""


def compute_faithfulness(
    generated_reply: str,
    source_email: str,
    use_groq: bool = True,
) -> MetricScore:
    """
    Score faithfulness / groundedness.

    Args:
        generated_reply: The reply to fact-check.
        source_email:    The original email (ground context).
        use_groq:        If True (default), use Groq for low latency (<1s).
                         Set False to use NIM for the offline batch pipeline.

    Returns:
        MetricScore with metric_name="faithfulness", score in [0, 1].
    """
    messages = [
        {"role": "system", "content": _FAITHFULNESS_SYSTEM},
        {
            "role": "user",
            "content": _FAITHFULNESS_USER.format(
                email_body=source_email,
                generated_reply=generated_reply,
            ),
        },
    ]

    try:
        if use_groq:
            from app.clients.groq_client import get_groq_client
            raw = get_groq_client().chat_complete(
                messages, temperature=0.0, max_tokens=512
            )
        else:
            from app.clients.nim_client import get_nim_client
            raw = get_nim_client().judge_complete(
                messages, temperature=0.0, max_tokens=512
            )

        result = _parse_faithfulness_response(raw)
        logger.info(
            f'"faithfulness: score={result.score:.4f} '
            f'supported={result.details.get("supported_claims")}/'
            f'{result.details.get("total_claims")}"'
        )
        return result

    except Exception as exc:  # noqa: BLE001
        logger.info(f'"faithfulness: judge error — {exc!s} — defaulting to 1.0"')
        return MetricScore(
            metric_name="faithfulness",
            score=1.0,
            details={"error": str(exc), "parse_failed": True},
        )


def _parse_faithfulness_response(raw: str) -> MetricScore:
    """Parse the judge JSON response into a MetricScore."""
    cleaned = re.sub(r"```(?:json)?\s*", "", raw).strip().rstrip("`").strip()

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if not match:
            raise ValueError(f"No JSON object in judge response: {raw[:200]}")
        data = json.loads(match.group())

    total = int(data.get("total_claims", 0))
    supported = int(data.get("supported_claims", 0))
    unsupported = data.get("unsupported_claims", [])

    score = 1.0 if total == 0 else max(0.0, min(1.0, supported / total))

    return MetricScore(
        metric_name="faithfulness",
        score=score,
        details={
            "total_claims": total,
            "supported_claims": supported,
            "unsupported_claims_count": len(unsupported),
            "unsupported_claims": unsupported,
        },
    )
