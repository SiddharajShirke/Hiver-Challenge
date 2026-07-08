"use client";

/**
 * TopNav.tsx
 * top-nav-on-dark spec:
 *  - Background: {colors.canvas} (#181818)
 *  - Text: {colors.ink} (#ffffff)
 *  - Height: 64px
 *  - Layout: brand mark left | nav links center | utilities right
 *  - Nav labels: uppercase, 0.65px tracking, 13px/600
 *  - Hamburger below 768px
 */

import React, { useState } from "react";
import Link from "next/link";

interface NavLink {
  label: string;
  href: string;
}

interface TopNavProps {
  links?: NavLink[];
  ctaLabel?: string;
  ctaHref?: string;
}

const DEFAULT_LINKS: NavLink[] = [
  { label: "Overview",  href: "/" },
  { label: "Workspace", href: "/workspace" },
];

export function TopNav({
  links = DEFAULT_LINKS,
  ctaLabel = "Get Started",
  ctaHref = "/workspace",
}: TopNavProps) {
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <header
      className="fixed top-0 left-0 right-0 z-50 bg-canvas border-b border-hairline"
      style={{ height: 64 }}
    >
      <div
        className="max-w-[1280px] mx-auto px-[32px] h-full flex items-center justify-between"
      >
        {/* ── Left: Brand mark ──────────────────────────────────────────── */}
        <Link
          href="/"
          className="flex items-center gap-[8px] no-underline"
          aria-label="Home"
        >
          {/* Geometric chevron mark — Rosso Corsa */}
          <svg
            width="28"
            height="28"
            viewBox="0 0 28 28"
            fill="none"
            aria-hidden="true"
          >
            <rect width="28" height="28" fill="#da291c" />
            <path
              d="M7 14L14 7L21 14L14 21L7 14Z"
              fill="white"
              opacity="0.92"
            />
            <circle cx="14" cy="14" r="3" fill="#da291c" />
          </svg>
          <span
            className="text-ink font-[700] tracking-[1.4px] uppercase text-[13px] font-brand"
          >
            AI Mail
          </span>
        </Link>

        {/* ── Center: Desktop nav links ──────────────────────────────────── */}
        <nav className="hidden md:flex items-center gap-[32px]" aria-label="Primary navigation">
          {links.map((link) => (
            <Link
              key={link.label}
              href={link.href}
              className={[
                "text-body no-underline",
                "text-[13px] font-[600] tracking-[0.65px] uppercase font-brand",
                "transition-colors duration-150",
                "hover:text-ink",
              ].join(" ")}
            >
              {link.label}
            </Link>
          ))}
        </nav>

        {/* ── Right: CTA + hamburger ─────────────────────────────────────── */}
        <div className="flex items-center gap-[16px]">
          {/* Desktop CTA */}
          <Link
            href={ctaHref}
            className={[
              // Primary button styles inline to avoid importing ButtonPrimary
              "hidden md:inline-flex items-center justify-center",
              "bg-primary text-on-primary rounded-none",
              "text-[14px] font-[700] tracking-[1.4px] uppercase leading-none font-brand",
              "h-[40px] px-[24px]",
              "transition-colors duration-150 active:bg-primary-active",
              "no-underline",
            ].join(" ")}
            id="nav-cta"
          >
            {ctaLabel}
          </Link>

          {/* Hamburger — visible below md (768px) */}
          <button
            className="md:hidden flex flex-col gap-[5px] p-[8px] cursor-pointer border-0 bg-transparent"
            onClick={() => setMenuOpen(!menuOpen)}
            aria-label={menuOpen ? "Close menu" : "Open menu"}
            aria-expanded={menuOpen}
          >
            <span
              className={[
                "block w-[22px] h-[2px] bg-ink transition-transform duration-200",
                menuOpen ? "translate-y-[7px] rotate-45" : "",
              ].join(" ")}
            />
            <span
              className={[
                "block w-[22px] h-[2px] bg-ink transition-opacity duration-200",
                menuOpen ? "opacity-0" : "",
              ].join(" ")}
            />
            <span
              className={[
                "block w-[22px] h-[2px] bg-ink transition-transform duration-200",
                menuOpen ? "-translate-y-[7px] -rotate-45" : "",
              ].join(" ")}
            />
          </button>
        </div>
      </div>

      {/* ── Mobile menu drawer ─────────────────────────────────────────────── */}
      {menuOpen && (
        <div className="md:hidden bg-canvas border-t border-hairline">
          <nav className="flex flex-col px-[32px] py-[16px] gap-[0px]" aria-label="Mobile navigation">
            {links.map((link) => (
              <Link
                key={link.label}
                href={link.href}
                onClick={() => setMenuOpen(false)}
                className={[
                  "text-body no-underline py-[14px] border-b border-hairline",
                  "text-[13px] font-[600] tracking-[0.65px] uppercase font-brand",
                  "block hover:text-ink transition-colors duration-150",
                ].join(" ")}
              >
                {link.label}
              </Link>
            ))}
            <Link
              href={ctaHref}
              onClick={() => setMenuOpen(false)}
              className={[
                "inline-flex items-center justify-center mt-[16px]",
                "bg-primary text-on-primary rounded-none",
                "text-[14px] font-[700] tracking-[1.4px] uppercase leading-none font-brand",
                "h-[48px] px-[32px] no-underline",
              ].join(" ")}
            >
              {ctaLabel}
            </Link>
          </nav>
        </div>
      )}
    </header>
  );
}
