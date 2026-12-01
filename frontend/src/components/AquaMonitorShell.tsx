"use client";

import { useEffect, useState } from "react";
import { AnalyticsDashboard } from "./analytics/AnalyticsDashboard";
import { PipelineWorkspace } from "./PipelineWorkspace";
import { OperatorReviewWorkspace } from "./review/OperatorReviewWorkspace";
import { SystemHealthCard } from "./SystemHealthCard";
import { StatusIndicator } from "./ui/LayoutPrimitives";

type ActiveView = "analytics" | "review" | "pipeline" | "health";

const NAV_ITEMS: { key: ActiveView; label: string; shortLabel: string }[] = [
  { key: "analytics", label: "Analytics", shortLabel: "Analytics" },
  { key: "review", label: "Operator Review", shortLabel: "Review" },
  { key: "pipeline", label: "Data Pipeline", shortLabel: "Pipeline" },
  { key: "health", label: "System Health", shortLabel: "Health" },
];

export function AquaMonitorShell({ appName }: { appName: string }) {
  const [view, setView] = useState<ActiveView>("analytics");
  const [dbStatus, setDbStatus] = useState<"checking" | "online" | "degraded">("checking");

  useEffect(() => {
    let active = true;
    fetch("/api/health/database", { cache: "no-store" })
      .then((res) => (res.ok ? res.json() : Promise.reject(new Error("unhealthy"))))
      .then((data) => {
        if (!active) return;
        setDbStatus(data?.connected ? "online" : "degraded");
      })
      .catch(() => {
        if (!active) return;
        setDbStatus("degraded");
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="min-h-screen overflow-x-hidden bg-[#F5FAF9] text-[#102B32] selection:bg-[#14B8A6]/20 selection:text-[#102B32]">
      {/* Deep Teal -> Teal -> Aqua Integrated Hero Topbar */}
      <header className="sticky top-0 z-30 border-b border-[#0E6F7A]/30 bg-gradient-to-r from-[#0E6F7A] via-[#0F848F] to-[#14B8A6] text-white shadow-[0_2px_12px_rgba(14,111,122,0.18)]">
        <div className="mx-auto max-w-7xl px-4 sm:px-6">
          <div className="flex min-h-[64px] items-center justify-between gap-4 py-2.5">
            {/* Left: Brand & Water Mark */}
            <div className="flex items-center gap-3 shrink-0">
              <div className="relative flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-white/25 bg-white/15 shadow-xs">
                <svg
                  className="h-4.5 w-4.5 text-[#E0F9FF]"
                  fill="none"
                  viewBox="0 0 24 24"
                  stroke="currentColor"
                  strokeWidth={2}
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    d="M12 2.69l5.66 5.66a8 8 0 11-11.31 0z"
                  />
                </svg>
                <span className="absolute -bottom-0.5 -right-0.5 h-2 w-2 rounded-full border border-[#0E6F7A] bg-[#7DD3FC]" />
              </div>

              <div className="leading-tight">
                <h1 className="font-sans text-sm font-bold tracking-tight text-white sm:text-base">
                  {appName}
                </h1>
                <p className="text-[11px] font-medium text-[#E0F9FF]/85">
                  Environmental Intelligence
                </p>
              </div>
            </div>

            {/* Middle: Horizontal Navigation (Desktop & Large Tablet) */}
            <nav
              aria-label="Primary Navigation"
              className="hidden lg:flex items-center gap-1 rounded-xl border border-white/20 bg-white/10 p-1 backdrop-blur-xs"
            >
              {NAV_ITEMS.map((item) => {
                const isActive = view === item.key;
                return (
                  <button
                    key={item.key}
                    type="button"
                    onClick={() => setView(item.key)}
                    aria-current={isActive ? "page" : undefined}
                    className={`relative cursor-pointer rounded-lg px-3.5 py-1.5 text-xs font-semibold transition-all duration-150 ${
                      isActive
                        ? "bg-white text-[#0E6F7A] shadow-xs"
                        : "text-[#E0F9FF] hover:bg-white/15 hover:text-white"
                    }`}
                  >
                    {item.label}
                  </button>
                );
              })}
            </nav>

            {/* Right: Facility Context + Live System Status */}
            <div className="flex items-center gap-2.5 shrink-0">
              <div className="flex items-center gap-2 rounded-lg border border-white/20 bg-white/10 px-2.5 py-1.5 text-[11px]">
                <span className="font-mono font-bold text-[#E0F9FF]">WTP-01</span>
                <span className="hidden text-white/40 sm:inline">·</span>
                <span className="hidden text-white/90 sm:inline">Sector 4</span>
                <span className="hidden text-white/40 md:inline">·</span>
                <span className="hidden font-mono text-[#E0F9FF]/90 md:inline">45 MLD</span>
              </div>

              <div className="hidden sm:flex items-center rounded-lg border border-white/20 bg-white/10 px-2.5 py-1.5 text-white">
                <StatusIndicator
                  tone={dbStatus === "online" ? "ok" : dbStatus === "checking" ? "teal" : "crit"}
                  label={
                    dbStatus === "online"
                      ? "System Online"
                      : dbStatus === "checking"
                      ? "Checking"
                      : "DB Alert"
                  }
                  pulse={dbStatus === "online"}
                />
              </div>
            </div>
          </div>

          {/* Responsive Secondary Row: Horizontal Navigation for Tablet & Mobile (< lg) */}
          <nav
            aria-label="Mobile and Tablet Navigation"
            className="flex lg:hidden items-center justify-between gap-1 border-t border-white/15 py-2"
          >
            <div className="grid w-full grid-cols-4 gap-1 rounded-xl border border-white/20 bg-white/10 p-1">
              {NAV_ITEMS.map((item) => {
                const isActive = view === item.key;
                return (
                  <button
                    key={item.key}
                    type="button"
                    onClick={() => setView(item.key)}
                    aria-current={isActive ? "page" : undefined}
                    className={`relative cursor-pointer truncate rounded-lg px-2 py-1.5 text-center text-[11px] font-semibold transition-all duration-150 ${
                      isActive
                        ? "bg-white text-[#0E6F7A] shadow-xs"
                        : "text-[#E0F9FF] hover:bg-white/15 hover:text-white"
                    }`}
                  >
                    <span className="hidden sm:inline">{item.label}</span>
                    <span className="sm:hidden">{item.shortLabel}</span>
                  </button>
                );
              })}
            </div>
          </nav>
        </div>
      </header>

      {/* Soft Canvas Main Workspace */}
      <main className="mx-auto max-w-7xl px-4 py-7 sm:px-6">
        {view === "analytics" && <AnalyticsDashboard />}
        {view === "review" && <OperatorReviewWorkspace />}
        {view === "pipeline" && <PipelineWorkspace />}
        {view === "health" && <SystemHealthCard />}
      </main>
    </div>
  );
}
