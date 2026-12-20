import type { paths } from "@/types/api";
export type HealthResponse = paths["/api/v1/health"]["get"]["responses"][200]["content"]["application/json"];
const apiBaseUrl = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${apiBaseUrl}/api/v1${path}`, { ...init, headers: { Accept: "application/json", ...(init?.body ? { "Content-Type": "application/json" } : {}), ...init?.headers } });
  if (!response.ok) { const body = await response.json().catch(() => null); throw new Error(body?.detail ?? `Request failed (${response.status})`); }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}
export const getHealth = (signal?: AbortSignal): Promise<HealthResponse> => request("/health", { signal });
export type Catalog = paths["/api/v1/catalog"]["get"]["responses"][200]["content"]["application/json"];
export type Workload = paths["/api/v1/workloads"]["get"]["responses"][200]["content"]["application/json"][number];
export type WorkloadPayload = paths["/api/v1/workloads"]["post"]["requestBody"]["content"]["application/json"];
export type Estimate = paths["/api/v1/estimates"]["post"]["responses"][201]["content"]["application/json"];
export const getCatalog = () => request<Catalog>("/catalog");
export const getWorkloads = () => request<Workload[]>("/workloads");
export const saveWorkload = (value: WorkloadPayload, id?: number) => request<Workload>(id ? `/workloads/${id}` : "/workloads", { method: id ? "PUT" : "POST", body: JSON.stringify(value) });
export const deleteWorkload = (id: number) => request<void>(`/workloads/${id}`, { method: "DELETE" });
export const estimateWorkload = (value: WorkloadPayload) => request<Estimate>("/estimates", { method: "POST", body: JSON.stringify(value) });

export const estimateSavedWorkload = (id: number) => request<Estimate>(`/workloads/${id}/estimates`, { method: "POST" });

export type EstimateList = paths["/api/v1/estimates"]["get"]["responses"][200]["content"]["application/json"];
export const getEstimates = (workloadId?: number) => request<EstimateList>(`/estimates${workloadId ? `?workload_id=${workloadId}` : ""}`);
export const getEstimate = (id: number) => request<Estimate>(`/estimates/${id}`);
