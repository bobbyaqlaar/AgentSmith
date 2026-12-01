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

## Pass 3 — findings: 6

The independent review of #124 (`6c671aa`, Opus 5.5, 2026-12-01) found what passes 1 and 2 missed. Each finding was
checked before it was fixed.

1. **PR124-R1 (major): an unselected scratch repository does not give `Not Found`.**
   - Six of the seven repositories are public (`gh api … --jq .visibility`). Any token checks them out, and the push
     is refused with 403. Run 37472629081 (2026-10-06) shows it for `agentsmith-scratch-adopted`.
   - Pass 2 checked the row against the workflow's comment, which said the same wrong thing, instead of against a
     run.
   - Fixed:
     - a **Push** / 403 row;
     - `Not Found` narrowed to the private `agentsmith-scratch-dubai-gov`;
     - § Setup's "Public repositories" warning, "A new app", the workflow comment and the design's Problem now say
       the same.
2. **PR124-R2 (minor): the test read the whole doc.** Dropping the python table row, or the dubai-gov note, left it
   green, because the repository was still named elsewhere.
   - Fixed: it parses only what § Setup points at, everything before the first `## ` heading.
   - The design's P4, which claimed the dubai-gov case, now holds.
3. **PR124-R3 (minor): the doc still stated stale counts.** § Cost said "five AgentSmith jobs", "five strict harness
   runs" and "Private repos". Fixed: one job per tenant, one strict build per matrix app, and the private repository
   named.
   - The design's `grep-for-siblings` line, which said there were no other counts, is corrected.
   - "Seven small repositories" stays. The design names it as a count the test does not hold.
4. **PR124-R4 (nit): the `adopted` job's checkout step has another name.** Fixed: the `Bad credentials` row names
   both spellings, and § Setup says "its scratch-repository checkout step".
5. **PR124-R5 (nit): the `adopted` checkout named its repository as a second literal.** Fixed:
   - it reads `${{ env.REPO }}`;
   - the test asserts that each job's tenant checkout reads `${{ matrix.repo }}` or `${{ env.REPO }}`.
6. **PR124-R6 (nit): the records claimed a rewrap that was not done, and P14 omitted the trace graph.** Fixed: the
   comment is rewrapped to 80 columns, and P14 names both fixtures.

## Pass 4 — findings: 0

**Eight hand mutants were run, each restored after.** All fail:
- M1: the dubai-gov note removed;
- M2: the python table row removed;
- M3: the go row removed;
- M4: the `adopted` `REPO` renamed;
- M5: the `adopted` checkout given a literal;
- M6: the test's `adopted` term removed;
- M8: a stray name added to the opening;
- M11: the `build` checkout given a literal.

M1, M2 and M5 survived in pass 2's version.

**The new rows were checked against runs, not against another copy:**
- `Bad credentials`: runs 43892664951 and 46575722682;
- 403 at Push: run 37472629081;
- which repositories are public and which private: `gh api … --jq .visibility`.

**Siblings were searched:** `five`, `six`, `seven`, `private`, `404` and `Not Found` in the doc, the workflow,
`README.md` and `docs/UserManual.md`. What is left is the corrected comment.

**The `adopted` job** still checks out, and pushes to, `bobbyaqlaar/agentsmith-scratch-adopted`: `REPO` already held
that value, and `env` is available in a step's `with:`.

**What it does not cover:** the token's selection on GitHub, which only a run proves.

## Sign-off

Group 1 · DRY & shared code — [x] checked — the test reuses `_matrix()`. The doc's list is a duplicate that cannot be
removed, so it is pinned by a test that parses both sides.
Group 2 · Quality / safety — [x] checked — no check is weaker; the `adopted` checkout reads the job's `REPO`, which already
held the same repository.
Group 3 · Architecture / hygiene — [x] checked — the docs match what the workflow and GitHub do. CHANGELOG updated.
Group 4 · Process — [x] checked — design first; the failing runs are the requirement; the test was made to fail.
Group 5 · Intuitive UI — [x] n/a — no screen changes.
Group 6 · Signal integrity — [x] checked — `Bad credentials` at checkout, 403 at Push and `Not Found` for the private
repository are three rows, each checked against a run. The old doc filed all three under `Not Found`.
Group 7 · Auth & session integrity — [x] n/a — no auth or session code. The token's scope is documentation only, and
no token value appears anywhere.

Tests added: `test_the_doc_names_every_repository_the_token_must_select` in `scripts/test/test_scratch_tenants.py`.
Mutation-checked: yes, by hand; 8 mutants (pass 4), all fail.
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json` (the new test and design; unchanged nodes keep main's
timestamps) and `.agent-rfc/fixtures/trace_graph.json` (the design, the records and their passes).
Gates run:
- `scripts/test/test_scratch_tenants.py` and `scripts/test/test_process_gate.py` (152 passed);
- ruff;
- a YAML parse of the workflow;
- `verify_system.py --check-kg`;
- `trace_graph.py --check`;
- the process gate against the commit.

Levers reviewed: `docs-match-behaviour`, `pin-unremovable-duplicates`, `fix-the-class-not-the-case`,
`grep-for-siblings`, `prove-it-fails-first`, `search-before-writing`, `every-line-earns-its-place`,
`review-the-branch`.

KG query: kg:2df7a3814b9d
