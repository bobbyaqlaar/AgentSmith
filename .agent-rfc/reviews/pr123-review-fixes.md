# Review — PR #123 review fixes (`.agent-rfc/designs/pr123-review-fixes.md`)

## Pass 1 — findings: 2

Read against `docs/review-levers.md`, all groups, over the diff: `scripts/shadow-eval.py`, `scripts/eval_judge.py`,
`scripts/promote-learning.py`, `agentsmith/cli.py`, `agentsmith/machine/ops.py`, the portal's `promotions.ts` and
Suggested promotions section, the Compose guard and the three `0.0.0.0:` files, the manual, backlog and archive.

1. `grep-for-siblings` — `scripts/sync-ui-feedback.py` also writes golden cases through `promote()`, and would have
   written `"source": "unstated"` though it knows the span. Fixed: it passes "Phoenix annotation (<label>) on span
   <id>", plus the span's `environment` when the span recorded one
   (`test_sync_records_the_span_a_case_came_from`, shown failing first). Added to the design's scope and Approach 3.
2. `guards-must-be-able-to-fail` — hand mutant M4 (the `math.isfinite` check removed) survived: the range check
   also refuses NaN and ±inf, so only the reason changed. Kept the check, because "outside 0–1" is not what is wrong
   with NaN, and added `test_a_non_finite_score_is_named_as_such`, which kills it.

Checked and clean:
- The contract: the portal reads `metadata.environment` from the annotation, not `attrs["environment"]`, so
  `portal/test/telemetryContract.test.ts` (every span attribute the portal reads is catalogued) still holds. The
  missing span-level `environment` is backlog S2-22. Phoenix's own schema on this Mac (`/openapi.json`,
  `SpanAnnotation`) returns `metadata` with each annotation.
- `declared-vs-enforced`: the pass mark, the verdict range and the host form are each enforced in code and tested;
  the manual's numbers are the reference example's `models.yaml` (`3dc7ae5f46ad`, 2026-11-26).
- Defaults: every new parameter is trailing with today's behaviour (`environment="production"`, `source=None`);
  an annotation or golden case without the new keys still reads, shown as "environment not recorded"/"unstated".

## Pass 2 — findings: 0

Re-read the whole diff in order after pass 1's fixes, the three amended designs against the code, and the moved
backlog rows against the archive (8 rows out, 8 in, numbers unchanged; nothing outside the backlog cites them as
open). Nothing new.

## Sign-off

Group 1 · DRY & shared code — [x] checked — the shadow mark still resolves through run-evals' `_registry_fail_below` for a mapping; one `no_verdict` for shadow-eval and calibration; one `promote()` for the CLI, the script and sync.
Group 2 · Quality / safety — [x] checked — three guards stricter, none weaker; fail-open on an unreadable registry, as before.
Group 3 · Architecture / hygiene — [x] checked — CHANGELOG (two entries), manual (calibration example, step 7, command table), backlog (S2-21, S2-22; fixed rows moved), archive section; the three source designs amended and their reviews given a pass.
Group 4 · Process — [x] checked — design first; every new test shown failing on the old code (24 Python, 2 portal) before any fix.
Group 5 · Intuitive UI — [x] checked — each suggested promotion shows its environment, amber for non-production; an old verdict says "environment not recorded" rather than nothing.
Group 6 · Signal integrity — [x] checked — an off-scale score is "no verdict" (not annotated, judged again next run), not a pass or a fail; a missing environment or source is shown as missing, never as production.
Group 7 · Auth & session integrity — [x] n/a — no session or credential; promotion stays a person's command.
Group 8 · Security engineering — [x] checked — the Compose guard now refuses every variable host that can be empty; the metadata value renders as React text.
Group 9 · Regulation & compliance — [x] checked — a golden case now records where it came from, which an audit of the eval set needs; no profile behaviour changes.
Group 10 · Code optimisation — [x] n/a — no hot path.

Defect kind and siblings checked: "a label held on the console, not in the record". Siblings: the annotation (fixed), the portal list (fixed), `promote-learning.py` and `sync-ui-feedback.py` (fixed), the Ops runs table and wire (NOT covered: S2-21, 4.2.0), the telemetry contract (NOT covered: S2-22).
Tests added: `scripts/test/test_shadow_eval.py` (+23 cases: environment in the annotation, default production, a staging run annotated staging; bare `fail_below` keeps 0.5, mapping read, mapping without shadow keeps 0.5; off-scale and non-finite scores; an off-scale score not annotated); `scripts/test/test_promotion_loop.py` +4; `agentsmith/test/test_cli.py` +1; `portal/test/promotions.test.ts` (new, 2, in `npm test`); `scripts/test/test_compose_ports_name_a_host.py` +7 cases.
Reproduced before fixing: yes — the new tests: 24 Python failures and both portal tests on the unfixed tree; the review's probes (`probe_shadow.py`, `probe_bare.py`) describe the same.
Mutation-checked: yes, by hand; nine mutants (annotation drops environment, run drops it, bare mark read, finite check removed, range check removed, source not written, CLI drops source, any variable host passes, portal hard-codes production), all killed after pass 1.
Fixtures re-pinned: n/a — the two generated graphs rebuilt (`agentsmith gate kg check`, `trace_graph.py --check` clean).
Performance measured: n/a.
Security gates: not run separately; ruff (with the repo's `S` rules as configured) clean.
Compliance evidence: n/a — no runtime or network change; nothing was started live.
Manual-only levers: `runnable-docs` — step 7's `--source` command not re-run live (no new staging run was made); the command it calls is covered by `test_promote_passes_its_source_to_the_script` and `test_the_promote_command_takes_a_source`. R7's IPv6 behaviour not verified live, as the review also noted.
Gates run: `ruff check .` (0.15.20) clean; the full suite, `pytest -q` — 3283 passed, 22 skipped, 0 failed (14 min 32 s, after a first run that failed only `test_the_committed_graph_is_what_the_tree_builds`, the trace graph left stale by edits made during the run, since rebuilt); portal `npm test` passed (including `scripts.test.ts`) and `tsc --noEmit` clean; `npm run test:db` not run (no database change); `agentsmith gate kg check` and `scripts/trace_graph.py --check` clean.

Levers reviewed: `screens-tell-the-truth`, `grep-for-siblings`, `fix-the-class-not-the-case`, `guards-must-be-able-to-fail`, `declared-vs-enforced`, `docs-match-behaviour`, `backlog-discipline`, `prove-it-fails-first`.

KG query: kg:098900f28535
