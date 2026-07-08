"""
app/schemas/evaluation.py
--------------------------
Pydantic models for evaluation pipeline inputs and outputs.

Design rule: evaluation schemas must NEVER import from guardrail schemas
(and vice-versa) — per PLAN.md §11, the two pipelines are fully decoupled.
"""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator


class EvaluationInput(BaseModel):
    """
    A single record from eval_set.json that enters the evaluation pipeline.

    Attributes:
        thread_id:         Correlates back to the generation request.
        email_body:        Original email text (used for faithfulness check).
        generated_reply:   The reply produced by the generation pipeline.
        ground_truth_reply: The reference answer held out from few-shot examples.
        category:          Email intent category for per-category breakdowns.
        tone_expected:     Expected tone (e.g. "empathetic", "formal") used
                           by the LLM-as-judge rubric.
    """

    thread_id: str = Field(..., description="Session ID for correlation.")
    email_body: str = Field(..., min_length=10, description="Original incoming email.")
    generated_reply: str = Field(..., min_length=1, description="Reply to evaluate.")
    ground_truth_reply: Optional[str] = Field(None, description="Reference answer. Looked up dynamically if missing.")
    category: Optional[str] = Field(default=None, description="Email category.")
    tone_expected: Optional[str] = Field(
        default=None,
        description="Expected tone for LLM-judge rubric (e.g. 'empathetic').",
    )


class MetricScore(BaseModel):
    """
    Score for a single evaluation metric.

    Attributes:
        metric_name:  Canonical name of the metric (e.g. "semantic_similarity").
        score:        Normalised score in [0.0, 1.0].
        details:      Optional dict of sub-scores or raw values for
                      traceability (e.g. {"rouge1": 0.4, "rougeL": 0.35}).
        justification: Free-text explanation produced by NIM judge (only
                       present for llm_judge metric).
    """

    metric_name: str = Field(..., description="Name of the evaluation metric.")
    score: float = Field(..., ge=0.0, le=1.0, description="Normalised score [0, 1].")
    details: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Raw sub-scores or intermediate values.",
    )
    justification: Optional[str] = Field(
        default=None,
        description="NIM judge written justification (for llm_judge metric only).",
    )

    @field_validator("score", mode="before")
    @classmethod
    def clamp_score(cls, value: float) -> float:
        """Ensure score is always in [0, 1] regardless of raw model output."""
        return max(0.0, min(1.0, float(value)))


class EvaluationReport(BaseModel):
    """
    Full evaluation report for a single generated reply.

    Attributes:
        thread_id:            Session ID.
        category:             Email category.
        metric_scores:        One MetricScore per metric computed.
        overall_score:        Weighted aggregate per PLAN.md §9 formula.
        faithfulness_score:   Extracted faithfulness for headline reporting.
        hallucination_rate:   1 − faithfulness_score (headline metric).
        pre_correction_faithfulness: Faithfulness before grounding correction
                                     pass (None if no correction was needed).
        post_correction_faithfulness: Faithfulness after correction pass.
        correction_applied:   True when a faithfulness correction pass ran.
        eligible_for_evaluation: Echoed from graph state; must be True for this
                                 record to exist (fallbacks are excluded).
    """

    thread_id: str
    category: Optional[str] = None
    metric_scores: List[MetricScore] = Field(default_factory=list)
    overall_score: float = Field(..., ge=0.0, le=1.0)
    faithfulness_score: float = Field(..., ge=0.0, le=1.0)
    hallucination_rate: float = Field(..., ge=0.0, le=1.0)
    pre_correction_faithfulness: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Faithfulness score before the grounding correction pass.",
    )
    post_correction_faithfulness: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Faithfulness score after the grounding correction pass.",
    )
    correction_applied: bool = Field(
        default=False,
        description="True when faithfulness correction was triggered and ran.",
    )
    eligible_for_evaluation: bool = True


class AggregateEvaluationReport(BaseModel):
    """
    System-level summary over all evaluated records.

    Written to output/evaluation_report.json at the end of the pipeline.

    Attributes:
        total_evaluated:        Number of records that entered evaluation.
        total_skipped:          Records excluded (flagged / fallback).
        mean_overall_score:     Mean of overall_score across all records.
        mean_faithfulness:      Mean faithfulness — primary accuracy metric.
        mean_hallucination_rate: 1 − mean_faithfulness (headline output).
        per_category_scores:    Mean overall_score broken down by category.
        per_record_reports:     Full EvaluationReport for every evaluated record.
    """

    total_evaluated: int = Field(..., ge=0)
    total_skipped: int = Field(..., ge=0)
    mean_overall_score: float = Field(..., ge=0.0, le=1.0)
    mean_faithfulness: float = Field(..., ge=0.0, le=1.0)
    mean_hallucination_rate: float = Field(..., ge=0.0, le=1.0)
    per_category_scores: Dict[str, float] = Field(default_factory=dict)
    per_record_reports: List[EvaluationReport] = Field(default_factory=list)
