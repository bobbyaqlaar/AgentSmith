# Review: upgrade-check-nothing-to-sync

Found by Self-Test on #139 (run 48524926367), the first commit after `v4.1.0`: the tenant-upgrade check failed with
"the sync commit was refused" on a commit that changed only Markdown.

## Pass 1 — findings: 2

Against `docs/review-levers.md`, on the first version of the fix (skip the commit and CI gate when nothing is staged).

1. `failure-is-not-a-result`, `environment-parity` (high) — **An empty sync was reported as a refusal.** The check
   committed whatever `sync` wrote; after a release, a commit that changes nothing tenant-facing leaves nothing, and
   `git commit` failed. `workflow-templates/agentsmith-sync.yml` ends that case with "nothing to sync". Every commit
   after a release failed until something tenant-facing changed. Fixed: when nothing is staged, the check says
   "nothing to sync" and skips the commit and the CI gate run, which have no commit to judge.
2. `guards-must-be-able-to-fail`, `test-that-cannot-fail` (medium) — **The skip could hide a sync that should have
   written.** A mutant that always took the new branch still passed the `v4.0.1` run, since skipping a commit fails
   nothing. Fixed: "nothing to sync" is allowed only when the previous release's version equals this commit's; a newer
   version moves the pin, so an empty sync then fails ("sync wrote nothing, though the pin moves"). The same mutant
   now fails the `v4.0.1` run on that guard.

## Pass 2 — findings: 0

On the fix with the guard. Checked and held:

- `scripts/check_tenant_upgrade.sh v4.1.0 HEAD` passes, by init and by adopt, each step saying "nothing to sync"; the
  pin and declarations are checked before it, and the ports, the second sync and the profile steps run after it.
- `scripts/check_tenant_upgrade.sh v4.0.1 HEAD` passes through the sync commit and the CI gate, as before.
- `main`'s script fails the `v4.1.0` run with "the sync commit was refused", as CI did.
- The always-skip mutant fails the `v4.0.1` run: "sync wrote nothing, though the pin moves from 4.0.1 to 4.1.0".
- `previous_version` is read from the exported tree's `pyproject.toml` the way `released` already was.
- No sibling: `git grep "framework sync candidate"` finds only this script; the real workflow already ends on a clean
  tree; `scripts/check_release_install.sh` makes no sync commit.
- `bash -n` passes; `.agent-rfc/fixtures/knowledge_graph.json` gains only this design's and this review's nodes, with
  `main`'s timestamps kept on every other node, and `agentsmith gate kg check` passes.

## Pass 3 — findings: 1

From CI on `14d65c4` (#140, Process gates).

1. `run-the-gates-ci-lists`, `docs-match-behaviour` (low) — **No CHANGELOG entry.** The design's P16 said the check is
   AgentSmith's own CI and needs none; the process gate requires one for any change under `scripts/`, and refused
   the range. The other eleven checks passed, Self-Test's tenant-upgrade step among them. Fixed: an Unreleased entry,
   `CHANGELOG.md` in the design's scope, and P16 corrected. The process gate's own check is run on the commit before
   pushing.

## Pass 4 — findings: 0

On the fix: `CHANGELOG.md`'s Unreleased entry says what the check does and when an empty sync still fails, as the
script does. `python3 scripts/process_gate.py ci --base origin/main --head HEAD` passes on the commit. Nothing else
changed.

## Sign-off

Group 1 · DRY & shared code — [x] checked — the version is read as `released` is, from the exported `pyproject.toml`.
Group 2 · Quality / safety — [x] checked — the skip needs both an empty index and an unchanged version; anything staged still goes through the commit and the CI gate.
Group 3 · Architecture / hygiene — [x] checked — one script changed; no new dependency or file.
Group 4 · Process — [x] checked — design before the edit; found by CI and reproduced locally before the fix.
Group 5 · Intuitive UI — [x] n/a — no screen changes.
Group 6 · Signal integrity — [x] checked — the log now says "nothing to sync" where it said "refused", and an empty sync that should have written fails with its reason.
Group 7 · Auth & session integrity — [x] n/a — no auth or session code; the check runs with an empty `HOME`.
Group 8 · Security engineering — [x] n/a — no security control, secret or trust boundary changes.
Group 9 · Regulation & compliance — [x] n/a — the profile steps are unchanged and still run.
Group 10 · Code optimisation — [x] n/a — two more steps of shell; nothing measurable.

Tests added: none; the check is itself the Self-Test gate, run here from `v4.1.0` and `v4.0.1`.
Mutation-checked: yes, by hand — `main`'s script fails the `v4.1.0` run; an always-skip mutant fails the `v4.0.1` run.
Fixtures re-pinned: `.agent-rfc/fixtures/trace_graph.json`; `.agent-rfc/fixtures/knowledge_graph.json` (two new nodes).
Gates run: `scripts/check_tenant_upgrade.sh` from `v4.1.0` and from `v4.0.1` (both pass); `bash -n`; `process_gate.py ci` on the range; `scripts/trace_graph.py --check`; `agentsmith gate kg check`; the process gate on the commit.

Levers reviewed: `environment-parity`, `failure-is-not-a-result`, `guards-must-be-able-to-fail`, `prove-it-fails-first`, `test-that-cannot-fail`, `grep-for-siblings`.

KG query: kg:e6c2247ec155
