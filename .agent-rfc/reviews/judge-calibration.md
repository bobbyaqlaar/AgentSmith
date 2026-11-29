# Review — judge calibration (`.agent-rfc/designs/judge-calibration.md`)

## Pass 1 — findings: 4

Read against `docs/review-levers.md`, all groups, over the whole change (script, shadow-eval, tests, fixture, docs).

1. `one-verdict` — shadow-eval read a verdict with no numeric `score` (and no `error`) as 0.0, a fail, while
   calibration called it an error: two rules for "is this a verdict". Fixed: `eval_judge.no_verdict(scored)`, used by
   both; `test_a_verdict_without_a_score_is_not_a_failed_span`, `test_no_verdict_names_errors_and_missing_scores_only`.
2. `screens-tell-the-truth` — shadow-eval printed "no fail_below.shadow" when one was declared but unreadable
   (`_registry_fail_below` returns None for both). Fixed: "the judge role declares no readable fail_below.shadow".
3. `runnable-docs` — the guide assumed a checkout with a `.venv`; an install from `install-ai-stack.sh` lives in
   `~/.agent-framework`. Fixed: the guide names the install and 4.1.0.
4. `implemented-not-invoked` — the installer copies `fixtures/*_base.json`, `fixtures/security/` and
   `fixtures/compliance/` only, so `fixtures/judge-calibration/` would never reach an installed machine and the
   default `--cases` would not exist there. Fixed: the set is `fixtures/judge_calibration_base.json`, which the
   existing glob ships; `test_scratch_tenants.py` (which copies an install the same way) passes.

## Pass 2 — findings: 3

1. `ambiguous-signals` — an exception while setting up the judge (an unreadable registry) left through Python's
   default exit 1, which this tool uses for "not fit". Fixed: exit 2 "could not determine";
   `test_a_judge_that_cannot_be_set_up_is_undetermined_not_unfit`.
2. `identity-not-label` — the report did not record the kappa and agreement minimums it was judged against, so a run
   with lowered bars read the same as one at the defaults. Fixed: `min_kappa`, `min_agreement` in the report;
   `test_the_report_records_the_bars_it_was_judged_against`.
3. `screens-tell-the-truth` — with `--suite shadow` the printed YAML holds one suite; pasted as is, it would drop the
   role's `golden` bar. Fixed: the line says to keep the other suite's value (same test).

