---
status: active
scope:
  - .github/workflows/scratch-tenants.yml
  - docs/scratch-tenants.md
  - scripts/test/test_scratch_tenants.py
---
# Scratch tenants token docs

## Problem

Scratch tenants failed on every run from 2026-11-16 to 2026-12-01:
- run 43087255916 passed on `1d986d0`, and run 43892664951 failed on the same commit;
- in all seven jobs, the first checkout of a scratch repository answered `Bad credentials`;
- `SCRATCH_TENANTS_TOKEN` had been set on 2026-09-13 and had lapsed.

The owner made a new token, and run 46602092862 on `15fedfd` is green.

Fixing it showed that the docs say three wrong things about the token.

1. **The repository count is wrong in both places that state one.**
   - The workflow's comment says the token is scoped to "all five" `agentsmith-scratch-*` repositories.
   - `docs/scratch-tenants.md` § Setup says "all six".
   - The workflow pushes to seven: six from the `build` matrix, and `agentsmith-scratch-adopted` from the `adopted`
     job. The doc's own table lists six (the public ones), and a note under it names the private
     `agentsmith-scratch-dubai-gov`.
   - Each count was right once and went stale when a tenant was added.
   - The same doc's § Cost says "five AgentSmith jobs" and "five strict harness runs" (both now six or seven), and
     "Private repos".
2. **The troubleshooting table names the wrong symptom for an expired token.**
   - Its `Not Found` row says a missing repository "(or has expired)".
   - An expired token answers `Bad credentials`, as the runs above show, and no row names that.
   - § Setup says only "an authentication error".
3. **The table, § Setup and the workflow's comment name the wrong symptom for a repository the token does not
   select.**
   - Each says that case gives `Not Found`, or 404, at checkout.
   - Six of the seven scratch repositories have been public since 2026-09-27. Any token can read them, so they check
     out, and the push is refused with 403.
   - Run 37472629081 (2026-10-06) is that case: `agentsmith-scratch-adopted` was new, and the token did not select it
     yet.
   - Only the private `agentsmith-scratch-dubai-gov` answers `Not Found` at checkout.

   (Found by the independent review of #124, PR124-R1.)

## Approach

**State no count.**
- § Setup says the token selects every repository in the table at the top, and `agentsmith-scratch-dubai-gov`.
- The workflow comment points at the doc instead of numbering them.
- § Cost says "one job per tenant" and "one strict build per matrix app", and it names which repository is private.

**Fix the class, not the two numbers** (`pin-unremovable-duplicates`).
- The doc has to name the repositories for a reader making a token, so the list is a duplicate that cannot be
  removed.
- A new test in `scripts/test/test_scratch_tenants.py` parses both sides:
  - every repository the workflow checks out and pushes to: the matrix, and the `adopted` job's `REPO`;
  - the `agentsmith-scratch-*` names in the part of the doc § Setup points at, which is everything before the first
    `## ` heading (the table and the note under it).
- It asserts the two sets are equal. It also asserts that each job's tenant checkout takes its repository from those
  values (`${{ matrix.repo }}`, `${{ env.REPO }}`), so neither can name a repository the test does not see.
- The `adopted` job's checkout used a second literal for its repository. It now reads `${{ env.REPO }}`.
- A tenant added to the workflow but not to that part of the doc, or the reverse, then fails Self-Test.

**The table gives each token failure its own row:**
- **Checkout**, `Bad credentials`:
  - the cause: the token has expired or been revoked, or the secret does not hold a token;
  - the remedy: § Setup's `gh secret set`;
  - why the secret's date alone does not show the cause: the first replacement on 2026-12-01 was stored and still
    answered `Bad credentials`.

  It names both checkout step spellings, the matrix's and the `adopted` job's.
- **Push**, `Permission … denied` (403): a public repository the token does not select.
- **Checkout of `agentsmith-scratch-dubai-gov`**, `Not Found`: the private one, not selected.

§ Setup's expiry line names `Bad credentials`. Its "Public repositories" warning, and the workflow comment, say that
such a token checks out and fails at Push. "A new app" says where each kind of repository fails.

## Pillars

- P1 applies — `.agent-rfc/designs/scratch-tenants-token-docs.md` is the plan. Its requirements are:
  - runs 43892664951 to 46575722682, all `Bad credentials`;
  - run 37472629081, 403 at Push;
  - the independent review of #124.
- P2 applies — the change is a comment and one `repository:` value in `.github/workflows/scratch-tenants.yml`, prose
  in `docs/scratch-tenants.md`, and one test in `scripts/test/test_scratch_tenants.py`, which reuses `_matrix()`,
  `WORKFLOW` and `yaml`. No new file or dependency.
- P3 n/a — no new execution path. The `adopted` checkout reads the job's own `REPO`, which already holds the same
  value.
- P4 applies — `scripts/test/test_scratch_tenants.py` fails when either list loses or gains a repository, including
  the doc dropping its dubai-gov note or a table row, and when a tenant checkout names a literal. Eight hand mutants
  were run, and all fail.
- P7 applies — `scripts/test/test_scratch_tenants.py` keeps the module's style: `pathlib`, `yaml.safe_load`, and a
  plain `assert` with a message. In `.github/workflows/scratch-tenants.yml`, `env` is read in a step's `with:`, where
  GitHub provides it.
- P8 n/a — the telemetry wire is untouched.
- P9 n/a — no orchestration.
- P10 n/a — no model call.
- P11 n/a — nothing new reads untrusted content; the test reads two committed files.
- P12 applies — `docs/scratch-tenants.md` says what scope and what symptom a token has. No token value is written
  anywhere, and the secret is still read only as `secrets.SCRATCH_TENANTS_TOKEN` in
  `.github/workflows/scratch-tenants.yml`.
- P13 applies — `.github/workflows/scratch-tenants.yml` checks out and pushes to the same repository as before, so no
  check gets weaker. `scripts/test/test_scratch_tenants.py` adds a check.
- P14 applies — the new test and design change `.agent-rfc/fixtures/knowledge_graph.json`. The design, the review
  records and the scope change `.agent-rfc/fixtures/trace_graph.json`. Both are rebuilt; the knowledge graph keeps
  `main`'s timestamps on unchanged nodes.
- P15 n/a — no new result or message from a check that might not run.
- P16 applies — reverting is one commit across `.github/workflows/scratch-tenants.yml`, `docs/scratch-tenants.md`
  and `scripts/test/test_scratch_tenants.py`.

## Deviations

none

## Dependencies

none

## Levers

- `docs-match-behaviour` — each token failure is described as a run showed it, not as another copy of the claim said:
  `Bad credentials` from runs 43892664951 and 46575722682, 403 at Push from run 37472629081.
- `pin-unremovable-duplicates` — the doc's repository list is pinned to the workflow by a test that parses both.
- `fix-the-class-not-the-case` — the kind of fault is "a copied list of tenants drifts".
  - What this does not cover: the token's own repository selection, which lives on GitHub. Only a run checks that.
  - The doc's opening "Seven small repositories" is still a count. The test does not hold it.
- `grep-for-siblings` — `five`, `six`, `seven`, `private`, `404` and `Not Found` were searched across the two files,
  `README.md` and `docs/UserManual.md`. Beyond the two token counts, that found three more in § Cost, "a new private
  scratch repo", and "fails at checkout" under "A new app". The first pass missed these; the review of #124 found
  § Cost's.
- `prove-it-fails-first` — the test was run against docs and workflows missing or adding one repository before the
  doc was final. It fails each time.
