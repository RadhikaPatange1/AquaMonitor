"use client";

import { useEffect, useState } from "react";
import type { AuditLogItem, PipelineJob } from "./types";

export function HistoryAuditTab({ refreshKey }: { refreshKey: number }) {
  const [jobs, setJobs] = useState<PipelineJob[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    fetch("/api/pipeline/history?limit=15", { cache: "no-store" })
      .then(async (res) => {
        if (!res.ok) throw new Error(`History API returned HTTP ${res.status}`);
        return res.json();
      })
      .then((data) => {
        if (!active) return;
        setJobs((data.jobs ?? []) as PipelineJob[]);
        setAuditLogs((data.audit_logs ?? []) as AuditLogItem[]);
        setError(null);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Failed to load execution history");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [refreshKey]);

  if (loading) {
    return (
      <div className="mt-4 py-8 text-center font-mono text-xs text-[#48686F]">
        Loading ingestion jobs and audit trail...
      </div>
    );
  }

  if (error) {
    return (
      <div className="mt-4 rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">
        {error}
      </div>
    );
  }

  return (
    <div className="mt-4 space-y-6">
      {/* Ingestion Jobs */}
      <div>
        <h4 className="mb-2 font-mono text-[11px] font-semibold uppercase tracking-wider text-[#0E6F7A]">
          Pipeline Execution Jobs (ingestion_jobs)
        </h4>
        <div className="overflow-x-auto rounded-lg border border-[#D4E4E2] bg-white">
          <table className="w-full border-collapse text-left text-xs whitespace-nowrap">
            <thead>
              <tr className="border-b border-[#D4E4E2] bg-[#F5FAF9] font-mono text-[10px] font-semibold tracking-wider text-[#48686F] uppercase">
                <th className="px-3.5 py-2.5">Job ID</th>
                <th className="px-3.5 py-2.5">Status</th>
                <th className="px-3.5 py-2.5">Started (UTC)</th>
                <th className="px-3.5 py-2.5">Completed (UTC)</th>
                <th className="px-3.5 py-2.5">Datasets</th>
                <th className="px-3.5 py-2.5">Loaded</th>
                <th className="px-3.5 py-2.5">Invalid</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E5F0EE]">
              {jobs.map((j) => (
                <tr key={j.job_id} className="transition hover:bg-[#F5FAF9]">
                  <td className="px-3.5 py-2 font-mono text-[11px] font-semibold text-[#102B32]" title={j.job_id}>
                    {j.job_id.slice(0, 8)}…
                  </td>
                  <td className="px-3.5 py-2">
                    <span
                      className={`inline-flex items-center gap-1.5 font-mono text-[11px] font-semibold ${
                        j.status === "COMPLETED"
                          ? "text-emerald-700"
                          : j.status === "FAILED"
                          ? "text-rose-700"
                          : "text-[#0E6F7A]"
                      }`}
                    >
                      <span
                        className={`h-1.5 w-1.5 rounded-full ${
                          j.status === "COMPLETED"
                            ? "bg-emerald-600"
                            : j.status === "FAILED"
                            ? "bg-rose-600"
                            : "bg-[#14B8A6]"
                        }`}
                      />
                      {j.status}
                    </span>
                  </td>
                  <td className="px-3.5 py-2 font-mono text-[11px] text-[#48686F]">
                    {new Date(j.started_at).toLocaleString()}
                  </td>
                  <td className="px-3.5 py-2 font-mono text-[11px] text-[#48686F]">
                    {j.completed_at ? new Date(j.completed_at).toLocaleString() : "—"}
                  </td>
                  <td className="px-3.5 py-2 font-mono text-[#102B32]">{j.datasets_processed}</td>
                  <td className="px-3.5 py-2 font-mono font-semibold text-emerald-700">
                    {j.total_rows_loaded.toLocaleString()}
                  </td>
                  <td className="px-3.5 py-2 font-mono text-rose-700">{j.total_rows_rejected}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Stage Audit Logs */}
      <div>
        <h4 className="mb-2 font-mono text-[11px] font-semibold uppercase tracking-wider text-[#0E6F7A]">
          Stage Audit Trail (processing_audit_logs)
        </h4>
        <div className="overflow-x-auto rounded-lg border border-[#D4E4E2] bg-white">
          <table className="w-full border-collapse text-left text-xs whitespace-nowrap">
            <thead>
              <tr className="border-b border-[#D4E4E2] bg-[#F5FAF9] font-mono text-[10px] font-semibold tracking-wider text-[#48686F] uppercase">
                <th className="px-3.5 py-2.5">Log ID</th>
                <th className="px-3.5 py-2.5">Job</th>
                <th className="px-3.5 py-2.5">Stage</th>
                <th className="px-3.5 py-2.5">Target Dataset</th>
                <th className="px-3.5 py-2.5">Records In</th>
                <th className="px-3.5 py-2.5">Records Out</th>
                <th className="px-3.5 py-2.5">Logged At</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E5F0EE]">
              {auditLogs.map((log) => (
                <tr key={log.id} className="transition hover:bg-[#F5FAF9]">
                  <td className="px-3.5 py-2 font-mono text-[#6B888E]">#{log.id}</td>
                  <td className="px-3.5 py-2 font-mono text-[11px] text-[#48686F]">
                    {log.ingestion_job_id.slice(0, 8)}…
                  </td>
                  <td className="px-3.5 py-2 font-mono text-[11px] font-semibold text-[#0E6F7A]">
                    {log.stage}
                  </td>
                  <td className="px-3.5 py-2 font-mono font-semibold text-[#102B32]">
                    {log.dataset_name}
                  </td>
                  <td className="px-3.5 py-2 font-mono text-[#48686F]">
                    {log.records_in.toLocaleString()}
                  </td>
                  <td className="px-3.5 py-2 font-mono font-semibold text-emerald-700">
                    {log.records_out.toLocaleString()}
                  </td>
                  <td className="px-3.5 py-2 font-mono text-[11px] text-[#6B888E]">
                    {new Date(log.created_at).toLocaleString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