Hand mutation check after the fixes: eight mutants on the decision lines (`calibrate`'s error branch, kappa, the tie
rule, the golden separation check, the kappa minimum, shadow-eval's `no_verdict` branch and pass mark,
`no_verdict`'s bool rule). Seven were killed; the kappa-minimum mutant survived because every test that failed kappa
also failed agreement. Added `test_kappa_alone_can_make_a_judge_unfit`; it kills that mutant.

## Pass 3 — findings: 0

Re-read the design against the code (every Approach item and pillar), the guide's commands as a fresh install runs
them (`OLLAMA_BASE_URL` unset defaults to `http://localhost:11434` in `cost_router`; the fixture path resolves from
`~/.agent-framework/scripts`), and the CHANGELOG and manual text against behaviour. Nothing new.

## Pass 4 — findings: 1

1. The artifacts gate (enforce): `docs/judge-calibration.md` was neither an artifact nor declared reference
   documentation. Fixed: the guide is folded into `docs/UserManual.md` › Calibrating the judge on a new machine,
   and every reference (CHANGELOG, the script's docstring, the fixture's `_about`, the example's `models.yaml`)
   points there. Tests re-run: pass.

## Pass 5 — findings: 0

Re-read the moved guide in place (its commands unchanged) and grepped for links to the removed file: none.
The fold made the script's docstring line too long for ruff (E501); rewrapped, `ruff check .` clean.

## Pass 6 — findings: 1

1. The commit gate, dry-run on the staged tree: five pillar answers (P1, P7, P13, P14, P15) named nothing a reader
   can look up. Fixed: each names its file and the test that holds it.

## Pass 7 — findings: 0

The dry run of the commit gate on the staged tree passes.

## Pass 8 — findings: 1

Rebuilt on `main` `d2280a9` (29 Nov). The rebuilt graph puts six more files in this change's scope: the generated
`.agent-rfc/fixtures/trace_graph.json` (`main` added it) and `scripts/run-evals.py`,
`scripts/test/test_criteria_digest.py`, `test_fairness_evals.py`, `test_hallucination_evals.py` and
`test_judge_routing.py` — dependents of `scripts/eval_judge.py` that existed before and that the old graph missed
(its import edges were stale until #117). None of them changed on `main`. Read against `docs/review-levers.md`:
they import `judge_case`, `judge_prompt`, `criteria_digest` and `run_judge`, which this change leaves as they were;
`no_verdict` is new and nothing there defines or patches that name.

1. `docs-match-behaviour` — `no_verdict`'s docstring said every caller that turns scores into pass or fail asks it
   first. `run-evals.py` does not (`float(scored.get("score", 0.0))`), the sibling this review already left open as
   S2-3. Fixed: the docstring names the two callers that ask it and the one that does not.

## Pass 9 — findings: 0

Re-read the docstring against `shadow-eval.py`, `calibrate_judge.py` and `run-evals.py`'s row building, and the
graphs against the tree (`agentsmith gate kg check`). Nothing new.

## Pass 10 — findings: 0

Re-read this design's files that `.agent-rfc/designs/shadow-evals-on-a-staging-run.md` changes: `scripts/test/test_shadow_eval.py` (its helper stubs the renamed `_fetch_spans`; +3 tests) and `scripts/shadow-eval.py` (`--environment`). The pass mark, `no_verdict` and the annotation path are unchanged; every earlier test in the file passes. Reviewed in full in `.agent-rfc/reviews/shadow-evals-on-a-staging-run.md`.

## Pass 11 — findings: 3

The independent review of PR #123 (`.git/agentsmith/review-pr123.md`, local), read against this design:

1. R2 (minor) — `shadow_threshold()` read a bare-number `fail_below` (the golden suite's mean) as the shadow pass mark.
2. R3 (minor), `fix-the-class-not-the-case` — `no_verdict` accepted NaN, infinities and scores off 0–1.
3. R5 (nit), `docs-match-behaviour` — the manual's "Declare the thresholds" example used `falcon3:3b`, the judge it
   says could not be calibrated.

All three fixed in `.agent-rfc/designs/pr123-review-fixes.md`; this design's Approach is amended for R2 and R3.

## Pass 12 — findings: 0

Re-read `scripts/shadow-eval.py` (`shadow_threshold`), `scripts/eval_judge.py` (`no_verdict`) and
`scripts/calibrate_judge.py` (its callers treat any named reason as no verdict, unchanged) after the fixes. Reviewed
in full in `.agent-rfc/reviews/pr123-review-fixes.md`.

## Sign-off

Group 1 · DRY & shared code — [x] checked — one prompt builder (`shadow_prompt`) and one verdict rule (`no_verdict`) shared by shadow-eval and calibration; golden goes through `judge_case`; thresholds through run-evals' `_registry_fail_below`, rubric through `_load_criteria`.
Group 2 · Quality / safety — [x] checked — an errored or scoreless verdict is never a score; any error makes the run `could not determine`; nothing retries or substitutes a judge.
Group 3 · Architecture / hygiene — [x] checked — the fixture ships through the installer's existing glob; the tool recommends and the operator declares; CHANGELOG and manual updated; guide in `docs/UserManual.md` › Calibrating the judge on a new machine.
Group 4 · Process — [x] checked — design first (scope widened to `eval_judge.py` in pass 1, recorded in the design); new shadow-eval tests shown failing on the old code before the fix.
Group 5 · Intuitive UI — [x] n/a — no screen; CLI messages name the verdict and the case.
Group 6 · Signal integrity — [x] checked — three verdicts with distinct exit codes; partial never reads as calibrated; set validation refuses before any judge call.
Group 7 · Auth & session integrity — [x] n/a — no session or credential.
Group 8 · Security engineering — [x] checked — no new input surface beyond the operator's own `--cases` file, read as data into the existing prompt builders; no subprocess, no secret.
Group 9 · Regulation & compliance — [x] checked — the judge is reached through the existing eval route, which on a compliance profile keeps the endpoint inside the boundary (`require_inside_boundary`); the report keeps the evidence (judge, route, set digest, scores).
Group 10 · Code optimisation — [x] checked — one pass over the cases per suite; kappa over a 19-point grid is trivial.

Defect kind and siblings checked: "a judge that did not answer is read as a score of zero". Siblings: shadow-eval (fixed here), calibration (built with the rule). NOT covered: `run-evals.py` builds its row with `float(scored.get("score", 0.0))`, so a parseable verdict with no `score` and no `error` still becomes a 0.0 in a golden scorecard — filed in `docs/PRODUCT_BACKLOG.md` (Stage 2 findings).
Tests added: `scripts/test/test_calibrate_judge.py` (19 cases); `scripts/test/test_shadow_eval.py` +5 (judge error, missing score, declared threshold, default threshold, `no_verdict`).
Reproduced before fixing: yes — the two shadow-eval defects fail on the old `shadow-eval.py` ("Judged 1, failed 1" for a judge error; 0.6 passing at the fixed 0.5).
Mutation-checked: yes, by hand; eight mutants, all killed after one added test.
Fixtures re-pinned: n/a — a new fixture; each report pins it by sha256. `.agent-rfc/fixtures/knowledge_graph.json` regenerated for the new files.
Performance measured: n/a — 24 judge calls in 2 min 27 s on phi4-mini (M3, 8 GB), measured live as a smoke test.
Security gates: not run separately; ruff (with the repo's `S` rules as configured) clean.
Compliance evidence: n/a.
Manual-only levers: `runnable-docs` — the guide's command run live from a tenant directory in a clean environment (`env -i` plus the tenant's `.env`): judged at `http://127.0.0.1:11434/v1`, exit 2 on one malformed verdict, as designed.
Gates run: `ruff check .` (0.15.20, the pinned version) clean; `pytest scripts/test/test_calibrate_judge.py scripts/test/test_shadow_eval.py scripts/test/test_judge_routing.py scripts/test/test_scratch_tenants.py scripts/test/test_vendoring_retired.py scripts/test/test_design_tree_drift.py` pass; `agentsmith gate kg check` (regenerated); the full suite is not yet run on this tree (track C's runs share the machine).

Levers reviewed: `one-verdict`, `outage-is-not-a-finding`, `partial-is-not-complete`, `identity-not-label`, `declared-vs-enforced`, `guards-must-be-able-to-fail`, `runnable-docs`, `implemented-not-invoked`, `ambiguous-signals`, `screens-tell-the-truth`, `grep-for-siblings`, `fix-the-class-not-the-case`, `prove-it-fails-first`, `docs-match-behaviour`.

KG query: kg:c0c2bf9d0b31
