// portal/test/auditCoverage.test.ts — OB-AUDIT-COVERAGE ("Audit every sign-in and human action").
//
// Proves via the TypeScript AST (symbol-level call tracing, not file-level grep):
//   1. Every mutating portal API handler (POST/PUT/PATCH/DELETE) under portal/app/api/
//      reaches appendAuditEvent() with actorId, or is in MACHINE_INGEST_ALLOWLIST
//      (machine-to-machine routes excluded from human auth in portal/proxy.ts).
//   2. Sign-in, sign-out, lockout, and access-export paths record their audit events.
//   3. The checker itself fails on unaudited routes, sibling false positives, partial
//      multi-method routes, and stale allowlist entries.

import assert from "node:assert/strict";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { dirname, join, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import ts from "typescript";

const PORTAL = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const API_DIR = join(PORTAL, "app", "api");
const HTTP_METHODS = new Set(["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"]);
const MUTATING_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);

const MACHINE_INGEST_ALLOWLIST: Readonly<Record<string, string>> = {
  "POST /api/compliance/sync": "CD compliance attestation sync (ops token; stores repo-signed attestations)",
  "POST /api/dev/ingest": "CI process-gate record ingest (dev ingest token; writes immutable dev_commits)",
  "POST /api/runs/ingest": "Deprecated worker run-status ingest (OPS_PORTAL_SYNC_TOKEN)",
  "POST /api/sync/history": "CD .agent-history.log issue sync (OPS_PORTAL_SYNC_TOKEN)",
};

interface ModuleIndex {
  filePath: string;
  source: ts.SourceFile;
  imports: Map<string, { targetPath: string; exportedName: string }>;
  decls: Map<string, ts.Node>;
}
interface RouteHandler { key: string; method: string; filePath: string; node: ts.Node; }
interface AuditEvidence { reachesAudit: boolean; hasActorId: boolean; eventTypes: Set<string>; }
type VirtualFiles = ReadonlyMap<string, string>;

function walkRouteFiles(dir: string): string[] {
  const out: string[] = [];
  for (const entry of readdirSync(dir)) {
    const full = join(dir, entry);
    if (statSync(full).isDirectory()) out.push(...walkRouteFiles(full));
    else if (entry === "route.ts") out.push(full);
  }
  return out.sort();
}

function resolveImportPath(fromFile: string, specifier: string, vf?: VirtualFiles): string | null {
  const base = specifier.startsWith("@/")
    ? join(PORTAL, specifier.slice(2))
    : specifier.startsWith(".") ? resolve(dirname(fromFile), specifier) : null;
  if (!base) return null;
  for (const candidate of [base, `${base}.ts`, `${base}.tsx`, join(base, "index.ts")]) {
    if (vf?.has(candidate)) return candidate;
    try { if (statSync(candidate).isFile()) return candidate; } catch { /* next */ }
  }
  return null;
}

function indexImports(stmt: ts.ImportDeclaration, mod: ModuleIndex, vf?: VirtualFiles): void {
  if (!ts.isStringLiteral(stmt.moduleSpecifier)) return;
  const targetPath = resolveImportPath(mod.filePath, stmt.moduleSpecifier.text, vf);
  const bindings = stmt.importClause?.namedBindings;
  if (!targetPath || !bindings || !ts.isNamedImports(bindings)) return;
  for (const el of bindings.elements) {
    mod.imports.set(el.name.text, { targetPath, exportedName: (el.propertyName ?? el.name).text });
  }
}

function indexStatement(stmt: ts.Statement, mod: ModuleIndex, vf?: VirtualFiles): void {
  if (ts.isImportDeclaration(stmt)) { indexImports(stmt, mod, vf); return; }
  if (ts.isFunctionDeclaration(stmt) && stmt.name) { mod.decls.set(stmt.name.text, stmt); return; }
  if (!ts.isVariableStatement(stmt)) return;
  for (const d of stmt.declarationList.declarations) {
    if (ts.isIdentifier(d.name) && d.initializer) mod.decls.set(d.name.text, d.initializer);
  }
}

