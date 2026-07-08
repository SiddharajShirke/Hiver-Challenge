"use client";

/**
 * TextInput.tsx
 * text-input-on-dark spec:
 *  - Background: {colors.canvas} (#181818)
 *  - Text: {colors.ink} (#ffffff)
 *  - Rounded: {rounded.sm} (4px) — form inputs
 *  - Padding: 14px × 16px
 *  - Height: 48px (single line) / auto (textarea)
 *  - Border: 1px {colors.hairline} (#303030)
 *
 * Supports both <input> and <textarea> via the `multiline` prop.
 */

import React from "react";

interface TextInputBaseProps {
  id?: string;
  label?: string;
  placeholder?: string;
  value?: string;
  onChange?: (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => void;
  disabled?: boolean;
  required?: boolean;
  className?: string;
  helperText?: string;
  /** Shared class string for both input + textarea */
  inputClassName?: string;
}

interface SingleLineProps extends TextInputBaseProps {
  multiline?: false;
  type?: "text" | "email" | "password" | "search";
  rows?: never;
}

interface MultilineProps extends TextInputBaseProps {
  multiline: true;
  rows?: number;
  type?: never;
}

type TextInputProps = SingleLineProps | MultilineProps;

const sharedClasses = [
  // Surface: dark canvas fill
  "bg-canvas text-ink",
  // Border: 1px hairline
  "border border-hairline",
  // Radius: 4px — only form inputs use rounded-sm per spec
  "rounded-sm",
  // Typography: body-md 14px / 400 / 0 tracking
  "text-[14px] font-[400] leading-[1.5] font-brand",
  // Padding: 14px × 16px per spec
  "px-[16px] py-[14px]",
  // Full-width
  "w-full",
  // Placeholder color
  "placeholder:text-muted",
  // Focus ring — Hypersail yellow per spec
  "focus:outline-none focus:border-[#f6e500]",
  // Transition
  "transition-colors duration-150",
  // Disabled
  "disabled:opacity-40 disabled:cursor-not-allowed",
].join(" ");

export function TextInput({
  id,
  label,
  placeholder,
  value,
  onChange,
  disabled = false,
  required = false,
  className = "",
  inputClassName = "",
  helperText,
  ...rest
}: TextInputProps) {
  const isMultiline = (rest as MultilineProps).multiline === true;
  const rows = (rest as MultilineProps).rows ?? 6;
  const type = (rest as SingleLineProps).type ?? "text";

  return (
    <div className={["flex flex-col gap-[8px]", className].join(" ")}>
      {label && (
        <label
          htmlFor={id}
          className="text-body text-[13px] font-[600] tracking-[0.65px] uppercase font-brand"
        >
          {label}
          {required && (
            <span className="text-primary ml-[4px]" aria-hidden="true">*</span>
          )}
        </label>
      )}

      {isMultiline ? (
        <textarea
          id={id}
          placeholder={placeholder}
          value={value}
          onChange={onChange as React.ChangeEventHandler<HTMLTextAreaElement>}
          disabled={disabled}
          required={required}
          rows={rows}
          className={[sharedClasses, "resize-y min-h-[48px]", inputClassName].join(" ")}
        />
      ) : (
        <input
          id={id}
          type={type}
          placeholder={placeholder}
          value={value}
          onChange={onChange as React.ChangeEventHandler<HTMLInputElement>}
          disabled={disabled}
          required={required}
          className={[sharedClasses, "h-[48px]", inputClassName].join(" ")}
        />
      )}

      {helperText && (
        <p className="text-muted text-[12px] font-brand leading-[1.4]">
          {helperText}
        </p>
      )}
    </div>
  );
}
