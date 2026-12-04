---
status: active
scope:
  - .github/workflows/self-test.yml
  - scripts/test/test_mutation_check_scope.py
  - scripts/test/test_required_check_name.py
  - docs/process-gates.md
  - docs/validation-checklist.md
  - docs/PRODUCT_BACKLOG.md
  - CHANGELOG.md
  - .agent-rfc/fixtures/knowledge_graph.json
  - .agent-rfc/fixtures/trace_graph.json
---
# Mutation shards required

## Problem

Self-Test's "Python scripts/runtime/examples" job `needs: mutations`. It waits for all four
curated-mutation shards, then runs its own steps, and its last step fails unless every shard
succeeded (`.agent-rfc/designs/mutation-ci-fast.md`, owner 2026-10-14). That kept `main`'s required
checks unchanged when the shards were split out. The cost is that the job's own gates (ruff, mypy,
the release install, the tenant upgrade, `--check-kg`) cannot start until the slowest shard ends.

Measured on 2026-11-24, the critical path of a
pull request's CI is the shards, with shard 3 at 32 minutes. Pytest takes 6.1 minutes. A broken
`ruff` or `--check-kg` is reported half an hour late, after a shard that has nothing to do with it.

The owner decided on 2026-11-27 that the Python job may stop waiting for the
mutation shards, and that the owner would update branch protection's required checks. The owner
added the four shard checks on 2026-12-03, before this change was committed. The protection API,
read back that day, lists eleven required checks on `main`: the seven before and the four shards.

## Approach

- **The Python job no longer needs the shards.** `.github/workflows/self-test.yml` drops `needs:
  mutations`, the job's `if: ${{ !cancelled() }}` (it existed only so the job would run after a
  failed shard), and the step "Every curated-mutation shard passed". Its gates start at once, so
  the pull request's wall time is the slower of the job and the slowest shard, not their sum.
- **Each shard becomes a required check, by name.** The four checks are `Curated mutations (shard
  1/4)`, `Curated mutations (shard 2/4)`, `Curated mutations (shard 3/4)` and `Curated mutations
  (shard 4/4)`. The owner added them to `main`'s protection beside the seven already required, on
  2026-12-03. They already reported under those names on every pull request and push, so adding them
  **before** this merges blocks nothing new and leaves no window in which a pull request could merge
  without its shards.
- **The names are pinned by a test, as `Process gates (design + review)` is.**
  `scripts/test/test_required_check_name.py` gains the four strings. It renders the shard job's
  templated `name:` over its `matrix.shard` list and asserts the result equals them, in order. It
  also asserts that `docs/process-gates.md` names each one exactly. The `/4` and the matrix are
  already tied to the `--shard` argument, and `fail-fast: false` held, by the unchanged
  `test_the_shards_ci_runs_are_the_ones_the_runner_deals`. A fifth shard, or a renamed job, then fails a test, rather
  than leaving a required check that never arrives.
- **A skipped shard must not read as a pass.** GitHub counts a skipped job as a passing required
  check. The old verdict step closed that ("a failed, cancelled or skipped shard fails it"). With
  the verdict gone, the shard job itself must never be skipped. The test that replaces
  `test_the_required_check_fails_unless_every_shard_passed` asserts that the `mutations` job has no
  `if:`, `needs:` or `continue-on-error`, that its `mutation_check.py` step has no `if:` or
  `continue-on-error`, and that the Python job no longer waits for it.
  A cancelled or failed shard reports as such, and a required check in either state blocks.
- **Docs follow.**
  - `docs/process-gates.md` › Limits, stated: "all seven checks" becomes eleven, with the four shard
    names and the date of the owner's update and of the API read-back.
  - `self-test.yml`'s header comment changes the same way.
  - `docs/PRODUCT_BACKLOG.md`'s current state said the owner had yet to add the checks. It says they did.
  - The gates table in `docs/validation-checklist.md` is regenerated
    (`scripts/generate-ide-config.py --gates`) and loses the verdict row.
  - CHANGELOG gets an Unreleased line.
  - `mutation-ci-fast.md` stays `done` as the record of the 2026-10-14 decision. This design
    supersedes its "required check keeps its meaning" bullet, and says so here.
- **Not changed:** the shards' selection (`--changed-since` on a pull request, everything on
  `main`, weekly and manual), the shard plan, and the Python job's name. Nothing in
  `agentsmith/llm_gateway.py` or `scripts/shadow-eval.py` changes; other work is under way there.

