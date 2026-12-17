// POST /api/auth/local-login — cookie-backed local sign-in for non-SSO mode (D8).
// Excluded from proxy.ts via /api/auth/*; enforces CSRF, COMPLIANCE_PROFILE,
// SSO_ENABLED, lockout, no-account-oracle, signed httpOnly cookie, and audit log.

import { NextResponse } from "next/server";
import { appendAuditEvent } from "@/lib/auditLog";
import { decideLocalLogin } from "@/lib/localAuth";
import { SESSION_COOKIE_NAME, createSessionToken, sessionCookieOptions } from "@/lib/sessionToken";

export const dynamic = "force-dynamic";

export async function POST(request: Request) {
  const body = await request.json().catch(() => null);
  const decision = decideLocalLogin({
    method: request.method,
    headers: request.headers,
    url: request.url,
    body,
  });

  if (decision.kind === "refuse") {
    return NextResponse.json({ error: decision.error }, { status: decision.status });
  }

  if (decision.kind === "deny") {
    if (decision.lockedNow && decision.actor) {
      await appendAuditEvent({
        eventType: "session_denied",
        actorId: decision.actor,
        tenantId: null,
        details: { reason: "locked out after repeated failed sign-ins", method: "local" },
      }).catch(() => undefined); // the refusal stands whether or not it could be logged
    }
    return NextResponse.json({ error: decision.error }, { status: decision.status });
  }

  const sessionToken = await createSessionToken({ sub: decision.actor, name: decision.actor, mode: "local" });
  await appendAuditEvent({
    eventType: "session_signin",
    actorId: decision.actor,
    tenantId: null,
    details: { method: "local" },
  });

  const res = NextResponse.json({ ok: true, redirectTo: decision.redirectTo });
  res.cookies.set(SESSION_COOKIE_NAME, sessionToken, sessionCookieOptions());
  return res;
}
