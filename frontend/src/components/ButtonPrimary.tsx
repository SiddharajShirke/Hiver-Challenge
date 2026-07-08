"use client";

/**
 * ButtonPrimary.tsx
 * Rosso Corsa primary CTA — spec: background {colors.primary}, text {colors.on-primary},
 * typography {typography.button} (14px / 700 / 1.4px tracking / uppercase),
 * padding 14px×32px, height 48px, rounded {rounded.none} (0px sharp corners).
 */

import React from "react";

interface ButtonPrimaryProps {
  children: React.ReactNode;
  onClick?: () => void;
  type?: "button" | "submit" | "reset";
  disabled?: boolean;
  className?: string;
  id?: string;
}

export function ButtonPrimary({
  children,
  onClick,
  type = "button",
  disabled = false,
  className = "",
  id,
}: ButtonPrimaryProps) {
  return (
    <button
      id={id}
      type={type}
      onClick={onClick}
      disabled={disabled}
      className={[
        // Surface: Rosso Corsa fill
        "bg-primary text-on-primary",
        // Shape: 0px sharp corners — the brand's signature precision
        "rounded-none",
        // Typography: button spec — uppercase, 1.4px tracking, 700, 14px
        "text-[14px] font-[700] tracking-[1.4px] uppercase leading-none",
        // Sizing: 48px height, 14px×32px padding
        "h-[48px] px-[32px] py-[14px]",
        // Font
        "font-brand",
        // Interaction
        "cursor-pointer transition-colors duration-150",
        "active:bg-primary-active",
        // Disabled
        "disabled:opacity-40 disabled:cursor-not-allowed",
        // Inline-flex for icon support
        "inline-flex items-center justify-center gap-[8px]",
        // No border by default
        "border-0 outline-none",
        // Focus ring — Hypersail yellow per spec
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
