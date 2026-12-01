"use client";

import type { ReactNode } from "react";

export function PageHeader({
  title,
  subtitle,
  meta,
  actions,
}: {
  title: string;
  subtitle?: string;
  meta?: string;
  actions?: ReactNode;
}) {
  return (
    <div className="flex flex-col gap-3 border-b border-[#D4E4E2] pb-4 sm:flex-row sm:items-end sm:justify-between">
      <div>
        {meta && <div className="aqua-label-meta uppercase mb-1">{meta}</div>}
        <h2 className="aqua-heading-page text-xl font-semibold sm:text-2xl">{title}</h2>
        {subtitle && (
          <p className="mt-1 text-xs leading-relaxed text-[#48686F]">{subtitle}</p>
        )}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2 shrink-0">{actions}</div>}
    </div>
  );
}

export function SectionHeader({
  title,
  subtitle,
  right,
}: {
  title: string;
  subtitle?: string;
  right?: ReactNode;
  variant?: "light" | "dark";
}) {
  return (
    <div className="flex flex-col gap-1 border-b border-[#D4E4E2] pb-2.5 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <h3 className="font-sans text-xs font-semibold uppercase tracking-[0.06em] text-[#0E6F7A]">
          {title}
        </h3>
        {subtitle && <p className="mt-0.5 text-xs text-[#48686F]">{subtitle}</p>}
      </div>
      {right && <div className="shrink-0">{right}</div>}
    </div>
  );
}

export function ContentSurface({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <section
      className={`rounded-xl border border-[#D4E4E2] bg-white p-5 shadow-[0_1px_3px_rgba(16,43,50,0.05)] ${className}`}
    >
      {children}
    </section>
  );
}

export function FilterControlSurface({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
  variant?: "light" | "dark";
}) {
  return (
    <section
      className={`rounded-xl border border-[#D4E4E2] bg-white px-4 py-3.5 shadow-[0_1px_3px_rgba(16,43,50,0.05)] ${className}`}
    >
      {children}
    </section>
  );
}

export function StatusIndicator({
  tone,
  label,
  pulse = false,
}: {
  tone: "ok" | "warn" | "crit" | "copper" | "teal" | "neutral";
  label: string;
  pulse?: boolean;
}) {
  const dotColor =
    tone === "ok"
      ? "bg-emerald-500"
      : tone === "warn"
      ? "bg-[#F59E0B]"
      : tone === "crit"
      ? "bg-rose-500"
      : tone === "teal" || tone === "copper"
      ? "bg-[#14B8A6]"
      : "bg-[#6B888E]";

  return (
    <span className="inline-flex items-center gap-1.5 font-mono text-[11px] font-medium">
      <span className="relative flex h-2 w-2">
        {pulse && (
          <span
            className={`absolute inline-flex h-full w-full animate-ping rounded-full opacity-75 ${dotColor}`}
          />
        )}
        <span className={`relative inline-flex h-2 w-2 rounded-full ${dotColor}`} />
      </span>
      <span>{label}</span>
    </span>
  );
}

/**
 * Environmental Intelligence Teal Hero Banner
 */
export function IndustrialHeroBanner({
  eyebrow,
  title,
  description,
  imageSrc,
  imageAlt = "Water treatment facility",
  actions,
}: {
  eyebrow?: string;
  title: string;
  description?: string;
  imageSrc?: string;
  imageAlt?: string;
  actions?: ReactNode;
}) {
  return (
    <div className="relative overflow-hidden rounded-2xl border border-[#0E6F7A]/25 bg-gradient-to-r from-[#0E6F7A] via-[#0F848F] to-[#14B8A6] text-white shadow-[0_6px_22px_rgba(14,111,122,0.18)]">
      {imageSrc && (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={imageSrc}
          alt={imageAlt}
          className="absolute inset-0 h-full w-full object-cover object-center opacity-20 mix-blend-luminosity"
        />
      )}
      <div
        className="absolute inset-0"
        style={{
          background:
            "linear-gradient(105deg, rgba(14,111,122,0.92) 0%, rgba(14,111,122,0.78) 55%, rgba(20,184,166,0.68) 85%, rgba(125,211,252,0.45) 100%)",
        }}
      />
      <div className="relative z-10 flex flex-col gap-4 px-6 py-6 sm:flex-row sm:items-end sm:justify-between">
        <div className="max-w-2xl">
          {eyebrow && (
            <div className="font-mono text-[11px] font-semibold uppercase tracking-widest text-[#E0F9FF]">
              {eyebrow}
            </div>
          )}
          <h2 className="mt-1.5 font-sans text-2xl font-semibold tracking-tight text-white sm:text-[1.65rem]">
            {title}
          </h2>
          {description && (
            <p className="mt-1.5 text-xs leading-relaxed text-[#E0F9FF]/90">{description}</p>
          )}
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2 shrink-0">{actions}</div>}
      </div>
    </div>
  );
}
