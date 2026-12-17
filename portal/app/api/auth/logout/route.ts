import { NextResponse } from "next/server";
import { cookies } from "next/headers";
import { SESSION_COOKIE_NAME, sessionCookieOptions, verifySessionToken } from "@/lib/sessionToken";
import { revokeSession } from "@/lib/sessionRevocation";
import { appendAuditEvent } from "@/lib/auditLog";
import { logoutRedirectPath } from "@/lib/localAuth";
import { isCrossSiteRequest } from "@/lib/safeUrl";

export async function POST(request: Request) {
  if (isCrossSiteRequest(request)) {
    return NextResponse.json({ error: "cross-site requests are refused" }, { status: 403 });
  }

  // Revoke server-side (not just delete the cookie client-side) so a copy of
  // this token leaked/cached elsewhere stops working immediately instead of
  // remaining valid for the rest of its TTL (docs/PRODUCT_ARCHIVE.md 4.14).
  const token = (await cookies()).get(SESSION_COOKIE_NAME)?.value;
  if (token) {
    const session = await verifySessionToken(token);
    if (session?.jti) {
      await revokeSession(session.jti);
      await appendAuditEvent({
        eventType: "session_signout",
        actorId: session.email ?? session.sub,
        tenantId: null,
        details: { mode: session.mode },
      });
    }
  }

  const redirectTo = logoutRedirectPath();
  const wantsJson = (request.headers.get("accept") ?? "").includes("application/json");
  const res = wantsJson
    ? NextResponse.json({ ok: true, redirectTo })
    : NextResponse.redirect(new URL(redirectTo, request.url), 303);
  res.cookies.set(SESSION_COOKIE_NAME, "", sessionCookieOptions(0));
  return res;
}
