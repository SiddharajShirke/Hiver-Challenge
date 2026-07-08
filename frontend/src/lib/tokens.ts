/**
 * tokens.ts
 * ─────────────────────────────────────────────────────────────────────────────
 * Typed references to the Ferrari design token system (sourced from DESIGN.md).
 * Components import from here — never hardcode hex/px inline.
 *
 * In Tailwind v4 the actual CSS custom properties live in globals.css @theme.
 * These strings map to the generated Tailwind utility class names that Tailwind
 * v4 derives from those CSS vars automatically.
 * ─────────────────────────────────────────────────────────────────────────────
 */

/** Color utility class names (Tailwind v4 auto-generates from @theme vars) */
export const colors = {
  // Brand
  primary:            "bg-primary",
  primaryText:        "text-primary",
  primaryActive:      "bg-primary-active",
  onPrimary:          "text-on-primary",

  // Surface
  canvas:             "bg-canvas",
  canvasElevated:     "bg-canvas-elevated",
  canvasLight:        "bg-canvas-light",
  surfaceCard:        "bg-surface-card",

  // Text
  ink:                "text-ink",
  body:               "text-body",
  bodyOnLight:        "text-body-on-light",
  muted:              "text-muted",
  mutedSoft:          "text-muted-soft",

  // Semantic
  success:            "text-semantic-success",
  info:               "text-semantic-info",
  warning:            "text-semantic-warning",
  bgSuccess:          "bg-semantic-success",
  bgInfo:             "bg-semantic-info",
  bgWarning:          "bg-semantic-warning",

  // Hairlines
  borderHairline:     "border-hairline",
  borderHairlineLight: "border-hairline-on-light",
} as const;

/** Spacing utility class names matching the 8px ladder from DESIGN.md */
export const spacing = {
  xxxs: "4px",
  xxs:  "8px",
  xs:   "16px",
  sm:   "24px",
  md:   "32px",
  lg:   "48px",
  xl:   "64px",
  xxl:  "96px",
  super:"128px",
} as const;

/** Border radius tokens */
export const radius = {
  none: "rounded-none",   // 0px — every CTA, card, band
  xs:   "rounded-xs",     // 2px — tight badges
  sm:   "rounded-sm",     // 4px — form inputs
  md:   "rounded-md",     // 6px — compact cards
  lg:   "rounded-lg",     // 8px — mobile collapse
  xl:   "rounded-xl",     // 12px — modal
  full: "rounded-full",   // 9999px — badge pills ONLY
} as const;
