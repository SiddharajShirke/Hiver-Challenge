/**
 * src/app/page.tsx — Home Page (Phase 3)
 *
 * Structure:
 *  1. Hero Band      — full-bleed cinematic image, display-mega h1, primary + outline CTA
 *  2. Stats Strip    — spec-cell pattern: 4 metrics, 9 graph nodes, 6 LLM tools
 *  3. Feature Cards  — 3-up (desktop) / 2-up (tablet) / 1-up (mobile)
 *  4. CTA Band       — livery-style pre-footer band
 *  5. Footer         — dark footer, 4-column links
 *
 * All spacing, color, typography from DESIGN.md tokens via globals.css @theme.
 * No brand name ("ferrari") anywhere.
 */

import Link from "next/link";
import { ButtonPrimary, ButtonOutline, Card, BadgePill } from "@/components";

/* ── Feature card data ──────────────────────────────────────────────────────── */
const FEATURES = [
  {
    id: "feature-generation",
    badge: "Generation",
    badgeVariant: "info" as const,
    title: "AI-Powered Reply Drafting",
    body: "Customer emails are classified by intent and routed through a LangGraph StateGraph. Llama 3.3 70B drafts a tone-matched, few-shot-grounded reply in under three seconds.",
    stat: "9",
    statLabel: "Graph Nodes",
    icon: (
      <svg width="40" height="40" viewBox="0 0 40 40" fill="none" aria-hidden="true">
        <rect width="40" height="40" fill="#da291c" opacity="0.12" />
        <path d="M8 20h6M26 20h6M20 8v6M20 26v6" stroke="#da291c" strokeWidth="2" strokeLinecap="round" />
        <circle cx="20" cy="20" r="5" stroke="#da291c" strokeWidth="2" />
        <circle cx="8" cy="20" r="2.5" fill="#da291c" />
        <circle cx="32" cy="20" r="2.5" fill="#da291c" />
        <circle cx="20" cy="8" r="2.5" fill="#da291c" />
        <circle cx="20" cy="32" r="2.5" fill="#da291c" />
      </svg>
    ),
  },
  {
    id: "feature-safety",
    badge: "Safety",
    badgeVariant: "warning" as const,
    title: "Multi-Layer Guardrail System",
    body: "Every email passes three safety gates: deterministic PII redaction + jailbreak detection, LLM safety classification (14 categories), and a corrective loop that re-grounds flagged outputs before delivery.",
    stat: "14",
    statLabel: "Safety Categories",
    icon: (
      <svg width="40" height="40" viewBox="0 0 40 40" fill="none" aria-hidden="true">
        <rect width="40" height="40" fill="#da291c" opacity="0.12" />
        <path d="M20 6L9 11v9c0 6.6 4.7 12.8 11 14.3C27.3 32.8 32 26.6 32 20v-9L20 6z" stroke="#da291c" strokeWidth="2" strokeLinejoin="round" />
        <path d="M15 20l3.5 3.5L25 16" stroke="#da291c" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    ),
  },
  {
    id: "feature-evaluation",
    badge: "Evaluation",
    badgeVariant: "success" as const,
    title: "4-Metric Quality Pipeline",
    body: "Each reply is scored by semantic similarity (MiniLM), ROUGE-L n-gram overlap, faithfulness (NIM Llama 70B hallucination judge), and an LLM-as-judge tone rubric. Low-faithfulness replies trigger an automatic grounding correction.",
    stat: "4",
    statLabel: "Quality Metrics",
    icon: (
      <svg width="40" height="40" viewBox="0 0 40 40" fill="none" aria-hidden="true">
        <rect width="40" height="40" fill="#da291c" opacity="0.12" />
        <rect x="8" y="24" width="5" height="10" rx="1" fill="#da291c" opacity="0.5" />
        <rect x="16" y="18" width="5" height="16" rx="1" fill="#da291c" opacity="0.7" />
        <rect x="24" y="12" width="5" height="22" rx="1" fill="#da291c" />
        <path d="M10 22l8-8 8 4 6-8" stroke="#da291c" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    ),
  },
];

/* ── Stats strip data ───────────────────────────────────────────────────────── */
const STATS = [
  { value: "< 3s",  label: "Reply Latency" },
  { value: "4",     label: "Quality Metrics" },
  { value: "14",    label: "Safety Categories" },
  { value: "100%",  label: "Hallucination Corrected" },
];

/* ── Footer links ───────────────────────────────────────────────────────────── */
const FOOTER_COLS = [
  {
    heading: "Product",
    links: [
      { label: "Overview",  href: "/" },
      { label: "Workspace", href: "/workspace" },
      { label: "API Docs",  href: "#" },
    ],
  },
  {
    heading: "Pipeline",
    links: [
      { label: "Generation", href: "#feature-generation" },
      { label: "Safety",     href: "#feature-safety" },
      { label: "Evaluation", href: "#feature-evaluation" },
    ],
  },
  {
    heading: "Stack",
    links: [
      { label: "Groq / Llama 3.3",  href: "#" },
      { label: "NVIDIA NIM",         href: "#" },
      { label: "LangGraph",          href: "#" },
    ],
  },
  {
    heading: "Project",
    links: [
      { label: "GitHub",   href: "#" },
      { label: "Plan",     href: "#" },
      { label: "Design",   href: "#" },
    ],
  },
];