function loadModule(filePath: string, cache: Map<string, ModuleIndex>, vf?: VirtualFiles): ModuleIndex {
  const cached = cache.get(filePath);
  if (cached) return cached;
  const text = vf?.get(filePath) ?? readFileSync(filePath, "utf8");
  const mod: ModuleIndex = {
    filePath,
    source: ts.createSourceFile(filePath, text, ts.ScriptTarget.Latest, true),
    imports: new Map(),
    decls: new Map(),
  };
  for (const stmt of mod.source.statements) indexStatement(stmt, mod, vf);
  cache.set(filePath, mod);
  return mod;
}

function matchReturnedProp(p: ts.ObjectLiteralElementLike, name: string, locals: Map<string, ts.Node>): ts.Node | null {
  if (ts.isShorthandPropertyAssignment(p) && p.name.text === name) return locals.get(name) ?? p;
  if (ts.isPropertyAssignment(p) && ts.isIdentifier(p.name) && p.name.text === name) {
    return ts.isIdentifier(p.initializer) ? (locals.get(p.initializer.text) ?? p.initializer) : p.initializer;
  }
  return null;
}

function recordLocal(n: ts.Node, locals: Map<string, ts.Node>): void {
  if (ts.isFunctionDeclaration(n) && n.name) locals.set(n.name.text, n);
  else if (ts.isVariableDeclaration(n) && ts.isIdentifier(n.name) && n.initializer) locals.set(n.name.text, n.initializer);
}

function findReturnedMember(factoryNode: ts.Node, memberName: string): ts.Node | null {
  let found: ts.Node | null = null;
  const locals = new Map<string, ts.Node>();
  const walk = (n: ts.Node): void => {
    recordLocal(n, locals);
    if (ts.isReturnStatement(n) && n.expression && ts.isObjectLiteralExpression(n.expression)) {
      for (const p of n.expression.properties) found = matchReturnedProp(p, memberName, locals) ?? found;
    }
    ts.forEachChild(n, walk);
  };
  walk(factoryNode);
  return found;
}

function resolveFactory(callee: ts.Expression, mod: ModuleIndex, cache: Map<string, ModuleIndex>, vf?: VirtualFiles) {
  if (!ts.isIdentifier(callee)) return null;
  const imp = mod.imports.get(callee.text);
  const targetMod = imp ? loadModule(imp.targetPath, cache, vf) : mod;
  const factoryNode = targetMod.decls.get(imp ? imp.exportedName : callee.text);
  return factoryNode ? { targetMod, factoryNode } : null;
}

function bindingElementHandler(
  el: ts.BindingElement, routePath: string, fallback: { filePath: string; node: ts.Node },
  resolved: { targetMod: ModuleIndex; factoryNode: ts.Node } | null,
): RouteHandler | null {
  if (!ts.isIdentifier(el.name) || !HTTP_METHODS.has(el.name.text)) return null;
  const prop = el.propertyName && ts.isIdentifier(el.propertyName) ? el.propertyName.text : el.name.text;
  const member = resolved ? findReturnedMember(resolved.factoryNode, prop) : null;
  return {
    key: `${el.name.text} ${routePath}`, method: el.name.text,
    filePath: member && resolved ? resolved.targetMod.filePath : fallback.filePath, node: member ?? fallback.node,
  };
}

function resolveDestructuredHandlers(decl: ts.VariableDeclaration, routePath: string, mod: ModuleIndex, cache: Map<string, ModuleIndex>, vf?: VirtualFiles): RouteHandler[] {
  if (!ts.isObjectBindingPattern(decl.name) || !decl.initializer || !ts.isCallExpression(decl.initializer)) return [];
  const resolved = resolveFactory(decl.initializer.expression, mod, cache, vf);
  const fallback = { filePath: mod.filePath, node: decl.initializer };
  return decl.name.elements.map((el) => bindingElementHandler(el, routePath, fallback, resolved)).filter((h): h is RouteHandler => h !== null);
}

