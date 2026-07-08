"use client";

/**
 * ButtonOutline.tsx
 * Two variants:
 *  - "dark"  → button-outline-on-dark: transparent + 1px white border, white text
 *  - "light" → button-outline-on-light: transparent + 1px ink border, ink text
 * Both share: 0px radius, same typography as ButtonPrimary.
 */

import React from "react";

interface ButtonOutlineProps {
  children: React.ReactNode;
  variant?: "dark" | "light";
  onClick?: () => void;
  type?: "button" | "submit" | "reset";
  disabled?: boolean;
  className?: string;
  id?: string;
}

export function ButtonOutline({
  children,
  variant = "dark",
  onClick,
  type = "button",
  disabled = false,
  className = "",
  id,
}: ButtonOutlineProps) {
  const variantClasses =
    variant === "dark"
      ? // button-outline-on-dark: transparent bg, 1px white border, white text
        "bg-transparent text-ink border border-ink"
      : // button-outline-on-light: transparent bg, 1px ink border, ink text
        "bg-transparent text-body-on-light border border-body-on-light";

  return (
    <button
      id={id}
      type={type}
      onClick={onClick}
      disabled={disabled}
      className={[
        variantClasses,
        // Shape: 0px — same sharp precision as primary
        "rounded-none",
        // Typography: button spec — uppercase, 1.4px tracking, 700, 14px
        "text-[14px] font-[700] tracking-[1.4px] uppercase leading-none",
        // Sizing: 48px height, 14px×32px padding
        "h-[48px] px-[32px] py-[14px]",
        // Font
        "font-brand",
        // Interaction
        "cursor-pointer transition-colors duration-150",
        // Disabled
        "disabled:opacity-40 disabled:cursor-not-allowed",
        // Layout
        "inline-flex items-center justify-center gap-[8px]",
        "outline-none",
        "focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#f6e500]",
        className,
      ]
        .filter(Boolean)
        .join(" ")}
    >
      {children}
    </button>
  );
}
