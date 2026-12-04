# Review — mutation-shards-required

Design: `.agent-rfc/designs/mutation-shards-required.md`. Reviewed against `docs/review-levers.md`.

## Pass 1 — findings: 3

Author pass over the diff (workflow, two tests, `docs/process-gates.md`, the regenerated gates
table, CHANGELOG, graphs).

1. **The design's scope did not list `.agent-rfc/fixtures/trace_graph.json`** (`declared-vs-enforced`).
   `agentsmith gate kg build` rewrites it as well as the knowledge graph. Fixed: scope and P14 name it,
   and P14 says it is built in a clean clone.
2. **The CHANGELOG said the Python job's gates "report in minutes"** (`docs-match-behaviour`). The job
   still runs the advisory `mutmut` step, which can take up to 25 minutes, so its check does not
   finish in minutes. The true claim is that its gates start at once. Fixed.
3. **The design cited notes outside the repository** (`docs-match-behaviour`). A reader of the public
   tree cannot open them. Fixed: it gives the measurement and the owner's date only.

Checked and clean:
- **Siblings** (`grep-for-siblings`). Searched for `needs.mutations`, "shard passed", "waits for
  them", "all seven" and "other six" across the tree. The live statements are the workflow header and
  `docs/process-gates.md` › Limits, both changed. `docs/PRODUCT_ARCHIVE.md:349` and older designs and
  reviews are dated history and stay. No script special-cases the removed step's name
  (`scripts/gate_steps.py` skips steps by the expressions they use, not by name).
- **Tests fail before, pass after.** On the unedited workflow,
  `test_each_shard_is_its_own_required_check_and_cannot_be_skipped` and
  `test_the_docs_name_every_required_shard` failed. After the edit, the changed suites and
  `test_gate_steps.py` pass (72).
- **Mutation-checked by hand: 7 of 7 caught.** Each was applied to the workflow or doc, the two test
  files run, then restored:
  - `needs: mutations` back on the Python job;
  - an `if:` on the shard job;
  - a `needs:` on the shard job;
  - the shard job renamed;
  - a fifth shard;
  - a step reading `needs.mutations.result` back in the Python job;
  - one shard name dropped from the doc.
- **The `/4` in the name and `--shard "$SHARD/4"`** are already tied to the matrix length by
  `test_the_shards_ci_runs_are_the_ones_the_runner_deals`. It is not repeated.
- **Not touched:** `agentsmith/llm_gateway.py` and `scripts/shadow-eval.py`.

## Pass 2 — findings: 5

Independent read-only reviewer (Opus 5.5 subagent). The worktree was untouched, and its mutants ran on a copy.
The branch was then moved from `03175ea` onto `main` at `d2280a9` (#117 merged by rebase; identical tree), so
finding 5's stacking half no longer applies.

1. **major — the docs say the shard checks are required, and they are not yet.** The protection API (read-only
   GET) lists seven contexts and no shard. The workflow header, the Limits bullet's "all eleven" and the CHANGELOG
   state the new requirement as a fact. In either order of merge and protection update, some sentence is false
   for a while. **Waiting on the owner:** if the four checks are added before this merges, the docs can state it
   as a dated fact read back from the API.
2. **minor — the design credited two assertions to tests that do not make them.** It said
   `test_required_check_name.py` ties the `/4` to `--shard`, and that the replacement test holds
   `fail-fast: false`. Both are held by the unchanged `test_the_shards_ci_runs_are_the_ones_the_runner_deals`.
   Fixed in the design.
3. **minor — "cannot be skipped" checked only the job's `if:` and `needs:`.** An `if:` or
   `continue-on-error` on the `mutation_check.py` step, or `continue-on-error` on the job, would still report
   green with every test passing. Fixed: the test asserts all three are absent. Each was applied by hand and
   is caught (3 of 3).
4. **minor — nothing in the repo records the owner's branch-protection update**, the thing that now enforces the
   gate. **Waiting on the owner** together with 1: the update and its API read-back go into the record.
5. **note — "re-run alone … as before" was wrong.** Under `needs:`, re-running a shard also re-ran the Python job.
   Fixed in P16.

The reviewer's clean list:
- GitHub's semantics are as the design assumes: matrix check names, skipped jobs passing, cancelled checks
  blocking, `strict` off, and push and scheduled runs.
- No live text still describes the old wiring.
- The generated table matches the workflow.
- Every cited lever exists.
- Its own mutants broke a test, including `fail-fast: true` and `needs: [shell]`.
- A `paths:` filter survives the tests, but it is safe: a required check that never reports blocks the merge.

## Pass 3 — findings: 4

The author's pass over the change brought onto `main` at `336101e`, with Pass 2's findings 1 and 4 now unblocked.
The diff applied to `336101e` without a conflict: `self-test.yml`, the two docs and the two tests have no other edit
since `d2280a9`, and `CHANGELOG.md`'s entry kept its place.

- **The owner's update, recorded (closes Pass 2's finding 4).** The owner added `Curated mutations (shard 1/4)` to
  `(shard 4/4)` to `main`'s required checks on 2026-12-03 (GST), before this change was committed. The reading, on the
  same day:
  `gh api graphql` (`branchProtectionRules`) and `gh api repos/bobbyaqlaar/AgentSmith/branches/main/protection` both
  list eleven contexts, the seven before and the four shards; `strict` is off, `enforce_admins` is on, force pushes and
  deletions are off; `gh api .../rulesets` is empty. Pass 2 found seven contexts and no shard.