function handlersFromVarStmt(stmt: ts.VariableStatement, routePath: string, mod: ModuleIndex, cache: Map<string, ModuleIndex>, vf?: VirtualFiles): RouteHandler[] {
  const out: RouteHandler[] = [];
  for (const d of stmt.declarationList.declarations) {
    if (ts.isIdentifier(d.name) && HTTP_METHODS.has(d.name.text) && d.initializer) {
      out.push({ key: `${d.name.text} ${routePath}`, method: d.name.text, filePath: mod.filePath, node: d.initializer });
    } else out.push(...resolveDestructuredHandlers(d, routePath, mod, cache, vf));
  }
  return out;
}

function extractHandlers(filePath: string, cache: Map<string, ModuleIndex>, vf?: VirtualFiles): RouteHandler[] {
  const mod = loadModule(filePath, cache, vf);
  const rel = relative(API_DIR, dirname(filePath)).replaceAll("\\", "/");
  const routePath = rel ? `/api/${rel}` : "/api";
  const out: RouteHandler[] = [];
  for (const stmt of mod.source.statements) {
    const exported = ts.canHaveModifiers(stmt) && ts.getModifiers(stmt)?.some((m) => m.kind === ts.SyntaxKind.ExportKeyword);
    if (!exported) continue;
    if (ts.isFunctionDeclaration(stmt) && stmt.name && HTTP_METHODS.has(stmt.name.text)) {
      out.push({ key: `${stmt.name.text} ${routePath}`, method: stmt.name.text, filePath, node: stmt });
    } else if (ts.isVariableStatement(stmt)) {
      out.push(...handlersFromVarStmt(stmt, routePath, mod, cache, vf));
    }
  }
  return out;
}

function mergeEvidence(dst: AuditEvidence, src: AuditEvidence): void {
  if (src.reachesAudit) dst.reachesAudit = true;
  if (src.hasActorId) dst.hasActorId = true;
  for (const et of src.eventTypes) dst.eventTypes.add(et);
}

function recordAuditProp(p: ts.ObjectLiteralElementLike, ev: AuditEvidence): void {
  if (ts.isShorthandPropertyAssignment(p) && p.name.text === "actorId") { ev.hasActorId = true; return; }
  if (!ts.isPropertyAssignment(p) || !ts.isIdentifier(p.name)) return;
  if (p.name.text === "actorId") ev.hasActorId = true;
  if (p.name.text === "eventType" && ts.isStringLiteral(p.initializer)) ev.eventTypes.add(p.initializer.text);
}

function inspectAuditCall(call: ts.CallExpression): AuditEvidence | null {
  const expr = call.expression;
  const matched =
    (ts.isIdentifier(expr) && expr.text === "appendAuditEvent") ||
    (ts.isPropertyAccessExpression(expr) && expr.name.text === "appendAuditEvent");
  if (!matched) return null;
  const ev: AuditEvidence = { reachesAudit: true, hasActorId: false, eventTypes: new Set() };
  const arg = call.arguments[0];
  if (arg && ts.isObjectLiteralExpression(arg)) for (const p of arg.properties) recordAuditProp(p, ev);
  return ev;
}

function resolveCallee(name: string, mod: ModuleIndex, cache: Map<string, ModuleIndex>, vf?: VirtualFiles) {
  const imp = mod.imports.get(name);
  if (imp) {
    const targetMod = loadModule(imp.targetPath, cache, vf);
    const node = targetMod.decls.get(imp.exportedName);
    return node ? { key: `${imp.targetPath}#${imp.exportedName}`, mod: targetMod, node } : null;
  }
  const local = mod.decls.get(name);
  return local ? { key: `${mod.filePath}#${name}`, mod, node: local } : null;
}

