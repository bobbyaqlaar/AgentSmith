# Review — the reference example on owned hardware (`.agent-rfc/designs/reference-example-on-owned-hardware.md`)

## Pass 1 — findings: 3

Read against `docs/review-levers.md` over the example, its test and the manual's walkthrough.

1. `docs-match-behaviour` — `agents/README.md` still said the gate always waits on the unaddressed signal. Fixed: it
   names the compliance path and the trailing-series anomaly rule.
2. `screens-tell-the-truth` — on a compliance profile `resolve_hitl.py` sent a signal the gate ignores, then printed
   "trigger_workflow.py should now complete". Fixed: it refuses and points to Ops › Human decisions.
3. Process — no CHANGELOG line. Added.

## Pass 2 — findings: 1

1. `docs-match-behaviour` — the workflow's module docstring still described only the signal gate. Fixed.
Verified live (`implemented-not-invoked`): the example, copied unchanged into a standalone tenant on the dubai-gov
profile, ran its documented default series `[70, 71, 69, 72, 95]`: the anomaly gate tripped, the model call was
recorded with host 127.0.0.1, the request reached the portal queue with `requested_by`, a different reviewer
approved it, and the workflow completed (`stage2-run-201740`). The worker started without the MAJOR-version
warning.

## Pass 3 — findings: 0

Re-read the design against the code and the walkthrough (`docs/UserManual.md` › Run the reference example app end to
end) against the files a copy now contains. Nothing new.

## Pass 4 — findings: 1

1. The commit gate, dry-run on the staged tree: five pillar answers (P1, P7, P9, P13, P15) named nothing a reader
   can look up. Fixed: each names its file and the test that holds it.

## Pass 5 — findings: 0

The dry run of the commit gate on the staged tree passes.

## Pass 6 — findings: 0

Rebuilt on `main` `d2280a9` (29 Nov). The scope gains one file, the generated `.agent-rfc/fixtures/trace_graph.json`
(`main` added it; rebuilt here, `agentsmith gate kg check` clean). Of what `main` changed, the example reaches
`agentsmith.compliance` and, through the gate, `agentsmith/workflows/base_workflow.py`, where a decision must now
also name its request (`request_record_id`). Read against `docs/review-levers.md`: `resolve_hitl.py` sends no
decision on a profile and points to the portal, whose decision on `main` carries the record id
(`portal/lib/hitl.ts`); off a profile its unaddressed signal is unchanged. The tests below pass on the merged tree.
The live run predates `main`'s portal; nothing here claims it was repeated. Nothing new.

## Pass 7 — findings: 2

The example's judge changes from `falcon3:3b` to `gemma3:4b` (owner, 2026-11-26), on the calibration evidence:
`falcon3:3b` gave no verdict to 19 of 48 calls at temperature 0 (a trial at 0.2 with a fixed seed still left 15
of 48 empty, so that change was dropped, not shipped); `gemma3:4b`
calibrated twice with identical scores (shadow kappa 0.67, golden 0.92) and the role declares the recommended
`fail_below: {shadow: 0.80, golden: 0.95}` with the set's digest. Read against `docs/review-levers.md`:

1. `docs-match-behaviour` — the manual's Stage 2 step 1 told a reader to `launchctl setenv OLLAMA_NO_CLOUD 1` and
   reopen the app; Ollama.app 0.40.17 starts its server with its own `OLLAMA_NO_CLOUD=0`, so that step proved
   nothing. Fixed: the step runs `ollama serve` from a clean environment and checks the log line
   `Ollama cloud disabled: true` (S2-16).
2. `runnable-docs` — the walkthrough and the calibration guide pulled `falcon3:3b`; a reader following them would
   calibrate a judge that cannot be calibrated. Fixed: both pull `gemma3:4b`, and the guide says one prompt does not
   clear a model and names the memory margin (free memory fell to 3% while it loaded on 8 GB).

The framework's own default judge (`agentsmith/models.yaml`) is still `falcon3:3b`: filed as S2-15, not changed here.

## Pass 8 — findings: 0

Re-read the example's `models.yaml` (no role shares the judge's id; `test_every_role_in_the_example_registry_is_local`
passes), the manual's changed passages run in order, and the CHANGELOG entry against the file. Nothing new.

## Pass 9 — findings: 1

