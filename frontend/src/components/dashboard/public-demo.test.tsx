import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { getPublicDemo } from "@/lib/api-client";
import type { PublicDemo } from "@/lib/api-client";
import { PublicDemoPanel } from "./public-demo";

vi.mock("@/lib/api-client", () => ({ getPublicDemo: vi.fn() }));

afterEach(() => { cleanup(); vi.clearAllMocks(); });

describe("public illustrative example", () => {
  it("labels and displays backend-calculated catalog values", async () => {
    vi.mocked(getPublicDemo).mockResolvedValue({
      illustrative: true,
      notice: "Illustrative workload only. Costs use the current verified Lecortar catalog and are not provider billing.",
      catalog_version: "catalog-test-v1",
      workload: { name: "Example support", provider_id: "openai", model_id: "gpt-6-luna", monthly_requests: 1000, avg_input_tokens: 1000, avg_output_tokens: 200, cached_input_tokens_per_request: 0, cache_write_tokens_per_request: 0, cache_write_ttl: null, batch_request_percentage: 0, peak_request_percentage: null, average_cache_storage_hours: null, task_type: "chat", quality_requirement: "good_enough", repeated_prefix_percentage: 0 },
      baseline_monthly_usd: "3.50",
      baseline_annual_usd: "42.00",
      recommendations: [{ provider_id: "openai", model_id: "gpt-6-luna", display_name: "GPT-6 Luna", pricing_version: "catalog-test-v1", monthly_total_usd: "3.50", annual_total_usd: "42.00", explanation: "Priced from catalog", reasoning: "Deterministic", compatible_pricing_features: [], capability_matches: [], trade_offs: [], ranking: 1, limitations: [] }],
    } as PublicDemo);
    render(<PublicDemoPanel />);
    expect(await screen.findByText("Example support")).toBeTruthy();
    expect(screen.getByText("$3.50 / month")).toBeTruthy();
    expect(screen.getByText(/not provider billing/)).toBeTruthy();
  });
});
