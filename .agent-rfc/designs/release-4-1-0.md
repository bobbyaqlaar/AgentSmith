---
status: active
scope:
  - pyproject.toml
  - install-ai-stack.sh
  - .agent-rfc/fixtures/knowledge_graph.json
  - .agent-rfc/fixtures/trace_graph.json
---
# Release 4.1.0

## Problem

4.1.0 is the release the backlog has named since 23 November: `main` as of `3875798` holds every change that is green
(#113 to #128), and nothing reaches a tenant or a stranger until the version, the changelog and the install path say so.
v4.0.1 is still the latest release, and `install-ai-stack.sh` and `pyproject.toml` still declare it.

## Approach

- **4.1.0, a MINOR.** The changes since v4.0.1 are additive: no span attribute or hook interface is renamed or removed.
  The compatibility row says what a tenant will notice, including the `HumanDecision.request_record_id` field on the
  `dubai-gov` profile and the portal's new Content-Security-Policy. Those are behaviour changes, so the row says so rather
  than calling the release a patch.
- **Version strings:** `pyproject.toml` and `install-ai-stack.sh` declare `4.1.0`; `docs/DESIGN.md`'s header and the
  README's pinned setup step follow, as in 4.0.1. `scripts/test/test_version_consistency.py` holds the three together and
  requires a CHANGELOG section for the installer's version.
- **CHANGELOG:** `## [Unreleased]` becomes `## [4.1.0] — 2026-12-05`, and the compatibility matrix gains a `4.1.x` row in
  `CHANGELOG.md` and its mirror in `docs/DESIGN.md`.
- **Manual:** `docs/UserManual.md`, in "Ops Portal setup", gains the sign-in lockout paragraph (P4-R7 of the invariants
  design). The numbers are read from `portal/lib/signInPolicy.ts` (`MAX_FAILURES` 5, `LOCKOUT_SECONDS` 900).
- **README:** a dated map ("Where AgentSmith stands (2026-12-05)") above the portal paragraph.
- **`release.yml`:** no change. It publishes from a `vX.Y.Z` tag, builds with `scripts/build_release_assets.sh`, and runs
  `scripts/check_release_install.sh` on the published URL; none of that names a version. The generated release notes need
  a manual amendment for breaking changes, which the workflow comment already says.
- **Records:** `docs/PRODUCT_BACKLOG.md` already states the 4.1.0 position; the burn-down rows move as each step ends.
- **Not in this change:** the tag `v4.1.0`, the push, the PR and the merge. Those need the owner's go-ahead.

## Pillars

- P1 applies — `.agent-rfc/designs/release-4-1-0.md` records the version and why it is a MINOR before any file changes.
- P2 n/a — no dependency or build change; the lock files are not touched.
- P3 n/a — no traced code changes.
- P4 applies — `scripts/test/test_version_consistency.py` and `scripts/test/test_release_install.py` run on the staged tree.
- P7 n/a — no stack-specific code changes.
- P8 n/a — no telemetry wiring changes.
- P9 n/a — no agent code.
- P10 n/a — no model calls.
- P11 n/a — nothing reads untrusted content.
- P12 applies — `release.yml` signs with the secrets it names; unchanged.
- P13 applies — the release commit goes through the commit gate and CI, with `.agent-rfc/reviews/release-4-1-0.md`.
- P14 applies — `.agent-rfc/fixtures/knowledge_graph.json` and `.agent-rfc/fixtures/trace_graph.json` change only for this design's node and its counts; unchanged nodes keep their timestamps.
- P15 applies — the matrix row in `CHANGELOG.md` names what is a behaviour change in a MINOR, and who it can affect.
- P16 applies — `release.yml` publishes only from a tag, and its verify job shows a broken release at once; a tenant pinned to 4.0.1 stays there until it moves.

## Deviations

none

## Dependencies

none

## Levers

- `docs-match-behaviour` — the matrix row and the manual say what the release changes, and no more.
- `two-owners-two-cadences` — a tenant pinned to 4.0.1 meets this release only when it moves.