1. `fix-the-class-not-the-case` / process — the seeded-judge-sampling change (a judge role's own `temperature` and
   `seed`) did not rescue `falcon3:3b`, and with the example's judge on `gemma3:4b` at the default temperature
   nothing used it. Owner's call, 2026-11-27: drop it. Fixed: the code, its tests, its design and review are
   removed; `scripts/eval_judge.py`, `scripts/cost_router.py`, `scripts/calibrate_judge.py` and
   `agentsmith/provider_dispatch.py` are as on `main`; the manual, CHANGELOG and backlog (S2-17 removed; S2-15 keeps
   the 0.2 trial as evidence, marked not kept) say nothing of it. This design's scope widens to
   `scripts/test/test_documented_env_vars_exist.py`, whose `OLLAMA_NO_CLOUD` allowlist entry exists for the
   Stage 2 step this design rewrote (also reviewed in `.agent-rfc/reviews/sovereign-build-side.md`, which owns the
   test).

## Pass 10 — findings: 0

Grepped the tree for `judge_sampling`, `seeded-judge`, `S2-17` and `seed: 42`: none. Re-read the manual's
calibration guide and Stage 2 step 1 in order, the example's `models.yaml` and the CHANGELOG entry against them.
`ruff check .` clean; the targeted suites below pass. Nothing new.

## Pass 11 — findings: 0

Re-read this design's files that `.agent-rfc/designs/shadow-evals-on-a-staging-run.md` changes: `examples/oil-price-agent/workflows/activities.py` (the prediction step now runs inside an `agent.prediction` span, with opt-in payloads outside production) and `agentsmith/test/test_reference_example.py` (+3 tests). Reviewed in full in `.agent-rfc/reviews/shadow-evals-on-a-staging-run.md`. The gateway call, its arguments, `parse_prediction` and the HITL decision are unchanged; this file's 19 earlier tests pass.

## Sign-off

Group 1 · DRY & shared code — [x] checked — the profile path is the framework's `run_with_hitl_gate`; no gate logic copied into the example.
Group 2 · Quality / safety — [x] checked — the anomaly guard can now fire; an unreadable answer still asks a human; the profile gate accepts only a named reviewer.
Group 3 · Architecture / hygiene — [x] checked — the walkthrough copies the example's own local `models.yaml`; CHANGELOG updated.
Group 4 · Process — [x] checked — design first; the S2-5 defect reproduced live before the fix (run `stage2-run-1948` completed with no gate on the default series once the JSON parsed).
Group 5 · Intuitive UI — [x] n/a — no screen; the scripts' messages say where a decision is made.
Group 6 · Signal integrity — [x] checked — tests show the gate fire and not fire; the profile and signal paths are each tested against the other being used.
Group 7 · Auth & session integrity — [x] checked — `requested_by` is carried to the portal so a person cannot decide their own request.
Group 8 · Security engineering — [x] checked — the model's answer is parsed as data; the moderator refuses links, addresses and credential-shaped strings; no secret in any file.
Group 9 · Regulation & compliance — [x] checked — `data_class` is passed on every call, as the profile requires; a classified value records each call with its host.
Group 10 · Code optimisation — [x] n/a — no hot path.

Tests added: `agentsmith/test/test_reference_example.py` (19 cases).
Mutation-checked: no — the anomaly and parse tests pin exact outcomes on both sides of each guard; a mutation run is left for the next pass. This change adds no guard.
Fixtures re-pinned: n/a.
Gates run: `ruff check .` clean; `pytest agentsmith/test/test_reference_example.py agentsmith/test/test_hitl_gate.py agentsmith/test/test_telemetry_wiring.py agentsmith/test/test_framework_version.py agentsmith/test/test_dead_letter.py agentsmith/test/test_moderation_declared.py` pass; a live run on the local stack. This change (2026-11-27): `pytest agentsmith/test/test_reference_example.py scripts/test/test_judge_routing.py scripts/test/test_calibrate_judge.py scripts/test/test_shadow_eval.py scripts/test/test_cost_router.py scripts/test/test_documented_env_vars_exist.py scripts/test/test_design_tree_drift.py scripts/test/test_design_and_validation_docs.py` — 118 passed. The full suite ran on 2026-11-27 with the seeded code still in: 2982 passed, 18 skipped, 2 failed (`test_design_tree_drift`, `test_documented_env_vars_exist` — the DESIGN.md tree and the env-var allowlist, both fixed here and passing); not re-run after the seeded code was removed, which returned four files to `main`. Judge calibration of `gemma3:4b` run twice live on the Stage 2 Mac, identical.

Levers reviewed: `implemented-not-invoked`, `guards-must-be-able-to-fail`, `outage-is-not-a-finding`, `docs-match-behaviour`, `fix-the-class-not-the-case`, `screens-tell-the-truth`.

KG query: kg:7d426a8f5d1e
