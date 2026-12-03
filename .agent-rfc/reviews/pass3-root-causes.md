# Review: pass3-root-causes

Each blocker was the third appearance of one defect, so each fix replaces the mechanism, not the spelling reported, and
each is tested through the entry point that failed: P3-R1 by evaluating `if:` conditions
(`scripts/test/test_gha_expression.py`, the parametrized bypass and keep-out lists in
`scripts/test/test_agent_workflow_injection.py`, three contract cases); P3-R3 through `process_gate.py ci` on a
`--no-verify` commit in both artifacts modes (`scripts/test/test_declaration_ratchet.py`); P3-R6 through real
`Authorization` headers in both account modes (`portal/test/signInPolicy.test.ts`); P3-R17 by the committed graph's
importer counts and a re-parse on a parser-version change (`scripts/test/test_knowledge_graph.py`).

## Pass 1 — findings: 4

Against `docs/review-levers.md`, by hand mutants (sixteen) and a read of the diff against GitHub's expression rules.

1. **Unknown under `!` and `&&` was untested.** Two mutants survived: `unknown && x` read as `x`, and `!unknown` read
   as false. Either turns `!(github.event.issue.pull_request && true)` into a guard that keeps outsiders out. Fixed:
   tests that unknown survives every operator under a negation, and resolves only when the other side decides.
2. **The proxy's sign-in wiring was untested.** `proxy.ts` imports Next, so no test loads it; a mutant counting every
   name survived. Fixed at the cause: the whole HTTP Basic decision moved to `basicSignIn()` in
   `portal/lib/signInPolicy.ts`, which the proxy only answers from; tests drive it with real headers.
3. **String coercion and hex literals were not GitHub's.** `str()` gave `'None'`, `'True'` and `'1.0'` where GitHub
   gives `''`, `'true'` and `'1'`, and `0x1F` never matched as hex. Neither made the guard check unsafe (the hex case
   was unparsed, so "may be true"). Fixed, with tests.
4. **The new `isBasicAccount` test did not run.** It was appended after the file's `process.exit`. Moved; every other
   portal test file was checked for tests after its exit: none.

## Pass 2 — findings: 0

- The mutants again, aimed where the logic now lives: unknown under `&&`, `||` and `!`; multi-user and single-user
  counting every name; single-user ignoring the password; a locked account granted. All killed. With pass 1's sixteen,
  twenty-three mutants, every one killed: the evaluator (eight), the untrusted roles, CI's route without the parent, the
  parser version ignored, the lockout counting unknown names, a locked account let in, the lock never reported,
  `isBasicAccount` true for any name.
- Siblings: no other portal code decodes Basic credentials or keeps state per caller-chosen name (the other maps are
  local to one call); only the runner reads `author_association`.
