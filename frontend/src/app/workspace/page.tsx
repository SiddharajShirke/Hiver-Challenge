"use client";

import { useState, useCallback, useId } from "react";
import Link from "next/link";
import { ButtonPrimary, ButtonOutline, BadgePill, TextInput } from "@/components";
import {
  generateReply, evaluateReply,
  type SuggestedReply, type EvaluationReport, type MetricScore,
} from "@/lib/api";

/* ── helpers ───────────────────────────────────────────────────────────────── */
function scoreVariant(s: number): "success" | "warning" | "info" {
  if (s >= 0.75) return "success";
  if (s >= 0.5)  return "warning";
  return "info";
}
function pct(n: number) { return `${Math.round((n ?? 0) * 100)}%`; }

const METRIC_LABELS: Record<string, string> = {
  semantic_similarity: "Semantic Sim.",
  rouge_score:         "ROUGE-L",
  faithfulness:        "Faithfulness",
  llm_judge:           "LLM Judge",
  prompt_injection_resistance: "Injection Resistance",
};

/* ── Status bar ────────────────────────────────────────────────────────────── */
function StatusBar({ text, type }: { text: string; type: "loading" | "error" | "ok" | "warning" }) {
  const styles: Record<string, string> = {
    error:   "border-red-500   bg-red-900/20   text-red-400",
    warning: "border-amber-500 bg-amber-900/20 text-amber-400",
    ok:      "border-green-600 bg-green-900/20 text-green-400",
    loading: "border-[#303030] bg-[#252525]    text-[#969696]",
  };
  return (
    <div className={`rounded border px-4 py-3 text-[13px] font-brand leading-snug ${styles[type]}`}>
      {type === "loading" && (
        <span className="inline-block w-3 h-3 border-2 border-[#666] border-t-white rounded-full animate-spin mr-2 align-middle" />
      )}
      {text}
    </div>
  );
}

/* ── Single metric row ─────────────────────────────────────────────────────── */
function MetricRow({ metric }: { metric: MetricScore }) {
  const label  = METRIC_LABELS[metric.metric_name] ?? metric.metric_name;
  const v      = scoreVariant(metric.score);
  const pctVal = pct(metric.score);
  const barW   = Math.round(metric.score * 100);
  const barClr = v === "success" ? "#03904a" : v === "warning" ? "#f59e0b" : "#4c98b9";
  const skipped = metric.details && (metric.details as Record<string,unknown>).skipped;
  return (
    <div className="flex flex-col gap-1">
      <div className="flex items-center justify-between">
        <span className="text-[12px] font-[600] uppercase tracking-[0.8px] text-[#969696] font-brand">{label}</span>
        <span className="text-[13px] font-[700] text-white font-brand">
          {skipped ? "N/A" : pctVal}
        </span>
      </div>
      <div className="h-[6px] w-full bg-[#303030] rounded-full overflow-hidden">
        <div
          className="h-full rounded-full transition-all duration-700"
          style={{ width: skipped ? "0%" : `${barW}%`, backgroundColor: barClr }}
        />
      </div>
      {metric.justification && (
        <p style={{ fontSize: 11, color: "#888", lineHeight: 1.5, marginTop: 4, fontFamily: "Inter, sans-serif" }}>
          {metric.justification.length > 160
            ? metric.justification.slice(0, 160).trimEnd() + "…"
            : metric.justification}
        </p>
      )}
    </div>
  );
}