function traceAudit(node: ts.Node, mod: ModuleIndex, cache: Map<string, ModuleIndex>, visited: Set<string>, vf?: VirtualFiles): AuditEvidence {
  const result: AuditEvidence = { reachesAudit: false, hasActorId: false, eventTypes: new Set() };
  const walk = (n: ts.Node): void => {
    if (ts.isCallExpression(n)) {
      const direct = inspectAuditCall(n);
      if (direct) mergeEvidence(result, direct);
      else if (ts.isIdentifier(n.expression)) {
        const target = resolveCallee(n.expression.text, mod, cache, vf);
        if (target && !visited.has(target.key)) {
          visited.add(target.key);
          mergeEvidence(result, traceAudit(target.node, target.mod, cache, visited, vf));
        }
      }
    }
    ts.forEachChild(n, walk);
  };
  walk(node);
  return result;
}

function judgeHandler(h: RouteHandler, routeFile: string, allowlist: Readonly<Record<string, string>>, cache: Map<string, ModuleIndex>, vf?: VirtualFiles) {
  const ev = traceAudit(h.node, loadModule(h.filePath, cache, vf), cache, new Set(), vf);
  const inAllowlist = Object.prototype.hasOwnProperty.call(allowlist, h.key);
  const problems: string[] = [];
  if (ev.reachesAudit) {
    if (!ev.hasActorId) problems.push(`${h.key}: calls appendAuditEvent without an actorId property`);
    if (inAllowlist) problems.push(`${h.key}: reaches appendAuditEvent, so remove it from MACHINE_INGEST_ALLOWLIST`);
    return { audited: true, problems };
  }
  if (inAllowlist) {
    if (!allowlist[h.key].trim()) problems.push(`${h.key}: MACHINE_INGEST_ALLOWLIST entry has an empty reason`);
  } else {
    problems.push(`${h.key} (${relative(PORTAL, routeFile)}): mutating handler does not call appendAuditEvent and is not allowlisted`);
  }
  return { audited: false, problems };
}

function checkCoverage(routeFiles: string[], allowlist: Readonly<Record<string, string>>, vf?: VirtualFiles) {
  const cache = new Map<string, ModuleIndex>();
  const problems: string[] = [];
  const seen = new Set<string>();
  let mutatingCount = 0;
  let auditedCount = 0;
  for (const file of routeFiles) {
    const handlers = extractHandlers(file, cache, vf);
    if (handlers.length === 0) problems.push(`${relative(PORTAL, file)}: exports no recognised HTTP method`);
    for (const h of handlers.filter((x) => MUTATING_METHODS.has(x.method))) {
      mutatingCount += 1;
      seen.add(h.key);
      const judged = judgeHandler(h, file, allowlist, cache, vf);
      if (judged.audited) auditedCount += 1;
      problems.push(...judged.problems);
    }
  }
  for (const key of Object.keys(allowlist)) {
    if (!seen.has(key)) problems.push(`${key}: stale entry in MACHINE_INGEST_ALLOWLIST (no such mutating route handler)`);
  }
  return { problems, mutatingCount, auditedCount };
}

let passed = 0;
function test(name: string, fn: () => void) {
  try { fn(); passed += 1; console.log(`ok - ${name}`); } catch (err) {
    console.error(`not ok - ${name}`); console.error(err); process.exitCode = 1;
  }
}

test("every mutating portal API route calls appendAuditEvent (with actorId) or is explicitly allowlisted", () => {
  const files = walkRouteFiles(API_DIR);
  assert.ok(files.length >= 25, `expected >= 25 route files, found ${files.length}`);
  const { problems, mutatingCount, auditedCount } = checkCoverage(files, MACHINE_INGEST_ALLOWLIST);
  assert.ok(mutatingCount >= 18 && auditedCount >= 14);
  assert.deepEqual(problems, []);
});

