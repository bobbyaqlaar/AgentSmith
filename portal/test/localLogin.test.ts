// portal/test/localLogin.test.ts — prove-it-fails-first tests for P2b (D8)
// cookie-backed HTML /login, local session proxy, RBAC parity, CSRF, lockout,
// open-redirect refusal, and COMPLIANCE_PROFILE enforcement.

import assert from "node:assert/strict";
import { test } from "node:test";

import { ACTOR_HEADER, GRANTS_HEADER, decodeActorHeader, decodeGrantsHeader, getAccessForBasicUser } from "../lib/authz";
import { INVALID_CREDENTIALS_ERROR, decideLocalLogin, decideLocalProxy, logoutRedirectPath } from "../lib/localAuth";
import { isCrossSiteRequest } from "../lib/safeUrl";
import { createSessionToken, refreshedSessionToken, verifySessionToken } from "../lib/sessionToken";
import { LOCKOUT_SECONDS, MAX_FAILURES } from "../lib/signInPolicy";

const ORIGIN = "http://localhost:3000";
const MULTI_USERS = JSON.stringify([
  { username: "alice", password: "alice-secret", grants: [{ role: "operator", apps: ["acme"] }] },
  { username: "bob", password: "bob-secret", grants: [{ role: "developer", apps: ["beta"] }] },
]);

async function withEnv(env: Record<string, string | undefined>, fn: () => Promise<void> | void) {
  const keys = [
    "SSO_ENABLED", "COMPLIANCE_PROFILE", "SSO_SESSION_SECRET", "SESSION_SECRET",
    "OPS_PORTAL_USER", "OPS_PORTAL_PASSWORD", "OPS_PORTAL_USERS",
    "SESSION_IDLE_MINUTES", "SESSION_ABSOLUTE_HOURS",
  ];
  const saved = Object.fromEntries(keys.map((k) => [k, process.env[k]]));
  for (const k of keys) {
    if (env[k] === undefined) delete process.env[k];
    else process.env[k] = env[k];
  }
  try {
    await fn();
  } finally {
    for (const k of keys) {
      if (saved[k] === undefined) delete process.env[k];
      else process.env[k] = saved[k];
    }
  }
}

const allowRevocation = async () => "allow" as const;

test("wantsHtml redirects unauthenticated browser to /login?redirect_to=..., non-HTML gets 401 Basic", async () => {
  await withEnv({ OPS_PORTAL_USERS: MULTI_USERS }, async () => {
    const html = await decideLocalProxy({
      method: "GET", pathname: "/ops/acme", search: "?tab=dlq", url: `${ORIGIN}/ops/acme?tab=dlq`,
      headers: new Headers({ accept: "text/html,application/xhtml+xml" }),
      sessionCookie: undefined, checkRevocation: allowRevocation,
    });
    assert.equal(html.kind, "redirect");
    assert.equal(html.location, "/login?redirect_to=%2Fops%2Facme%3Ftab%3Ddlq");

    const api = await decideLocalProxy({
      method: "GET", pathname: "/api/tenants", search: "", url: `${ORIGIN}/api/tenants`,
      headers: new Headers({ accept: "application/json" }),
      sessionCookie: undefined, checkRevocation: allowRevocation,
    });
    assert.equal(api.kind, "unauthorized");
  });
});

test("HTTP Basic Auth still works for API/CLI callers without a session cookie", async () => {
  await withEnv({ OPS_PORTAL_USERS: MULTI_USERS }, async () => {
    const auth = "Basic " + Buffer.from("alice:alice-secret").toString("base64");
    const res = await decideLocalProxy({
      method: "GET", pathname: "/api/tenants", search: "", url: `${ORIGIN}/api/tenants`,
      headers: new Headers({ accept: "application/json", authorization: auth }),
      sessionCookie: undefined, checkRevocation: allowRevocation,
    });
    assert.equal(res.kind, "allow");
    assert.equal(decodeActorHeader(res.headers.get(ACTOR_HEADER)), "alice");
    assert.deepEqual(decodeGrantsHeader(res.headers.get(GRANTS_HEADER)), [{ role: "operator", apps: ["acme"] }]);
  });
});

