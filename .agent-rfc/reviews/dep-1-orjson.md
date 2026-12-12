# Review: dep-1-orjson

Backlog `DEP-1`. The developer pipeline's lock moves off `orjson` 3.13.0 (PYSEC-2026-4403..4406, no fixed release) to the releases of `langsmith`, `langgraph-sdk` and `langgraph-checkpoint-postgres` that use `meteorjson`. Branch `fix/dep-1-orjson` on `main` `156d3fe`. Owner decisions 2026-12-12: fix it now rather than wait; then, when leaving orjson out of the lock proved impossible, switch to this bump.

## Pass 1 — findings: 4

Against `docs/review-levers.md`, over the staged change and what it leaves out.

1. **A second copy of the checkpointer's floor** (`grep-for-siblings`, `pin-unremovable-duplicates`). `scripts/multi_agent_system.py:453` still said `langgraph-checkpoint-postgres>=3.2,<4.0 is required`, and `scripts/test/test_multi_agent_system_guard.py::test_without_the_postgres_checkpointer_the_error_names_the_locked_install`, which holds the message to `requirements-pipeline.txt`, failed. Fixed: the message names `>=3.3,<4.0`, and the file joins the design's scope. The existing test now passes.
2. **The version gate left out the package that imports orjson** (`guards-must-be-able-to-fail`). `_off_lock` compared `langgraph`, `langgraph-checkpoint-postgres`, `langchain-core` and `langsmith`. An environment with the lock's langgraph and an old `langgraph-sdk` would run the test and blame the lock for an off-lock package. Fixed: `langgraph-sdk` and `meteorjson` are compared too.
3. **Any non-orjson import failure was reported as a skip** (`outage-is-not-a-finding`, `test-that-cannot-fail`). On the lock's own versions, a module that failed to import for any other reason, a missing `meteorjson` for one, ended in `pytest.skip`. Fixed: such a failure fails the test. Only psycopg's "no pq wrapper available" (no libpq on the machine) skips, and it names the modules not checked.
4. **The CHANGELOG's upgrade step left orjson installed** (`runnable-docs`, `identity-not-label`). "Reinstall the pipeline lock" does not remove `orjson` from an existing environment, so a scan of that environment still finds 3.13.0. Fixed: the entry gives the install command and `pip uninstall orjson`. In the upgraded scratch venv, `grep` finds no module under site-packages that imports orjson, so the uninstall is safe.

## Pass 2 — findings: 2

1. **A comment gave the old reason** (`docs-match-behaviour`). `PIPELINE_MODULES`' comment said langsmith's serialiser "falls back to stdlib json without orjson". From 0.16.11 it serialises with meteorjson. Fixed.
2. **"meteorjson" contains "orjson"** (`ambiguous-signals`). `"orjson" in err` would label a missing `meteorjson` as a module that needs orjson. Fixed: a word match (`\borjson\b`), checked on both error strings. A missing meteorjson now fails as `broken`.

## Pass 3 — findings: 2

1. **The design overstated its evidence** (`docs-match-behaviour`, `prove-it-fails-first`). P4 said the run test "fails at `import langgraph.graph`" on the old lock. That held for the first version of the test, on the old lock with orjson removed. With the version gate, the run test skips on any lock but this one. Fixed: P4 says which run failed, and records the hand mutant below.
2. **P15 named two of the three skips** (`aggregates-name-their-scope`). The libpq skip added in Pass 1 was missing. Fixed. The floor sentence in the Approach was also reordered: "its first meteorjson release" referred to the wrong file.

## Pass 4 — findings: 0

Re-read the design, the test, the lock's pin diff (three moved, `meteorjson` in, `orjson` out, nothing else), `requirements-pipeline.txt`, the floor message, CHANGELOG and the backlog entry against `docs/review-levers.md` groups 1–6. Nothing new.

## Pass 5 — findings: 1

1. **The new test failed the pinned linter** (`run-the-gates-ci-lists`). ruff 0.15.20 (`requirements-lint.txt`) reported E501 twice (lines 77 and 92) and PLW1510 (`subprocess.run` without `check`) in `scripts/test/test_pipeline_lock_omits.py`. Pass 4 read the code but did not run the gate. Fixed: the two lines are wrapped, and `check=False` is explicit, since the test reads the return code itself. ruff is clean on both changed Python files, and the test passes in both venvs.

