import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import WorkloadsPage from "./page";
import {
  deleteWorkload,
  estimateSavedWorkload,
  estimateWorkload,
  getEstimate,
  getEstimates,
  getCatalog,
  getWorkloads,
  saveWorkload,
} from "@/lib/api-client";
import type { Catalog, Estimate, Workload } from "@/lib/api-client";

vi.mock("next/link", () => ({
  default: ({ href, children }: { href: string; children: React.ReactNode }) => <a href={href}>{children}</a>,
}));
vi.mock("@/lib/api-client", () => ({
  deleteWorkload: vi.fn(), estimateSavedWorkload: vi.fn(), estimateWorkload: vi.fn(),
  getEstimate: vi.fn(), getEstimates: vi.fn(), getCatalog: vi.fn(), getWorkloads: vi.fn(), saveWorkload: vi.fn(),
  getCurrentAccount: vi.fn().mockResolvedValue({ id: 1, email: "test@example.com" }),
  getEstimateAnalytics: vi.fn().mockResolvedValue([]),
}));

const catalog = {
  catalog_version: "test-catalog",
  models: [
    { provider_id: "openai", provider_name: "OpenAI", model_id: "gpt-6-luna", display_name: "GPT-6 Luna", context_limit: 1000000, quality_tier: "smallest", supported_tasks: ["chat"], pricing: [] },
    { provider_id: "deepseek", provider_name: "DeepSeek", model_id: "deepseek-flash", display_name: "DeepSeek Flash", context_limit: 1000000, quality_tier: "mid_tier", supported_tasks: ["chat"], pricing: [] },
  ],
} as Catalog;
const workload = {
  id: 7, name: "Support bot", provider_id: "openai", model_id: "gpt-6-luna", monthly_requests: 1000,
  avg_input_tokens: 1000, avg_output_tokens: 500, cached_input_tokens_per_request: 0,
  cache_write_tokens_per_request: 0, cache_write_ttl: null, batch_request_percentage: 0,
  peak_request_percentage: null, average_cache_storage_hours: null,
  task_type: "chat", quality_requirement: "good_enough", repeated_prefix_percentage: 0,
  created_at: "2026-12-20T00:00:00Z", updated_at: "2026-12-20T00:00:00Z",
} as Workload;
const estimate = {
  id: 3, workload_id: 7, created_at: "2026-12-20T00:00:00Z", pricing_version: "openai-rate-v1",
  pricing_effective_date: "2026-12-20", currency: "USD", monthly_total_usd: "1.23", annual_total_usd: "14.76",
  breakdown: [{ component: "Input", monthly_cost_usd: "0.80", unit: "USD per 1M tokens", rate_per_million_usd: "0.10" }],
  assumptions: [], workload_snapshot: {},
  pricing_snapshot: { version: "openai-rate-v1", effective_from: "2026-12-20", effective_to: null,
    currency: "USD", source: "https://example.com/pricing", unit: "USD per 1M tokens", provider_id: "openai",
    model_id: "gpt-6-luna", display_name: "GPT-6 Luna", catalog_version: "test-catalog" },
} as Estimate;

afterEach(cleanup);

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(getCatalog).mockResolvedValue(catalog);
  vi.mocked(getWorkloads).mockResolvedValue([]);
  vi.mocked(getEstimates).mockResolvedValue([]);
  vi.mocked(getEstimate).mockResolvedValue(estimate);
  vi.mocked(saveWorkload).mockResolvedValue(workload);
  vi.mocked(deleteWorkload).mockResolvedValue(undefined);
  vi.mocked(estimateWorkload).mockResolvedValue(estimate);
  vi.mocked(estimateSavedWorkload).mockResolvedValue(estimate);
});

describe("workload management", () => {
  it("creates a workload from validated form fields", async () => {
    render(<WorkloadsPage />);
    await screen.findByText("No saved workloads yet.");
    fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Support bot" } });
    fireEvent.click(screen.getByRole("button", { name: "Save workload" }));
    await waitFor(() => expect(saveWorkload).toHaveBeenCalled());
    expect(vi.mocked(saveWorkload).mock.calls[0][0]).toMatchObject({
      name: "Support bot", provider_id: "openai", model_id: "gpt-6-luna", monthly_requests: 10000,
    });
  });

  it("edits and deletes a saved workload", async () => {
    vi.mocked(getWorkloads).mockResolvedValue([workload]);
    render(<WorkloadsPage />);
    const editButton = await screen.findByRole("button", { name: "Edit Support bot" });
    const row = editButton.closest("li");
    const listItem = row;
    expect(listItem).not.toBeNull();
    fireEvent.click(within(listItem as HTMLElement).getByRole("button", { name: "Edit Support bot" }));
    expect(await screen.findByRole("heading", { name: "Edit workload" })).toBeTruthy();
    const user = userEvent.setup();
    const nameInput = screen.getByRole("textbox", { name: "Name" });
    await user.clear(nameInput);
    await user.type(nameInput, "Support bot v2");
    await user.click(screen.getByRole("button", { name: "Update workload" }));
    await waitFor(() => expect(saveWorkload).toHaveBeenCalledWith(expect.objectContaining({ name: "Support bot v2" }), 7));
    fireEvent.click(within(listItem as HTMLElement).getByRole("button", { name: "Delete Support bot" }));
    await waitFor(() => expect(deleteWorkload).toHaveBeenCalledWith(7));
  });

  it("renders a saved estimate breakdown and source", async () => {
    vi.mocked(getWorkloads).mockResolvedValue([workload]);
    vi.mocked(getEstimates).mockResolvedValue([estimate]);
    render(<WorkloadsPage />);
    const estimateButton = await screen.findByRole("button", { name: "Estimate Support bot" });
    fireEvent.click(within(estimateButton.closest("li") as HTMLElement).getByRole("button", { name: "Estimate Support bot" }));
    expect(await screen.findByText("Estimate ? $1.23/month")).toBeTruthy();
    expect(screen.getByText("Input")).toBeTruthy();
    expect(screen.getByRole("link", { name: "https://example.com/pricing" }).getAttribute("href")).toBe("https://example.com/pricing");
    fireEvent.click(screen.getByRole("button", { name: "Open snapshot" }));
    await waitFor(() => expect(getEstimate).toHaveBeenCalledWith(3));
  });

  it("switches provider and shows only its applicable assumptions", async () => {
    render(<WorkloadsPage />);
    await screen.findByText("No saved workloads yet.");
    fireEvent.change(screen.getByLabelText("Provider"), { target: { value: "deepseek" } });
    expect((screen.getByLabelText("Model") as HTMLSelectElement).value).toBe("deepseek-flash");
    expect(screen.getByLabelText("Peak request percentage").hasAttribute("required")).toBe(true);
    expect(screen.queryByLabelText("Batch request percentage")).toBeNull();
    expect(screen.queryByLabelText("Cache write tokens per request")).toBeNull();
  });

  it("blocks an invalid workload name in the browser", async () => {
    render(<WorkloadsPage />);
    await screen.findByText("No saved workloads yet.");
    fireEvent.click(screen.getByRole("button", { name: "Save workload" }));
    expect(saveWorkload).not.toHaveBeenCalled();
  });

  it("shows API failures to the user", async () => {
    vi.mocked(getCatalog).mockRejectedValue(new Error("API unavailable"));
    render(<WorkloadsPage />);
    expect((await screen.findByRole("alert")).textContent).toContain("API unavailable");
  });
});
