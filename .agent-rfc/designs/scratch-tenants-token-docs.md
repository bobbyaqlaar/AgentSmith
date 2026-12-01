---
status: active
scope:
  - .github/workflows/scratch-tenants.yml
  - docs/scratch-tenants.md
  - scripts/test/test_scratch_tenants.py
---
# Scratch tenants token docs

## Problem

Scratch tenants failed on every run from 2026-11-16 to 2026-12-01. Run 43087255916 passed on `1d986d0`, and run
43892664951 failed on the same commit. In all seven jobs, the first checkout of a scratch repository answered
`Bad credentials`. `SCRATCH_TENANTS_TOKEN` had been set on 2026-09-13 and had lapsed. The owner made a new token,
and run 46602092862 on `15fedfd` is green.

Fixing it showed that two documents say wrong things about the token.

1. **The repository count is wrong in both places that state one.**
   - The workflow's comment says the token is scoped to "all five" `agentsmith-scratch-*` repositories.
   - `docs/scratch-tenants.md` § Setup says "all six".
   - The workflow pushes to seven: six from the `build` matrix, and `agentsmith-scratch-adopted` from the `adopted`
     job. The doc's own table lists six (the public ones), and a note under it names the private
     `agentsmith-scratch-dubai-gov`.
   - Each count was right once and went stale when a tenant was added. A token made from either count leaves a
     repository out, and that job fails with `Not Found`.
2. **The troubleshooting table names the wrong symptom for an expired token.**
   - Its `Not Found` row says a missing repository "(or has expired)".
   - An expired token answers `Bad credentials`, as the runs above show, and no row names that.
   - § Setup says only "an authentication error".

## Approach

**State no count.**
- § Setup says the token selects every repository in the table at the top, and `agentsmith-scratch-dubai-gov`.
- The workflow comment points at § Setup instead of numbering them.

**Fix the class, not the two numbers** (`pin-unremovable-duplicates`).
- The doc has to name the repositories for a reader making a token, so the list is a duplicate that cannot be
  removed.
- A new test in `scripts/test/test_scratch_tenants.py` parses both sides: every `bobbyaqlaar/agentsmith-scratch-*`
  repository the workflow pushes to (the matrix and the `adopted` job's `REPO`), and every `agentsmith-scratch-*`
  name in the doc. It asserts the two sets are equal.
- A tenant added to the workflow but not to the doc, or the reverse, then fails Self-Test.

**The table gets a `Bad credentials` row:**
- it names the cause: the token has expired or been revoked, or the secret does not hold a token;
- it names the remedy: make a new token and store it with § Setup's `gh secret set`;
- it says why the secret's date alone does not show the cause: the first replacement on 2026-12-01 was stored and
  still answered `Bad credentials`.

The `Not Found` row loses "(or has expired)", and § Setup's expiry line names `Bad credentials`.

## Pillars

- P1 applies — `.agent-rfc/designs/scratch-tenants-token-docs.md` is the plan. Its requirement is runs 43892664951
  to 46575722682, all `Bad credentials`.
- P2 applies — one comment in `.github/workflows/scratch-tenants.yml`, prose in `docs/scratch-tenants.md`, and one
  test in `scripts/test/test_scratch_tenants.py`, which reuses its `WORKFLOW` and `yaml`. No new file or dependency.
- P3 n/a — a comment, documentation and a test; no execution path.
- P4 applies — `scripts/test/test_scratch_tenants.py` fails against today's doc if the doc drops the dubai-gov note,
  and it fails if a repository is added to either side alone. Both are mutation-checked by hand.
- P7 applies — `scripts/test/test_scratch_tenants.py` keeps the module's style: `pathlib`, `yaml.safe_load`, and a
  plain `assert` with a message.
- P8 n/a — the telemetry wire is untouched.
- P9 n/a — no orchestration.
- P10 n/a — no model call.
- P11 n/a — nothing new reads untrusted content; the test reads two committed files.
- P12 applies — `docs/scratch-tenants.md` says what scope and what symptom a token has. No token value is written
  anywhere, and the secret is still read only as `secrets.SCRATCH_TENANTS_TOKEN` in
  `.github/workflows/scratch-tenants.yml`.
- P13 applies — `.github/workflows/scratch-tenants.yml` changes only in a comment, so no check gets weaker.
  `scripts/test/test_scratch_tenants.py` adds a check.
- P14 applies — `.agent-rfc/fixtures/knowledge_graph.json` is rebuilt if the new test changes it. No other fixture
  pins these files.
- P15 n/a — no new result or message from a check that might not run.
- P16 applies — reverting is one commit across `.github/workflows/scratch-tenants.yml`, `docs/scratch-tenants.md`
  and `scripts/test/test_scratch_tenants.py`.

## Deviations

none

## Dependencies

none

## Levers

- `docs-match-behaviour` — the count and the expired-token symptom both now match what the workflow and GitHub do.
- `pin-unremovable-duplicates` — the doc's repository list is pinned to the workflow by a test that parses both.
- `fix-the-class-not-the-case` — the kind of fault is "a copied list of tenants drifts". What this does not cover:
  the token's own repository selection, which lives on GitHub. Only a run checks that.
- `grep-for-siblings` — every `five`, `six`, `seven` and `agentsmith-scratch` mention in the two files, and in
  `README.md` and `docs/UserManual.md`, was searched. The two counts above were the only ones.
- `prove-it-fails-first` — the new test is run against a doc missing one repository before the doc is final.
