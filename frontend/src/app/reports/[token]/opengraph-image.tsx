import { ImageResponse } from "next/og";

import { getPublicReport } from "@/lib/api-client";

export const alt = "Lecortar public workload cost report";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default async function OpenGraphImage({ params }: { params: Promise<{ token: string }> }) {
  const { token } = await params;
  let baseline = "—";
  let savings = "—";
  try {
    const data = await getPublicReport(token);
    baseline = `$${Number(data.report.optimization?.baseline.monthly_total_usd ?? 0).toFixed(2)}`;
    const combined = data.report.optimization?.combined;
    savings = combined?.available ? `$${Number(combined.monthly_savings_usd ?? 0).toFixed(2)}` : "Unavailable";
  } catch {
  }
  return new ImageResponse(
    <div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", justifyContent: "space-between", background: "#0c1425", color: "#f8fafc", padding: 72, fontFamily: "sans-serif" }}>
      <div style={{ display: "flex", fontSize: 30, color: "#8ee6d0", fontWeight: 700 }}>LECORTAR · COST REPORT</div>
      <div style={{ display: "flex", flexDirection: "column", gap: 24 }}>
        <div style={{ display: "flex", fontSize: 54, fontWeight: 700 }}>Shared workload portfolio</div>
        <div style={{ display: "flex", gap: 84, fontSize: 30 }}>
          <div style={{ display: "flex", flexDirection: "column", gap: 12 }}><span style={{ color: "#aab7cb" }}>Baseline monthly</span><strong>{baseline}</strong></div>
          <div style={{ display: "flex", flexDirection: "column", gap: 12 }}><span style={{ color: "#aab7cb" }}>Modeled monthly savings</span><strong style={{ color: "#8ee6d0" }}>{savings}</strong></div>
        </div>
      </div>
      <div style={{ display: "flex", fontSize: 22, color: "#aab7cb" }}>Transparent estimates from saved pricing snapshots</div>
    </div>,
    size,
  );
}