test("valid local cookie grants exact live RBAC grants and strips forged access headers", async () => {
  await withEnv({ OPS_PORTAL_USERS: MULTI_USERS }, async () => {
    const token = await createSessionToken({ sub: "bob", name: "bob", mode: "local" });
    const forged = new Headers({
      accept: "text/html",
      [GRANTS_HEADER]: encodeURIComponent(JSON.stringify([{ role: "super_user", apps: "*" }])),
      [ACTOR_HEADER]: "root",
      "x-af-role": "admin",
      "x-af-tenant-scope": "*",
    });
    const res = await decideLocalProxy({
      method: "GET", pathname: "/dev", search: "", url: `${ORIGIN}/dev`,
      headers: forged, sessionCookie: token, checkRevocation: allowRevocation,
    });
    assert.equal(res.kind, "allow");
    assert.equal(decodeActorHeader(res.headers.get(ACTOR_HEADER)), "bob");
    assert.deepEqual(decodeGrantsHeader(res.headers.get(GRANTS_HEADER)), [{ role: "developer", apps: ["beta"] }]);
    assert.equal(res.headers.get("x-af-role"), null);
    assert.equal(res.headers.get("x-af-tenant-scope"), null);
  });
});

test("GET /login strips forged access headers before passing through", async () => {
  await withEnv({ OPS_PORTAL_USERS: MULTI_USERS }, async () => {
    const forged = new Headers({
      accept: "text/html",
      [GRANTS_HEADER]: encodeURIComponent(JSON.stringify([{ role: "super_user", apps: "*" }])),
      [ACTOR_HEADER]: "forged-admin",
    });
    const res = await decideLocalProxy({
      method: "GET", pathname: "/login", search: "", url: `${ORIGIN}/login`,
      headers: forged, sessionCookie: undefined, checkRevocation: allowRevocation,
    });
    assert.equal(res.kind, "passthrough");
    assert.equal(res.headers.get(GRANTS_HEADER), null);
    assert.equal(res.headers.get(ACTOR_HEADER), null);
  });
});

test("SSO-mode session token is rejected by local proxy (channel-precedence)", async () => {
  await withEnv({ OPS_PORTAL_USERS: MULTI_USERS, SSO_SESSION_SECRET: "s".repeat(40) }, async () => {
    const ssoToken = await createSessionToken({ sub: "alice", email: "alice@example.com", mode: "sso" });
    const res = await decideLocalProxy({
      method: "GET", pathname: "/ops", search: "", url: `${ORIGIN}/ops`,
      headers: new Headers({ accept: "text/html" }),
      sessionCookie: ssoToken, checkRevocation: allowRevocation,
    });
    assert.equal(res.kind, "redirect");
    assert.match(res.location, /^\/login\?.*reason=expired/);
  });
});

test("revoked or fail-closed-unavailable local cookie is refused without falling through", async () => {
  await withEnv({ OPS_PORTAL_USERS: MULTI_USERS }, async () => {
    const token = await createSessionToken({ sub: "alice", name: "alice", mode: "local" });
    const revoked = await decideLocalProxy({
      method: "GET", pathname: "/ops", search: "", url: `${ORIGIN}/ops`,
      headers: new Headers({ accept: "text/html" }),
      sessionCookie: token, checkRevocation: async () => "deny",
    });
    assert.equal(revoked.kind, "redirect");
    assert.match(revoked.location, /reason=expired/);

    const unavailable = await decideLocalProxy({
      method: "GET", pathname: "/ops", search: "", url: `${ORIGIN}/ops`,
      headers: new Headers({ accept: "application/json", authorization: "Basic " + Buffer.from("alice:alice-secret").toString("base64") }),
      sessionCookie: token, checkRevocation: async () => "unavailable",
    });
    assert.equal(unavailable.kind, "unavailable");
  });
});

