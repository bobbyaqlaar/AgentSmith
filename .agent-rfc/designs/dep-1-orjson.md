---
status: active
scope:
  - requirements-pipeline.lock
  - requirements-pipeline.txt
  - scripts/multi_agent_system.py
  - scripts/test/test_pipeline_runs_on_its_lock.py
  - CHANGELOG.md
  - docs/PRODUCT_BACKLOG.md
---
# DEP-1: the developer pipeline moves off orjson to meteorjson

## Problem

`scan` (`.github/workflows/supply-chain.yml`, pip-audit 2.9.0) fails on PR #142, and will fail on main at its next run. Four advisories, published 2026-12-10, affect `orjson==3.13.0`, pinned in `requirements-pipeline.lock`:

- PYSEC-2026-4403: hash collisions in `loads`
- PYSEC-2026-4404: heap overflow in `dumps`
- PYSEC-2026-4405: use-after-free in `loads` on a released memoryview
- PYSEC-2026-4406: heap overflow in `dumps`

No orjson release fixes them, and no older release clears all four. Upstream has pushed nothing since 2026-10-07.

orjson is in the pipeline lock only, through three locked packages: `langsmith` 0.14.17, `langgraph-sdk` 0.4.14 and `langgraph-checkpoint-postgres` 3.2.0. It cannot simply be left out of the lock. `langgraph` 1.2.20 imports `langgraph_sdk.auth.types` at module level (`langgraph/runtime.py:8`), `langgraph_sdk/__init__` loads its client, and the client imports orjson. So `import langgraph.graph` fails without orjson. This was tried on 2026-12-12 in a scratch venv.

On 2026-12-12 the owner asked for the fix now, not after upstream. When the first approach (drop orjson) failed, the owner chose this one.

## Approach

Trail of Bits, who disclosed the bugs, published `meteorjson` 3.13.0 on 2026-12-09:
- It is a drop-in fork of orjson with an import name of its own.
- Its PyPI provenance is GitHub `trailofbits/meteorjson`, workflow `artifact.yaml`, publishing through PyPI trusted publishing.

