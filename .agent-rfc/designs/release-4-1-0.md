---
status: active
scope:
  - pyproject.toml
  - install-ai-stack.sh
  - scripts/multi_agent_system.py
  - scripts/verify_system.py
  - scripts/test/test_multi_agent_system_guard.py
  - scripts/test/test_requirement_ranges.py
  - scripts/test/test_lock_install.py
  - scripts/_shared.py
  - requirements.txt
  - scripts/test/test_verify_system_install_hints.py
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
- **CHANGELOG:** `## [Unreleased]` becomes `## [4.1.0] — 2026-12-09`, with a new, empty `## [Unreleased]` above it, and the compatibility matrix gains a `4.1.x` row in
  `CHANGELOG.md` and its mirror in `docs/DESIGN.md`.
- **Manual:** `docs/UserManual.md`, in "Ops Portal setup", gains the sign-in lockout paragraph (P4-R7 of the invariants
  design). The numbers are read from `portal/lib/signInPolicy.ts` (`MAX_FAILURES` 5, `LOCKOUT_SECONDS` 900).
- **README:** a dated map ("Where AgentSmith stands (2026-12-09)") above the portal paragraph.
- **`release.yml`:** no change. It publishes from a `vX.Y.Z` tag, builds with `scripts/build_release_assets.sh`, and runs
  `scripts/check_release_install.sh` on the published URL; none of that names a version. The generated release notes need
  a manual amendment for breaking changes, which the workflow comment already says.
