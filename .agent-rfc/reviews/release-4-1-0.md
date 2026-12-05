# Review — release 4.1.0

Design: `.agent-rfc/designs/release-4-1-0.md`. Owner request, 2026-12-05: the release PR (burn-down step 23, row s22) from
`claude/backlog-after-127` (17be918), on `main` 3875798.

## Pass 1 — findings: 1

1. `docs-match-behaviour` — **The 4.1.x row says "None" in its breaking-changes column,** while on the `dubai-gov` preview
   `HumanDecision` now requires `request_record_id` (no default), and a decision that names no request is ignored. A
   caller of that field breaks. **Fix:** the row (CHANGELOG and its mirror in `docs/DESIGN.md`) names the one break as
   preview-only and says a repository without the profile sees no change.

Checked and held: the version strings in `pyproject.toml`, `install-ai-stack.sh`, `docs/DESIGN.md` and the README's
pinned setup step (4.1.0); `scripts/test/test_version_consistency.py` and `test_release_install.py` pass; the manual's
lockout paragraph matches `portal/lib/signInPolicy.ts` (`MAX_FAILURES` 5, `LOCKOUT_SECONDS` 900, a fixed window from
the first failure, one `session_denied` per lockout) and `portal/proxy.ts`; the README's `SEC-CIAGENT-001` and
`SEC-HITL-002` match the CHANGELOG; `release.yml` names no version, so it is unchanged.

## Pass 2 — findings: 0

- The row now matches the Unreleased list: Node 20.9, Next.js 16 and React 19, the CSP, LangGraph and LangChain moved to
  `requirements-pipeline.lock`, `HumanDecision.request_record_id`, the sign-in lockout counting only real accounts,
  `process-gate compliance`, `app_commit`, and the additive `gen_ai.*` names.
- The fixtures move by what the release changes only: `.agent-rfc/fixtures/knowledge_graph.json` gains the design's
  node and keeps every other node's `last_modified` and `created_at` from `main`; `.agent-rfc/fixtures/trace_graph.json`
  gains the same node, its REQ-B6 evidence count, and its summary counts. `agentsmith gate kg check` and
  `scripts/trace_graph.py --check` pass on the staged tree.
- The README's pinned setup step names `v4.1.0`, a tag that does not exist until the release is merged and tagged. It
  is the same arrangement 4.0.1 used. Until the tag is pushed, a copy of the README's setup step fails. Recorded here, not
  fixed: the tag follows the merge, on the owner's go-ahead.

## Pass 3 — findings: 7

An independent read-only review (fresh session, against the design, the levers and the code), on `e1cb957`. Each finding
and its disposition:

1. `docs-match-behaviour` — **The 4.1.x row called the `HumanDecision.request_record_id` requirement a MINOR break.**
   Withdrawn. The `dubai-gov` profile and `HumanDecision` first ship in 4.1.0; `agentsmith/compliance.py` is absent at
   `v4.0.1`, and the field was added in `6c8e578`, after that tag. The rule is now the profile contract for every 4.1.x
   release (UserManual "Contract for every 4.1.x release"; the 4.1.x row), so a later 4.1.x change is a MAJOR.
2. `docs-match-behaviour` — **The row said "Node 20.9 or later".** Fixed: Node 22.6 or later, the shipped image is
   `node:22` (`portal/Dockerfile`), and Node 20 breaks the migration and test scripts.
3. `process` — **The Sign-off covered Groups 1–8 only**, and lacked the required lines. Fixed: Groups 9 and 10, and the
   missing lines.
4. `docs-match-behaviour` — **The manual said only `OPS_PORTAL_USERS` is counted.** Fixed: the single `OPS_PORTAL_USER`
   is counted too.
5. `process` — **The design's scope and P14 did not name `trace_graph.json`.** Fixed: scope and P14 name it, and the
   fixture's design node carries the same scope.
