# Review: pass4-majors

The fourth review's three majors, each fixed at the cause it names and tested through the entry point that failed:
P4-R1 by evaluating `if:` conditions and through the `SEC-CIAGENT-001` runner
(`scripts/test/test_gha_expression.py`, `scripts/test/test_agent_workflow_injection.py`); P4-R4 through
`process_gate.py ci` on three history shapes, an approved merge, a merge-base case and a config weakening in a merge
(`scripts/test/test_declaration_ratchet.py`); P4-R8 by an edit sequence compared with a build of a fresh copy and by
`check_kg_fresh` on an invented edge (`scripts/test/test_knowledge_graph.py`). Each new test was run against the
unfixed code first and failed (9 for P4-R1, 2 shapes for P4-R4, 5 for P4-R8).

## Pass 1 — findings: 3

Against `docs/review-levers.md`, by ten hand mutants (each applied alone, the named tests run, the file restored) and
a grep for siblings.

1. **The range rule's config half was untested.** Replacing the `policy_transitions` call in `range_transitions` with
   nothing survived: every new CI test weakened the declaration only. Fixed:
   `test_ci_refuses_a_pillar_policy_turned_down_in_a_merge` (`pillars` from `enforce` to `report` in the merge commit).
2. **The rebuild could drop every edge type and no test noticed.** Removing all edges, not only `IMPORTS`, survived:
   `test_a_production_incident_survives_the_walk` checked the node only, and its incident was injected before the
   file node existed, so no edge was ever made. Fixed: the test walks first and asserts the `CAUSED_INCIDENT` edge.
3. **`always(x)` was a constant.** A mutant answering `True` for `always` with arguments survived. GitHub documents
   `always()` with none, so anything else is not certain. Fixed: `test_always_is_a_constant_only_as_github_writes_it`.

Siblings: no other status function or caller treats `success()` as known (`grep` over `scripts/security`); the only
`IMPORTS` writer is `run_map`; the transition rules are called only from `policy_transitions`, `range_transitions` and
`_declaration_change`. The committed graph rebuilt from nothing equals the incremental rebuild edge for edge; against
the old committed graph it lost exactly 94 edges (none to `portal/lib/constantTime.ts` from `portal/proxy.ts` remains)
and gained one, the new test's import of `scripts/verify_system.py`.

## Pass 2 — findings: 0

- The ten mutants again, with pass 1's tests: all killed (range problems not in the exit code; base instead of the
  merge base; `--no-merges` on the range messages; no range starts; no config rule in the range; no edge cleared;
  every edge cleared; the batch never saving; `success()` true; `always(x)` true).
- `process_gate.py ci --base origin/main --head HEAD` on this branch: 15 commits, exit 0 (no false red from the range
  rule).
- The levers in the design re-read against the diff; nothing further.

## Pass 3 — findings: 0

