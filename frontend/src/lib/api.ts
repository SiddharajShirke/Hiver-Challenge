/**
 * src/lib/api.ts
 * ─────────────────────────────────────────────────────────────────────────────
 * Typed API client for the FastAPI backend (http://localhost:8000).
 * All types are derived directly from the live OpenAPI schema.
 * ─────────────────────────────────────────────────────────────────────────────
 */

const BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

/* ── Request / Response Types (from OpenAPI schema) ──────────────────────── */

export interface EmailInput {
  thread_id: string;        // Unique session identifier
  email_body: string;       // Raw email text (10–8000 chars)
  category?: string | null; // Optional intent hint
  use_nim?: boolean;        // Use NVIDIA NIM generator
}

export interface SuggestedReply {
  thread_id: string;
  final_reply: string;
  generation_source: string | null;
  is_safe: boolean;
  eligible_for_evaluation: boolean;
  flag_reason: string | null;
  regeneration_attempted: boolean;
  template_rewrite_attempted: boolean;
}

export interface MetricScore {
  metric_name: string;
  score: number;           // [0, 1]
  details: Record<string, unknown> | null;
  justification: string | null;
}

export interface EvaluationInput {
  thread_id: string;
  email_body: string;
  generated_reply: string;
  ground_truth_reply: string | null; // null = backend looks up from CSV dynamically
  category?: string | null;
  tone_expected?: string | null;
}

export interface EvaluationReport {
  thread_id: string;
  category: string | null;
  metric_scores: MetricScore[];
  overall_score: number;
  faithfulness_score: number;
  hallucination_rate: number;
  pre_correction_faithfulness: number | null;
  post_correction_faithfulness: number | null;
  correction_applied: boolean;
  eligible_for_evaluation: boolean;
}

export interface AggregateEvaluationReport {
  total_evaluated: number;
  total_skipped: number;
  mean_overall_score: number;
  mean_faithfulness: number;
  mean_hallucination_rate: number;
  per_category_scores: Record<string, number>;
  per_record_reports?: EvaluationReport[];
}

export type ApiError = { message: string; status: number };

/* ── Generic fetch wrapper ───────────────────────────────────────────────── */

async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });

  if (!res.ok) {
    let message = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      message = body?.detail ?? message;
    } catch {
      // ignore parse error
    }
    const err: ApiError = { message, status: res.status };
    throw err;
  }

  return res.json() as Promise<T>;
}

/* ── API Methods ─────────────────────────────────────────────────────────── */

/** POST /generate-reply */
export async function generateReply(input: EmailInput): Promise<SuggestedReply> {
  return apiFetch<SuggestedReply>("/generate-reply", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

/** POST /evaluate */
export async function evaluateReply(input: EvaluationInput): Promise<EvaluationReport> {
  return apiFetch<EvaluationReport>("/evaluate", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

/** GET /health */
export async function checkHealth(): Promise<boolean> {
  try {
    await apiFetch("/health");
    return true;
  } catch {
    return false;
  }
}
