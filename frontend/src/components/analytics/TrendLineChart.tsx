"use client";

import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

export interface LineSeriesConfig {
  dataKey: string;
  name: string;
  color: string;
}

export interface ThresholdReferenceLine {
  y: number;
  label: string;
  color?: string;
}

interface TrendLineChartProps {
  data: Record<string, string | number | null>[];
  xKey?: string;
  lines: LineSeriesConfig[];
  unit?: string;
  referenceLines?: ThresholdReferenceLine[];
}

interface CustomTooltipProps {
  active?: boolean;
  payload?: { name: string; value: number | string | null; color: string }[];
  label?: string;
  unit?: string;
}

function CustomTooltip({ active, payload, label, unit }: CustomTooltipProps) {
  if (!active || !payload || !payload.length) return null;
  return (
    <div className="rounded-lg border border-[#D4E4E2] bg-white/95 px-3 py-2 text-xs text-[#102B32] shadow-lg">
      <div className="mb-1 font-mono text-[11px] font-medium text-[#48686F]">{label}</div>
      <div className="space-y-1">
        {payload.map((item) => (
          <div key={item.name} className="flex items-center justify-between gap-4">
            <div className="flex items-center gap-1.5">
              <span
                className="h-2 w-2 rounded-full"
                style={{ backgroundColor: item.color }}
              />
              <span className="text-[#48686F]">{item.name}:</span>
            </div>
            <span className="font-mono font-semibold text-[#102B32]">
              {item.value !== null && item.value !== undefined
                ? `${item.value}${unit ? ` ${unit}` : ""}`
                : "—"}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

export function TrendLineChart({
  data,
  xKey = "date",
  lines,
  unit,
  referenceLines,
}: TrendLineChartProps) {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <LineChart data={data} margin={{ top: 12, right: 16, left: -10, bottom: 4 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#E5F0EE" vertical={false} />
        <XAxis
          dataKey={xKey}
          tick={{ fontSize: 11, fill: "#48686F" }}
          tickLine={false}
          tickMargin={6}
          axisLine={{ stroke: "#D4E4E2" }}
          tickFormatter={(v: string) => (v && v.length >= 10 ? v.slice(5) : v)}
        />
        <YAxis
          tick={{ fontSize: 11, fill: "#48686F" }}
          tickLine={false}
          axisLine={false}
          width={42}
        />
        <Tooltip content={<CustomTooltip unit={unit} />} />
        <Legend
          wrapperStyle={{ fontSize: 11, paddingTop: 8, color: "#102B32" }}
          iconType="circle"
          iconSize={8}
        />
        {referenceLines?.map((rl) => (
          <ReferenceLine
            key={rl.label}
            y={rl.y}
            ifOverflow="extendDomain"
            stroke={rl.color ?? "#F59E0B"}
            strokeDasharray="4 4"
            strokeWidth={1.3}
            label={{
              value: rl.label,
              position: "insideTopRight",
              fontSize: 10,
              fill: rl.color ?? "#B45309",
            }}
          />
        ))}
        {lines.map((line) => (
          <Line
            key={line.dataKey}
            type="monotone"
            dataKey={line.dataKey}
            name={line.name}
            stroke={line.color}
            strokeWidth={2.2}
            dot={false}
            activeDot={{ r: 4.5, strokeWidth: 2, stroke: "#0E6F7A" }}
            connectNulls
          />
        ))}
      </LineChart>
    </ResponsiveContainer>
  );
}
