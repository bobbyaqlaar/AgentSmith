---
status: active
scope:
  - scripts/shadow-eval.py
  - scripts/eval_judge.py
  - scripts/promote-learning.py
  - scripts/sync-ui-feedback.py
  - scripts/test/test_shadow_eval.py
  - scripts/test/test_promotion_loop.py
  - scripts/test/test_compose_ports_name_a_host.py
  - agentsmith/cli.py
  - agentsmith/machine/ops.py
  - agentsmith/test/test_cli.py
  - portal/lib/promotions.ts
  - portal/app/ops/apps/[id]/page.tsx
  - portal/test/promotions.test.ts
  - portal/package.json
  - docker-compose.auth.yml
  - templates/onprem-deploy/docker-compose.envoy.yml
  - templates/onprem-deploy/docker-compose.traefik.yml
  - .agent-rfc/fixtures/knowledge_graph.json
  - .agent-rfc/fixtures/trace_graph.json
  - docs/UserManual.md
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - CHANGELOG.md
---
# PR #123 review fixes: a staging verdict stays labelled, and three guards that took too much

## Problem

The independent review of PR #123 (`.git/agentsmith/review-pr123.md`, local; head 05fab54) found one major, three
minors and four nits. Each comes from a design on this branch:

- **R1 (major), `shadow-evals-on-a-staging-run`.** The staging run is labelled only while it runs. The
  `shadow_eval` annotation carries `{"eval.type": "shadow"}` and nothing else (`scripts/shadow-eval.py`
  `_annotate_shadow_result`). The portal's Suggested promotions (`portal/lib/promotions.ts`,
  `portal/app/ops/apps/[id]/page.tsx`) shows no environment. `scripts/promote-learning.py` calls every case "a
  production trace" and writes a golden case with no source. So once the operator switches back to production,
  nothing stored says which verdicts and which golden cases came from staging. Cause: the label was put in the
  manual and the CHANGELOG, not in the records (`screens-tell-the-truth`; "Labelled, not hidden" held only on the
  console).
- **R2 (minor), `judge-calibration`.** `shadow_threshold()` takes `fail_below.shadow` through run-evals'
  `_registry_fail_below`, which returns a bare `fail_below: 0.80` for every suite. A bare number is the documented
  short form for the golden suite's mean (`scripts/run-evals.py`). Shadow evals then fail every span below 0.80 and
  print "fail_below.shadow on the judge role". A per-span pass mark and a suite-mean bar are different numbers
  (`judge-calibration.md` › Approach 4).
- **R3 (minor), `judge-calibration`.** `eval_judge.no_verdict` accepts any int or float as a verdict: NaN (which
  `json.loads` reads), `-1`, `8` from a judge answering on 0–10. This is the class the design names, "the judge
  did not answer is read as a score", with another sibling: an answer on another scale is read as a score on this
  one.
- **R4 (minor), `listeners-on-loopback`.** `scripts/test/test_compose_ports_name_a_host.py` counts any `${…}` as a
  host. With the variable empty, `"${BIND}:4317:4317"`, `"${BIND:-}:4317:4317"` and
  `"${BIND-127.0.0.1}:4317:4317"` all publish on every interface, and all three pass. That is the S2-19 defect,
  passed by its own guard.
- **Nits.** R5: the manual's calibration example declares thresholds on `falcon3:3b`, the judge the same guide says
  could not be calibrated (S2-15). R6: shadow-eval's `--since-hours` help still says "production spans". R7: the
  auth sidecar's and the proxies' `0.0.0.0:` is IPv4 only, while `listeners-on-loopback` says their behaviour is
  unchanged. R8: the Stage 2 findings table keeps rows marked Fixed in the open backlog (`backlog-discipline`).

Found while reading for R1: the telemetry contract (`contract/telemetry/v1/attributes.json`) catalogues
`environment` on the Resource only. shadow-eval has always filtered on a span-level `environment`, and the
example's prediction span writes one. The portal is held to the catalogue for every span attribute it reads
(`portal/test/telemetryContract.test.ts`), so it cannot read the span's `environment` without a contract change.