- `scripts/test` and `agentsmith/test`: 3,075 passed, 10 skipped; the eleven `test_compliance_runtime.py` cases that found the throwaway Postgres stopped were run again with it up: 86 passed. Portal `npm test`: exit 0. `tsc`: clean. ruff: clean. mypy
  (CI's scope): clean.

## Pass 3 — findings: 0

Rebuilt on `main` `cdf04e1` (2026-11-23; PR #117 rebuilt on `main` with the owner's approval). The commit's files are unchanged; the knowledge graph was rebuilt on the new tree, so the scope moved from `kg:61ba21945dd0` to `kg:cc56d0c508e2`. Gained: `scripts/test/test_agent_tokens.py`. Lost: none. The gained file was run on this tree: `python3 -m pytest -q scripts/test/test_agent_tokens.py`, 81 passed. Second rebuild (2026-11-26, after #117's independent review, 117-R5): the trace fixture's commit nodes lose their `subject` field in this commit, as the next commit's fix makes them do; one copied subject named a private tenant, and the rebuild could drop it before it reached `main`.

## Pass 4 — findings: 4

From CI on 4120dee, the pre-rebuild sha of the third-pass commit (the Postgres-backed job, which runs `scripts/test`) and the fourth review (P4-R10, P4-R11). The local
run had passed because it ran before the new files were tracked, and these checks read `git ls-files`.

1. **The trace graph copied git history into the tracked tree.** Commit subjects in
   `.agent-rfc/fixtures/trace_graph.json` named a private tenant (`test_private_names.py`) and an env var that the
   orphan check then read as used (`test_documented_env_vars_exist.py`).
2. **The builder failed on a checkout without the release tag** (P4-R10): `git rev-list v4.0.1..HEAD` exits 128 on
   the CI clone.
3. **The committed fixture was stale by construction and grew with history** (P4-R11): built at the parent, so it
   never held its own commit; nothing checked it or rebuilt it.
4. **`docs/DESIGN.md` did not list `scripts/trace_graph.py` or its fixture.**

1 and 3 have one cause: history is not the tree, and the fixture held history. The owner kept the fixture committed
(2026-11-14), so it became a function of the tree alone: `test_the_committed_graph_is_what_the_tree_builds` rebuilds
and compares, `test_the_committed_graph_holds_no_git_history` holds it to that, and `agentsmith gate kg build` rebuilds
it with the knowledge graph. Commits, trailers, design-to-file links and hot spots come from `--history`, which cannot
write or check the fixture (tested), and whose commit nodes hold identifiers only (tested). 449 KB, from 1.6 MB, and it
no longer grows with each commit. Reading design scopes as "built" was tried and dropped: every file then had a design,
so "no design" could not be reported; the tree-only summaries that need history are `null`. 2: a range the checkout
cannot resolve is recorded (`since: null`), with a test. 4: added.

The subject pushed in 4120dee stays only in that pre-rebuild history; when #117 was rebuilt on `main` the
fixture's subjects were dropped from the rebuilt commit too (117-R5), and this commit removes them from the tree.

## Pass 5 — findings: 0

- `scripts/test` and `agentsmith/test`, run on the staged tree, against Postgres: 3,095 passed, 10 skipped.
- Mutants in a throwaway worktree: commit nodes carrying `subject` again; range resolution skipped. Both killed.
- `trace_graph.py --check` passes on the committed file; ruff and mypy (CI's scope) clean.
- Siblings: the only other tracked fixture is the knowledge graph, built from the tree. Its stored file times and its
  stale edges are the fourth review's P4-R8 and P4-R11, not fixed here.

## Pass 6 — findings: 1

From CI on ec0ddb1, the pre-rebuild sha of the previous commit. 1. **The history tests read this repository's history**, which depends on how it was cloned: CI
checks out the pull request's merge commit at depth 1, so there was one commit, a merge with no trailer, and no
`implements` link. The missing tag (P4-R10) was the same cause. Fixed: the history tests build a repository of their
own (a tag, a commit with a `Design:` trailer, a fix after the tag) and assert the observed, derived and hot-spot
links on it; only the tree tests read this repository.

## Pass 7 — findings: 0

- `scripts/test/test_trace_graph.py` in a `--depth 1 --no-tags` clone of the commit: 8 passed. In this checkout:
  8 passed. The freshness test caught the stale fixture after the test file changed, before the rebuild.

## Pass 8 — findings: 0

Re-read `agentsmith/cli.py` after `.agent-rfc/designs/pr123-review-fixes.md` (PR #123 review fixes, reviewed in `.agent-rfc/reviews/pr123-review-fixes.md`): one optional flag on `agentsmith promote`, nothing in the graph or gate commands. Both committed graphs were rebuilt from the tree (`agentsmith gate kg check` and `scripts/trace_graph.py --check` clean). Nothing new.

## Sign-off

Group 1 · DRY & shared code — [x] checked — imports resolved once, in the knowledge graph, and read by the trace graph; one HTTP Basic decision, in `basicSignIn()`.
Group 2 · Quality / safety — [x] checked — unknown is a third value, never read as true or false; an unparsed condition may be true.
Group 3 · Architecture / hygiene — [x] checked — the proxy answers; the library decides; `MAX_TRACKED`, the pruner and the spelling lists are gone.
Group 4 · Process — [x] checked — design first; CHANGELOG, manual and backlog updated; the profile labelled a preview with its known limits.
Group 5 · Intuitive UI — [x] checked — n/a beyond the sign-in answer, which is the same 401 for a locked account and a wrong password.
Group 6 · Signal integrity — [x] checked — `kg impact` names Python dependents; a guard counts only when it is false for every outsider.
Group 7 · Auth & session integrity — [x] checked — invented names are never counted; a locked account is refused, its lock audited once, and not revealed.

Tests added: `scripts/test/test_gha_expression.py` (new), `scripts/test/test_trace_graph.py` (new), bypass and keep-out lists in `scripts/test/test_agent_workflow_injection.py`, three contract cases, the CI-route test, knowledge-graph tests, header-level sign-in tests, an `isBasicAccount` test.
Mutation-checked: yes, by hand; twenty-three mutants, all killed (three after pass 1's fixes).
Fixtures re-pinned (pass 4: the trace graph without subjects): `.agent-rfc/fixtures/knowledge_graph.json` (every `KG query:` hash changes once); `.agent-rfc/fixtures/trace_graph.json` (new); `contract/security/v1/cases.json`.
Gates run: the suites above; `npm test`; `tsc`; ruff; mypy; `scripts/verify_system.py --check-kg`; the process gate against the commit.

Levers reviewed: `guards-must-be-able-to-fail`, `consistent-auth-gates`, `retry-bounds`, `implemented-not-invoked`, `single-source-of-truth`, `test-that-cannot-fail`, `grep-for-siblings`

KG query: kg:311097f7d55d

## Pass 9 — findings: 0

*Renumbered on 2026-12-03 from Pass 8: PR #123's pass reached `main` first with the same number, and git merged both without a conflict. The gate reads passes as 1..N in order.*

A review by the author of the ruff-s-rules change (PR #120, branch `feat/ruff-s-rules`, rebuilt on #117's head `c2583ff`), not an independent pass. The independent review of that rebuild (finding 3) noted that it changes code this design owns and that this record did not say so. It covers only that branch's edits to files in this design's scope, against `docs/review-levers.md`.

- `scripts/trace_graph.py` `Builder.edge()`: `assert how in KINDS` is now `raise ValueError`, because `python -O` strips asserts (Ruff S101). Every caller passes a literal kind from `KINDS`, so no graph changes.
- Its git calls gain `# noqa: S603, S607` reasons. The `--since` probe was checked by the reviewer: `rev-parse --verify -q '<dash-led>^{commit}'` fails for every option-shaped value it tried, so a range is used only once it resolved as a commit.
- `scripts/process_gate.py` `_range_starts` gains `--end-of-options` (recorded in `pass4-majors.md` Pass 7); `cli._gate_kg` keeps this design's whole rebuild with the trace graph, with reasons on its calls.
- `scripts/test/test_trace_graph.py` and `scripts/test/test_process_gate.py` passed on the branch's head after the fixtures were rebuilt.
