import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import IntakePage from "./page";
import { getRecommendations, getCurrentAccount, parseIntake, simulateOptimization } from "@/lib/api-client";

vi.mock("next/link", () => ({
  default: ({ href, children }: { href: string; children: React.ReactNode }) => <a href={href}>{children}</a>,
}));
vi.mock("@/lib/api-client", () => ({
  createPublicReport: vi.fn(),
  emailReport: vi.fn(),
  getCatalog: vi.fn().mockResolvedValue({ catalog_version: "test", models: [] }),
  getRecommendations: vi.fn(),
  getCurrentAccount: vi.fn().mockResolvedValue({ id: 1, email: "test@example.com" }),
  getWorkloads: vi.fn().mockResolvedValue([]),
  getWorkloadGroups: vi.fn().mockResolvedValue([]),
  parseIntake: vi.fn(),
  simulateOptimization: vi.fn(),
}));

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe("natural-language intake", () => {
  it("keeps the intake page available when no account session exists", async () => {
    vi.mocked(getCurrentAccount).mockRejectedValueOnce(new Error("Sign in to continue"));
    render(<IntakePage />);
    expect(await screen.findByRole("heading", { name: "Describe your AI workload" })).toBeTruthy();
    expect(screen.getByLabelText("Application and expected usage")).toBeTruthy();
    expect(screen.queryByText("Checking secure session…")).toBeNull();
  });

  it("lets the user review extracted values before requesting cost-compatible models", async () => {
    vi.mocked(parseIntake).mockResolvedValue({
      workload: {
        name: "Support assistant",
        application_purpose: "customer support",
        monthly_requests: 12000,
        avg_input_tokens: 2000,
        avg_output_tokens: 400,
        task_type: "chat",
        quality_requirement: "good_enough",
        repeated_prefix_percentage: "0",
        cached_input_tokens_per_request: null,
        cache_write_tokens_per_request: null,
        batch_request_percentage: null,
        peak_request_percentage: null,
      },
      missing_fields: [],
      clarification_questions: [],
      validation_issues: [],
      inferred_fields: ["name"],
      extraction_method: "deterministic",
      notice: "Review values.",
    });
    vi.mocked(getRecommendations).mockResolvedValue({
      missing_fields: [],
      clarification_questions: [],
      excluded_models: [],
      capability_evidence: "No verified task capability data.",
      reasoning_mode: "openrouter",
      reasoning_notice: "OpenRouter selected the ordering.",
      eligibility_status: "eligible",
      eligibility_notice: "",
      recommendations: [{
        provider_id: "openai",
        model_id: "gpt-6-luna",
        display_name: "GPT-6 Luna",
        pricing_version: "openai-gpt-6-luna-2026-12",
        monthly_total_usd: "4.20",
        annual_total_usd: "50.40",
        explanation: "Pricing strategy accepts this workload.",
        compatible_pricing_features: ["catalogued pricing"],
        capability_matches: [],
        trade_offs: ["Lowest estimated monthly cost."],
        ranking: 1,
        reasoning: "Ranked using verified pricing metadata.",
        limitations: ["Task quality evidence unavailable."],
      }, {
        provider_id: "mistral",
        model_id: "mistral-5-flash",
        display_name: "Mistral 5 Flash",
        pricing_version: "mistral-5-flash-2026-12",
        monthly_total_usd: "8.00",
        annual_total_usd: "96.00",
        explanation: "Alternative catalog price.",
        compatible_pricing_features: ["catalogued pricing"],
        capability_matches: [],
        trade_offs: [],
        ranking: 2,
        reasoning: "Alternative candidate.",
        limitations: ["Task capability unknown."],
      }],
    });

    render(<IntakePage />);
    await screen.findByLabelText("Application and expected usage");
    fireEvent.change(screen.getByLabelText("Application and expected usage"), {
      target: { value: "A support assistant expects 12k requests/month" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Extract workload" }));
    expect(await screen.findByDisplayValue("12000")).toBeTruthy();
    fireEvent.change(screen.getAllByLabelText("Input tokens per request")[0], { target: { value: "2500" } });
    fireEvent.click(screen.getByRole("button", { name: "Compare compatible models" }));
    await waitFor(() => expect(getRecommendations).toHaveBeenCalledWith(expect.objectContaining({ avg_input_tokens: 2500 })));
    expect((await screen.findAllByText(/GPT-6 Luna/)).length).toBeGreaterThan(0);
    expect(screen.getByText("No verified task capability data.")).toBeTruthy();
    expect(screen.getByRole("status").textContent).toContain("deterministic model ranking");
    expect(screen.getByText("Trade-off: Lowest estimated monthly cost.")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Baseline model"), { target: { value: "openai/gpt-6-luna" } });
    fireEvent.change(screen.getByLabelText("Alternative model"), { target: { value: "mistral/mistral-5-flash" } });
    vi.mocked(simulateOptimization).mockResolvedValue({
      baseline_provider_id: "openai",
      baseline_model_id: "gpt-6-luna",
      baseline: { monthly_total_usd: "4.20", annual_total_usd: "50.40", pricing_versions: ["openai-gpt-6-luna-2026-12"] },
      prompt_caching: { available: true, monthly_total_usd: "2.10", annual_total_usd: "25.20", monthly_savings_usd: "2.10", annual_savings_usd: "25.20", savings_percentage: "50", pricing_versions: ["openai-gpt-6-luna-2026-12"], assumptions: ["cache assumptions"], limitations: [], exclusions: [] },
      batch_processing: { available: true, monthly_total_usd: "3.15", annual_total_usd: "37.80", monthly_savings_usd: "1.05", annual_savings_usd: "12.60", savings_percentage: "25", pricing_versions: ["openai-gpt-6-luna-2026-12"], assumptions: ["batch assumptions"], limitations: [], exclusions: [] },
      model_routing: { available: true, monthly_total_usd: "4.20", annual_total_usd: "50.40", monthly_savings_usd: "0", annual_savings_usd: "0", savings_percentage: "0", pricing_versions: ["openai-gpt-6-luna-2026-12"], assumptions: [], limitations: [], exclusions: [] },
      combined: { available: true, monthly_total_usd: "1.58", annual_total_usd: "18.96", monthly_savings_usd: "2.62", annual_savings_usd: "31.44", savings_percentage: "62.38", pricing_versions: ["openai-gpt-6-luna-2026-12"], assumptions: ["combined"], limitations: [], exclusions: [] },
      meterline: { available: true, monthly_total_usd: "3.36", annual_total_usd: "40.32", monthly_savings_usd: "0.84", annual_savings_usd: "10.08", savings_percentage: "20", pricing_versions: [], assumptions: [], limitations: [], exclusions: [] },
      combined_with_meterline: { available: true, monthly_total_usd: "1.26", annual_total_usd: "15.12", monthly_savings_usd: "2.94", annual_savings_usd: "35.28", savings_percentage: "70", pricing_versions: [], assumptions: [], limitations: [], exclusions: [] },
      workload_results: [],
      capability_evidence: "Unknown capabilities.",
    });
    fireEvent.click(screen.getByRole("button", { name: "Evaluate optimization scenarios" }));
    expect(await screen.findByText(/\$1.58\/month/)).toBeTruthy();
    expect(await screen.findByText(/Selected alternative at 100% traffic/)).toBeTruthy();
    expect(simulateOptimization).toHaveBeenCalledTimes(2);
  });
});
