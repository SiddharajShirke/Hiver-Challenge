"""
app/routers/evaluate.py
------------------------
FastAPI router for the evaluation endpoints.

POST /evaluate
  - Runs the full 4-metric evaluation pipeline on a single provided record.
  - Ground truth is resolved dynamically from emails_dataset.csv via
    fuzzy nearest-neighbor matching (SequenceMatcher) — guaranteeing
    Semantic Similarity + ROUGE-L ALWAYS produce a real score for ANY email,
    including completely unseen ones not in the dataset.
  - Returns an EvaluationReport.

GET /evaluate/report
  - Reads and returns the most recently written aggregate evaluation report
    from output/evaluation_report.json.

Design rule: evaluation endpoints do NOT call the generation graph.
They receive an already-generated reply and evaluate it.
"""

from __future__ import annotations

import csv
import json
from difflib import SequenceMatcher
from pathlib import Path

from fastapi import APIRouter, HTTPException, status

from app.core.logging import get_logger
from app.evaluator.evaluation_service import evaluate_single
from app.schemas.evaluation import AggregateEvaluationReport, EvaluationInput, EvaluationReport

logger = get_logger(__name__)

router = APIRouter(tags=["Evaluation"])

_REPORT_PATH = Path("output") / "evaluation_report.json"
_CSV_PATH    = Path("emails_dataset.csv")

# Cache the dataset rows at module level (loaded once on first request)
_CSV_ROWS: list[dict] = []


def _load_csv_rows() -> list[dict]:
    """Load and cache CSV rows on first call."""
    global _CSV_ROWS
    if not _CSV_ROWS and _CSV_PATH.exists():
        with open(_CSV_PATH, "r", encoding="utf-8") as f:
            _CSV_ROWS = list(csv.DictReader(f))
    return _CSV_ROWS


def _word_similarity(a: str, b: str) -> float:
    """
    Word-level SequenceMatcher ratio.
    Caps both strings at 100 words so it stays fast even for very long emails.
    Returns a float in [0, 1].
    """
    a_w = " ".join(a.lower().split()[:100])
    b_w = " ".join(b.lower().split()[:100])
    return SequenceMatcher(None, a_w, b_w).ratio()


def _find_nearest_neighbor(email_body: str) -> dict | None:
    """
    Find the most similar row in emails_dataset.csv for a given email body.

    Uses word-level SequenceMatcher to score every row and returns the best
    match.  Even for a totally novel email this always returns a row, so
    Semantic Similarity and ROUGE-L are never skipped (N/A).

    Returns the row dict or None if the CSV is empty/missing.
    """
    rows = _load_csv_rows()
    if not rows:
        return None
    return max(rows, key=lambda r: _word_similarity(email_body, r.get("email_body", "")))


@router.post(
    "/evaluate",
    response_model=EvaluationReport,
    status_code=status.HTTP_200_OK,
    summary="Evaluate a single generated reply",
    description=(
        "Runs all 5 metrics: prompt injection resistance (Groq judge), semantic similarity (MiniLM), "
        "ROUGE-L, faithfulness (Groq judge), and LLM-as-judge rubric. "
        "Ground truth is resolved dynamically via fuzzy nearest-neighbor "
        "matching against emails_dataset.csv — all 5 metrics always score."
    ),
)
async def evaluate_endpoint(payload: EvaluationInput) -> EvaluationReport:
    """
    Run the full evaluation pipeline on a single record.

    Ground-truth resolution strategy (fully dynamic, zero hard-coding):
    1. If the caller supplied ground_truth_reply, use it as-is.
    2. Otherwise, find the NEAREST NEIGHBOR row in emails_dataset.csv
       using word-level SequenceMatcher ratio.
    3. The nearest neighbor is ALWAYS found (even for novel emails), so
       Semantic Similarity and ROUGE-L always return a real number.
    4. The match type (exact / fuzzy with similarity score) is logged for
       full transparency in the evaluation audit trail.
    """
    logger.info(f'"evaluate_endpoint: thread_id={payload.thread_id}"')
    try:
        # ── Dynamic nearest-neighbor ground-truth resolution ──────────────
        if not payload.ground_truth_reply:
            best = _find_nearest_neighbor(payload.email_body.strip())
            if best:
                sim = _word_similarity(payload.email_body.strip(), best.get("email_body", ""))
                payload.ground_truth_reply = best.get("ground_truth_reply", "").strip()

                # Only override tone if not already set
                if not payload.tone_expected:
                    payload.tone_expected = best.get("tone_expected", "").strip()

                match_type = "exact" if sim > 0.85 else f"nearest-neighbor (sim={sim:.2f})"
                logger.info(
                    f'"evaluate_endpoint: ground-truth resolved via {match_type} '
                    f'| matched_category={best.get("category", "?")} '
                    f'| thread={payload.thread_id}"'
                )
            else:
                logger.info(f'"evaluate_endpoint: CSV unavailable, faithfulness-only mode"')

        report = evaluate_single(payload, fast_mode=True)
        return report

    except Exception as exc:  # noqa: BLE001
        logger.info(f'"evaluate_endpoint: error — {exc!s}"')
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Evaluation error: {exc!s}",
        ) from exc


@router.get(
    "/evaluate/report",
    response_model=AggregateEvaluationReport,
    status_code=status.HTTP_200_OK,
    summary="Retrieve the aggregate evaluation report",
    description=(
        "Returns the most recently written aggregate evaluation report from "
        "output/evaluation_report.json. Run scripts/run_pipeline.py first to "
        "generate this report."
    ),
)
async def get_report_endpoint() -> AggregateEvaluationReport:
    """
    Read and return the aggregate evaluation report from disk.

    Returns:
        AggregateEvaluationReport parsed from JSON.

    Raises:
        HTTPException 404: If no report file exists yet.
        HTTPException 500: If the report file is malformed.
    """
    if not _REPORT_PATH.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                "No evaluation report found. "
                "Run `python scripts/run_pipeline.py` to generate one."
            ),
        )

    try:
        data = json.loads(_REPORT_PATH.read_text(encoding="utf-8"))
        return AggregateEvaluationReport(**data)
    except (json.JSONDecodeError, TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Report file is malformed: {exc!s}",
        ) from exc
