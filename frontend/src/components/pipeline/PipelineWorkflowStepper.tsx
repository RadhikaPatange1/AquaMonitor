"use client";

import { useState } from "react";
import type { DatasetStat, QualitySummaryResponse } from "./types";

export type PipelineStageId =
  | "source"
  | "ingestion"
  | "cleaning"
  | "alignment"
  | "validation"
  | "persistence";

interface PipelineWorkflowStepperProps {
  summary: QualitySummaryResponse | null;
  datasets: Record<string, DatasetStat>;
  running: boolean;
  onSelectTab?: (tab: "records" | "exceptions" | "alignment" | "history") => void;
}

export function PipelineWorkflowStepper({
  summary,
  datasets,
  running,
  onSelectTab,
}: PipelineWorkflowStepperProps) {
  const [selectedStage, setSelectedStage] = useState<PipelineStageId>("cleaning");

  const dq = summary?.data_quality_metrics;
  const proc = summary?.process_performance_metrics;
  const hasRun = Boolean(dq);

  const stages: {
    id: PipelineStageId;
    step: string;
    title: string;
    description: string;
    metric: string;
    statusLabel: string;
    attention?: boolean;
  }[] = [
    {
      id: "source",
      step: "01",
      title: "Source Data",
      description: "5 raw CSV telemetry & log files in datasets/raw/",
      metric: hasRun ? `${dq!.total_records_ingested.toLocaleString()} raw rows` : "5 CSV files",
      statusLabel: running ? "Reading" : hasRun ? "Verified" : "Idle",
    },
    {
      id: "ingestion",
      step: "02",
      title: "Data Ingestion",
      description: "Schema parsing, job tracking & UTC timestamp parsing",
      metric: hasRun && summary?.job_id ? `Job ${summary.job_id.slice(0, 8)}` : "Pending",
      statusLabel: running ? "Running" : hasRun ? "Done" : "Idle",
    },
    {
      id: "cleaning",
      step: "03",
      title: "Cleaning & Normalization",
      description: "Deduplication, NULL preservation & unit conversion",
      metric:
        hasRun && dq?.unit_conversions_count != null
          ? `${dq.unit_conversions_count.toLocaleString()} converted`
          : "F→C, L/s→m³/h, g→kg",
      statusLabel: running ? "Running" : hasRun ? "Done" : "Idle",
    },
    {
      id: "alignment",
      step: "04",
      title: "Sensor–Lab Alignment",
      description: "±60-minute same-unit pair matching (NTU/FNU isolated)",
      metric: hasRun
        ? `${dq!.sensor_lab_matching.match_percentage}% matched`
        : "±60m window",
      statusLabel: running ? "Running" : hasRun ? "Done" : "Idle",
    },
    {
      id: "validation",
      step: "05",
      title: "Quality Validation",
      description: "Physical bounds & configurable demonstration limits",
      metric: hasRun
        ? `${proc?.threshold_exception_count ?? 0} threshold`
        : "Bounds & limits",
      statusLabel: running ? "Running" : hasRun ? "Attention" : "Idle",
      attention: hasRun && (proc?.threshold_exception_count ?? 0) > 0,
    },
    {
      id: "persistence",
      step: "06",
      title: "PostgreSQL Persistence",
      description: "Idempotent upsert to canonical tables & audit log",
      metric: hasRun
        ? `${dq!.total_canonical_records.toLocaleString()} canonical`
        : "Pending",
      statusLabel: running ? "Running" : hasRun ? "Persisted" : "Idle",
    },
  ];

  const datasetEntries = Object.entries(datasets);
  const activeStage = stages.find((s) => s.id === selectedStage) ?? stages[0];

  return (
    <div className="rounded-xl border border-[#D4E4E2] bg-white p-5 shadow-[0_1px_3px_rgba(16,43,50,0.05)]">
      {/* Header */}
      <div className="mb-5 flex flex-col gap-2 border-b border-[#E5F0EE] pb-3.5 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h3 className="text-xs font-semibold tracking-wider uppercase text-[#102B32]">
            Connected Six-Stage Processing Workflow
          </h3>
          <p className="mt-0.5 text-[11px] text-[#48686F]">
            Select any stage node below to inspect live database-derived execution evidence
          </p>
        </div>
        <span
          className={`inline-flex items-center gap-1.5 font-mono text-[11px] font-semibold uppercase tracking-wider ${
            running ? "text-amber-700" : hasRun ? "text-[#0E6F7A]" : "text-[#6B888E]"
          }`}
        >
          <span
            className={`h-1.5 w-1.5 rounded-full ${
              running
                ? "animate-ping bg-[#F59E0B]"
                : hasRun
                ? "bg-[#14B8A6]"
                : "bg-[#6B888E]"
            }`}
          />
          {running
            ? "Executing Pipeline..."
            : hasRun
            ? "All 6 Stages Completed"
            : "Awaiting Execution"}
        </span>
      </div>

      {/* Connected Stage Nodes */}
      <div className="relative">
        {/* Horizontal connector line on xl screens */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute top-7 right-10 left-10 hidden h-[2px] bg-[#D4E4E2] xl:block"
        />

        <div className="relative z-10 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
          {stages.map((st, idx) => {
            const isSelected = selectedStage === st.id;
            return (
              <button
                key={st.id}
                type="button"
                onClick={() => setSelectedStage(st.id)}
                aria-pressed={isSelected}
                className={`group relative flex cursor-pointer flex-col justify-between rounded-xl border p-3.5 text-left transition-all duration-150 ${
                  isSelected
                    ? "border-[#0E6F7A] bg-[#E0F9FF]/70 ring-1 ring-[#0E6F7A]/35 shadow-xs"
                    : running
                    ? "border-[#14B8A6]/60 bg-[#F5FAF9]"
                    : hasRun
                    ? "border-[#D4E4E2] bg-[#F5FAF9]/75 hover:border-[#14B8A6] hover:bg-[#E0F9FF]/35"
                    : "border-dashed border-[#D4E4E2] bg-[#F5FAF9]/50 hover:border-[#14B8A6]"
                }`}
              >
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <span
                      className={`font-mono text-[10px] font-bold uppercase tracking-wider ${
                        isSelected ? "text-[#0E6F7A]" : "text-[#14B8A6]"
                      }`}
                    >
                      {st.step}
                      {idx < stages.length - 1 ? " →" : ""}
                    </span>
                    <span
                      className={`inline-flex items-center gap-1 font-mono text-[10px] font-semibold ${
                        running
                          ? "text-amber-700"
                          : st.attention
                          ? "text-amber-700"
                          : hasRun
                          ? "text-[#0E6F7A]"
                          : "text-[#6B888E]"
                      }`}
                    >
                      <span
                        className={`h-1.5 w-1.5 rounded-full ${
                          running
                            ? "bg-[#F59E0B]"
                            : st.attention
                            ? "bg-[#F59E0B]"
                            : hasRun
                            ? "bg-[#14B8A6]"
                            : "bg-[#6B888E]"
                        }`}
                      />
                      {st.statusLabel}
                    </span>
                  </div>
                  <h4 className="mt-2 text-xs font-semibold text-[#102B32]">{st.title}</h4>
                  <p className="mt-1 text-[11px] leading-snug text-[#48686F]">{st.description}</p>
                </div>
                <div className="mt-3 border-t border-[#D4E4E2] pt-2 font-mono text-[10px] font-semibold text-[#102B32]">
                  {st.metric}
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Interactive Stage Inspection Panel */}
      <div className="mt-4 rounded-xl border border-[#D4E4E2] bg-[#F5FAF9] p-4">
        <div className="flex flex-col gap-2 border-b border-[#D4E4E2] pb-2.5 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-2.5">
            <span className="font-mono text-[11px] font-semibold uppercase tracking-wider text-[#0E6F7A]">
              STAGE {activeStage.step} INSPECTION
            </span>
            <span className="text-[#D4E4E2]">|</span>
            <span className="text-xs font-semibold text-[#102B32]">{activeStage.title}</span>
          </div>
          {onSelectTab &&
            (selectedStage === "alignment" ||
              selectedStage === "validation" ||
              selectedStage === "cleaning") && (
              <button
                type="button"
                onClick={() =>
                  onSelectTab(
                    selectedStage === "alignment"
                      ? "alignment"
                      : selectedStage === "validation"
                      ? "exceptions"
                      : "records"
                  )
                }
                className="self-start cursor-pointer rounded px-1.5 py-0.5 font-mono text-[11px] font-semibold text-[#0E6F7A] underline-offset-4 transition hover:text-[#14B8A6] hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-[#14B8A6] sm:self-auto"
              >
                Open in{" "}
                {selectedStage === "alignment"
                  ? "Sensor–Lab Alignment"
                  : selectedStage === "validation"
                  ? "Quality Exceptions"
                  : "Record Explorer"}{" "}
                →
              </button>
            )}
        </div>

        {!hasRun ? (
          <p className="mt-3 text-xs text-[#48686F]">
            No completed pipeline run found yet. Execute a pipeline run to populate stage-level evidence.
          </p>
        ) : (
          <div className="mt-3">
            {selectedStage === "source" && (
              <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-5">
                {datasetEntries.map(([name, stat]) => (
                  <div
                    key={name}
                    className="rounded-lg border border-[#D4E4E2] bg-white px-3 py-2.5"
                  >
                    <div className="truncate font-mono text-[11px] font-semibold text-[#102B32]">
                      {name}
                    </div>
                    <div className="mt-1 font-mono text-xs text-[#0E6F7A]">
                      {stat.total_rows_read.toLocaleString()} raw rows
                    </div>
                  </div>
                ))}
              </div>
            )}

            {selectedStage === "ingestion" && (
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
                <div className="rounded-lg border border-[#D4E4E2] bg-white px-3 py-2.5">
                  <div className="font-mono text-[10px] uppercase text-[#48686F]">Latest Job ID</div>
                  <div className="mt-1 truncate font-mono text-xs text-[#102B32]">
                    {summary?.job_id ?? "—"}
                  </div>
                </div>
                <div className="rounded-lg border border-[#D4E4E2] bg-white px-3 py-2.5">
                  <div className="font-mono text-[10px] uppercase text-[#48686F]">Job Status</div>
                  <div className="mt-1 font-mono text-xs font-semibold text-emerald-700">
                    {summary?.status ?? "COMPLETED"}
                  </div>
                </div>
                <div className="rounded-lg border border-[#D4E4E2] bg-white px-3 py-2.5">
                  <div className="font-mono text-[10px] uppercase text-[#48686F]">Datasets Processed</div>
                  <div className="mt-1 font-mono text-xs text-[#102B32]">
                    {datasetEntries.length} CSV sources
                  </div>
                </div>
                <div className="rounded-lg border border-[#D4E4E2] bg-white px-3 py-2.5">
                  <div className="font-mono text-[10px] uppercase text-[#48686F]">Cells Ingested</div>
                  <div className="mt-1 font-mono text-xs text-[#102B32]">
                    {dq!.total_canonical_cells != null
                      ? dq!.total_canonical_cells.toLocaleString()
                      : "—"}
                  </div>
                </div>
              </div>
            )}

            {selectedStage === "cleaning" && (
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <div className="rounded-lg border border-[#D4E4E2] bg-white px-3 py-2.5">
                  <div className="font-mono text-[10px] uppercase text-[#48686F]">Unit Conversions</div>
                  <div className="mt-1 font-mono text-xs font-semibold text-[#0E6F7A]">
                    {dq!.unit_conversions_count != null
                      ? `${dq!.unit_conversions_count.toLocaleString()} normalized`
                      : "—"}
                  </div>
                  {dq!.unit_conversions_by_dataset && (
                    <div className="mt-1 font-mono text-[10px] text-[#6B888E]">
                      Sensor {dq!.unit_conversions_by_dataset["sensor_readings.csv"] ?? 0} · Lab{" "}
                      {dq!.unit_conversions_by_dataset["lab_results.csv"] ?? 0} · Chem{" "}
                      {dq!.unit_conversions_by_dataset["chemical_usage.csv"] ?? 0}
                    </div>
                  )}
                </div>
                <div className="rounded-lg border border-[#D4E4E2] bg-white px-3 py-2.5">
                  <div className="font-mono text-[10px] uppercase text-[#48686F]">Duplicates Consolidated</div>
                  <div className="mt-1 font-mono text-xs text-[#102B32]">
                    {dq!.duplicate_record_count.toLocaleString()} exact duplicates
                  </div>
                </div>
                <div className="rounded-lg border border-[#D4E4E2] bg-white px-3 py-2.5">
                  <div className="font-mono text-[10px] uppercase text-[#48686F]">Missing Values Preserved</div>
                  <div className="mt-1 font-mono text-xs text-[#102B32]">
                    {(dq!.total_missing_values ?? 0).toLocaleString()} NULL cells
                  </div>
                </div>
                <div className="rounded-lg border border-[#D4E4E2] bg-white px-3 py-2.5">
                  <div className="font-mono text-[10px] uppercase text-[#48686F]">Invalid Measurements</div>
                  <div className="mt-1 font-mono text-xs text-rose-700">
                    {dq!.invalid_and_rejected_count.toLocaleString()} flagged invalid
                  </div>
                </div>
              </div>
            )}

            {selectedStage === "alignment" && (
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
                <div className="rounded-lg border border-[#D4E4E2] bg-white px-3 py-2.5">
                  <div className="font-mono text-[10px] uppercase text-[#48686F]">Total Lab</div>
                  <div className="mt-1 font-mono text-xs text-[#102B32]">
                    {dq!.sensor_lab_matching.total_lab_records.toLocaleString()}
                  </div>
                </div>
                <div className="rounded-lg border border-[#D4E4E2] bg-white px-3 py-2.5">
                  <div className="font-mono text-[10px] uppercase text-[#48686F]">Matched</div>
                  <div className="mt-1 font-mono text-xs font-semibold text-emerald-700">
                    {dq!.sensor_lab_matching.MATCHED.toLocaleString()} ({dq!.sensor_lab_matching.match_percentage}%)
                  </div>
                </div>
                <div className="rounded-lg border border-[#D4E4E2] bg-white px-3 py-2.5">
                  <div className="font-mono text-[10px] uppercase text-[#48686F]">Unmatched Sample</div>
                  <div className="mt-1 font-mono text-xs text-amber-700">
                    {dq!.sensor_lab_matching.UNMATCHED_SAMPLE.toLocaleString()}
                  </div>
                </div>
                <div className="rounded-lg border border-[#D4E4E2] bg-white px-3 py-2.5">
                  <div className="font-mono text-[10px] uppercase text-[#48686F]">Unit Mismatch</div>
                  <div className="mt-1 font-mono text-xs text-amber-700">
                    {dq!.sensor_lab_matching.UNIT_MISMATCH.toLocaleString()}
                  </div>
                </div>
                <div className="rounded-lg border border-[#D4E4E2] bg-white px-3 py-2.5">
                  <div className="font-mono text-[10px] uppercase text-[#48686F]">No Window Match</div>
                  <div className="mt-1 font-mono text-xs text-[#48686F]">
                    {dq!.sensor_lab_matching.NO_WINDOW_MATCH.toLocaleString()}
                  </div>
                </div>
                <div className="rounded-lg border border-[#D4E4E2] bg-white px-3 py-2.5">
                  <div className="font-mono text-[10px] uppercase text-[#48686F]">Skipped Invalid Lab</div>
                  <div className="mt-1 font-mono text-xs text-rose-700">
                    {dq!.sensor_lab_matching.SKIPPED_INVALID_LAB.toLocaleString()}
                  </div>
                </div>
              </div>
            )}

            {selectedStage === "validation" && (
              <div className="space-y-2.5">
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
                  <div className="rounded-lg border border-[#D4E4E2] bg-white px-3 py-2.5">
                    <div className="font-mono text-[10px] uppercase text-[#48686F]">Threshold Exceptions</div>
                    <div className="mt-1 font-mono text-xs font-semibold text-amber-700">
                      {(proc?.threshold_exception_count ?? 0).toLocaleString()} readings
                    </div>
                  </div>
                  <div className="rounded-lg border border-[#D4E4E2] bg-white px-3 py-2.5">
                    <div className="font-mono text-[10px] uppercase text-[#48686F]">Data Completeness</div>
                    <div className="mt-1 font-mono text-xs text-emerald-700">
                      {dq!.data_completeness_percentage}% primary
                    </div>
                  </div>
                  <div className="rounded-lg border border-[#D4E4E2] bg-white px-3 py-2.5">
                    <div className="font-mono text-[10px] uppercase text-[#48686F]">Unit Failures</div>
                    <div className="mt-1 font-mono text-xs text-[#102B32]">
                      {dq!.unit_validation_failures}
                    </div>
                  </div>
                  <div className="rounded-lg border border-[#D4E4E2] bg-white px-3 py-2.5">
                    <div className="font-mono text-[10px] uppercase text-[#48686F]">Physical Invalid</div>
                    <div className="mt-1 font-mono text-xs text-rose-700">
                      {dq!.invalid_and_rejected_count.toLocaleString()}
                    </div>
                  </div>
                </div>
                {proc?.note && (
                  <p className="font-mono text-[11px] text-[#48686F]">{proc.note}</p>
                )}
              </div>
            )}

            {selectedStage === "persistence" && (
              <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-5">
                {datasetEntries.map(([name, stat]) => (
                  <div
                    key={name}
                    className="rounded-lg border border-[#D4E4E2] bg-white px-3 py-2.5"
                  >
                    <div className="truncate font-mono text-[11px] font-semibold text-[#102B32]">
                      {name.replace(".csv", "")}
                    </div>
                    <div className="mt-1 font-mono text-xs text-emerald-700">
                      {stat.canonical_rows.toLocaleString()} canonical rows
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
