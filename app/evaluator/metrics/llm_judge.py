"""
app/evaluator/metrics/llm_judge.py
------------------------------------
LLM-as-a-Judge holistic quality scorer.

For the real-time UI path we use Groq (llama-3.3-70b-versatile, < 1s).
NIM (meta/llama-3.1-70b-instruct) is used only in the offline batch pipeline.

5-dimension rubric per PLAN.md §2:
  relevance, tone_match, completeness, correctness, professionalism (each 1–5)
  → mean normalised to [0, 1]
"""

from __future__ import annotations

import json
import re

from app.core.logging import get_logger
from app.schemas.evaluation import MetricScore

logger = get_logger(__name__)

_JUDGE_SYSTEM = """\
You are an expert quality evaluator for email replies.
Score the reply on 5 dimensions using the rubric below.

SCORING RUBRIC (score each dimension 1-5):
  relevance:       1=completely off-topic, 5=directly addresses all concerns
  tone_match:      1=completely wrong tone, 5=tone perfectly matches expectation
  completeness:    1=ignores major points, 5=fully addresses all points raised
  correctness:     1=contains factual errors, 5=fully accurate and grounded
  professionalism: 1=unprofessional, 5=highly professional and appropriate

Respond ONLY with valid JSON, no extra text:
{
  "relevance": <1-5>,
  "tone_match": <1-5>,
  "completeness": <1-5>,
  "correctness": <1-5>,
  "professionalism": <1-5>,
  "overall_mean": <float>,
  "justification": "<one short paragraph>"
}\
"""

_JUDGE_USER = """\
SOURCE EMAIL:
{email_body}

EXPECTED TONE: {tone_expected}

GENERATED REPLY:
{generated_reply}

REFERENCE REPLY:
{ground_truth_reply}

Score the generated reply using the rubric.\
"""


def compute_llm_judge(
    generated_reply: str,
    ground_truth_reply: str,
    source_email: str,
    tone_expected: str | None = None,
    use_groq: bool = True,
) -> MetricScore:
    """
    Score the reply on 5 quality dimensions.

    Args:
        generated_reply:    The reply to evaluate.
        ground_truth_reply: Reference reply for comparison.
        source_email:       Original email.
        tone_expected:      Expected tone hint.
        use_groq:           If True (default), use Groq for low latency (<1s).
                            Set False to use NIM for offline batch runs.

    Returns:
        MetricScore with metric_name="llm_judge", score in [0, 1].
    """
    tone_hint = tone_expected or "professional and empathetic"
    messages = [
        {"role": "system", "content": _JUDGE_SYSTEM},
        {
            "role": "user",
            "content": _JUDGE_USER.format(
                email_body=source_email,
                tone_expected=tone_hint,
                generated_reply=generated_reply,
                ground_truth_reply=ground_truth_reply,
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
                messages, temperature=0.0, max_tokens=1024
            )

        result = _parse_judge_response(raw)
        logger.info(f'"llm_judge: score={result.score:.4f}"')
        return result

    except Exception as exc:  # noqa: BLE001
        logger.info(f'"llm_judge: judge error — {exc!s} — defaulting to 0.5"')
        return MetricScore(
            metric_name="llm_judge",
            score=0.5,
            details={"error": str(exc), "parse_failed": True},
            justification="Judge evaluation failed; neutral score assigned.",
        )


def _parse_judge_response(raw: str) -> MetricScore:
    """Parse rubric JSON into a MetricScore."""
    cleaned = re.sub(r"```(?:json)?\s*", "", raw).strip().rstrip("`").strip()

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if not match:
            raise ValueError(f"No JSON object in judge response: {raw[:200]}")
        data = json.loads(match.group())

    _DIMENSIONS = ["relevance", "tone_match", "completeness", "correctness", "professionalism"]
    dim_scores: dict[str, float] = {}
    for dim in _DIMENSIONS:
        raw_val = float(data.get(dim, 3))
        dim_scores[dim] = max(1.0, min(5.0, raw_val))

    mean_raw = sum(dim_scores.values()) / len(dim_scores)
    normalised = max(0.0, min(1.0, mean_raw / 5.0))

    details = {f"{k}_raw": v for k, v in dim_scores.items()}
    details["overall_mean_raw"] = round(mean_raw, 4)

    return MetricScore(
        metric_name="llm_judge",
        score=normalised,
        details=details,
        justification=data.get("justification", ""),
    )