The three packages above moved to it:
- `langsmith` 0.16.11
- `langgraph-sdk` 0.4.16
- `langgraph-checkpoint-postgres` 3.3.0 (langchain-ai/langgraph#10101, 2026-12-10)

- Regenerate `requirements-pipeline.lock` with the command in its header, plus `--upgrade-package langsmith --upgrade-package langgraph-sdk --upgrade-package langgraph-checkpoint-postgres`. uv keeps every other pin. The result:
  - those three move to 0.16.12, 0.4.16 and 3.3.0;
  - `meteorjson==3.13.0` comes in;
  - `orjson` goes out;
  - nothing else changes.
  The lock header does not change.
- `requirements-pipeline.txt` raises `langgraph-checkpoint-postgres` to `>=3.3,<4.0`, its first meteorjson release, so a range install of the pipeline cannot resolve back to orjson through the direct dependency. The error `scripts/multi_agent_system.py` raises when the checkpointer is missing names the same floor, and `scripts/test/test_multi_agent_system_guard.py` already holds that message to the file. `langsmith` and `langgraph-sdk` are transitive. The lock pins them, and the new test checks the result.
- New `scripts/test/test_pipeline_runs_on_its_lock.py`, on the invariant rather than the reported package: the pipeline runs on exactly its lock. The test runs only where the installed pipeline is the lock's (same `langgraph`, `langgraph-sdk`, `langgraph-checkpoint-postgres`, `langchain-core`, `langsmith`). In a subprocess it imports every pipeline module `multi_agent_system.py` uses, plus langsmith, runs a two-node `StateGraph` on `MemorySaver`, and round-trips langsmith's serialiser. It then requires every distribution that loaded to be pinned by `requirements.lock` or `requirements-pipeline.lock`. That catches an orjson 3.13.0 left behind by an in-place upgrade (pip does not remove it) without naming orjson. Whether a pinned version is safe stays with `scan`, so a fixed orjson that later returns through the lock is not refused.
  - Any import failure fails the test. The one exception is psycopg failing to load libpq, which belongs to the machine: the test skips and names the modules it could not check.
  - Elsewhere it skips and says which versions differ, or that the pipeline is absent, as in CI.
- `CHANGELOG.md` (Unreleased) and the `DEP-1` backlog entry record the change, the evidence, and the 4405 caveat below.

Rejected:
- Leaving orjson out of the lock: langgraph cannot import (above).
- Ignoring the four IDs in `scan`: the vulnerable code stays installed.
- Writing patches of our own: that means owning a fork of a native extension.

## Pillars

- P1 applies — this design is the plan. The requirement is backlog `DEP-1` and the owner's 2026-12-12 decisions in session. It unblocks `scan` on PR #142.
- P2 applies — `agentsmith gate kg impact --base origin/main` names no Python module. No repository code imports orjson, langsmith or langgraph_sdk directly. `scripts/multi_agent_system.py` imports `langgraph` and `langchain_*`, whose pins do not move. The change is one regenerated lock, one floor and one test. Packages are listed in `## Dependencies`.
- P3 n/a — no new execution path.
- P4 applies — the run test passes in a scratch 3.11 venv built from `requirements.lock` and the new lock (`uv pip check` clean). A hand mutant that drops `meteorjson` from the pinned set fails it with `['meteorjson'] == []`, which is the failure an orjson left in an upgraded environment would produce. An earlier orjson-blocking version failed on the old lock with orjson removed (`import langgraph.graph`), which is how the first approach was ruled out. `scan` fails on main's lock and passes on the new one (pip-audit 2.9.0). The full suite runs on the staged tree. No blocking path changes, so the curated mutations do not move.
- P7 applies — `mypy` stays pinned, and the new test is typed. The bumps leave `langgraph`, `langchain-core`, `langchain-anthropic` and `langchain-openai` where they are.
- P8 applies — langsmith 0.14 → 0.16 is the LangSmith client. The sovereign stack does not send to LangSmith, and our telemetry goes through OpenTelemetry (`contract/telemetry/v1`, `OTEL_EXPORTER_OTLP_*`), which this change leaves alone.
- P9 n/a — no orchestration change.
- P10 n/a — no model call.
- P11 applies — langsmith and the Postgres store parse and serialise JSON that can carry model output and user input. That now goes through meteorjson. The fork's changelog fixes key-hash collisions (4403) and checks output-size arithmetic in serialisation (4404, 4406). It does not name 4405, a use-after-free when `loads` reads a memoryview whose buffer is released mid-call, and its memoryview input path looks the same. Our code never passes a memoryview to `loads`. pip-audit clears 4405 because the package has a new name, not because the bug is shown fixed. Recorded as a gap: `DEP-1` stays open for 4405 until an advisory or the fork's changelog settles it.
- P12 n/a — no credentials.
- P13 applies — no check gets weaker. `scan` and pip-audit are unchanged. The 4405 clearance is split in two: the proven half (4403, 4404 and 4406 are fixed in the fork's record) and a declared gap (4405, under P11), so the clearance is not claimed for all four.
- P14 applies — `THIRD_PARTY_LICENSES.md` lists `requirements.lock` only, so it does not change. No baseline or golden reads the pipeline lock. Two fixtures index this change's new design, review and test, and are rebuilt from the staged tree: `.agent-rfc/fixtures/knowledge_graph.json` (`agentsmith gate kg check`, with `main`'s timestamps put back on unchanged nodes) and `.agent-rfc/fixtures/trace_graph.json` (`scripts/trace_graph.py`).
- P15 applies — `test_the_pipeline_loads_only_what_its_locks_pin` in `scripts/test/test_pipeline_runs_on_its_lock.py` skips in three named cases: the pipeline is absent, its versions are not the lock's (it lists them), or psycopg cannot load libpq (it lists the modules not checked). It never passes without having run.
- P16 applies — undo is one commit: `requirements-pipeline.lock` and the floor in `requirements-pipeline.txt` and `scripts/multi_agent_system.py`. If a later bump loads a package neither lock pins, `test_the_pipeline_loads_only_what_its_locks_pin` fails where the pipeline is installed. If a pinned version gains an advisory, `scan` (`.github/workflows/supply-chain.yml`) fails. If meteorjson breaks an import, the same test fails, and `_get_checkpointer` in `scripts/multi_agent_system.py` raises with the install command.

## Deviations

none

## Dependencies

`requirements-pipeline.lock` only:
- Added: `meteorjson==3.13.0` (transitive; required by `langsmith`, `langgraph-sdk` and `langgraph-checkpoint-postgres`). Licences: MPL-2.0, Apache-2.0 and MIT, as orjson's were.
- Removed: `orjson==3.13.0`.
- Changed: `langsmith` 0.14.17 → 0.16.12, `langgraph-sdk` 0.4.14 → 0.4.16 (both transitive), and `langgraph-checkpoint-postgres` 3.2.0 → 3.3.0 (direct; floor `>=3.3`).
- No other pin in either lock changes.

## Levers

- `identity-not-label` — pip-audit going green is not the claim. The claim is which advisory each fix in the fork's record addresses, and 4405 is named as unproven.
- `prove-it-fails-first` — a hand mutant (one pinned distribution removed) fails the new test, and so did the earlier orjson-blocking version on the first approach's lock.
- `invariants-not-instances` rule 4 — the test checks "loads only what the locks pin", not "no orjson", so it neither duplicates `scan` nor refuses a fixed orjson later.
- `aggregates-name-their-scope` — the run test says when it did not run, and against which versions.
- `grep-for-siblings` — the floor in `requirements-pipeline.txt` moves with the lock. The licence notice was checked and does not list the pipeline.
- `run-the-gates-ci-lists` — every "yes" CI gate runs on the staged tree before push.
