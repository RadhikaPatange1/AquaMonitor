"use client";

import {
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
} from "recharts";

// Environmental Intelligence palette (Emerald, Deep Teal, Teal, Aqua, Amber, Critical, Slate)
const PALETTE = [
  "#059669", // Healthy green
  "#0E6F7A", // Deep teal
  "#14B8A6", // Teal
  "#38BDF8", // Aqua
  "#F59E0B", // Amber
  "#DC2626", // Semantic red
  "#64748B", // Slate
];

interface DistributionPieChartProps {
  data: { name: string; value: number }[];
}

interface CustomTooltipProps {
  active?: boolean;
  payload?: { name: string; value: number }[];
}

function CustomTooltip({ active, payload }: CustomTooltipProps) {
  if (!active || !payload || !payload.length) return null;
  const item = payload[0];
  return (
    <div className="rounded-lg border border-[#D4E4E2] bg-white/95 px-3 py-2 text-xs text-[#102B32] shadow-lg">
      <div className="flex items-center gap-2">
        <span className="text-[#48686F]">{item.name}:</span>
        <span className="font-mono font-bold text-[#102B32]">
          {item.value.toLocaleString()}
        </span>
      </div>
    </div>
  );
}

export function DistributionPieChart({ data }: DistributionPieChartProps) {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <PieChart>
        <Pie
          data={data}
          dataKey="value"
          nameKey="name"
          cx="50%"
          cy="48%"
          innerRadius={48}
          outerRadius={74}
          paddingAngle={3}
          stroke="#FFFFFF"
          strokeWidth={2}
        >
          {data.map((entry, idx) => (
            <Cell key={entry.name} fill={PALETTE[idx % PALETTE.length]} />
          ))}
        </Pie>
        <Tooltip content={<CustomTooltip />} />
        <Legend
          wrapperStyle={{ fontSize: 11, paddingTop: 8, color: "#102B32" }}
          iconType="circle"
          iconSize={8}
        />
      </PieChart>
    </ResponsiveContainer>
  );
}
