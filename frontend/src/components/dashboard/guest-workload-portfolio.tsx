"use client";

import { useEffect, useState } from "react";

import {
  createPublicReport,
  emailReport,
  getCatalog,
  getRecommendations,
  simulateOptimization,
  type Catalog,
  type IntakeDraft,
  type OptimizationRequest,
  type OptimizationResponse,
  type PublicReportCreate,
  type RecommendationResponse,
  type ReportCreated,
  type WorkloadPayload,
} from "@/lib/api-client";

type Line = { key: string; value: WorkloadPayload };
type Results = { recommendations: RecommendationResponse[]; optimization: OptimizationResponse; request: OptimizationRequest };

const STORAGE_KEY = "lecortar:guest-workloads:v1";

function blankLine(name: string): WorkloadPayload {
  return {
    name,
    provider_id: "openai",
    model_id: "gpt-6-luna",
    monthly_requests: 10_000,
    avg_input_tokens: 1_000,
    avg_output_tokens: 500,
    cached_input_tokens_per_request: 0,
    cache_write_tokens_per_request: 0,
    cache_write_ttl: null,
    batch_request_percentage: 0,
    peak_request_percentage: null,
    average_cache_storage_hours: null,
    task_type: "chat",
    quality_requirement: "good_enough",
    repeated_prefix_percentage: 0,
  };
}

const taskChoices: Array<[WorkloadPayload["task_type"], string]> = [
  ["chat", "Chat"],
  ["classification_extraction", "Classification / extraction"],
  ["summarisation", "Summarisation"],
  ["code_generation", "Code generation"],
  ["rag_qa", "RAG / Q&A"],
  ["agentic", "Agentic / multi-step"],
];

