import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ResultsDashboard } from "./results-dashboard";
import { PublicReportView } from "./public-report-view";
import { createReport, emailReport, getPublicReport } from "@/lib/api-client";

vi.mock("@/lib/api-client", () => ({
  createReport: vi.fn(),
  createPublicReport: vi.fn(),
  emailReport: vi.fn(),
  getCurrentAccount: vi.fn().mockResolvedValue({ id: 4, email: "signed-in@example.com" }),
  getPublicReport: vi.fn(),
}));

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

const optimization = {
  baseline_provider_id: "openai",
  baseline_model_id: "gpt-6-luna",
  baseline: { monthly_total_usd: "12", annual_total_usd: "144", pricing_versions: ["price-v1"] },
  prompt_caching: { available: true, monthly_total_usd: "8", annual_total_usd: "96", monthly_savings_usd: "4", annual_savings_usd: "48", savings_percentage: "33.33", pricing_versions: ["price-v1"], assumptions: [], limitations: [], exclusions: [] },
  batch_processing: { available: true, monthly_total_usd: "6", annual_total_usd: "72", monthly_savings_usd: "6", annual_savings_usd: "72", savings_percentage: "50", pricing_versions: ["price-v1"], assumptions: [], limitations: [], exclusions: [] },
  model_routing: { available: true, monthly_total_usd: "10", annual_total_usd: "120", monthly_savings_usd: "2", annual_savings_usd: "24", savings_percentage: "16.67", pricing_versions: ["price-v1"], assumptions: [], limitations: [], exclusions: [] },
  combined: { available: true, monthly_total_usd: "4", annual_total_usd: "48", monthly_savings_usd: "8", annual_savings_usd: "96", savings_percentage: "66.67", pricing_versions: ["price-v1"], assumptions: [], limitations: [], exclusions: [] },
  meterline: { available: true, monthly_total_usd: "9.60", annual_total_usd: "115.20", monthly_savings_usd: "2.40", annual_savings_usd: "28.80", savings_percentage: "20", eligible_capacity_percentage: "100", eligible_capacity_cost_monthly_usd: "12", capacity_discount_percentage: "20", capacity_discount_monthly_usd: "2.40", pricing_versions: ["price-v1"], assumptions: [], limitations: [], exclusions: [] },
  combined_with_meterline: { available: true, monthly_total_usd: "3.20", annual_total_usd: "38.40", monthly_savings_usd: "8.80", annual_savings_usd: "105.60", savings_percentage: "73.33", eligible_capacity_percentage: "100", eligible_capacity_cost_monthly_usd: "4", capacity_discount_percentage: "20", capacity_discount_monthly_usd: "0.80", pricing_versions: ["price-v1"], assumptions: [], limitations: [], exclusions: [] },
  capability_evidence: "Capability evidence is unknown.",
};

const recommendation = {
  missing_fields: [],
  clarification_questions: [],
  excluded_models: [],
  capability_evidence: "Unknown.",
  reasoning_mode: "deterministic_fallback",
  reasoning_notice: "Offline.",
  recommendations: [{
    provider_id: "openai",
    model_id: "gpt-6-luna",
    display_name: "GPT-6 Luna",
    pricing_version: "price-v1",
    monthly_total_usd: "12",
    annual_total_usd: "144",
    explanation: "Lowest priced.",
    compatible_pricing_features: ["catalogued pricing"],
    capability_matches: [],
    trade_offs: [],
    ranking: 1,
    reasoning: "Pricing comparison.",
    limitations: ["Capability unknown."],
  }],
};

