import type { paths } from "@/types/api";
export type HealthResponse = paths["/api/v1/health"]["get"]["responses"][200]["content"]["application/json"];
const apiBaseUrl = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
export class ApiError extends Error { constructor(message: string, readonly status: number) { super(message); } }
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${apiBaseUrl}/api/v1${path}`, { credentials: "include", ...init, headers: { Accept: "application/json", ...(init?.body ? { "Content-Type": "application/json" } : {}), ...init?.headers } });
  if (!response.ok) { const body = await response.json().catch(() => null); throw new ApiError(body?.detail ?? `Request failed (${response.status})`, response.status); }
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

export type IntakeParseResponse = paths["/api/v1/intake/parse"]["post"]["responses"][200]["content"]["application/json"];
export type IntakeDraft = IntakeParseResponse["workload"];
export type RecommendationResponse = paths["/api/v1/recommendations"]["post"]["responses"][200]["content"]["application/json"];
export const parseIntake = (description: string) => request<IntakeParseResponse>("/intake/parse", { method: "POST", body: JSON.stringify({ description }) });
export const getRecommendations = (workload: IntakeDraft) => request<RecommendationResponse>("/recommendations", { method: "POST", body: JSON.stringify({ workload }) });
export type OptimizationRequest = paths["/api/v1/optimizations/simulate"]["post"]["requestBody"]["content"]["application/json"];
export type OptimizationResponse = paths["/api/v1/optimizations/simulate"]["post"]["responses"][200]["content"]["application/json"];
export const simulateOptimization = (value: OptimizationRequest) => request<OptimizationResponse>("/optimizations/simulate", { method: "POST", body: JSON.stringify(value) });
export type ReportCreate = paths["/api/v1/reports"]["post"]["requestBody"]["content"]["application/json"];
export type ReportCreated = paths["/api/v1/reports"]["post"]["responses"][201]["content"]["application/json"];
export type PublicReportCreate = paths["/api/v1/public/reports"]["post"]["requestBody"]["content"]["application/json"];
export type PublicReport = paths["/api/v1/public/reports/{token}"]["get"]["responses"][200]["content"]["application/json"];
export const createReport = (value: ReportCreate) => request<ReportCreated>("/reports", { method: "POST", body: JSON.stringify(value) });
export const createPublicReport = (value: PublicReportCreate) => request<ReportCreated>("/public/reports", { method: "POST", body: JSON.stringify(value) });
export const emailReport = (reportId: number, managementToken: string, publicUrl: string, recipient?: string) => request<{ status: string }>(`/reports/${reportId}/email`, { method: "POST", headers: { "X-Report-Management-Token": managementToken }, body: JSON.stringify({ public_url: publicUrl, recipient: recipient || null }) });
export const getPublicReport = (token: string) => request<PublicReport>(`/public/reports/${encodeURIComponent(token)}`);

export type WorkloadGroupLine = WorkloadPayload & { id: number; position: number };
export type WorkloadGroup = { id: number; name: string; lines: WorkloadGroupLine[] };
export const getWorkloadGroups = () => request<WorkloadGroup[]>("/workload-groups");
export const getWorkloadGroup = (id: number) => request<WorkloadGroup>(`/workload-groups/${id}`);
export const createWorkloadGroup = (name: string, lines: WorkloadPayload[]) => request<WorkloadGroup>("/workload-groups", { method: "POST", body: JSON.stringify({ name, lines }) });
export const updateWorkloadGroup = (id: number, name: string, lines: WorkloadPayload[]) => request<WorkloadGroup>(`/workload-groups/${id}`, { method: "PUT", body: JSON.stringify({ name, lines }) });
export const addWorkloadGroupLine = (id: number, workload: WorkloadPayload, position?: number) => request<WorkloadGroupLine>(`/workload-groups/${id}/lines`, { method: "POST", body: JSON.stringify({ workload, position }) });
export const updateWorkloadGroupLine = (groupId: number, lineId: number, workload: WorkloadPayload) => request<WorkloadGroupLine>(`/workload-groups/${groupId}/lines/${lineId}`, { method: "PUT", body: JSON.stringify(workload) });
export const deleteWorkloadGroupLine = (groupId: number, lineId: number) => request<void>(`/workload-groups/${groupId}/lines/${lineId}`, { method: "DELETE" });
export const reorderWorkloadGroupLines = (groupId: number, lineIds: number[]) => request<WorkloadGroupLine[]>(`/workload-groups/${groupId}/lines/order`, { method: "PUT", body: JSON.stringify(lineIds) });

export type Account = { id: number; email: string; account_type: "individual" | "business"; organization_id: number | null; organization_name: string | null; email_verified: boolean };
export type AuthMessage = { message: string; email_delivery_configured?: boolean | null };
export const registerAccount = (value: { email: string; password: string; account_type: "individual" | "business"; organization_name?: string | null }) => request<AuthMessage>("/auth/register", { method: "POST", body: JSON.stringify(value) });
export const loginAccount = (email: string, password: string) => request<Account>("/auth/login", { method: "POST", body: JSON.stringify({ email, password }) });
export const logoutAccount = () => request<AuthMessage>("/auth/logout", { method: "POST" });
export const getCurrentAccount = () => request<Account>("/auth/me");
export const requestPasswordReset = (email: string) => request<AuthMessage>("/auth/forgot-password", { method: "POST", body: JSON.stringify({ email }) });
export const resetAccountPassword = (token: string, newPassword: string) => request<AuthMessage>("/auth/reset-password", { method: "POST", body: JSON.stringify({ token, new_password: newPassword }) });

export type EstimateAnalyticsPoint = paths["/api/v1/analytics/estimates"]["get"]["responses"][200]["content"]["application/json"][number];
export const getEstimateAnalytics = (days = 90, workloadId?: number, providerId?: string) => {
  const query = new URLSearchParams({ days: String(days) });
  if (workloadId != null) query.set("workload_id", String(workloadId));
  if (providerId) query.set("provider_id", providerId);
  return request<EstimateAnalyticsPoint[]>(`/analytics/estimates?${query}`);
};

export type OrganizationWorkspace = paths["/api/v1/organizations/workspace"]["get"]["responses"][200]["content"]["application/json"];
export type OrganizationInvitation = paths["/api/v1/organizations/invitations"]["post"]["responses"][201]["content"]["application/json"];
export type AnalyticsDashboard = paths["/api/v1/analytics/dashboard"]["get"]["responses"][200]["content"]["application/json"];
export type PublicDemo = paths["/api/v1/public/demo"]["get"]["responses"][200]["content"]["application/json"];
export const getPublicDemo = () => request<PublicDemo>("/public/demo");
export const getDashboardAnalytics = (options: { days: number; aggregation: "day" | "week" | "month"; workloadId?: number; workloadName?: string; providerId?: string }) => {
  const query = new URLSearchParams({ days: String(options.days), aggregation: options.aggregation });
  if (options.workloadId != null) query.set("workload_id", String(options.workloadId));
  if (options.workloadName) query.set("workload_name", options.workloadName);
  if (options.providerId) query.set("provider_id", options.providerId);
  return request<AnalyticsDashboard>(`/analytics/dashboard?${query}`);
};
export const getOrganizationWorkspace = () => request<OrganizationWorkspace>("/organizations/workspace");
export const inviteOrganizationMember = (email: string, role: "admin" | "member") => request<OrganizationInvitation>("/organizations/invitations", { method: "POST", body: JSON.stringify({ email, role }) });
export const revokeOrganizationInvitation = (invitationId: number) => request<void>(`/organizations/invitations/${invitationId}`, { method: "DELETE" });
export const updateOrganizationMemberRole = (userId: number, role: "admin" | "member") => request<{ message: string }>(`/organizations/members/${userId}`, { method: "PATCH", body: JSON.stringify({ role }) });
export const removeOrganizationMember = (userId: number) => request<void>(`/organizations/members/${userId}`, { method: "DELETE" });
export const acceptOrganizationInvitation = (token: string) => request<{ message: string }>("/organizations/invitations/accept", { method: "POST", body: JSON.stringify({ token }) });
export const rejectOrganizationInvitation = (token: string) => request<{ message: string }>("/organizations/invitations/reject", { method: "POST", body: JSON.stringify({ token }) });
