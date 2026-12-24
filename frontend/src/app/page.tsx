import { ArrowRight, BarChart3, Check, Database, Layers3, ShieldCheck, Sparkles } from "lucide-react";
import Link from "next/link";
import { PublicDemoPanel } from "@/components/dashboard/public-demo";

const features = [
  {
    icon: Layers3,
    title: "Start with the workload",
    text: "Describe a single workload or organize several lines into a saved portfolio.",
  },
  {
    icon: BarChart3,
    title: "Compare the math",
    text: "See versioned provider prices, line-item assumptions, and combined scenarios.",
  },
  {
    icon: ShieldCheck,
    title: "Share a stable snapshot",
    text: "Reports retain their calculated inputs and costs after a saved group changes.",
  },
];

function BrandMark({ large = false }: { large?: boolean }) {
  return (
    <span className={large ? "brand-mark brand-mark-large" : "brand-mark"} aria-hidden="true">
      <svg viewBox="0 0 48 48" fill="none">
        <path d="M8 33.5 19.5 14 26 25l5-8 9 16.5H8Z" fill="currentColor" opacity=".18" />
        <path d="m8 33.5 11.5-19L26 25l5-8 9 16.5" stroke="currentColor" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M13 34h23" stroke="currentColor" strokeWidth="3.2" strokeLinecap="round" />
        <circle cx="32" cy="11" r="4" fill="#F2A681" />
      </svg>
    </span>
  );
}

export default function Home() {
  return (
    <main className="landing-shell">
      <header className="landing-nav">
        <Link href="/" className="brand-lockup" aria-label="Lecortar home">
          <BrandMark />
          <span>Lecortar</span>
        </Link>
        <nav aria-label="Main navigation" className="landing-links">
          <a href="#demo">Live example</a>
          <a href="#how-it-works">How it works</a>
          <Link href="/intake">Analyze workloads</Link>
          <Link href="/login">Sign in</Link>
            <Link href="/register?type=individual" className="nav-cta">Create account <ArrowRight size={15} /></Link>
        </nav>
      </header>

      <section className="landing-hero">
        <div className="hero-copy">
          <p className="eyebrow"><Sparkles size={15} /> Transparent LLM cost analysis</p>
          <h1>Make your model spend easier to <span>understand.</span></h1>
          <p className="hero-description">
            Compare provider pricing against the way your workloads actually run. Follow every
            estimate from token assumptions to optimization totals.
          </p>
          <div className="hero-actions">
            <Link href="/intake" className="primary-link">Analyze a workload <ArrowRight size={17} /></Link>
            <Link href="/workloads" className="secondary-link">Manage saved workloads</Link>
          </div>
          <div className="hero-proof"><Check size={16} /> Backend-calculated estimates with sourced pricing</div>
        </div>

        <div className="hero-visual" aria-label="Illustration of a cost comparison">
          <div className="visual-topline"><span className="visual-dot" /> Portfolio estimate <span className="visual-period">MONTHLY</span></div>
          <div className="visual-total">Cost scenarios</div>
          <div className="visual-subtotal">A schematic preview of the comparison view</div>
          <div className="visual-bars" aria-hidden="true">
            <div className="visual-row"><span>Baseline</span><div className="bar-track"><i className="bar-baseline" /></div><b aria-hidden="true"> </b></div>
            <div className="visual-row"><span>Optimized</span><div className="bar-track"><i className="bar-optimized" /></div><b aria-hidden="true"> </b></div>
            <div className="visual-row"><span>Capacity</span><div className="bar-track"><i className="bar-capacity" /></div><b aria-hidden="true"> </b></div>
          </div>
          <div className="visual-note"><span>↘</span> Decorative preview only. Open a workload for calculated values.</div>
          <div className="visual-orbit orbit-one" /><div className="visual-orbit orbit-two" />
        </div>
      </section>

      <section className="landing-trust" aria-label="Product principles">
        <span><Check size={15} /> Deterministic recommendations</span>
        <span><Database size={15} /> Versioned pricing snapshots</span>
        <span><ShieldCheck size={15} /> Private lead data stays separate</span>
      </section>

      <PublicDemoPanel />

      <section id="how-it-works" className="landing-features">
        <div className="section-heading">
          <p className="eyebrow">A clearer path from usage to cost</p>
          <h2>Understand the estimate before you act on it.</h2>
        </div>
        <div className="feature-grid">
          {features.map(({ icon: Icon, title, text }, index) => (
            <article className="feature-item" key={title}>
              <div className={`feature-icon feature-icon-${index + 1}`}><Icon size={20} /></div>
              <h3>{title}</h3><p>{text}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="landing-cta">
        <div><p className="eyebrow">Start without an account</p><h2>Bring a workload. Get a transparent comparison.</h2></div>
        <div className="hero-actions"><Link href="/intake" className="primary-link">Analyze a workload <ArrowRight size={17} /></Link><Link href="/register?type=business" className="secondary-link">Create a business workspace</Link></div>
      </section>

      <footer className="landing-footer">
        <Link href="/" className="brand-lockup"><BrandMark /><span>Lecortar</span></Link>
        <p>Estimates and simulations, not provider billing data.</p>
        <span>© Lecortar</span>
      </footer>
    </main>
  );
}
