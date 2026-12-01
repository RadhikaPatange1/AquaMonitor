"use client";

import type { ReactNode } from "react";

interface KpiCardProps {
  title: string;
  value: string;
  unit?: string;
  subtitle?: string;
  loading?: boolean;
  accent?: "sky" | "emerald" | "amber" | "rose" | "teal" | "slate" | "copper";
  icon?: ReactNode;
  statusBadge?: string;
  variant?: "light" | "dark";
  valueClassName?: string;
}

const ACCENT_STYLES: Record<
  NonNullable<KpiCardProps["accent"]>,
  { border: string; topBar: string; iconBg: string; badgeText: string }
> = {
  teal: {
    border: "border-[#D4E4E2] hover:border-[#14B8A6]/70",
    topBar: "bg-[#14B8A6]",
    iconBg: "bg-[#E0F9FF] text-[#0E6F7A]",
    badgeText: "text-[#0E6F7A]",
  },
  copper: {
    border: "border-[#D4E4E2] hover:border-[#0E6F7A]/60",
    topBar: "bg-[#0E6F7A]",
    iconBg: "bg-[#E0F9FF] text-[#0E6F7A]",
    badgeText: "text-[#0E6F7A]",
  },
  sky: {
    border: "border-[#D4E4E2] hover:border-[#7DD3FC]",
    topBar: "bg-[#0284C7]",
    iconBg: "bg-[#E0F9FF] text-[#0284C7]",
    badgeText: "text-[#0284C7]",
  },
  emerald: {
    border: "border-[#D4E4E2] hover:border-[#059669]/50",
    topBar: "bg-[#059669]",
    iconBg: "bg-emerald-50 text-emerald-700",
    badgeText: "text-emerald-700",
  },
  amber: {
    border: "border-[#D4E4E2] hover:border-[#F59E0B]/60",
    topBar: "bg-[#F59E0B]",
    iconBg: "bg-amber-50 text-amber-700",
    badgeText: "text-amber-700",
  },
  rose: {
    border: "border-[#D4E4E2] hover:border-[#DC2626]/50",
    topBar: "bg-[#DC2626]",
    iconBg: "bg-rose-50 text-rose-700",
    badgeText: "text-rose-700",
  },
  slate: {
    border: "border-[#D4E4E2] hover:border-[#6B888E]/60",
    topBar: "bg-[#0E6F7A]",
    iconBg: "bg-[#F5FAF9] text-[#102B32]",
    badgeText: "text-[#48686F]",
  },
};

export function KpiCard({
  title,
  value,
  unit,
  subtitle,
  loading = false,
  accent = "teal",
  icon,
  statusBadge,
  valueClassName,
}: KpiCardProps) {
  const styles = ACCENT_STYLES[accent];

  return (
    <div
      className={`relative flex h-full flex-col justify-between overflow-hidden rounded-xl border bg-white p-4 shadow-[0_1px_3px_rgba(16,43,50,0.05)] transition-all duration-150 hover:shadow-[0_4px_14px_rgba(14,111,122,0.08)] ${styles.border}`}
    >
      <div className={`absolute inset-x-0 top-0 h-[3px] ${styles.topBar}`} />

      <div>
        <div className="flex items-start justify-between gap-2">
          <span className="text-[11px] font-semibold tracking-wide uppercase text-[#48686F] leading-tight">
            {title}
          </span>
          {icon && (
            <div
              className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-lg ${styles.iconBg}`}
            >
              {icon}
            </div>
          )}
        </div>

        {loading ? (
          <div className="mt-3 space-y-2">
            <div className="h-7 w-28 animate-pulse rounded bg-[#E5F0EE]" />
            <div className="h-3 w-20 animate-pulse rounded bg-[#E5F0EE]" />
          </div>
        ) : (
          <div className="mt-2.5 flex flex-wrap items-baseline gap-1.5">
            <span
              className={`${
                valueClassName ?? "aqua-kpi-value text-2xl"
              } text-[#102B32]`}
            >
              {value}
            </span>
            {unit && (
              <span className="font-mono text-xs font-medium text-[#48686F]">
                {unit}
              </span>
            )}
          </div>
        )}
      </div>

      {!loading && (subtitle || statusBadge) && (
        <div className="mt-3 space-y-1 border-t border-[#E5F0EE] pt-2.5">
          {statusBadge && (
            <div
              className={`font-mono text-[10px] font-semibold uppercase tracking-wider ${styles.badgeText}`}
            >
              {statusBadge}
            </div>
          )}
          {subtitle && (
            <p className="text-[11px] leading-relaxed text-[#6B888E] break-words">
              {subtitle}
            </p>
          )}
        </div>
      )}
    </div>
  );
}
