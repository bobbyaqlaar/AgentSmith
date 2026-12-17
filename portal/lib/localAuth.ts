// portal/lib/localAuth.ts — pure decision logic for non-SSO cookie-backed HTML
// /login, local proxy session/Basic precedence, and logout redirect (D8).
// Kept free of Next.js imports so unit tests drive the exact decision rules.

import {
  ACTOR_HEADER,
  GRANTS_HEADER,
  encodeActorHeader,
  encodeGrantsHeader,
  getAccessForBasicUser,
  stripAccessHeaders,
  type Grant,
} from "./authz";
import { isCrossSiteRequest, safeRedirectPath } from "./safeUrl";
import { refreshedSessionToken, verifySessionToken } from "./sessionToken";
import { basicSignIn, verifyLocalSignIn } from "./signInPolicy";
import type { RevocationDecision } from "./ssoRevocationMode";

export const INVALID_CREDENTIALS_ERROR = "Invalid username or password.";
const MAX_FIELD_LENGTH = 1024;

export function wantsHtml(headers: Headers): boolean {
  return (headers.get("accept") ?? "").includes("text/html");
}

export function hasLocalCredentialsConfig(env: Record<string, string | undefined> = process.env): boolean {
  return Boolean(env.OPS_PORTAL_USERS || (env.OPS_PORTAL_USER && env.OPS_PORTAL_PASSWORD));
}

export function logoutRedirectPath(env: Record<string, string | undefined> = process.env): string {
  return env.SSO_ENABLED === "true" ? "/" : "/login?reason=signed_out";
}

function attachAccess(baseHeaders: Headers, grants: Grant[], actor: string | null): Headers {
  const headers = stripAccessHeaders(baseHeaders);
  headers.set(GRANTS_HEADER, encodeGrantsHeader(grants));
  headers.set(ACTOR_HEADER, encodeActorHeader(actor));
  return headers;
}

export type LocalLoginDecision =
  | { kind: "allow"; actor: string; redirectTo: string }
  | { kind: "deny"; status: 401; error: string; actor: string; lockedNow: boolean }
  | { kind: "refuse"; status: 403 | 404 | 500; error: string };

function parseLoginBody(body: unknown): { username: string; password: string; redirectTo: string | null } | null {
  if (!body || typeof body !== "object") return null;
  const record = body as Record<string, unknown>;
  if (typeof record.username !== "string" || typeof record.password !== "string") return null;
  if (!record.username || !record.password) return null;
  if (record.username.length > MAX_FIELD_LENGTH || record.password.length > MAX_FIELD_LENGTH) return null;
  const redirectTo = typeof record.redirect_to === "string" ? record.redirect_to : null;
  return { username: record.username, password: record.password, redirectTo };
}

export function decideLocalLogin(input: {
  method: string;
  headers: Headers;
  url: string;
  body: unknown;
  env?: Record<string, string | undefined>;
  now?: number;
}): LocalLoginDecision {
  const env = input.env ?? process.env;
  if (isCrossSiteRequest(input)) return { kind: "refuse", status: 403, error: "cross-site requests are refused" };
  if (env.COMPLIANCE_PROFILE) {
    return { kind: "refuse", status: 403, error: "Local sign-in is refused under a compliance profile; SSO is required." };
  }
  if (env.SSO_ENABLED === "true") {
    return { kind: "refuse", status: 404, error: "Local sign-in is disabled when SSO_ENABLED=true." };
  }
  if (!hasLocalCredentialsConfig(env)) {
    return { kind: "refuse", status: 500, error: "Ops Portal misconfigured: local credentials are not set." };
  }
  const parsed = parseLoginBody(input.body);
  if (!parsed) {
    return { kind: "deny", status: 401, error: INVALID_CREDENTIALS_ERROR, actor: "", lockedNow: false };
  }
  const result = verifyLocalSignIn(parsed.username, parsed.password, input.now);
  if (!result.granted) {
    return { kind: "deny", status: 401, error: INVALID_CREDENTIALS_ERROR, actor: parsed.username, lockedNow: result.lockedNow };
  }
  const redirectTo = safeRedirectPath(parsed.redirectTo, input.url) ?? "/";
  return { kind: "allow", actor: result.granted.actor ?? parsed.username, redirectTo };
}