- **Records:** `docs/PRODUCT_BACKLOG.md` already states the 4.1.0 position; the burn-down rows move as each step ends.
- **LangGraph minimum (review Pass 9, owner's choice 2026-12-06):** 4.1.0 raises the pipeline's LangGraph to
  `>=1.2,<2.0` (`requirements-pipeline.txt`). The 4.1.x row's "Min LangGraph", its mirror, `docs/DESIGN.md`'s two
  "LangGraph ≥0.2" lines, and three strings in `scripts/` still say 0.2. The docstring and `verify_system.py`'s comment
  name 1.2, and `build_graph`'s `ImportError` names the minimum and the pipeline's install command instead of an
  unhashed `pip install 'langgraph>=0.2'` (that command is `lock_install`'s since Pass 12, below).
  `scripts/test/test_multi_agent_system_guard.py` holds the message to `requirements-pipeline.txt`'s floor.
- **Installs outside the locks (review Pass 10, owner's choice 2026-12-07: all five packages):** the manual's two
  "production runtime extras" blocks installed `psycopg2-binary redis temporalio langgraph-checkpoint-postgres
  cryptography` unpinned; they now run `pip install --require-hashes -r` on `requirements.lock` (the first four) and
  `requirements-pipeline.lock` (the checkpointer), as `install-ai-stack.sh` does. `_get_checkpointer`'s error and
  `build_graph`'s share one command, `PIPELINE_INSTALL` (built by `lock_install` since Pass 12, below).
  `pyproject.toml`'s `hitl` and `all` extras still allowed only `cryptography>=42.0,<44.0` while `requirements.txt` and
  `agentsmith/requirements-runtime.txt` say `>=50.0,<51.0`; the extras move to match, and
  `scripts/test/test_requirement_ranges.py` (which already held the OpenTelemetry ranges) fails when the worker image or an extra
  gives a package a range other than `requirements.txt`'s.
- **`verify_system.py`'s hints (review Pass 11, owner's choice 2026-12-07: fix what 4.1.0 touches, file what predates
  it):** a missing package printed `pip install {module}`: `langgraph` outside its lock, `phoenix` and `opentelemetry`
  under names that are not distributions. `install_hint` names the distribution and the install command for the lock
  that pins it (the pipeline's for LangGraph; `lock_install`'s since Pass 12, below); Phoenix is named as a server. `scripts/test/test_verify_system_install_hints.py` reads the locks and requires each
  hint's distribution to be pinned in the lock it names. Installs of the same kind that predate 4.1.0 are `PIN-1`;
  the doctor's hard `phoenix` import, also older, is `DOCTOR-1`.
- **The install command names the interpreter (review Pass 12):** a bare `pip install` installs into whatever `pip` is
  first on PATH; `agentsmith doctor` runs under the framework's venv, whose `pip` is not on PATH, and a uv-built venv has
  none. `scripts/_shared.py`'s `lock_install` is the one command both scripts print: `uv pip install --python
  <sys.executable>` when uv is on PATH, else `<sys.executable> -m pip install`, with `--require-hashes -r` and the lock's
  quoted absolute path, or its name and "from the root of an AgentSmith checkout" when this tree does not hold it (the
  installed framework has no `requirements-pipeline.lock`). `scripts/test/test_lock_install.py` tests it, paths with
  spaces included. The range test written in Pass 10 is folded into `scripts/test/test_requirement_ranges.py`, which
  already compared OpenTelemetry's ranges as parsed specifiers. `requirements.txt`'s comments for the moved packages
  head what they describe.
- **libpq (review Pass 14):** the pipeline lock pins the pure-Python `psycopg`, which is installed and still fails to
  import where libpq is missing, or where `PSYCOPG_IMPL` names a build the lock does not hold, so the install command
  cannot fix those cases. `_get_checkpointer` imports psycopg on its own: a psycopg that is not installed
  (`ImportError.name == "psycopg"`) gets the install command; one that is installed but fails to load gets a message
  that says so, names libpq and `PSYCOPG_IMPL`, points to psycopg's install guide and quotes psycopg's error; a missing
  checkpointer gets the install command (Passes 14-17). `test_multi_agent_system_guard.py` holds all three. The manual's two blocks say the checkpointer needs libpq. Bundling a
  binary psycopg in the lock would change a dependency, so it is filed as `PG-1`.
- **One script loader (review Pass 19):** CI found that `test_lock_install.py` loaded a copy of `_shared.py` itself,
  which `test_security_registry.py` forbids outside `_shared.py`. The spaced-path test now patches `_shared.__file__`
  and `sys.executable` instead. Local suite runs stage every change first, as CI's checkout has them.
- **Not in this change:** the tag `v4.1.0`, the push, the PR and the merge. Those need the owner's go-ahead.

## Pillars

- P1 applies — `.agent-rfc/designs/release-4-1-0.md` records the version and why it is a MINOR before any file changes.
- P2 applies — no package is added and the lock files are not touched; one published range moves: `cryptography` in the `hitl` and `all` extras, to the `>=50.0,<51.0` the lock and CI already use.
- P3 n/a — the `scripts/` edits change missing-package messages and the helpers that build them (`lock_install`, `PIPELINE_INSTALL`, `install_hint`), a docstring and comments; no span is added, removed or renamed.
- P4 applies — `scripts/test/test_version_consistency.py` and `scripts/test/test_release_install.py` run on the staged tree; `scripts/test/test_multi_agent_system_guard.py` fails if either pipeline message names a range other than `requirements-pipeline.txt`'s, an unhashed install or an unquoted path; `scripts/test/test_requirement_ranges.py` fails if `agentsmith/requirements-runtime.txt` or a `pyproject.toml` extra gives a package a range other than `requirements.txt`'s; `scripts/test/test_lock_install.py` fails if the install command does not name this interpreter, the lock (quoted) or, when this tree lacks it, the lock's name; `scripts/test/test_verify_system_install_hints.py` fails if a hint names a distribution its lock does not pin.
- P7 n/a — no stack-specific code changes.
- P8 n/a — no telemetry wiring changes.
- P9 n/a — no agent code.
- P10 n/a — no model calls.
- P11 n/a — nothing reads untrusted content.
- P12 applies — `release.yml` signs with the secrets it names; unchanged.
- P13 applies — the release commit goes through the commit gate and CI, with `.agent-rfc/reviews/release-4-1-0.md`.
- P14 applies — `.agent-rfc/fixtures/knowledge_graph.json` gains the three new tests' file nodes and their `IMPORTS` edges, and the nodes of the files whose symbols changed (`scripts/_shared.py`, `scripts/verify_system.py`, `scripts/test/test_requirement_ranges.py`) their new symbols; every other node keeps its timestamps; `.agent-rfc/fixtures/trace_graph.json` changes for this design's node (scope, review passes), those files' nodes and edges, and the counts they move.
- P15 applies — the matrix row in `CHANGELOG.md` names what is a behaviour change in a MINOR, and who it can affect.
- P16 applies — `release.yml` publishes only from a tag, and its verify job shows a broken release at once; a tenant pinned to 4.0.1 stays there until it moves.

## Deviations

none

## Dependencies

No package added, direct or transitive. One range changed: `cryptography` in `pyproject.toml`'s `hitl` and `all`
extras, `>=42.0,<44.0` to `>=50.0,<51.0` (50.0.2 in `requirements.lock`, unchanged).

## Levers

- `docs-match-behaviour` — the matrix row and the manual say what the release changes, and no more.
- `two-owners-two-cadences` — a tenant pinned to 4.0.1 meets this release only when it moves.