/* ═══════════════════════════════════════════════════════════════════════════ */
export default function HomePage() {
  return (
    <div className="bg-canvas text-ink min-h-screen font-brand">

      {/* ══════════════════════════════════════════════════════════════════════
          1. HERO BAND
      ══════════════════════════════════════════════════════════════════════ */}
      <section
        id="hero"
        aria-label="Hero"
        style={{
          position: "relative",
          width: "100%",
          overflow: "hidden",
          minHeight: "calc(100vh - 64px)",
          display: "flex",
          alignItems: "flex-end",
        }}
      >
        {/* Full-bleed background */}
        <div
          aria-hidden="true"
          style={{
            position: "absolute", inset: 0,
            backgroundImage: "url('/hero.png')",
            backgroundSize: "cover",
            backgroundPosition: "center",
          }}
        />
        {/* Gradient overlay */}
        <div
          aria-hidden="true"
          style={{
            position: "absolute", inset: 0,
            background: "linear-gradient(180deg, rgba(24,24,24,0.4) 0%, rgba(24,24,24,0.75) 60%, #181818 100%)",
          }}
        />
        {/* Content */}
        <div style={{ position: "relative", zIndex: 10, width: "100%", maxWidth: 1280, margin: "0 auto", padding: "128px 32px 96px" }}>
          <p style={{ color: "#da291c", fontSize: 11, fontWeight: 600, letterSpacing: "1.1px", textTransform: "uppercase", marginBottom: 24, fontFamily: "Inter, sans-serif" }}>
            AI Pipeline · Email Intelligence
          </p>
          <h1 style={{ color: "#fff", fontWeight: 500, fontSize: "clamp(32px, 6vw, 80px)", letterSpacing: "-1.6px", lineHeight: 1.05, maxWidth: 720, margin: "0 0 24px", fontFamily: "Inter, sans-serif" }}>
            Intelligent Replies.<br />
            <span style={{ color: "#da291c" }}>Zero Compromises.</span>
          </h1>
          <p style={{ color: "#969696", fontSize: 14, lineHeight: 1.6, maxWidth: 520, marginBottom: 48, fontFamily: "Inter, sans-serif" }}>
            An end-to-end AI pipeline that drafts customer email replies,
            screens them through multi-layer safety guardrails, and evaluates
            quality across four independent metrics — all in under three seconds.
          </p>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 16 }}>
            <Link href="/workspace" id="hero-cta-primary">
              <ButtonPrimary>Get Started</ButtonPrimary>
            </Link>
            <Link href="#features" id="hero-cta-outline">
              <ButtonOutline variant="dark">See How It Works</ButtonOutline>
            </Link>
          </div>
        </div>
      </section>

      {/* ══════════════════════════════════════════════════════════════════════
          2. STATS STRIP — spec-cell pattern: number-display + caption-uc
      ══════════════════════════════════════════════════════════════════════ */}
      <section
        aria-label="Key metrics"
        className="border-t border-b border-hairline"
        style={{ background: "linear-gradient(180deg, #3c3c3c, #030303 64%)" }}
      >
        <div className="max-w-[1280px] mx-auto px-[32px] py-[48px]">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-[0px]">
            {STATS.map((s, i) => (
              <div
                key={s.label}
                className={[
                  "flex flex-col items-center justify-center py-[32px]",
                  i < STATS.length - 1 ? "border-r border-hairline" : "",
                ].join(" ")}
              >
                {/* number-display: 80px / 700 / -1.6px per spec */}
                <span
                  className="text-ink font-[700] leading-[1.0] font-brand block"
                  style={{
                    fontSize: "clamp(36px, 5vw, 72px)",
                    letterSpacing: "-1.6px",
                  }}
                >
                  {s.value}
                </span>
                {/* caption-uppercase below value */}
                <span className="text-body text-[11px] font-[600] tracking-[1.1px] uppercase mt-[8px] font-brand">
                  {s.label}
                </span>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ══════════════════════════════════════════════════════════════════════
          3. FEATURE CARDS — 3-up desktop / 2-up tablet / 1-up mobile
      ══════════════════════════════════════════════════════════════════════ */}
      <section
        id="features"
        aria-labelledby="features-heading"
        style={{ backgroundColor: "#181818", padding: "96px 0" }}
      >
        <div style={{ maxWidth: 1280, margin: "0 auto", padding: "0 32px" }}>
          <div style={{ marginBottom: 64 }}>
            <p style={{ color: "#da291c", fontSize: 11, fontWeight: 600, letterSpacing: "1.1px", textTransform: "uppercase", marginBottom: 16, fontFamily: "Inter, sans-serif" }}>How It Works</p>
            <h2
              id="features-heading"
              style={{ color: "#fff", fontWeight: 500, fontSize: "clamp(26px, 3vw, 36px)", letterSpacing: "-0.36px", lineHeight: 1.2, maxWidth: 560, margin: 0, fontFamily: "Inter, sans-serif" }}
            >
              Three stages. One seamless pipeline.
            </h2>
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))", gap: 1, border: "1px solid #303030" }}>
            {FEATURES.map((feat) => (
              <article key={feat.id} id={feat.id} style={{ backgroundColor: "#252525", padding: 32, display: "flex", flexDirection: "column", gap: 24 }}>
                <div>{feat.icon}</div>
                <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                  <BadgePill variant={feat.badgeVariant}>{feat.badge}</BadgePill>
                  <h3 style={{ color: "#fff", fontSize: 18, fontWeight: 700, lineHeight: 1.2, margin: 0, fontFamily: "Inter, sans-serif" }}>{feat.title}</h3>
                </div>
                <p style={{ color: "#969696", fontSize: 14, fontWeight: 400, lineHeight: 1.5, fontFamily: "Inter, sans-serif", flex: 1 }}>{feat.body}</p>
                <div style={{ borderTop: "1px solid #303030", paddingTop: 24, display: "flex", alignItems: "flex-end", gap: 8 }}>
                  <span style={{ color: "#fff", fontSize: "clamp(32px, 4vw, 48px)", fontWeight: 700, letterSpacing: "-1.6px", lineHeight: 1, fontFamily: "Inter, sans-serif" }}>{feat.stat}</span>
                  <span style={{ color: "#666", fontSize: 11, fontWeight: 600, letterSpacing: "1.1px", textTransform: "uppercase", marginBottom: 6, fontFamily: "Inter, sans-serif" }}>{feat.statLabel}</span>
                </div>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* ══════════════════════════════════════════════════════════════════════
          4. ARCHITECTURE BAND — dark-grey gradient, pipeline visual
      ══════════════════════════════════════════════════════════════════════ */}
      <section
        aria-label="Pipeline architecture"
        className="py-[96px] border-t border-hairline"
        style={{ background: "linear-gradient(180deg, #3c3c3c, #030303 64%)" }}
      >
        <div className="max-w-[1280px] mx-auto px-[32px]">
          <p className="text-primary text-[11px] font-[600] tracking-[1.1px] uppercase mb-[16px] font-brand">
            Architecture
          </p>
          <h2
            className="text-ink font-[500] leading-[1.2] font-brand mb-[48px]"
            style={{ fontSize: "clamp(26px, 3vw, 36px)", letterSpacing: "-0.36px" }}
          >
            The pipeline at a glance.
          </h2>

          {/* Pipeline steps — grid layout for legibility */}
          <div style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))",
            gap: 24,
            paddingBottom: 64,
          }}>
            {[
              { step: "01", label: "Input Email",       desc: "Customer email received via API" },
              { step: "02", label: "PII Sanitize",      desc: "Redact emails, phones, cards" },
              { step: "03", label: "Safety Screen",     desc: "LLM-based 14-category check" },
              { step: "04", label: "Intent Classify",   desc: "Route by category" },
              { step: "05", label: "Generate Reply",    desc: "Few-shot Llama 3.3 70B draft" },
              { step: "06", label: "Output Guard",      desc: "Screen + correct reply" },
              { step: "07", label: "Evaluate",          desc: "5-metric quality score" },
              { step: "08", label: "Deliver",           desc: "Final reply returned" },
            ].map((s) => (
              <div key={s.step} style={{
                backgroundColor: "#252525",
                border: "1px solid #303030",
                padding: "24px",
                borderRadius: "4px",
                display: "flex",
                flexDirection: "column",
                gap: "12px",
              }}>
                <div style={{
                  width: "48px",
                  height: "48px",
                  backgroundColor: "#181818",
                  border: "1px solid #da291c",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  color: "#da291c",
                  fontWeight: "bold",
                  fontSize: "14px",
                  fontFamily: "Inter, sans-serif"
                }}>
                  {s.step}
                </div>
                <div>
                  <p style={{ color: "#ffffff", fontSize: "18px", fontWeight: 700, margin: "0 0 4px", fontFamily: "Inter, sans-serif" }}>
                    {s.label}
                  </p>
                  <p style={{ color: "#969696", fontSize: "14px", lineHeight: 1.5, margin: 0, fontFamily: "Inter, sans-serif" }}>
                    {s.desc}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>
      {/* Minimal footer bar */}
      <footer style={{ borderTop: "1px solid #303030", backgroundColor: "#181818", padding: "24px 32px" }}>
        <div style={{ maxWidth: 1280, margin: "0 auto", display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8 }}>
          <p style={{ color: "#444", fontSize: 12, fontFamily: "Inter, sans-serif", margin: 0 }}>
            © 2026 AI Mail · Hiver Challenge
          </p>
          <p style={{ color: "#444", fontSize: 12, fontFamily: "Inter, sans-serif", margin: 0 }}>
            Built with LangGraph · Groq · NVIDIA NIM
          </p>
        </div>
      </footer>
    </div>
  );
}