export type LocalProxyDecision =
  | { kind: "passthrough"; headers: Headers }
  | { kind: "allow"; headers: Headers; refreshedToken: string | null }
  | { kind: "redirect"; location: string; lockedNow: boolean; lockedActor: string | null }
  | { kind: "unauthorized"; lockedNow: boolean; lockedActor: string | null }
  | { kind: "unavailable"; error: string }
  | { kind: "misconfigured"; error: string };

function buildLoginRedirect(pathname: string, search: string, url: string, hadCookie: boolean): string {
  const params = new URLSearchParams();
  const safeTarget = safeRedirectPath(`${pathname}${search}`, url);
  if (safeTarget && safeTarget !== "/login" && !safeTarget.startsWith("/login?")) {
    params.set("redirect_to", safeTarget);
  }
  if (hadCookie) params.set("reason", "expired");
  const qs = params.toString();
  return qs ? `/login?${qs}` : "/login";
}

async function checkLocalCookie(
  token: string,
  headers: Headers,
  checkRevocation: (jti: string | undefined) => Promise<RevocationDecision>,
): Promise<LocalProxyDecision | null> {
  const session = await verifySessionToken(token);
  if (!session || session.mode !== "local") return null;
  const rev = await checkRevocation(session.jti);
  if (rev === "unavailable") {
    return { kind: "unavailable", error: "session revocation check unavailable (SSO_REVOCATION_MODE=fail-closed)" };
  }
  if (rev === "deny") return null;
  const access = getAccessForBasicUser(session.sub);
  if (!access) return null;
  const refreshedToken = await refreshedSessionToken(session);
  return { kind: "allow", headers: attachAccess(headers, access.grants, access.actor), refreshedToken };
}

function checkLocalConfig(env: Record<string, string | undefined>): LocalProxyDecision | null {
  if (env.COMPLIANCE_PROFILE) {
    return { kind: "misconfigured", error: "Ops Portal misconfigured: a compliance profile requires SSO_ENABLED=true; HTTP Basic is refused." };
  }
  if (!hasLocalCredentialsConfig(env)) {
    return {
      kind: "misconfigured",
      error:
        "Ops Portal misconfigured: OPS_PORTAL_USER and OPS_PORTAL_PASSWORD must be set " +
        "(or OPS_PORTAL_USERS for multi-user RBAC) before the portal will serve traffic " +
        "(docs/DESIGN.md › Universal Observability Platform — no unauthenticated team-shared deployments).",
    };
  }
  return null;
}

function decideUnauthenticated(
  input: { pathname: string; search: string; url: string; headers: Headers; sessionCookie: string | undefined; now?: number },
): LocalProxyDecision {
  const signIn = basicSignIn(input.headers.get("authorization"), input.now);
  if (signIn?.granted) {
    return { kind: "allow", headers: attachAccess(input.headers, signIn.granted.grants, signIn.granted.actor), refreshedToken: null };
  }
  const lockedNow = Boolean(signIn?.lockedNow);
  const lockedActor = lockedNow && signIn ? signIn.user : null;
  if (wantsHtml(input.headers)) {
    return { kind: "redirect", location: buildLoginRedirect(input.pathname, input.search, input.url, Boolean(input.sessionCookie)), lockedNow, lockedActor };
  }
  return { kind: "unauthorized", lockedNow, lockedActor };
}

export async function decideLocalProxy(input: {
  method: string;
  pathname: string;
  search: string;
  url: string;
  headers: Headers;
  sessionCookie: string | undefined;
  env?: Record<string, string | undefined>;
  checkRevocation: (jti: string | undefined) => Promise<RevocationDecision>;
  now?: number;
}): Promise<LocalProxyDecision> {
  const configError = checkLocalConfig(input.env ?? process.env);
  if (configError) return configError;
  if (input.pathname === "/login" && (input.method === "GET" || input.method === "HEAD")) {
    return { kind: "passthrough", headers: stripAccessHeaders(input.headers) };
  }
  if (input.sessionCookie) {
    const cookieDecision = await checkLocalCookie(input.sessionCookie, input.headers, input.checkRevocation);
    if (cookieDecision) return cookieDecision;
  }
  return decideUnauthenticated(input);
}
