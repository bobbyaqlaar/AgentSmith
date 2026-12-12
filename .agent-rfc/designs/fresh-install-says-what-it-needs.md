---
status: active
scope:
  - requirements-pipeline.txt
  - requirements-pipeline.lock
  - scripts/multi_agent_system.py
  - scripts/verify_system.py
  - scripts/agent_logger.py
  - scripts/build_release_assets.sh
  - scripts/check_release_install.sh
  - scripts/test/**
  - install-ai-stack.sh
  - agentsmith/machine/**
  - agentsmith/models.yaml
  - agentsmith/test/**
  - docker-compose.yml
  - templates/onprem-deploy/**
  - README.md
  - docs/UserManual.md
  - docs/DESIGN.md
  - CHANGELOG.md
  - docs/PRODUCT_BACKLOG.md
---
# A fresh install works, and says what it needs (Phase A, A2a)

## Problem

Phase A item A2 (burn-down row s36). A1 (s25, 2026-12-12) ran `scripts/check_release_install.sh` on the published v4.1.0 and it passed. A second fresh install past that script (empty `HOME`, then `python:3.11-slim`) failed in ways a new user meets on the first day:

1. `PG-1`: `requirements-pipeline.lock` pins the pure-Python `psycopg` and no `psycopg-binary`. In `python:3.11-slim`, `import psycopg` fails with "libpq library not found", so `scripts/multi_agent_system.py`'s staging/production checkpointer cannot load. Owner decision D3 (2026-12-12): `psycopg[binary]` in the pipeline's requirements, matching the runtime's `psycopg2-binary`.
2. `DOCTOR-1`: `agentsmith doctor` (`scripts/verify_system.py`) counts `import phoenix` failing as a hard failure. Phoenix is a server that nothing installs into the framework's environment (`requirements.txt`), so every correct install fails, even with Phoenix answering on `:6006`.
3. `DOCTOR-2`: doctor fails "AGENT_OWNER_ID set" and "AGENT_OWNER_NAME set" (`verify_system.py:248-255`, environment only). The installer's next steps and `agentsmith status` say the owner resolves from `tenant.yaml`, else `git config user.email`, which is what `scripts/agent_logger.py`'s `_owner` does. So doctor prints "3 check(s) failed" on a correct install.
4. The installer copies only `requirements.lock` into `~/.agent-framework`. Doctor's langgraph hint (`_shared.lock_install`) then says to install `requirements-pipeline.lock` "from the root of an AgentSmith checkout", which a release user does not have. The release tarball holds the lock; the installer drops it.
5. `agentsmith check` (`agentsmith/machine/ops.py`) exits 1 in local mode until every model `models.yaml` routes to Ollama is pulled, and prints each missing model with ⚠️ although it fails the check. The installer's next steps never say to pull them. The manual's `ollama pull $(agentsmith models --ollama)` (`docs/UserManual.md:117`, `:1006`) does not run either: `ollama pull` takes one model ("accepts 1 arg(s), received 2", checked with ollama 0.40.17).
6. `S2-10`: `docker-compose.yml` resolves `AUDIT_LOG_HMAC_KEY` to `""` with no warning, and the portal then refuses every audit write, so every HITL decision (`portal/lib/auditSignature.ts:61-66`). Nothing says so until a decision fails.
7. No Compose service starts Ollama or Temporal, though the README promises both (local offline mode through Ollama; durable agents through Temporal).
8. `templates/onprem-deploy/docker-compose.envoy.yml:7` and `scripts/bundle-airgapped.sh:23` name the floating tag `envoyproxy/envoy:v1.31-latest`.

## Approach

Split: A2 is two slices. This one (A2a) is items 1–8 of the brief except `NODE-1` and `PIN-1`. Those two go to A2b, its own design: `PIN-1`'s trigger names `NODE-1`'s test, and each brings a repository-wide test, so they belong together and apart from the install path.

1. **PG-1.** `requirements-pipeline.txt` gains `psycopg[binary]>=3.3,<4.0`. The lock is regenerated with the command in its header (uv keeps every existing pin as a preference). The expected diff is `psycopg-binary` added and `psycopg` now also "via psycopg[binary]"; any other move is a finding. `_get_checkpointer`'s message for a psycopg that is installed but cannot load stays: a system build, or `PSYCOPG_IMPL` naming a build that is not installed, still needs it. The manual's two libpq lines say the lock carries the binary build. `scripts/test/test_pipeline_runs_on_its_lock.py` drops its libpq skip: with the binary build pinned, a psycopg that cannot load on the lock's own versions is a failure, and `_off_lock` adds `psycopg` and `psycopg-binary` to the versions it compares, so an environment without the binary build skips and says so instead of passing on the machine's libpq.
2. **DOCTOR-1.** `phoenix` leaves `REQUIRED_PACKAGES` and the `install_hint` special case goes. Doctor already checks Phoenix on its endpoint (section 4, `AGENT_PHOENIX_ENDPOINT`, default `http://localhost:6006`, the same default `ops.phoenix_endpoint` uses), as a warning: a stopped dashboard is a machine state, and the line names `agentsmith dashboard start`.
3. **DOCTOR-2.** `_owner` in `scripts/agent_logger.py` becomes the public `resolve_owner` (one home; `AgentLogger` calls it as before). Doctor reports `owner: <value>` and `owner name: <value>` from it, and fails only when it resolves to nothing ("unknown"), with the hint "set tenant.owner in .agenticframework/tenant.yaml, or `git config --global user.email`" (`user.name` for the name). An exported `AGENT_OWNER_ID` still counts, as the override it is.
4. **Pipeline lock in a release install.** `install-ai-stack.sh` copies `requirements-pipeline.lock` next to `requirements.lock` in `~/.agent-framework`. `_shared.lock_install` resolves the lock beside the installed `scripts/`, so doctor's and the pipeline's hint become a path that exists. `scripts/build_release_assets.sh` names the pipeline lock among the files an archive must hold, and `scripts/check_release_install.sh` checks the installed copy is there, then runs `agentsmith doctor` on the fresh install, which must pass: the claim of this slice, held on every release.
5. **Models.** Decision: in `agentsmith check`, a missing model stays a **failure** in local mode. `check` answers "can agents run here now", and in local mode the gateway routes to those ids; an agent asking for a model not pulled fails at its first call. Doctor (`verify_system`) keeps them a **warning**: it answers "is the install right", and models are pulled after install. Every line of `check` that fails the check prints ❌, not ⚠️ (Phoenix offline, hooks disabled, registry unreadable, model missing, cloud key unset); this is the class, not only the model line. The installer's next steps gain the pull step, written so it runs: `for m in $(agentsmith models --ollama); do ollama pull "$m"; done`. The manual's two `ollama pull $(…)` lines change to the same loop; a test holds the installer, the manual and `check`'s hint to the runnable form.
6. **S2-10. Pick: the stack refuses to start without a key, and `agentsmith dashboard start` makes one, once, and says so.** `docker-compose.yml` reads `${AUDIT_LOG_HMAC_KEY:?…}` with a message naming the fix, so a bare `docker compose up` refuses rather than starting a portal that refuses every decision. `dashboard_start` (`agentsmith/machine/ops.py`), before `docker compose up`, looks for a key in the process environment, then in `~/.agent-framework/observability/.env`. With neither, it appends `AUDIT_LOG_HMAC_KEY=<64 hex characters from secrets.token_hex(32)>` to that `.env`, sets the file to mode 0600, and prints where the key is and that audit rows signed with it verify only with it, so it must be backed up with the database. It never overwrites or rotates a key it finds. Generating only (without the Compose refusal) would leave a bare `docker compose up` silent; refusing only would fail every fresh `dashboard start`. `docker compose down` interpolates the whole file too, so `dashboard_stop` gives it a placeholder key when the environment has none: `down` never reads the value, a stack started before this change must still stop, and stopping should not create a secret.
7. **Ollama and Temporal as Compose profiles.** Two services, off unless asked: `ollama` (profile `ollama`; `ollama/ollama:0.40.22@sha256:d7edb565…`; `127.0.0.1:${OLLAMA_PORT:-11434}:11434`; models in a named volume) and `temporal` (profile `temporal`; `temporalio/temporal:1.10.2@sha256:ab03d4a3…`; `server start-dev` with a SQLite file on a named volume; `127.0.0.1:${TEMPORAL_PORT:-7233}:7233` and the UI on `127.0.0.1:${TEMPORAL_UI_PORT:-8233}:8233`; runs as the image's `temporal` user). Opt-in because a Mac's native Ollama uses the GPU and Docker's cannot, and the native one already holds 11434. Turned on with `COMPOSE_PROFILES=ollama,temporal` in `~/.agent-framework/observability/.env`, which `dashboard start` (plain `docker compose up -d`) reads. `start-dev` is a development server: the manual says so and points production at a Temporal cluster. Both images pinned by tag and digest as Phoenix's is. The Ollama image runs as root, as upstream ships it: a named volume for its models is created root-owned, so running it as another user needs an init step this slice does not add. It is opt-in, listens on loopback only, and mounts nothing but its own model volume; `IMG-1` names it with the floating images. Temporal runs as the image's own `temporal` user. The README and manual say how to turn them on. Proven by starting each with `docker compose --profile … up` under a scratch project name and alternate ports, and reading its API (`/api/tags`; `temporal operator cluster health`).
8. **Envoy.** The overlay runs the exact `envoyproxy/envoy:v1.31.10`; `bundle-airgapped.sh` pulls `v1.31.10@sha256:caa5b411…` (the digest `v1.31-latest` resolved to on 2026-12-12) and saves it by tag. Found while building: `docker save` of a digest-pinned reference loads as an unnamed image, which Compose cannot find offline; tag-then-save resolves both the tag and the digest after `docker load` on the containerd image store (proven here), but Docker's classic store keeps no digest on load, so the overlay names the tag. A test reads both files and requires the bundle's reference to be the overlay's plus a digest (`pin-unremovable-duplicates`). The other floating images in the on-prem template and the auth overlay (`traefik:v3.1`, `pgvector/pgvector:pg16`, `caddy:2-alpine`, `postgres:16-alpine`, the Helm values) are the same class; this slice does not pin them, and a backlog entry (`IMG-1`) names them with a trigger.

`CHANGELOG.md` (Unreleased) records each. The backlog closes `PG-1`, `DOCTOR-1` and `S2-10` (to the archive at the release, as the file's rule says), records DOCTOR-2, the pipeline-lock hint and the models line as fixed, and opens `IMG-1`.

## Pillars

- P1 applies — this design, written before the code; Phase A item A2, burn-down s36, owner decisions D1 and D3 (2026-12-12). The split into A2a and A2b is stated above. Its record is `.agent-rfc/reviews/fresh-install-says-what-it-needs.md`, and the requirement it answers is held by `scripts/check_release_install.sh`'s "doctor passes on the fresh install" step.
- P2 applies — reuses what exists: `_owner` (made public, not copied), `ops.phoenix_endpoint`'s default, `_shared.lock_install`, `provider_models("ollama")`, the existing Compose file and `dashboard_start`. No new module. `agentsmith gate kg impact --staged` is run on the staged tree and its query recorded in the review. Packages are in `## Dependencies`.
- P3 n/a — no new command, route or LLM call. `dashboard start` already exists; its new key step is a local file write, reported on stdout.
- P4 applies — tests that fail before and pass after (new: `scripts/test/test_doctor_owner.py`, `scripts/test/test_fresh_install.py`; extended: `agentsmith/test/test_machine.py`, `scripts/test/test_verify_system_install_hints.py`, `scripts/test/test_pipeline_runs_on_its_lock.py`): doctor with no `phoenix` module and an owner only in `git config` passes (`scripts/test/test_verify_system_install_hints.py` and a new doctor test); `check` prints ❌ for each failing line (`agentsmith/test/test_machine.py`); `dashboard_start` writes a 0600 key once, keeps an existing one, and prefers the environment's (`agentsmith/test/test_machine.py`); Compose refuses without the key and names it (`docker compose config` in a test, skipped with a reason where Docker is absent); both profiles parse and every new port names its host (`test_compose_ports_name_a_host.py` already covers new ports); the installer copies the pipeline lock and its next steps carry the runnable pull loop; the envoy reference agrees in both files. Each new test is shown failing on main's code first. Blocking paths (the Compose refusal, the key step) get a hand mutation each.
- P7 applies — Python is typed and ruff 0.15.20-clean; `mypy` (pinned, `requirements-lint.txt`) on changed modules. No portal code changes.
- P8 n/a — no telemetry change. The Temporal dev server's UI is on loopback; its metrics are not wired to Phoenix.
- P9 applies — Temporal is the production orchestrator; this slice gives a dev machine one to run against and says that `start-dev` is not production. No `MemorySaver` change.
- P10 n/a — no LLM call. The models line reads `models.yaml` through `provider_models`, as before.
- P11 n/a — no untrusted content is read. `.env` is the operator's own file; the key step reads it line by line for one name and never evaluates it.
- P12 applies — `AUDIT_LOG_HMAC_KEY` is a secret. Generated with `secrets.token_hex(32)`, written only to the stack's own `.env` (mode 0600, the file Compose already reads), never printed, never logged, never put on a command line. The process environment wins over the file, as Compose's own precedence does. Not written into a repository.
- P13 applies — no check gets weaker. Doctor loses a check that could not pass (an import of a server) and keeps the endpoint check that tests the real thing; the owner check moves from "variable set" to "owner resolves", the rule the rest of the framework uses, and still fails when nothing resolves. `check` keeps every failure and gains honest icons. The Compose file gains a refusal it did not have.
- P14 applies — `.agent-rfc/fixtures/knowledge_graph.json` (`agentsmith gate kg check`, `main`'s timestamps restored on unchanged nodes) and `.agent-rfc/fixtures/trace_graph.json` (`scripts/trace_graph.py`) are rebuilt from the staged tree. `THIRD_PARTY_LICENSES.md` lists `requirements.lock` only, so the pipeline's `psycopg-binary` does not change it. No golden reads doctor's output.
- P15 applies — doctor's Phoenix line reads "offline" when the endpoint did not answer and names `agentsmith dashboard start`; it never reads as "not installed". The Compose test skips with "docker not on PATH" where it cannot run. The pipeline test skips naming the versions that differ when the environment is not the lock's, including `psycopg-binary` absent.
- P16 applies — if the key cannot be written (`OSError` on the `.env`), `dashboard start` stops before `docker compose up`, prints the path and the error and returns 1, rather than starting a stack that refuses decisions. If `docker compose up` fails, the existing message stands and the key, once written, stays for the next try. Undo is one commit; a key already generated stays in the operator's `.env`, where it is harmless.

## Deviations

none

## Dependencies

`requirements-pipeline.lock` only: `psycopg-binary` added, at the version of the locked `psycopg` (the extra pins it equal). `psycopg-binary` is LGPL-3.0, as `psycopg` is; it bundles libpq (PostgreSQL licence) and OpenSSL. No other pin in either lock moves. Container images (not Python packages): `ollama/ollama:0.40.22` and `temporalio/temporal:1.10.2`, opt-in profiles, digest-pinned; `envoyproxy/envoy` moves from the floating `v1.31-latest` to `v1.31.10` at the same digest.

## Levers

- `runnable-docs` — the pull loop replaces a command that cannot run; the doctor hint names a file the reader has.
- `screens-tell-the-truth` — a failing `check` line says ❌; doctor stops reporting a server as a missing package.
- `single-source-of-truth` / `one-verdict` — doctor asks `resolve_owner`, the logger's own resolution, rather than a second rule.
- `secrets-have-one-home` — the key lives in the stack's `.env`, generated once, never printed.
- `supply-chain-is-pinned` / `identity-not-label` — every new or moved image is pinned by digest; the floating siblings are named in `IMG-1`.
- `pin-unremovable-duplicates` — the envoy reference is in two files; a test parses both.
- `containers-run-unprivileged` — Temporal runs as its own user; the Ollama service runs as root, said here and in `IMG-1`.
- `fix-the-class-not-the-case` — all of `check`'s failing lines, not the model line; floating images named as a class.
- `prove-it-fails-first` — each new test fails on main's code before the change.
- `run-the-gates-ci-lists` — every "yes" CI gate on the staged tree.
