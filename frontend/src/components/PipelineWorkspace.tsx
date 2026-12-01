"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { KpiCard } from "./analytics/KpiCard";
import { HistoryAuditTab } from "./pipeline/HistoryAuditTab";
import { PipelineWorkflowStepper } from "./pipeline/PipelineWorkflowStepper";
import { RecordExplorerTab } from "./pipeline/RecordExplorerTab";
import { TransformationPreview } from "./pipeline/TransformationPreview";
import type {
  AlignmentItem,
  DatasetStat,
  ExceptionItem,
  QualitySummaryResponse,
} from "./pipeline/types";
import { IndustrialHeroBanner, SectionHeader } from "./ui/LayoutPrimitives";

const PAGE_SIZE = 15;

export function PipelineWorkspace() {
  const [datasets, setDatasets] = useState<Record<string, DatasetStat>>({});
  const [summary, setSummary] = useState<QualitySummaryResponse | null>(null);
  const [running, setRunning] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);

  const [activeTab, setActiveTab] = useState<
    "records" | "exceptions" | "alignment" | "history"
  >("records");
  const tabsSectionRef = useRef<HTMLElement | null>(null);

  const handleNavigateToTab = useCallback(
    (tab: "records" | "exceptions" | "alignment" | "history") => {
      setActiveTab(tab);
      requestAnimationFrame(() => {
        tabsSectionRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
      });
    },
    []
  );

  // Exceptions pagination & filters
  const [exceptions, setExceptions] = useState<ExceptionItem[]>([]);
  const [excTotal, setExcTotal] = useState(0);
  const [excOffset, setExcOffset] = useState(0);
  const [excCategory, setExcCategory] = useState("ALL");
  const [excDataset, setExcDataset] = useState("ALL");
  const [excLoading, setExcLoading] = useState(false);

  // Alignment pagination & filter
  const [alignments, setAlignments] = useState<AlignmentItem[]>([]);
  const [alignTotal, setAlignTotal] = useState(0);
  const [alignOffset, setAlignOffset] = useState(0);
  const [alignStatus, setAlignStatus] = useState("ALL");
  const [alignLoading, setAlignLoading] = useState(false);

  const loadSummary = useCallback(async () => {
    const [dsRes, qRes] = await Promise.all([
      fetch("/api/pipeline/datasets", { cache: "no-store" }),
      fetch("/api/pipeline/quality-summary", { cache: "no-store" }),
    ]);
    const dsJson = await dsRes.json();
    const qJson: QualitySummaryResponse = await qRes.json();
    return {
      datasets: (dsJson.datasets ?? {}) as Record<string, DatasetStat>,
      summary: qJson,
    };
  }, []);

  useEffect(() => {
    let active = true;
    loadSummary()
      .then((data) => {
        if (!active) return;
        setDatasets(data.datasets);
        setSummary(data.summary);
        setError(null);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Failed to load pipeline state");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [loadSummary]);

  useEffect(() => {
    let active = true;
    const params = new URLSearchParams({
      limit: String(PAGE_SIZE),
      offset: String(excOffset),
    });
    if (excCategory !== "ALL") params.set("category", excCategory);
    if (excDataset !== "ALL") params.set("source_dataset", excDataset);
    fetch(`/api/pipeline/exceptions?${params.toString()}`, { cache: "no-store" })
      .then(async (res) => {
        if (!res.ok) throw new Error(`Exceptions API returned HTTP ${res.status}`);
        return res.json();
      })
      .then((json) => {
        if (!active) return;
        setExceptions((json.items ?? []) as ExceptionItem[]);
        setExcTotal((json.total ?? 0) as number);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Failed to load exceptions");
      })
      .finally(() => {
        if (active) setExcLoading(false);
      });
    return () => {
      active = false;
    };
  }, [excOffset, excCategory, excDataset, refreshKey]);

  useEffect(() => {
    let active = true;
    const params = new URLSearchParams({
      limit: String(PAGE_SIZE),
      offset: String(alignOffset),
    });
    if (alignStatus !== "ALL") params.set("match_status", alignStatus);
    fetch(`/api/pipeline/alignment?${params.toString()}`, { cache: "no-store" })
      .then(async (res) => {
        if (!res.ok) throw new Error(`Alignment API returned HTTP ${res.status}`);
        return res.json();
      })
      .then((json) => {
        if (!active) return;
        setAlignments((json.items ?? []) as AlignmentItem[]);
        setAlignTotal((json.total ?? 0) as number);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Failed to load alignment records");
      })
      .finally(() => {
        if (active) setAlignLoading(false);
      });
    return () => {
      active = false;
    };
  }, [alignOffset, alignStatus, refreshKey]);

  const handleRunPipeline = async () => {
    setRunning(true);
    setError(null);
    try {
      const res = await fetch("/api/pipeline/run", { method: "POST" });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.detail ?? `Pipeline run failed (HTTP ${res.status})`);
      }
      const data = await loadSummary();
      setDatasets(data.datasets);
      setSummary(data.summary);
      setRefreshKey((k) => k + 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Pipeline execution failed");
    } finally {
      setRunning(false);
    }
  };

  const dq = summary?.data_quality_metrics;
  const proc = summary?.process_performance_metrics;

  return (
    <div className="space-y-7">
      {/* 1. Environmental Intelligence Pipeline Hero */}
      <IndustrialHeroBanner
        eyebrow="WTP-01 · DATA ENGINEERING & QUALITY INTEGRATION"
        title="Data Pipeline"
        imageSrc="/images/wtp-hero.jpg"
        imageAlt="Water treatment pipelines and processing infrastructure"
        description="Ingest raw CSV telemetry, standardize UTC timestamps, normalize units (keeping NTU/FNU and kg/L isolated), align sensor–lab pairs within ±60 minutes, and persist idempotently to PostgreSQL."
        actions={
          <button
            type="button"
            onClick={() => void handleRunPipeline()}
            disabled={running}
            className="inline-flex cursor-pointer items-center gap-2 rounded-lg bg-white px-4 py-2.5 text-xs font-semibold text-[#0E6F7A] shadow-xs transition hover:bg-[#E0F9FF] disabled:opacity-50"
          >
            <svg
              className={`h-4 w-4 ${running ? "animate-spin" : ""}`}
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"
              />
            </svg>
            {running ? "Processing Pipeline..." : "Execute Pipeline Run"}
          </button>
        }
      />

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs font-medium text-rose-700">
          {error}
        </div>
      )}

      {/* 3. Connected Six-Stage Workflow Visualization & Interactive Inspector */}
      <PipelineWorkflowStepper
        summary={summary}
        datasets={datasets}
        running={running}
        onSelectTab={handleNavigateToTab}
      />

      {/* 4. Raw-to-Cleaned Transformation Preview */}
      <TransformationPreview refreshKey={refreshKey} hasRun={Boolean(dq)} />

      {loading ? (
        <div className="flex items-center justify-center rounded-xl border border-[#D4E4E2] bg-white py-12">
          <div className="flex flex-col items-center gap-2">
            <div className="h-6 w-6 animate-spin rounded-full border-2 border-[#0E6F7A] border-t-transparent" />
            <span className="font-mono text-xs text-[#48686F]">Loading pipeline inventory...</span>
          </div>
        </div>
      ) : !dq ? (
        <div className="rounded-xl border border-dashed border-[#D4E4E2] bg-white p-8 text-center text-xs text-[#48686F]">
          No pipeline job has executed yet. Click <strong className="text-[#102B32]">Execute Pipeline Run</strong> above to ingest and clean the 5 raw datasets.
        </div>
      ) : (
        <>
          {/* 2. Pipeline Execution Overview KPIs */}
          <section className="space-y-3.5">
            <SectionHeader
              title="Pipeline Execution Overview"
              subtitle="Database-derived ingestion, completeness, unit conversion, and exception counts"
            />
            <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4">
              <KpiCard
                title="Ingested / Canonical"
                value={`${dq.total_records_ingested.toLocaleString()} / ${dq.total_canonical_records.toLocaleString()}`}
                subtitle={`${dq.duplicate_record_count} exact duplicates consolidated`}
                statusBadge="Idempotent Upsert"
                accent="teal"
              />
              <KpiCard
                title="Data Completeness"
                value={`${dq.data_completeness_percentage}%`}
                subtitle={`Cell-level: ${dq.cell_completeness_percentage ?? dq.data_completeness_percentage}% (NULLs preserved)`}
                statusBadge="Primary Completeness"
                accent="emerald"
              />
              <KpiCard
                title="Invalid / Duplicates"
                value={`${dq.invalid_and_rejected_count} / ${dq.duplicate_record_count}`}
                subtitle={
                  dq.unit_conversions_count != null
                    ? `${dq.unit_conversions_count.toLocaleString()} unit conversions applied`
                    : "Flagged & preserved for audit"
                }
                statusBadge="Unit & Bounds Audit"
                accent="amber"
              />
              <KpiCard
                title="Threshold Violations"
                value={String(proc?.threshold_exception_count ?? 0)}
                subtitle="Non-statutory demonstration limits"
                statusBadge="Process Exceptions"
                accent="rose"
              />
            </div>
          </section>

          {/* Processing Synthesis Callout */}
          <div className="rounded-xl border border-[#D4E4E2] border-l-4 border-l-[#0E6F7A] bg-white p-4 shadow-[0_1px_3px_rgba(16,43,50,0.05)]">
            <div className="font-mono text-[11px] font-semibold uppercase tracking-wider text-[#0E6F7A]">
              Execution Synthesis &amp; Findings
            </div>
            <p className="mt-1.5 text-xs leading-relaxed text-[#102B32]">
              {summary?.interpretation}
            </p>
          </div>

          {/* Dataset Inventory + 4. Dataset Provenance & Synthetic Scope */}
          <section className="space-y-4">
            <SectionHeader
              title="Source Datasets & Canonical Inventory"
              subtitle="Per-dataset ingestion totals, quality flags, and synthetic provenance disclosure"
            />

            <div className="overflow-x-auto rounded-xl border border-[#D4E4E2] bg-white shadow-[0_1px_3px_rgba(16,43,50,0.05)]">
              <table className="w-full border-collapse text-left text-xs whitespace-nowrap">
                <thead>
                  <tr className="border-b border-[#D4E4E2] bg-[#F5FAF9] font-mono text-[10px] font-semibold tracking-wider text-[#48686F] uppercase">
                    <th className="px-4 py-3">Dataset</th>
                    <th className="px-4 py-3">Raw Rows</th>
                    <th className="px-4 py-3">Canonical</th>
                    <th className="px-4 py-3">Duplicates</th>
                    <th className="px-4 py-3">Missing</th>
                    <th className="px-4 py-3">Invalid</th>
                    <th className="px-4 py-3">Thresholds</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E5F0EE]">
                  {Object.entries(datasets).map(([name, st]) => (
                    <tr key={name} className="transition hover:bg-[#F5FAF9]">
                      <td className="px-4 py-2.5 font-mono font-semibold text-[#102B32]">{name}</td>
                      <td className="px-4 py-2.5 font-mono text-[#48686F]">{st.total_rows_read.toLocaleString()}</td>
                      <td className="px-4 py-2.5 font-mono font-semibold text-emerald-700">{st.canonical_rows.toLocaleString()}</td>
                      <td className="px-4 py-2.5 font-mono text-[#48686F]">{st.exact_duplicates_removed_from_canonical ?? 0}</td>
                      <td className="px-4 py-2.5 font-mono text-amber-700">{st.missing_values ?? 0}</td>
                      <td className="px-4 py-2.5 font-mono text-rose-700">{st.invalid_measurements ?? 0}</td>
                      <td className="px-4 py-2.5 font-mono text-[#102B32]">{st.threshold_violations ?? 0}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Dataset Provenance & Synthetic Scope */}
            <div className="rounded-xl border border-[#D4E4E2] bg-[#E0F9FF]/45 p-4">
              <div className="flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
                <h4 className="font-mono text-[11px] font-semibold tracking-wider uppercase text-[#0E6F7A]">
                  Dataset Provenance &amp; Synthetic Scope
                </h4>
                <span className="font-mono text-[11px] text-[#48686F]">
                  Facility: WTP-01 · Window: 2026-09-01 to 2026-09-30 · Seed: 42
                </span>
              </div>
              <p className="mt-1.5 text-[11px] leading-relaxed text-[#102B32]">
                All 5 source CSVs (
                {Object.entries(datasets)
                  .map(([name, st]) => `${name}: ${st.total_rows_read.toLocaleString()} rows`)
                  .join(" · ")}
                ) are deterministic synthetic datasets generated with{" "}
                <code className="font-mono text-[10px] text-[#0E6F7A]">
                  numpy.random.default_rng(42)
                </code>{" "}
                (not live SCADA telemetry). Planted data-quality scenarios include missing cells (preserved as NULL),
                exact duplicate rows, out-of-bounds physical values, mixed timestamp formats, distinct{" "}
                <code className="font-mono text-[10px] text-[#0E6F7A]">NTU</code>/
                <code className="font-mono text-[10px] text-[#0E6F7A]">FNU</code> and{" "}
                <code className="font-mono text-[10px] text-[#0E6F7A]">kg</code>/
                <code className="font-mono text-[10px] text-[#0E6F7A]">L</code> units, and ~5% unmatched lab sample IDs.
                Documentation: <span className="font-mono text-[#0E6F7A]">datasets/README.md</span>,{" "}
                <span className="font-mono text-[#0E6F7A]">datasets/reports/validation_summary.md</span>.
              </p>
            </div>
          </section>

          {/* 5-8. Interactive Inspection Tabs */}
          <section
            ref={tabsSectionRef}
            id="pipeline-inspection-tabs"
            className="scroll-mt-20 rounded-xl border border-[#D4E4E2] bg-white p-5 shadow-[0_1px_3px_rgba(16,43,50,0.05)]"
          >
            <div className="flex flex-wrap items-center gap-1.5 border-b border-[#E5F0EE] pb-3">
              {(
                [
                  ["records", "Raw vs. Cleaned Explorer"],
                  ["exceptions", `Quality Exceptions (${excTotal.toLocaleString()})`],
                  ["alignment", `Sensor–Lab Alignment (${dq.sensor_lab_matching.match_percentage}% Matched)`],
                  ["history", "Execution History & Audit Logs"],
                ] as const
              ).map(([tabKey, label]) => {
                const isActive = activeTab === tabKey;
                return (
                  <button
                    key={tabKey}
                    type="button"
                    onClick={() => setActiveTab(tabKey)}
                    className={`relative cursor-pointer rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                      isActive
                        ? "bg-[#E0F9FF] text-[#0E6F7A] ring-1 ring-[#14B8A6]/60"
                        : "text-[#48686F] hover:bg-[#F5FAF9] hover:text-[#102B32]"
                    }`}
                  >
                    {label}
                  </button>
                );
              })}
            </div>

            {activeTab === "records" && <RecordExplorerTab refreshKey={refreshKey} />}

            {activeTab === "exceptions" && (
              <div className="mt-4 space-y-3">
                <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                  <div className="flex flex-wrap items-center gap-2">
                    <select
                      value={excCategory}
                      onChange={(e) => {
                        setExcLoading(true);
                        setExcCategory(e.target.value);
                        setExcOffset(0);
                      }}
                      className="rounded-lg border border-[#D4E4E2] bg-[#F5FAF9] px-2.5 py-1 text-xs font-medium text-[#102B32] outline-none focus:border-[#14B8A6]"
                    >
                      <option value="ALL">All Categories</option>
                      <option value="DATA_QUALITY">DATA_QUALITY</option>
                      <option value="PROCESS_THRESHOLD">PROCESS_THRESHOLD</option>
                    </select>

                    <select
                      value={excDataset}
                      onChange={(e) => {
                        setExcLoading(true);
                        setExcDataset(e.target.value);
                        setExcOffset(0);
                      }}
                      className="rounded-lg border border-[#D4E4E2] bg-[#F5FAF9] px-2.5 py-1 text-xs font-medium text-[#102B32] outline-none focus:border-[#14B8A6]"
                    >
                      <option value="ALL">All Datasets</option>
                      <option value="sensor_readings.csv">sensor_readings.csv</option>
                      <option value="lab_results.csv">lab_results.csv</option>
                      <option value="chemical_usage.csv">chemical_usage.csv</option>
                      <option value="equipment_alarms.csv">equipment_alarms.csv</option>
                      <option value="maintenance_logs.csv">maintenance_logs.csv</option>
                    </select>
                  </div>

                  <div className="flex items-center gap-2 text-xs text-[#48686F]">
                    <span className="font-mono text-[11px]">
                      {excTotal === 0
                        ? "0 exceptions"
                        : `${excOffset + 1}–${Math.min(excOffset + PAGE_SIZE, excTotal)} of ${excTotal.toLocaleString()}`}
                    </span>
                    <button
                      type="button"
                      disabled={excOffset === 0 || excLoading}
                      onClick={() => {
                        setExcLoading(true);
                        setExcOffset(Math.max(0, excOffset - PAGE_SIZE));
                      }}
                      className="cursor-pointer rounded-md border border-[#D4E4E2] bg-[#F5FAF9] px-2.5 py-1 text-[11px] font-semibold text-[#102B32] hover:border-[#14B8A6] disabled:opacity-40"
                    >
                      Prev
                    </button>
                    <button
                      type="button"
                      disabled={excOffset + PAGE_SIZE >= excTotal || excLoading}
                      onClick={() => {
                        setExcLoading(true);
                        setExcOffset(excOffset + PAGE_SIZE);
                      }}
                      className="cursor-pointer rounded-md border border-[#D4E4E2] bg-[#F5FAF9] px-2.5 py-1 text-[11px] font-semibold text-[#102B32] hover:border-[#14B8A6] disabled:opacity-40"
                    >
                      Next
                    </button>
                  </div>
                </div>

                <div className="overflow-x-auto rounded-lg border border-[#D4E4E2] bg-white">
                  <table className="w-full border-collapse text-left text-xs whitespace-nowrap">
                    <thead>
                      <tr className="border-b border-[#D4E4E2] bg-[#F5FAF9] font-mono text-[10px] font-semibold tracking-wider text-[#48686F] uppercase">
                        <th className="px-3.5 py-2.5">Record ID</th>
                        <th className="px-3.5 py-2.5">Dataset</th>
                        <th className="px-3.5 py-2.5">Category</th>
                        <th className="px-3.5 py-2.5">Type</th>
                        <th className="px-3.5 py-2.5">Parameter</th>
                        <th className="px-3.5 py-2.5">Observed Value</th>
                        <th className="px-3.5 py-2.5">Audit Reason</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#E5F0EE]">
                      {excLoading ? (
                        <tr>
                          <td colSpan={7} className="px-4 py-8 text-center font-mono text-[#48686F]">
                            Loading quality exceptions...
                          </td>
                        </tr>
                      ) : exceptions.length === 0 ? (
                        <tr>
                          <td colSpan={7} className="px-4 py-8 text-center text-[#48686F]">
                            No quality exceptions match the selected filters.
                          </td>
                        </tr>
                      ) : (
                        exceptions.map((ex) => (
                          <tr key={ex.id} className="transition hover:bg-[#F5FAF9]">
                            <td className="px-3.5 py-2 font-mono font-semibold text-[#102B32]">{ex.record_id}</td>
                            <td className="px-3.5 py-2 font-mono text-[11px] text-[#6B888E]">{ex.source_dataset}</td>
                            <td className="px-3.5 py-2">
                              <span
                                className={`inline-flex items-center gap-1.5 font-mono text-[11px] font-semibold ${
                                  ex.exception_category === "DATA_QUALITY"
                                    ? "text-amber-700"
                                    : "text-rose-700"
                                }`}
                              >
                                <span
                                  className={`h-1.5 w-1.5 rounded-full ${
                                    ex.exception_category === "DATA_QUALITY"
                                      ? "bg-[#F59E0B]"
                                      : "bg-rose-600"
                                  }`}
                                />
                                {ex.exception_category}
                              </span>
                            </td>
                            <td className="px-3.5 py-2 font-mono text-[11px] text-[#48686F]">{ex.exception_type}</td>
                            <td className="px-3.5 py-2 font-medium text-[#102B32]">{ex.parameter}</td>
                            <td className="px-3.5 py-2 font-mono font-semibold text-[#102B32]">
                              {ex.observed_value !== null ? (
                                `${ex.observed_value} ${ex.unit ?? ""}`
                              ) : (
                                <span className="text-[#6B888E]">NULL</span>
                              )}
                            </td>
                            <td className="px-3.5 py-2 text-[#48686F] whitespace-normal min-w-[200px]">{ex.reason}</td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {activeTab === "alignment" && (
              <div className="mt-4 space-y-3">
                <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
                  <div className="flex flex-wrap items-center gap-1.5">
                    {(
                      [
                        ["ALL", `All (${dq.sensor_lab_matching.total_lab_records})`],
                        ["MATCHED", `Matched (${dq.sensor_lab_matching.MATCHED})`],
                        ["UNMATCHED_SAMPLE", `Unmatched (${dq.sensor_lab_matching.UNMATCHED_SAMPLE})`],
                        ["UNIT_MISMATCH", `Unit Mismatch (${dq.sensor_lab_matching.UNIT_MISMATCH})`],
                        ["NO_WINDOW_MATCH", `No Window (${dq.sensor_lab_matching.NO_WINDOW_MATCH})`],
                        ["SKIPPED_INVALID_LAB", `Skipped (${dq.sensor_lab_matching.SKIPPED_INVALID_LAB})`],
                      ] as const
                    ).map(([statusKey, label]) => (
                      <button
                        key={statusKey}
                        type="button"
                        onClick={() => {
                          setAlignLoading(true);
                          setAlignStatus(statusKey);
                          setAlignOffset(0);
                        }}
                        className={`cursor-pointer rounded-lg border px-2.5 py-1 font-mono text-[11px] font-semibold transition ${
                          alignStatus === statusKey
                            ? "border-[#14B8A6] bg-[#E0F9FF] text-[#0E6F7A]"
                            : "border-[#D4E4E2] bg-[#F5FAF9] text-[#48686F] hover:bg-[#E0F9FF]/40 hover:text-[#102B32]"
                        }`}
                      >
                        {label}
                      </button>
                    ))}
                  </div>

                  <div className="flex items-center gap-2 text-xs text-[#48686F]">
                    <span className="font-mono text-[11px]">
                      {alignTotal === 0
                        ? "0 alignments"
                        : `${alignOffset + 1}–${Math.min(alignOffset + PAGE_SIZE, alignTotal)} of ${alignTotal.toLocaleString()}`}
                    </span>
                    <button
                      type="button"
                      disabled={alignOffset === 0 || alignLoading}
                      onClick={() => {
                        setAlignLoading(true);
                        setAlignOffset(Math.max(0, alignOffset - PAGE_SIZE));
                      }}
                      className="cursor-pointer rounded-md border border-[#D4E4E2] bg-[#F5FAF9] px-2.5 py-1 text-[11px] font-semibold text-[#102B32] hover:border-[#14B8A6] disabled:opacity-40"
                    >
                      Prev
                    </button>
                    <button
                      type="button"
                      disabled={alignOffset + PAGE_SIZE >= alignTotal || alignLoading}
                      onClick={() => {
                        setAlignLoading(true);
                        setAlignOffset(alignOffset + PAGE_SIZE);
                      }}
                      className="cursor-pointer rounded-md border border-[#D4E4E2] bg-[#F5FAF9] px-2.5 py-1 text-[11px] font-semibold text-[#102B32] hover:border-[#14B8A6] disabled:opacity-40"
                    >
                      Next
                    </button>
                  </div>
                </div>

                <div className="overflow-x-auto rounded-lg border border-[#D4E4E2] bg-white">
                  <table className="w-full border-collapse text-left text-xs whitespace-nowrap">
                    <thead>
                      <tr className="border-b border-[#D4E4E2] bg-[#F5FAF9] font-mono text-[10px] font-semibold tracking-wider text-[#48686F] uppercase">
                        <th className="px-3.5 py-2.5">Lab Sample</th>
                        <th className="px-3.5 py-2.5">Sample ID</th>
                        <th className="px-3.5 py-2.5">Parameter</th>
                        <th className="px-3.5 py-2.5">Lab Value</th>
                        <th className="px-3.5 py-2.5">Matched Sensor</th>
                        <th className="px-3.5 py-2.5">Sensor Value</th>
                        <th className="px-3.5 py-2.5">Δ Time</th>
                        <th className="px-3.5 py-2.5">Δ Value</th>
                        <th className="px-3.5 py-2.5">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#E5F0EE]">
                      {alignLoading ? (
                        <tr>
                          <td colSpan={9} className="px-4 py-8 text-center font-mono text-[#48686F]">
                            Loading alignment records...
                          </td>
                        </tr>
                      ) : alignments.length === 0 ? (
                        <tr>
                          <td colSpan={9} className="px-4 py-8 text-center text-[#48686F]">
                            No alignment records match the selected status.
                          </td>
                        </tr>
                      ) : (
                        alignments.map((al) => (
                          <tr key={al.lab_id} className="transition hover:bg-[#F5FAF9]">
                            <td className="px-3.5 py-2 font-mono font-semibold text-[#102B32]">{al.lab_id}</td>
                            <td className="px-3.5 py-2 font-mono text-[11px] text-[#6B888E]">{al.sample_id}</td>
                            <td className="px-3.5 py-2 font-medium text-[#102B32]">{al.parameter}</td>
                            <td className="px-3.5 py-2 font-mono font-semibold text-[#102B32]">
                              {al.lab_value !== null ? `${al.lab_value} ${al.lab_unit ?? ""}` : "NULL"}
                            </td>
                            <td className="px-3.5 py-2 font-mono text-[#48686F]">
                              {al.matched_reading_id
                                ? `${al.matched_reading_id} (${al.matched_sensor_id ?? ""})`
                                : "—"}
                            </td>
                            <td className="px-3.5 py-2 font-mono text-[#102B32]">
                              {al.sensor_value !== null ? `${al.sensor_value} ${al.sensor_unit ?? ""}` : "—"}
                            </td>
                            <td className="px-3.5 py-2 font-mono text-[11px] text-[#48686F]">
                              {al.time_diff_seconds !== null
                                ? `${Math.round(al.time_diff_seconds / 60)}m (${al.time_diff_seconds}s)`
                                : "—"}
                            </td>
                            <td className="px-3.5 py-2 font-mono text-[11px] text-[#48686F]">
                              {al.value_diff !== null ? al.value_diff : "—"}
                            </td>
                            <td className="px-3.5 py-2">
                              <span
                                className={`inline-flex items-center gap-1.5 font-mono text-[11px] font-semibold ${
                                  al.match_status === "MATCHED"
                                    ? "text-emerald-700"
                                    : al.match_status === "UNMATCHED_SAMPLE"
                                    ? "text-amber-700"
                                    : al.match_status === "UNIT_MISMATCH"
                                    ? "text-rose-700"
                                    : "text-[#48686F]"
                                }`}
                              >
                                <span
                                  className={`h-1.5 w-1.5 rounded-full ${
                                    al.match_status === "MATCHED"
                                      ? "bg-emerald-600"
                                      : al.match_status === "UNMATCHED_SAMPLE"
                                      ? "bg-[#F59E0B]"
                                      : al.match_status === "UNIT_MISMATCH"
                                      ? "bg-rose-600"
                                      : "bg-[#6B888E]"
                                  }`}
                                />
                                {al.match_status}
                              </span>
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {activeTab === "history" && <HistoryAuditTab refreshKey={refreshKey} />}
          </section>
        </>
      )}
    </div>
  );
}
