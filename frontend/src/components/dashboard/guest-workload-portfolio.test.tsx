import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { GuestWorkloadPortfolio } from "./guest-workload-portfolio";
import { createPublicReport, getCatalog, getRecommendations, simulateOptimization } from "@/lib/api-client";

vi.mock("@/lib/api-client", () => ({
  createPublicReport: vi.fn(),
  emailReport: vi.fn(),
  getCatalog: vi.fn(),
  getRecommendations: vi.fn(),
  simulateOptimization: vi.fn(),
}));

afterEach(() => {
  cleanup();
  localStorage.clear();
  vi.clearAllMocks();
});

const recommendation = {
  missing_fields: [], clarification_questions: [], excluded_models: [], capability_evidence: "Unknown evidence.",
  reasoning_mode: "deterministic_fallback", reasoning_notice: "Deterministic ranking.", eligibility_status: "eligible", eligibility_notice: "",
  recommendations: [{ provider_id: "openai", model_id: "gpt-6-luna", display_name: "GPT-6 Luna", pricing_version: "test-v1", monthly_total_usd: "2.00", annual_total_usd: "24.00", explanation: "Catalogued price.", compatible_pricing_features: [], capability_matches: [], trade_offs: [], ranking: 1, reasoning: "Lowest compatible cost.", limitations: ["Quality evidence unknown."] }],
};

const optimization = {
  baseline_provider_id: "openai", baseline_model_id: "gpt-6-luna",
  baseline: { monthly_total_usd: "4.00", annual_total_usd: "48.00", pricing_versions: ["test-v1"] },
  combined_with_meterline: { available: true, monthly_total_usd: "3.20", annual_total_usd: "38.40" },
  workload_results: [
    { name: "Workload 1", baseline: { monthly_total_usd: "2.00", annual_total_usd: "24.00", pricing_versions: ["test-v1"] } },
    { name: "Workload 2", baseline: { monthly_total_usd: "2.00", annual_total_usd: "24.00", pricing_versions: ["test-v1"] } },
  ],
} as never;

describe("guest workload portfolio", () => {
  it("adds lines, calculates through backend APIs, and saves a public snapshot without a lead", async () => {
    vi.mocked(getCatalog).mockResolvedValue({
      catalog_version: "test-v1",
      models: [
        { provider_id: "openai", model_id: "gpt-6-luna", display_name: "GPT-6 Luna" },
        { provider_id: "mistral", model_id: "mistral-5-flash", display_name: "Mistral 5 Flash" },
      ],
    } as never);
    vi.mocked(getRecommendations).mockResolvedValue(recommendation as never);
    vi.mocked(simulateOptimization).mockResolvedValue(optimization);
    vi.mocked(createPublicReport).mockResolvedValue({
      report_id: 7,
      public_url: "https://example.test/reports/a-secure-public-token-value-long-enough",
      management_token: "a-private-management-token-value-long-enough",
      expires_at: "2027-01-21T00:00:00Z",
      report: {} as never,
    });

    render(<GuestWorkloadPortfolio />);
    await screen.findByRole("option", { name: "GPT-6 Luna" });
    fireEvent.click(screen.getByRole("button", { name: "Add workload line" }));
    expect(screen.getByRole("heading", { name: "Workload line 2" })).toBeTruthy();
    fireEvent.change(screen.getAllByLabelText("Name")[1], { target: { value: "Nightly summary" } });
    fireEvent.click(screen.getByRole("button", { name: "Calculate portfolio" }));

    await waitFor(() => expect(simulateOptimization).toHaveBeenCalledOnce());
    expect(simulateOptimization).toHaveBeenCalledWith(expect.objectContaining({ workload_lines: expect.arrayContaining([expect.objectContaining({ name: "Nightly summary" })]) }));
    expect(getRecommendations).toHaveBeenCalledTimes(2);
    expect(await screen.findByText(/Baseline \$4\.00\/month/)).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Save and share results" }));
    await waitFor(() => expect(createPublicReport).toHaveBeenCalledOnce());
    expect(vi.mocked(createPublicReport).mock.calls[0][0]).toMatchObject({ workloads: expect.any(Array), lead: undefined });
    expect(await screen.findByRole("link", { name: /reports\/a-secure/ })).toBeTruthy();
  });
});
