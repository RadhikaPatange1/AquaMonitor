"use client";

import { useEffect, useState } from "react";
import type { RawRecordItem } from "./types";
import { SectionHeader } from "../ui/LayoutPrimitives";

interface TransformationPreviewProps {
  refreshKey: number;
  hasRun: boolean;
}

export function TransformationPreview({ refreshKey, hasRun }: TransformationPreviewProps) {
  const [record, setRecord] = useState<RawRecordItem | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!hasRun) return;
    let active = true;
    fetch("/api/pipeline/records/sensor_readings?converted_only=true&limit=1", {
      cache: "no-store",
    })
      .then((res) => (res.ok ? res.json() : Promise.reject(new Error(`HTTP ${res.status}`))))
      .then((json) => {
        if (!active) return;
        const first = (json.items ?? [])[0] as RawRecordItem | undefined;
        setRecord(first ?? null);
      })
      .catch(() => {
        if (!active) return;
        setRecord(null);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [hasRun, refreshKey]);

  if (!hasRun) return null;

  return (
    <section className="space-y-3.5">
      <SectionHeader
        title="Raw-to-Cleaned Transformation Preview"
        subtitle="Live database record example showing source CSV values alongside deterministic normalized PostgreSQL fields"
        right={
          <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#0E6F7A]">
            Actual Record Evidence
          </span>
        }
      />

      {loading ? (
        <div className="rounded-xl border border-[#D4E4E2] bg-white p-6 text-center font-mono text-xs text-[#48686F]">
          Loading example converted record...
        </div>
      ) : !record ? (
        <div className="rounded-xl border border-[#D4E4E2] bg-white p-6 text-center font-mono text-xs text-[#48686F]">
          No converted sensor record available for preview.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
          {/* 1. Raw Source Record */}
          <div className="rounded-xl border border-[#D4E4E2] bg-white p-4 shadow-[0_1px_3px_rgba(16,43,50,0.05)]">
            <div className="flex items-center justify-between border-b border-[#E5F0EE] pb-2">
              <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#48686F]">
                1. Raw Source Input (CSV)
              </span>
              <span className="font-mono text-[11px] font-semibold text-[#0E6F7A]">
                {record.reading_id ?? `#${record.id}`}
              </span>
            </div>
            <dl className="mt-3 space-y-2 text-xs">
              <div className="flex items-center justify-between gap-2">
                <dt className="text-[#48686F]">Parameter</dt>
                <dd className="font-mono text-[#102B32]">{record.parameter ?? "—"}</dd>
              </div>
              <div className="flex items-center justify-between gap-2">
                <dt className="text-[#48686F]">Original Timestamp</dt>
                <dd className="font-mono text-[11px] text-[#48686F]">{record.raw_timestamp}</dd>
              </div>
              <div className="flex items-center justify-between gap-2">
                <dt className="text-[#48686F]">Original Value</dt>
                <dd className="font-mono font-semibold text-[#102B32]">
                  {record.raw_value ?? "NULL"}{" "}
                  <span className="text-[#0E6F7A]">{record.raw_unit ?? ""}</span>
                </dd>
              </div>
            </dl>
          </div>

          {/* 2. Deterministic Rule Explanation */}
          <div className="rounded-xl border border-[#14B8A6]/45 bg-[#E0F9FF]/45 p-4 shadow-[0_1px_3px_rgba(16,43,50,0.05)]">
            <div className="flex items-center justify-between border-b border-[#D4E4E2] pb-2">
              <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#0E6F7A]">
                2. Transformation Rules (Illustrative)
              </span>
              <span className="font-mono text-[10px] text-[#48686F]">Deterministic</span>
            </div>
            <ul className="mt-3 space-y-2 text-[11px] leading-relaxed text-[#102B32]">
              <li className="flex items-start gap-2">
                <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-[#14B8A6]" />
                <span>
                  <strong>Timestamp:</strong> Parse source format into canonical ISO-8601 UTC.
                </span>
              </li>
              <li className="flex items-start gap-2">
                <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-[#14B8A6]" />
                <span>
                  <strong>Unit Conversion:</strong>{" "}
                  <span className="font-mono text-[#0E6F7A]">
                    {record.raw_unit ?? "—"} → {record.normalized_unit ?? "—"}
                  </span>{" "}
                  (NTU/FNU and kg/L remain isolated).
                </span>
              </li>
              <li className="flex items-start gap-2">
                <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-[#14B8A6]" />
                <span>
                  <strong>Validation:</strong> Evaluate physical bounds, duplicates, and demonstration limits.
                </span>
              </li>
            </ul>
          </div>

          {/* 3. Canonical PostgreSQL Output */}
          <div className="rounded-xl border border-[#D4E4E2] bg-white p-4 shadow-[0_1px_3px_rgba(16,43,50,0.05)]">
            <div className="flex items-center justify-between border-b border-[#E5F0EE] pb-2">
              <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-emerald-700">
                3. Canonical Output (PostgreSQL)
              </span>
              <span className="font-mono text-[10px] font-semibold text-emerald-700">
                {record.unit_valid === false ? "UNIT INVALID" : "UNIT VALID"}
              </span>
            </div>
            <dl className="mt-3 space-y-2 text-xs">
              <div className="flex items-center justify-between gap-2">
                <dt className="text-[#48686F]">Normalized UTC</dt>
                <dd className="font-mono text-[11px] text-[#48686F]">
                  {record.timestamp_utc
                    ? new Date(record.timestamp_utc).toISOString().replace(".000Z", "Z")
                    : "—"}
                </dd>
              </div>
              <div className="flex items-center justify-between gap-2">
                <dt className="text-[#48686F]">Cleaned Value</dt>
                <dd className="font-mono font-semibold text-emerald-700">
                  {record.normalized_value ?? "NULL"}{" "}
                  <span className="text-[#48686F]">{record.normalized_unit ?? ""}</span>
                </dd>
              </div>
              <div className="flex items-center justify-between gap-2">
                <dt className="text-[#48686F]">Quality Outcome</dt>
                <dd className="inline-flex items-center gap-1.5 font-mono text-[11px] font-semibold text-[#102B32]">
                  <span
                    className={`h-1.5 w-1.5 rounded-full ${
                      record.quality_flag === "CLEAN"
                        ? "bg-emerald-600"
                        : record.quality_flag === "THRESHOLD_VIOLATION"
                        ? "bg-[#F59E0B]"
                        : "bg-rose-600"
                    }`}
                  />
                  {record.quality_flag}
                </dd>
              </div>
            </dl>
          </div>
        </div>
      )}
    </section>
  );
}