## Pillars

- P1 applies — the owner decided on 2026-11-27 that the Python job stops waiting for the shards, and the shards become required checks the owner configures; `docs/process-gates.md` › Limits names them. Recorded here before any edit.
- P2 applies — this is three deletions in one job plus test and doc edits. What exists: the shard job, `test_required_check_name.py`'s pinning pattern, and the generated gates table. Nothing new is written beside them. No dependency is added.
- P3 n/a — CI wiring only; no service path, command or LLM call.
- P4 applies — tests first. `test_required_check_name.py` gains the shard names and fails until `docs/process-gates.md` lists them. The replacement wiring test in `test_mutation_check_scope.py` fails on the current workflow (which still has `needs: mutations`) and passes after the edit. No blocking path in `scripts/` changes, so no curated mutation is added. The new assertions are mutation-checked by hand: put `needs: mutations` back, add `if:` to the shard job, rename a shard, or drop a name from the doc, and each must fail a test.
- P7 n/a — no application code.
- P8 n/a — no telemetry.
- P9 n/a — no orchestration.
- P10 n/a — no model call.
- P11 n/a — the workflow's inputs are unchanged (commit SHAs, the matrix index).
- P12 n/a — no secret is added or read. The Process gates job's existing secret is untouched.
- P13 applies — a required gate moves out of the file. Until now "every shard passed" was enforced by a step inside a required job. After this, it is enforced by branch protection naming the four shard checks. That setting lives on GitHub, and no test can read it with the workflow's token. **Proven half:** the names the workflow reports are pinned to the strings the docs give (`test_required_check_name.py`). The shard job cannot be skipped or forgiven (no `if:`, `needs:` or `continue-on-error` on the job, none on its `mutation_check.py` step), and `fail-fast: false` keeps one failure from cancelling the others. **Declared gap:** that `main` actually requires the four names. This is the same status as the seven checks already required, which `docs/process-gates.md` › Limits records as "the setting as the protection API reported it, all eleven names included, when read back on 2026-12-03". The owner made the update that day. A person reads the setting; nothing re-reads it later. Backlog `BP-1` (`docs/PRODUCT_BACKLOG.md` › Later) holds the re-read. Weakening risk while it was unset: none, because the checks were required before this merges.
- P14 applies — `.agent-rfc/fixtures/knowledge_graph.json` and `.agent-rfc/fixtures/trace_graph.json` are rebuilt for the new design and review (the trace graph in a clean clone, since ignored files in a working tree skew its counts). `docs/validation-checklist.md`'s generated table is regenerated; `test_gate_steps.py` holds it to the tags.
- P15 applies — a shard that did not run is a missing required check, which blocks the merge; it does not read as a pass. A skipped shard would read as a pass, which is why the test forbids an `if:` on that job. The Python job no longer prints a verdict about the shards, so its green says only that its own gates passed. The changelog line and the doc say this, so nobody reads its green as "the mutations passed".
- P16 applies — a failed or cancelled shard (the `mutations` job of `.github/workflows/self-test.yml`) is re-run alone from the Actions page. Before, re-running a shard also re-ran the Python job that waited on it; now it does not. If a shard's name is ever dropped from branch protection, the shards still run and report, and a red shard is visible on the pull request. The recovery is the owner adding the name back; nothing in the repository needs to change for it.

## Deviations

none

## Dependencies

none

## Levers

- `gate-integrity` — the gate is not weakened in what it requires (every shard must pass). Its enforcer moves from a step to branch protection, and the move leaves no window: the owner added the checks first.
- `declared-vs-enforced` — the four names are declared in three places (the workflow, the doc, GitHub's protection). The first two are pinned to each other by a test that parses the workflow. The third is read by hand, last on 2026-12-03, as for the other seven.
- `pin-unremovable-duplicates` — the required-check strings cannot live in one place, since GitHub holds its own copy. The test renders the workflow's template rather than repeating it.
- `ambiguous-signals` — a skipped job counts as a passed required check on GitHub, so the shard job may carry no condition. The Python job's green no longer implies anything about the mutations.
- `docs-match-behaviour` — the Limits section, the workflow header and the generated gates table change in the same commit.
- `test-the-contract` — the wiring is read from the file CI runs, not restated.
