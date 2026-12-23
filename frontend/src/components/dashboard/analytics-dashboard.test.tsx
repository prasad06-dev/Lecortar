import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { getDashboardAnalytics } from "@/lib/api-client";
import type { AnalyticsDashboard } from "@/lib/api-client";
import { AnalyticsDashboardView } from "./analytics-dashboard";

vi.mock("@/lib/api-client", () => ({ getDashboardAnalytics: vi.fn() }));

afterEach(() => { cleanup(); vi.clearAllMocks(); });

const dashboard = {
  period_start: "2026-01-01",
  period_end: "2026-12-23",
  aggregation: "month",
  snapshot_count: 2,
  baseline_monthly_usd: "125.00",
  optimized_monthly_usd: "100.00",
  monthly_savings_usd: "25.00",
  annual_savings_usd: "300.00",
  provider_distribution: [{ label: "openai", baseline_monthly_usd: "125.00", optimized_monthly_usd: "100.00", monthly_savings_usd: "25.00", share_percentage: "100.00" }],
  model_distribution: [{ label: "gpt-6-luna", baseline_monthly_usd: "125.00", optimized_monthly_usd: "100.00", monthly_savings_usd: "25.00", share_percentage: "100.00" }],
  workload_distribution: [{ label: "Support", baseline_monthly_usd: "125.00", optimized_monthly_usd: "100.00", monthly_savings_usd: "25.00", share_percentage: "100.00" }],
  trend: [{ bucket_start: "2026-12-01", baseline_monthly_usd: "125.00", optimized_monthly_usd: "100.00", monthly_savings_usd: "25.00" }],
  snapshots: [{ snapshot_id: "report:1", workload_key: "report:1", created_at: "2026-12-20T00:00:00Z", source: "report", workload_id: null, workload_name: "Support", provider_id: "openai", model_id: "gpt-6-luna", baseline_monthly_usd: "125.00", optimized_monthly_usd: "100.00", monthly_savings_usd: "25.00" }],
} as unknown as AnalyticsDashboard;

describe("saved analytics dashboard", () => {
  it("renders backend totals and requests filters from the selected time range", async () => {
    vi.mocked(getDashboardAnalytics).mockResolvedValue(dashboard);
    render(<AnalyticsDashboardView />);
    expect(await screen.findByText("$125.00")).toBeTruthy();
    expect(screen.getByText("$300.00")).toBeTruthy();
    expect(screen.getAllByText("openai").length).toBeGreaterThan(0);
    fireEvent.change(screen.getByLabelText("Aggregation"), { target: { value: "week" } });
    await waitFor(() => expect(getDashboardAnalytics).toHaveBeenCalledWith({ days: 365, aggregation: "week", providerId: undefined, workloadName: undefined }));
  });
});
