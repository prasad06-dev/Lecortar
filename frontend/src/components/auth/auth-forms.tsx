"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { type FormEvent, useState } from "react";

import {
  loginAccount,
  registerAccount,
  requestPasswordReset,
  resetAccountPassword,
} from "@/lib/api-client";

function AuthFrame({ title, children }: { title: string; children: React.ReactNode }) {
  return <main className="mx-auto grid min-h-screen w-full max-w-md content-center px-5 py-12"><Link href="/" className="brand-lockup"><span className="brand-mark" aria-hidden="true">L</span><span>Lecortar</span></Link><section className="mt-7 rounded-2xl border bg-card p-6 shadow-sm"><h1 className="text-2xl font-semibold">{title}</h1>{children}</section></main>;
}

function Message({ error, notice }: { error: string; notice: string }) {
  return <>{error && <p role="alert" className="mt-4 text-sm text-destructive">{error}</p>}{notice && <p role="status" className="mt-4 text-sm text-muted-foreground">{notice}</p>}</>;
}

export function RegisterForm({ initialType = "individual" }: { initialType?: "individual" | "business" }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [type, setType] = useState<"individual" | "business">(initialType);
  const [company, setCompany] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError(""); setNotice("");
    try {
      const result = await registerAccount({ email, password, account_type: type, organization_name: type === "business" ? company : null });
      setNotice(result.message);
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Could not create account"); }
    finally { setBusy(false); }
  }
  return <AuthFrame title="Create your workspace"><p className="mt-2 text-sm text-muted-foreground">Choose a personal or organization workspace.</p><form className="mt-5 grid gap-4" onSubmit={submit}><label className="grid gap-1 text-sm">Account type<select className="rounded-md border bg-background p-2" value={type} onChange={(event) => setType(event.target.value as typeof type)}><option value="individual">Individual</option><option value="business">Business</option></select></label>{type === "business" && <label className="grid gap-1 text-sm">Organization name<input required maxLength={160} autoComplete="organization" className="rounded-md border bg-background p-2" value={company} onChange={(event) => setCompany(event.target.value)} /></label>}<label className="grid gap-1 text-sm">Email<input required type="email" autoComplete="email" maxLength={254} className="rounded-md border bg-background p-2" value={email} onChange={(event) => setEmail(event.target.value)} /></label><label className="grid gap-1 text-sm">Password<input required type="password" minLength={12} autoComplete="new-password" className="rounded-md border bg-background p-2" value={password} onChange={(event) => setPassword(event.target.value)} /><span className="text-xs text-muted-foreground">At least 12 characters.</span></label><button disabled={busy} className="rounded-md bg-primary px-4 py-2.5 text-sm font-medium text-primary-foreground disabled:opacity-60">{busy ? "Creating…" : "Create account"}</button></form><Message error={error} notice={notice} /><p className="mt-5 text-sm text-muted-foreground">Already registered? <Link className="font-medium text-primary underline" href="/login">Sign in</Link></p></AuthFrame>;
}

export function LoginForm({ nextPath = "/workloads" }: { nextPath?: string }) {
  const router = useRouter(); const [email, setEmail] = useState(""); const [password, setPassword] = useState(""); const [error, setError] = useState(""); const [busy, setBusy] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>) { event.preventDefault(); setBusy(true); setError(""); try { await loginAccount(email, password); router.replace(nextPath.startsWith("/") && !nextPath.startsWith("//") ? nextPath : "/workloads"); } catch (cause) { setError(cause instanceof Error ? cause.message : "Could not sign in"); } finally { setBusy(false); } }
  return <AuthFrame title="Sign in"><form className="mt-5 grid gap-4" onSubmit={submit}><label className="grid gap-1 text-sm">Email<input required type="email" autoComplete="email" className="rounded-md border bg-background p-2" value={email} onChange={(event) => setEmail(event.target.value)} /></label><label className="grid gap-1 text-sm">Password<input required type="password" autoComplete="current-password" className="rounded-md border bg-background p-2" value={password} onChange={(event) => setPassword(event.target.value)} /></label><button disabled={busy} className="rounded-md bg-primary px-4 py-2.5 text-sm font-medium text-primary-foreground">{busy ? "Signing in…" : "Sign in"}</button></form><Message error={error} notice="" /><Link className="mt-4 inline-block text-sm text-primary underline" href="/forgot-password">Forgot password?</Link><p className="mt-4 text-sm text-muted-foreground">New to Lecortar? <Link className="font-medium text-primary underline" href="/register">Create an account</Link></p></AuthFrame>;
}


export function ForgotPasswordForm() {
  const [email, setEmail] = useState(""); const [notice, setNotice] = useState(""); const [error, setError] = useState(""); const [busy, setBusy] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>) { event.preventDefault(); setBusy(true); setError(""); try { setNotice((await requestPasswordReset(email)).message); } catch (cause) { setError(cause instanceof Error ? cause.message : "Could not request password reset"); } finally { setBusy(false); } }
  return <AuthFrame title="Reset your password"><form className="mt-5 grid gap-4" onSubmit={submit}><label className="grid gap-1 text-sm">Account email<input required type="email" className="rounded-md border bg-background p-2" value={email} onChange={(event) => setEmail(event.target.value)} /></label><button disabled={busy} className="rounded-md bg-primary px-4 py-2.5 text-sm font-medium text-primary-foreground">{busy ? "Sending…" : "Send reset link"}</button></form><Message error={error} notice={notice} /><Link href="/login" className="mt-4 inline-block text-sm text-primary underline">Back to sign in</Link></AuthFrame>;
}

export function ResetPasswordForm({ token }: { token: string }) {
  const router = useRouter(); const [password, setPassword] = useState(""); const [error, setError] = useState(""); const [busy, setBusy] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>) { event.preventDefault(); setBusy(true); setError(""); try { await resetAccountPassword(token, password); router.replace("/login?reset=complete"); } catch (cause) { setError(cause instanceof Error ? cause.message : "Could not reset password"); } finally { setBusy(false); } }
  return <AuthFrame title="Choose a new password"><form className="mt-5 grid gap-4" onSubmit={submit}><label className="grid gap-1 text-sm">New password<input required minLength={12} type="password" autoComplete="new-password" className="rounded-md border bg-background p-2" value={password} onChange={(event) => setPassword(event.target.value)} /></label><button disabled={busy || !token} className="rounded-md bg-primary px-4 py-2.5 text-sm font-medium text-primary-foreground">{busy ? "Updating…" : "Update password"}</button></form><Message error={error} notice="" /></AuthFrame>;
}
