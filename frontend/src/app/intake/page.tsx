"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { ResultsDashboard } from "@/components/dashboard/results-dashboard";
import { GuestWorkloadPortfolio } from "@/components/dashboard/guest-workload-portfolio";
import { WorkloadGroupManager } from "@/components/dashboard/workload-group-manager";
import {
  getRecommendations,
  getCurrentAccount,
  parseIntake,
  simulateOptimization,
  type IntakeDraft,
  type IntakeParseResponse,
  type OptimizationResponse,
  type OptimizationRequest,
  type RecommendationResponse,
} from "@/lib/api-client";

const fields: { name: keyof IntakeDraft; label: string }[] = [
  { name: "name", label: "Workload name" },
  { name: "application_purpose", label: "Application purpose (if extracted)" },
  { name: "workload_type", label: "Workload type (if extracted)" },
  { name: "monthly_requests", label: "Requests per month" },
  { name: "avg_input_tokens", label: "Input tokens per request" },
  { name: "avg_output_tokens", label: "Output tokens per request" },
  { name: "cached_input_tokens_per_request", label: "Cached input tokens per request" },
  { name: "cache_write_tokens_per_request", label: "Cache write tokens per request" },
  { name: "cache_write_ttl", label: "Cache write TTL (for example 5m or 30m)" },
  { name: "average_cache_storage_hours", label: "Average cache storage hours" },
  { name: "batch_request_percentage", label: "Batch request percentage" },
  { name: "peak_request_percentage", label: "Peak request percentage (DeepSeek)" },
  { name: "repeated_prefix_percentage", label: "Repeated prefix percentage" },
  { name: "task_type", label: "Task type" },
  { name: "quality_requirement", label: "Quality requirement" },
];

const DRAFT_KEY = "lecortar:intake:v1";

export default function IntakePage() {
  return <IntakeContent />;
}

