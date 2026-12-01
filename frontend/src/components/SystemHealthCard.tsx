"use client";

import { useCallback, useEffect, useState } from "react";
import { KpiCard } from "./analytics/KpiCard";
import {
  FilterControlSurface,
  IndustrialHeroBanner,
  SectionHeader,
  StatusIndicator,
} from "./ui/LayoutPrimitives";

interface ApiHealth {
  status: string;
  service: string;
  version: string;
  environment: string;
  timestamp: string;
}

interface DbHealth {
  status: string;
  database: string;
  connected: boolean;
  latency_ms: number | null;
  detail: string | null;
  timestamp: string;
}

type OverallStatus = "checking" | "operational" | "degraded" | "unavailable";

const REQUEST_TIMEOUT_MS = 10000;

function formatTimestamp(iso: string | null | undefined): string {
  if (!iso) return "—";
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return iso;
  return parsed.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

async function fetchWithTimeout(
  url: string,
  signal?: AbortSignal
): Promise<{ response: Response; elapsedMs: number }> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  const onParentAbort = () => controller.abort();
  signal?.addEventListener("abort", onParentAbort, { once: true });

  const start = performance.now();
  try {
    const response = await fetch(url, {
      cache: "no-store",
      signal: controller.signal,
    });
    const elapsedMs = Math.round(performance.now() - start);
    return { response, elapsedMs };
  } finally {
    window.clearTimeout(timer);
    signal?.removeEventListener("abort", onParentAbort);
  }
}

