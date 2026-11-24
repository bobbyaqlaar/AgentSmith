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
Mutation-checked: no — the anomaly and parse tests pin exact outcomes on both sides of each guard; a mutation run is left for the next pass.
Fixtures re-pinned: n/a.
Gates run: `ruff check .` clean; `pytest agentsmith/test/test_reference_example.py agentsmith/test/test_hitl_gate.py agentsmith/test/test_telemetry_wiring.py agentsmith/test/test_framework_version.py agentsmith/test/test_dead_letter.py agentsmith/test/test_moderation_declared.py` pass; a live run on the local stack.

Levers reviewed: `implemented-not-invoked`, `guards-must-be-able-to-fail`, `outage-is-not-a-finding`, `docs-match-behaviour`, `fix-the-class-not-the-case`, `screens-tell-the-truth`.

KG query: kg:cf2d560f9e83
