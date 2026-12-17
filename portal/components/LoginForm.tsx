"use client";

import { useRef, useState } from "react";
import { Card } from "@/components/ui/Card";
import { submitOnce } from "@/lib/submitOnce";

const INPUT_CLASS =
  "w-full rounded-md border border-black/15 dark:border-white/15 " +
  "bg-black/[0.02] dark:bg-white/[0.04] px-3 py-2 text-sm " +
  "focus:outline-none focus:ring-2 focus:ring-blue-600/50";

const REASON_NOTICE: Record<string, string> = {
  expired: "Your session expired. Please sign in again.",
  signed_out: "You have been signed out.",
};

function LoginField({
  id, label, type, autoComplete, autoFocus, value, onChange,
}: {
  id: string;
  label: string;
  type: "text" | "password";
  autoComplete: string;
  autoFocus?: boolean;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <div>
      <label htmlFor={id} className="block text-sm font-medium mb-1">{label}</label>
      <input
        id={id}
        name={id}
        type={type}
        required
        autoComplete={autoComplete}
        autoFocus={autoFocus}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className={INPUT_CLASS}
      />
    </div>
  );
}

async function postLocalLogin(username: string, password: string, redirectTo: string): Promise<string> {
  const resp = await fetch("/api/auth/local-login", {
    method: "POST",
    headers: { "content-type": "application/json", accept: "application/json" },
    body: JSON.stringify({ username, password, redirect_to: redirectTo }),
  });
  const data = (await resp.json().catch(() => ({}))) as { error?: string; redirectTo?: string };
  if (!resp.ok) throw new Error(data.error ?? `Sign-in failed (HTTP ${resp.status}).`);
  return typeof data.redirectTo === "string" && data.redirectTo.startsWith("/") ? data.redirectTo : redirectTo;
}

export function LoginForm({ redirectTo, reason }: { redirectTo: string; reason: string | null }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const inFlight = useRef({ busy: false });
  const notice = reason ? (REASON_NOTICE[reason] ?? null) : null;

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    let destination = redirectTo;
    const result = await submitOnce(inFlight.current, async () => {
      destination = await postLocalLogin(username, password, redirectTo);
    });
    if (result.ok) {
      window.location.assign(destination);
      return;
    }
    setBusy(false);
    if (result.error) setError(result.error);
  }

  return (
    <Card className="p-6">
      <h1 className="text-lg font-semibold mb-1">Sign in to AgentSmith</h1>
      <p className="text-sm text-black/60 dark:text-white/60 mb-5">Enter your Ops Portal credentials to continue.</p>
      {notice && !error && (
        <p role="status" className="mb-4 rounded-md border border-black/10 dark:border-white/10 bg-black/[0.03] dark:bg-white/[0.05] px-3 py-2 text-sm">
          {notice}
        </p>
      )}
      {error && (
        <p role="alert" className="mb-4 rounded-md border border-red-500/30 bg-red-500/10 px-3 py-2 text-sm text-red-700 dark:text-red-400">
          {error}
        </p>
      )}
      <form onSubmit={onSubmit} className="space-y-4">
        <LoginField id="login-username" label="Username" type="text" autoComplete="username" autoFocus value={username} onChange={setUsername} />
        <LoginField id="login-password" label="Password" type="password" autoComplete="current-password" value={password} onChange={setPassword} />
        <button
          type="submit"
          disabled={busy}
          className="w-full rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50 transition-colors"
        >
          {busy ? "Signing in…" : "Sign in"}
        </button>
      </form>
    </Card>
  );
}
