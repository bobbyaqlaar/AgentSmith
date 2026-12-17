// portal/test/promotions.test.ts — getSuggestedPromotions() names the
// environment each shadow-eval verdict came from (PR #123 review R1,
// .agent-rfc/designs/pr123-review-fixes.md).
//
// A staging run's failures and a production run's failures used to reach the
// Suggested promotions list identically. The environment is read from the
// annotation's metadata, which scripts/shadow-eval.py writes, not from the
// span: the telemetry contract has no span-level `environment` (S2-22).

import assert from "node:assert/strict";
import { getSuggestedPromotions } from "../lib/promotions.ts";

let passed = 0;
function test(name: string, fn: () => Promise<void> | void) {
  return (async () => {
    try {
      await fn();
      passed += 1;
      console.log(`ok - ${name}`);
    } catch (err) {
      console.error(`not ok - ${name}`);
      console.error(err);
      process.exitCode = 1;
    }
  })();
}

const originalFetch = globalThis.fetch;

function phoenixWith(annotations: unknown[]) {
  globalThis.fetch = (async (url: string) => {
    if (String(url).includes("/span_annotations")) return new Response(JSON.stringify({ data: annotations }));
    return new Response(
      JSON.stringify({
        data: ["a", "b", "c", "d"].map((id) => ({
          context: { span_id: id, trace_id: `t-${id}` },
          attributes: { "input.value": `in ${id}`, "output.value": `out ${id}` },
        })),
      }),
    );
  }) as typeof fetch;
}

const fail = (span_id: string, metadata?: unknown) => ({
  span_id,
  result: { label: "fail", score: 0.1, explanation: "no evidence" },
  ...(metadata === undefined ? {} : { metadata }),
});

await test("each suggestion names the environment its verdict recorded", async () => {
  phoenixWith([
    fail("a", { "eval.type": "shadow", environment: "staging" }),
    fail("b", { "eval.type": "shadow", environment: "production" }),
  ]);
  const scan = await getSuggestedPromotions("http://phoenix:6006");
  assert.ok(scan);
  assert.deepEqual(
    scan.failures.map((f) => [f.spanId, f.environment]),
    [
      ["a", "staging"],
      ["b", "production"],
    ],
  );
});

await test("a verdict that recorded no environment is shown as not recorded, never as production", async () => {
  phoenixWith([fail("c"), fail("d", { "eval.type": "shadow", environment: 7 })]);
  const scan = await getSuggestedPromotions("http://phoenix:6006");
  assert.ok(scan);
  assert.deepEqual(
    scan.failures.map((f) => f.environment),
    [null, null],
  );
});

await test("falls back to span-level environment when annotation metadata omits it (S2-22)", async () => {
  globalThis.fetch = (async (url: string | URL) => {
    const s = String(url);
    if (s.includes("/span_annotations")) {
      return new Response(JSON.stringify({ data: [fail("e", { "eval.type": "shadow" })] }));
    }
    return new Response(
      JSON.stringify({
        data: [
          {
            context: { span_id: "e", trace_id: "t-e" },
            attributes: { "input.value": "in e", "output.value": "out e", environment: "production" },
          },
        ],
      }),
    );
  }) as typeof fetch;
  const scan = await getSuggestedPromotions("http://phoenix:6006");
  assert.ok(scan);
  assert.deepEqual(
    scan.failures.map((f) => [f.spanId, f.environment]),
    [["e", "production"]],
  );
});

globalThis.fetch = originalFetch;
console.log(`${passed} passed`);