- **The docs state it as a dated fact (closes finding 1).** `docs/process-gates.md` › Limits and the `self-test.yml`
  header give 2026-12-03, and Limits says the API reported all eleven names on that date.

1. **MINOR: `docs/PRODUCT_BACKLOG.md` › Current state said the owner had yet to add the checks and that this change was
   "not yet committed or opened"** (`docs-match-behaviour`, `backlog-discipline`). It is false once the checks are
   required. Fixed: the item says when they were added and names this design. It is in the design's scope.
2. **MINOR: the design still told the update as something to come, in five places** (Problem, Approach, P13, P16,
   Levers), and P13 quoted a sentence of `docs/process-gates.md` that this change rewrites. Fixed.
3. **NIT: Limits said "since the Python job stopped waiting"**, which dates the requirement by this change. Fixed: the
   date is the owner's update, and the reason is the Python job.
4. **MINOR: the commit gate refused the design**: P1 and P16 named nothing that can be looked up
   (`run-the-gates-ci-lists`). Fixed: P1 names `docs/process-gates.md`, P16 the `mutations` job.

## Pass 4 — findings: 0

The author's check of Pass 3's fixes on the staged tree, against the levers the design cites.

- **Siblings.** The searches of Pass 1 (`needs.mutations`, "shard passed", "waits for them", "all seven", "other six")
  were run again over `336101e` plus this change. What is left is dated history (`docs/PRODUCT_ARCHIVE.md`, older
  designs and reviews, released `CHANGELOG.md` sections) or another seven.
- **Mutants, on a scratch copy of this tree: 10 of 10 caught.** Pass 1's seven and Pass 2's three, each applied alone
  and restored.
- **Generated table.** `generate-ide-config.py --gates --check-only` finds it current.
- **Names.** The eight jobs in `self-test.yml` render to the eleven contexts the API lists: the `Security harness` job
  calls a reusable workflow, so GitHub reports it as `Security harness / security`.

- **Other active designs whose scope this change reaches.** `db-tests-in-ci-and-event-objects` (Pass 3), `review-pass2-majors`
  (Pass 5), `invariants-not-instances` (Pass 29), `pass4-majors` (Pass 8) and `ruff-s-rules` (Pass 24) each record a
  re-read, as the stop gate requires. `pass4-majors` had two passes numbered 4 since #120 merged; the later one is now 7.

An independent read-only Opus 5.5 review of the pull request is owed before the owner merges (`expect-re-review`).

## Sign-off

Group 1 · DRY & shared code           [x] checked — the four names are rendered from the workflow's template and matrix, and the doc's copy is pinned by a test that parses the workflow.
Group 2 · Quality / safety            [x] checked — each shard blocks by its own name; the job cannot be skipped or forgiven without a test failing.
Group 3 · Architecture / hygiene      [x] checked — docs, workflow header, backlog, changelog and the generated table change together. That GitHub's setting names the four is read by hand: a declared gap in P13, backlog `BP-1`.
Group 4 · Process                     [x] checked — design first; the gates below run on the staged tree, with mypy and the release install the stated exceptions; the four names were required before this is committed.
Group 5 · Intuitive UI                [x] n/a — no screen.
Group 6 · Signal integrity            [x] checked — a skipped shard would read as a pass, so the test forbids it; the Python job's green no longer speaks for the shards, and the docs say so.
Group 7 · Auth & session integrity    [x] n/a — no auth code.
Group 8 · Security engineering        [x] n/a — no input, secret, program or dependency changes; the workflow's permissions and secrets are untouched.
Group 9 · Regulation & compliance     [x] n/a — no personal data, decision or evidence path.
Group 10 · Code optimisation          [x] n/a — no path that grows with use; the CI wait it removes was measured in the design (2026-11-24).

