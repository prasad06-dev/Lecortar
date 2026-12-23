"use client";

import { useEffect, useMemo, useState } from "react";
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";

import {
  addWorkloadGroupLine,
  createReport,
  createWorkloadGroup,
  deleteWorkloadGroupLine,
  getWorkloadGroups,
  getWorkloads,
  getRecommendations,
  reorderWorkloadGroupLines,
  simulateOptimization,
  updateWorkloadGroupLine,
  type OptimizationResponse,
  type ReportCreated,
  type RecommendationResponse,
  type Workload,
  type WorkloadGroup,
  type WorkloadPayload,
} from "@/lib/api-client";

const distributionColors = ["var(--color-chart-1)", "var(--color-chart-2)", "var(--color-chart-3)", "var(--color-chart-4)", "var(--color-chart-5)"];

function payloadOf(value: Workload): WorkloadPayload {
  const { id: _id, created_at: _created, updated_at: _updated, ...payload } = value;
  void _id;
  void _created;
  void _updated;
  return {
    ...payload,
    batch_request_percentage: payload.batch_request_percentage ?? 0,
    peak_request_percentage: payload.peak_request_percentage ?? null,
    average_cache_storage_hours: payload.average_cache_storage_hours ?? null,
    repeated_prefix_percentage: payload.repeated_prefix_percentage ?? 0,
  };
}

function payloadOfLine(value: WorkloadGroup["lines"][number]): WorkloadPayload {
  const { id: _id, position: _position, ...payload } = value;
  void _id;
  void _position;
  return {
    ...payload,
    batch_request_percentage: payload.batch_request_percentage ?? 0,
    peak_request_percentage: payload.peak_request_percentage ?? null,
    average_cache_storage_hours: payload.average_cache_storage_hours ?? null,
    repeated_prefix_percentage: payload.repeated_prefix_percentage ?? 0,
  };
}

