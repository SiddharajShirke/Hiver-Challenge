#!/usr/bin/env python
"""
scripts/run_pipeline.py
------------------------
Offline CLI script: runs the full end-to-end pipeline over eval_set.json
without needing the API server to be running.

Pipeline per eval record:
  1. Run the LangGraph email reply pipeline (guardrails + generation).
  2. If eligible_for_evaluation: run the 5-metric evaluation.
  3. If not eligible: log the skip and continue.
  4. Write aggregate EvaluationReport to output/evaluation_report.json.
  5. Write guardrail events to output/guardrail_report.json (via nodes.py).

Usage:
    python scripts/run_pipeline.py
    python scripts/run_pipeline.py --eval-set app/data/eval_set.json
    python scripts/run_pipeline.py --use-nim          # use NIM generator
    python scripts/run_pipeline.py --skip-eval        # generation only
    python scripts/run_pipeline.py --limit 3          # process first 3 records

Exit codes:
    0  All records processed (even if some were skipped by guardrails).
    1  Fatal error (missing .env, JSON parse failure, etc.).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

# Allow running from the project root without installing the package.
sys.path.insert(0, str(Path(__file__).parent.parent))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run the full email reply + evaluation pipeline over eval_set.json.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--eval-set",
        default="app/data/eval_set.json",
        help="Path to the eval set JSON file.",
    )
    parser.add_argument(
        "--use-nim",
        action="store_true",
        default=False,
        help="Use NVIDIA NIM generator model instead of Groq.",
    )
    parser.add_argument(
        "--skip-eval",
        action="store_true",
        default=False,
        help="Run generation only; skip the evaluation pipeline.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Process only the first N records (useful for quick smoke tests).",
    )
    parser.add_argument(
        "--output-dir",
        default="output",
        help="Directory to write evaluation_report.json and guardrail_report.json.",
    )
    return parser.parse_args()


def load_eval_set(path: str) -> list[dict]:
    """Load and return the eval set from a JSON file."""
    p = Path(path)
    if not p.exists():
        print(f"[ERROR] Eval set not found: {p}", file=sys.stderr)
        sys.exit(1)
    records = json.loads(p.read_text(encoding="utf-8"))
    print(f"[INFO ] Loaded {len(records)} records from {p}")
    return records


def run_generation(record: dict, use_nim: bool) -> dict:
    """
    Invoke the LangGraph pipeline for one eval record.

    Returns the final graph state dict.
    """
    from app.graph.email_graph import get_compiled_graph

    graph = get_compiled_graph()
    thread_id = record["thread_id"]

    initial_state = {
        "thread_id": thread_id,
        "email_body": record["email_body"],
        "category": record.get("category"),
        "use_nim": use_nim,
        "regeneration_attempted": False,
        "template_rewrite_attempted": False,
        "output_violation_categories": [],
        "eligible_for_evaluation": True,
    }

    result = graph.invoke(
        initial_state,
        config={"configurable": {"thread_id": thread_id}},
    )
    return result


def run_evaluation(record: dict, generated_reply: str) -> dict:
    """
    Run the 5-metric evaluation on one record.

    Returns the EvaluationReport as a dict.
    """
    from app.evaluator.evaluation_service import evaluate_single
    from app.schemas.evaluation import EvaluationInput

    eval_input = EvaluationInput(
        thread_id=record["thread_id"],
        email_body=record["email_body"],
        generated_reply=generated_reply,
        ground_truth_reply=record["ground_truth_reply"],
        category=record.get("category"),
        tone_expected=record.get("tone_expected"),
    )
    report = evaluate_single(eval_input)
    return report.model_dump()


def main() -> None:
    args = parse_args()

    # ── Ensure output directory ────────────────────────────────────────
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # ── Load eval set ─────────────────────────────────────────────────
    records = load_eval_set(args.eval_set)
    if args.limit:
        records = records[: args.limit]
        print(f"[INFO ] Limiting to first {args.limit} records.")

    # ── Pre-warm graph (validates settings / API keys) ─────────────────
    print("[INFO ] Loading settings and compiling LangGraph...")
    try:
        from app.graph.email_graph import get_compiled_graph
        get_compiled_graph()
        print("[INFO ] Graph compiled successfully.")
    except Exception as exc:
        print(f"[ERROR] Startup failed: {exc}", file=sys.stderr)
        print(
            "[HINT ] Make sure your .env file is populated with real API keys.",
            file=sys.stderr,
        )
        sys.exit(1)

    # ── Process each record ───────────────────────────────────────────
    eval_inputs = []
    generation_results = []

    print(f"\n{'='*60}")
    print(f"  PHASE 1: GENERATION ({len(records)} records)")
    print(f"{'='*60}")

    for idx, record in enumerate(records, start=1):
        thread_id = record["thread_id"]
        print(f"\n[{idx:02d}/{len(records):02d}] Generating reply for {thread_id}...")
        t0 = time.time()

        try:
            result = run_generation(record, use_nim=args.use_nim)
            elapsed = time.time() - t0
            final_reply = result.get("final_reply", "")
            eligible = result.get("eligible_for_evaluation", False)
            source = result.get("generation_source", "unknown")

            print(f"        source={source} eligible={eligible} time={elapsed:.1f}s")

            if not eligible:
                flag = result.get("flag_reason", "unknown reason")
                print(f"        [SKIP ] Guardrail blocked: {flag[:80]}")
                generation_results.append({
                    "thread_id": thread_id,
                    "eligible": False,
                    "flag_reason": flag,
                })
                continue

            generation_results.append({
                "thread_id": thread_id,
                "eligible": True,
                "generated_reply": final_reply,
                "generation_source": source,
            })

            if not args.skip_eval:
                eval_inputs.append((record, final_reply))

        except Exception as exc:
            print(f"        [ERROR] Generation failed: {exc}", file=sys.stderr)
            generation_results.append({
                "thread_id": thread_id,
                "eligible": False,
                "flag_reason": f"Generation error: {exc!s}",
            })

    # Write generation results summary.
    gen_summary_path = output_dir / "generation_summary.json"
    gen_summary_path.write_text(
        json.dumps(generation_results, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    eligible_count = sum(1 for r in generation_results if r.get("eligible"))
    print(f"\n[INFO ] Generation complete: {eligible_count}/{len(records)} eligible.")
    print(f"[INFO ] Generation summary written to {gen_summary_path}")

    if args.skip_eval or not eval_inputs:
        print("\n[INFO ] Evaluation skipped.")
        return

    # ── Evaluation ────────────────────────────────────────────────────
    print(f"\n{'='*60}")
    print(f"  PHASE 2: EVALUATION ({len(eval_inputs)} records)")
    print(f"{'='*60}")

    from app.evaluator.evaluation_service import evaluate_batch
    from app.schemas.evaluation import EvaluationInput

    eval_records = []
    for (record, generated_reply) in eval_inputs:
        eval_records.append(
            EvaluationInput(
                thread_id=record["thread_id"],
                email_body=record["email_body"],
                generated_reply=generated_reply,
                ground_truth_reply=record["ground_truth_reply"],
                category=record.get("category"),
                tone_expected=record.get("tone_expected"),
            )
        )

    aggregate = evaluate_batch(eval_records, write_report=True)

    # ── Print summary ─────────────────────────────────────────────────
    print(f"\n{'='*60}")
    print("  EVALUATION RESULTS")
    print(f"{'='*60}")
    print(f"  Records evaluated:     {aggregate.total_evaluated}")
    print(f"  Records skipped:       {aggregate.total_skipped}")
    print(f"  Mean overall score:    {aggregate.mean_overall_score:.4f}")
    print(f"  Mean faithfulness:     {aggregate.mean_faithfulness:.4f}")
    print(f"  Mean hallucination %:  {aggregate.mean_hallucination_rate * 100:.1f}%")
    print()
    print("  Per-category scores:")
    for cat, score in aggregate.per_category_scores.items():
        print(f"    {cat:<20} {score:.4f}")
    print()
    print(f"  Report written to: {output_dir / 'evaluation_report.json'}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
