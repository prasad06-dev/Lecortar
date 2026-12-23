"use client";

import { useEffect, useState } from "react";

import { getPublicDemo, type PublicDemo } from "@/lib/api-client";

export function PublicDemoPanel() {
  const [data, setData] = useState<PublicDemo>();
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    getPublicDemo()
      .then((result) => { if (active) setData(result); })
      .catch((cause: unknown) => { if (active) setError(cause instanceof Error ? cause.message : "Example comparison is unavailable"); });
    return () => { active = false; };
  }, []);
  const formatUSD = (value: string) => `$${Number(value).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  const maximum = Math.max(Number(data?.baseline_monthly_usd ?? 0), ...((data?.recommendations ?? []).map((item) => Number(item.monthly_total_usd))), 0.01);
  return <section id="demo" className="landing-demo" aria-labelledby="demo-title">
    <div className="demo-heading"><div><p className="eyebrow">Try a real catalog calculation</p><h2 id="demo-title">A sample workload, priced by the backend</h2></div><span className="demo-badge">Illustrative inputs</span></div>
    {error ? <p role="alert" className="demo-empty">{error}</p> : !data ? <p role="status" className="demo-empty">Loading catalog-backed sample…</p> : <>
      <p className="demo-notice">{data.notice} Catalog {data.catalog_version}. No user data is saved.</p>
      <div className="demo-workload"><div><span>Task</span><strong>{data.workload.name}</strong></div><div><span>Volume</span><strong>{data.workload.monthly_requests.toLocaleString()} requests / month</strong></div><div><span>Average tokens</span><strong>{data.workload.avg_input_tokens.toLocaleString()} in · {data.workload.avg_output_tokens.toLocaleString()} out</strong></div><div><span>Baseline</span><strong>{formatUSD(data.baseline_monthly_usd)} / month</strong></div></div>
      <ul className="demo-comparisons"><li><div><strong>Current example</strong><span>{data.workload.provider_id} / {data.workload.model_id}</span></div><div className="demo-bar"><i style={{ width: `${Math.max(3, Number(data.baseline_monthly_usd) / maximum * 100)}%` }} /></div><b>{formatUSD(data.baseline_monthly_usd)}</b></li>{data.recommendations.map((item) => <li key={`${item.provider_id}:${item.model_id}`}><div><strong>{item.display_name}</strong><span>{item.provider_id} · catalog-priced alternative</span></div><div className="demo-bar"><i style={{ width: `${Math.max(3, Number(item.monthly_total_usd) / maximum * 100)}%` }} /></div><b>{formatUSD(item.monthly_total_usd)}</b></li>)}</ul>
    </>}
  </section>;
}