test("COMPLIANCE_PROFILE strictly refuses non-SSO proxy and local login", async () => {
  await withEnv({ OPS_PORTAL_USERS: MULTI_USERS, COMPLIANCE_PROFILE: "dubai-gov" }, async () => {
    const proxyRes = await decideLocalProxy({
      method: "GET", pathname: "/ops", search: "", url: `${ORIGIN}/ops`,
      headers: new Headers({ accept: "text/html" }),
      sessionCookie: undefined, checkRevocation: allowRevocation,
    });
    assert.equal(proxyRes.kind, "misconfigured");

    const loginRes = decideLocalLogin({
      method: "POST", url: `${ORIGIN}/api/auth/local-login`,
      headers: new Headers({ "sec-fetch-site": "same-origin" }),
      body: { username: "alice", password: "alice-secret" },
    });
    assert.equal(loginRes.kind, "refuse");
    assert.equal(loginRes.status, 403);
  });
});

test("SSO_ENABLED=true refuses local login with 404", async () => {
  await withEnv({ OPS_PORTAL_USERS: MULTI_USERS, SSO_ENABLED: "true" }, async () => {
    const loginRes = decideLocalLogin({
      method: "POST", url: `${ORIGIN}/api/auth/local-login`,
      headers: new Headers({ "sec-fetch-site": "same-origin" }),
      body: { username: "alice", password: "alice-secret" },
    });
    assert.equal(loginRes.kind, "refuse");
    assert.equal(loginRes.status, 404);
  });
});

test("cross-site CSRF requests are refused (sec-fetch-site and mismatched Origin)", async () => {
  assert.equal(isCrossSiteRequest({ method: "POST", url: `${ORIGIN}/api/auth/local-login`, headers: new Headers({ "sec-fetch-site": "cross-site" }) }), true);
  assert.equal(isCrossSiteRequest({ method: "POST", url: `${ORIGIN}/api/auth/local-login`, headers: new Headers({ origin: "https://evil.example" }) }), true);
  assert.equal(isCrossSiteRequest({ method: "POST", url: `${ORIGIN}/api/auth/local-login`, headers: new Headers({ "sec-fetch-site": "same-origin", origin: ORIGIN }) }), false);
  assert.equal(isCrossSiteRequest({ method: "GET", url: `${ORIGIN}/ops`, headers: new Headers({ "sec-fetch-site": "cross-site" }) }), false);

  await withEnv({ OPS_PORTAL_USERS: MULTI_USERS }, async () => {
    const res = decideLocalLogin({
      method: "POST", url: `${ORIGIN}/api/auth/local-login`,
      headers: new Headers({ "sec-fetch-site": "cross-site" }),
      body: { username: "alice", password: "alice-secret" },
    });
    assert.equal(res.kind, "refuse");
    assert.equal(res.status, 403);
  });
});

test("open redirect targets are refused and fall back to /", async () => {
  await withEnv({ OPS_PORTAL_USERS: MULTI_USERS }, async () => {
    for (const bad of ["//evil.example/steal", "/\\evil.example", "https://evil.example", "javascript:alert(1)"]) {
      const res = decideLocalLogin({
        method: "POST", url: `${ORIGIN}/api/auth/local-login`,
        headers: new Headers({ "sec-fetch-site": "same-origin" }),
        body: { username: "alice", password: "alice-secret", redirect_to: bad },
      });
      assert.equal(res.kind, "allow");
      assert.equal(res.redirectTo, "/");
    }
    const ok = decideLocalLogin({
      method: "POST", url: `${ORIGIN}/api/auth/local-login`,
      headers: new Headers({ "sec-fetch-site": "same-origin" }),
      body: { username: "alice", password: "alice-secret", redirect_to: "/ops/acme?tab=dlq" },
    });
    assert.equal(ok.kind, "allow");
    assert.equal(ok.redirectTo, "/ops/acme?tab=dlq");
  });
});