function fallbackKey(): string {
  return `${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

export function GuestWorkloadPortfolio() {
  const [catalog, setCatalog] = useState<Catalog>();
  const [lines, setLines] = useState<Line[]>([{ key: "line-1", value: blankLine("Workload 1") }]);
  const [results, setResults] = useState<Results>();
  const [report, setReport] = useState<ReportCreated>();
  const [contactName, setContactName] = useState("");
  const [contactEmail, setContactEmail] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [restored, setRestored] = useState(false);

  useEffect(() => {
    let active = true;
    let restoredLines: Line[] | undefined;
    getCatalog().then((value) => { if (active) setCatalog(value); }).catch(() => {
      if (active) setError("The verified model catalog is unavailable. Try again shortly.");
    });
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (saved) {
        const parsed: unknown = JSON.parse(saved);
        if (Array.isArray(parsed) && parsed.length > 0 && parsed.length <= 50) {
          restoredLines = parsed as Line[];
        }
      }
    } catch {
      localStorage.removeItem(STORAGE_KEY);
    }
    const restoreHandle = window.setTimeout(() => {
      if (!active) return;
      if (restoredLines) setLines(restoredLines);
      setRestored(true);
    }, 0);
    return () => { active = false; window.clearTimeout(restoreHandle); };
  }, []);

  useEffect(() => {
    if (!restored) return;
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(lines)); } catch { /* Keep editing in memory. */ }
  }, [lines, restored]);

  function updateLine(key: string, patch: Partial<WorkloadPayload>) {
    setLines((current) => current.map((line) => line.key === key ? { ...line, value: { ...line.value, ...patch } } : line));
    setResults(undefined);
    setReport(undefined);
  }

  async function calculate() {
    if (!catalog || lines.some((line) => !line.value.name.trim())) {
      setError("Load the catalog and give every workload a name before calculating.");
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const workloads = lines.map((line) => line.value);
      const recommendations = await Promise.all(workloads.map((workload) => getRecommendations({
        ...workload,
        repeated_prefix_percentage: String(workload.repeated_prefix_percentage ?? 0),
        batch_request_percentage: workload.batch_request_percentage == null ? null : String(workload.batch_request_percentage),
        peak_request_percentage: workload.peak_request_percentage == null ? null : String(workload.peak_request_percentage),
        average_cache_storage_hours: workload.average_cache_storage_hours == null ? null : String(workload.average_cache_storage_hours),
      } as IntakeDraft)));
      const request: OptimizationRequest = workloads.length === 1
        ? { workload: workloads[0], meterline: { enabled: true, eligible_capacity_percentage: 100 } }
        : { workload_lines: workloads, meterline: { enabled: true, eligible_capacity_percentage: 100 } };
      const optimization = await simulateOptimization(request);
      setResults({ recommendations, optimization, request });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not calculate this workload portfolio");
    } finally {
      setBusy(false);
    }
  }

  async function saveAndShare() {
    if (!results) return;
    if (Boolean(contactName.trim()) !== Boolean(contactEmail.trim())) {
      setError("Enter both name and email to share contact details, or leave both blank.");
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const lead: PublicReportCreate["lead"] = contactName.trim() && contactEmail.trim()
        ? { name: contactName.trim(), email: contactEmail.trim(), company: null, role: null, price_drop_signup: false }
        : undefined;
      const created = await createPublicReport({ workloads: lines.map((line) => line.value), optimization: results.request, lead });
      setReport(created);
      setNotice(lead ? "Public report saved. Contact details remain private." : "Public report saved without collecting contact details.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not save the public report");
    } finally {
      setBusy(false);
    }
  }

  async function sendReport() {
    if (!report || !contactEmail.trim()) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await emailReport(report.report_id, report.management_token, report.public_url, contactEmail.trim());
      setNotice("Report email sent.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not send the report email");
    } finally {
      setBusy(false);
    }
  }

  return <section className="mt-8 rounded-xl border bg-card p-5 sm:p-7" aria-labelledby="guest-portfolio-title">
    <p className="text-xs font-semibold uppercase tracking-widest text-primary">Guest portfolio</p>
    <h2 id="guest-portfolio-title" className="mt-2 text-xl font-semibold">Compare several workloads without an account</h2>
    <p className="mt-1 text-sm text-muted-foreground">Workload lines stay in this browser until you create a shareable snapshot. Calculations and recommendations use the same backend services as account workspaces.</p>
    <div className="mt-5 grid gap-4">
      {lines.map((line, index) => {
        const providers = catalog?.models.filter((model) => model.provider_id === line.value.provider_id) ?? [];
        return <article key={line.key} className="rounded-lg border p-4">
          <div className="mb-3 flex items-center justify-between"><h3 className="font-medium">Workload line {index + 1}</h3><button type="button" disabled={lines.length === 1} onClick={() => { setLines((current) => current.filter((item) => item.key !== line.key)); setResults(undefined); setReport(undefined); }} className="rounded border px-3 py-1.5 text-sm disabled:opacity-50">Remove</button></div>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            <label className="grid gap-1 text-sm">Name<input maxLength={120} value={line.value.name} onChange={(event) => updateLine(line.key, { name: event.target.value })} className="rounded-md border bg-background p-2" /></label>
            <label className="grid gap-1 text-sm">Provider<select value={line.value.provider_id} onChange={(event) => { const provider = event.target.value; const first = catalog?.models.find((model) => model.provider_id === provider); updateLine(line.key, { provider_id: provider, model_id: first?.model_id ?? "" }); }} className="rounded-md border bg-background p-2">{Array.from(new Set(catalog?.models.map((model) => model.provider_id) ?? [])).map((provider) => <option key={provider} value={provider}>{provider}</option>)}</select></label>
            <label className="grid gap-1 text-sm">Current model<select value={line.value.model_id} onChange={(event) => updateLine(line.key, { model_id: event.target.value })} className="rounded-md border bg-background p-2">{providers.map((model) => <option key={model.model_id} value={model.model_id}>{model.display_name}</option>)}</select></label>
            {([
              ["monthly_requests", "Requests per month", 1, 1_000_000_000],
              ["avg_input_tokens", "Input tokens per request", 0, 10_000_000],
              ["avg_output_tokens", "Output tokens per request", 0, 10_000_000],
              ["cached_input_tokens_per_request", "Cached input tokens", 0, 10_000_000],
              ["cache_write_tokens_per_request", "Cache-write tokens", 0, 10_000_000],
              ["repeated_prefix_percentage", "Repeated prefix (%)", 0, 100],
              ["batch_request_percentage", "Batch-eligible requests (%)", 0, 100],
              ["peak_request_percentage", "Peak requests (%)", 0, 100],
              ["average_cache_storage_hours", "Cache storage hours", 0, 744],
            ] as const).map(([field, label, min, max]) => <label key={field} className="grid gap-1 text-sm">{label}<input type="number" min={min} max={max} value={line.value[field] ?? ""} onChange={(event) => updateLine(line.key, { [field]: event.target.value === "" ? null : Number(event.target.value) })} className="rounded-md border bg-background p-2" /></label>)}
            <label className="grid gap-1 text-sm">Task type<select value={line.value.task_type} onChange={(event) => updateLine(line.key, { task_type: event.target.value as WorkloadPayload["task_type"] })} className="rounded-md border bg-background p-2">{taskChoices.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
            <label className="grid gap-1 text-sm">Quality requirement<select value={line.value.quality_requirement} onChange={(event) => updateLine(line.key, { quality_requirement: event.target.value as WorkloadPayload["quality_requirement"] })} className="rounded-md border bg-background p-2"><option value="frontier">Frontier</option><option value="good_enough">Good enough</option><option value="cheapest">Cheapest</option></select></label>
            <label className="grid gap-1 text-sm">Cache-write TTL<select value={line.value.cache_write_ttl ?? ""} onChange={(event) => updateLine(line.key, { cache_write_ttl: event.target.value || null })} className="rounded-md border bg-background p-2"><option value="">Not configured</option><option value="5m">5 minutes</option><option value="30m">30 minutes</option><option value="1h">1 hour</option><option value="12h">12 hours</option></select></label>
          </div>
        </article>;
      })}
    </div>
    <div className="mt-4 flex flex-wrap gap-2">
      <button type="button" disabled={busy || lines.length >= 50} onClick={() => { setLines((current) => [...current, { key: fallbackKey(), value: blankLine(`Workload ${current.length + 1}`) }]); setResults(undefined); setReport(undefined); }} className="rounded-md border px-4 py-2 text-sm disabled:opacity-50">Add workload line</button>
      <button type="button" disabled={busy || !catalog} onClick={() => void calculate()} className="rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground disabled:opacity-50">{busy ? "Calculating…" : "Calculate portfolio"}</button>
    </div>
    {error && <p role="alert" className="mt-3 text-sm text-destructive">{error}</p>}
    {results && <div className="mt-5 grid gap-4">
      <div className="rounded-lg bg-muted/60 p-4"><h3 className="font-semibold">Combined estimate</h3><p className="mt-1 text-sm">Baseline ${Number(results.optimization.baseline.monthly_total_usd).toFixed(2)}/month · ${Number(results.optimization.baseline.annual_total_usd).toFixed(2)}/year</p>{results.optimization.combined_with_meterline.available && <p className="text-sm">Combined with eligible Meterline capacity: ${Number(results.optimization.combined_with_meterline.monthly_total_usd).toFixed(2)}/month.</p>}</div>
      {lines.map((line, index) => {
        const recs = results.recommendations[index];
        const totals = results.optimization.workload_results[index];
        return <article key={line.key} className="rounded-lg border p-4"><h3 className="font-medium">{line.value.name}</h3><p className="mt-1 text-sm">Baseline ${Number(totals?.baseline.monthly_total_usd ?? 0).toFixed(2)}/month · {line.value.provider_id}/{line.value.model_id}</p><ol className="mt-3 grid gap-2">{recs.recommendations.slice(0, 3).map((item) => <li key={`${item.provider_id}/${item.model_id}`} className="rounded border p-3 text-sm"><strong>{item.display_name}</strong> · ${Number(item.monthly_total_usd).toFixed(2)}/month<p className="mt-1">{item.explanation}</p><p className="mt-1 text-xs text-muted-foreground">{item.reasoning} {item.limitations.join(" ")}</p></li>)}</ol>{recs.recommendations.length === 0 && <p className="mt-2 text-sm text-muted-foreground">No eligible alternatives. Existing model cost remains included in the portfolio total.</p>}</article>;
      })}
      <div className="rounded-lg border p-4"><h3 className="font-medium">Optional report and email</h3><p className="mt-1 text-sm text-muted-foreground">Your results are already visible. Saving a public report is optional; leaving contact fields blank creates no lead record.</p>{!report ? <><div className="mt-3 grid gap-3 sm:grid-cols-2"><label className="grid gap-1 text-sm">Name (optional)<input maxLength={120} value={contactName} onChange={(event) => setContactName(event.target.value)} className="rounded border bg-background p-2" /></label><label className="grid gap-1 text-sm">Email (optional)<input type="email" maxLength={254} value={contactEmail} onChange={(event) => setContactEmail(event.target.value)} className="rounded border bg-background p-2" /></label></div><button type="button" disabled={busy} onClick={() => void saveAndShare()} className="mt-3 rounded-md border px-4 py-2 text-sm">Save and share results</button></> : <><a className="mt-3 block break-all text-sm underline" href={report.public_url}>{report.public_url}</a><button type="button" disabled={busy || !contactEmail.trim()} onClick={() => void sendReport()} className="mt-3 rounded-md border px-4 py-2 text-sm disabled:opacity-50">Email report</button></>}{notice && <p role="status" className="mt-3 text-sm text-emerald-700">{notice}</p>}</div>
    </div>}
  </section>;
}
