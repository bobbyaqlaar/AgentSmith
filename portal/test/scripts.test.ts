// portal/test/scripts.test.ts — every test file is run by an npm script CI runs
// (the 4.1.0 release review, R23), and the scripts that exist run.
import assert from "node:assert/strict";
import { execFileSync, spawnSync } from "node:child_process";
import { mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, symlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { test } from "node:test";

const pkg = JSON.parse(readFileSync(new URL("../package.json", import.meta.url), "utf-8"));
const run = `${pkg.scripts.test} ${pkg.scripts["test:db"]}`;

test("no test file is left out of npm test and npm run test:db", () => {
  const files = readdirSync(new URL("../test/", import.meta.url)).filter((name) => name.endsWith(".test.ts"));
  const missing = files.filter((name) => !run.includes(`test/${name}`));
  assert.deepEqual(missing, []);
});

test("no script calls `next lint`, which Next.js 16 removed (R27)", () => {
  assert.ok(!Object.values(pkg.scripts as Record<string, string>).some((s) => /\bnext lint\b/.test(s)));
});

test("lint script runs eslint and eslint.config.mjs holds D5 code-health budgets at warn", async () => {
  const lint = (pkg.scripts as Record<string, string>).lint;
  assert.ok(lint && /\beslint\b/.test(lint), `expected portal lint script using eslint, got ${lint}`);
  const portalCfg = (await import(new URL("../eslint.config.mjs", import.meta.url).href)).default as Array<{
    rules?: Record<string, unknown>;
  }>;
  const portalRules = portalCfg.find((entry) => entry.rules && "complexity" in entry.rules)?.rules ?? {};
  const expected: Record<string, unknown> = {
    complexity: 10,
    "max-lines": { max: 300, skipBlankLines: true, skipComments: true },
    "max-lines-per-function": { max: 60, skipBlankLines: true, skipComments: true, IIFEs: true },
    "max-depth": 4,
    "max-params": 5,
    "max-statements": 50,
  };
  for (const [rule, budget] of Object.entries(expected)) {
    assert.deepEqual(portalRules[rule], ["warn", budget], `portal/eslint.config.mjs ${rule} must be warn in 4.1.1`);
  }
});

test("ci-ts-react.yml code-health eslint config pins matching budgets and catches over-budget TypeScript", async () => {
  const workflow = readFileSync(new URL("../../workflow-templates/ci-ts-react.yml", import.meta.url), "utf-8");
  const match = workflow.match(/cat > "\$TOOL_DIR\/eslint\.config\.mjs" <<'EOF'\n([\s\S]*?)\n\s+EOF/);
  assert.ok(match, "ci-ts-react.yml must embed eslint.config.mjs");
  const configText = match[1].replace(/^          /gm, "");
  const portalCfg = (await import(new URL("../eslint.config.mjs", import.meta.url).href)).default as Array<{
    rules?: Record<string, unknown>;
  }>;
  const portalRules = portalCfg.find((entry) => entry.rules && "complexity" in entry.rules)?.rules ?? {};
  const work = mkdtempSync(join(tmpdir(), "a6-ts-health-"));
  const portalNodeModules = new URL("../node_modules", import.meta.url).pathname;
  const eslintBin = join(portalNodeModules, ".bin", "eslint");
  try {
    const toolDir = join(work, "tool");
    const projDir = join(work, "proj");
    mkdirSync(toolDir);
    mkdirSync(projDir);
    symlinkSync(portalNodeModules, join(toolDir, "node_modules"));
    const cfgPath = join(toolDir, "eslint.config.mjs");
    writeFileSync(cfgPath, configText);
    const ciCfg = (await import(pathToFileURL(cfgPath).href)).default as Array<{ rules?: Record<string, unknown> }>;
    const ciRules = ciCfg.find((entry) => entry.rules && "complexity" in entry.rules)?.rules ?? {};
    for (const rule of ["complexity", "max-lines", "max-lines-per-function", "max-depth", "max-params", "max-statements"]) {
      const portalEntry = portalRules[rule] as unknown[];
      const ciEntry = ciRules[rule] as unknown[];
      assert.deepEqual(ciEntry, ["error", portalEntry[1]], `ci-ts-react.yml ${rule} budget drifted from portal/eslint.config.mjs`);
    }
    const targetFile = join(projDir, "sample.tsx");
    writeFileSync(targetFile, "export function Ok({ label }: { label: string }) { return <span>{label}</span>; }\n");
    execFileSync(eslintBin, ["--config", cfgPath, "."], { cwd: projDir, encoding: "utf-8" });
    writeFileSync(targetFile, "export function bad(a: number, b: number, c: number, d: number, e: number, f: number) { return a + b + c + d + e + f; }\n");
    const badRun = spawnSync(eslintBin, ["--config", cfgPath, "."], { cwd: projDir, encoding: "utf-8" });
    assert.notEqual(badRun.status, 0);
    assert.ok(badRun.stdout.includes("max-params"), badRun.stdout);
  } finally {
    rmSync(work, { recursive: true, force: true });
  }
});
