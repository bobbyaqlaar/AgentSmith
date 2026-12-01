# Review: scratch-tenants-token-docs

Found while restoring Scratch tenants on 2026-12-01, after its token lapsed (runs 43892664951 to 46575722682,
`Bad credentials`; green again in run 46602092862).

## Pass 1 — findings: 3

Against `docs/review-levers.md`, groups 2, 4 and 6 from the impact query, and the diff against `origin/main`
(`15fedfd`).

1. **The new test parsed the matrix itself** (`search-before-writing`). The module already has `_matrix()`. Fixed:
   the test uses it.
2. **The test sat between `SCENARIOS` and that dict's own test** (`every-line-earns-its-place`). Fixed: it now
   follows the matrix test it extends.
3. **The test's docstring said the count "went stale twice".** That was not what happened: one count in the doc and
   one in the workflow's comment each went stale. Fixed. The workflow comment was also rewrapped to the width of the
   lines around it.

## Pass 2 — findings: 0

**The test was made to fail first.** Four hand mutants were run, each restored after:
- both `agentsmith-scratch-dubai-gov` mentions removed from the doc;
- the `agentsmith-scratch-go` table row removed;
- the `adopted` job's `REPO` renamed in the workflow;
- the test's `adopted` line removed.

Each fails with a message naming the side that lacks the repository. Restored, the test passes.

**The doc's claims were checked:**
- "Bad credentials" for a lapsed token is what all seven jobs printed from 2026-11-16 to 2026-12-01.
- "`Not Found` when the token works but lacks the repository" matches the workflow's own comment.
- The table at the top lists six repositories and the note under it names `agentsmith-scratch-dubai-gov`, so
  § Setup's pointer covers all seven.

**Siblings were searched:** `five`, `six` and `seven`, and every `agentsmith-scratch` mention, in both files and in
`README.md` and `docs/UserManual.md`. The opening "Seven small repositories" was already right.

**What it does not cover:** the token's selection on GitHub. Only a run proves that. The test also counts a
repository named anywhere in the doc, not only in the table and its note, so a stray mention elsewhere would satisfy
it. Today the only other mention is `agentsmith-scratch-python` in a clone example, which the table names too.

## Sign-off

Group 1 · DRY & shared code — [x] checked — the test reuses `_matrix()`. The doc's list is a duplicate that cannot be
removed, so it is pinned by a test that parses both sides.
Group 2 · Quality / safety — [x] checked — no check is weaker; the workflow changes only in a comment.
Group 3 · Architecture / hygiene — [x] checked — the docs match what the workflow and GitHub do. CHANGELOG updated.
Group 4 · Process — [x] checked — design first; the failing runs are the requirement; the test was made to fail.
Group 5 · Intuitive UI — [x] n/a — no screen changes.
Group 6 · Signal integrity — [x] checked — `Bad credentials` and `Not Found` are now two rows with two causes, not
one row that read "Not Found" for both.
Group 7 · Auth & session integrity — [x] n/a — no auth or session code. The token's scope is documentation only, and
no token value appears anywhere.

Tests added: `test_the_doc_names_every_repository_the_token_must_select` in `scripts/test/test_scratch_tenants.py`.
Mutation-checked: yes, by hand; 4 mutants, all fail.
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json` (the new test and design; unchanged nodes keep main's
timestamps) and `.agent-rfc/fixtures/trace_graph.json`.
Gates run:
- `scripts/test/test_scratch_tenants.py` and `scripts/test/test_process_gate.py` (152 passed);
- ruff;
- a YAML parse of the workflow;
- `verify_system.py --check-kg`;
- `trace_graph.py --check`;
- the process gate against the commit.

Levers reviewed: `docs-match-behaviour`, `pin-unremovable-duplicates`, `fix-the-class-not-the-case`,
`grep-for-siblings`, `prove-it-fails-first`, `search-before-writing`, `every-line-earns-its-place`.

KG query: kg:4dfa043f3c5b