test("lockout and no-account-oracle parity on local login", async () => {
  await withEnv({ OPS_PORTAL_USERS: MULTI_USERS }, async () => {
    const baseTime = 1_800_000_000_000;
    const unknown = decideLocalLogin({
      method: "POST", url: `${ORIGIN}/api/auth/local-login`,
      headers: new Headers({ "sec-fetch-site": "same-origin" }),
      body: { username: "nobody", password: "wrong" }, now: baseTime,
    });
    assert.equal(unknown.kind, "deny");
    assert.equal(unknown.error, INVALID_CREDENTIALS_ERROR);
    assert.equal(unknown.lockedNow, false);

    const locks: boolean[] = [];
    for (let i = 0; i < MAX_FAILURES; i++) {
      const r = decideLocalLogin({
        method: "POST", url: `${ORIGIN}/api/auth/local-login`,
        headers: new Headers({ "sec-fetch-site": "same-origin" }),
        body: { username: "bob", password: "wrong" }, now: baseTime,
      });
      assert.equal(r.kind, "deny");
      assert.equal(r.error, INVALID_CREDENTIALS_ERROR);
      locks.push(r.lockedNow);
    }
    assert.deepEqual(locks, [...Array(MAX_FAILURES - 1).fill(false), true]);

    const lockedRightPass = decideLocalLogin({
      method: "POST", url: `${ORIGIN}/api/auth/local-login`,
      headers: new Headers({ "sec-fetch-site": "same-origin" }),
      body: { username: "bob", password: "bob-secret" }, now: baseTime + 1000,
    });
    assert.equal(lockedRightPass.kind, "deny");
    assert.equal(lockedRightPass.error, INVALID_CREDENTIALS_ERROR);
    assert.equal(lockedRightPass.lockedNow, false);

    const unlocked = decideLocalLogin({
      method: "POST", url: `${ORIGIN}/api/auth/local-login`,
      headers: new Headers({ "sec-fetch-site": "same-origin" }),
      body: { username: "bob", password: "bob-secret" }, now: baseTime + LOCKOUT_SECONDS * 1000 + 1,
    });
    assert.equal(unlocked.kind, "allow");
  });
});

test("local session token rotates with credentials, preserves mode on refresh, and logout redirects cleanly", async () => {
  await withEnv({ OPS_PORTAL_USER: "ops", OPS_PORTAL_PASSWORD: "pw1", SESSION_IDLE_MINUTES: "15", SESSION_ABSOLUTE_HOURS: "1" }, async () => {
    const now = Math.floor(Date.now() / 1000);
    const token = await createSessionToken({ sub: "ops", name: "ops", mode: "local" }, now);
    const verified = await verifySessionToken(token);
    assert.equal(verified?.mode, "local");
    const refreshed = await refreshedSessionToken(verified!, now + 300);
    assert.ok(refreshed);
    assert.equal((await verifySessionToken(refreshed!))?.mode, "local");
    assert.equal(getAccessForBasicUser("ops")?.actor, "ops");
    assert.equal(getAccessForBasicUser("removed"), null);
    assert.equal(logoutRedirectPath({}), "/login?reason=signed_out");
    assert.equal(logoutRedirectPath({ SSO_ENABLED: "true" }), "/");

    process.env.OPS_PORTAL_PASSWORD = "pw2";
    assert.equal(await verifySessionToken(token), null, "rotating local password must invalidate derived sessions");
  });
});

test("wantsHtml redirect still reports lockedNow when Basic Auth triggers lockout", async () => {
  const users = JSON.stringify([{ username: "carol", password: "secret", grants: [{ role: "operator", apps: "*" }] }]);
  await withEnv({ OPS_PORTAL_USERS: users }, async () => {
    const t = 1_900_000_000_000;
    const badAuth = "Basic " + Buffer.from("carol:wrong").toString("base64");
    let last: Awaited<ReturnType<typeof decideLocalProxy>> | null = null;
    for (let i = 0; i < MAX_FAILURES; i++) {
      last = await decideLocalProxy({
        method: "GET", pathname: "/ops", search: "", url: `${ORIGIN}/ops`,
        headers: new Headers({ accept: "text/html", authorization: badAuth }),
        sessionCookie: undefined, checkRevocation: allowRevocation, now: t,
      });
    }
    assert.equal(last?.kind, "redirect");
    assert.equal(last.lockedNow, true);
    assert.equal(last.lockedActor, "carol");
  });
});