## Approach

1. **The verdict carries its environment (R1).** `_annotate_shadow_result(span_id, scored, pass_mark, environment)`
   writes `"environment": <the environment sampled>` beside `"eval.type": "shadow"` in the annotation's metadata.
   `run_shadow_eval` passes the environment it was asked for, which `_fetch_spans` has already matched on every
   span it returns. The default stays `production`.
2. **The portal shows it (R1).** `getSuggestedPromotions` reads the annotation's `metadata.environment`, which
   Phoenix returns with each annotation, not the span's attribute (the contract finding above). Each suggestion
   gains `environment: string | null`. The page shows it as a badge next to the score: `staging`/`development` in
   the warning tone, `production` neutral, and "environment not recorded" for annotations written before this
   change, never a guess.
3. **The golden case records its source (R1).** `promote(…, source=None)` writes `"source"` on every case it
   writes: the caller's text, or `"unstated"` when none is given, so a missing source is visible. `--source` on
   `promote-learning.py` and on `agentsmith promote` (passed through by `agentsmith.machine.ops.promote`). The
   docstrings say "a trace", not "a production trace". The manual's Stage 2 step 7 command carries
   `--source 'staging run stage2-shadow-<n>'`. The other caller, `scripts/sync-ui-feedback.py`, passes
   "Phoenix annotation (<label>) on span <id>", with the span's `environment` when it recorded one.
4. **Two backlog rows for 4.2.0 (R1, deferred).** S2-21: the Ops wire (`contract/ops/v1`) and the Recent runs
   table carry no environment, so a staging run and a production run of one app look alike there. S2-22: the
   telemetry contract has no span-level `environment`, which shadow-eval selects on. Both are option A's
   neighbours (S2-1) and are recorded, not built.
5. **A bare `fail_below` is not a shadow pass mark (R2).** `shadow_threshold()` reads the judge role's
   `fail_below` itself, first. If it is set and is not a mapping, the pass mark is `DEFAULT_SHADOW_PASS` and the
   source says why: "a bare fail_below bars the golden suite's mean; declare fail_below: {shadow: …}". A mapping
   goes through `_registry_fail_below("shadow")` as now, so the two scripts still read one place. Fail-open on an
   unreadable registry, as now.
6. **A verdict's score is a finite number in [0, 1] (R3).** `no_verdict` names a NaN, an infinity or a number
   off the scale ("score 8 is outside 0–1"). It still accepts 0 and 1, and still refuses booleans and strings.
   Callers are unchanged: shadow-eval and `calibrate_judge` already treat a named reason as "no verdict".
7. **A variable host counts only with a non-empty default (R4).** `_short_form_names_host` keeps the host part's
   text. A host that holds a variable must be exactly `${NAME:-<non-empty default>}`. `${NAME}`, `${NAME:-}`,
   `${NAME-…}`, `${NAME:?…}` and `${NAME?…}` are refused. Variables in the port positions are unchanged.
8. **Nits.** R5: the manual's example uses `gemma3:4b` with the reference example's calibrated
   `fail_below: {shadow: 0.80, golden: 0.95}`. R6: the help says "spans of the chosen environment". R7: the three
   comments say "every IPv4 interface". The `listeners-on-loopback` design says the same, and that an IPv6 client
   needs a `[::]:` line. No `[::]:` line is added: on a host with IPv6 off, Docker refuses to publish it, and that
   was not tested live. R8: the Fixed Stage 2 rows (S2-2, S2-5…S2-8, S2-13, S2-16, S2-19) move to
   `docs/PRODUCT_ARCHIVE.md` with their date and the design that fixed them. The table's lead says that fixed rows
   leave it.