export function WorkloadGroupManager() {
  const [saved, setSaved] = useState<Workload[]>([]);
  const [groups, setGroups] = useState<WorkloadGroup[]>([]);
  const [group, setGroup] = useState<WorkloadGroup>();
  const [name, setName] = useState("My workload portfolio");
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [addId, setAddId] = useState("");
  const [editIds, setEditIds] = useState<Record<number, string>>({});
  const [optimization, setOptimization] = useState<OptimizationResponse>();
  const [lineRecommendations, setLineRecommendations] = useState<RecommendationResponse[]>([]);
  const [report, setReport] = useState<ReportCreated>();
  const [leadEmail, setLeadEmail] = useState("");
  const [leadName, setLeadName] = useState("");
  const [company, setCompany] = useState("");
  const [role, setRole] = useState("");
  const [spendBand, setSpendBand] = useState("prefer_not_to_say");
  const [priceDropSignup, setPriceDropSignup] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function refresh(selected?: number) {
    const [workloads, savedGroups] = await Promise.all([getWorkloads(), getWorkloadGroups()]);
    setSaved(workloads);
    setGroups(savedGroups);
    const id = selected ?? group?.id;
    setGroup(id == null ? undefined : savedGroups.find((item) => item.id === id));
  }

  useEffect(() => {
    let active = true;
    void Promise.all([getWorkloads(), getWorkloadGroups()])
      .then(([workloads, savedGroups]) => {
        if (!active) return;
        setSaved(workloads);
        setGroups(savedGroups);
      })
      .catch((cause: unknown) => {
        if (active) setError(cause instanceof Error ? cause.message : "Could not load saved groups");
      });
    return () => { active = false; };
  }, []);

  const sortedLines = useMemo(() => [...(group?.lines ?? [])].sort((a, b) => a.position - b.position), [group]);
  const distribution = optimization?.workload_results.map((result, index) => ({
    name: `${sortedLines[index]?.provider_id ?? "Provider"} · ${result.name}`,
    value: Number(result.baseline.monthly_total_usd),
  })) ?? [];

  async function action(callback: () => Promise<unknown>, selected = group?.id) {
    setBusy(true);
    setError("");
    try {
      await callback();
      await refresh(selected);
      setOptimization(undefined);
      setReport(undefined);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not update workload group");
    } finally {
      setBusy(false);
    }
  }

  async function createGroup() {
    setBusy(true);
    setError("");
    try {
      const selected = saved.filter((item) => selectedIds.includes(item.id)).map(payloadOf);
      const created = await createWorkloadGroup(name, selected);
      await refresh(created.id);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not create workload group");
    } finally {
      setBusy(false);
    }
  }

  async function calculate() {
    if (!group || group.lines.length < 2) return;
    setBusy(true);
    setError("");
    try {
      const lines = sortedLines.map(payloadOfLine);
      const result = await simulateOptimization({ workload_lines: lines, caching: { enabled: false, eligible_input_percentage: 100, cache_hit_rate: 0 }, batch: { enabled: false, batch_request_percentage: 0 }, meterline: { enabled: true, eligible_capacity_percentage: 100 }, routes: [] });
      const recommendations = await Promise.all(lines.map((line) => getRecommendations({
        name: line.name,
        provider_id: line.provider_id,
        model_id: line.model_id,
        monthly_requests: line.monthly_requests,
        avg_input_tokens: line.avg_input_tokens,
        avg_output_tokens: line.avg_output_tokens,
        cached_input_tokens_per_request: line.cached_input_tokens_per_request,
        cache_write_tokens_per_request: line.cache_write_tokens_per_request,
        cache_write_ttl: line.cache_write_ttl,
        batch_request_percentage: String(line.batch_request_percentage ?? 0),
        peak_request_percentage: line.peak_request_percentage == null ? null : String(line.peak_request_percentage),
        average_cache_storage_hours: line.average_cache_storage_hours == null ? null : String(line.average_cache_storage_hours),
        task_type: line.task_type,
        quality_requirement: line.quality_requirement,
        repeated_prefix_percentage: String(line.repeated_prefix_percentage ?? 0),
      })));
      setOptimization(result);
      setLineRecommendations(recommendations);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not calculate grouped workload");
    } finally {
      setBusy(false);
    }
  }

  async function saveReport() {
    if (!group) return;
    setBusy(true);
    setError("");
    try {
      const created = await createReport({ workload_group_id: group.id, lead: { name: leadName, email: leadEmail, company: company || null, role: role || null, spend_band: spendBand as "under_50" | "50_500" | "500_1000" | "1000_5000" | "over_5000" | "prefer_not_to_say", price_drop_signup: priceDropSignup } });
      setReport(created);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not save grouped report");
    } finally {
      setBusy(false);
    }
  }

  return <section className="mt-8 rounded-xl border bg-card p-5" aria-labelledby="groups-title">
    <h2 id="groups-title" className="text-xl font-semibold">Workload groups</h2>
    <p className="mt-1 text-sm text-muted-foreground">Build a persisted portfolio from saved workloads, then compare each line and the aggregate with backend pricing.</p>
    <div className="mt-4 grid gap-3 sm:grid-cols-[1fr_auto]">
      <label className="grid gap-1 text-sm">Saved group<select value={group?.id ?? ""} onChange={(event) => { const selected = groups.find((item) => String(item.id) === event.target.value); setGroup(selected); setOptimization(undefined); setReport(undefined); }} className="rounded-md border bg-background p-2"><option value="">Choose a saved group</option>{groups.map((item) => <option key={item.id} value={item.id}>{item.name} ({item.lines.length} lines)</option>)}</select></label>
      <label className="grid gap-1 text-sm">Group name<input value={name} maxLength={120} onChange={(event) => setName(event.target.value)} className="rounded-md border bg-background p-2" /></label>
    </div>
    {!group && <div className="mt-4"><p className="text-sm font-medium">Choose at least two saved workloads</p><div className="mt-2 grid gap-2 sm:grid-cols-2">{saved.map((item) => <label key={item.id} className="flex items-center gap-2 rounded border p-2 text-sm"><input type="checkbox" checked={selectedIds.includes(item.id)} onChange={(event) => setSelectedIds((ids) => event.target.checked ? [...ids, item.id] : ids.filter((id) => id !== item.id))} />{item.name} · {item.provider_id}/{item.model_id}</label>)}</div><button type="button" disabled={busy || selectedIds.length < 2} onClick={() => void createGroup()} className="mt-3 rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground disabled:opacity-50">Create persisted group</button>{saved.length < 2 && <p className="mt-2 text-sm text-muted-foreground">Save two workloads in <a className="underline" href="/workloads">Workloads</a> to create a group.</p>}</div>}
    {group && <>
      <div className="mt-4 grid gap-3">{sortedLines.map((line, index) => <article key={line.id} className="rounded-lg border p-3"><div className="flex flex-wrap items-center justify-between gap-2"><div><p className="font-medium">{index + 1}. {line.name}</p><p className="text-xs text-muted-foreground">{line.task_type} · {line.provider_id}/{line.model_id} · {line.monthly_requests.toLocaleString()} requests/month · quality: {line.quality_requirement}</p></div><div className="flex gap-2"><button type="button" disabled={busy || index === 0} onClick={() => void action(async () => { const ids = sortedLines.map((entry) => entry.id); [ids[index - 1], ids[index]] = [ids[index], ids[index - 1]]; await reorderWorkloadGroupLines(group.id, ids); })} className="rounded border px-2 py-1 text-xs">Move up</button><button type="button" disabled={busy || index === sortedLines.length - 1} onClick={() => void action(async () => { const ids = sortedLines.map((entry) => entry.id); [ids[index], ids[index + 1]] = [ids[index + 1], ids[index]]; await reorderWorkloadGroupLines(group.id, ids); })} className="rounded border px-2 py-1 text-xs">Move down</button><button type="button" disabled={busy} onClick={() => void action(() => deleteWorkloadGroupLine(group.id, line.id))} className="rounded border px-2 py-1 text-xs text-destructive">Delete</button></div></div>
        <div className="mt-2 flex flex-wrap items-end gap-2"><label className="grid min-w-56 gap-1 text-xs">Replace/edit from saved workload<select value={editIds[line.id] ?? ""} onChange={(event) => setEditIds((current) => ({ ...current, [line.id]: event.target.value }))} className="rounded border bg-background p-2"><option value="">Select workload</option>{saved.map((item) => <option key={item.id} value={item.id}>{item.name} · {item.provider_id}/{item.model_id}</option>)}</select></label><button type="button" disabled={busy || !editIds[line.id]} onClick={() => { const savedLine = saved.find((item) => String(item.id) === editIds[line.id]); if (savedLine) void action(() => updateWorkloadGroupLine(group.id, line.id, payloadOf(savedLine))); }} className="rounded border px-3 py-2 text-xs">Update line</button></div>
        {lineRecommendations[index]?.recommendations.slice(0, 3).map((rec) => <p key={rec.display_name} className="mt-2 text-xs">{rec.display_name}: ${Number(rec.monthly_total_usd).toFixed(2)}/month · {rec.explanation}</p>)}
      </article>)}</div>
      <div className="mt-3 flex flex-wrap items-end gap-2"><label className="grid gap-1 text-sm">Add saved workload<select value={addId} onChange={(event) => setAddId(event.target.value)} className="rounded border bg-background p-2"><option value="">Choose workload</option>{saved.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label><button type="button" disabled={busy || !addId || group.lines.length >= 50} onClick={() => { const item = saved.find((entry) => String(entry.id) === addId); if (item) void action(() => addWorkloadGroupLine(group.id, payloadOf(item))); }} className="rounded border px-3 py-2 text-sm">Add line</button><button type="button" disabled={busy || group.lines.length < 2} onClick={() => void calculate()} className="rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground">{busy ? "Calculating…" : "Optimize all lines"}</button></div>
      {optimization && <div className="mt-4 rounded-lg bg-muted/60 p-4"><h3 className="font-semibold">Aggregate portfolio</h3><p className="mt-1 text-sm">Baseline ${Number(optimization.baseline.monthly_total_usd).toFixed(2)}/month · ${Number(optimization.baseline.annual_total_usd).toFixed(2)}/year</p><p className="text-sm">Combined ${optimization.combined.available ? Number(optimization.combined.monthly_total_usd).toFixed(2) : "Unavailable"}/month · savings ${optimization.combined.available ? Number(optimization.combined.monthly_savings_usd).toFixed(2) : "—"}/month</p><p className="text-sm">Meterline + combined ${optimization.combined_with_meterline.available ? Number(optimization.combined_with_meterline.monthly_total_usd).toFixed(2) : "Unavailable"}/month</p>{optimization.workload_results.map((line, index) => <p key={`${line.name}-${index}`} className="mt-2 text-xs">{line.name}: ${Number(line.baseline.monthly_total_usd).toFixed(2)}/month baseline · combined {line.combined.available ? `$${Number(line.combined.monthly_total_usd).toFixed(2)}` : "unavailable"}</p>)}</div>}
      {optimization && distribution.length > 0 && <div className="mt-4 rounded-lg border bg-card p-4"><h3 className="font-semibold">Estimated monthly cost by workload</h3><p className="mt-1 text-xs text-muted-foreground">Values reconcile to the baseline total above; these are estimates, not provider billing data.</p><div className="mt-2 h-56" role="img" aria-label="Estimated monthly baseline cost distribution by workload"><ResponsiveContainer width="100%" height="100%"><PieChart><Pie data={distribution} dataKey="value" nameKey="name" innerRadius="52%" outerRadius="76%" paddingAngle={2}>{distribution.map((entry, index) => <Cell key={entry.name} fill={distributionColors[index % distributionColors.length]} />)}</Pie><Tooltip formatter={(value) => `$${Number(value).toFixed(2)}/month`} /></PieChart></ResponsiveContainer></div><ul className="grid gap-1 text-xs sm:grid-cols-2">{distribution.map((item) => <li key={item.name} className="flex items-center justify-between gap-3"><span>{item.name}</span><strong>${item.value.toFixed(2)}</strong></li>)}</ul></div>}
      {optimization && Number(optimization.baseline.monthly_total_usd) > 1000 && <p className="mt-3 rounded-lg border border-primary/30 bg-primary/5 p-3 text-sm"><strong>Meterline opportunity:</strong> portfolio spend exceeds $1,000/month. The 20% discount applies to the eligible capacity share and only once after other levers.</p>}
      {optimization?.meterline.available && <p className="mt-2 text-xs">Meterline eligible capacity: ${Number(optimization.meterline.eligible_capacity_cost_monthly_usd ?? 0).toFixed(4)}/month; 20% discount: ${Number(optimization.meterline.capacity_discount_monthly_usd ?? 0).toFixed(4)}/month; discounted total: ${Number(optimization.meterline.monthly_total_usd ?? 0).toFixed(2)}/month.</p>}
      {optimization && <div className="mt-4 grid gap-3 sm:grid-cols-2"><label className="grid gap-1 text-sm">Name<input required maxLength={120} value={leadName} onChange={(event) => setLeadName(event.target.value)} className="rounded border bg-background p-2" /></label><label className="grid gap-1 text-sm">Email<input type="email" required value={leadEmail} onChange={(event) => setLeadEmail(event.target.value)} className="rounded border bg-background p-2" /></label><label className="grid gap-1 text-sm">Company (optional)<input maxLength={160} value={company} onChange={(event) => setCompany(event.target.value)} className="rounded border bg-background p-2" /></label><label className="grid gap-1 text-sm">Role (optional)<input maxLength={120} value={role} onChange={(event) => setRole(event.target.value)} className="rounded border bg-background p-2" /></label><label className="grid gap-1 text-sm">Monthly LLM spend band<select value={spendBand} onChange={(event) => setSpendBand(event.target.value)} className="rounded border bg-background p-2"><option value="under_50">Under $50</option><option value="50_500">$50–$500</option><option value="500_1000">$500–$1,000</option><option value="1000_5000">$1,000–$5,000</option><option value="over_5000">Over $5,000</option><option value="prefer_not_to_say">Prefer not to say</option></select></label><label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={priceDropSignup} onChange={(event) => setPriceDropSignup(event.target.checked)} />Email me when model prices drop</label><button type="button" disabled={busy || !leadEmail || !leadName.trim()} onClick={() => void saveReport()} className="w-fit rounded border px-3 py-2 text-sm">Save grouped report</button></div>}
      {report && <p className="mt-3 text-sm">Saved immutable report: <a className="underline" href={report.public_url} target="_blank" rel="noreferrer">Open public report</a></p>}
    </>}
    {error && <p role="alert" className="mt-3 text-sm text-destructive">{error}</p>}
  </section>;
}
