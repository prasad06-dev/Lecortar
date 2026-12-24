"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { getPublicReport, type PublicReport } from "@/lib/api-client";

export function PublicReportView({ token }: { token: string }) {
  const [data, setData] = useState<PublicReport>();
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    getPublicReport(token)
      .then((value) => { if (active) setData(value); })
      .catch((cause: unknown) => { if (active) setError(cause instanceof Error ? cause.message : "Report is unavailable"); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [token]);

  if (loading) return <main className="mx-auto max-w-5xl px-5 py-12" role="status">Loading shared report…</main>;
  if (error || !data) return <main className="mx-auto max-w-3xl px-5 py-12"><h1 className="text-2xl font-semibold">Report unavailable</h1><p role="alert" className="mt-2 text-muted-foreground">{error || "This report may have expired or the link may be incorrect."}</p><Link href="/" className="mt-5 inline-block underline">Return to Lecortar</Link></main>;

  const { workload, recommendations, optimization } = data.report;
  const workloadLines = [...(data.report.workload_lines ?? [])].sort((a, b) => a.position - b.position);
  if (!workload || !recommendations || !optimization) {
    return <main className="mx-auto max-w-3xl px-5 py-12"><h1 className="text-2xl font-semibold">Report unavailable</h1><p role="alert" className="mt-2 text-muted-foreground">This report snapshot is incomplete.</p><Link href="/" className="mt-5 inline-block underline">Return to Lecortar</Link></main>;
  }
  const chart = [
    { name: "Baseline", cost: Number(optimization.baseline.monthly_total_usd) },
    { name: "Caching", cost: optimization.prompt_caching.available ? Number(optimization.prompt_caching.monthly_total_usd) : null },
    { name: "Batch", cost: optimization.batch_processing.available ? Number(optimization.batch_processing.monthly_total_usd) : null },
    { name: "Routing", cost: optimization.model_routing.available ? Number(optimization.model_routing.monthly_total_usd) : null },
    { name: "Combined", cost: optimization.combined.available ? Number(optimization.combined.monthly_total_usd) : null },
    ...(workloadLines.length > 1 ? [] : recommendations.recommendations)
      .filter((item) => item.model_id !== optimization.baseline_model_id || item.provider_id !== optimization.baseline_provider_id)
      .map((item) => ({ name: `Alternative · ${item.display_name}`, cost: Number(item.monthly_total_usd) })),
  ];

  return <main className="mx-auto min-h-screen max-w-5xl px-5 py-8 sm:px-8">
    <header className="flex items-center justify-between border-b pb-5"><Link href="/" className="font-semibold">Lecortar</Link><span className="text-xs text-muted-foreground">Read-only shared report</span></header>
    <h1 className="mt-8 text-3xl font-semibold">{workload.name}</h1>
    <p className="mt-2 text-sm text-muted-foreground">{workload.monthly_requests.toLocaleString()} monthly requests · {workload.avg_input_tokens.toLocaleString()} input and {workload.avg_output_tokens.toLocaleString()} output tokens per request</p>
    <div className="mt-5 grid gap-3 sm:grid-cols-3"><Metric label="Baseline monthly" value={optimization.baseline.monthly_total_usd} /><Metric label="Baseline annual" value={optimization.baseline.annual_total_usd} /><Metric label="Combined monthly savings" value={optimization.combined.available ? optimization.combined.monthly_savings_usd : null} /></div>
    <section className="mt-7 rounded-2xl border bg-card p-5"><h2 className="font-semibold">Projected costs</h2><div className="mt-4 h-72" role="img" aria-label="Monthly baseline and optimization costs"><ResponsiveContainer width="100%" height="100%"><BarChart data={chart}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="name" /><YAxis tickFormatter={(value: number) => `$${value}`} /><Tooltip formatter={(value) => value == null ? "Unavailable" : `$${Number(value).toFixed(2)}`} /><Bar dataKey="cost" name="Monthly cost" fill="var(--color-chart-2)" radius={[5, 5, 0, 0]} /></BarChart></ResponsiveContainer></div><p className="text-xs text-muted-foreground">Annual usage assumes the monthly workload repeats unchanged for 12 months. {optimization.capability_evidence}</p></section>
    {workloadLines.length > 1 ? <section className="mt-5 grid gap-4" aria-label="Workload results">{workloadLines.map((line) => <article key={line.id ?? line.position} className="rounded-2xl border bg-card p-5"><h2 className="font-semibold">{line.workload.name}</h2><p className="mt-1 text-xs text-muted-foreground">{line.workload.monthly_requests.toLocaleString()} monthly requests · {line.workload.provider_id}/{line.workload.model_id}</p><div className="mt-3 grid gap-3 sm:grid-cols-2"><Metric label="Line baseline monthly" value={line.optimization.baseline.monthly_total_usd} /><Metric label="Line optimized monthly" value={line.optimization.combined.available ? line.optimization.combined.monthly_total_usd : null} /></div><h3 className="mt-4 text-sm font-semibold">Top recommendations</h3><div className="mt-2 overflow-x-auto"><table className="w-full min-w-[620px] text-left text-sm"><thead className="border-b text-muted-foreground"><tr><th className="py-2 pr-4">Model</th><th className="py-2 pr-4">Provider</th><th className="py-2 pr-4">Monthly</th><th className="py-2 pr-4">Annual</th><th className="py-2">Reasoning and limitations</th></tr></thead><tbody>{line.recommendations.recommendations.map((item) => <tr key={`${item.provider_id}/${item.model_id}`} className="border-b align-top last:border-0"><th className="py-3 pr-4">{item.display_name}</th><td className="py-3 pr-4 capitalize">{item.provider_id}</td><td className="py-3 pr-4">${item.monthly_total_usd}</td><td className="py-3 pr-4">${item.annual_total_usd}</td><td className="py-3">{item.explanation}<p className="mt-1 text-xs text-muted-foreground">{item.capability_matches?.length ? `Verified capabilities: ${item.capability_matches.join(", ")}. ` : "Capability matches are unknown. "}{item.limitations.join(" ")}</p></td></tr>)}</tbody></table></div></article>)}</section> : <section className="mt-5 rounded-2xl border bg-card p-5"><h2 className="font-semibold">Recommendations</h2><p className="mt-1 text-xs text-muted-foreground">Deterministic recommendation order</p><div className="mt-3 overflow-x-auto"><table className="w-full min-w-[620px] text-left text-sm"><thead className="border-b text-muted-foreground"><tr><th className="py-2 pr-4">Model</th><th className="py-2 pr-4">Provider</th><th className="py-2 pr-4">Monthly</th><th className="py-2 pr-4">Annual</th><th className="py-2">Reasoning and limitations</th></tr></thead><tbody>{recommendations.recommendations.map((item) => <tr key={`${item.provider_id}/${item.model_id}`} className="border-b align-top last:border-0"><th className="py-3 pr-4">{item.display_name}</th><td className="py-3 pr-4 capitalize">{item.provider_id}</td><td className="py-3 pr-4">${item.monthly_total_usd}</td><td className="py-3 pr-4">${item.annual_total_usd}</td><td className="py-3">{item.explanation}<p className="mt-1 text-xs text-muted-foreground">{item.capability_matches?.length ? `Verified capabilities: ${item.capability_matches.join(", ")}. ` : "Capability matches are unknown. "}{item.limitations.join(" ")}</p></td></tr>)}</tbody></table></div></section>}
    <p className="mt-5 text-xs text-muted-foreground">This public link expires {new Date(data.expires_at).toLocaleDateString()}. Contact information is not included.</p>
  </main>;
}

function Metric({ label, value }: { label: string; value: string | number | null | undefined }) {
  return <div className="rounded-xl border bg-card p-4"><p className="text-xs text-muted-foreground">{label}</p><p className="mt-1 text-xl font-semibold">{value == null ? "Unavailable" : `$${Number(value).toFixed(2)}`}</p></div>;
}