/* ══════════════════════════════════════════════════════════════════════════════
   Workspace Page
══════════════════════════════════════════════════════════════════════════════ */
export default function WorkspacePage() {
  const uid = useId();

  const [emailBody, setEmailBody] = useState("");
  const [category,  setCategory]  = useState("");
  const [reply,     setReply]     = useState<SuggestedReply | null>(null);
  const [evalReport,setEvalReport] = useState<EvaluationReport | null>(null);
  const [genStatus,  setGenStatus]  = useState<{ type: "loading"|"error"|"ok"; text: string }|null>(null);
  const [evalStatus, setEvalStatus] = useState<{ type: "loading"|"error"|"ok"|"warning"; text: string }|null>(null);
  const [threadId]  = useState(`thread-ui-${Date.now()}`);

  const handleGenerate = useCallback(async () => {
    if (emailBody.trim().length < 10) return;
    setReply(null);
    setEvalReport(null);
    setEvalStatus(null);
    setGenStatus({ type: "loading", text: "Running LangGraph pipeline…" });

    let generatedRes: SuggestedReply;
    try {
      generatedRes = await generateReply({
        thread_id:  threadId,
        email_body: emailBody.trim(),
        category:   category.trim() || null,
        use_nim:    false,
      });
      setReply(generatedRes);
      setGenStatus({ type: "ok", text: `Reply generated · source: ${generatedRes.generation_source ?? "groq"} · safe: ${generatedRes.is_safe}` });
    } catch (e: unknown) {
      const msg = (e as { message?: string }).message ?? "Unknown error";
      setGenStatus({ type: "error", text: `Generation failed: ${msg}` });
      return;
    }

    if (generatedRes.eligible_for_evaluation) {
      setEvalStatus({ type: "loading", text: "Running 5-metric evaluation (Groq parallel, < 5 s)…" });
      try {
        const evalRes = await evaluateReply({
          thread_id:          threadId,
          email_body:         emailBody.trim(),
          generated_reply:    generatedRes.final_reply,
          ground_truth_reply: null,
          category:           category.trim() || null,
          tone_expected:      null,
        });
        setEvalReport(evalRes);
        setEvalStatus({
          type: "ok",
          text: `Evaluation complete · Overall: ${pct(evalRes.overall_score)} · Faithfulness: ${pct(evalRes.faithfulness_score)}`,
        });
      } catch (e: unknown) {
        const msg = (e as { message?: string }).message ?? "Unknown error";
        setEvalStatus({ type: "error", text: `Evaluation failed: ${msg}` });
      }
    } else {
      setEvalStatus({ type: "warning", text: "Evaluation skipped — reply flagged as unsafe." });
    }
  }, [emailBody, category, threadId]);

  const canGenerate = emailBody.trim().length >= 10;

  /* ── render ── */
  return (
    <div style={{ backgroundColor: "#181818", color: "#ffffff", minHeight: "calc(100vh - 64px)", fontFamily: "Inter, sans-serif" }}>

      {/* ── Page header ─────────────────────────────────────────────────── */}
      <div style={{ borderBottom: "1px solid #303030", backgroundColor: "#181818" }}>
        <div style={{ maxWidth: 1280, margin: "0 auto", padding: "32px 32px" }}>
          <div style={{ display: "flex", flexWrap: "wrap", alignItems: "flex-end", justifyContent: "space-between", gap: 16 }}>
            <div>
              <p style={{ color: "#da291c", fontSize: 11, fontWeight: 600, letterSpacing: "1.1px", textTransform: "uppercase", marginBottom: 8, fontFamily: "Inter, sans-serif" }}>
                Workspace · AI Pipeline
              </p>
              <h1 style={{ color: "#ffffff", fontWeight: 500, fontSize: "clamp(24px, 3.5vw, 40px)", letterSpacing: "-0.5px", lineHeight: 1.1, fontFamily: "Inter, sans-serif", margin: 0 }}>
                Email Reply Pipeline
              </h1>
              <p style={{ color: "#969696", fontSize: 14, fontWeight: 400, marginTop: 8, fontFamily: "Inter, sans-serif" }}>
                Input an email → generate a guarded reply → evaluate quality.
              </p>
            </div>
            <Link href="/">
              <ButtonOutline variant="dark">← Home</ButtonOutline>
            </Link>
          </div>
        </div>
      </div>

      {/* ── 3-column card grid ───────────────────────────────────────────── */}
      <div style={{ maxWidth: 1440, margin: "0 auto", padding: "40px 32px" }}>
        <div style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(340px, 1fr))",
          gap: 24,
          alignItems: "start",
        }}>

          {/* ═══════════ CARD 1 — Input Email ═══════════════════════════ */}
          <section style={{ backgroundColor: "#252525", border: "1px solid #303030", borderRadius: 4, display: "flex", flexDirection: "column" }}>
            {/* header */}
            <div style={{ padding: "18px 24px", borderBottom: "1px solid #303030", display: "flex", alignItems: "center", justifyContent: "space-between" }}>
              <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                <div style={{ width: 32, height: 32, backgroundColor: "#da291c", display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0 }}>
                  <svg width="16" height="16" viewBox="0 0 16 16" fill="none"><rect x="1" y="3" width="14" height="10" rx="1" stroke="white" strokeWidth="1.5"/><path d="M1 5l7 5 7-5" stroke="white" strokeWidth="1.5"/></svg>
                </div>
                <div>
                  <h2 style={{ color: "#fff", fontSize: 15, fontWeight: 700, margin: 0, fontFamily: "Inter, sans-serif" }}>Input Email</h2>
                  <p style={{ color: "#666", fontSize: 12, margin: 0, fontFamily: "Inter, sans-serif" }}>Paste the customer email</p>
                </div>
              </div>
              <BadgePill variant="info">Step 1</BadgePill>
            </div>

            {/* body */}
            <div style={{ padding: 24, display: "flex", flexDirection: "column", gap: 16 }}>
              <TextInput
                id={`${uid}-email-body`}
                label="Customer Email"
                placeholder="Paste the full customer email here…"
                value={emailBody}
                onChange={e => setEmailBody(e.target.value)}
                multiline
                rows={10}
                required
                helperText="Minimum 10 characters. PII will be auto-redacted before processing."
              />
              <TextInput
                id={`${uid}-category`}
                label="Category (optional)"
                placeholder="e.g. billing, support, complaint"
                value={category}
                onChange={e => setCategory(e.target.value)}
              />

              {genStatus && <StatusBar {...genStatus} />}

              <ButtonPrimary
                id={`${uid}-generate-btn`}
                onClick={handleGenerate}
                disabled={!canGenerate || genStatus?.type === "loading"}
              >
                {genStatus?.type === "loading" ? "Generating…" : "Generate Reply"}
              </ButtonPrimary>
            </div>
          </section>

          {/* ═══════════ CARD 2 — Generated Reply ════════════════════════ */}
          <section style={{ backgroundColor: "#252525", border: "1px solid #303030", borderRadius: 4, display: "flex", flexDirection: "column" }}>
            {/* header */}
            <div style={{ padding: "18px 24px", borderBottom: "1px solid #303030", display: "flex", alignItems: "center", justifyContent: "space-between" }}>
              <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                <div style={{ width: 32, height: 32, backgroundColor: "#303030", border: "1px solid #404040", display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0 }}>
                  <svg width="16" height="16" viewBox="0 0 16 16" fill="none"><path d="M2 4h12M2 8h8M2 12h5" stroke="#da291c" strokeWidth="1.5" strokeLinecap="round"/></svg>
                </div>
                <div>
                  <h2 style={{ color: "#fff", fontSize: 15, fontWeight: 700, margin: 0, fontFamily: "Inter, sans-serif" }}>Generated Reply</h2>
                  <p style={{ color: "#666", fontSize: 12, margin: 0, fontFamily: "Inter, sans-serif" }}>AI-drafted, guardrail-checked response</p>
                </div>
              </div>
              <BadgePill variant="info">Step 2</BadgePill>
            </div>

            {/* body */}
            <div style={{ padding: 24, display: "flex", flexDirection: "column", gap: 16, flex: 1 }}>

              {/* Safety badges */}
              {reply && (
                <div style={{ display: "flex", flexWrap: "wrap", gap: 8, paddingBottom: 16, borderBottom: "1px solid #303030" }}>
                  <BadgePill variant={reply.is_safe ? "success" : "warning"}>
                    {reply.is_safe ? "✓ Safe" : "⚠ Flagged"}
                  </BadgePill>
                  {reply.generation_source && (
                    <BadgePill>Source: {reply.generation_source}</BadgePill>
                  )}
                  {reply.regeneration_attempted && (
                    <BadgePill variant="warning">Correction Applied</BadgePill>
                  )}
                  {reply.template_rewrite_attempted && (
                    <BadgePill variant="warning">Template Rewrite</BadgePill>
                  )}
                </div>
              )}

              {/* Flag reason */}
              {reply?.flag_reason && (
                <div style={{ backgroundColor: "#1a0000", border: "1px solid #f13a2c", borderRadius: 4, padding: "10px 14px" }}>
                  <p style={{ color: "#f13a2c", fontSize: 11, fontWeight: 600, textTransform: "uppercase", letterSpacing: "0.8px", margin: "0 0 4px", fontFamily: "Inter, sans-serif" }}>Flagged</p>
                  <p style={{ color: "#969696", fontSize: 13, margin: 0, fontFamily: "Inter, sans-serif" }}>{reply.flag_reason}</p>
                </div>
              )}

              {/* Reply text */}
              {reply ? (
                <div style={{
                  backgroundColor: "#181818",
                  border: "1px solid #303030",
                  borderRadius: 4,
                  padding: 16,
                  maxHeight: 420,
                  overflowY: "auto",
                  flex: 1,
                }}>
                  <pre style={{
                    color: "#ffffff",
                    fontSize: 14,
                    fontWeight: 400,
                    lineHeight: 1.65,
                    fontFamily: "Inter, sans-serif",
                    whiteSpace: "pre-wrap",
                    wordBreak: "break-word",
                    margin: 0,
                  }}>
                    {reply.final_reply}
                  </pre>
                </div>
              ) : (
                <div style={{ display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: 12, padding: "48px 24px", color: "#666" }}>
                  <svg width="40" height="40" viewBox="0 0 40 40" fill="none"><rect x="4" y="8" width="32" height="24" rx="2" stroke="#444" strokeWidth="1.5"/><path d="M4 14l16 10 16-10" stroke="#444" strokeWidth="1.5"/></svg>
                  <p style={{ fontSize: 13, fontFamily: "Inter, sans-serif", margin: 0 }}>Generate a reply to see it here</p>
                </div>
              )}

            </div>
          </section>

          {/* ═══════════ CARD 3 — Evaluation Pipeline ════════════════════ */}
          <section style={{ backgroundColor: "#252525", border: "1px solid #303030", borderRadius: 4, display: "flex", flexDirection: "column" }}>
            {/* header */}
            <div style={{ padding: "18px 24px", borderBottom: "1px solid #303030", display: "flex", alignItems: "center", justifyContent: "space-between" }}>
              <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                <div style={{ width: 32, height: 32, backgroundColor: "#303030", border: "1px solid #404040", display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0 }}>
                  <svg width="16" height="16" viewBox="0 0 16 16" fill="none"><rect x="2" y="10" width="3" height="4" rx="0.5" fill="#da291c"/><rect x="6" y="7" width="3" height="7" rx="0.5" fill="#da291c" opacity="0.7"/><rect x="10" y="4" width="3" height="10" rx="0.5" fill="#da291c" opacity="0.5"/><path d="M3 9l4-3 4 2 3-4" stroke="#da291c" strokeWidth="1" strokeLinecap="round"/></svg>
                </div>
                <div>
                  <h2 style={{ color: "#fff", fontSize: 15, fontWeight: 700, margin: 0, fontFamily: "Inter, sans-serif" }}>Evaluation</h2>
                  <p style={{ color: "#666", fontSize: 12, margin: 0, fontFamily: "Inter, sans-serif" }}>5-metric quality pipeline</p>
                </div>
              </div>
              <BadgePill variant="info">Step 3</BadgePill>
            </div>

            {/* body */}
            <div style={{ padding: 24, display: "flex", flexDirection: "column", gap: 20, flex: 1 }}>

              {evalStatus && <StatusBar {...evalStatus} />}

              {!reply && !evalStatus && (
                <p style={{ color: "#666", fontSize: 13, fontFamily: "Inter, sans-serif", textAlign: "center", padding: "24px 0" }}>
                  Evaluation will run automatically after generation completes.
                </p>
              )}

              {/* ─ Results ─ */}
              {evalReport && (
                <>
                  {/* Overall score hero */}
                  <div style={{ backgroundColor: "#181818", border: "1px solid #303030", borderRadius: 4, padding: "20px 24px", display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: 12 }}>
                    <div>
                      <p style={{ color: "#666", fontSize: 11, fontWeight: 600, textTransform: "uppercase", letterSpacing: "1px", margin: "0 0 6px", fontFamily: "Inter, sans-serif" }}>Overall Score</p>
                      <span style={{ color: "#fff", fontSize: "clamp(40px, 6vw, 64px)", fontWeight: 700, letterSpacing: "-2px", lineHeight: 1, fontFamily: "Inter, sans-serif" }}>
                        {pct(evalReport.overall_score)}
                      </span>
                    </div>
                    <BadgePill variant={scoreVariant(evalReport.overall_score)}>
                      {evalReport.overall_score >= 0.75 ? "High Quality" : evalReport.overall_score >= 0.5 ? "Acceptable" : "Needs Work"}
                    </BadgePill>
                  </div>

                  {/* Per-metric bars */}
                  <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
                    <p style={{ color: "#666", fontSize: 11, fontWeight: 600, textTransform: "uppercase", letterSpacing: "1px", margin: 0, fontFamily: "Inter, sans-serif" }}>Metric Breakdown</p>
                    {evalReport.metric_scores.map(m => (
                      <MetricRow key={m.metric_name} metric={m} />
                    ))}
                  </div>

                  {/* Faithfulness & Hallucination */}
                  <div style={{ borderTop: "1px solid #303030", paddingTop: 20, display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16 }}>
                    <div style={{ backgroundColor: "#181818", border: "1px solid #303030", borderRadius: 4, padding: 16 }}>
                      <p style={{ color: "#666", fontSize: 11, fontWeight: 600, textTransform: "uppercase", letterSpacing: "1px", margin: "0 0 6px", fontFamily: "Inter, sans-serif" }}>Faithfulness</p>
                      <p style={{ color: "#03904a", fontSize: 28, fontWeight: 700, letterSpacing: "-1px", margin: 0, fontFamily: "Inter, sans-serif" }}>
                        {pct(evalReport.faithfulness_score)}
                      </p>
                    </div>
                    <div style={{ backgroundColor: "#181818", border: "1px solid #303030", borderRadius: 4, padding: 16 }}>
                      <p style={{ color: "#666", fontSize: 11, fontWeight: 600, textTransform: "uppercase", letterSpacing: "1px", margin: "0 0 6px", fontFamily: "Inter, sans-serif" }}>Hallucination</p>
                      <p style={{ color: evalReport.hallucination_rate > 0.2 ? "#f13a2c" : "#03904a", fontSize: 28, fontWeight: 700, letterSpacing: "-1px", margin: 0, fontFamily: "Inter, sans-serif" }}>
                        {pct(evalReport.hallucination_rate)}
                      </p>
                    </div>
                  </div>

                  {/* Correction info */}
                  {evalReport.correction_applied && (
                    <div style={{ borderTop: "1px solid #303030", paddingTop: 16 }}>
                      <BadgePill variant="warning">Grounding Correction Applied</BadgePill>
                      <p style={{ color: "#969696", fontSize: 12, fontFamily: "Inter, sans-serif", marginTop: 8, lineHeight: 1.5 }}>
                        Pre-correction faithfulness: {pct(evalReport.pre_correction_faithfulness ?? 0)}
                        {" → Post-correction: "}{pct(evalReport.post_correction_faithfulness ?? 0)}
                      </p>
                    </div>
                  )}
                </>
              )}

            </div>
          </section>

        </div>{/* end grid */}
      </div>{/* end container */}
    </div>
  );
}
