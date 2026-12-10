# Review: agentic-tags-reach-every-report

Backlog `AGENTIC-1` and `AGENTIC-2` (filed in #141), found re-running the demo script's Ch 6 against 4.1.0 on
2026-12-10. The owner asked for both to be fixed before the demo is recorded.

## Pass 1 — findings: 3

Against `docs/review-levers.md`, on `main` at `a374fad` before the fix.

1. `test-the-contract` (high) — **The security port answered no agentic tags.** `scripts/security_port.py`'s `_row`
   built `frameworks` without `owasp_agentic`, so every row of `agentsmith security check` carried `[]`;
   `SEC-PROMPT-001`, tagged `ASI01` in the registry, reported none. Fixed: `_row` passes the tag.
2. `grep-for-siblings` (high) — **Two more copies dropped it.** A tenant's own controls were copied without the tag,
   and the port's own `evidence_pack` built its controls without it, so a tenant's agentic page said no control
   covered any of the ten entries. Fixed in both.
3. `aggregates-name-their-scope`, `failure-is-not-a-result` (medium) — **A smoke pack called entries uncovered when it
   had not run their controls.** The agentic page was built from the controls the run examined; smoke examines three,
   so nine entries read "not covered by any control" where the registry leaves four untagged. Fixed:
   `write_evidence_pack` takes the whole registry (`registry=`), the agentic page is built from it with its mode
   stated, a skipped control reads "not run", and `run-security-checks.py` and the port both pass the registry.

## Pass 2 — findings: 1

On the fix, against the levers again.

1. `test-that-cannot-fail` (medium) — **One fix had no test that could fail.** With the whole registry feeding the
   agentic page, removing the tag from the port pack's own controls changed nothing the tests read, and that hand
   mutant survived. The tag still reaches `security_report.json`'s `registry` list. Fixed: the port-pack test asserts
   `SEC-PROMPT-001`'s tag there; the mutant now fails.

## Pass 3 — findings: 0

Checked and held:

- Six hand mutants, one per change, each fail a named test: `_row` without the tag, the tenant copy without it, the
  port pack's controls without it, the port pack without the registry, the agentic page built from the run's
  controls, and the harness not passing the registry.
- In the demo tenant, `agentsmith security check` from this tree answers 15 controls with agentic tags
  (`SEC-PROMPT-001` → `ASI01`); the verdict and counts are unchanged (fail, 7 pass, 2 fail, 18 not applicable).
- A full pack (`test_the_agentic_page_lists_all_ten_and_says_which_no_control_covers`) still names ASI03, ASI04,
  ASI05 and ASI07 as uncovered; a smoke pack now names the same four, and lists `SEC-PROMPT-001` under ASI01 as
  "not run".
- The LLM, NIST, ATLAS and ISO pages list the controls that ran and make no coverage claim; `security_report.md`
  already states a smoke run's scope. Left as they are.
- `gate_models.ControlFrameworks` and `contract/security/v1/result.schema.json` already carry `owasp_agentic`; no
  schema or contract change. No verdict, threshold or exit changes.
- `scripts/mutation_check.py --changed-since origin/main` selects `security_contract`: 16 curated mutations, all caught.

## Sign-off

Group 1 · DRY & shared code — [x] checked — one registry loader (`registry(root)`) feeds both the check and its pack; `_status_for`'s "not run" is reused rather than a new word.
Group 2 · Quality / safety — [x] checked — the port reports more, never less; an unreadable registry falls back to the examined controls, as before.
Group 3 · Architecture / hygiene — [x] checked — no new dependency; `write_evidence_pack` gains one keyword with a default, so existing callers are unchanged.
Group 4 · Process — [x] checked — design before the edit; filed in the backlog first (#141); CHANGELOG under Unreleased.
Group 5 · Intuitive UI — [x] n/a — no screen changes; the evidence pack is Markdown.
Group 6 · Signal integrity — [x] checked — "not run" is told from "not covered by any control", and the agentic page states its mode.
Group 7 · Auth & session integrity — [x] n/a — no auth or session code.
Group 8 · Security engineering — [x] checked — no control's verdict, runner or threshold changes; a tenant's registry is still validated and still only adds.
Group 9 · Regulation & compliance — [x] checked — the OWASP Agentic evidence now reaches tenants as `docs/security-framework-map.md` describes it.
Group 10 · Code optimisation — [x] n/a — the port reads the registry once more for its pack; negligible.

Tests added: `scripts/test/test_security_port_agentic.py` (three); two in `scripts/test/test_security_evidence_pack.py` (a smoke pack, and the harness's own smoke run).
Mutation-checked: yes, by hand — six mutants, all killed (one survived Pass 1's tests and was killed in Pass 2); the curated `security_contract` suite, 16 of 16 caught.
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json` (the new test and these records); `.agent-rfc/fixtures/trace_graph.json`.
Gates run: the security, delivery-model, telemetry-contract, workflow-wiring, design-tree and version tests (176 passed); `ruff check .`; `scripts/trace_graph.py --check`; `agentsmith gate kg check`; the process gate on the commit.

Levers reviewed: `test-the-contract`, `grep-for-siblings`, `aggregates-name-their-scope`, `failure-is-not-a-result`, `test-that-cannot-fail`, `prove-it-fails-first`.

KG query: kg:eea5b5a0ef34