6. `two-owners-two-cadences` — **The README pins `@v4.1.0` before the tag exists.** Already recorded above; the tag
   follows the merge.
7. `docs-match-behaviour` (nit) — **The CHANGELOG date `2026-12-05` is hard-coded.** Open: correct if the merge is that
   day; update the heading if it is not.

Not yet done: a clean Pass 4 by a fresh reviewer (findings: 0) is required before a complete sign-off. Finding 7 is the
only open item. Gates in this pass: `scripts/trace_graph.py --check` passes. `scripts/verify_system.py --check-kg`
rewrote the `last_modified` of 485 nodes from this checkout's file times, so it is not reproducible in this worktree;
the rewrite was reverted, and the committed fixture is unchanged.

## Sign-off

Group 1 · DRY & shared code — [x] n/a — version strings and records; no code duplicated.
Group 2 · Quality / safety — [x] checked — `scripts/test/test_version_consistency.py` and `test_release_install.py` hold the versions and the install path; the full suite run on the staged tree is in the Gates line below.
Group 3 · Architecture / hygiene — [x] n/a — no dependency, lock or structural change.
Group 4 · Process — [x] checked — design before the bump; CHANGELOG section and matrix row; the manual's paragraph; the design and review records in this commit; fixtures rebuilt for this design only.
Group 5 · Intuitive UI — [x] n/a — the manual and README wording only; no screen or control changed.
Group 6 · Signal integrity — [x] checked — the README's dated map states 4.0.1 as the latest release and 4.1.0 as in its release PR, not cut; the matrix row says no released version changes and names the profile contract.
Group 7 · Auth & session integrity — [x] checked — the manual's lockout paragraph states the limit the code has, and says SSO is the answer on the internet.
Group 8 · Security engineering — [x] n/a — no code path changes; the lockout wording is the documented limit, not a change to it.
Group 9 · Regulation & compliance — [x] checked — independent review item 1 (a MINOR that breaks `HumanDecision.request_record_id`) is withdrawn: the profile and the field first ship in 4.1.0, and no 4.0.x release had them. The rule is the profile's contract for every 4.1.x release (UserManual "Contract for every 4.1.x release"; CHANGELOG 4.1.x row).
Group 10 · Code optimisation — [x] n/a — no code changed.

Tests added: none — the existing version and release tests cover this change.
Mutation-checked: n/a — no code changes.
Defect kind and siblings checked: n/a — no defect fixed in this PR.
Reproduced before fixing: n/a.
Performance measured: n/a — no code path changed.
Security gates: n/a — no code changed; the Group 8 wording is the only security-adjacent text.
Compliance evidence: the profile contract is stated in the manual and the 4.1.x row (Group 9); no released version changes.
Manual-only levers: `docs-match-behaviour` and `two-owners-two-cadences` checked by reading the code against the manual, the matrix row and `release.yml`.
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json` (one node), `.agent-rfc/fixtures/trace_graph.json` (one node and its counts).

Gates run on the staged tree: `scripts/test/test_version_consistency.py`, `scripts/test/test_release_install.py`,
`test_design_tree_drift.py`, `test_private_names.py`, `test_agpl_compliance.py`, `test_framework_sync.py` (71 passed);
the full suite (`python3 -m pytest`, serial): 3553 passed, 22 skipped, 1 failed — `test_trace_graph.py::test_the_committed_graph_is_what_the_tree_builds`, because the committed trace graph lacked this review's node. Fixed by rebuilding `.agent-rfc/fixtures/trace_graph.json`; that test and `scripts/trace_graph.py --check` pass after it. `agentsmith gate kg check`; `scripts/trace_graph.py --check`.
Not run here: the release install from built assets (`scripts/check_release_install.sh` runs in CI after the tag),
the Postgres-backed compliance tests, and the portal's `npm test` (the portal is unchanged).

Levers reviewed: `docs-match-behaviour`, `two-owners-two-cadences`.

KG query: kg:8f184f736df4
