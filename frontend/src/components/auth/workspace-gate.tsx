"use client";

import { type ReactNode, useEffect, useState } from "react";
import Link from "next/link";

import { ApiError, getCurrentAccount, logoutAccount } from "@/lib/api-client";

export function WorkspaceGate({ children }: { children: ReactNode }) {
  const [ready, setReady] = useState(false);
  const [error, setError] = useState("");
  const [signOutError, setSignOutError] = useState("");

  useEffect(() => {
    let active = true;
    getCurrentAccount()
      .then(() => {
        if (active) setReady(true);
      })
      .catch((cause: unknown) => {
        if (!active) return;
        if (cause instanceof ApiError && cause.status === 401) {
          const next = `${window.location.pathname}${window.location.search}`;
          window.location.replace(`/login?next=${encodeURIComponent(next)}`);
        } else {
          setError(cause instanceof Error ? cause.message : "Could not verify account session");
        }
      });
    return () => {
      active = false;
    };
  }, []);

  async function signOut() {
    setSignOutError("");
    try {
      await logoutAccount();
      window.location.replace("/");
    } catch (cause) {
      setSignOutError(cause instanceof Error ? cause.message : "Could not sign out");
    }
  }

  if (error) {
    return (
      <main className="mx-auto max-w-3xl px-5 py-12">
        <h1 className="text-2xl font-semibold">Workspace unavailable</h1>
        <p role="alert" className="mt-3 text-sm text-destructive">
          {error}
        </p>
      </main>
    );
  }
  if (!ready) {
    return (
      <main className="mx-auto max-w-3xl px-5 py-12" role="status">
        Checking secure session…
      </main>
    );
  }
  return (
    <>
      <div className="mx-auto flex max-w-6xl items-center justify-end gap-3 px-5 pt-3 sm:px-8">
        <Link href="/team" className="rounded-md border px-3 py-1.5 text-sm">Business team</Link>
        <Link href="/analytics" className="rounded-md border px-3 py-1.5 text-sm">Analytics</Link>
        {signOutError && (
          <p role="alert" className="text-xs text-destructive">
            {signOutError}
          </p>
        )}
        <button
          type="button"
          onClick={() => void signOut()}
          className="rounded-md border px-3 py-1.5 text-sm"
        >
          Sign out
        </button>
      </div>
      {children}
    </>
  );
}