## Pass 6 — findings: 0

After the ruff fix, re-read the test end to end and re-ran the CI "yes" gates listed in the sign-off. Nothing new.

## Pass 7 — findings: 1

1. **The test was built from the reported package** (`.agent-rfc/designs/invariants-not-instances.md` rule 4, `fix-the-class-not-the-case`). Found while checking that design, whose scope (`scripts/test/**`) covers the new test. `test_pipeline_lock_omits.py` asserted "the lock pins no orjson" and "the pipeline runs with orjson blocked". The first duplicates `scan`, and it would refuse a fixed orjson that later returns through the lock. Neither catches the real leftover hazard: pip keeps orjson 3.13.0 in an environment upgraded in place. Fixed: the test is replaced by `scripts/test/test_pipeline_runs_on_its_lock.py`, which runs the locked pipeline and requires every distribution it loads to be pinned by `requirements.lock` or `requirements-pipeline.lock`. A hand mutant that drops `meteorjson` from the pinned set fails it (`['meteorjson'] == []`). The design's Approach, P4, P15 and Levers say so.

## Pass 8 — findings: 0

Re-read the replacement test, the design and the CHANGELOG and backlog entries. ruff 0.15.20 is clean. The test passes in the lock venv and skips in the `requirements.lock`-only venv, naming why. Nothing new.

## Pass 9 — findings: 1

1. **The trace-graph fixture was stale** (`run-the-gates-ci-lists`, P14). The full suite on the staged tree (3574 passed, 23 skipped, 1 failed, 19 min) failed `scripts/test/test_trace_graph.py::test_the_committed_graph_is_what_the_tree_builds`. The design's P14 named the knowledge-graph fixture only. `.agent-rfc/fixtures/trace_graph.json` also indexes designs, reviews and tests, and this change adds one of each. Fixed: rebuilt with `scripts/trace_graph.py` after staging (77 lines added, 5 removed: the new design, review and test). The test passes. P14 names both fixtures. The trace graph reads this record's passes, so it is rebuilt again after the sign-off.

## Pass 10 — findings: 0

Re-ran `test_trace_graph.py`, the new test and the floor-message guard (25 passed, 1 skipped), then the full suite on the final staged tree (Sign-off). Nothing new.


## Pass 11 — findings: 0

A check of this design against `.agent-rfc/designs/fresh-install-says-what-it-needs.md` (PG-1, owner decision D3,
2026-12-12), which adds `psycopg[binary]>=3.3,<4.0` to `requirements-pipeline.txt` and regenerates
`requirements-pipeline.lock` with the command in its header. The lock's pin diff is one line: `psycopg-binary==3.3.8`
added; `meteorjson` stays, `orjson` stays out, and no other pin moves. `test_pipeline_runs_on_its_lock.py` keeps this
design's invariant (every distribution the pipeline loads is pinned by one of the two locks) and loses its one skip:
with the binary build pinned, psycopg failing to load libpq on the lock's own versions is now a failure, and
`_off_lock` compares `psycopg` and `psycopg-binary` too, so an environment without the binary build skips and says so.
This design's P15 describes the skip as it shipped; the newer design supersedes it. Run in a scratch 3.11 venv from
both locks (`uv pip check` clean): 1 passed, not skipped. pip-audit 2.9.0 on the new lock: no known vulnerabilities. The `KG query:` line below names this change's scope, as the commit gate requires; it was `kg:4074d38eb7b3`.

## Sign-off

