"use client";

import { useEffect, useState } from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { getDashboardAnalytics, type AnalyticsDashboard } from "@/lib/api-client";

const COLORS = ["#78a9ce", "#a89acb", "#eea17f", "#6eaa9d", "#d3ad64", "#a7bdc9"];

export function AnalyticsDashboardView() {
  const [days, setDays] = useState(365);
  const [aggregation, setAggregation] = useState<"day" | "week" | "month">("month");
  const [workloadName, setWorkloadName] = useState("");
  const [providerId, setProviderId] = useState("");
  const [data, setData] = useState<AnalyticsDashboard>();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    getDashboardAnalytics({
      days,
      aggregation,
      workloadName: workloadName || undefined,
      providerId: providerId || undefined,
    })
      .then((result) => { if (active) setData(result); })
      .catch((cause: unknown) => { if (active) setError(cause instanceof Error ? cause.message : "Could not load analytics"); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [aggregation, days, providerId, workloadName]);

  function update<T>(setter: (value: T) => void, value: T) {
    setLoading(true);
    setError("");
    setter(value);
  }

  const providers = [...new Set(data?.snapshots.map((item) => item.provider_id) ?? [])].sort();
  const workloads = [...new Set(data?.snapshots.map((item) => item.workload_name) ?? [])].sort();
  const formatUSD = (value: unknown) => `$${Number(value ?? 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  const trend = (data?.trend ?? []).map((item) => ({
    ...item,
    date: new Date(`${item.bucket_start}T00:00:00Z`).toLocaleDateString(),
    baseline: Number(item.baseline_monthly_usd),
    optimized: Number(item.optimized_monthly_usd),
    savings: Number(item.monthly_savings_usd),
  }));

  function distribution(title: string, items: AnalyticsDashboard["provider_distribution"]) {
    const chartData = items.map((item) => ({
      ...item,
      baseline_monthly_usd: Number(item.baseline_monthly_usd),
    }));
    return <section className="rounded-xl border bg-card p-5" aria-label={title}><h2 className="font-semibold">{title}</h2>{items.length === 0 ? <p className="mt-3 text-sm text-muted-foreground">No saved data in this range.</p> : <div className="mt-3 grid items-center gap-3 sm:grid-cols-[minmax(140px,1fr)_1fr]"><div className="h-48" role="img" aria-label={`${title} by monthly baseline estimate`}><ResponsiveContainer width="100%" height="100%"><PieChart><Pie data={chartData} dataKey="baseline_monthly_usd" nameKey="label" innerRadius={48} outerRadius={75} paddingAngle={2}>{items.map((item, index) => <Cell key={item.label} fill={COLORS[index % COLORS.length]} />)}</Pie><Tooltip formatter={(value) => formatUSD(value)} /></PieChart></ResponsiveContainer></div><ul className="grid gap-2 text-xs">{items.map((item, index) => <li key={item.label} className="flex items-center justify-between gap-3"><span className="flex items-center gap-2"><i className="size-2.5 rounded-full" style={{ backgroundColor: COLORS[index % COLORS.length] }} />{item.label}</span><span className="text-right">{formatUSD(item.baseline_monthly_usd)} · {item.share_percentage}%</span></li>)}</ul></div>}</section>;
  }

  return <main className="mx-auto min-h-screen max-w-6xl px-5 py-10 sm:px-8">
    <p className="text-sm text-muted-foreground">Saved calculation history</p>
    <h1 className="mt-1 text-3xl font-semibold">Analytics</h1>
    <p className="mt-2 max-w-3xl text-sm text-muted-foreground">These are dated Lecortar estimates and saved report scenarios. They are not provider-reported billing or actual spend.</p>
    <div className="mt-6 flex flex-wrap gap-3">
      <label className="grid gap-1 text-xs">Date range<select value={days} onChange={(event) => update(setDays, Number(event.target.value))} className="rounded-md border bg-background px-2 py-1.5"><option value={30}>30 days</option><option value={90}>90 days</option><option value={365}>12 months</option><option value={1825}>5 years</option></select></label>
      <label className="grid gap-1 text-xs">Aggregation<select value={aggregation} onChange={(event) => update(setAggregation, event.target.value as typeof aggregation)} className="rounded-md border bg-background px-2 py-1.5"><option value="day">Daily</option><option value="week">Weekly</option><option value="month">Monthly</option></select></label>
      <label className="grid gap-1 text-xs">Provider<select value={providerId} onChange={(event) => update(setProviderId, event.target.value)} className="rounded-md border bg-background px-2 py-1.5"><option value="">All providers</option>{providers.map((provider) => <option key={provider} value={provider}>{provider}</option>)}</select></label>
      <label className="grid gap-1 text-xs">Workload<select value={workloadName} onChange={(event) => update(setWorkloadName, event.target.value)} className="max-w-56 rounded-md border bg-background px-2 py-1.5"><option value="">All workloads</option>{workloads.map((name) => <option key={name} value={name}>{name}</option>)}</select></label>
    </div>
    {error && <p role="alert" className="mt-5 rounded-lg border border-destructive p-3 text-sm text-destructive">{error}</p>}
    {loading ? <p role="status" className="mt-8 text-sm text-muted-foreground">Loading analytics…</p> : data && <>
      <section className="mt-7 grid gap-3 sm:grid-cols-2 lg:grid-cols-4"><article className="rounded-xl border bg-card p-4"><p className="text-xs text-muted-foreground">Baseline monthly estimate</p><p className="mt-1 text-2xl font-semibold">{formatUSD(data.baseline_monthly_usd)}</p></article><article className="rounded-xl border bg-card p-4"><p className="text-xs text-muted-foreground">Optimized monthly estimate</p><p className="mt-1 text-2xl font-semibold">{formatUSD(data.optimized_monthly_usd)}</p></article><article className="rounded-xl border bg-card p-4"><p className="text-xs text-muted-foreground">Monthly modeled savings</p><p className="mt-1 text-2xl font-semibold">{formatUSD(data.monthly_savings_usd)}</p></article><article className="rounded-xl border bg-card p-4"><p className="text-xs text-muted-foreground">Annualized modeled savings</p><p className="mt-1 text-2xl font-semibold">{formatUSD(data.annual_savings_usd)}</p></article></section>
      <section className="mt-5 rounded-xl border bg-card p-5"><h2 className="font-semibold">Baseline and optimized estimate trend</h2><p className="mt-1 text-xs text-muted-foreground">Each point aggregates the latest saved snapshot per workload in that time bucket.</p>{trend.length === 0 ? <p className="mt-4 text-sm text-muted-foreground">Save an estimate or report to begin a dated trend.</p> : <div className="mt-4 h-72" role="img" aria-label="Baseline, optimized and savings trends from saved snapshots"><ResponsiveContainer width="100%" height="100%"><AreaChart data={trend}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="date" /><YAxis width={75} tickFormatter={(value: number) => formatUSD(value)} /><Tooltip formatter={(value) => formatUSD(value)} /><Legend /><Area dataKey="baseline" name="Baseline estimate" stroke="#78a9ce" fill="#78a9ce" fillOpacity={0.14} /><Area dataKey="optimized" name="Optimized estimate" stroke="#a89acb" fill="#a89acb" fillOpacity={0.16} /><Area dataKey="savings" name="Modeled savings" stroke="#eea17f" fill="#eea17f" fillOpacity={0.18} /></AreaChart></ResponsiveContainer></div>}</section>
      <div className="mt-5 grid gap-4 lg:grid-cols-3">{distribution("Spending by provider", data.provider_distribution)}{distribution("Spending by model", data.model_distribution)}{distribution("Spending by workload", data.workload_distribution)}</div>
      <section className="mt-5 rounded-xl border bg-card p-5"><h2 className="font-semibold">Calculation snapshots</h2>{data.snapshots.length === 0 ? <p className="mt-3 text-sm text-muted-foreground">No saved estimates or reports match these filters.</p> : <ul className="mt-3 divide-y">{data.snapshots.slice().reverse().map((item) => <li key={item.snapshot_id} className="grid gap-1 py-3 text-sm sm:grid-cols-[1fr_auto_auto]"><span><strong>{item.workload_name}</strong> · {item.provider_id}/{item.model_id} · {item.source}</span><span>{formatUSD(item.baseline_monthly_usd)} baseline</span><span>{formatUSD(item.monthly_savings_usd)} savings</span></li>)}</ul>}</section>
    </>}
  </main>;
}
