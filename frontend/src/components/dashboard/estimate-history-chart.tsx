"use client";

import { useEffect, useState } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { getEstimateAnalytics, type EstimateAnalyticsPoint, type Workload } from "@/lib/api-client";

export function EstimateHistoryChart({ workloads }: { workloads: Workload[] }) {
  const [days, setDays] = useState(90);
  const [workloadId, setWorkloadId] = useState("");
  const [points, setPoints] = useState<EstimateAnalyticsPoint[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    getEstimateAnalytics(days, workloadId ? Number(workloadId) : undefined)
      .then((result) => { if (active) setPoints(result); })
      .catch((cause: unknown) => {
        if (active) setError(cause instanceof Error ? cause.message : "Could not load estimate history");
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [days, workloadId]);

  const chartData = points.map((point) => ({
    ...point,
    date: new Date(point.created_at).toLocaleDateString(),
    estimated_monthly_usd: Number(point.estimated_monthly_usd),
  }));

  return (
    <section className="rounded-xl border bg-card p-5" aria-labelledby="estimate-history-title">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div><h2 id="estimate-history-title" className="text-lg font-semibold">Estimate history</h2>
          <p className="mt-1 text-xs text-muted-foreground">Saved calculation snapshots, not provider-reported spend.</p></div>
        <div className="flex flex-wrap gap-2">
          <label className="grid gap-1 text-xs">Date range<select aria-label="Estimate history date range" className="rounded-md border bg-background px-2 py-1.5" value={days} onChange={(event) => { setLoading(true); setError(""); setDays(Number(event.target.value)); }}><option value={30}>30 days</option><option value={90}>90 days</option><option value={365}>12 months</option></select></label>
          <label className="grid gap-1 text-xs">Workload<select aria-label="Filter estimate history by workload" className="max-w-56 rounded-md border bg-background px-2 py-1.5" value={workloadId} onChange={(event) => { setLoading(true); setError(""); setWorkloadId(event.target.value); }}><option value="">All estimates</option>{workloads.map((workload) => <option key={workload.id} value={workload.id}>{workload.name}</option>)}</select></label>
        </div>
      </div>
      {loading ? <p role="status" className="mt-5 text-sm text-muted-foreground">Loading estimate history…</p>
        : error ? <p role="alert" className="mt-5 text-sm text-destructive">{error}</p>
          : chartData.length === 0 ? <p className="mt-5 rounded-lg bg-muted/50 p-5 text-sm text-muted-foreground">No estimate snapshots in this date range. Calculate an estimate to begin a history.</p>
            : <div className="mt-5 h-64" role="img" aria-label="Historical calculated monthly estimate values">
              <ResponsiveContainer width="100%" height="100%"><LineChart data={chartData} margin={{ top: 8, right: 12, left: 3, bottom: 3 }}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="date" tickLine={false} axisLine={false} /><YAxis width={70} tickFormatter={(value: number) => `$${value}`} /><Tooltip labelFormatter={(_, items) => items[0]?.payload?.workload_name ?? "Estimate"} formatter={(value) => [`$${Number(value).toFixed(2)}/month`, "Estimated cost"]} /><Line dataKey="estimated_monthly_usd" name="Estimated monthly cost" type="monotone" stroke="var(--color-chart-1)" strokeWidth={2} dot={{ r: 3 }} activeDot={{ r: 5 }} /></LineChart></ResponsiveContainer>
            </div>}
    </section>
  );
}
