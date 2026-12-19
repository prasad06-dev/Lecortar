import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Lecortar — LLM cost intelligence",
  description: "Understand your LLM spend and explore optimization opportunities.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return <html lang="en" className="h-full antialiased"><body className="min-h-full">{children}</body></html>;
}
