"use client";

import { useEffect, useState } from "react";
import type { DatasetKey, RawRecordItem } from "./types";

const DATASETS: { key: DatasetKey; label: string }[] = [
  { key: "sensor_readings", label: "sensor_readings" },
  { key: "lab_results", label: "lab_results" },
  { key: "chemical_usage", label: "chemical_usage" },
  { key: "equipment_alarms", label: "equipment_alarms" },
  { key: "maintenance_logs", label: "maintenance_logs" },
];

const PAGE_SIZE = 15;

export function RecordExplorerTab({ refreshKey }: { refreshKey: number }) {
  const [dataset, setDataset] = useState<DatasetKey>("sensor_readings");
  const [offset, setOffset] = useState(0);
  const [convertedOnly, setConvertedOnly] = useState(false);
  const [flaggedOnly, setFlaggedOnly] = useState(false);
  const [search, setSearch] = useState("");
  const [total, setTotal] = useState(0);
  const [items, setItems] = useState<RawRecordItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const params = new URLSearchParams({
      limit: String(PAGE_SIZE),
      offset: String(offset),
    });
    if (convertedOnly) params.set("converted_only", "true");
    if (flaggedOnly) params.set("flagged_only", "true");
    if (search.trim()) params.set("search", search.trim());

    fetch(`/api/pipeline/records/${dataset}?${params.toString()}`, {
      cache: "no-store",
    })
      .then(async (res) => {
        if (!res.ok) throw new Error(`Records API returned HTTP ${res.status}`);
        return res.json();
      })
      .then((data) => {
        if (!active) return;
        setItems((data.items ?? []) as RawRecordItem[]);
        setTotal((data.total ?? 0) as number);
        setError(null);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Failed to load dataset records");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [dataset, offset, convertedOnly, flaggedOnly, search, refreshKey]);

  const handleDatasetChange = (next: DatasetKey) => {
    setLoading(true);
    setDataset(next);
    setOffset(0);
  };

  const isMeasurement = dataset === "sensor_readings" || dataset === "lab_results";
  const isChemical = dataset === "chemical_usage";

  const getRecordId = (r: RawRecordItem) =>
    r.reading_id ?? r.lab_id ?? r.usage_id ?? r.alarm_id ?? r.maintenance_id ?? String(r.id);

  const getContextLabel = (r: RawRecordItem) => {
    if (dataset === "sensor_readings") return `${r.sensor_id ?? "—"} · ${r.parameter ?? "—"}`;
    if (dataset === "lab_results") return `${r.sample_id ?? "—"} · ${r.parameter ?? "—"}`;
    if (dataset === "chemical_usage") return r.chemical_name ?? "—";
    if (dataset === "equipment_alarms") return `${r.equipment_id ?? "—"} · ${r.alarm_type ?? "—"} (${r.severity ?? "—"})`;
    return `${r.equipment_id ?? "—"} · ${r.activity ?? "—"} (${r.status ?? "—"})`;
  };

  const renderRawValue = (r: RawRecordItem) => {
    if (isMeasurement) {
      return r.raw_value !== null && r.raw_value !== undefined
        ? `${r.raw_value} ${r.raw_unit ?? ""}`.trim()
        : "NULL";
    }
    if (isChemical) {
      return r.raw_quantity !== null && r.raw_quantity !== undefined
        ? `${r.raw_quantity} ${r.raw_unit ?? ""}`.trim()
        : "NULL";
    }
    return "—";
  };

  const renderNormalizedValue = (r: RawRecordItem) => {
    if (isMeasurement) {
      if (r.normalized_value === null || r.normalized_value === undefined) return "NULL";
      return `${r.normalized_value} ${r.normalized_unit ?? ""}`.trim();
    }
    if (isChemical) {
      if (r.normalized_quantity === null || r.normalized_quantity === undefined) return "NULL";
      return `${r.normalized_quantity} ${r.normalized_unit ?? ""}`.trim();
    }
    return "Event Record";
  };

  const wasUnitConverted = (r: RawRecordItem) =>
    Boolean(r.raw_unit && r.normalized_unit && r.raw_unit !== r.normalized_unit);

  return (
    <div className="mt-4 space-y-3">
      {/* Dataset Selector & Pagination Controls */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-wrap items-center gap-1.5">
          {DATASETS.map((ds) => (
            <button
              key={ds.key}
              type="button"
              onClick={() => handleDatasetChange(ds.key)}
              className={`cursor-pointer rounded-lg border px-2.5 py-1 text-[11px] font-mono font-semibold transition ${
                dataset === ds.key
                  ? "border-[#14B8A6] bg-[#E0F9FF] text-[#0E6F7A]"
                  : "border-[#D4E4E2] bg-[#F5FAF9] text-[#48686F] hover:bg-[#E0F9FF]/40 hover:text-[#102B32]"
              }`}
            >
              {ds.label}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-2 text-xs text-[#48686F]">
          <span className="font-mono text-[11px]">
            {total === 0
              ? "0 records"
              : `${offset + 1}–${Math.min(offset + PAGE_SIZE, total)} of ${total.toLocaleString()}`}
          </span>
          <button
            type="button"
            disabled={offset === 0 || loading}
            onClick={() => {
              setLoading(true);
              setOffset(Math.max(0, offset - PAGE_SIZE));
            }}
            className="cursor-pointer rounded-md border border-[#D4E4E2] bg-[#F5FAF9] px-2.5 py-1 text-[11px] font-semibold text-[#102B32] hover:border-[#14B8A6] disabled:opacity-40"
          >
            Prev
          </button>
          <button
            type="button"
            disabled={offset + PAGE_SIZE >= total || loading}
            onClick={() => {
              setLoading(true);
              setOffset(offset + PAGE_SIZE);
            }}
            className="cursor-pointer rounded-md border border-[#D4E4E2] bg-[#F5FAF9] px-2.5 py-1 text-[11px] font-semibold text-[#102B32] hover:border-[#14B8A6] disabled:opacity-40"
          >
            Next
          </button>
        </div>
      </div>

      {/* Record ID Search & Quality Filters */}
      <div className="flex flex-wrap items-center gap-3 rounded-lg border border-[#D4E4E2] bg-[#F5FAF9] px-3 py-2">
        <input
          type="text"
          value={search}
          onChange={(e) => {
            setLoading(true);
            setSearch(e.target.value);
            setOffset(0);
          }}
          placeholder="Search Record ID (e.g. RD-000010)..."
          className="w-full sm:w-56 rounded-md border border-[#D4E4E2] bg-white px-2.5 py-1 text-xs text-[#102B32] placeholder-[#6B888E] outline-none focus:border-[#14B8A6]"
        />
        <label className="inline-flex items-center gap-1.5 text-xs font-medium text-[#102B32] cursor-pointer">
          <input
            type="checkbox"
            checked={convertedOnly}
            onChange={(e) => {
              setLoading(true);
              setConvertedOnly(e.target.checked);
              setOffset(0);
            }}
            className="rounded border-[#D4E4E2] accent-[#0E6F7A]"
          />
          Converted Only
        </label>
        <label className="inline-flex items-center gap-1.5 text-xs font-medium text-[#102B32] cursor-pointer">
          <input
            type="checkbox"
            checked={flaggedOnly}
            onChange={(e) => {
              setLoading(true);
              setFlaggedOnly(e.target.checked);
              setOffset(0);
            }}
            className="rounded border-[#D4E4E2] accent-[#0E6F7A]"
          />
          Flagged Only (Non-CLEAN)
        </label>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">
          {error}
        </div>
      )}

      <div className="overflow-x-auto rounded-lg border border-[#D4E4E2] bg-white">
        <table className="w-full border-collapse text-left text-xs whitespace-nowrap">
          <thead>
            <tr className="border-b border-[#D4E4E2] bg-[#F5FAF9] font-mono text-[10px] font-semibold tracking-wider text-[#48686F] uppercase">
              <th className="px-3.5 py-2.5">Record ID</th>
              <th className="px-3.5 py-2.5">Context</th>
              <th className="px-3.5 py-2.5">Raw Timestamp</th>
              <th className="px-3.5 py-2.5">UTC Normalized</th>
              <th className="px-3.5 py-2.5">Raw Value</th>
              <th className="px-3.5 py-2.5">Cleaned Value</th>
              <th className="px-3.5 py-2.5">Quality Flag</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#E5F0EE]">
            {loading ? (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center font-mono text-[#48686F]">
                  Loading PostgreSQL records...
                </td>
              </tr>
            ) : items.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center text-[#48686F]">
                  No canonical records match the active filters.
                </td>
              </tr>
            ) : (
              items.map((r) => (
                <tr key={r.id} className="transition hover:bg-[#F5FAF9]">
                  <td className="px-3.5 py-2 font-mono font-semibold text-[#102B32]">
                    {getRecordId(r)}
                    {(r.duplicate_count ?? 1) > 1 && (
                      <span className="ml-1.5 font-mono text-[10px] font-semibold text-amber-700">
                        · ×{r.duplicate_count}
                      </span>
                    )}
                  </td>
                  <td className="px-3.5 py-2 text-[#48686F]">{getContextLabel(r)}</td>
                  <td className="px-3.5 py-2 font-mono text-[11px] text-[#6B888E]">
                    {r.raw_timestamp || "—"}
                  </td>
                  <td className="px-3.5 py-2 font-mono text-[11px] text-[#102B32]">
                    {r.timestamp_utc ? r.timestamp_utc.replace("T", " ").replace("+00:00", " UTC") : "NULL"}
                  </td>
                  <td className="px-3.5 py-2 font-mono text-[#48686F]">{renderRawValue(r)}</td>
                  <td className="px-3.5 py-2 font-mono font-semibold text-emerald-700">
                    {renderNormalizedValue(r)}
                    {wasUnitConverted(r) && (
                      <span className="ml-1.5 font-mono text-[10px] font-semibold text-[#0E6F7A]">
                        · Converted
                      </span>
                    )}
                  </td>
                  <td className="px-3.5 py-2">
                    <span
                      className={`inline-flex items-center gap-1.5 font-mono text-[11px] font-semibold ${
                        r.quality_flag === "CLEAN"
                          ? "text-emerald-700"
                          : r.quality_flag.includes("INVALID") || r.quality_flag.includes("UNKNOWN")
                          ? "text-rose-700"
                          : "text-amber-700"
                      }`}
                    >
                      <span
                        className={`h-1.5 w-1.5 rounded-full ${
                          r.quality_flag === "CLEAN"
                            ? "bg-emerald-600"
                            : r.quality_flag.includes("INVALID") || r.quality_flag.includes("UNKNOWN")
                            ? "bg-rose-600"
                            : "bg-[#F59E0B]"
                        }`}
                      />
                      {r.quality_flag}
                    </span>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
