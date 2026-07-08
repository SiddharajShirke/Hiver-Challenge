"""
app/evaluator/metrics/rouge_score.py
--------------------------------------
Computes ROUGE-L (and ROUGE-1, ROUGE-2 as sub-scores) between the generated
reply and the ground-truth reply using the ``rouge-score`` library.

ROUGE-L measures longest-common-subsequence recall/precision — it is the
standard lexical overlap metric for summarisation / reply generation tasks.

Returns a ``MetricScore`` with the ROUGE-L F1 score as the primary score
and ROUGE-1 / ROUGE-2 F1 stored in ``details`` for traceability.
"""

from __future__ import annotations

from rouge_score import rouge_scorer

from app.core.logging import get_logger
from app.schemas.evaluation import MetricScore

logger = get_logger(__name__)

# Instantiate scorer once — it's lightweight.
_SCORER = rouge_scorer.RougeScorer(
    ["rouge1", "rouge2", "rougeL"],
    use_stemmer=True,
)


def compute_rouge(
    generated_reply: str,
    ground_truth_reply: str,
) -> MetricScore:
    """
    Compute ROUGE scores between the generated and reference replies.

    ``rouge_scorer.score(target, prediction)`` convention:
      - First arg  = reference (ground truth)
      - Second arg = hypothesis (generated)

    Args:
        generated_reply:    The reply produced by the generation pipeline.
        ground_truth_reply: The held-out reference answer.

    Returns:
        ``MetricScore`` with ``metric_name="rouge_l"``,
        primary score = ROUGE-L F1,
        details = {"rouge1": ..., "rouge2": ..., "rougeL": ...}.
    """
    scores = _SCORER.score(ground_truth_reply, generated_reply)

    rouge1 = round(scores["rouge1"].fmeasure, 4)
    rouge2 = round(scores["rouge2"].fmeasure, 4)
    rouge_l = round(scores["rougeL"].fmeasure, 4)

    logger.info(
        f'"rouge_score: rouge1={rouge1} rouge2={rouge2} rougeL={rouge_l}"'
    )

    return MetricScore(
        metric_name="rouge_l",
        score=rouge_l,
        details={"rouge1": rouge1, "rouge2": rouge2, "rougeL": rouge_l},
    )
