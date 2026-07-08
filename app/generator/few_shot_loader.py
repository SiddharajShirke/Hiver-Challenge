"""
app/generator/few_shot_loader.py
----------------------------------
Loads ``app/data/few_shot_pool.json`` at module initialisation and exposes
a single function that returns category-matched few-shot examples.

Design decisions:
  - JSON is read once and cached in a module-level dict keyed by category.
  - If the exact category has no examples, falls back to "default" (any category).
  - Returns at most ``max_examples`` (default 2) to keep prompt length bounded.
  - The eval set (eval_set.json) is NEVER loaded here — strict separation
    between training/few-shot data and held-out evaluation data.
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from app.core.logging import get_logger

logger = get_logger(__name__)

# ──────────────────────────────────────────────────────────────────────────────
# Module-level data loading (runs once on first import)
# ──────────────────────────────────────────────────────────────────────────────

_DATA_FILE = Path(__file__).parent.parent / "data" / "few_shot_pool.json"

# category -> list of example dicts
_POOL: dict[str, list[dict[str, Any]]] = {}
_ALL_EXAMPLES: list[dict[str, Any]] = []


def _load_pool() -> None:
    """Load and index the few-shot pool by category."""
    global _POOL, _ALL_EXAMPLES
    try:
        data = json.loads(_DATA_FILE.read_text(encoding="utf-8"))
        examples: list[dict[str, Any]] = data.get("examples", [])
        _ALL_EXAMPLES = examples

        for ex in examples:
            cat = ex.get("category", "default").lower().strip()
            _POOL.setdefault(cat, []).append(ex)

        logger.info(
            f'"few_shot_loader: loaded {len(examples)} examples across '
            f'{len(_POOL)} categories"'
        )
    except FileNotFoundError:
        logger.info(f'"few_shot_loader: pool file not found at {_DATA_FILE}"')
    except json.JSONDecodeError as exc:
        logger.info(f'"few_shot_loader: JSON parse error — {exc!s}"')


_load_pool()


# ──────────────────────────────────────────────────────────────────────────────
# Public API
# ──────────────────────────────────────────────────────────────────────────────

def get_few_shot_examples(
    category: str | None,
    max_examples: int = 2,
    seed: int | None = None,
) -> list[dict[str, Any]]:
    """
    Return ``max_examples`` few-shot examples matched to the given category.

    Lookup strategy:
      1. Try exact category match (case-insensitive).
      2. Fall back to sampling from the entire pool if no match is found.

    Args:
        category:     Email intent category (e.g. "billing", "support").
                      If None or unrecognised, samples from the full pool.
        max_examples: Maximum number of examples to return (default 2).
        seed:         Optional random seed for reproducibility in tests.

    Returns:
        List of example dicts with ``email_body`` and ``reply`` keys.
    """
    if not _ALL_EXAMPLES:
        logger.info('"few_shot_loader: pool is empty — no examples loaded"')
        return []

    rng = random.Random(seed)
    cat_key = (category or "").lower().strip()
    candidates = _POOL.get(cat_key, _ALL_EXAMPLES)

    # If we have more candidates than needed, sample randomly.
    if len(candidates) <= max_examples:
        selected = candidates
    else:
        selected = rng.sample(candidates, max_examples)

    logger.info(
        f'"few_shot_loader: returning {len(selected)} examples '
        f'for category={cat_key!r}"'
    )
    return selected
