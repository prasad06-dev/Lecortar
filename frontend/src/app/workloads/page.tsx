"use client";

import { type FormEvent, useEffect, useState } from "react";
import Link from "next/link";
import { Activity, Pencil, Trash2 } from "lucide-react";
import { EstimateHistoryChart } from "@/components/dashboard/estimate-history-chart";
import { WorkspaceGate } from "@/components/auth/workspace-gate";

import {
  deleteWorkload,
  estimateSavedWorkload,
  estimateWorkload,
  getCatalog,
  getEstimate,
  getEstimates,
  getWorkloads,
  saveWorkload,
  type Catalog,
  type Estimate,
  type Workload,
  type WorkloadPayload,
} from "@/lib/api-client";

const blank: WorkloadPayload = {
  name: "",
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

const providersWithCacheWrites = ["openai", "anthropic", "google"];
const providersWithBatch = ["openai", "anthropic", "google", "mistral"];

type NumericField = keyof Pick<
  WorkloadPayload,
  | "monthly_requests"
  | "avg_input_tokens"
  | "avg_output_tokens"
  | "cached_input_tokens_per_request"
  | "cache_write_tokens_per_request"
  | "batch_request_percentage"
  | "peak_request_percentage"
  | "average_cache_storage_hours"
  | "repeated_prefix_percentage"
>;

export default function WorkloadsPage() {
  return <WorkspaceGate><WorkloadsContent /></WorkspaceGate>;
}

function WorkloadsContent() {
  const [catalog, setCatalog] = useState<Catalog>();
  const [workloads, setWorkloads] = useState<Workload[]>([]);
  const [estimates, setEstimates] = useState<Estimate[]>([]);
  const [form, setForm] = useState<WorkloadPayload>(blank);
  const [editingId, setEditingId] = useState<number>();
  const [selectedEstimate, setSelectedEstimate] = useState<Estimate>();
  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [isEstimating, setIsEstimating] = useState(false);

  async function refresh() {
    const [nextCatalog, nextWorkloads, nextEstimates] = await Promise.all([
      getCatalog(),
      getWorkloads(),
      getEstimates(),
    ]);
    setCatalog(nextCatalog);
    setWorkloads(nextWorkloads);
    setEstimates(nextEstimates);
  }

  useEffect(() => {
    let active = true;
    void Promise.all([getCatalog(), getWorkloads(), getEstimates()])
      .then(([nextCatalog, nextWorkloads, nextEstimates]) => {
        if (active) {
          setCatalog(nextCatalog);
          setWorkloads(nextWorkloads);
          setEstimates(nextEstimates);
        }
      })
      .catch((cause: unknown) => {
        if (active) setError(cause instanceof Error ? cause.message : "Could not load workloads");
      })
      .finally(() => {
        if (active) setIsLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const modelChoices = catalog?.models.filter((model) => model.provider_id === form.provider_id) ?? [];

  function changeProvider(providerId: string) {
    const firstModel = catalog?.models.find((model) => model.provider_id === providerId);
    setForm({
      ...form,
      provider_id: providerId,
      model_id: firstModel?.model_id ?? "",
      cache_write_tokens_per_request: 0,
      cache_write_ttl: null,
      average_cache_storage_hours: null,
      batch_request_percentage: providersWithBatch.includes(providerId)
        ? form.batch_request_percentage
        : 0,
    });
  }

  function editWorkload(workload: Workload) {
    setForm({
      name: workload.name,
      provider_id: workload.provider_id,
      model_id: workload.model_id,
      monthly_requests: workload.monthly_requests,
      avg_input_tokens: workload.avg_input_tokens,
      avg_output_tokens: workload.avg_output_tokens,
      cached_input_tokens_per_request: workload.cached_input_tokens_per_request,
      cache_write_tokens_per_request: workload.cache_write_tokens_per_request,
      cache_write_ttl: workload.cache_write_ttl,
      batch_request_percentage: workload.batch_request_percentage ?? 0,
      peak_request_percentage: workload.peak_request_percentage ?? null,
      average_cache_storage_hours: workload.average_cache_storage_hours ?? null,
      task_type: workload.task_type,
      quality_requirement: workload.quality_requirement,
      repeated_prefix_percentage: workload.repeated_prefix_percentage ?? 0,
    });
    setEditingId(workload.id);
    setSelectedEstimate(undefined);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setIsSaving(true);
    try {
      await saveWorkload(form, editingId);
      setEditingId(undefined);
      setForm(blank);
      await refresh();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not save workload");
    } finally {
      setIsSaving(false);
    }
  }

  async function estimateDraft() {
    setError("");
    setIsEstimating(true);
    try {
      const result = await estimateWorkload(form);
      setSelectedEstimate(result);
      setEstimates(await getEstimates());
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not estimate workload");
    } finally {
      setIsEstimating(false);
    }
  }

  async function estimateSaved(id: number) {
    setError("");
    setIsEstimating(true);
    try {
      const result = await estimateSavedWorkload(id);
      setSelectedEstimate(result);
      setEstimates(await getEstimates());
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not estimate workload");
    } finally {
      setIsEstimating(false);
    }
  }

  async function openEstimate(id: number) {
    setError("");
    try {
      setSelectedEstimate(await getEstimate(id));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not retrieve estimate");
    }
  }

  async function removeWorkload(id: number) {
    setError("");
    try {
      await deleteWorkload(id);
      await refresh();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not delete workload");
    }
  }

  function numericField(label: string, field: NumericField, required = false) {
    return (
      <label key={field} className="grid gap-1 text-sm">
        {label}
        <input
          type="number"
          min="0"
          max={field.endsWith("percentage") ? "100" : undefined}
          step={field.endsWith("percentage") || field === "average_cache_storage_hours" ? "any" : "1"}
          required={required}
          className="rounded-md border bg-background p-2"
          value={form[field] ?? ""}
          onChange={(event) =>
            setForm({
              ...form,
              [field]: event.target.value === "" ? null : Number(event.target.value),
            })
          }
        />
      </label>
    );
  }

  return (
    <main className="mx-auto min-h-screen max-w-6xl px-5 py-8 sm:px-8">
      <header className="flex items-center justify-between">
        <Link href="/" className="flex items-center gap-2 font-semibold">
          <Activity aria-hidden="true" className="size-5" /> Lecortar
        </Link>
        <span className="text-sm text-muted-foreground">Catalog {catalog?.catalog_version ?? "?"}</span>
      </header>

      <h1 className="mt-10 text-3xl font-semibold">Workload management</h1>
      <p className="mt-2 text-muted-foreground">
        Save usage profiles and calculate estimates with versioned provider pricing.
      </p>
      {error && (
        <p role="alert" className="mt-5 rounded-lg border border-destructive p-3 text-sm text-destructive">
          {error}
        </p>
      )}

      <div className="mt-8 grid gap-8 lg:grid-cols-[1fr_1fr]">
        <form onSubmit={submit} className="grid content-start gap-4 rounded-xl border bg-card p-5">
          <h2 className="text-lg font-semibold">{editingId ? "Edit workload" : "New workload"}</h2>
          <label className="grid gap-1 text-sm">
            Name
            <input
              required
              maxLength={120}
              className="rounded-md border bg-background p-2"
              value={form.name}
              onChange={(event) => setForm({ ...form, name: event.target.value })}
            />
          </label>
          <label className="grid gap-1 text-sm">
            Provider
            <select
              className="rounded-md border bg-background p-2"
              value={form.provider_id}
              onChange={(event) => changeProvider(event.target.value)}
            >
              {Array.from(new Map((catalog?.models ?? []).map((model) => [model.provider_id, model.provider_name])))
                .map(([providerId, providerName]) => (
                  <option key={providerId} value={providerId}>{providerName}</option>
                ))}
            </select>
          </label>
          <label className="grid gap-1 text-sm">
            Model
            <select
              className="rounded-md border bg-background p-2"
              value={form.model_id}
              onChange={(event) => setForm({ ...form, model_id: event.target.value })}
            >
              {modelChoices.map((model) => (
                <option key={model.model_id} value={model.model_id}>{model.display_name}</option>
              ))}
            </select>
          </label>
          {numericField("Requests per month", "monthly_requests", true)}
          {numericField("Input tokens per request", "avg_input_tokens", true)}
          {numericField("Output tokens per request", "avg_output_tokens", true)}
          <label className="grid gap-1 text-sm">Task type<select value={form.task_type} onChange={(event) => setForm({ ...form, task_type: event.target.value as WorkloadPayload["task_type"] })} className="rounded-md border bg-background p-2"><option value="chat">Chat</option><option value="classification_extraction">Classification / extraction</option><option value="summarisation">Summarisation</option><option value="code_generation">Code generation</option><option value="rag_qa">RAG / Q&amp;A</option><option value="agentic">Agentic / multi-step</option></select></label>
          <label className="grid gap-1 text-sm">Quality requirement<select value={form.quality_requirement} onChange={(event) => setForm({ ...form, quality_requirement: event.target.value as WorkloadPayload["quality_requirement"] })} className="rounded-md border bg-background p-2"><option value="frontier">Frontier</option><option value="good_enough">Good enough</option><option value="cheapest">Cheapest</option></select></label>
          {numericField("Repeated prefix percentage", "repeated_prefix_percentage")}
          {numericField("Cached input tokens per request", "cached_input_tokens_per_request")}
          {providersWithCacheWrites.includes(form.provider_id) && (
            <>
              {numericField("Cache write tokens per request", "cache_write_tokens_per_request")}
              {Number(form.cache_write_tokens_per_request ?? 0) > 0 && form.provider_id === "google" &&
                numericField("Average cache storage hours", "average_cache_storage_hours", true)}
              {Number(form.cache_write_tokens_per_request ?? 0) > 0 && form.provider_id !== "google" && (
                <label className="grid gap-1 text-sm">
                  Cache write TTL
                  <select
                    className="rounded-md border bg-background p-2"
                    required
                    value={form.cache_write_ttl ?? ""}
                    onChange={(event) => setForm({ ...form, cache_write_ttl: event.target.value || null })}
                  >
                    <option value="">Choose a TTL</option>
                    {(form.provider_id === "openai" ? ["30m", "12h"] : ["5m", "1h"]).map((ttl) => (
                      <option key={ttl} value={ttl}>
                        {ttl === "30m" ? "30 minutes" : ttl === "12h" ? "12 hours" : ttl === "5m" ? "5 minutes" : "1 hour"}
                      </option>
                    ))}
                  </select>
                </label>
              )}
            </>
          )}
          {providersWithBatch.includes(form.provider_id) &&
            numericField("Batch request percentage", "batch_request_percentage")}
          {form.provider_id === "deepseek" &&
            numericField("Peak request percentage", "peak_request_percentage", true)}
          {form.provider_id === "mistral" && Number(form.batch_request_percentage ?? 0) > 0 &&
            Number(form.cached_input_tokens_per_request ?? 0) > 0 && (
              <p className="text-xs text-muted-foreground">
                Mistral cached input and batch pricing cannot be combined in this estimate.
              </p>
            )}

          <div className="flex flex-wrap gap-2">
            <button
              disabled={isSaving}
              className="rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground disabled:opacity-60"
            >
              {isSaving ? "Saving?" : editingId ? "Update workload" : "Save workload"}
            </button>
            <button
              type="button"
              disabled={isEstimating}
              onClick={() => void estimateDraft()}
              className="rounded-md border px-4 py-2 text-sm disabled:opacity-60"
            >
              {isEstimating ? "Estimating?" : "Estimate draft"}
            </button>
            {editingId && (
              <button
                type="button"
                onClick={() => { setEditingId(undefined); setForm(blank); }}
                className="rounded-md px-3 py-2 text-sm"
              >
                Cancel
              </button>
            )}
          </div>
        </form>

        <section className="grid content-start gap-4">
          <div className="rounded-xl border bg-card p-5">
            <h2 className="text-lg font-semibold">Saved workloads</h2>
            {isLoading ? (
              <p role="status" className="mt-3 text-sm text-muted-foreground">Loading workloads?</p>
            ) : workloads.length === 0 ? (
              <p className="mt-3 text-sm text-muted-foreground">No saved workloads yet.</p>
            ) : (
              <ul className="mt-3 divide-y">
                {workloads.map((workload) => (
                  <li key={workload.id} className="flex items-center justify-between gap-3 py-3">
                    <div>
                      <p className="font-medium">{workload.name}</p>
                      <p className="text-xs text-muted-foreground">
                        {workload.provider_id} ? {workload.model_id} ? {workload.monthly_requests.toLocaleString()} requests/month
                      </p>
                    </div>
                    <div className="flex gap-2">
                      <button
                        disabled={isEstimating}
                        aria-label={`Estimate ${workload.name}`}
                        onClick={() => void estimateSaved(workload.id)}
                        className="rounded px-2 py-1 text-xs hover:bg-muted"
                      >
                        Estimate
                      </button>
                      <button
                        aria-label={`Edit ${workload.name}`}
                        onClick={() => editWorkload(workload)}
                        className="rounded p-2 hover:bg-muted"
                      >
                        <Pencil aria-hidden="true" className="size-4" />
                      </button>
                      <button
                        aria-label={`Delete ${workload.name}`}
                        onClick={() => void removeWorkload(workload.id)}
                        className="rounded p-2 hover:bg-muted"
                      >
                        <Trash2 aria-hidden="true" className="size-4" />
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="rounded-xl border bg-card p-5">
            <h2 className="text-lg font-semibold">Estimate history</h2>
            {isLoading ? (
              <p role="status" className="mt-3 text-sm text-muted-foreground">Loading estimates?</p>
            ) : estimates.length === 0 ? (
              <p className="mt-3 text-sm text-muted-foreground">No estimates yet.</p>
            ) : (
              <ul className="mt-3 divide-y">
                {estimates.map((estimate) => (
                  <li key={estimate.id} className="flex items-center justify-between gap-3 py-2 text-sm">
                    <span>{estimate.pricing_version} ? ${estimate.monthly_total_usd}/month</span>
                    <button className="rounded border px-2 py-1" onClick={() => void openEstimate(estimate.id)}>
                      Open snapshot
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <EstimateHistoryChart workloads={workloads} />

          {selectedEstimate && (
            <div className="rounded-xl border bg-card p-5">
              <h2 className="font-semibold">Estimate ? ${selectedEstimate.monthly_total_usd}/month</h2>
              <p className="text-sm text-muted-foreground">
                ${selectedEstimate.annual_total_usd}/year ? {selectedEstimate.pricing_version} ? effective {selectedEstimate.pricing_effective_date}
              </p>
              <ul className="mt-3 space-y-1 text-sm">
                {selectedEstimate.breakdown.map((line, index) => (
                  <li key={`${line.component}-${index}`} className="flex justify-between">
                    <span>{line.component}</span><span>${line.monthly_cost_usd}</span>
                  </li>
                ))}
              </ul>
              <p className="mt-3 text-xs text-muted-foreground">
                Source: <a className="underline" href={selectedEstimate.pricing_snapshot.source} target="_blank" rel="noreferrer">
                  {selectedEstimate.pricing_snapshot.source}
                </a>
              </p>
            </div>
          )}
        </section>
      </div>
    </main>
  );
}
