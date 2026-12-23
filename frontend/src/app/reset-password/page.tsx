"use client";

import { useEffect, useState } from "react";

import { ResetPasswordForm } from "@/components/auth/auth-forms";

export default function ResetPasswordPage() {
  const [token, setToken] = useState("");
  useEffect(() => {
    const timer = window.setTimeout(() => {
      const value = new URLSearchParams(window.location.hash.slice(1)).get("token") ?? "";
      setToken(value);
      window.history.replaceState(null, "", window.location.pathname);
    }, 0);
    return () => window.clearTimeout(timer);
  }, []);
  return <ResetPasswordForm token={token} />;
}
