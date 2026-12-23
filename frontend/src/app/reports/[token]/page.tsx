import type { Metadata } from "next";

import { PublicReportView } from "@/components/dashboard/public-report-view";
import { getPublicReport } from "@/lib/api-client";

type Props = { params: Promise<{ token: string }> };

export const instant = false;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { token } = await params;
  try {
    const data = await getPublicReport(token);
    const monthly = Number(data.report.optimization?.baseline.monthly_total_usd ?? 0);
    const combined = data.report.optimization?.combined;
    const savings = combined?.available ? Number(combined.monthly_savings_usd ?? 0) : 0;
    const title = "Lecortar shared cost report";
    const description = savings > 0
      ? `Estimated baseline spend is $${monthly.toFixed(2)}/month with $${savings.toFixed(2)}/month in modeled optimization savings.`
      : `Shared monthly LLM workload cost estimate: $${monthly.toFixed(2)}.`;
    const image = `/reports/${encodeURIComponent(token)}/opengraph-image`;
    return {
      title,
      description,
      openGraph: { title, description, type: "website", images: [{ url: image, width: 1200, height: 630, alt: "Lecortar workload cost savings summary" }] },
      twitter: { card: "summary_large_image", title, description, images: [image] },
      robots: { index: false, follow: false },
    };
  } catch {
    return { title: "Shared cost report · Lecortar", description: "Read-only LLM workload cost report.", robots: { index: false, follow: false } };
  }
}

export default async function SharedReportPage({ params }: Props) {
  const { token } = await params;
  return <PublicReportView token={token} />;
}