Defect kind and siblings checked: a required job that waits for another job to speak for it; `self-test.yml` has no other `needs:` (what the fix does NOT cover: nothing re-reads branch protection later, P13).
Tests added/updated:       `test_each_shard_is_its_own_required_check_and_cannot_be_skipped` replaces `test_the_required_check_fails_unless_every_shard_passed`; `test_each_shard_reports_under_a_required_name` and `test_the_docs_name_every_required_shard` are new.
Reproduced before fixing:  yes — the new wiring and doc tests failed on the unedited workflow and doc (Pass 1).
Mutation-checked:          yes — 10 of 10 hand mutants caught on this tree, and `scripts/mutation_check.py` over every suite (a `self-test.yml` edit selects them all): 270 of 270 caught, on a scratch clone of `336101e` with this change applied (2026-12-03). No blocking path in `scripts/` changes, so no curated mutation is added.
Fixtures re-pinned:        `.agent-rfc/fixtures/knowledge_graph.json` via map_codebase.run_map(force=True) with `main`'s timestamps put back on unchanged nodes, and `.agent-rfc/fixtures/trace_graph.json` via scripts/trace_graph.py; no committed tool reproduces the timestamp step.
Performance measured:      n/a
Security gates:            not affected by this change
Compliance evidence:       n/a
Manual-only levers:        the branch-protection reading above
Gates run locally:         `scripts/test` and `agentsmith/test` on Python 3.14: 3551 passed, 22 skipped, 0 failed; ruff 0.15.20; py_compile; the design-tree drift check; redaction; `--check-hooks`; `--check-kg`; `trace_graph.py --check`; the generated gates table (`--gates --check-only`); the evidence pack; the delivery unit tests; `bash -n` and `zsh -n` on the hooks; the curated mutations (270 of 270); the tenant upgrade from v4.0.1 by `init` and by `adopt`; the commit-msg and stop gates. Not run: mypy (its pinned command is not usable in this worktree; no `.py` under its scope changes but the two tests); the release install ran from `336101e`, not this change, which touches no installed file; portal `tsc` and `npm test` (no `portal/**` path is staged).

Levers reviewed: `gate-integrity`, `declared-vs-enforced`, `pin-unremovable-duplicates`, `ambiguous-signals`, `docs-match-behaviour`, `test-the-contract`, `grep-for-siblings`, `run-the-gates-ci-lists`, `test-that-cannot-fail`, `backlog-discipline`

Pass 4 KG query (on `336101e`): kg:a8a4295392ae

## Pass 5 — findings: 0

The author's pass over a rebuild, not a review finding. #126 merged as `bfca71c` and renumbered the same duplicate pass in `pass4-majors` that this change had renumbered, so the branch conflicted with `main` in `pass4-majors.md`, `ruff-s-rules.md` and both graph fixtures. Commit `579a6ba` was cherry-picked onto `bfca71c` (`--no-commit`, then `commit -C`); the old head is kept at `refs/backup/pr125-pre-rebuild`.

- **Records.** `main`'s renumbering wins: `pass4-majors` Pass 7 and `pass3-root-causes` Pass 9, with #126's notes and citations. This change's edits that did the same renumbering are gone (`pass3-root-causes.md` no longer differs from `main`). Its own re-read passes stay (`pass4-majors` Pass 8, `ruff-s-rules` Pass 24); the last sentence of each now says the renumbering is `main`'s. Pass 4 above reads as written before the rebuild. Every `.agent-rfc/reviews/*.md` numbers its passes 1..N in order.
- **Fixtures.** Both were rebuilt on the merged tree, not merged by hand: the knowledge graph by `map_codebase.run_map` with `main`'s timestamps put back on unchanged nodes (its diff against `main` is the reviewed diff, timestamps aside), the trace graph by `scripts/trace_graph.py`. `--check-kg` and `trace_graph.py --check` pass.
- **Everything else.** The patch outside the three records and the two fixtures is byte-for-byte the reviewed one, so Passes 1–4 and the sign-off's evidence still describe it; they were gathered on `336101e`.
- **Run on this tree.** `test_required_check_name.py`, `test_mutation_check_scope.py`, `test_process_gate.py` and `test_trace_graph.py` pass on Python 3.14.
- **Scope.** The change is now 16 files, not 17: `pass3-root-causes.md` left it. The files were read from `agentsmith gate kg impact --staged` on this tree; the sign-off's earlier query is labelled as `336101e`'s, as `ruff-s-rules` did for its rebuild.


