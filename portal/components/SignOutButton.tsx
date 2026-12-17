"use client";

import { useRef, useState } from "react";
import { submitOnce } from "@/lib/submitOnce";

export function SignOutButton({ actor }: { actor: string }) {
  const [busy, setBusy] = useState(false);
  const inFlight = useRef({ busy: false });

  async function onSignOut() {
    setBusy(true);
    let destination = "/login?reason=signed_out";
    const result = await submitOnce(inFlight.current, async () => {
      const resp = await fetch("/api/auth/logout", {
        method: "POST",
        headers: { accept: "application/json" },
        keepalive: true,
      });
      const data = (await resp.json().catch(() => ({}))) as { redirectTo?: string };
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      if (typeof data.redirectTo === "string" && data.redirectTo.startsWith("/")) {
        destination = data.redirectTo;
      }
    });
    if (result.ok) {
      window.location.assign(destination);
      return;
    }
    setBusy(false);
  }

  return (
    <div className="flex items-center gap-2 text-sm">
      <span className="text-black/60 dark:text-white/60 hidden sm:inline">{actor}</span>
      <button
        type="button"
        onClick={onSignOut}
        disabled={busy}
        className="text-sm px-3 py-1.5 rounded-md border border-black/10 dark:border-white/10
                   hover:bg-black/5 dark:hover:bg-white/5 disabled:opacity-50 transition-colors"
      >
        {busy ? "Signing out…" : "Sign out"}
      </button>
    </div>
  );
}
