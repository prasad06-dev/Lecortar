"use client";

import Link from "next/link";
import { type FormEvent, useEffect, useState } from "react";

import {
  getCurrentAccount,
  getOrganizationWorkspace,
  acceptOrganizationInvitation,
  inviteOrganizationMember,
  removeOrganizationMember,
  rejectOrganizationInvitation,
  revokeOrganizationInvitation,
  updateOrganizationMemberRole,
  type OrganizationWorkspace,
} from "@/lib/api-client";

export function OrganizationTeam() {
  const [workspace, setWorkspace] = useState<OrganizationWorkspace>();
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<"admin" | "member">("member");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [manualInvitationUrl, setManualInvitationUrl] = useState("");

  async function refresh() {
    const account = await getCurrentAccount();
    if (!account.organization_id) {
      setWorkspace(undefined);
      setError("This account is not part of a business workspace.");
      return;
    }
    setWorkspace(await getOrganizationWorkspace());
  }

  useEffect(() => {
    let active = true;
    Promise.all([getCurrentAccount(), getOrganizationWorkspace()])
      .then(([, data]) => { if (active) setWorkspace(data); })
      .catch((cause: unknown) => { if (active) setError(cause instanceof Error ? cause.message : "Could not load organization"); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  async function invite(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true); setError(""); setNotice("");
    try {
      const result = await inviteOrganizationMember(email, role);
      setNotice(result.email_delivery_configured ? `Invitation sent to ${result.email}.` : "Invitation saved, but email delivery is not configured.");
      setManualInvitationUrl(result.invitation_url ?? "");
      setEmail("");
      await refresh();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not invite member");
    } finally { setBusy(false); }
  }

  async function changeRole(userId: number, nextRole: "admin" | "member") {
    setBusy(true); setError(""); setNotice("");
    try { await updateOrganizationMemberRole(userId, nextRole); await refresh(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Could not update role"); }
    finally { setBusy(false); }
  }

  async function remove(userId: number) {
    setBusy(true); setError(""); setNotice("");
    try { await removeOrganizationMember(userId); await refresh(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Could not remove member"); }
    finally { setBusy(false); }
  }

  async function revoke(invitationId: number) {
    setBusy(true); setError(""); setNotice("");
    try { await revokeOrganizationInvitation(invitationId); await refresh(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Could not revoke invitation"); }
    finally { setBusy(false); }
  }

  if (loading) return <main className="mx-auto max-w-4xl px-5 py-12" role="status">Loading workspace…</main>;
  if (!workspace) return <main className="mx-auto max-w-4xl px-5 py-12"><h1 className="text-2xl font-semibold">Business workspace</h1><p role="alert" className="mt-3 text-sm text-destructive">{error}</p><Link href="/workloads" className="mt-5 inline-block text-sm text-primary underline">Back to workloads</Link></main>;
  const canInvite = workspace.current_role === "owner" || workspace.current_role === "admin";
  const isOwner = workspace.current_role === "owner";
  return (
    <main className="mx-auto min-h-screen max-w-5xl px-5 py-10 sm:px-8">
      <Link href="/workloads" className="text-sm text-primary underline">← Workloads</Link>
      <p className="mt-7 text-sm text-muted-foreground">Business workspace</p>
      <h1 className="text-3xl font-semibold">{workspace.organization_name}</h1>
      <p className="mt-2 text-sm text-muted-foreground">Your role: {workspace.current_role}</p>
      {error && <p role="alert" className="mt-5 rounded-lg border border-destructive p-3 text-sm text-destructive">{error}</p>}
      {notice && <p role="status" className="mt-5 rounded-lg border border-primary/30 bg-primary/5 p-3 text-sm">{notice}</p>}
      {manualInvitationUrl && <label className="mt-3 grid gap-1 text-sm">Invitation link<input readOnly value={manualInvitationUrl} onFocus={(event) => event.currentTarget.select()} className="rounded-md border bg-background p-2" /></label>}
      {canInvite && <form onSubmit={invite} className="mt-7 grid gap-3 rounded-xl border bg-card p-5 sm:grid-cols-[1fr_auto_auto]"><label className="grid gap-1 text-sm">Invite by email<input required type="email" maxLength={254} value={email} onChange={(event) => setEmail(event.target.value)} className="rounded-md border bg-background p-2" /></label><label className="grid gap-1 text-sm">Role<select value={role} onChange={(event) => setRole(event.target.value as typeof role)} className="rounded-md border bg-background p-2"><option value="member">Member</option><option value="admin">Admin</option></select></label><button disabled={busy} className="self-end rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground disabled:opacity-60">Send invitation</button></form>}
      <section className="mt-7 rounded-xl border bg-card p-5"><h2 className="text-lg font-semibold">Members</h2><ul className="mt-3 divide-y">{workspace.members.map((member) => <li key={member.user_id} className="flex flex-wrap items-center justify-between gap-3 py-3"><div><p className="font-medium">{member.email}</p><p className="text-xs text-muted-foreground">Joined {new Date(member.joined_at).toLocaleDateString()}</p></div><div className="flex items-center gap-2"><span className="rounded-full bg-muted px-2.5 py-1 text-xs">{member.role}</span>{isOwner && member.role !== "owner" && <><select aria-label={`Role for ${member.email}`} value={member.role} disabled={busy} onChange={(event) => void changeRole(member.user_id, event.target.value as "admin" | "member")} className="rounded-md border bg-background px-2 py-1 text-xs"><option value="member">Member</option><option value="admin">Admin</option></select><button disabled={busy} onClick={() => void remove(member.user_id)} className="rounded-md border px-2 py-1 text-xs">Remove</button></>}</div></li>)}</ul></section>
      <section className="mt-5 rounded-xl border bg-card p-5"><h2 className="text-lg font-semibold">Invitations</h2>{workspace.invitations.length === 0 ? <p className="mt-3 text-sm text-muted-foreground">No pending invitations.</p> : <ul className="mt-3 divide-y">{workspace.invitations.map((invitation) => <li key={invitation.id} className="flex flex-wrap items-center justify-between gap-3 py-3"><div><p className="font-medium">{invitation.email}</p><p className="text-xs text-muted-foreground">{invitation.role} · {invitation.status} · expires {new Date(invitation.expires_at).toLocaleDateString()}</p></div>{canInvite && invitation.status === "pending" && <button disabled={busy} onClick={() => void revoke(invitation.id)} className="rounded-md border px-2 py-1 text-xs">Revoke</button>}</li>)}</ul>}</section>
    </main>
  );
}

export function OrganizationInvitationPage() {
  const [token, setToken] = useState("");
  const [signedIn, setSignedIn] = useState<boolean>();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    const timer = window.setTimeout(() => {
      const parsed = new URLSearchParams(window.location.hash.slice(1)).get("token") ?? "";
      if (active) setToken(parsed);
      if (parsed) window.history.replaceState(null, "", window.location.pathname);
      getCurrentAccount().then(() => { if (active) setSignedIn(true); }).catch(() => { if (active) setSignedIn(false); });
    }, 0);
    return () => { active = false; window.clearTimeout(timer); };
  }, []);
  async function act(kind: "accept" | "reject") {
    setBusy(true); setError(""); setMessage("");
    try {
      const result = kind === "accept" ? await acceptOrganizationInvitation(token) : await rejectOrganizationInvitation(token);
      setMessage(result.message);
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Could not process invitation"); }
    finally { setBusy(false); }
  }
  return <main className="mx-auto grid min-h-screen max-w-lg content-center px-5 py-12"><h1 className="text-3xl font-semibold">Organization invitation</h1>{signedIn === undefined ? <p role="status" className="mt-3 text-sm text-muted-foreground">Checking invitation…</p> : !signedIn ? <><p className="mt-3 text-sm text-muted-foreground">Sign in with the invited email address, then reopen the invitation email to continue.</p><Link href="/login" className="mt-5 inline-block rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground">Sign in</Link></> : !token ? <p role="alert" className="mt-3 text-sm text-destructive">This invitation link is missing or expired.</p> : <><p className="mt-3 text-sm text-muted-foreground">Accepting joins the organization and grants the role assigned by its administrator.</p><div className="mt-5 flex gap-2"><button disabled={busy} onClick={() => void act("accept")} className="rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground">Accept</button><button disabled={busy} onClick={() => void act("reject")} className="rounded-md border px-4 py-2 text-sm">Decline</button></div></>}{error && <p role="alert" className="mt-4 text-sm text-destructive">{error}</p>}{message && <p role="status" className="mt-4 text-sm">{message}</p>}</main>;
}
