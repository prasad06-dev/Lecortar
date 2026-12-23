import { WorkspaceGate } from "@/components/auth/workspace-gate";
import { AnalyticsDashboardView } from "@/components/dashboard/analytics-dashboard";

export default function AnalyticsPage() {
  return <WorkspaceGate><AnalyticsDashboardView /></WorkspaceGate>;
}