Group 1 · DRY & shared code           [x] checked — the checkpointer floor has two copies (`requirements-pipeline.txt` and `multi_agent_system.py`'s error); `test_multi_agent_system_guard.py` already holds the second to the first and caught it (Pass 1). No code is duplicated.
Group 2 · Quality / safety            [x] checked — the new test fails on an unpinned distribution (hand mutant), on any import failure but psycopg's missing libpq, and on a graph or serialiser that returns the wrong value; it skips, naming why, off the lock's versions or without the pipeline.
Group 3 · Architecture / hygiene      [x] checked — CHANGELOG (Unreleased) and the `DEP-1` backlog entry change with the lock; `THIRD_PARTY_LICENSES.md` lists `requirements.lock` only and does not change; both graph fixtures are rebuilt (Pass 9 caught the trace graph).
Group 4 · Process                     [x] checked — the design came first; its first approach (leave orjson out) was proven impossible in a scratch venv and replaced with the owner's yes; gated files from that attempt were restored to `main` before the bump. Every "yes" CI gate below ran on the staged tree.
Group 5 · Intuitive UI                [x] n/a — no screen changes.
Group 6 · Signal integrity            [x] checked — pip-audit's clearance of PYSEC-2026-4405 is a rename, not a proven fix: recorded as such in the design (P11, P13), CHANGELOG and backlog, which keeps `DEP-1` open for it. The new test's skips say what was not checked.
Group 7 · Auth & session integrity    [x] n/a — no auth code or auth dependency moves.
Group 8 · Security engineering        [x] checked — `meteorjson` 3.13.0 carries a PyPI trusted-publishing attestation from GitHub `trailofbits/meteorjson`; its changelog fixes the key-hash collision and output-size arithmetic behind 4403, 4404 and 4406. pip-audit 2.9.0: no known vulnerabilities in the new lock (main's: the four).
Group 9 · Regulation & compliance     [x] checked — `meteorjson` is MPL-2.0, Apache-2.0 and MIT, as orjson was.
Group 10 · Code optimisation          [x] n/a — no code path changes but one error string.

Defect kind and siblings checked: a locked transitive dependency with an advisory and no fixed release. Siblings: every lock (`requirements.lock` pins no orjson; `git grep` finds no other orjson pin or import in the repository) and every copy of the floor the bump moves (`requirements-pipeline.txt`, `multi_agent_system.py`; `test_multi_agent_system_guard.py`'s docstring keeps 4.1.0's `>=3.2` as history). What the fix does NOT cover: PYSEC-2026-4405, open in the backlog.
Tests added/updated:       `scripts/test/test_pipeline_runs_on_its_lock.py` (new; replaced `test_pipeline_lock_omits.py`, Pass 7).
Reproduced before fixing:  yes — `scan`'s pip-audit fails on `main`'s lock with the four advisories; the first approach's lock failed `import langgraph.graph` without orjson.
Mutation-checked:          yes, by hand — dropping `meteorjson` from the pinned set fails the new test; blocking `meteorjson` failed its earlier form on the `broken` assertion. `scripts/mutation_check.py`: no blocking path changes; CI's four shards run it.
Fixtures re-pinned:        `.agent-rfc/fixtures/knowledge_graph.json` via `agentsmith gate kg check`, with `main`'s timestamps put back on unchanged nodes (three nodes added); `.agent-rfc/fixtures/trace_graph.json` via `scripts/trace_graph.py` after staging, rebuilt again after this sign-off (Pass 9).
Performance measured:      n/a
Security gates:            pip-audit 2.9.0 on `requirements-pipeline.lock`: no known vulnerabilities; `requirements.lock` unchanged.
Compliance evidence:       n/a
Manual-only levers:        none
Gates run locally:         in a Python 3.11 venv from `requirements.lock` (CI's environment, no pipeline): `scripts/test` and `agentsmith/test` on the final staged tree: 3574 passed, 23 skipped, 0 failed (19 min 58 s); the run before it failed only the stale trace graph (Pass 9).
                           ruff 0.15.20 clean on the changed Python; py_compile sweep; `test_design_tree_drift.py` (11 passed); `verify_system.py --check-hooks` and `--check-kg` passed; the new test in the pipeline lock venv (scratch, `requirements.lock` + the new lock, `uv pip check` clean): 1 passed. mypy: n/a (its scope is the shipped runtime, unchanged).

Levers reviewed: `identity-not-label`, `grep-for-siblings`, `pin-unremovable-duplicates`, `prove-it-fails-first`, `aggregates-name-their-scope`, `outage-is-not-a-finding`, `ambiguous-signals`, `guards-must-be-able-to-fail`, `runnable-docs`, `docs-match-behaviour`, `run-the-gates-ci-lists`, `fix-the-class-not-the-case`

KG query: kg:92b309f9e682
