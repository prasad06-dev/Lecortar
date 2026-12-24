"use client";

import { useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import {
  ApiError,
  createReport,
  createPublicReport,
  emailReport,
  getCurrentAccount,
  type IntakeDraft,
  type OptimizationRequest,
  type OptimizationResponse,
  type RecommendationResponse,
  type ReportCreated,
  type WorkloadPayload,
} from "@/lib/api-client";

type Props = {
  workload: WorkloadPayload;
  recommendationInput: IntakeDraft;
  recommendations: RecommendationResponse;
  optimizationRequest: OptimizationRequest;
  optimization: OptimizationResponse;
};

export function ResultsDashboard({
  workload,
  recommendationInput,
  recommendations,
  optimizationRequest,
  optimization,
}: Props) {
  const [projection, setProjection] = useState<"monthly" | "annual">("monthly");
  const [leadName, setLeadName] = useState("");
  const [leadEmail, setLeadEmail] = useState("");
  const [company, setCompany] = useState("");
  const [role, setRole] = useState("");
  const [spendBand, setSpendBand] = useState("prefer_not_to_say");
  const [priceDropSignup, setPriceDropSignup] = useState(false);
  const [report, setReport] = useState<ReportCreated>();
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const currency = (value: string | number | null | undefined) =>
    value == null ? "Unavailable" : `$${Number(value).toFixed(2)}`;
  const currencyPrecise = (value: string | number | null | undefined) =>
    value == null ? "Unavailable" : `$${Number(value).toFixed(4)}`;
  const suffix = projection === "monthly" ? "monthly_total_usd" : "annual_total_usd";
  const lowOpportunity = Number(optimization.baseline.monthly_total_usd) < 50 ||
    (optimization.combined.available && Number(optimization.combined.monthly_savings_usd ?? 0) <= 0);
  const comparisonData = [
    { name: "Baseline", value: Number(optimization.baseline[suffix]) },
    { name: "Caching", value: optimization.prompt_caching.available ? Number(optimization.prompt_caching[suffix]) : null },
    { name: "Batch", value: optimization.batch_processing.available ? Number(optimization.batch_processing[suffix]) : null },
    { name: "Routing", value: optimization.model_routing.available ? Number(optimization.model_routing[suffix]) : null },
    { name: "Combined", value: optimization.combined.available ? Number(optimization.combined[suffix]) : null },
    { name: "Meterline + combined", value: optimization.combined_with_meterline.available ? Number(optimization.combined_with_meterline[suffix]) : null },
    ...recommendations.recommendations
      .filter((item) => item.model_id !== workload.model_id || item.provider_id !== workload.provider_id)
      .map((item) => ({ name: `Alternative · ${item.display_name}`, value: Number(item[suffix]) })),
  ];
  const scenarioRows = [
    {
      name: "Baseline",
      available: true,
      monthly: optimization.baseline.monthly_total_usd,
      annual: optimization.baseline.annual_total_usd,
      monthlySavings: null,
      annualSavings: null,
      percentage: null,
    },
    ...[
      ["Prompt caching", optimization.prompt_caching],
      ["Batch processing", optimization.batch_processing],
      ["Model routing", optimization.model_routing],
      ["Combined", optimization.combined],
      ["Meterline", optimization.meterline],
      ["Combined + Meterline", optimization.combined_with_meterline],
    ].map(([name, item]) => {
      const value = item as OptimizationResponse["combined"];
      return {
        name: name as string,
        available: value.available,
        monthly: value.monthly_total_usd,
        annual: value.annual_total_usd,
        monthlySavings: value.monthly_savings_usd,
        annualSavings: value.annual_savings_usd,
        percentage: value.savings_percentage,
      };
    }),
  ];

  async function save() {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const hasName = Boolean(leadName.trim());
      const hasEmail = Boolean(leadEmail.trim());
      if (hasName !== hasEmail) {
        throw new Error("Enter both name and email to share contact details, or leave both blank.");
      }
      const lead = hasName && hasEmail ? {
        name: leadName.trim(),
        email: leadEmail.trim(),
        company: company || null,
        role: role || null,
        spend_band: spendBand as "under_50" | "50_500" | "500_1000" | "1000_5000" | "over_5000" | "prefer_not_to_say",
        price_drop_signup: priceDropSignup,
      } : undefined;
      let signedIn = false;
      try {
        await getCurrentAccount();
        signedIn = true;
      } catch (cause) {
        if (!(cause instanceof ApiError) || cause.status !== 401) throw cause;
      }
      const saved = signedIn
        ? await createReport({ workload, recommendation_input: recommendationInput, recommendations, optimization: optimizationRequest, lead })
        : await createPublicReport({ workloads: [workload], optimization: optimizationRequest, lead });
      setReport(saved);
      setNotice(lead ? "Report and contact details saved. The public link expires in 30 days." : "Report saved. No contact details were collected. The public link expires in 30 days.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not save report");
    } finally {
      setBusy(false);
    }
  }

  async function sendEmail() {
    if (!report) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await emailReport(report.report_id, report.management_token, report.public_url, leadEmail);
      setNotice(`Report email sent to ${leadEmail}.`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not send report email");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-labelledby="dashboard-title" className="mt-7 grid gap-5">
      <div className="rounded-2xl border bg-card p-5 sm:p-7">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-widest text-primary">Workload dashboard</p>
            <h2 id="dashboard-title" className="mt-2 text-2xl font-semibold">{workload.name}</h2>
            <p className="mt-1 text-sm text-muted-foreground">
              {workload.monthly_requests.toLocaleString()} requests each month · {workload.avg_input_tokens.toLocaleString()} input · {workload.avg_output_tokens.toLocaleString()} output tokens per request
            </p>
          </div>
          <div className="flex rounded-lg border p-1" aria-label="Chart projection">
            {(["monthly", "annual"] as const).map((value) => (
              <button key={value} type="button" aria-pressed={projection === value} onClick={() => setProjection(value)} className={`rounded-md px-3 py-1.5 text-sm capitalize ${projection === value ? "bg-primary text-primary-foreground" : "text-muted-foreground"}`}>
                {value}
              </button>
            ))}
          </div>
        </div>
        {Number(optimization.baseline.monthly_total_usd) > 1000 && <p className="mt-4 rounded-lg border border-primary/30 bg-primary/5 p-3 text-sm"><strong>Meterline opportunity:</strong> this workload exceeds $1,000/month. Eligible committed capacity is modeled with a 20% discount. The displayed scenario applies it once after cache, batch, and routing calculations.</p>}
        {lowOpportunity && <p className="mt-4 rounded-lg border p-3 text-sm">Your current workload has limited modeled optimization opportunities. You can opt in to price-drop updates below.</p>}
        <div className="mt-6 grid gap-3 sm:grid-cols-3">
          <Metric label="Baseline monthly" value={currency(optimization.baseline.monthly_total_usd)} />
          <Metric label="Baseline annual" value={currency(optimization.baseline.annual_total_usd)} />
          <Metric label="Combined monthly savings" value={optimization.combined.available ? currency(optimization.combined.monthly_savings_usd) : "Unavailable"} />
        </div>
        {optimization.meterline.available && <div className="mt-4 rounded-lg border bg-muted/40 p-4 text-sm" aria-label="Meterline cost details">
          <h3 className="font-semibold">Meterline committed capacity</h3>
          <p className="mt-1">Eligible capacity ({optimization.meterline.eligible_capacity_percentage ?? 0}%): {currencyPrecise(optimization.meterline.eligible_capacity_cost_monthly_usd)} per month before discount.</p>
          <p>20% capacity discount: {currencyPrecise(optimization.meterline.capacity_discount_monthly_usd)} per month.</p>
          <p>Discounted total: {currency(optimization.meterline.monthly_total_usd)} per month · {currency(optimization.meterline.annual_total_usd)} per year.</p>
          {optimization.combined_with_meterline.available && <p className="mt-2">After cache, batch, and routing, the same capacity discount is applied once: {currencyPrecise(optimization.combined_with_meterline.capacity_discount_monthly_usd)} per month. Combined total: {currency(optimization.combined_with_meterline.monthly_total_usd)} per month.</p>}
        </div>}
        <div className="mt-6 h-72 w-full" role="img" aria-label={`${projection} baseline and optimization cost comparison chart`}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={comparisonData} margin={{ top: 8, right: 12, left: 2, bottom: 4 }}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="name" tickLine={false} axisLine={false} />
              <YAxis tickFormatter={(value: number) => `$${value}`} width={70} />
              <Tooltip formatter={(value) => value == null ? "Unavailable" : currency(Number(value))} />
              <Legend />
              <Bar dataKey="value" name={`${projection} cost`} fill="var(--color-chart-2)" radius={[5, 5, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
        <p className="text-xs text-muted-foreground">Annual projection assumes this monthly workload repeats unchanged for 12 months. Costs use the pricing versions shown in the optimization results.</p>
      </div>

      <div className="rounded-2xl border bg-card p-5 sm:p-7">
        <h3 className="text-lg font-semibold">Optimization scenarios</h3>
        <div className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[620px] text-left text-sm">
            <thead className="border-b text-muted-foreground"><tr><th className="py-2 pr-4">Scenario</th><th className="py-2 pr-4">Monthly</th><th className="py-2 pr-4">Annual</th><th className="py-2 pr-4">Monthly change</th><th className="py-2">Savings</th></tr></thead>
            <tbody>{scenarioRows.map((row) => <tr key={row.name} className="border-b last:border-0"><th className="py-3 pr-4 font-medium">{row.name}</th><td className="py-3 pr-4">{row.available ? currency(row.monthly) : "Unavailable"}</td><td className="py-3 pr-4">{row.available ? currency(row.annual) : "Unavailable"}</td><td className="py-3 pr-4">{row.available && row.monthlySavings != null ? currency(row.monthlySavings) : "—"}</td><td className="py-3">{row.available ? `${row.percentage ?? "—"}%` : "—"}</td></tr>)}</tbody>
          </table>
        </div>
        <p className="mt-3 text-xs text-muted-foreground">{optimization.capability_evidence}</p>
      </div>

      <div className="rounded-2xl border bg-card p-5 sm:p-7">
        <h3 className="text-lg font-semibold">Recommended and alternative models</h3>
        {recommendations.recommendations.length ? <div className="mt-4 overflow-x-auto"><table className="w-full min-w-[850px] text-left text-sm"><thead className="border-b text-muted-foreground"><tr><th className="py-2 pr-4">Model</th><th className="py-2 pr-4">Provider</th><th className="py-2 pr-4">Monthly</th><th className="py-2 pr-4">Annual</th><th className="py-2 pr-4">Monthly change</th><th className="py-2">Explanation and evidence</th></tr></thead><tbody>{recommendations.recommendations.map((item) => {
          const isBaseline = item.provider_id === workload.provider_id && item.model_id === workload.model_id;
          const difference = Number(optimization.baseline.monthly_total_usd) - Number(item.monthly_total_usd);
          const savings = Number(optimization.baseline.monthly_total_usd) === 0 ? null : difference / Number(optimization.baseline.monthly_total_usd) * 100;
          return <tr key={`${item.provider_id}/${item.model_id}`} className="border-b align-top last:border-0"><th className="py-3 pr-4 font-medium">{item.display_name}{isBaseline ? " · baseline" : " · alternative"}</th><td className="py-3 pr-4 capitalize">{item.provider_id}</td><td className="py-3 pr-4">{currency(item.monthly_total_usd)}</td><td className="py-3 pr-4">{currency(item.annual_total_usd)}</td><td className="py-3 pr-4">{isBaseline ? "—" : `${currency(difference)} (${savings == null ? "—" : `${savings.toFixed(2)}%`})`}</td><td className="py-3"><p>{item.explanation}</p><p className="mt-1 text-xs text-muted-foreground">{item.reasoning} {item.capability_matches?.length ? `Verified capabilities: ${item.capability_matches.join(", ")}. ` : "Capability matches are unknown. "}{item.limitations.join(" ")}</p></td></tr>;
        })}</tbody></table></div> : <p className="mt-3 text-sm text-muted-foreground">No compatible recommendations are available for this workload.</p>}
      </div>

      <div className="rounded-2xl border bg-card p-5 sm:p-7">
        <h3 className="text-lg font-semibold">Save and share this report</h3>
        {!report ? <form className="mt-4 grid gap-3 sm:grid-cols-3" onSubmit={(event) => { event.preventDefault(); void save(); }}>
          <label className="grid gap-1 text-sm">Name (optional)<input maxLength={120} autoComplete="name" value={leadName} onChange={(event) => setLeadName(event.target.value)} className="rounded-md border bg-background p-2" /></label>
          <label className="grid gap-1 text-sm">Email (optional)<input type="email" maxLength={254} autoComplete="email" value={leadEmail} onChange={(event) => setLeadEmail(event.target.value)} className="rounded-md border bg-background p-2" /></label>
          <label className="grid gap-1 text-sm">Company (optional)<input maxLength={160} autoComplete="organization" value={company} onChange={(event) => setCompany(event.target.value)} className="rounded-md border bg-background p-2" /></label>
          <label className="grid gap-1 text-sm">Role (optional)<input maxLength={120} autoComplete="organization-title" value={role} onChange={(event) => setRole(event.target.value)} className="rounded-md border bg-background p-2" /></label>
          <label className="grid gap-1 text-sm">Monthly LLM spend band<select value={spendBand} onChange={(event) => setSpendBand(event.target.value)} className="rounded-md border bg-background p-2"><option value="under_50">Under $50</option><option value="50_500">$50–$500</option><option value="500_1000">$500–$1,000</option><option value="1000_5000">$1,000–$5,000</option><option value="over_5000">Over $5,000</option><option value="prefer_not_to_say">Prefer not to say</option></select></label>
          {lowOpportunity && <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={priceDropSignup} onChange={(event) => setPriceDropSignup(event.target.checked)} />Email me when model prices drop</label>}
          <button disabled={busy} className="w-fit rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground disabled:opacity-60">{busy ? "Saving…" : "Save and share report"}</button>
        </form> : <div className="mt-4 grid gap-3 sm:grid-cols-[1fr_auto]"><label className="grid gap-1 text-sm">Public report link<input readOnly value={report.public_url} onFocus={(event) => event.currentTarget.select()} className="rounded-md border bg-background p-2" /><a href={report.public_url} target="_blank" rel="noreferrer" className="w-fit text-primary underline">Open public report</a></label><div className="grid gap-2 sm:grid-cols-[1fr_auto]"><label className="grid gap-1 text-sm">Email report to (optional)<input type="email" maxLength={254} value={leadEmail} onChange={(event) => setLeadEmail(event.target.value)} className="rounded-md border bg-background p-2" /></label><button type="button" disabled={busy || !leadEmail.trim()} onClick={() => void sendEmail()} className="self-end rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground disabled:opacity-60">{busy ? "Sending…" : "Send report email"}</button></div></div>}
        {notice && <p role="status" className="mt-3 text-sm text-emerald-700">{notice}</p>}
        {error && <p role="alert" className="mt-3 text-sm text-destructive">{error}</p>}
      </div>
    </section>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return <div className="rounded-xl bg-muted/60 p-4"><p className="text-xs text-muted-foreground">{label}</p><p className="mt-1 text-xl font-semibold tabular-nums">{value}</p></div>;
}