test("every MACHINE_INGEST_ALLOWLIST route is excluded from human auth in proxy.ts", () => {
  const match = readFileSync(join(PORTAL, "proxy.ts"), "utf8").match(/matcher:\s*\n?\s*"([^"]+)"/);
  assert.ok(match, "portal/proxy.ts matcher not found");
  const excluded = [...match[1].matchAll(/(api\/[a-z0-9/_-]+)\(\?:\/\|\$\)/g)].map((m) => `/${m[1]}`);
  assert.ok(excluded.length >= 5);
  for (const key of Object.keys(MACHINE_INGEST_ALLOWLIST)) {
    const routePath = key.split(" ")[1];
    assert.ok(excluded.some((p) => routePath === p || routePath.startsWith(`${p}/`)), `${key} is not excluded in proxy.ts`);
  }
});

test("sign-in, sign-out, lockout, and access-export paths record their audit events", () => {
  const cache = new Map<string, ModuleIndex>();
  const checkRoute = (parts: string[], method: string, events: string[]) => {
    const file = join(API_DIR, ...parts, "route.ts");
    const h = extractHandlers(file, cache).find((x) => x.method === method);
    assert.ok(h, `${method} /api/${parts.join("/")} not found`);
    const ev = traceAudit(h.node, loadModule(file, cache), cache, new Set());
    assert.ok(ev.hasActorId, `${h.key} must pass actorId`);
    for (const e of events) assert.ok(ev.eventTypes.has(e), `${h.key} must record ${e}`);
  };
  checkRoute(["auth", "callback"], "GET", ["session_signin", "session_denied"]);
  checkRoute(["auth", "local-login"], "POST", ["session_signin", "session_denied"]);
  checkRoute(["auth", "logout"], "POST", ["session_signout"]);
  checkRoute(["admin", "access-export"], "GET", ["access_export"]);
  const proxyMod = loadModule(join(PORTAL, "proxy.ts"), cache);
  const proxyEv = traceAudit(proxyMod.decls.get("proxy")!, proxyMod, cache, new Set());
  assert.ok(proxyEv.eventTypes.has("session_denied") && proxyEv.hasActorId);
});

test("guard can fail: unaudited POST, sibling-function false positive, partial multi-method, stale allowlist", () => {
  const lib = join(PORTAL, "lib", "__synthAuditHelper.ts");
  const rUnaudited = join(API_DIR, "__synth-unaudited", "route.ts");
  const rSibling = join(API_DIR, "__synth-sibling", "route.ts");
  const rMulti = join(API_DIR, "__synth-multi", "route.ts");
  const vf = new Map<string, string>([
    [lib, `import { appendAuditEvent } from "./auditLog";
      export async function auditedFn(a: string) { await appendAuditEvent({ eventType: "config_change", actorId: a }); }
      export async function unauditedFn() { return 42; }`],
    [rUnaudited, `export async function POST() { return new Response("ok"); }`],
    [rSibling, `import { unauditedFn } from "@/lib/__synthAuditHelper"; export async function POST() { await unauditedFn(); }`],
    [rMulti, `import { auditedFn, unauditedFn } from "@/lib/__synthAuditHelper";
      export async function POST() { await auditedFn("a"); } export async function DELETE() { await unauditedFn(); }`],
  ]);
  assert.match(checkCoverage([rUnaudited], {}, vf).problems[0] ?? "", /POST \/api\/__synth-unaudited/);
  assert.match(checkCoverage([rSibling], {}, vf).problems[0] ?? "", /POST \/api\/__synth-sibling/);
  assert.match(checkCoverage([rMulti], {}, vf).problems[0] ?? "", /DELETE \/api\/__synth-multi/);
  assert.match(checkCoverage([], { "POST /api/gone": "stale" }, vf).problems[0] ?? "", /stale entry/);
});

console.log(`\n${passed} passed`);
