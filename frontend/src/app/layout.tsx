import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Lecortar — Understand your LLM workload costs",
  description:
    "Compare sourced model pricing, workload costs, and transparent optimization scenarios.",
  referrer: "no-referrer",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-full">{children}</body>
    </html>
  );
}