function IntakeContent() {
  const [authenticated, setAuthenticated] = useState(false);
  const [description, setDescription] = useState("");
  const [parsed, setParsed] = useState<IntakeParseResponse>();
  const [draft, setDraft] = useState<IntakeDraft>({
    task_type: "chat",
    quality_requirement: "good_enough",
    repeated_prefix_percentage: "0",
  });
  const [result, setResult] = useState<RecommendationResponse>();
  const [baselineKey, setBaselineKey] = useState("");
  const [alternativeKey, setAlternativeKey] = useState("");
  const [routePercent, setRoutePercent] = useState(50);
  const [cacheEnabled, setCacheEnabled] = useState(false);
  const [cacheEligible, setCacheEligible] = useState(100);
  const [cacheHitRate, setCacheHitRate] = useState(80);
  const [cacheTtl, setCacheTtl] = useState("30m");
  const [batchEnabled, setBatchEnabled] = useState(false);
  const [batchPercent, setBatchPercent] = useState(50);
  const [optimization, setOptimization] = useState<OptimizationResponse>();
  const [optimizationRequest, setOptimizationRequest] = useState<OptimizationRequest>();
  const [alternativeComparison, setAlternativeComparison] = useState<OptimizationResponse>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    getCurrentAccount()
      .then(() => { if (active) setAuthenticated(true); })
      .catch(() => { if (active) setAuthenticated(false); });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    try {
      const saved = localStorage.getItem(DRAFT_KEY);
      if (!saved) return;
      const value: unknown = JSON.parse(saved);
      if (typeof value !== "object" || value === null || !("version" in value) || value.version !== 1) {
        localStorage.removeItem(DRAFT_KEY);
        return;
      }
      const state = value as {
        description?: unknown;
        draft?: unknown;
        parsed?: unknown;
        result?: unknown;
        baselineKey?: unknown;
        alternativeKey?: unknown;
        optimization?: unknown;
        optimizationRequest?: unknown;
        alternativeComparison?: unknown;
      };
      if (typeof state.description === "string" && typeof state.draft === "object" && state.draft !== null) {
        const handle = window.setTimeout(() => {
          setDescription(state.description as string);
          setDraft(state.draft as IntakeDraft);
          if (typeof state.parsed === "object" && state.parsed !== null) setParsed(state.parsed as IntakeParseResponse);
          if (typeof state.result === "object" && state.result !== null) setResult(state.result as RecommendationResponse);
          if (typeof state.baselineKey === "string") setBaselineKey(state.baselineKey);
          if (typeof state.alternativeKey === "string") setAlternativeKey(state.alternativeKey);
          if (typeof state.optimization === "object" && state.optimization !== null) setOptimization(state.optimization as OptimizationResponse);
          if (typeof state.optimizationRequest === "object" && state.optimizationRequest !== null) setOptimizationRequest(state.optimizationRequest as OptimizationRequest);
          if (typeof state.alternativeComparison === "object" && state.alternativeComparison !== null) setAlternativeComparison(state.alternativeComparison as OptimizationResponse);
        }, 0);
        return () => window.clearTimeout(handle);
      }
    } catch {
      localStorage.removeItem(DRAFT_KEY);
    }
  }, []);

  useEffect(() => {
    try {
      localStorage.setItem(DRAFT_KEY, JSON.stringify({ version: 1, description, draft, parsed, result, baselineKey, alternativeKey, optimization, optimizationRequest, alternativeComparison }));
    } catch {
      // Storage can be unavailable or full; intake remains usable in memory.
    }
  }, [description, draft, parsed, result, baselineKey, alternativeKey, optimization, optimizationRequest, alternativeComparison]);

  async function extract() {
    setError("");
    setResult(undefined);
    setBusy(true);
    try {
      const response = await parseIntake(description);
      setParsed(response);
      setDraft(response.workload);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not parse workload description");
    } finally {
      setBusy(false);
    }
  }

  async function recommend() {
    setError("");
    setBusy(true);
    try {
      setResult(await getRecommendations(draft));
      setOptimization(undefined);
      setOptimizationRequest(undefined);
      setAlternativeComparison(undefined);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not recommend models");
    } finally {
      setBusy(false);
    }
  }

  async function optimize() {
    if (!baselineKey) return;
    const baselineItem = result?.recommendations.find((item) => `${item.provider_id}/${item.model_id}` === baselineKey);
    if (!baselineItem || draft.monthly_requests == null || draft.avg_input_tokens == null || draft.avg_output_tokens == null) return;
    const routeItem = result?.recommendations.find((item) => `${item.provider_id}/${item.model_id}` === alternativeKey);
    setError("");
    setBusy(true);
    try {
      const payload: OptimizationRequest = {
        workload: {
          name: draft.name ?? draft.application_purpose ?? "Intake simulation",
          provider_id: baselineItem.provider_id,
          model_id: baselineItem.model_id,
          monthly_requests: draft.monthly_requests,
          avg_input_tokens: draft.avg_input_tokens,
          avg_output_tokens: draft.avg_output_tokens,
          cached_input_tokens_per_request: draft.cached_input_tokens_per_request ?? 0,
          cache_write_tokens_per_request: draft.cache_write_tokens_per_request ?? 0,
          cache_write_ttl: draft.cache_write_ttl ?? null,
          batch_request_percentage: draft.batch_request_percentage ?? 0,
          peak_request_percentage: draft.peak_request_percentage ?? null,
          average_cache_storage_hours: draft.average_cache_storage_hours ?? null,
          task_type: draft.task_type ?? "chat",
          quality_requirement: draft.quality_requirement ?? "good_enough",
          repeated_prefix_percentage: draft.repeated_prefix_percentage ?? 0,
        },
        caching: { enabled: cacheEnabled, eligible_input_percentage: cacheEligible, cache_hit_rate: cacheHitRate, cache_write_ttl: cacheTtl, average_cache_storage_hours: draft.average_cache_storage_hours ?? null },
        batch: { enabled: batchEnabled, batch_request_percentage: batchPercent },
        meterline: { enabled: true, eligible_capacity_percentage: 100 },
        routes: routeItem ? [{ provider_id: routeItem.provider_id, model_id: routeItem.model_id, traffic_percentage: routePercent }] : [],
      };
      setOptimization(await simulateOptimization(payload));
      setOptimizationRequest(payload);
      setAlternativeComparison(routeItem ? await simulateOptimization({
        ...payload,
        routes: [{ provider_id: routeItem.provider_id, model_id: routeItem.model_id, traffic_percentage: 100 }],
      }) : undefined);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not simulate optimization");
    } finally {
      setBusy(false);
    }
  }

  function update(name: keyof IntakeDraft, value: string) {
    const isNumeric = name !== "name" && name !== "application_purpose" && name !== "workload_type" && name !== "provider_id" && name !== "model_id" && name !== "cache_write_ttl" && name !== "task_type" && name !== "quality_requirement";
    setDraft({ ...draft, [name]: value === "" ? null : isNumeric ? Number(value) : value });
    setResult(undefined);
    setOptimization(undefined);
    setOptimizationRequest(undefined);
  }

  return (
    <main className="mx-auto min-h-screen max-w-5xl px-5 py-8 sm:px-8">
      <header className="flex items-center justify-between">
        <Link href="/" className="font-semibold">Lecortar</Link>
        <Link href="/" className="text-sm underline">Home</Link>
      </header>
      <h1 className="mt-10 text-3xl font-semibold">Describe your AI workload</h1>
      <p className="mt-2 text-muted-foreground">We extract quantities we can identify. Review every value before comparing prices.</p>

      <section className="mt-7 rounded-xl border bg-card p-5">
        <label className="grid gap-2 text-sm font-medium" htmlFor="description">Application and expected usage</label>
        <textarea id="description" rows={5} value={description} onChange={(event) => setDescription(event.target.value)} className="mt-2 w-full rounded-md border bg-background p-3" placeholder="For example: A support assistant expects 12k requests/month, about 2k input tokens and 400 output tokens per request." />
        <button type="button" disabled={busy || !description.trim()} onClick={() => void extract()} className="mt-3 rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground disabled:opacity-60">{busy ? "Working…" : "Extract workload"}</button>
      </section>

      {error && <p role="alert" className="mt-4 rounded border border-destructive p-3 text-sm text-destructive">{error}</p>}
      {parsed && <section className="mt-7 rounded-xl border bg-card p-5">
        <h2 className="text-lg font-semibold">Review extracted details</h2>
        <p className="mt-1 text-sm text-muted-foreground">{parsed.notice}</p>
        <p className="mt-1 text-xs text-muted-foreground" role="note">Inferred fields: {parsed.inferred_fields?.length ? parsed.inferred_fields.join(", ") : "none"}. Review and edit every value below.</p>
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          {fields.map(({ name, label }) => <label key={name} className="grid gap-1 text-sm">{label}{name === "task_type" ? <select value={draft.task_type ?? "chat"} onChange={(event) => update(name, event.target.value)} className="rounded-md border bg-background p-2"><option value="chat">Chat</option><option value="classification_extraction">Classification / extraction</option><option value="summarisation">Summarisation</option><option value="code_generation">Code generation</option><option value="rag_qa">RAG / Q&amp;A</option><option value="agentic">Agentic / multi-step</option></select> : name === "quality_requirement" ? <select value={draft.quality_requirement ?? "good_enough"} onChange={(event) => update(name, event.target.value)} className="rounded-md border bg-background p-2"><option value="frontier">Frontier</option><option value="good_enough">Good enough</option><option value="cheapest">Cheapest</option></select> : <input type={name === "name" || name === "application_purpose" || name === "workload_type" || name === "cache_write_ttl" ? "text" : "number"} min={name === "name" || name === "application_purpose" || name === "workload_type" || name === "cache_write_ttl" ? undefined : "0"} max={name.includes("percentage") ? "100" : undefined} value={draft[name] == null ? "" : String(draft[name])} onChange={(event) => update(name, event.target.value)} className="rounded-md border bg-background p-2" />}</label>)}
        </div>
        {parsed.clarification_questions.length > 0 && <div className="mt-4 rounded-lg bg-muted p-3 text-sm"><p className="font-medium">Still needed</p><ul className="mt-1 list-inside list-disc">{parsed.clarification_questions.map((question) => <li key={question}>{question}</li>)}</ul></div>}
        {parsed.validation_issues.length > 0 && <ul className="mt-3 list-inside list-disc text-sm text-destructive">{parsed.validation_issues.map((issue) => <li key={issue}>{issue}</li>)}</ul>}
        <button type="button" disabled={busy} onClick={() => void recommend()} className="mt-4 rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground disabled:opacity-60">Compare compatible models</button>
      </section>}
      {result && optimization && optimizationRequest && <ResultsDashboard
        workload={optimizationRequest.workload!}
        recommendationInput={draft}
        recommendations={result}
        optimizationRequest={optimizationRequest}
        optimization={optimization}
      />}

      {result && <section className="mt-7 rounded-xl border bg-card p-5">
        <h2 className="text-lg font-semibold">Model recommendations</h2>
        <p className="mt-1 text-sm font-medium" role="status">
          {result.reasoning_mode === "openrouter" ? "LLM-assisted intake; deterministic model ranking" : "Deterministic model ranking"}
        </p>
        <p className="mt-1 text-sm text-muted-foreground">{result.reasoning_notice}</p>
        <p className="mt-1 text-sm text-muted-foreground">{result.capability_evidence}</p>
        {result.missing_fields.length > 0 && <ul className="mt-3 list-inside list-disc text-sm">{result.clarification_questions.map((question) => <li key={question}>{question}</li>)}</ul>}
        {result.excluded_models.length > 0 && <div className="mt-3 text-sm"><p className="font-medium">Excluded configurations</p><ul className="mt-1 list-inside list-disc text-muted-foreground">{result.excluded_models.map((reason) => <li key={reason}>{reason}</li>)}</ul></div>}
        <ol className="mt-4 grid gap-3">{result.recommendations.map((item, index) => <li key={`${item.provider_id}-${item.model_id}`} className="rounded-lg border p-4">
          <div className="flex flex-wrap items-baseline justify-between gap-2"><h3 className="font-semibold">{index === 0 ? "Lowest cost compatible option" : `Alternative ${index}`}: {item.display_name}</h3><span className="font-medium">${item.monthly_total_usd}/month · ${item.annual_total_usd}/year</span></div>
          <p className="mt-2 text-sm">{item.explanation}</p>
          <p className="mt-2 text-sm">{item.reasoning}</p>
          {(item.trade_offs?.length ?? 0) > 0 && <p className="mt-2 text-sm">Trade-off: {item.trade_offs?.join("; ")}</p>}
          {(item.capability_matches?.length ?? 0) > 0 && <p className="mt-2 text-xs text-muted-foreground">Verified task capabilities: {item.capability_matches?.join(", ")}</p>}
          <p className="mt-2 text-xs text-muted-foreground">Pricing version: {item.pricing_version} · Pricing-compatible features: {item.compatible_pricing_features.join(", ")}</p>
          <ul className="mt-2 list-inside list-disc text-xs text-muted-foreground">{item.limitations.map((limitation) => <li key={limitation}>{limitation}</li>)}</ul>
        </li>)}</ol>
        {result.recommendations.length === 0 && result.missing_fields.length === 0 && <p className="mt-3 text-sm">No catalogued model supports this workload configuration.</p>}
        {result.recommendations.length > 0 && <div className="mt-6 border-t pt-5">
          <h2 className="text-lg font-semibold">Baseline and alternatives</h2>
          <label className="mt-3 grid gap-1 text-sm">Baseline model<select value={baselineKey} onChange={(event) => { setBaselineKey(event.target.value); setOptimization(undefined); setAlternativeComparison(undefined); }} className="rounded-md border bg-background p-2"><option value="">Select a baseline model</option>{result.recommendations.map((item) => <option key={`${item.provider_id}/${item.model_id}`} value={`${item.provider_id}/${item.model_id}`}>{item.display_name}</option>)}</select></label>
          {!baselineKey && <p className="mt-2 text-sm text-muted-foreground">Select a baseline to compare costs and run simulations.</p>}
          {baselineKey && <label className="mt-3 grid gap-1 text-sm">Alternative model<select value={alternativeKey} onChange={(event) => { setAlternativeKey(event.target.value); setOptimization(undefined); setAlternativeComparison(undefined); }} className="rounded-md border bg-background p-2"><option value="">No alternative routing</option>{result.recommendations.filter((item) => `${item.provider_id}/${item.model_id}` !== baselineKey).map((item) => <option key={`${item.provider_id}/${item.model_id}`} value={`${item.provider_id}/${item.model_id}`}>{item.display_name}</option>)}</select></label>}
          {baselineKey && <div className="mt-4 grid gap-3 sm:grid-cols-2">
            <label className="text-sm"><input type="checkbox" checked={cacheEnabled} onChange={(event) => setCacheEnabled(event.target.checked)} /> Enable prompt caching</label>
            <label className="text-sm"><input type="checkbox" checked={batchEnabled} onChange={(event) => setBatchEnabled(event.target.checked)} /> Enable batch processing</label>
            <label className="grid gap-1 text-sm">Eligible input tokens (%)<input type="number" min="0" max="100" value={cacheEligible} onChange={(event) => setCacheEligible(Number(event.target.value))} className="rounded-md border bg-background p-2" /></label>
            <label className="grid gap-1 text-sm">Cache hit rate (%)<input type="number" min="0" max="100" value={cacheHitRate} onChange={(event) => setCacheHitRate(Number(event.target.value))} className="rounded-md border bg-background p-2" /></label>
            <label className="grid gap-1 text-sm">Cache-write TTL<select value={cacheTtl} onChange={(event) => setCacheTtl(event.target.value)} className="rounded-md border bg-background p-2"><option>5m</option><option>30m</option><option>1h</option><option>12h</option></select></label>
            <label className="grid gap-1 text-sm">Batch request percentage<input type="number" min="0" max="100" value={batchPercent} onChange={(event) => setBatchPercent(Number(event.target.value))} className="rounded-md border bg-background p-2" /></label>
            {alternativeKey && <label className="grid gap-1 text-sm">Traffic routed to alternative (%)<input type="number" min="1" max="100" value={routePercent} onChange={(event) => setRoutePercent(Number(event.target.value))} className="rounded-md border bg-background p-2" /></label>}
          </div>}
          <button type="button" disabled={busy || !baselineKey || result.missing_fields.length > 0} onClick={() => void optimize()} className="mt-4 rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground disabled:opacity-60">{busy ? "Calculating scenarios…" : "Evaluate optimization scenarios"}</button>
          {optimization && <div className="mt-4 grid gap-3 sm:grid-cols-2">
            <p className="rounded-lg border p-3 text-sm"><strong>Baseline</strong><br />${optimization.baseline.monthly_total_usd}/month · ${optimization.baseline.annual_total_usd}/year</p>
            {alternativeComparison?.model_routing.available && <p className="rounded-lg border p-3 text-sm"><strong>Selected alternative at 100% traffic</strong><br />${alternativeComparison.model_routing.monthly_total_usd}/month · ${alternativeComparison.model_routing.annual_total_usd}/year<br />Difference ${alternativeComparison.model_routing.monthly_savings_usd}/month · ${alternativeComparison.model_routing.annual_savings_usd}/year ({alternativeComparison.model_routing.savings_percentage ?? "—"}%)</p>}
            {[ ["Prompt caching", optimization.prompt_caching], ["Batch processing", optimization.batch_processing], ["Model routing", optimization.model_routing], ["Combined", optimization.combined] ].map(([label, variant]) => {
              const value = variant as OptimizationResponse["combined"];
              return <div key={label as string} className="rounded-lg border p-3 text-sm"><strong>{label as string}</strong>{value.available ? <p className="mt-1">${value.monthly_total_usd}/month · ${value.annual_total_usd}/year<br />Savings ${value.monthly_savings_usd}/month · ${value.annual_savings_usd}/year ({value.savings_percentage ?? "—"}%)</p> : <p className="mt-1 text-destructive">Unavailable: {(value.exclusions ?? []).join("; ")}</p>}<p className="mt-2 text-xs text-muted-foreground">{(value.assumptions ?? []).join(" ")} {(value.limitations ?? []).join(" ")} Pricing: {(value.pricing_versions ?? []).join(", ")}</p></div>;
            })}
            <p className="text-xs text-muted-foreground">{optimization.capability_evidence}</p>
          </div>}
        </div>}
      </section>}
      <GuestWorkloadPortfolio />
      {authenticated && <WorkloadGroupManager />}
    </main>
  );
}
