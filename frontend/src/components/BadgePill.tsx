"use client";

/**
 * BadgePill.tsx
 * badge-pill spec:
 *  - Background: {colors.canvas-elevated} (#303030)
 *  - Text: {colors.ink} (#ffffff)
 *  - Typography: {typography.caption-uppercase} (11px / 600 / 1.1px tracking / uppercase)
 *  - Rounded: {rounded.full} (9999px) — THE ONLY PLACE pill geometry is used
 *  - Padding: 4px × 12px
 *
 * Semantic variants for evaluation scores:
 *  - "default" → canvas-elevated (neutral)
 *  - "success"  → semantic-success
 *  - "info"     → semantic-info
 *  - "warning"  → semantic-warning
 */

import React from "react";

interface BadgePillProps {
  children: React.ReactNode;
  variant?: "default" | "success" | "info" | "warning";
  className?: string;
}

export function BadgePill({
  children,
  variant = "default",
  className = "",
}: BadgePillProps) {
  const variantClasses: Record<string, string> = {
    default: "bg-canvas-elevated text-ink",
    success: "bg-semantic-success text-ink",
    info:    "bg-semantic-info text-ink",
    warning: "bg-semantic-warning text-ink",
  };

  return (
    <span
      className={[
        variantClasses[variant],
        // Shape: rounded-full — THE ONLY pill geometry per spec
        "rounded-full",
        // Typography: caption-uppercase — 11px / 600 / 1.1px / uppercase
        "text-[11px] font-[600] tracking-[1.1px] uppercase leading-[1.4] font-brand",
        // Padding: 4px × 12px per spec
        "px-[12px] py-[4px]",
        // Display
        "inline-block whitespace-nowrap",
        className,
      ]
        .filter(Boolean)
        .join(" ")}
    >
      {children}
    </span>
  );
}
