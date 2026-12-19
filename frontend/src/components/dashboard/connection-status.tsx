"use client";

import { useEffect, useState } from "react";

import { getHealth, type HealthResponse } from "@/lib/api-client";

type ConnectionState =
  | { status: "checking" }
  | { status: "connected"; health: HealthResponse }
  | { status: "unavailable" };

export function ConnectionStatus() {
  const [connection, setConnection] = useState<ConnectionState>({ status: "checking" });

  useEffect(() => {
    const controller = new AbortController();
    getHealth(controller.signal)
      .then((health) => setConnection({ status: "connected", health }))
      .catch(() => {
        if (!controller.signal.aborted) setConnection({ status: "unavailable" });
      });

    return () => controller.abort();
  }, []);

  const connected = connection.status === "connected";
  const label =
    connection.status === "checking"
      ? "Checking API"
      : connected
        ? "API connected"
        : "API unavailable";

  return (
    <section
      aria-labelledby="connection-heading"
      className="rounded-2xl border border-border bg-card p-6 shadow-sm sm:p-8"
    >
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-sm font-medium text-muted-foreground">Foundation status</p>
          <h2 id="connection-heading" className="mt-1 text-xl font-semibold tracking-tight">
            Backend connection
          </h2>
        </div>
        <div
          aria-live="polite"
          className={`inline-flex items-center gap-2 rounded-full px-3 py-1.5 text-sm font-medium ${
            connection.status === "checking"
              ? "bg-muted text-muted-foreground"
              : connected
                ? "bg-emerald-50 text-emerald-800"
                : "bg-amber-50 text-amber-900"
          }`}
        >
          <span
            aria-hidden="true"
            className={`size-2 rounded-full ${
              connection.status === "checking"
                ? "bg-muted-foreground"
                : connected
                  ? "bg-emerald-600"
                  : "bg-amber-600"
            }`}
          />
          {label}
        </div>
      </div>
      <p className="mt-5 max-w-2xl text-sm leading-6 text-muted-foreground">
        {connection.status === "checking"
          ? "Checking the Lecortar API health endpoint."
          : connected
            ? "The API is responding. Database status reports configuration only, not a live connection check."
            : "The API did not respond. Start the backend and confirm NEXT_PUBLIC_API_BASE_URL and CORS_ORIGINS."}
      </p>
      {connected && (
        <dl className="mt-6 grid gap-4 border-t border-border pt-5 text-sm sm:grid-cols-2">
          <div>
            <dt className="text-muted-foreground">Service</dt>
            <dd className="mt-1 font-medium">{connection.health.service}</dd>
          </div>
          <div>
            <dt className="text-muted-foreground">PostgreSQL configuration</dt>
            <dd className="mt-1 font-medium">
              {connection.health.database === "configured" ? "Configured" : "Not configured"}
            </dd>
          </div>
        </dl>
      )}
    </section>
  );
}
