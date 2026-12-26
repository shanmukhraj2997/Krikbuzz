"use client";

import React, { useMemo } from "react";
import {
  Bar,
  BarChart,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { BarChart3 } from "lucide-react";
import { Badge, Card } from "@/components/ui/primitives";
import type { BallEvent } from "@/types/cricket";

interface MomentumChartProps {
  balls: BallEvent[];
  currentInnings: number;
}

/** Editorial light-theme Runs Per Over Manhattan chart derived strictly from live deliveries. */
export function MomentumChart({ balls, currentInnings }: MomentumChartProps) {
  const overData = useMemo(() => {
    const byOver = new Map<number, { over: string; runs: number; wickets: number }>();
    for (const b of balls) {
      if (b.innings !== currentInnings) continue;
      const entry = byOver.get(b.over) ?? {
        over: `O${b.over}`,
        runs: 0,
        wickets: 0,
      };
      entry.runs += b.total_runs;
      if (b.is_wicket) entry.wickets += 1;
      byOver.set(b.over, entry);
    }
    return Array.from(byOver.entries())
      .sort((a, b) => a[0] - b[0])
      .slice(-12)
      .map(([, value]) => value);
  }, [balls, currentInnings]);

  return (
    <Card className="p-5">
      <div className="flex items-center justify-between gap-2 mb-4">
        <div className="flex items-center gap-2">
          <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-kb-mint text-kb-emerald">
            <BarChart3 className="h-4 w-4" />
          </div>
          <div>
            <h3 className="font-display text-sm font-bold text-kb-text leading-tight">
              Runs Per Over
            </h3>
            <p className="text-[11px] text-kb-muted">
              Green steady · Gold 11+ runs · Red wicket over
            </p>
          </div>
        </div>
        <Badge variant="neutral" className="font-mono">
          Inn {currentInnings}
        </Badge>
      </div>

      {overData.length === 0 ? (
        <div className="h-36 flex items-center justify-center rounded-xl border border-dashed border-kb-border bg-kb-bg text-xs text-kb-muted">
          Chart populates live as overs are bowled
        </div>
      ) : (
        <div className="h-40 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={overData} margin={{ top: 6, right: 6, left: -24, bottom: 0 }}>
              <XAxis
                dataKey="over"
                tick={{ fill: "#718078", fontSize: 11, fontWeight: 500 }}
                axisLine={{ stroke: "#E5EDE7" }}
                tickLine={false}
              />
              <YAxis
                allowDecimals={false}
                tick={{ fill: "#718078", fontSize: 11 }}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip
                cursor={{ fill: "rgba(232,245,237,0.7)" }}
                contentStyle={{
                  backgroundColor: "#FFFFFF",
                  border: "1px solid #E5EDE7",
                  borderRadius: "12px",
                  boxShadow: "0 10px 24px -10px rgba(22,75,53,0.18)",
                  fontSize: "12px",
                  color: "#192B20",
                }}
                formatter={(value: unknown, _name, item) => {
                  const wk = item?.payload?.wickets ?? 0;
                  return [`${value} runs${wk ? ` · ${wk}W` : ""}`, "Over Total"];
                }}
              />
              <Bar dataKey="runs" radius={[7, 7, 0, 0]} maxBarSize={30}>
                {overData.map((d, idx) => (
                  <Cell
                    key={`cell-${idx}`}
                    fill={
                      d.wickets > 0
                        ? "#D9534F"
                        : d.runs >= 11
                        ? "#C7A45B"
                        : "#087A50"
                    }
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </Card>
  );
}