export function SystemHealthCard() {
  const [apiHealth, setApiHealth] = useState<ApiHealth | null>(null);
  const [dbHealth, setDbHealth] = useState<DbHealth | null>(null);
  const [apiHttpStatus, setApiHttpStatus] = useState<number | null>(null);
  const [dbHttpStatus, setDbHttpStatus] = useState<number | null>(null);
  const [apiRttMs, setApiRttMs] = useState<number | null>(null);
  const [dbRttMs, setDbRttMs] = useState<number | null>(null);
  const [apiError, setApiError] = useState<string | null>(null);
  const [dbError, setDbError] = useState<string | null>(null);
  const [lastSuccessAt, setLastSuccessAt] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const runProbe = useCallback(async (signal?: AbortSignal) => {
    return Promise.allSettled([
      (async () => {
        const { response, elapsedMs } = await fetchWithTimeout("/api/health", signal);
        const body = (await response.json().catch(() => null)) as ApiHealth | null;
        return { response, elapsedMs, body };
      })(),
      (async () => {
        const { response, elapsedMs } = await fetchWithTimeout("/api/health/database", signal);
        const body = (await response.json().catch(() => null)) as DbHealth | null;
        return { response, elapsedMs, body };
      })(),
    ]);
  }, []);

  const applyProbeResults = useCallback(
    (
      outcomes: Awaited<ReturnType<typeof runProbe>>,
      signal?: AbortSignal
    ) => {
      if (signal?.aborted) return;

      const [apiOutcome, dbOutcome] = outcomes;
      let apiOk = false;
      let dbOk = false;

      if (apiOutcome.status === "fulfilled") {
        const { response, elapsedMs, body } = apiOutcome.value;
        setApiHttpStatus(response.status);
        setApiRttMs(elapsedMs);
        if (response.ok && body) {
          setApiHealth(body);
          setApiError(null);
          apiOk = body.status === "ok";
        } else {
          setApiHealth(null);
          setApiError(`FastAPI health endpoint returned HTTP ${response.status}`);
        }
      } else {
        const reason = apiOutcome.reason;
        const isTimeout = reason instanceof DOMException && reason.name === "AbortError";
        setApiHealth(null);
        setApiHttpStatus(null);
        setApiRttMs(null);
        setApiError(
          isTimeout
            ? `FastAPI health request timed out after ${REQUEST_TIMEOUT_MS / 1000}s`
            : reason instanceof Error
            ? reason.message
            : "Failed to reach /api/health"
        );
      }

      if (dbOutcome.status === "fulfilled") {
        const { response, elapsedMs, body } = dbOutcome.value;
        setDbHttpStatus(response.status);
        setDbRttMs(elapsedMs);
        if (body) {
          setDbHealth(body);
          dbOk = response.ok && body.connected === true;
          if (!response.ok || !body.connected) {
            setDbError(body.detail ?? `Database health endpoint returned HTTP ${response.status}`);
          } else {
            setDbError(null);
          }
        } else {
          setDbHealth(null);
          setDbError(`Database health endpoint returned HTTP ${response.status}`);
        }
      } else {
        const reason = dbOutcome.reason;
        const isTimeout = reason instanceof DOMException && reason.name === "AbortError";
        setDbHealth(null);
        setDbHttpStatus(null);
        setDbRttMs(null);
        setDbError(
          isTimeout
            ? `Database health request timed out after ${REQUEST_TIMEOUT_MS / 1000}s`
            : reason instanceof Error
            ? reason.message
            : "Failed to reach /api/health/database"
        );
      }

      if (apiOk && dbOk) {
        setLastSuccessAt(new Date().toISOString());
      }
      setLoading(false);
    },
    []
  );

  const handlePingServices = useCallback(async () => {
    setLoading(true);
    setApiError(null);
    setDbError(null);
    const outcomes = await runProbe();
    applyProbeResults(outcomes);
  }, [runProbe, applyProbeResults]);

  useEffect(() => {
    const controller = new AbortController();
    runProbe(controller.signal).then((outcomes) => {
      applyProbeResults(outcomes, controller.signal);
    });
    return () => {
      controller.abort();
    };
  }, [runProbe, applyProbeResults]);

  const overallStatus: OverallStatus = (() => {
    if (loading && !apiHealth && !dbHealth && !apiError && !dbError) {
      return "checking";
    }
    const apiUp = apiHealth?.status === "ok" && !apiError;
    const dbUp = dbHealth?.connected === true && !dbError;
    if (apiUp && dbUp) return "operational";
    if (apiUp || dbUp) return "degraded";
    return "unavailable";
  })();

  const statusConfig: Record<
    OverallStatus,
    {
      tone: "ok" | "warn" | "crit" | "teal";
      label: string;
      summary: string;
    }
  > = {
    operational: {
      tone: "ok",
      label: "OPERATIONAL",
      summary:
        "All core services are reachable. FastAPI backend and PostgreSQL 16 engine verified via live health checks.",
    },
    degraded: {
      tone: "warn",
      label: "DEGRADED",
      summary:
        "Partial infrastructure availability detected. Inspect individual service panels below for diagnostic details.",
    },
    unavailable: {
      tone: "crit",
      label: "UNAVAILABLE",
      summary:
        "Core backend health endpoints could not be verified. Check FastAPI container status and proxy connectivity.",
    },
    checking: {
      tone: "teal",
      label: "CHECKING",
      summary: "Querying live FastAPI and PostgreSQL health endpoints...",
    },
  };

  const activeStatus = statusConfig[overallStatus];
  const combinedErrors = [apiError, dbError].filter((msg): msg is string => Boolean(msg));

  const primaryLatency =
    dbHealth?.latency_ms !== null && dbHealth?.latency_ms !== undefined
      ? `${dbHealth.latency_ms}`
      : apiRttMs !== null
      ? `${apiRttMs}`
      : "—";

  const latencyUnit =
    (dbHealth?.latency_ms !== null && dbHealth?.latency_ms !== undefined) || apiRttMs !== null
      ? "ms"
      : undefined;

  return (
    <div className="space-y-6">
      {/* 1. Environmental Intelligence Infrastructure Hero */}
      <IndustrialHeroBanner
        eyebrow="INFRASTRUCTURE & SERVICE DIAGNOSTICS · WTP-01"
        title="System Health"
        description="Live operational telemetry across the Next.js proxy layer, FastAPI application server, and PostgreSQL 16 database engine."
        imageSrc="/images/wtp-hero.jpg"
        imageAlt="Water treatment plant pipelines and monitoring infrastructure"
        actions={
          <div className="flex flex-wrap items-center gap-3">
            <div className="rounded-xl border border-white/25 bg-white/10 px-3 py-2 text-right backdrop-blur-xs">
              <div className="font-mono text-[10px] uppercase tracking-wider text-[#E0F9FF]">
                Last Successful Check
              </div>
              <div className="font-mono text-xs font-medium text-white">
                {lastSuccessAt ? formatTimestamp(lastSuccessAt) : "Pending verification"}
              </div>
            </div>

            <button
              type="button"
              onClick={() => void handlePingServices()}
              disabled={loading}
              className="inline-flex cursor-pointer items-center gap-2 rounded-lg bg-white px-4 py-2.5 text-xs font-semibold text-[#0E6F7A] shadow-xs transition hover:bg-[#E0F9FF] disabled:cursor-not-allowed disabled:opacity-60"
            >
              <svg
                className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`}
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
                strokeWidth={2}
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"
                />
              </svg>
              {loading ? "Pinging Services..." : "Ping Services"}
            </button>
          </div>
        }
      />

      {/* 2. Overall System Status Strip */}
      <FilterControlSurface>
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex flex-col gap-1 sm:flex-row sm:items-center sm:gap-4">
            <div className="shrink-0">
              <StatusIndicator
                tone={activeStatus.tone}
                label={activeStatus.label}
                pulse={overallStatus === "operational" || overallStatus === "checking"}
              />
            </div>
            <p className="text-xs leading-relaxed text-[#48686F]">{activeStatus.summary}</p>
          </div>

          <div className="flex items-center gap-4 shrink-0 font-mono text-[11px] text-[#48686F]">
            <span>
              API:{" "}
              <span className="font-semibold text-[#102B32]">
                {apiHttpStatus !== null ? `HTTP ${apiHttpStatus}` : apiError ? "ERR" : "—"}
              </span>
            </span>
            <span className="text-[#D4E4E2]">|</span>
            <span>
              DB:{" "}
              <span className="font-semibold text-[#102B32]">
                {dbHttpStatus !== null ? `HTTP ${dbHttpStatus}` : dbError ? "ERR" : "—"}
              </span>
            </span>
          </div>
        </div>
      </FilterControlSurface>

      {/* Error / Failure Details Banner */}
      {combinedErrors.length > 0 && (
        <div
          role="alert"
          className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700"
        >
          <div className="font-mono text-[11px] font-semibold uppercase tracking-wider text-rose-800">
            Diagnostic Alert
          </div>
          <ul className="mt-1 space-y-1 font-mono text-[11px]">
            {combinedErrors.map((msg) => (
              <li key={msg}>{msg}</li>
            ))}
          </ul>
        </div>
      )}

      {/* 3. Infrastructure Overview KPI Grid */}
      <section aria-label="Infrastructure Overview">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <KpiCard
            valueClassName="font-sans text-2xl font-semibold tracking-tight tabular-nums"
            title="Frontend Application"
            value="Operational"
            subtitle="Next.js 16 · App Router & /api proxy"
            accent="emerald"
            statusBadge="ACTIVE"
            icon={
              <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M9.75 17L9 20l-1 1h8l-1-1-.75-3M3 13h18M5 17h14a2 2 0 002-2V5a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z" />
              </svg>
            }
          />

          <KpiCard
            valueClassName="font-sans text-2xl font-semibold tracking-tight tabular-nums"
            title="FastAPI Backend"
            value={
              apiHealth?.status === "ok"
                ? "Operational"
                : apiError
                ? "Unavailable"
                : loading
                ? "Checking"
                : "Degraded"
            }
            subtitle={
              apiHealth
                ? `${apiHealth.service} · v${apiHealth.version} (${apiHealth.environment})`
                : apiError ?? "Querying /api/health"
            }
            loading={loading && !apiHealth && !apiError}
            accent={apiHealth?.status === "ok" ? "emerald" : apiError ? "rose" : "amber"}
            statusBadge={
              apiHttpStatus !== null ? `HTTP ${apiHttpStatus}` : apiError ? "UNREACHABLE" : "PENDING"
            }
            icon={
              <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M5 12h14M5 12a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v4a2 2 0 01-2 2M5 12a2 2 0 00-2 2v4a2 2 0 002 2h14a2 2 0 002-2v-4a2 2 0 00-2-2" />
              </svg>
            }
          />

          <KpiCard
            valueClassName="font-sans text-2xl font-semibold tracking-tight tabular-nums"
            title="PostgreSQL Engine"
            value={
              dbHealth?.connected
                ? "Connected"
                : dbHealth || dbError
                ? "Disconnected"
                : loading
                ? "Checking"
                : "Unknown"
            }
            subtitle={
              dbHealth?.database
                ? `Database: ${dbHealth.database}`
                : dbError ?? "Querying /api/health/database"
            }
            loading={loading && !dbHealth && !dbError}
            accent={dbHealth?.connected ? "emerald" : "rose"}
            statusBadge={
              dbHealth?.connected ? "SELECT 1 OK" : dbError ? "FAILED" : "PENDING"
            }
            icon={
              <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M4 7v10c0 2.21 3.582 4 8 4s8-1.79 8-4V7M4 7c0 2.21 3.582 4 8 4s8-1.79 8-4M4 7c0-2.21 3.582-4 8-4s8 1.79 8 4m0 5c0 2.21-3.582 4-8 4s-8-1.79-8-4" />
              </svg>
            }
          />

          <KpiCard
            valueClassName="font-sans text-2xl font-semibold tracking-tight tabular-nums"
            title="Measured Latency"
            value={primaryLatency}
            unit={latencyUnit}
            subtitle={
              dbHealth?.latency_ms !== null && dbHealth?.latency_ms !== undefined
                ? "PostgreSQL SELECT 1 query latency"
                : apiRttMs !== null
                ? "Measured /api/health proxy round-trip"
                : "No live latency measurement"
            }
            loading={loading && primaryLatency === "—"}
            accent="teal"
            statusBadge={
              dbHealth?.latency_ms !== null && dbHealth?.latency_ms !== undefined
                ? "DB QUERY"
                : apiRttMs !== null
                ? "PROXY RTT"
                : "NO DATA"
            }
            icon={
              <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M13 10V3L4 14h7v7l9-11h-7z" />
              </svg>
            }
          />
        </div>
      </section>

      {/* 4. Detailed Service Health & Database Connectivity Panels */}
      <section aria-label="Service Health Details" className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        {/* FastAPI Application Panel */}
        <div className="rounded-xl border border-[#D4E4E2] bg-white p-5 shadow-[0_1px_3px_rgba(16,43,50,0.05)]">
          <SectionHeader
            title="FastAPI Application Service"
            subtitle="Endpoint: GET /api/health"
            right={
              <StatusIndicator
                tone={apiHealth?.status === "ok" ? "ok" : apiError ? "crit" : "warn"}
                label={
                  apiHealth?.status === "ok"
                    ? "OPERATIONAL"
                    : apiError
                    ? "UNAVAILABLE"
                    : loading
                    ? "CHECKING"
                    : "DEGRADED"
                }
              />
            }
          />

          <dl className="mt-4 space-y-2.5 text-xs">
            <div className="flex items-center justify-between gap-4 border-b border-[#E5F0EE] pb-2">
              <dt className="text-[#48686F]">Service Title</dt>
              <dd className="font-mono font-medium text-[#102B32]">{apiHealth?.service ?? "—"}</dd>
            </div>
            <div className="flex items-center justify-between gap-4 border-b border-[#E5F0EE] pb-2">
              <dt className="text-[#48686F]">Application Version</dt>
              <dd className="font-mono text-[#102B32]">{apiHealth?.version ?? "—"}</dd>
            </div>
            <div className="flex items-center justify-between gap-4 border-b border-[#E5F0EE] pb-2">
              <dt className="text-[#48686F]">Runtime Environment</dt>
              <dd className="font-mono text-[#0E6F7A]">{apiHealth?.environment ?? "—"}</dd>
            </div>
            <div className="flex items-center justify-between gap-4 border-b border-[#E5F0EE] pb-2">
              <dt className="text-[#48686F]">HTTP Response Status</dt>
              <dd className="font-mono text-[#102B32]">
                {apiHttpStatus !== null ? `HTTP ${apiHttpStatus}` : apiError ? "Request Failed" : "—"}
              </dd>
            </div>
            <div className="flex items-center justify-between gap-4 border-b border-[#E5F0EE] pb-2">
              <dt className="text-[#48686F]">Measured Proxy RTT</dt>
              <dd className="font-mono text-[#102B32]">
                {apiRttMs !== null ? `${apiRttMs} ms` : "—"}
              </dd>
            </div>
            <div className="flex items-center justify-between gap-4 pt-0.5">
              <dt className="text-[#48686F]">Backend Timestamp</dt>
              <dd className="font-mono text-[11px] text-[#6B888E]">
                {formatTimestamp(apiHealth?.timestamp)}
              </dd>
            </div>
          </dl>
        </div>

        {/* PostgreSQL Database Panel */}
        <div className="rounded-xl border border-[#D4E4E2] bg-white p-5 shadow-[0_1px_3px_rgba(16,43,50,0.05)]">
          <SectionHeader
            title="PostgreSQL Database Connectivity"
            subtitle="Endpoint: GET /api/health/database"
            right={
              <StatusIndicator
                tone={dbHealth?.connected ? "ok" : loading ? "teal" : "crit"}
                label={
                  dbHealth?.connected
                    ? "OPERATIONAL"
                    : loading
                    ? "CHECKING"
                    : "DISCONNECTED"
                }
              />
            }
          />

          <dl className="mt-4 space-y-2.5 text-xs">
            <div className="flex items-center justify-between gap-4 border-b border-[#E5F0EE] pb-2">
              <dt className="text-[#48686F]">Active Database</dt>
              <dd className="font-mono font-medium text-[#102B32]">{dbHealth?.database ?? "—"}</dd>
            </div>
            <div className="flex items-center justify-between gap-4 border-b border-[#E5F0EE] pb-2">
              <dt className="text-[#48686F]">Connection State</dt>
              <dd
                className={`font-mono font-medium ${
                  dbHealth?.connected ? "text-emerald-700" : "text-rose-700"
                }`}
              >
                {dbHealth
                  ? dbHealth.connected
                    ? "Connected (SELECT 1)"
                    : "Disconnected"
                  : dbError
                  ? "Unavailable"
                  : "—"}
              </dd>
            </div>
            <div className="flex items-center justify-between gap-4 border-b border-[#E5F0EE] pb-2">
              <dt className="text-[#48686F]">SQL Query Latency</dt>
              <dd className="font-mono font-medium text-[#0E6F7A]">
                {dbHealth?.latency_ms !== null && dbHealth?.latency_ms !== undefined
                  ? `${dbHealth.latency_ms} ms`
                  : "—"}
              </dd>
            </div>
            <div className="flex items-center justify-between gap-4 border-b border-[#E5F0EE] pb-2">
              <dt className="text-[#48686F]">Proxy Round-Trip</dt>
              <dd className="font-mono text-[#102B32]">
                {dbRttMs !== null ? `${dbRttMs} ms` : "—"}
              </dd>
            </div>
            <div className="flex items-center justify-between gap-4 border-b border-[#E5F0EE] pb-2">
              <dt className="text-[#48686F] shrink-0">Diagnostic Detail</dt>
              <dd className="text-right font-mono text-[11px] text-[#48686F] break-words">
                {dbHealth?.detail ?? dbError ?? "—"}
              </dd>
            </div>
            <div className="flex items-center justify-between gap-4 pt-0.5">
              <dt className="text-[#48686F]">Backend Timestamp</dt>
              <dd className="font-mono text-[11px] text-[#6B888E]">
                {formatTimestamp(dbHealth?.timestamp)}
              </dd>
            </div>
          </dl>
        </div>
      </section>

      {/* 5. API Connectivity & Proxy Telemetry */}
      <section className="rounded-xl border border-[#D4E4E2] bg-white p-5 shadow-[0_1px_3px_rgba(16,43,50,0.05)]">
        <SectionHeader
          title="API Connectivity & Proxy Configuration"
          subtitle="Next.js App Router rewrite verification and timeout policy"
        />
        <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div className="rounded-lg border border-[#D4E4E2] bg-[#F5FAF9] p-3.5">
            <div className="font-mono text-[10px] uppercase tracking-wider text-[#48686F]">
              Proxy Route
            </div>
            <div className="mt-1 font-mono text-xs text-[#102B32]">
              /api/health · /api/health/database
            </div>
          </div>
          <div className="rounded-lg border border-[#D4E4E2] bg-[#F5FAF9] p-3.5">
            <div className="font-mono text-[10px] uppercase tracking-wider text-[#48686F]">
              Request Timeout Policy
            </div>
            <div className="mt-1 font-mono text-xs text-[#102B32]">
              {REQUEST_TIMEOUT_MS / 1000}s AbortController (no-store)
            </div>
          </div>
          <div className="rounded-lg border border-[#D4E4E2] bg-[#F5FAF9] p-3.5">
            <div className="font-mono text-[10px] uppercase tracking-wider text-[#48686F]">
              Verification Scope
            </div>
            <div className="mt-1 font-mono text-xs text-[#48686F]">
              Live FastAPI &amp; PostgreSQL SELECT 1 probes
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
