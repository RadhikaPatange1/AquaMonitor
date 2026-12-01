"use client";

import { useEffect, useState } from "react";
import { KpiCard } from "../analytics/KpiCard";
import {
  FilterControlSurface,
  IndustrialHeroBanner,
  SectionHeader,
} from "../ui/LayoutPrimitives";
import type {
  EvidenceDetailResponse,
  ReviewFinding,
  ReviewSummaryResponse,
  TimePeriodItem,
} from "./types";

const PARAMETERS = [
  "ALL",
  "Turbidity",
  "pH",
  "Chlorine residual",
  "Temperature",
  "Flow rate",
];

const CATEGORIES = [
  "ALL",
  "THRESHOLD_VIOLATION",
  "INVALID_MEASUREMENT",
  "MISSING_VALUE",
  "DUPLICATE_RECORD",
  "UNMATCHED_SAMPLE",
  "SENSOR_LAB_UNIT_MISMATCH",
  "SENSOR_LAB_UNMATCHED_SAMPLE",
  "SENSOR_LAB_NO_WINDOW_MATCH",
  "SENSOR_LAB_SKIPPED_INVALID_LAB",
];

const PAGE_SIZE = 15;
const PERIOD_PAGE_SIZE = 18;

export function OperatorReviewWorkspace() {
  const [startDate, setStartDate] = useState("2026-09-01");
  const [endDate, setEndDate] = useState("2026-09-30");
  const [parameter, setParameter] = useState("ALL");
  const [refreshTick, setRefreshTick] = useState(0);

  const [summaryData, setSummaryData] = useState<ReviewSummaryResponse | null>(null);
  const [periods, setPeriods] = useState<TimePeriodItem[]>([]);
  const [periodOffset, setPeriodOffset] = useState(0);
  const [overviewLoading, setOverviewLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Findings Explorer state
  const [selectedTimePeriod, setSelectedTimePeriod] = useState<TimePeriodItem | null>(null);
  const [findings, setFindings] = useState<ReviewFinding[]>([]);
  const [findingsTotal, setFindingsTotal] = useState(0);
  const [findingsOffset, setFindingsOffset] = useState(0);
  const [severity, setSeverity] = useState("ALL");
  const [category, setCategory] = useState("ALL");
  const [search, setSearch] = useState("");
  const [sortBy, setSortBy] = useState("timestamp");
  const [sortDir, setSortDir] = useState<"desc" | "asc">("desc");
  const [findingsLoading, setFindingsLoading] = useState(true);

  // Evidence Detail state
  const [selectedFindingId, setSelectedFindingId] = useState<string | null>(null);
  const [evidence, setEvidence] = useState<EvidenceDetailResponse | null>(null);
  const [evidenceLoading, setEvidenceLoading] = useState(false);

  // Report download state
  const [reportDownloading, setReportDownloading] = useState(false);

  // Load summary + time periods
  useEffect(() => {
    let active = true;
    const params = new URLSearchParams();
    if (startDate) params.set("start_date", startDate);
    if (endDate) params.set("end_date", endDate);
    if (parameter !== "ALL") params.set("parameter", parameter);
    const qs = params.toString() ? `?${params.toString()}` : "";

    Promise.all([
      fetch(`/api/review/summary${qs}`, { cache: "no-store" }),
      fetch(`/api/review/time-periods${qs}`, { cache: "no-store" }),
    ])
      .then(async ([sumRes, tpRes]) => {
        if (!sumRes.ok) {
          const body = await sumRes.json().catch(() => ({}));
          throw new Error(body.detail ?? `Review summary failed (HTTP ${sumRes.status})`);
        }
        if (!tpRes.ok) {
          throw new Error(`Time periods API failed (HTTP ${tpRes.status})`);
        }
        return {
          summary: (await sumRes.json()) as ReviewSummaryResponse,
          tp: (await tpRes.json()) as { items?: TimePeriodItem[] },
        };
      })
      .then(({ summary, tp }) => {
        if (!active) return;
        setSummaryData(summary);
        setPeriods(tp.items ?? []);
        setPeriodOffset(0);
        setError(null);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Failed to load operator review");
      })
      .finally(() => {
        if (active) setOverviewLoading(false);
      });

    return () => {
      active = false;
    };
  }, [startDate, endDate, parameter, refreshTick]);

  // Load paginated findings (optionally scoped to selectedTimePeriod without mutating top-level scope)
  useEffect(() => {
    let active = true;
    const effectiveStartDate = selectedTimePeriod?.start_time
      ? selectedTimePeriod.start_time.slice(0, 10)
      : startDate;
    const effectiveEndDate = selectedTimePeriod?.end_time
      ? selectedTimePeriod.end_time.slice(0, 10)
      : endDate;
    const effectiveParameter = selectedTimePeriod?.parameter ?? parameter;

    const params = new URLSearchParams({
      limit: String(selectedTimePeriod ? 100 : PAGE_SIZE),
      offset: String(selectedTimePeriod ? 0 : findingsOffset),
      sort_by: sortBy,
      sort_dir: sortDir,
    });
    if (effectiveStartDate) params.set("start_date", effectiveStartDate);
    if (effectiveEndDate) params.set("end_date", effectiveEndDate);
    if (effectiveParameter !== "ALL") params.set("parameter", effectiveParameter);
    if (severity !== "ALL") params.set("severity", severity);
    if (category !== "ALL") params.set("category", category);
    if (search.trim()) params.set("search", search.trim());

    fetch(`/api/review/findings?${params.toString()}`, { cache: "no-store" })
      .then(async (res) => {
        if (!res.ok) {
          const body = await res.json().catch(() => ({}));
          throw new Error(body.detail ?? `Findings API failed (HTTP ${res.status})`);
        }
        return res.json();
      })
      .then((json) => {
        if (!active) return;
        const rawItems = (json.items ?? []) as ReviewFinding[];
        if (selectedTimePeriod) {
          const startMs = selectedTimePeriod.start_time
            ? Date.parse(selectedTimePeriod.start_time)
            : Number.NEGATIVE_INFINITY;
          const endMs = selectedTimePeriod.end_time
            ? Date.parse(selectedTimePeriod.end_time)
            : Number.POSITIVE_INFINITY;
          const scopedItems = rawItems.filter((f) => {
            if (!f.first_observed_at) return true;
            const obsMs = Date.parse(f.first_observed_at);
            if (Number.isNaN(obsMs)) return true;
            return obsMs >= startMs && obsMs <= endMs;
          });
          setFindings(scopedItems.slice(findingsOffset, findingsOffset + PAGE_SIZE));
          setFindingsTotal(scopedItems.length);
        } else {
          setFindings(rawItems);
          setFindingsTotal((json.total ?? 0) as number);
        }
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Failed to load findings");
      })
      .finally(() => {
        if (active) setFindingsLoading(false);
      });

    return () => {
      active = false;
    };
  }, [
    startDate,
    endDate,
    parameter,
    selectedTimePeriod,
    severity,
    category,
    search,
    sortBy,
    sortDir,
    findingsOffset,
    refreshTick,
  ]);

  const handleSelectFinding = async (findingId: string) => {
    setSelectedFindingId(findingId);
    setEvidenceLoading(true);
    setEvidence(null);
    try {
      const res = await fetch(`/api/review/evidence/${encodeURIComponent(findingId)}`, {
        cache: "no-store",
      });
      if (!res.ok) {
        throw new Error(`Evidence API returned HTTP ${res.status}`);
      }
      const data = (await res.json()) as EvidenceDetailResponse;
      setEvidence(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load evidence");
    } finally {
      setEvidenceLoading(false);
    }
  };

  const handleTogglePeriod = (tp: TimePeriodItem) => {
    setFindingsLoading(true);
    setFindingsOffset(0);
    setSelectedFindingId(null);
    setEvidence(null);
    setSelectedTimePeriod((prev) => (prev?.period_id === tp.period_id ? null : tp));
  };

  const handleDownloadReport = async () => {
    setReportDownloading(true);
    setError(null);
    try {
      const params = new URLSearchParams({ format: "pdf" });
      if (startDate) params.set("start_date", startDate);
      if (endDate) params.set("end_date", endDate);
      if (parameter !== "ALL") params.set("parameter", parameter);

      const res = await fetch(`/api/review/report?${params.toString()}`, {
        cache: "no-store",
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.detail ?? `Report generation failed (HTTP ${res.status})`);
      }
      const blob = await res.blob();
      const disp = res.headers.get("Content-Disposition") ?? "";
      const match = disp.match(/filename="?([^"]+)"?/i);
      const filename = match?.[1] ?? "aquamonitor_operator_report.pdf";

      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to download operator report");
    } finally {
      setReportDownloading(false);
    }
  };

  const ov = summaryData?.overview;
  const counts = ov?.review_counts;
  const measures = ov?.summary_measures;

  return (
    <div className="space-y-7">
      {/* 1. Investigation Header */}
      <IndustrialHeroBanner
        eyebrow="WTP-01 · OPERATOR REVIEW & EVIDENCE TRACEABILITY"
        title="Operator Review"
        imageSrc="/images/wtp-hero.jpg"
        imageAlt="Water treatment filtration tanks and monitoring infrastructure"
        description={
          ov?.threshold_policy_note ??
          "Inspect non-statutory demonstration threshold breaches, grouped 6-hour review periods, and sensor–lab alignment discrepancies."
        }
      />

      {/* Filter & Report Action Surface */}
      <FilterControlSurface>
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex flex-wrap items-center gap-2 text-xs text-[#48686F]">
            <span className="font-mono text-[11px] font-semibold uppercase tracking-wider text-[#0E6F7A]">
              Investigation Scope
            </span>
            <span className="text-[#D4E4E2]">|</span>
            <span>
              Window:{" "}
              <strong className="font-mono text-[#102B32]">
                {startDate || "All"} → {endDate || "All"}
              </strong>
            </span>
            <span className="text-[#D4E4E2]">·</span>
            <span>
              Parameter:{" "}
              <strong className="font-mono text-[#102B32]">{parameter}</strong>
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <div className="flex items-center gap-1.5 rounded-lg border border-[#D4E4E2] bg-[#F5FAF9] px-3 py-1.5 text-xs">
              <span className="font-mono text-[11px] font-semibold text-[#48686F] uppercase">
                From:
              </span>
              <input
                type="date"
                value={startDate}
                onChange={(e) => {
                  setOverviewLoading(true);
                  setFindingsLoading(true);
                  setSelectedTimePeriod(null);
                  setSelectedFindingId(null);
                  setEvidence(null);
                  setStartDate(e.target.value);
                  setFindingsOffset(0);
                }}
                className="bg-transparent font-mono font-medium text-[#102B32] outline-none"
              />
            </div>

            <div className="flex items-center gap-1.5 rounded-lg border border-[#D4E4E2] bg-[#F5FAF9] px-3 py-1.5 text-xs">
              <span className="font-mono text-[11px] font-semibold text-[#48686F] uppercase">
                To:
              </span>
              <input
                type="date"
                value={endDate}
                onChange={(e) => {
                  setOverviewLoading(true);
                  setFindingsLoading(true);
                  setSelectedTimePeriod(null);
                  setSelectedFindingId(null);
                  setEvidence(null);
                  setEndDate(e.target.value);
                  setFindingsOffset(0);
                }}
                className="bg-transparent font-mono font-medium text-[#102B32] outline-none"
              />
            </div>

            <div className="flex items-center gap-1.5 rounded-lg border border-[#D4E4E2] bg-[#F5FAF9] px-3 py-1.5 text-xs">
              <span className="font-mono text-[11px] font-semibold text-[#48686F] uppercase">
                Parameter:
              </span>
              <select
                value={parameter}
                onChange={(e) => {
                  setOverviewLoading(true);
                  setFindingsLoading(true);
                  setSelectedTimePeriod(null);
                  setSelectedFindingId(null);
                  setEvidence(null);
                  setParameter(e.target.value);
                  setFindingsOffset(0);
                }}
                className="bg-transparent font-medium text-[#102B32] outline-none"
              >
                {PARAMETERS.map((p) => (
                  <option key={p} value={p} className="bg-white text-[#102B32]">
                    {p}
                  </option>
                ))}
              </select>
            </div>

            <button
              type="button"
              onClick={() => {
                setOverviewLoading(true);
                setFindingsLoading(true);
                setRefreshTick((t) => t + 1);
              }}
              disabled={overviewLoading}
              className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg bg-[#0E6F7A] px-4 py-2 text-xs font-semibold text-white shadow-xs transition hover:bg-[#0A5861] disabled:opacity-50"
            >
              Refresh Review
            </button>

            <button
              type="button"
              onClick={() => void handleDownloadReport()}
              disabled={reportDownloading}
              className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-[#0E6F7A]/40 bg-[#E0F9FF] px-4 py-2 text-xs font-semibold text-[#0E6F7A] shadow-xs transition hover:bg-[#CBEFF7] disabled:opacity-50"
            >
              {reportDownloading ? "Generating PDF..." : "Download Operator Report"}
            </button>
          </div>
        </div>
      </FilterControlSurface>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs font-medium text-rose-700">
          {error}
        </div>
      )}

      {/* 2. Priority Overview KPIs */}
      <section className="space-y-3.5">
        <SectionHeader
          title="Operator Review Summary"
          subtitle="Priority triage counts and canonical PostgreSQL record coverage"
        />
        <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-5">
          <KpiCard
            title="Total Findings"
            value={(counts?.total_findings ?? 0).toLocaleString()}
            subtitle={`${counts?.threshold_violations ?? 0} threshold + ${counts?.sensor_lab_unmatched_observations ?? 0} alignment`}
            statusBadge="Database Verified"
            loading={overviewLoading}
            accent="teal"
          />
          <KpiCard
            title="High-Priority"
            value={(counts?.high_priority_findings ?? 0).toLocaleString()}
            subtitle="Severe breaches, invalid bounds, unit mismatches"
            statusBadge="Priority Triage"
            loading={overviewLoading}
            accent="amber"
          />
          <KpiCard
            title="Affected Periods"
            value={(counts?.affected_time_periods ?? 0).toLocaleString()}
            subtitle={`${counts?.repeated_violation_periods ?? 0} repeated-violation windows`}
            statusBadge="6h Temporal Windows"
            loading={overviewLoading}
            accent="sky"
          />
          <KpiCard
            title="Sensor–Lab Non-Matched"
            value={(counts?.sensor_lab_unmatched_observations ?? 0).toLocaleString()}
            subtitle="Unmatched, unit mismatch, or out-of-window"
            statusBadge="Pairing Investigation"
            loading={overviewLoading}
            accent="teal"
          />
          <KpiCard
            title="Review-Required Records"
            value={(counts?.review_required_records ?? 0).toLocaleString()}
            subtitle="Distinct canonical records flagged"
            statusBadge="Audit Traceable"
            loading={overviewLoading}
            accent="emerald"
          />
        </div>
      </section>

      {/* Summary Measures Strip */}
      <section className="grid gap-4 grid-cols-1 md:grid-cols-3">
        <div className="rounded-xl border border-[#D4E4E2] bg-white p-4 shadow-[0_1px_3px_rgba(16,43,50,0.05)]">
          <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#48686F]">
            Measure 1 · Data Completeness
          </span>
          <div className="mt-1.5 font-sans text-2xl font-semibold text-emerald-700 tabular-nums">
            {measures?.data_completeness_pct != null ? `${measures.data_completeness_pct}%` : "—"}
          </div>
          <p className="mt-1 text-[11px] leading-relaxed text-[#6B888E]">
            Primary-value completeness (cell-level: {measures?.cell_completeness_pct ?? "—"}%). Missing values stay NULL.
          </p>
        </div>

        <div className="rounded-xl border border-[#D4E4E2] bg-white p-4 shadow-[0_1px_3px_rgba(16,43,50,0.05)]">
          <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#48686F]">
            Measure 2 · Sensor–Lab Alignment
          </span>
          <div className="mt-1.5 font-sans text-2xl font-semibold text-[#102B32] tabular-nums">
            {measures ? `${measures.sensor_lab_alignment_pct}%` : "—"}
          </div>
          <p className="mt-1 text-[11px] leading-relaxed text-[#6B888E]">
            {measures?.sensor_lab_matched_count ?? 0} of {measures?.sensor_lab_total_count ?? 0} lab samples matched within ±60m same-unit window.
          </p>
        </div>

        <div className="rounded-xl border border-[#D4E4E2] bg-white p-4 shadow-[0_1px_3px_rgba(16,43,50,0.05)]">
          <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#48686F]">
            Measure 3 · Threshold Exception Rate
          </span>
          <div className="mt-1.5 font-sans text-2xl font-semibold text-amber-700 tabular-nums">
            {measures ? `${measures.threshold_exception_rate_pct}%` : "—"}{" "}
            <span className="font-mono text-xs font-normal text-[#48686F]">
              ({measures?.threshold_exception_count ?? 0} / {measures?.valid_sensor_readings_in_scope ?? 0})
            </span>
          </div>
          <p className="mt-1 text-[11px] leading-relaxed text-[#6B888E]">
            Share of valid readings breaching non-statutory demonstration operational limits.
          </p>
        </div>
      </section>

      {/* Evidence-Based Interpretation */}
      {summaryData && (
        <section className="rounded-xl border border-[#D4E4E2] border-l-4 border-l-[#0E6F7A] bg-white p-5 shadow-[0_1px_3px_rgba(16,43,50,0.05)]">
          <h3 className="font-mono text-[11px] font-semibold uppercase tracking-wider text-[#0E6F7A]">
            Interpretation of Findings (Evidence-Based)
          </h3>
          <p className="mt-2 text-xs leading-relaxed text-[#102B32]">
            {summaryData.interpretation}
          </p>
          <div className="mt-4 grid gap-4 md:grid-cols-3 text-xs">
            <div className="rounded-lg border border-[#D4E4E2] bg-[#F5FAF9] p-3.5">
              <div className="font-mono text-[11px] font-semibold uppercase tracking-wider text-[#0E6F7A]">
                Observed Facts
              </div>
              <ul className="mt-2 list-disc pl-4 space-y-1.5 text-[11px] text-[#102B32]">
                {summaryData.observations.length === 0 ? (
                  <li>No observations in current filter scope.</li>
                ) : (
                  summaryData.observations.map((o, i) => <li key={i}>{o}</li>)
                )}
              </ul>
            </div>
            <div className="rounded-lg border border-[#D4E4E2] bg-[#F5FAF9] p-3.5">
              <div className="font-mono text-[11px] font-semibold uppercase tracking-wider text-amber-700">
                Possible Explanations
              </div>
              <ul className="mt-2 list-disc pl-4 space-y-1.5 text-[11px] text-[#102B32]">
                {summaryData.possible_explanations.map((o, i) => (
                  <li key={i}>{o}</li>
                ))}
              </ul>
            </div>
            <div className="rounded-lg border border-[#D4E4E2] bg-[#F5FAF9] p-3.5">
              <div className="font-mono text-[11px] font-semibold uppercase tracking-wider text-[#48686F]">
                Data Scope &amp; Limitations
              </div>
              <ul className="mt-2 list-disc pl-4 space-y-1.5 text-[11px] text-[#48686F]">
                {summaryData.data_limitations.map((o, i) => (
                  <li key={i}>{o}</li>
                ))}
              </ul>
            </div>
          </div>
        </section>
      )}

      {/* 3. Time-Period Investigation Workspace */}
      <section className="rounded-xl border border-[#D4E4E2] bg-white p-5 shadow-[0_1px_3px_rgba(16,43,50,0.05)]">
        <div className="mb-4 flex flex-col gap-2 border-b border-[#E5F0EE] pb-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#102B32]">
              Time Periods Requiring Operator Review
            </h3>
            <p className="mt-0.5 text-[11px] text-[#48686F]">
              Contiguous 6-hour windows grouping repeated threshold breaches vs. isolated observations (click a window to filter findings; click again to clear)
            </p>
          </div>
          <div className="flex items-center gap-2 text-xs text-[#48686F]">
            <span className="font-mono text-[11px]">
              {periods.length === 0
                ? "0 windows"
                : `${periodOffset + 1}–${Math.min(periodOffset + PERIOD_PAGE_SIZE, periods.length)} of ${periods.length} window(s)`}
            </span>
            {periods.length > PERIOD_PAGE_SIZE && (
              <>
                <button
                  type="button"
                  disabled={periodOffset === 0}
                  onClick={() => setPeriodOffset(Math.max(0, periodOffset - PERIOD_PAGE_SIZE))}
                  className="cursor-pointer rounded-md border border-[#D4E4E2] bg-[#F5FAF9] px-2.5 py-1 text-[11px] font-semibold text-[#102B32] hover:border-[#14B8A6] disabled:opacity-40"
                >
                  Prev
                </button>
                <button
                  type="button"
                  disabled={periodOffset + PERIOD_PAGE_SIZE >= periods.length}
                  onClick={() => setPeriodOffset(periodOffset + PERIOD_PAGE_SIZE)}
                  className="cursor-pointer rounded-md border border-[#D4E4E2] bg-[#F5FAF9] px-2.5 py-1 text-[11px] font-semibold text-[#102B32] hover:border-[#14B8A6] disabled:opacity-40"
                >
                  Next
                </button>
              </>
            )}
          </div>
        </div>

        {periods.length === 0 ? (
          <div className="rounded-lg border border-dashed border-[#D4E4E2] bg-[#F5FAF9] p-6 text-center text-xs text-[#48686F]">
            No time periods match the selected date and parameter filters.
          </div>
        ) : (
          <div className="grid gap-3 grid-cols-1 md:grid-cols-2 lg:grid-cols-3 max-h-72 overflow-y-auto pr-1">
            {periods.slice(periodOffset, periodOffset + PERIOD_PAGE_SIZE).map((tp) => {
              const isSelected = selectedTimePeriod?.period_id === tp.period_id;
              return (
                <button
                  key={tp.period_id}
                  type="button"
                  onClick={() => handleTogglePeriod(tp)}
                  aria-pressed={isSelected}
                  className={`cursor-pointer text-left rounded-lg border p-3.5 transition ${
                    isSelected
                      ? "border-[#14B8A6] bg-[#E0F9FF]/65 ring-1 ring-[#14B8A6]/45"
                      : "border-[#D4E4E2] bg-[#F5FAF9]/70 hover:border-[#14B8A6]/70 hover:bg-[#E0F9FF]/35"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[11px] font-semibold text-[#102B32]">
                      {tp.parameter}
                    </span>
                    <span
                      className={`inline-flex items-center gap-1.5 font-mono text-[10px] font-semibold uppercase tracking-wider ${
                        tp.pattern_type === "REPEATED_VIOLATION"
                          ? "text-rose-700"
                          : "text-amber-700"
                      }`}
                    >
                      <span
                        className={`h-1.5 w-1.5 rounded-full ${
                          tp.pattern_type === "REPEATED_VIOLATION"
                            ? "bg-rose-600"
                            : "bg-[#F59E0B]"
                        }`}
                      />
                      {tp.pattern_type === "REPEATED_VIOLATION" ? "REPEATED" : "ISOLATED"}
                    </span>
                  </div>
                  <div className="mt-1 font-mono text-[10px] text-[#48686F]">
                    {tp.start_time ? new Date(tp.start_time).toLocaleString() : "—"} →{" "}
                    {tp.end_time ? new Date(tp.end_time).toLocaleString() : "—"}
                  </div>
                  <p className="mt-1.5 text-[11px] text-[#48686F]">{tp.summary}</p>
                </button>
              );
            })}
          </div>
        )}
      </section>

      {/* 4. Findings Explorer + 5. Evidence Detail Panel */}
      <section className="grid gap-5 lg:grid-cols-3 items-start">
        <div className="lg:col-span-2 rounded-xl border border-[#D4E4E2] bg-white p-5 shadow-[0_1px_3px_rgba(16,43,50,0.05)] space-y-4">
          <div className="flex flex-col gap-3 border-b border-[#E5F0EE] pb-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex flex-wrap items-center gap-2.5">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-[#102B32]">
                Findings Explorer ({findingsTotal.toLocaleString()})
              </h3>
              {selectedTimePeriod && (
                <span className="inline-flex items-center gap-2 font-mono text-[11px] text-[#0E6F7A]">
                  <span>
                    · Period: {selectedTimePeriod.period_id} ({selectedTimePeriod.parameter})
                  </span>
                  <button
                    type="button"
                    onClick={() => {
                      setFindingsLoading(true);
                      setFindingsOffset(0);
                      setSelectedFindingId(null);
                      setEvidence(null);
                      setSelectedTimePeriod(null);
                    }}
                    className="cursor-pointer text-[#48686F] underline underline-offset-2 transition hover:text-[#102B32]"
                  >
                    Clear
                  </button>
                </span>
              )}
            </div>
            <div className="flex items-center gap-2 text-xs text-[#48686F]">
              <span className="font-mono text-[11px]">
                {findingsTotal === 0
                  ? "0 findings"
                  : `${findingsOffset + 1}–${Math.min(findingsOffset + PAGE_SIZE, findingsTotal)} of ${findingsTotal.toLocaleString()}`}
              </span>
              <button
                type="button"
                disabled={findingsOffset === 0 || findingsLoading}
                onClick={() => {
                  setFindingsLoading(true);
                  setFindingsOffset(Math.max(0, findingsOffset - PAGE_SIZE));
                }}
                className="cursor-pointer rounded-md border border-[#D4E4E2] bg-[#F5FAF9] px-2.5 py-1 text-[11px] font-semibold text-[#102B32] hover:border-[#14B8A6] disabled:opacity-40"
              >
                Prev
              </button>
              <button
                type="button"
                disabled={findingsOffset + PAGE_SIZE >= findingsTotal || findingsLoading}
                onClick={() => {
                  setFindingsLoading(true);
                  setFindingsOffset(findingsOffset + PAGE_SIZE);
                }}
                className="cursor-pointer rounded-md border border-[#D4E4E2] bg-[#F5FAF9] px-2.5 py-1 text-[11px] font-semibold text-[#102B32] hover:border-[#14B8A6] disabled:opacity-40"
              >
                Next
              </button>
            </div>
          </div>

          {/* Search, Filter, Sort Controls */}
          <div className="flex flex-wrap items-center gap-2">
            <input
              type="text"
              placeholder="Search ID, record, parameter..."
              value={search}
              onChange={(e) => {
                setFindingsLoading(true);
                setSearch(e.target.value);
                setFindingsOffset(0);
              }}
              className="w-full sm:w-52 rounded-lg border border-[#D4E4E2] bg-[#F5FAF9] px-3 py-1.5 text-xs text-[#102B32] placeholder-[#6B888E] outline-none focus:border-[#14B8A6]"
            />
            <select
              value={severity}
              onChange={(e) => {
                setFindingsLoading(true);
                setSeverity(e.target.value);
                setFindingsOffset(0);
              }}
              className="rounded-lg border border-[#D4E4E2] bg-[#F5FAF9] px-2.5 py-1.5 text-xs text-[#102B32] outline-none focus:border-[#14B8A6]"
            >
              <option value="ALL">All Severities</option>
              <option value="HIGH">HIGH</option>
              <option value="MEDIUM">MEDIUM</option>
              <option value="LOW">LOW</option>
            </select>
            <select
              value={category}
              onChange={(e) => {
                setFindingsLoading(true);
                setCategory(e.target.value);
                setFindingsOffset(0);
              }}
              className="rounded-lg border border-[#D4E4E2] bg-[#F5FAF9] px-2.5 py-1.5 text-xs text-[#102B32] outline-none focus:border-[#14B8A6]"
            >
              {CATEGORIES.map((c) => (
                <option key={c} value={c}>
                  {c === "ALL" ? "All Categories" : c}
                </option>
              ))}
            </select>
            <select
              value={`${sortBy}:${sortDir}`}
              onChange={(e) => {
                const [sb, sd] = e.target.value.split(":");
                setFindingsLoading(true);
                setSortBy(sb);
                setSortDir(sd as "desc" | "asc");
                setFindingsOffset(0);
              }}
              className="rounded-lg border border-[#D4E4E2] bg-[#F5FAF9] px-2.5 py-1.5 text-xs text-[#102B32] outline-none focus:border-[#14B8A6]"
            >
              <option value="timestamp:desc">Newest First</option>
              <option value="timestamp:asc">Oldest First</option>
              <option value="severity:desc">Highest Severity</option>
              <option value="parameter:asc">Parameter (A–Z)</option>
            </select>
          </div>

          <div className="overflow-x-auto rounded-lg border border-[#D4E4E2]">
            <table className="w-full border-collapse text-left text-xs whitespace-nowrap">
              <thead>
                <tr className="border-b border-[#D4E4E2] bg-[#F5FAF9] font-mono text-[10px] font-semibold uppercase tracking-wider text-[#48686F]">
                  <th className="px-3 py-2.5">Finding</th>
                  <th className="px-3 py-2.5">Severity</th>
                  <th className="px-3 py-2.5">Category</th>
                  <th className="px-3 py-2.5">Parameter</th>
                  <th className="px-3 py-2.5">Observed</th>
                  <th className="px-3 py-2.5">Timestamp (UTC)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E5F0EE]">
                {findingsLoading ? (
                  <tr>
                    <td colSpan={6} className="px-4 py-8 text-center font-mono text-[#48686F]">
                      Loading findings...
                    </td>
                  </tr>
                ) : findings.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="px-4 py-8 text-center text-[#48686F]">
                      No findings match the active filters.
                    </td>
                  </tr>
                ) : (
                  findings.map((f) => {
                    const isSelected = selectedFindingId === f.finding_id;
                    return (
                      <tr
                        key={f.finding_id}
                        onClick={() => void handleSelectFinding(f.finding_id)}
                        className={`cursor-pointer transition ${
                          isSelected
                            ? "bg-[#E0F9FF]/70"
                            : "hover:bg-[#F5FAF9]"
                        }`}
                      >
                        <td className="px-3 py-2.5 font-mono font-semibold text-[#0E6F7A]">
                          {f.finding_id}
                        </td>
                        <td className="px-3 py-2.5">
                          <span
                            className={`inline-flex items-center gap-1.5 font-mono text-[11px] font-semibold ${
                              f.severity === "HIGH"
                                ? "text-rose-700"
                                : f.severity === "MEDIUM"
                                ? "text-amber-700"
                                : "text-emerald-700"
                            }`}
                          >
                            <span
                              className={`h-1.5 w-1.5 rounded-full ${
                                f.severity === "HIGH"
                                  ? "bg-rose-600"
                                  : f.severity === "MEDIUM"
                                  ? "bg-[#F59E0B]"
                                  : "bg-emerald-600"
                              }`}
                            />
                            {f.severity}
                          </span>
                        </td>
                        <td className="px-3 py-2.5 font-mono text-[11px] text-[#48686F]">
                          {f.category}
                        </td>
                        <td className="px-3 py-2.5 font-medium text-[#102B32]">{f.parameter}</td>
                        <td className="px-3 py-2.5 font-mono text-[#102B32]">
                          {f.observed_values[0] !== null && f.observed_values[0] !== undefined
                            ? `${f.observed_values[0]} ${f.unit ?? ""}`.trim()
                            : "NULL"}
                        </td>
                        <td className="px-3 py-2.5 font-mono text-[11px] text-[#6B888E]">
                          {f.first_observed_at
                            ? f.first_observed_at.replace("T", " ").replace("+00:00", "")
                            : "—"}
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </div>

        {/* 5. Evidence Detail & 6. Sensor-Lab Alignment Panel */}
        <div className="rounded-xl border border-[#D4E4E2] bg-white p-5 shadow-[0_1px_3px_rgba(16,43,50,0.05)]">
          <div className="border-b border-[#E5F0EE] pb-3">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#102B32]">
              Evidence &amp; Traceability Detail
            </h3>
            <p className="mt-0.5 text-[11px] text-[#48686F]">
              Canonical PostgreSQL source &amp; alignment lookup
            </p>
          </div>

          {!selectedFindingId ? (
            <div className="mt-4 rounded-lg border border-dashed border-[#D4E4E2] bg-[#F5FAF9] p-6 text-center text-xs text-[#48686F]">
              Select any finding in the explorer to inspect its raw vs. normalized PostgreSQL record, alignment evidence, and recommended investigation.
            </div>
          ) : evidenceLoading ? (
            <div className="mt-6 py-8 text-center font-mono text-xs text-[#48686F]">
              Loading PostgreSQL evidence...
            </div>
          ) : evidence ? (
            <div className="mt-4 space-y-3 text-xs">
              <div className="rounded-lg border border-[#D4E4E2] bg-[#F5FAF9] p-3.5 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-mono text-[11px] font-semibold text-[#0E6F7A]">
                    {evidence.finding.finding_id}
                  </span>
                  <div className="flex items-center gap-2.5">
                    <span
                      className={`inline-flex items-center gap-1.5 font-mono text-[10px] font-semibold ${
                        evidence.finding.severity === "HIGH"
                          ? "text-rose-700"
                          : evidence.finding.severity === "MEDIUM"
                          ? "text-amber-700"
                          : "text-emerald-700"
                      }`}
                    >
                      <span
                        className={`h-1.5 w-1.5 rounded-full ${
                          evidence.finding.severity === "HIGH"
                            ? "bg-rose-600"
                            : evidence.finding.severity === "MEDIUM"
                            ? "bg-[#F59E0B]"
                            : "bg-emerald-600"
                        }`}
                      />
                      {evidence.finding.severity}
                    </span>
                    <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#48686F]">
                      {evidence.finding.category}
                    </span>
                  </div>
                </div>
                <div className="font-semibold text-[#102B32]">
                  {evidence.finding.title}
                </div>
                <p className="text-[11px] leading-relaxed text-[#48686F]">
                  {evidence.explanation}
                </p>
                {evidence.exception_record?.reason ? (
                  <div className="rounded border border-[#D4E4E2] bg-white px-2.5 py-1.5 text-[11px] text-[#102B32]">
                    <span className="font-semibold text-[#48686F]">Validation Reason: </span>
                    {String(evidence.exception_record.reason)}
                  </div>
                ) : null}
              </div>

              {evidence.finding.configured_threshold && (
                <div className="rounded-lg border border-amber-200 bg-amber-50 p-3">
                  <div className="font-mono text-[10px] font-semibold uppercase tracking-wider text-amber-800">
                    Configured Limit ({evidence.finding.threshold_type})
                  </div>
                  <div className="mt-1 font-mono text-[11px] text-[#102B32]">
                    {evidence.finding.configured_threshold}
                  </div>
                </div>
              )}

              {evidence.source_record && (
                <div className="rounded-lg border border-[#D4E4E2] bg-[#F5FAF9] p-3.5 space-y-2.5">
                  <div className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#0E6F7A]">
                    PostgreSQL Source Record Traceability
                  </div>
                  <div className="grid grid-cols-2 gap-2.5 text-[11px]">
                    <div>
                      <span className="text-[#48686F]">Source Dataset:</span>
                      <div className="font-mono font-semibold text-[#102B32]">
                        {evidence.finding.source_dataset}
                      </div>
                    </div>
                    <div>
                      <span className="text-[#48686F]">Original Record ID:</span>
                      <div className="font-mono font-semibold text-[#102B32]">
                        {evidence.finding.supporting_record_ids[0] ?? "—"}
                      </div>
                    </div>
                    {evidence.source_record.sensor_id ? (
                      <div>
                        <span className="text-[#48686F]">Sensor ID:</span>
                        <div className="font-mono font-semibold text-[#102B32]">
                          {String(evidence.source_record.sensor_id)}
                        </div>
                      </div>
                    ) : null}
                    <div>
                      <span className="text-[#48686F]">Quality Flag:</span>
                      <div className="font-mono font-semibold text-amber-700">
                        {String(evidence.source_record.quality_flag ?? "—")}
                      </div>
                    </div>
                    <div>
                      <span className="text-[#48686F]">Raw Value / Unit:</span>
                      <div className="font-mono font-semibold text-[#102B32]">
                        {String(evidence.source_record.raw_value ?? evidence.source_record.raw_quantity ?? "NULL")}{" "}
                        {String(evidence.source_record.raw_unit ?? "")}
                      </div>
                    </div>
                    <div>
                      <span className="text-[#48686F]">Normalized Value / Unit:</span>
                      <div className="font-mono font-semibold text-emerald-700">
                        {String(evidence.source_record.normalized_value ?? evidence.source_record.normalized_quantity ?? "NULL")}{" "}
                        {String(evidence.source_record.normalized_unit ?? "")}
                      </div>
                    </div>
                    <div>
                      <span className="text-[#48686F]">Raw Timestamp:</span>
                      <div className="font-mono text-[#48686F] break-all">
                        {String(evidence.source_record.raw_timestamp ?? "—")}
                      </div>
                    </div>
                    <div>
                      <span className="text-[#48686F]">Normalized UTC:</span>
                      <div className="font-mono text-[#48686F] break-all">
                        {String(evidence.source_record.timestamp_utc ?? "NULL")}
                      </div>
                    </div>
                  </div>
                  <div className="pt-2 border-t border-[#D4E4E2] font-mono text-[10px] text-[#6B888E] break-all">
                    Ingestion Job ID: {String(evidence.source_record.ingestion_job_id ?? "—")}
                  </div>
                </div>
              )}

              {evidence.alignment_context && (
                <div
                  className={`rounded-lg border p-3.5 space-y-2 ${
                    evidence.alignment_context.link_type === "CONFIRMED_MATCH"
                      ? "border-emerald-200 bg-emerald-50"
                      : evidence.alignment_context.link_type === "NEARBY_UNMATCHED_CANDIDATE"
                      ? "border-amber-200 bg-amber-50"
                      : "border-[#D4E4E2] bg-[#F5FAF9]"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#102B32]">
                      Sensor–Lab Alignment Evidence
                    </span>
                    <span
                      className={`inline-flex items-center gap-1.5 font-mono text-[10px] font-semibold ${
                        evidence.alignment_context.link_type === "CONFIRMED_MATCH"
                          ? "text-emerald-700"
                          : evidence.alignment_context.link_type === "NEARBY_UNMATCHED_CANDIDATE"
                          ? "text-amber-700"
                          : "text-[#48686F]"
                      }`}
                    >
                      <span
                        className={`h-1.5 w-1.5 rounded-full ${
                          evidence.alignment_context.link_type === "CONFIRMED_MATCH"
                            ? "bg-emerald-600"
                            : evidence.alignment_context.link_type === "NEARBY_UNMATCHED_CANDIDATE"
                            ? "bg-[#F59E0B]"
                            : "bg-[#6B888E]"
                        }`}
                      />
                      {evidence.alignment_context.link_type === "CONFIRMED_MATCH"
                        ? "Confirmed Match"
                        : evidence.alignment_context.link_type === "NEARBY_UNMATCHED_CANDIDATE"
                        ? "Nearby Candidate (Unmatched)"
                        : evidence.alignment_context.match_status ?? "No Related Observation"}
                    </span>
                  </div>
                  <p className="text-[11px] leading-relaxed text-[#48686F]">
                    {evidence.alignment_context.note}
                  </p>
                  {evidence.alignment_context.link_type !== "NO_RELATED_OBSERVATION" && (
                    <div className="grid grid-cols-2 gap-2 pt-1 text-[11px]">
                      <div>
                        <span className="text-[#48686F]">Lab Value:</span>
                        <div className="font-mono font-semibold text-[#102B32]">
                          {evidence.alignment_context.lab_value !== null &&
                          evidence.alignment_context.lab_value !== undefined
                            ? `${evidence.alignment_context.lab_value} ${evidence.alignment_context.lab_unit ?? ""}`
                            : "—"}
                        </div>
                      </div>
                      <div>
                        <span className="text-[#48686F]">Sensor Value:</span>
                        <div className="font-mono font-semibold text-[#102B32]">
                          {evidence.alignment_context.sensor_value !== null &&
                          evidence.alignment_context.sensor_value !== undefined
                            ? `${evidence.alignment_context.sensor_value} ${evidence.alignment_context.sensor_unit ?? ""}`
                            : "—"}
                        </div>
                      </div>
                      <div>
                        <span className="text-[#48686F]">Time Diff:</span>
                        <div className="font-mono text-[#48686F]">
                          {evidence.alignment_context.time_diff_seconds !== null &&
                          evidence.alignment_context.time_diff_seconds !== undefined
                            ? `${evidence.alignment_context.time_diff_seconds}s`
                            : "—"}
                        </div>
                      </div>
                      <div>
                        <span className="text-[#48686F]">Lab / Sample:</span>
                        <div className="font-mono text-[#48686F]">
                          {evidence.alignment_context.lab_id ?? "—"}
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              )}

              <div className="rounded-lg border border-[#14B8A6]/40 bg-[#E0F9FF]/55 p-3.5">
                <div className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#0E6F7A]">
                  Recommended Operator Investigation
                </div>
                <p className="mt-1 text-[11px] leading-relaxed text-[#102B32]">
                  {evidence.finding.recommended_investigation}
                </p>
              </div>
            </div>
          ) : null}
        </div>
      </section>
    </div>
  );
}
