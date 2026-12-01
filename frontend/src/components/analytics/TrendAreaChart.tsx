"use client";

import {
  Area,
  AreaChart,
  CartesianGrid,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { ThresholdReferenceLine } from "./TrendLineChart";

interface TrendAreaChartProps {
  data: Record<string, string | number | null>[];
  dataKey: string;
  name: string;
  color: string;
  xKey?: string;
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
  const item = payload[0];
  return (
    <div className="rounded-lg border border-[#D4E4E2] bg-white/95 px-3 py-2 text-xs text-[#102B32] shadow-lg">
      <div className="mb-1 font-mono text-[11px] font-medium text-[#48686F]">{label}</div>
      <div className="flex items-center gap-2">
        <span
          className="h-2 w-2 rounded-full"
          style={{ backgroundColor: item.color }}
        />
        <span className="text-[#48686F]">{item.name}:</span>
        <span className="font-mono font-semibold text-[#102B32]">
          {item.value !== null && item.value !== undefined
            ? `${item.value}${unit ? ` ${unit}` : ""}`
            : "—"}
        </span>
      </div>
    </div>
  );
}

export function TrendAreaChart({
  data,
  dataKey,
  name,
  color,
  xKey = "date",
  unit,
  referenceLines,
}: TrendAreaChartProps) {
  const gradientId = `gradient-${dataKey}`;

  return (
    <ResponsiveContainer width="100%" height="100%">
      <AreaChart data={data} margin={{ top: 12, right: 16, left: -10, bottom: 4 }}>
        <defs>
          <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
            <stop offset="5%" stopColor={color} stopOpacity={0.28} />
            <stop offset="95%" stopColor={color} stopOpacity={0.03} />
          </linearGradient>
        </defs>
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
        <Area
          type="monotone"
          dataKey={dataKey}
          name={name}
          stroke={color}
          strokeWidth={2.2}
          fillOpacity={1}
          fill={`url(#${gradientId})`}
          activeDot={{ r: 4.5, strokeWidth: 2, stroke: "#0E6F7A" }}
        />
      </AreaChart>
    </ResponsiveContainer>
  );
}