Rebuilt on `main` `cdf04e1` (2026-11-23; PR #117 rebuilt on `main` with the owner's approval). The commit's files are unchanged; the knowledge graph was rebuilt on the new tree, so the scope moved from `kg:209a44891ed1` to `kg:b8904c0445a1`. Gained: `scripts/test/test_agent_tokens.py`. Lost: none. The gained file was run on this tree: `python3 -m pytest -q scripts/test/test_agent_tokens.py`, 81 passed.

## Pass 4 — findings: 0

Re-read `scripts/test/test_shadow_eval.py`, `scripts/test/test_promotion_loop.py` and `scripts/test/test_compose_ports_name_a_host.py` after `.agent-rfc/designs/pr123-review-fixes.md` (PR #123 review fixes, reviewed in `.agent-rfc/reviews/pr123-review-fixes.md`). Tests are only added; no assertion is removed or loosened. `_run_with` in `test_shadow_eval.py` gains an `environment` argument (default production, as before) and stubs `_shared.load_registry`, so its results no longer depend on this checkout's `models.yaml`. The Compose guard's `_short_form_names_host` got stricter. Nothing new.

## Pass 5 — findings: 0

Re-read `scripts/test/test_scratch_tenants.py` after `.agent-rfc/designs/scratch-tenants-token-docs.md` (reviewed in `.agent-rfc/reviews/scratch-tenants-token-docs.md`), which reaches this record through this design's `scripts/test/**`, fixture and CHANGELOG scope. The change is one test added after `test_every_app_has_a_matrix_entry_waiting_on_its_stacks_real_ci`, reusing `_matrix()`. No test this design added is touched, and no assertion is removed or loosened. The knowledge graph gains the new test and design and keeps `main`'s timestamps on unchanged nodes; `--check-kg` and `trace_graph.py --check` pass. CHANGELOG gains one bullet. Nothing new.

## Pass 6 — findings: 0

Re-read `scripts/test/test_scratch_tenants.py` after the fixes for the independent review of #124 (`.agent-rfc/reviews/scratch-tenants-token-docs.md`, passes 3 and 4). `test_the_doc_names_every_repository_the_token_must_select` now reads only the doc's opening section, and asserts each job's tenant checkout reads `${{ matrix.repo }}` or `${{ env.REPO }}`. No test this design added is touched, and no assertion is removed or loosened. Nothing new.

## Sign-off

Group 1 · DRY & shared code — [x] checked — one `policy_transitions` for a commit and a range; one graph build, from nothing.
Group 2 · Quality / safety — [x] checked — `success()` is unknown; a weakening in a merge fails CI; a stale edge fails `--check-kg`.
Group 3 · Architecture / hygiene — [x] checked — the incremental skip is gone; `force` kept as a no-op for its callers; one batched write.
Group 4 · Process — [x] checked — design first; CHANGELOG bullets name their tests; the head-only limit stated in `docs/process-gates.md`.
Group 5 · Intuitive UI — [x] checked — n/a: no screen; the CI report names the range problem on its own line.
Group 6 · Signal integrity — [x] checked — `KG query:` hashes change once with the rebuilt graph; the edge count in the CHANGELOG corrected.
Group 7 · Auth & session integrity — [x] checked — n/a: no sign-in or session code touched.

Tests added: `test_a_status_function_that_varies_is_unknown`, `test_a_status_function_joined_by_or_never_keeps_an_outsider_out`, `test_always_is_a_constant_only_as_github_writes_it`, three `!success()` spellings in `test_every_spelling_that_lets_an_outsider_through_is_reported`, `test_ci_refuses_a_weakening_however_the_range_is_shaped` (three shapes), `test_ci_allows_a_weakening_in_a_merge_the_owner_approved`, `test_ci_measures_from_where_the_branch_left_not_from_the_base_tip`, `test_ci_refuses_a_pillar_policy_turned_down_in_a_merge`, `test_a_file_that_stops_importing_loses_its_edge`, `test_an_edge_no_file_makes_does_not_survive_a_build`, `test_a_new_file_an_unchanged_file_already_imports_gets_its_edge`, `test_any_edit_sequence_builds_what_a_fresh_tree_builds`, `test_the_check_fails_on_a_committed_edge_no_file_makes`; `test_walker_incremental_skip_and_purge` replaced by `test_walker_rebuilds_every_run_and_purges` (it pinned the removed skip); `test_a_graph_built_by_another_parser_is_parsed_again_whole` no longer asserts the skip.
Mutation-checked: yes, by hand; ten mutants, all killed (three after pass 1's tests).
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json` (rebuilt from nothing: 94 stale edges gone; every `KG query:` hash changes once); `.agent-rfc/fixtures/trace_graph.json` (rebuilt with it).
Gates run: the full `pytest` on the staged tree; ruff; `scripts/verify_system.py --check-kg`; `process_gate.py ci` on this branch.

Levers reviewed: `guards-must-be-able-to-fail`, `consistent-auth-gates`, `single-source-of-truth`, `implemented-not-invoked`, `test-that-cannot-fail`, `grep-for-siblings`

KG query: kg:b8904c0445a1

## Pass 7 — findings: 0

*Renumbered on 2026-12-03 from Pass 4: PR #123's pass reached `main` first with the same number, and git merged both without a conflict. The gate reads passes as 1..N in order.*

A review by the author of the ruff-s-rules change (PR #120, branch `feat/ruff-s-rules`, rebuilt on #117's head `c2583ff`), not an independent pass. The independent review of that rebuild (finding 3) noted that it changes code this design owns and that this record did not say so. It covers only that branch's edits to files in this design's scope, against `docs/review-levers.md`.

- `scripts/process_gate.py` `_range_starts`: its `git cat-file -e` now passes `--end-of-options` before the base, like `_range_commits` beside it (CWE-88, Ruff S603/S607 with a reason). For a base that names a commit nothing changes; a base spelled like an option fails either way (exit 128/129, checked by the reviewer with git 2.49), so the range rule's answer is the same for every input. The merge-base call after it is reached only once the base resolved as a commit.
- Elsewhere in this design's scope the branch adds comment-only `# noqa` reasons (`map_codebase.py`, `verify_system.py`) and edits tests that pin other designs; none changes the range rule, the `success()` reading or the graph build.
- `scripts/test/test_process_gate.py`: 116 passed on the branch's head.

## Pass 8 — findings: 0

Re-read `scripts/test/test_mutation_check_scope.py` and `scripts/test/test_required_check_name.py` after `.agent-rfc/designs/mutation-shards-required.md` (reviewed in `.agent-rfc/reviews/mutation-shards-required.md`), which reaches this record through this design's `scripts/test/**` scope. One test is replaced, two are added. The replaced test pinned the verdict step the change removes; it belonged to `mutation-ci-fast` and none of this design's tests is touched. Pass 7 above was renumbered from 4 on `main` by #126, with its two citations; this change, rebuilt on `bfca71c`, leaves that numbering as it found it.
