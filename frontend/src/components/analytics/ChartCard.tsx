"use client";

import type { ReactNode } from "react";

interface ChartCardProps {
  title: string;
  subtitle?: string;
  badge?: string;
  loading?: boolean;
  empty?: boolean;
  emptyMessage?: string;
  action?: ReactNode;
  children: ReactNode;
}

export function ChartCard({
  title,
  subtitle,
  badge,
  loading = false,
  empty = false,
  emptyMessage = "No records match the selected filters.",
  action,
  children,
}: ChartCardProps) {
  return (
    <div className="flex flex-col justify-between rounded-xl border border-[#D4E4E2] bg-white p-5 shadow-[0_1px_3px_rgba(16,43,50,0.05)] transition-colors duration-150 hover:border-[#14B8A6]/60">
      <div className="mb-4 flex items-start justify-between gap-3 border-b border-[#E5F0EE] pb-3">
        <div>
          <h3 className="text-sm font-semibold tracking-tight text-[#102B32]">
            {title}
          </h3>
          {subtitle && (
            <p className="mt-1 text-xs leading-relaxed text-[#48686F]">
              {subtitle}
            </p>
          )}
        </div>
        <div className="flex items-center gap-2 shrink-0">
          {badge && (
            <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#0E6F7A]">
              {badge}
            </span>
          )}
          {action}
        </div>
      </div>

      {loading ? (
        <div className="flex h-[270px] w-full items-center justify-center rounded-lg bg-[#F5FAF9]">
          <div className="flex flex-col items-center gap-2">
            <div className="h-6 w-6 animate-spin rounded-full border-2 border-[#0E6F7A] border-t-transparent" />
            <span className="font-mono text-xs text-[#48686F]">Loading metrics...</span>
          </div>
        </div>
      ) : empty ? (
        <div className="flex h-[270px] items-center justify-center rounded-lg border border-dashed border-[#D4E4E2] bg-[#F5FAF9] px-4 text-center text-xs text-[#48686F]">
          <div className="space-y-1">
            <p className="font-medium text-[#102B32]">{emptyMessage}</p>
            <p className="text-[11px] text-[#6B888E]">
              Adjust date or parameter filters to load data.
            </p>
          </div>
        </div>
      ) : (
        <div className="h-[270px] w-full">{children}</div>
      )}
    </div>
  );
}
