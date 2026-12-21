import { Activity, ArrowUpRight, ShieldCheck } from "lucide-react";
import Link from "next/link";

import { ConnectionStatus } from "@/components/dashboard/connection-status";

export default function Home() {
  return (
    <main className="mx-auto flex min-h-screen w-full max-w-6xl flex-col px-5 py-8 sm:px-8 sm:py-12">
      <header className="flex items-center justify-between gap-4">
        <Link href="/" className="flex items-center gap-3" aria-label="Lecortar home">
          <span className="flex size-10 items-center justify-center rounded-xl bg-primary text-primary-foreground">
            <Activity aria-hidden="true" className="size-5" />
          </span>
          <span className="text-lg font-semibold tracking-tight">Lecortar</span>
        </Link>
        <span className="rounded-full border border-border px-3 py-1 text-xs font-medium text-muted-foreground">
          Foundation preview
        </span>
      </header>

      <section className="grid flex-1 content-center gap-10 py-16 lg:grid-cols-[1.1fr_0.9fr] lg:items-center">
        <div>
          <p className="text-sm font-semibold uppercase tracking-[0.18em] text-primary">
            LLM cost intelligence
          </p>
          <h1 className="mt-4 max-w-2xl text-4xl font-semibold tracking-tight sm:text-5xl">
            Make every model choice easier to explain.
          </h1>
          <p className="mt-5 max-w-xl text-lg leading-8 text-muted-foreground">
            Lecortar will help teams understand workload spend and compare transparent optimization
            scenarios across providers.
          </p>
          <div className="mt-8 inline-flex items-center gap-2 text-sm font-medium text-muted-foreground">
            <ShieldCheck aria-hidden="true" className="size-4" />
            Estimates will show their assumptions and pricing sources.
            <ArrowUpRight aria-hidden="true" className="size-4" />
          </div>
        </div>

        <div className="grid gap-4"><ConnectionStatus /><Link href="/workloads" className="w-fit rounded-lg bg-primary px-4 py-2 text-sm font-medium text-primary-foreground">Manage workloads</Link><Link href="/intake" className="w-fit rounded-lg border px-4 py-2 text-sm font-medium">Describe a workload</Link></div>
      </section>

      <footer className="border-t border-border pt-5 text-xs text-muted-foreground">
        Day 1 foundation · Analysis and simulation only
      </footer>
    </main>
  );
}
