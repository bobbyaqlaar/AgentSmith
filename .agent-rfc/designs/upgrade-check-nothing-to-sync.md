---
status: active
scope:
  - scripts/check_tenant_upgrade.sh
  - CHANGELOG.md
---
# The upgrade check ends where the sync workflow ends: nothing to sync

## Problem

`scripts/check_tenant_upgrade.sh` scaffolds a tenant with the newest release that is not this commit, syncs it to this
commit, and commits the sync. After `v4.1.0` was tagged on `a374fad`, the first commit on top of it changed only
Markdown (#139, the release date). Syncing a `v4.1.0` tenant to it wrote nothing, so `git commit` had nothing to commit
and the check failed with "the sync commit was refused" (Self-Test, run 48524926367). That message is false: no gate
refused anything. And every commit after a release fails the same way until something tenant-facing changes, so no
pull request can merge.

The real `workflow-templates/agentsmith-sync.yml` treats a clean tree after `sync` as an ending: "nothing to sync:
already current with AgentSmith $TAG", exit 0. The check exists to do what a tenant does, and here it does not.

## Approach

After `git add -A`, when nothing is staged (`git diff --cached --quiet`), the check says "nothing to sync, as the
workflow says: <previous> is already current with this commit" and skips the commit and the CI gate run, which have
no commit to judge. It allows that only when the previous release's version is this commit's: a newer version
moves the pin, so a sync that wrote nothing then fails ("sync wrote nothing, though the pin moves"). Everything else still runs: the pin and the declarations `tenant init` made are checked before
this step, and the ports, the second sync and the profile steps run after it. When the sync did write something, the
commit and the CI gate run as before, so a refused commit still fails.

Not done: choosing an older release when the newest gives nothing to sync. The check would then test an upgrade no
tenant on the newest release makes, and `Self-Test` already ran that upgrade on the release commit itself.

## Pillars

- P1 applies — `.agent-rfc/designs/upgrade-check-nothing-to-sync.md` is the plan; Self-Test run 48524926367 on #139 raised it.
- P2 applies — `workflow-templates/agentsmith-sync.yml`'s "Nothing to sync" step is the behaviour copied; `agentsmith gate kg impact --staged` names only `scripts/check_tenant_upgrade.sh` and the records.
- P3 n/a — a CI shell script; it opens no span and calls no model or tool.
- P4 applies — `scripts/check_tenant_upgrade.sh` run against `v4.1.0` (nothing to sync) passes and against `v4.0.1` (a sync to commit) passes; `main`'s script fails the `v4.1.0` run as CI did, and a mutant that always takes the nothing-to-sync branch fails the `v4.0.1` run on the version guard.
- P7 applies — bash with `set -uo pipefail`, as the script was; `git diff --cached --quiet` is the standard test for an empty index.
- P8 n/a — the telemetry wire is untouched.
- P9 n/a — no orchestration.
- P10 n/a — no model call.
- P11 n/a — reads only trees exported from this repository's own tags and commits.
- P12 n/a — no secrets; the script runs with an empty `HOME`.
- P13 applies — `scripts/check_tenant_upgrade.sh` skips the commit and CI gate only when there is no commit to make and the version has not moved; any staged change still goes through both.
- P14 applies — `.agent-rfc/fixtures/trace_graph.json` is rebuilt for this design and its review; `.agent-rfc/fixtures/knowledge_graph.json` gains this design's and its review's nodes (`agentsmith gate kg check`).
- P15 applies — `scripts/check_tenant_upgrade.sh` says "nothing to sync" instead of "refused", so the log reads as what happened.
- P16 applies — `CHANGELOG.md` names the change under Unreleased (the process gate requires it for `scripts/`); reverting is reverting this commit.

## Deviations

none

## Dependencies

none

## Levers

- `environment-parity` — the check ends where the workflow it imitates ends.
- `failure-is-not-a-result` — an empty sync was reported as a refusal; it now says what happened.
- `guards-must-be-able-to-fail` — the commit and CI gate still run, and still fail, whenever the sync wrote something.
- `prove-it-fails-first` — the `v4.1.0` run fails without the change, as in CI.
