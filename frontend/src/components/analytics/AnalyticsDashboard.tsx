"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  FilterControlSurface,
  IndustrialHeroBanner,
  SectionHeader,
} from "../ui/LayoutPrimitives";
import { ChartCard } from "./ChartCard";
import { DistributionPieChart } from "./DistributionPieChart";
import { KpiCard } from "./KpiCard";
import { SimpleBarChart } from "./SimpleBarChart";
import { TrendAreaChart } from "./TrendAreaChart";
import { TrendLineChart } from "./TrendLineChart";
import type {
  ChemicalConsumptionResponse,
  DataQualityResponse,
  EquipmentAlarmsResponse,
  OverviewResponse,
  ProcessCorrelationResponse,
  SensorAnalyticsResponse,
  WaterQualityTrendsResponse,
} from "./types";

const PARAMETERS = [
  "ALL",
  "Turbidity",
  "pH",
  "Chlorine residual",
  "Temperature",
  "Flow rate",
];

export function AnalyticsDashboard() {
  const [startDate, setStartDate] = useState("2026-09-01");
  const [endDate, setEndDate] = useState("2026-09-30");
  const [parameter, setParameter] = useState("ALL");

  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [trends, setTrends] = useState<WaterQualityTrendsResponse | null>(null);
  const [sensors, setSensors] = useState<SensorAnalyticsResponse | null>(null);
  const [chemicals, setChemicals] = useState<ChemicalConsumptionResponse | null>(null);
  const [alarms, setAlarms] = useState<EquipmentAlarmsResponse | null>(null);
  const [quality, setQuality] = useState<DataQualityResponse | null>(null);
  const [correlation, setCorrelation] = useState<ProcessCorrelationResponse | null>(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const buildQuery = useCallback(
    (includeParam: boolean) => {
      const params = new URLSearchParams();
      if (startDate) params.set("start_date", startDate);
      if (endDate) params.set("end_date", endDate);
      if (includeParam && parameter !== "ALL") params.set("parameter", parameter);
      const qs = params.toString();
      return qs ? `?${qs}` : "";
    },
    [startDate, endDate, parameter]
  );

  const fetchAll = useCallback(async () => {
    const qParam = buildQuery(true);
    const qDate = buildQuery(false);
    const [ovR, trR, snR, chR, alR, dqR, coR] = await Promise.all([
      fetch(`/api/analytics/overview${qParam}`, { cache: "no-store" }),
      fetch(`/api/analytics/water-quality-trends${qParam}`, { cache: "no-store" }),
      fetch(`/api/analytics/sensors${qParam}`, { cache: "no-store" }),
      fetch(`/api/analytics/chemical-consumption${qDate}`, { cache: "no-store" }),
      fetch(`/api/analytics/equipment-alarms${qDate}`, { cache: "no-store" }),
      fetch("/api/analytics/data-quality", { cache: "no-store" }),
      fetch(`/api/analytics/process-correlation${qDate}`, { cache: "no-store" }),
    ]);

    if (!ovR.ok) {
      const errBody = await ovR.json().catch(() => ({}));
      throw new Error(errBody.detail ?? `Analytics API returned HTTP ${ovR.status}`);
    }

    return {
      overview: (await ovR.json()) as OverviewResponse,
      trends: (await trR.json()) as WaterQualityTrendsResponse,
      sensors: (await snR.json()) as SensorAnalyticsResponse,
      chemicals: (await chR.json()) as ChemicalConsumptionResponse,
      alarms: (await alR.json()) as EquipmentAlarmsResponse,
      quality: (await dqR.json()) as DataQualityResponse,
      correlation: (await coR.json()) as ProcessCorrelationResponse,
    };
  }, [buildQuery]);

  useEffect(() => {
    let active = true;
    fetchAll()
      .then((data) => {
        if (!active) return;
        setOverview(data.overview);
        setTrends(data.trends);
        setSensors(data.sensors);
        setChemicals(data.chemicals);
        setAlarms(data.alarms);
        setQuality(data.quality);
        setCorrelation(data.correlation);
        setError(null);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Failed to load analytics");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [fetchAll]);

  const handleRefresh = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchAll();
      setOverview(data.overview);
      setTrends(data.trends);
      setSensors(data.sensors);
      setChemicals(data.chemicals);
      setAlarms(data.alarms);
      setQuality(data.quality);
      setCorrelation(data.correlation);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to refresh analytics");
    } finally {
      setLoading(false);
    }
  };

  const findAvg = (param: string, unit: string) =>
    overview?.averages_by_parameter_unit.find(
      (a) => a.parameter === param && a.unit === unit
    );

  const turbNtu = findAvg("Turbidity", "NTU");
  const turbFnu = findAvg("Turbidity", "FNU");
  const phAvg = findAvg("pH", "pH");
  const chlorineAvg = findAvg("Chlorine residual", "mg/L");
  const tempAvg = findAvg("Temperature", "C");
  const flowAvg = findAvg("Flow rate", "m3/h");

  // Merge NTU and FNU daily series by date without averaging them together
  const turbidityMerged = useMemo(() => {
    const map = new Map<string, { date: string; ntu: number | null; fnu: number | null }>();
    for (const pt of trends?.series.turbidity_ntu ?? []) {
      map.set(pt.date, { date: pt.date, ntu: pt.avg, fnu: null });
    }
    for (const pt of trends?.series.turbidity_fnu ?? []) {
      const existing = map.get(pt.date) ?? { date: pt.date, ntu: null, fnu: null };
      existing.fnu = pt.avg;
      map.set(pt.date, existing);
    }
    return Array.from(map.values()).sort((a, b) => a.date.localeCompare(b.date));
  }, [trends]);

  const chemKgData = useMemo(
    () =>
      (chemicals?.by_chemical_unit ?? [])
        .filter((c) => c.unit === "kg")
        .map((c) => ({
          name: c.chemical_name.replace(" (Alum)", "").split(" ")[0],
          total_quantity: c.total_quantity,
        })),
    [chemicals]
  );

  const chemLData = useMemo(
    () =>
      (chemicals?.by_chemical_unit ?? [])
        .filter((c) => c.unit === "L")
        .map((c) => ({
          name: c.chemical_name.replace(" (Alum)", "").split(" ")[0],
          total_quantity: c.total_quantity,
        })),
    [chemicals]
  );

  return (
    <div className="space-y-7">
      {/* A. Environmental Intelligence Hero */}
      <IndustrialHeroBanner
        eyebrow="WTP-01 · Sector 4 · 45.0 MLD Design Capacity"
        title="Water Quality Analytics"
        imageSrc="/images/wtp-hero.jpg"
        imageAlt="Water treatment filtration tanks and distribution pipelines"
        description={`Reporting window: ${startDate || "All"} to ${endDate || "All"} · Active parameter scope: ${
          overview?.active_parameter_filter ?? parameter
        } · Last synchronized: ${
          overview?.last_updated
            ? new Date(overview.last_updated).toLocaleString()
            : "Awaiting execution"
        }`}
      />

      {/* Filter & Control Surface */}
      <FilterControlSurface>
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex flex-wrap items-center gap-2 text-xs text-[#48686F]">
            <span className="font-mono text-[11px] font-semibold uppercase tracking-wider text-[#0E6F7A]">
              Scope Controls
            </span>
            <span className="text-[#D4E4E2]">|</span>
            <span>
              Canonical records:{" "}
              <strong className="font-mono text-[#102B32]">
                {overview?.completeness.total_canonical_records?.toLocaleString() ?? "—"}
              </strong>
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
                onChange={(e) => setStartDate(e.target.value)}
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
                onChange={(e) => setEndDate(e.target.value)}
                className="bg-transparent font-mono font-medium text-[#102B32] outline-none"
              />
            </div>

            <div className="flex items-center gap-1.5 rounded-lg border border-[#D4E4E2] bg-[#F5FAF9] px-3 py-1.5 text-xs">
              <span className="font-mono text-[11px] font-semibold text-[#48686F] uppercase">
                Parameter:
              </span>
              <select
                value={parameter}
                onChange={(e) => setParameter(e.target.value)}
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
              onClick={() => void handleRefresh()}
              disabled={loading}
              className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg bg-[#0E6F7A] px-4 py-2 text-xs font-semibold text-white shadow-xs transition hover:bg-[#0A5861] disabled:opacity-50"
            >
              <svg
                className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`}
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
              >
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
              </svg>
              {loading ? "Updating..." : "Refresh Analytics"}
            </button>
          </div>
        </div>
      </FilterControlSurface>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs font-medium text-rose-700">
          <span>{error}</span>
        </div>
      )}

      {/* B. Critical Process Indicators */}
      <section className="space-y-3.5">
        <SectionHeader
          title="Critical Process Indicators"
          subtitle="PostgreSQL-aggregated telemetry & completeness across active scope"
          right={
            <span className="font-mono text-[11px] text-[#48686F]">
              Active Scope: <strong className="text-[#0E6F7A]">{overview?.active_parameter_filter ?? "ALL"}</strong>
            </span>
          }
        />

        <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4">
          <KpiCard
            title="Total Readings"
            value={(overview?.total_sensor_readings ?? 0).toLocaleString()}
            subtitle="Across all telemetry streams"
            statusBadge="Telemetry Active"
            loading={loading}
            accent="teal"
            icon={
              <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
              </svg>
            }
          />

          <KpiCard
            title="Turbidity (NTU)"
            value={turbNtu?.average !== null && turbNtu?.average !== undefined ? String(turbNtu.average) : "—"}
            unit="NTU"
            subtitle={turbNtu ? `${turbNtu.count.toLocaleString()} valid readings` : "No observations"}
            statusBadge="Nephelometric (90°)"
            loading={loading}
            accent="sky"
            icon={
              <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M12 2.69l5.66 5.66a8 8 0 11-11.31 0z" />
              </svg>
            }
          />

          <KpiCard
            title="Turbidity (FNU)"
            value={turbFnu?.average !== null && turbFnu?.average !== undefined ? String(turbFnu.average) : "—"}
            unit="FNU"
            subtitle={turbFnu ? `${turbFnu.count.toLocaleString()} valid readings` : "No observations"}
            statusBadge="Formazin Infrared"
            loading={loading}
            accent="teal"
            icon={
              <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M12 2.69l5.66 5.66a8 8 0 11-11.31 0z" />
              </svg>
            }
          />

          <KpiCard
            title="Mean pH Level"
            value={phAvg?.average !== null && phAvg?.average !== undefined ? String(phAvg.average) : "—"}
            unit="pH"
            subtitle={phAvg ? `Observed range: ${phAvg.min_value} – ${phAvg.max_value}` : "No observations"}
            statusBadge="Demo Target: 6.5–8.5"
            loading={loading}
            accent="emerald"
            icon={
              <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M19.428 15.428a2 2 0 00-1.022-.547l-2.387-.477a6 6 0 00-3.86.517l-.318.158a6 6 0 01-3.86.517L6.05 15.21a2 2 0 00-1.806.547M8 4h8l-1 1v5.172a2 2 0 00.586 1.414l5 5c1.26 1.26.367 3.414-1.415 3.414H4.828c-1.782 0-2.674-2.154-1.414-3.414l5-5A2 2 0 009 10.172V5L8 4z" />
              </svg>
            }
          />

          {chlorineAvg && (
            <KpiCard
              title="Chlorine Residual"
              value={chlorineAvg.average !== null && chlorineAvg.average !== undefined ? String(chlorineAvg.average) : "—"}
              unit="mg/L"
              subtitle={`${chlorineAvg.count.toLocaleString()} valid readings (${chlorineAvg.min_value}–${chlorineAvg.max_value})`}
              statusBadge="Demo Target: 0.2–4.0"
              loading={loading}
              accent="teal"
              icon={
                <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z" />
                </svg>
              }
            />
          )}

          <KpiCard
            title="Temp & Flow Rate"
            value={
              tempAvg?.average !== undefined && tempAvg?.average !== null
                ? `${tempAvg.average}°C`
                : "—"
            }
            subtitle={
              flowAvg?.average !== undefined && flowAvg?.average !== null
                ? `Intake flow: ${flowAvg.average} m³/h`
                : "Normalized UTC readings"
            }
            statusBadge="Process Baseline"
            loading={loading}
            accent="sky"
            icon={
              <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M13 10V3L4 14h7v7l9-11h-7z" />
              </svg>
            }
          />

          <KpiCard
            title="Data Completeness"
            value={
              overview?.completeness.primary_value_completeness_pct != null
                ? `${overview.completeness.primary_value_completeness_pct}%`
                : "—"
            }
            subtitle={
              overview?.completeness.cell_level_completeness_pct != null
                ? `Cell-level integrity: ${overview.completeness.cell_level_completeness_pct}%`
                : "Run pipeline first"
            }
            statusBadge="Audit Verified"
            loading={loading}
            accent="emerald"
            icon={
              <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
              </svg>
            }
          />
        </div>
      </section>

      {/* D. Process Water Quality Trends */}
      <section className="space-y-3.5">
        <SectionHeader
          title="Process Water Quality Trends"
          subtitle="Daily aggregations of optical turbidity, pH, chlorine residual, temperature, and hydraulic flow rate"
        />

        <div className="grid gap-5 lg:grid-cols-2">
          <ChartCard
            title="Turbidity Variation (NTU vs FNU)"
            subtitle="Plotted as distinct series; non-statutory demo limit <= 1.0 NTU/FNU"
            badge="Separate Optics"
            loading={loading}
            empty={turbidityMerged.length === 0}
          >
            <TrendLineChart
              data={turbidityMerged}
              lines={[
                { dataKey: "ntu", name: "Turbidity (NTU)", color: "#0E6F7A" },
                { dataKey: "fnu", name: "Turbidity (FNU)", color: "#14B8A6" },
              ]}
              referenceLines={[{ y: 1.0, label: "Demo Limit <= 1.0", color: "#F59E0B" }]}
            />
          </ChartCard>

          <ChartCard
            title="Daily Mean pH Profile"
            subtitle="Non-statutory demonstration limit: 6.5–8.5 pH"
            badge="Demo Limit 6.5–8.5"
            loading={loading}
            empty={(trends?.series.ph.length ?? 0) === 0}
          >
            <TrendLineChart
              data={(trends?.series.ph ?? []) as unknown as Record<string, string | number | null>[]}
              lines={[{ dataKey: "avg", name: "Daily Mean pH", color: "#059669" }]}
              unit="pH"
              referenceLines={[
                { y: 6.5, label: "Min 6.5 (Demo)", color: "#F59E0B" },
                { y: 8.5, label: "Max 8.5 (Demo)", color: "#F59E0B" },
              ]}
            />
          </ChartCard>

          {(trends?.series.chlorine_residual.length ?? 0) > 0 && (
            <ChartCard
              title="Chlorine Residual Profile"
              subtitle="Non-statutory demonstration limit: 0.2–4.0 mg/L"
              badge="Disinfection (mg/L)"
              loading={loading}
              empty={(trends?.series.chlorine_residual.length ?? 0) === 0}
            >
              <TrendAreaChart
                data={(trends?.series.chlorine_residual ?? []) as unknown as Record<string, string | number | null>[]}
                dataKey="avg"
                name="Chlorine Residual"
                color="#0E6F7A"
                unit="mg/L"
                referenceLines={[
                  { y: 0.2, label: "Min 0.2 mg/L (Demo)", color: "#F59E0B" },
                  { y: 4.0, label: "Max 4.0 mg/L (Demo)", color: "#F59E0B" },
                ]}
              />
            </ChartCard>
          )}

          <ChartCard
            title="Process Temperature Profile"
            subtitle="Harmonized to Celsius (°C); non-statutory demo limit: 5.0–35.0 °C"
            badge="Thermal Profile"
            loading={loading}
            empty={(trends?.series.temperature.length ?? 0) === 0}
          >
            <TrendAreaChart
              data={(trends?.series.temperature ?? []) as unknown as Record<string, string | number | null>[]}
              dataKey="avg"
              name="Process Temperature"
              color="#0284C7"
              unit="°C"
              referenceLines={[
                { y: 5.0, label: "Min 5°C (Demo)", color: "#F59E0B" },
                { y: 35.0, label: "Max 35°C (Demo)", color: "#F59E0B" },
              ]}
            />
          </ChartCard>

          <ChartCard
            title="Intake Flow Rate Profile"
            subtitle="Normalized to m³/h; non-statutory demo limit: 500–3500 m³/h"
            badge="Hydraulic Capacity"
            loading={loading}
            empty={(trends?.series.flow_rate.length ?? 0) === 0}
          >
            <TrendAreaChart
              data={(trends?.series.flow_rate ?? []) as unknown as Record<string, string | number | null>[]}
              dataKey="avg"
              name="Intake Flow Rate"
              color="#14B8A6"
              unit="m³/h"
              referenceLines={[
                { y: 500, label: "Min 500 m³/h (Demo)", color: "#F59E0B" },
                { y: 3500, label: "Max 3500 m³/h (Demo)", color: "#F59E0B" },
              ]}
            />
          </ChartCard>
        </div>
      </section>

      {/* Sensor & Chemical Analytics */}
      <section className="space-y-3.5">
        <SectionHeader
          title="Sensor Performance & Chemical Consumption"
          subtitle="Instrument telemetry completeness and unit-isolated chemical dosing"
        />

        <div className="grid gap-5 lg:grid-cols-2">
          <ChartCard
            title="Sensor Data Availability Breakdown"
            subtitle="Valid versus missing or invalid readings per installed instrument"
            badge="Instrument Health"
            loading={loading}
            empty={(sensors?.sensors.length ?? 0) === 0}
          >
            <SimpleBarChart
              data={(sensors?.sensors ?? []) as unknown as Record<string, string | number | null>[]}
              xKey="sensor_id"
              bars={[
                { dataKey: "valid_readings", name: "Valid Readings", color: "#14B8A6" },
                { dataKey: "missing_count", name: "Missing", color: "#F59E0B" },
                { dataKey: "invalid_count", name: "Invalid", color: "#DC2626" },
              ]}
            />
          </ChartCard>

          <ChartCard
            title="Measurement Parameter Distribution"
            subtitle="Distribution of valid observations across active monitoring sensors"
            badge="Telemetry Mix"
            loading={loading}
            empty={(sensors?.parameter_distribution.length ?? 0) === 0}
          >
            <DistributionPieChart
              data={(sensors?.parameter_distribution ?? []).map((p) => ({
                name: p.label,
                value: p.count,
              }))}
            />
          </ChartCard>

          <ChartCard
            title="Chemical Consumption — Mass (kg)"
            subtitle="Dosing quantities normalized to kilograms (g converted to kg)"
            badge="Mass Dosing"
            loading={loading}
            empty={chemKgData.length === 0}
          >
            <SimpleBarChart
              data={chemKgData}
              xKey="name"
              unit="kg"
              bars={[{ dataKey: "total_quantity", name: "Total Ingested (kg)", color: "#0E6F7A" }]}
            />
          </ChartCard>

          <ChartCard
            title="Chemical Consumption — Volume (L)"
            subtitle="Liquid dosing chemicals tracked in Litres (kept strictly distinct from kg)"
            badge="Liquid Volume"
            loading={loading}
            empty={chemLData.length === 0}
          >
            <SimpleBarChart
              data={chemLData}
              xKey="name"
              unit="L"
              bars={[{ dataKey: "total_quantity", name: "Total Ingested (L)", color: "#14B8A6" }]}
            />
          </ChartCard>
        </div>
      </section>

      {/* Equipment Alarms & Process Correlation */}
      <section className="space-y-3.5">
        <SectionHeader
          title="Equipment Events, Alarms & Co-occurrence Correlation"
          subtitle="Severity spectrum, lab sample alignment windows, and incident temporal co-occurrence"
        />

        <div className="grid gap-5 lg:grid-cols-3">
          <ChartCard
            title="Alarm Severity Breakdown"
            subtitle={`Total registered alarms: ${alarms?.total_alarms ?? 0}`}
            badge="Fault Spectrum"
            loading={loading}
            empty={(alarms?.severity_distribution.length ?? 0) === 0}
          >
            <DistributionPieChart
              data={(alarms?.severity_distribution ?? []).map((s) => ({
                name: s.severity,
                value: s.count,
              }))}
            />
          </ChartCard>

          <ChartCard
            title="Sensor-to-Lab Alignment"
            subtitle="Sample pairing within ±60-minute window"
            badge="Sample Matching"
            loading={loading}
            empty={(quality?.sensor_lab_alignment.length ?? 0) === 0}
          >
            <DistributionPieChart
              data={(quality?.sensor_lab_alignment ?? []).map((a) => ({
                name: a.status,
                value: a.count,
              }))}
            />
          </ChartCard>

          <ChartCard
            title="Process Incident Co-occurrence"
            subtitle="Temporal co-occurrence of alarms, maintenance, and threshold events"
            badge="Incident Rate"
            loading={loading}
            empty={(correlation?.daily_correlation.length ?? 0) === 0}
          >
            <TrendLineChart
              data={(correlation?.daily_correlation ?? []) as unknown as Record<string, string | number | null>[]}
              lines={[
                { dataKey: "alarms_count", name: "Equipment Alarms", color: "#DC2626" },
                { dataKey: "maintenance_count", name: "Maintenance Logs", color: "#0284C7" },
                { dataKey: "threshold_breaches", name: "Threshold Breaches", color: "#F59E0B" },
              ]}
            />
          </ChartCard>
        </div>

        {/* Equipment Correlation Table */}
        {(correlation?.equipment_correlation.length ?? 0) > 0 && (
          <div className="overflow-hidden rounded-xl border border-[#D4E4E2] bg-white shadow-[0_1px_3px_rgba(16,43,50,0.05)]">
            <div className="flex flex-col gap-1 border-b border-[#D4E4E2] bg-[#F5FAF9] p-4 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h4 className="text-xs font-semibold uppercase tracking-wider text-[#102B32]">
                  Equipment Alarm &amp; Maintenance Co-occurrence
                </h4>
                <p className="text-[11px] text-[#48686F]">
                  {correlation?.methodology_note}
                </p>
              </div>
              <span className="font-mono text-[11px] font-semibold uppercase tracking-wider text-[#0E6F7A]">
                {correlation?.equipment_correlation.length} Assets Tracked
              </span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-[#D4E4E2] bg-[#F5FAF9]/70 text-[11px] font-semibold tracking-wider text-[#48686F] uppercase">
                    <th className="px-4 py-3">Equipment ID</th>
                    <th className="px-4 py-3">Total Alarms</th>
                    <th className="px-4 py-3">High / Critical</th>
                    <th className="px-4 py-3">Maintenance Interventions</th>
                    <th className="px-4 py-3">Asset State</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E5F0EE]">
                  {correlation?.equipment_correlation.map((eq) => (
                    <tr key={eq.equipment_id} className="transition-colors hover:bg-[#E0F9FF]/35">
                      <td className="px-4 py-3 font-mono font-semibold text-[#102B32]">
                        {eq.equipment_id}
                      </td>
                      <td className="px-4 py-3 font-mono font-medium text-[#48686F]">
                        {eq.alarm_count}
                      </td>
                      <td className="px-4 py-3">
                        <span className="inline-flex items-center gap-1.5 font-mono font-semibold text-rose-600">
                          {eq.high_critical_alarms > 0 && (
                            <span className="h-1.5 w-1.5 rounded-full bg-rose-600" />
                          )}
                          {eq.high_critical_alarms}
                        </span>
                      </td>
                      <td className="px-4 py-3 font-mono font-medium text-[#0E6F7A]">
                        {eq.maintenance_count}
                      </td>
                      <td className="px-4 py-3">
                        <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#48686F]">
                          Monitored
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
