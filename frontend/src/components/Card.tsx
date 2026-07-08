"use client";

/**
 * Card.tsx
 * feature-card-photo / driver-card spec:
 *  - Background: {colors.canvas-elevated} (#303030)
 *  - Text: {colors.ink}
 *  - Border: 1px {colors.hairline} (#303030)
 *  - Rounded: {rounded.none} (0px)
 *  - No drop shadow (brightness-step elevation only per spec)
 *
 * Variants:
 *  - "dark"  → canvas-elevated surface (default, for dark page bands)
 *  - "light" → canvas-light surface (for editorial white bands)
 */

import React from "react";

interface CardProps {
  children: React.ReactNode;
  variant?: "dark" | "light";
  className?: string;
  id?: string;
  /** Renders a full-bleed image slot at the top (feature-card-photo spec) */
  imageSlot?: React.ReactNode;
  /** Padding override — default is spec 24px (spacing-sm) */
  padding?: "sm" | "md" | "none";
}

export function Card({
  children,
  variant = "dark",
  className = "",
  id,
  imageSlot,
  padding = "sm",
}: CardProps) {
  const surfaceClasses =
    variant === "dark"
      ? "bg-canvas-elevated text-ink border border-hairline"
      : "bg-canvas-light text-body-on-light border border-hairline-on-light";

  const paddingMap = {
    none: "",
    sm:   "p-[24px]",      // driver-card spec: 24px
    md:   "p-[32px]",      // feature-card-light spec: 32px
  };

  return (
    <div
      id={id}
      className={[
        surfaceClasses,
        // Shape: 0px sharp corners — dominant radius per spec
        "rounded-none",
        // No drop shadow — brightness-step elevation carries depth
        "flex flex-col",
        className,
      ]
        .filter(Boolean)
        .join(" ")}
    >
      {/* Full-bleed image slot — fills top edge-to-edge (feature-card-photo) */}
      {imageSlot && (
        <div className="w-full overflow-hidden flex-shrink-0">
          {imageSlot}
        </div>
      )}

      {/* Content */}
      <div className={paddingMap[padding]}>
        {children}
      </div>
    </div>
  );
}
