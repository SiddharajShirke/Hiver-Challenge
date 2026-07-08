"""
app/evaluator/metrics/semantic_similarity.py
---------------------------------------------
Computes cosine similarity between the embeddings of the generated reply
and the ground-truth reply using a sentence-transformer model.

Model: ``all-MiniLM-L6-v2`` — compact, fast, and well-calibrated for
sentence-level semantic similarity.  Loaded lazily on first call so the
heavy model initialisation does not block application startup.

Returns a ``MetricScore`` with score in [0, 1].
"""

from __future__ import annotations

import numpy as np
from app.core.logging import get_logger
from app.schemas.evaluation import MetricScore

logger = get_logger(__name__)

_MODEL = None
_MODEL_NAME = "all-MiniLM-L6-v2"


def _get_model():
    """Lazy-load the sentence transformer model (singleton)."""
    global _MODEL
    if _MODEL is None:
        from sentence_transformers import SentenceTransformer
        logger.info(f'"semantic_similarity: loading model {_MODEL_NAME}"')
        _MODEL = SentenceTransformer(_MODEL_NAME)
        logger.info('"semantic_similarity: model loaded"')
    return _MODEL


def compute_semantic_similarity(
    generated_reply: str,
    ground_truth_reply: str,
) -> MetricScore:
    """
    Compute cosine similarity between the two reply embeddings.

    Args:
        generated_reply:    The reply produced by the generation pipeline.
        ground_truth_reply: The held-out reference answer.

    Returns:
        ``MetricScore`` with ``metric_name="semantic_similarity"``,
        score in [0, 1].
    """
    model = _get_model()

    embeddings = model.encode(
        [generated_reply, ground_truth_reply],
        convert_to_numpy=True,
        normalize_embeddings=True,  # pre-normalised: dot product == cosine similarity
    )

    # With normalised embeddings cosine sim = dot product.
    similarity = float(np.dot(embeddings[0], embeddings[1]))
    # Clamp to [0, 1] — negative similarity is treated as 0.
    similarity = max(0.0, min(1.0, similarity))

    logger.info(f'"semantic_similarity: score={similarity:.4f}"')

    return MetricScore(
        metric_name="semantic_similarity",
        score=similarity,
        details={"cosine_similarity_raw": float(np.dot(embeddings[0], embeddings[1]))},
    )