describe("results dashboard", () => {
  it("saves a report and lead, then emails its public link", async () => {
    vi.mocked(createReport).mockResolvedValue({
      report_id: 42,
      public_url: "https://lecortar.example/reports/secure-token-value-that-is-long-enough",
      management_token: "private-management-token-value-long-enough",
      expires_at: "2027-01-21T00:00:00Z",
      report: {} as never,
    });
    vi.mocked(emailReport).mockResolvedValue({ status: "sent" });
    render(<ResultsDashboard
      workload={{ name: "Usage", provider_id: "openai", model_id: "gpt-6-luna", monthly_requests: 1000, avg_input_tokens: 1000, avg_output_tokens: 500 } as never}
      recommendationInput={{ monthly_requests: 1000, avg_input_tokens: 1000, avg_output_tokens: 500 } as never}
      recommendations={recommendation as never}
      optimizationRequest={{ workload: {} } as never}
      optimization={optimization as never}
    />);
    expect(screen.getByRole("heading", { name: "Meterline committed capacity" })).toBeTruthy();
    expect(screen.getByText(/20% capacity discount: \$2\.4000 per month/)).toBeTruthy();
    expect(screen.getByText(/limited modeled optimization opportunities/)).toBeTruthy();

    fireEvent.change(screen.getByLabelText("Name (optional)"), { target: { value: "A User" } });
    fireEvent.change(screen.getByLabelText("Email (optional)"), { target: { value: "user@example.com" } });
    fireEvent.click(screen.getByRole("button", { name: "Save and share report" }));
    await waitFor(() => expect(createReport).toHaveBeenCalledOnce());
    expect(vi.mocked(createReport).mock.calls[0][0]).toMatchObject({
      lead: { name: "A User", email: "user@example.com", company: null },
      workload: { name: "Usage", provider_id: "openai" },
    });
    expect(await screen.findByDisplayValue("https://lecortar.example/reports/secure-token-value-that-is-long-enough")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Send report email" }));
    await waitFor(() => expect(emailReport).toHaveBeenCalledWith(42, "private-management-token-value-long-enough", "https://lecortar.example/reports/secure-token-value-that-is-long-enough", "user@example.com"));
    expect((await screen.findByRole("status")).textContent).toContain("Report email sent");
  });

  it("shows the Meterline offer only above the $1,000 monthly threshold", () => {
    const props = {
      workload: { name: "Usage", provider_id: "openai", model_id: "gpt-6-luna", monthly_requests: 1000, avg_input_tokens: 1000, avg_output_tokens: 500 } as never,
      recommendationInput: { monthly_requests: 1000, avg_input_tokens: 1000, avg_output_tokens: 500 } as never,
      recommendations: recommendation as never,
      optimizationRequest: { workload: {} } as never,
      optimization: { ...optimization, baseline: { ...optimization.baseline, monthly_total_usd: "1000" } } as never,
    };
    const { rerender } = render(<ResultsDashboard {...props} />);
    expect(screen.queryByText(/workload exceeds \$1,000\/month/)).toBeNull();
    rerender(<ResultsDashboard {...props} optimization={{ ...optimization, baseline: { ...optimization.baseline, monthly_total_usd: "1000.01" } } as never} />);
    expect(screen.getByText(/workload exceeds \$1,000\/month/)).toBeTruthy();
  });

  it("loads a read-only public report and handles unavailable links", async () => {
    vi.mocked(getPublicReport).mockResolvedValue({
      created_at: "2026-12-22T00:00:00Z",
      expires_at: "2027-01-21T00:00:00Z",
      report: {
        workload: { name: "Shared report", monthly_requests: 1000, avg_input_tokens: 1000, avg_output_tokens: 500 } as never,
        recommendations: recommendation as never,
        optimization: optimization as never,
      },
    });
    const { rerender } = render(<PublicReportView token="valid-public-token" />);
    expect(await screen.findByRole("heading", { name: "Shared report" })).toBeTruthy();
    expect(getPublicReport).toHaveBeenCalledWith("valid-public-token");
    vi.mocked(getPublicReport).mockRejectedValueOnce(new Error("Report not found or expired"));
    rerender(<PublicReportView token="expired-token" />);
    expect(await screen.findByRole("heading", { name: "Report unavailable" })).toBeTruthy();
  });

  it("renders every workload from a grouped public snapshot in stored order", async () => {
    const line = (name: string, position: number) => ({
      id: position + 10,
      position,
      workload: { name, provider_id: "openai", model_id: "gpt-6-luna", monthly_requests: 1000, avg_input_tokens: 1000, avg_output_tokens: 500 },
      recommendations: recommendation,
      optimization,
    });
    vi.mocked(getPublicReport).mockResolvedValue({
      created_at: "2026-12-22T00:00:00Z",
      expires_at: "2027-01-21T00:00:00Z",
      report: {
        workload: { name: "First workload", monthly_requests: 1000, avg_input_tokens: 1000, avg_output_tokens: 500 } as never,
        recommendations: recommendation as never,
        optimization: optimization as never,
        workload_lines: [line("Second workload", 1), line("First workload", 0)] as never,
      },
    });
    render(<PublicReportView token="grouped-token" />);
    expect((await screen.findAllByRole("heading", { name: "First workload" })).length).toBe(2);
    expect(screen.getByRole("heading", { name: "Second workload" })).toBeTruthy();
    const names = screen.getAllByRole("heading").map((heading) => heading.textContent);
    expect(names.indexOf("First workload")).toBeLessThan(names.indexOf("Second workload"));
    expect(screen.getAllByText("Top recommendations")).toHaveLength(2);
  });
});
