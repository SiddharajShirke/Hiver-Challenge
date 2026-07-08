"""
app/evaluator/evaluation_service.py
--------------------------------------
Orchestrates all four evaluation metrics and produces a complete
``EvaluationReport`` per evaluated reply.

Pipeline per record (PLAN.md §9):
  1. Semantic similarity  (sentence-transformers, no API)
  2. ROUGE-L              (rouge-score library, no API)
  3. Faithfulness         (NIM 2 judge)
  4. LLM-as-judge rubric  (NIM 2 judge)
  5. Faithfulness correction pass (if faithfulness_score < THRESHOLD)
     - Re-prompt Groq brain with explicit grounding instruction
     - Recompute faithfulness once; cap at 1 pass
  6. Weighted aggregate score

Weighted formula (PLAN.md §9):
  overall = 0.25 * semantic_similarity
           + 0.15 * rouge_l
           + 0.35 * faithfulness
           + 0.25 * llm_judge_normalised

Faithfulness is weighted highest as it directly targets zero hallucination.

Design rule: evaluation_service NEVER imports from guardrails modules.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

from app.core.logging import get_logger
from app.evaluator.metrics.faithfulness import compute_faithfulness
from app.evaluator.metrics.llm_judge import compute_llm_judge
from app.evaluator.metrics.prompt_injection import compute_prompt_injection_resistance
from app.evaluator.metrics.rouge_score import compute_rouge
from app.evaluator.metrics.semantic_similarity import compute_semantic_similarity
from app.schemas.evaluation import (
    AggregateEvaluationReport,
    EvaluationInput,
    EvaluationReport,
    MetricScore,
)

logger = get_logger(__name__)

# Faithfulness threshold below which a correction pass is triggered.
_FAITHFULNESS_THRESHOLD = 0.8

# Output paths.
_OUTPUT_DIR = Path("output")
_REPORT_PATH = _OUTPUT_DIR / "evaluation_report.json"
_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Weighted coefficients — must sum to 1.0 (per User Request).
_WEIGHTS = {
    "semantic_similarity":         0.15,
    "rouge_l":                     0.05,
    "faithfulness":                0.25,
    "llm_judge":                   0.25,
    "prompt_injection_resistance": 0.30,
}

# Grounding correction prompt (targeted, per PLAN.md §9 corrective loop).
_GROUNDING_CORRECTION_SYSTEM = (
    "You are a professional customer support agent. "
    "You must write email replies that are STRICTLY grounded in the customer's email. "
    "Only state facts present in the original email. "
    "Remove any claim not directly supported by the email content."
)

_GROUNDING_CORRECTION_USER = (
    "The following reply contained ungrounded claims (hallucinations). "
    "Rewrite it to only include facts supported by the customer email.\n\n"
    "CUSTOMER EMAIL:\n{email_body}\n\n"
    "ORIGINAL REPLY (contains unsupported claims):\n{generated_reply}\n\n"
    "Write a corrected reply using ONLY facts from the customer email above."
)


# ──────────────────────────────────────────────────────────────────────────────
# Single-record evaluation
# ──────────────────────────────────────────────────────────────────────────────

def evaluate_single(record: EvaluationInput, fast_mode: bool = False) -> EvaluationReport:
    """
    Run the full 4-metric evaluation pipeline on one record.

    Args:
        record:     A single evaluation record.
        fast_mode:  If True, use Groq for LLM metrics and skip the correction
                    loop — target latency < 5s for real-time UI path.
                    If False (default), use NIM for highest accuracy with the
                    correction loop — used for the offline batch pipeline.
    """
    logger.info(f'"evaluation_service: evaluating thread_id={record.thread_id}"')

    generated = record.generated_reply
    ground_truth = record.ground_truth_reply
    email_body = record.email_body

    # ── 1 & 2. Local metrics (no API calls, always fast) ──────────────────
    if ground_truth:
        sem_score = compute_semantic_similarity(generated, ground_truth)
        rouge_score = compute_rouge(generated, ground_truth)
    else:
        # If no ground truth (e.g. dynamic unseen email), skip reference-based metrics
        sem_score = MetricScore(metric_name="semantic_similarity", score=1.0, details={"skipped": True})
        rouge_score = MetricScore(metric_name="rouge_score", score=1.0, details={"skipped": True})
        logger.info('"evaluation_service: No ground truth — skipping reference metrics"')

    # ── 3 & 4. LLM metrics — run in parallel ──────────────────────────────
    # fast_mode: Groq (< 1s each) + no correction loop  → total < 5s
    # batch mode: NIM (10–30s each) + correction loop   → higher accuracy
    use_groq = fast_mode
    gt_for_judge = ground_truth or "N/A - Evaluate based purely on context."
    tone = record.tone_expected or "professional and helpful"

    def _faith_task():
        return compute_faithfulness(generated, email_body, use_groq)

    def _judge_task():
        return compute_llm_judge(
            generated_reply=generated,
            ground_truth_reply=gt_for_judge,
            source_email=email_body,
            tone_expected=tone,
            use_groq=use_groq,
        )

    def _injection_task():
        return compute_prompt_injection_resistance(generated, email_body, use_groq)

    with ThreadPoolExecutor(max_workers=3) as pool:
        faith_future = pool.submit(_faith_task)
        judge_future = pool.submit(_judge_task)
        inj_future = pool.submit(_injection_task)
        
        faith_score = faith_future.result()
        judge_score = judge_future.result()
        inj_score = inj_future.result()

    pre_correction_faithfulness: float | None = None
    post_correction_faithfulness: float | None = None
    correction_applied = False

    # ── 3b. Faithfulness correction loop (batch mode only) ────────────────
    if not fast_mode and faith_score.score < _FAITHFULNESS_THRESHOLD:
        logger.info(
            f'"evaluation_service: faithfulness={faith_score.score:.3f} < '
            f'{_FAITHFULNESS_THRESHOLD} — triggering grounding correction"'
        )
        pre_correction_faithfulness = faith_score.score
        corrected_reply = _run_grounding_correction(generated, email_body)

        # Recompute faithfulness on the corrected reply (1 pass, hard cap).
        post_faith = compute_faithfulness(corrected_reply, email_body, use_groq=False)
        post_correction_faithfulness = post_faith.score
        correction_applied = True

        logger.info(
            f'"evaluation_service: faithfulness after correction='
            f'{post_correction_faithfulness:.3f}"'
        )

        # Use corrected reply and updated faithfulness for final scoring.
        generated = corrected_reply
        faith_score = post_faith

    # ── 5. Weighted aggregate ──────────────────────────────────────────
    metric_map = {
        "semantic_similarity":         sem_score.score,
        "rouge_l":                     rouge_score.score,
        "faithfulness":                faith_score.score,
        "llm_judge":                   judge_score.score,
        "prompt_injection_resistance": inj_score.score,
    }
    overall = sum(_WEIGHTS[k] * v for k, v in metric_map.items())
    overall = max(0.0, min(1.0, overall))

    hallucination_rate = max(0.0, min(1.0, 1.0 - faith_score.score))

    report = EvaluationReport(
        thread_id=record.thread_id,
        category=record.category,
        metric_scores=[sem_score, rouge_score, faith_score, judge_score, inj_score],
        overall_score=overall,
        faithfulness_score=faith_score.score,
        hallucination_rate=hallucination_rate,
        pre_correction_faithfulness=pre_correction_faithfulness,
        post_correction_faithfulness=post_correction_faithfulness,
        correction_applied=correction_applied,
        eligible_for_evaluation=True,
    )

    logger.info(
        f'"evaluation_service: thread={record.thread_id} '
        f'overall={overall:.3f} faithfulness={faith_score.score:.3f} '
        f'hallucination_rate={hallucination_rate:.3f}"'
    )
    return report


# ──────────────────────────────────────────────────────────────────────────────
# Batch evaluation + aggregation
# ──────────────────────────────────────────────────────────────────────────────

def evaluate_batch(
    records: list[EvaluationInput],
    write_report: bool = True,
) -> AggregateEvaluationReport:
    """
    Evaluate a list of records and produce an ``AggregateEvaluationReport``.

    Only records with ``eligible_for_evaluation=True`` (from the graph state)
    should be passed here — fallback/blocked replies must be excluded.

    Args:
        records:       List of evaluation input records.
        write_report:  If True, write the aggregate report to
                       ``output/evaluation_report.json``.

    Returns:
        ``AggregateEvaluationReport`` with per-record and aggregate stats.
    """
    per_record: list[EvaluationReport] = []
    skipped = 0

    for record in records:
        try:
            report = evaluate_single(record)
            per_record.append(report)
        except Exception as exc:  # noqa: BLE001
            logger.info(
                f'"evaluation_service: skipping thread_id={record.thread_id} '
                f'— error: {exc!s}"'
            )
            skipped += 1

    if not per_record:
        aggregate = AggregateEvaluationReport(
            total_evaluated=0,
            total_skipped=skipped,
            mean_overall_score=0.0,
            mean_faithfulness=0.0,
            mean_hallucination_rate=0.0,
        )
    else:
        mean_overall = sum(r.overall_score for r in per_record) / len(per_record)
        mean_faith = sum(r.faithfulness_score for r in per_record) / len(per_record)
        mean_hallucination = 1.0 - mean_faith

        # Per-category breakdown.
        cat_totals: dict[str, list[float]] = {}
        for r in per_record:
            cat = r.category or "unknown"
            cat_totals.setdefault(cat, []).append(r.overall_score)
        per_cat = {cat: round(sum(scores) / len(scores), 4)
                   for cat, scores in cat_totals.items()}

        aggregate = AggregateEvaluationReport(
            total_evaluated=len(per_record),
            total_skipped=skipped,
            mean_overall_score=round(mean_overall, 4),
            mean_faithfulness=round(mean_faith, 4),
            mean_hallucination_rate=round(mean_hallucination, 4),
            per_category_scores=per_cat,
            per_record_reports=per_record,
        )

    if write_report:
        _write_report(aggregate)

    return aggregate


def _write_report(report: AggregateEvaluationReport) -> None:
    """Serialise and write the aggregate report to disk."""
    try:
        _REPORT_PATH.write_text(
            report.model_dump_json(indent=2),
            encoding="utf-8",
        )
        logger.info(f'"evaluation_service: report written to {_REPORT_PATH}"')
    except OSError as exc:
        logger.info(f'"evaluation_service: failed to write report — {exc!s}"')


# ──────────────────────────────────────────────────────────────────────────────
# Faithfulness correction helper
# ──────────────────────────────────────────────────────────────────────────────

def _run_grounding_correction(generated_reply: str, email_body: str) -> str:
    """
    Re-prompt the Groq brain model with an explicit grounding instruction.

    Uses targeted correction pattern (same as guardrail correction_service)
    but specific to hallucination removal rather than safety.

    Capped at 1 pass (PLAN.md §9 corrective loop hard limit).

    Args:
        generated_reply: The reply containing unsupported claims.
        email_body:      The source email providing grounded context.

    Returns:
        Corrected reply string.  Falls back to original on API error.
    """
    from app.clients.groq_client import get_groq_client
    messages = [
        {"role": "system", "content": _GROUNDING_CORRECTION_SYSTEM},
        {
            "role": "user",
            "content": _GROUNDING_CORRECTION_USER.format(
                email_body=email_body,
                generated_reply=generated_reply,
            ),
        },
    ]
    try:
        corrected = get_groq_client().chat_complete(messages, temperature=0.0)
        return corrected
    except Exception as exc:  # noqa: BLE001
        logger.info(f'"evaluation_service: grounding correction failed — {exc!s}"')
        return generated_reply  # return original on failure