The three designs these come from (`shadow-evals-on-a-staging-run`, `judge-calibration`, `listeners-on-loopback`)
are amended where their text claimed what this changes. Their reviews record a pass pointing here.

## Pillars

- P1 applies — this design; the requirement is the independent review of PR #123 (findings R1–R8), Stage 2 step 17 in `docs/PRODUCT_BACKLOG.md`.
- P2 applies — reuses run-evals' `_registry_fail_below` for a mapping, `_shared.load_registry`, the portal's `Badge` and `phoenixFetch`, and the existing `promote()`; no new dependency.
- P3 applies — the shadow-eval annotation gains one metadata key (`scripts/shadow-eval.py` `_annotate_shadow_result`); no span changes.
- P4 applies — each fix has a test that fails without it: `scripts/test/test_shadow_eval.py` (environment in the annotation body; a bare `fail_below` keeps 0.5; NaN, ±inf, −1 and 8 are not verdicts), `scripts/test/test_promotion_loop.py` (the source is written; `"unstated"` when none; a synced case names its span and environment), `agentsmith/test/test_cli.py` (`--source` reaches the script), `portal/test/promotions.test.ts` (the environment is read from the annotation's metadata; null when absent), `scripts/test/test_compose_ports_name_a_host.py` (the five variable forms refused).
- P7 applies — Python and TypeScript; every new parameter is a trailing keyword with the old behaviour as default (`environment="production"`, `source=None`); the portal type gains a field.
- P8 applies — annotation metadata is free-form in Phoenix, so `scripts/shadow-eval.py` adds a key without a wire change; `portal/lib/promotions.ts` reads it; the two contract gaps are backlog rows S2-21 and S2-22 in `docs/PRODUCT_BACKLOG.md`.
- P9 n/a — no workflow or activity changes.
- P10 n/a — no routing changes.
- P11 applies — `portal/app/ops/apps/[id]/page.tsx` renders the metadata value as React text in a badge, never as HTML, and `portal/lib/promotions.ts` reads only a string (`portal/test/promotions.test.ts`: a number reads as not recorded).
- P12 applies — no credential is read or written; `--source` is free text the operator types, and the manual tells them to name the run, not the person.
- P13 applies — three guards get stricter and none weaker: `scripts/shadow-eval.py` (`test_a_bare_fail_below_is_not_a_shadow_pass_mark`), `scripts/eval_judge.py` (`test_a_score_off_the_zero_to_one_scale_is_not_a_verdict`), `scripts/test/test_compose_ports_name_a_host.py` (`test_a_variable_host_without_a_default_is_refused`); existing tests keep their assertions.
- P14 applies — the two generated graph fixtures, `.agent-rfc/fixtures/knowledge_graph.json` and `.agent-rfc/fixtures/trace_graph.json`, are rebuilt from the tree (`scripts/test/test_trace_graph.py` holds the second); no golden or baseline is re-pinned.
- P15 applies — none of the three unknowns is guessed: an old annotation shows "environment not recorded" (`portal/test/promotions.test.ts`), a promotion with no source records "unstated" (`test_promote_without_a_source_says_it_is_unstated`), and an off-scale score is no verdict (`test_an_off_scale_score_is_not_annotated`).
- P16 applies — the fixes are independent and each reverts on its own; an annotation or golden case without the new keys still reads (`portal/lib/promotions.ts` returns null, `scripts/promote-learning.py` writes "unstated").

## Deviations

none

## Dependencies

none

## Levers

- `screens-tell-the-truth` — the portal names each verdict's environment, or says it was not recorded.
- `fix-the-class-not-the-case` — R3 closes the scale sibling of "no verdict read as a score"; R4 closes every
  empty-variable form, not the one probed.
- `guards-must-be-able-to-fail` — each new refusal has a test that fails with the old code.
- `docs-match-behaviour` — the manual's examples use the judge and the command the Stage 2 run used.
- `backlog-discipline` — fixed rows move to the archive; the two deferred gaps get rows.