## Pass 6 — findings: 6

An independent read-only review of the pull request by a fresh Opus 5.5 agent, not the author, on 2026-12-03, against `docs/review-levers.md` over `336101e..579a6ba` (the owner's local `.git/agentsmith/review-pr125.md`). Its report was read as data, and each finding was checked in the tree before it was acted on. It ran 18 hand mutants; 14 were caught. It confirmed that the eleven contexts `main` requires match, character for character, the names the PR's run reports.

1. **BLOCKER (R1): the branch conflicted with `main` after #126.** Fixed by the rebuild in Pass 5. The reviewer's trial resolution matches it.
2. **MINOR (R2): a forgiven shard passed every test.** `|| true` after `mutation_check.py`, or `set +e` before it, left each shard green with surviving mutations, and no test failed. That contradicts Group 2 below. Fixed: the test now requires the step's `run` to end with `python3 scripts/mutation_check.py "${args[@]}"`, with no `||`, no `set +e`, no `shell:` on the step and no `defaults` in the job or workflow.
3. **MINOR (R3): the Python job lost its skip guard.** `if: ${{ false }}` on the `python` job passed every test. On `336101e` the old test's `if` assertion caught it. Fixed: one loop now checks every job in `self-test.yml`, all of which sit behind a required context. None may carry a job-level `if:`, `needs:` or `continue-on-error`. All eight jobs pass it today.
4. **MINOR (R4): P13's declared gap has no backlog id.** Accepted, not fixed in this commit. It needs a backlog row, and the owner has not chosen between a scheduled re-read of branch protection and a release-checklist line.
5. **NIT (R5): the name test renders `matrix.shard` only.** `exclude: [{shard: 4}]` survives. It fails closed: a required name never reports, so every PR waits. Accepted, not fixed in this commit.
6. **NIT (R6): `ruff-s-rules` Pass 24 named the wrong pass.** Gone in the rebuild: Pass 5 rewrote that sentence.

## Pass 7 — findings: 0

The author's check of Pass 6's fixes on the rebuilt tree.

- **Mutants: 8 of 8 caught**, each applied alone and the workflow restored after. They are `|| true` on the `mutation_check.py` line, `set +e` before it, a trailing `exit 0`, `shell: sh {0}` on the step, `if: ${{ false }}` on the `python` job, `continue-on-error: true` on the portal job, `needs: shell` on the widget job, and `if: always()` on the shard job. On the reviewed tree, the first two and the fifth survived.
- **Tests.** `test_mutation_check_scope.py` and `test_required_check_name.py` pass, and `ruff check` is clean on the test.
- **Unchanged.** Only the test changed: the workflow, docs and other records are as in Pass 5. R4 and R5 stay open, as Pass 6 says.


## Pass 8 — findings: 0

The author's check of the fixes for Pass 6's R4 and R5, the two it left open, on top of `0d0038c` (the pushed rebuild).

- **R4.** `docs/PRODUCT_BACKLOG.md` › Later has a new row, `BP-1`: nothing re-reads that `main` requires its checks. It gives the two shapes, which are for the owner to choose. P13 and Group 3 of the sign-off cite it.
- **R5.** `test_each_shard_reports_under_a_required_name` now requires the matrix to have one key, `shard`. **Mutants: 3 of 3 caught**, each applied alone and the workflow restored after: `exclude: [{shard: 4}]`, `include: [{shard: 5}]` and a second matrix axis. On the reviewed tree the first two survived.
- **Tests.** `test_required_check_name.py` and `test_mutation_check_scope.py` pass, and `ruff check` is clean.
- **Scope.** This commit's scope is `kg:e260d53c7533`, read from `agentsmith gate kg impact --staged`. The rebuild `0d0038c` carried `kg:8ebca0ffbac4` (Passes 5 and 7).

All six findings of Pass 6 are now closed.

KG query: kg:e260d53c7533
