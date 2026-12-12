# Review: fresh-install-says-what-it-needs

Phase A item A2a (burn-down s36): PG-1, DOCTOR-1, DOCTOR-2, the pipeline lock in a release install, the models step, S2-10, Ollama and Temporal as Compose profiles, the Envoy pin. Branch `fix/fresh-install` on `main` `b53046c`. `NODE-1` and `PIN-1` are A2b, a slice of their own. Owner decisions: D1 (Phase A before the launch post) and D3 (`psycopg[binary]`), 2026-12-12.

Evidence before review: every new or changed test fails on `main`'s code (18 failed, run on a `git archive b53046c` tree with the new tests copied in). PG-1 reproduced and fixed in `python:3.11-slim`: `main`'s lock fails `import psycopg` with "libpq library not found"; the new lock loads the `binary` implementation (libpq 18.0.6) and `langgraph.checkpoint.postgres` imports. Both profiles started under a scratch project on alternate ports: `temporal operator cluster health` answers SERVING, the UI answers 200, a `temporalio` client connects; Ollama 0.40.22 answers `/api/tags`. Torn down with `-v`. Hand mutants: no `chmod` on the key file, always rewriting the key, ignoring a failed key write, and an owner check that always passes: each fails a test.

## Pass 1 — findings: 5

Against `docs/review-levers.md`, over the whole unstaged diff.

1. **Doctor's total under-counted** (`aggregates-name-their-scope`, `screens-tell-the-truth`). `owner_resolves()` returned one bool for two checks, so an install with neither owner nor name printed two ❌ lines and "1 check(s) failed"; `main` counted two. Fixed: `unresolved_owners()` returns the count, and the test asserts 2.
2. **The key sat in a world-readable file for a moment, and the operator's `.env` was rewritten** (`secrets-have-one-home`, `move-and-restore-are-features`). `ensure_audit_key` wrote the whole file, then set 0600: between the two the key (and any other secret already there) was readable at the umask's 644, and a crash mid-write could truncate the operator's settings. Fixed: the file is made or tightened to 0600 first; the key is appended, and the file is rewritten only to drop an empty assignment. New test: an existing 644 `.env` with no final newline keeps its line, gains the key on its own line, and ends at 0600.
3. **One failing line of `check` still had its own icon** (`fix-the-class-not-the-case`). Unresolved MAJOR/CRITICAL entries printed 🔴 while failing the check. Fixed: ❌. The test now feeds an unresolved entry and counts the ❌ lines per mode (local 3, hybrid 4, disabled 3), with no ⚠️ or 🔴 left.
4. **A digest-pinned image could not be found on the air-gapped side** (`runnable-docs`, `identity-not-label`). Found building, before the pass and recorded here: `docker save` of `envoyproxy/envoy:v1.31.10@sha256:…` loaded as an unnamed image ("No such image" after `docker load`). Fixed: the bundle pulls at the digest and saves by tag; after `docker load` the digest reference resolves and runs with `pull_policy: never` (containerd store, proven here). The overlay names the exact tag, because Docker's classic store keeps no digest on load. The design says so (Approach 8), and `IMG-1` records it for the other images.
5. **A pointer named the old function** (`grep-for-siblings`). `install-ai-stack.sh`'s owner comment pointed at `agent_logger.py:_owner`. Fixed. The two other mentions (`CHANGELOG.md:3001`, `test_standalone_without_runtime.py`'s docstring) are history and stay.

## Pass 2 — findings: 1

Re-read the staged diff whole: Compose services, installer, release scripts, tests, manual, README, CHANGELOG, backlog; `test_compose_ports_name_a_host.py` covers the new ports (all name `127.0.0.1`).

1. **The Ollama service runs as root, and the design did not say so** (`containers-run-unprivileged`, `declared-vs-enforced`). Temporal runs as its image's `temporal` user; Ollama's image has no other user, and a named volume is created root-owned, so `user:` alone would leave it unable to write models. Not fixed in this slice: the design (Approach 7, Levers) and `IMG-1` now say it runs as root, opt-in, loopback-only, mounting only its model volume, and name the fix.

## Pass 3 — findings: 0

After Pass 2's fix, re-read the design against the staged diff, and ran what CI runs on it: ruff 0.15.20 repo-wide clean; pinned mypy 1.14.1 (`requirements-lint.txt`) clean on its scope; `bash -n` on every changed script; `scripts/check_release_install.sh` on assets built from the staged tree (`git archive` of `git write-tree`), every step passed, including the new "doctor passes on the fresh install"; `test_pipeline_runs_on_its_lock.py` in a venv from both locks, 1 passed; pip-audit 2.9.0 on the new pipeline lock clean. The overlapping records each got a pass: `dep-1-orjson` Pass 11, `dependabot-patch-minor-4-1-0` Pass 6, `invariants-not-instances` Pass 33, `listeners-on-loopback` Pass 7, `release-4-1-0` Pass 22. Nothing new.

## Pass 4 — findings: 2

The full suite on the staged tree: 1 failed, 3595 passed, 23 skipped. The failure was `test_no_document_gives_ollama_pull_several_models`.

1. **The docs test read the records that quote the defect** (`test-that-pins-a-defect`, `aggregates-name-their-scope`). It flagged this design's Problem and Approach, which quote the broken command as history, and the test's own docstring. Fixed: it reads every file a user reads or runs, not the history (CHANGELOG, `.agent-rfc/` records), and says so; the docstring no longer quotes the form.
2. **The docs test missed `.yaml`, and the registry itself gave the broken command** (`grep-for-siblings`, `runnable-docs`). `agentsmith/models.yaml:65` said "Pull them all with: ollama pull $(ai-stack-required-models)": several models to one `ollama pull`, through a shell function removed in 2.0.0. The test read `.yml` and not `.yaml`, so it passed. Fixed: the comment gives the loop over `agentsmith models --ollama`; the test reads `.yaml`, and fails on `main`'s `models.yaml` (`['agentsmith/models.yaml:65'] == []`). `agentsmith/models.yaml` joins the design's scope. The registry tests pass (`test_registry_shapes.py`, `test_config.py`, `test_no_hardcoded_model_ids.py`, `test_env_var_documentation.py`: 70 passed).

## Pass 5 — findings: 0

After Pass 4: `git grep` for `ollama pull $(` finds only the CHANGELOG and this change's records; `ai-stack-required-models` is left only where it is history or a fixture of the old shell block (`agentsmith-cli.md`, `test_cli.py`'s rename table, `legacy_profile_block.zshrc`, `test_env_var_documentation.py`). `invariants-not-instances` Pass 33 now describes the widened test. Nothing new.

## Sign-off

Group 1 · DRY & shared code           [x] checked — doctor asks `agent_logger.resolve_owner` (renamed from `_owner`, not copied); the key step reads `.env` values with `agentsmith.config._dotenv_value`; the Envoy reference has two copies (overlay and bundle), held together by `test_the_airgapped_bundle_carries_the_envoy_the_overlay_runs`.
Group 2 · Quality / safety            [x] checked — `dashboard start` stops before `docker compose up` when the key cannot be written (test + hand mutant); Compose itself refuses an unset key; the key is written private before it is in the file (Pass 1).
Group 3 · Architecture / hygiene      [x] checked — CHANGELOG (Unreleased) and the backlog (PG-1, DOCTOR-1, S2-10 status lines; `IMG-1` opened) change with the code; manual, README and DESIGN carry the runnable pull loop; both graph fixtures rebuilt.
Group 4 · Process                     [x] checked — design first; A2 split into A2a (this) and A2b (`NODE-1`, `PIN-1`); every new or changed test failed on `main`'s code before the change (18 failed); every "yes" CI gate below ran on the staged tree.
Group 5 · Intuitive UI                [x] checked — CLI output only: every failing `check` line says ❌; doctor names the owner it found and the fix when it finds none; the key step says where the key is and that it must be backed up.
Group 6 · Signal integrity            [x] checked — doctor no longer fails on a check that could not pass (an import of a server) and its total counts each owner field (Pass 1); the pipeline test's libpq skip is gone, so a psycopg that cannot load on the lock's versions fails; the Compose test skips naming why when Docker is absent.
Group 7 · Auth & session integrity    [x] n/a — no auth code changes.
Group 8 · Security engineering        [x] checked — `AUDIT_LOG_HMAC_KEY` from `secrets.token_hex(32)`, file 0600, never printed or replaced; new images pinned by digest (Ollama, Temporal), Envoy by exact tag with the bundle pulling at the digest; Ollama runs as root, declared (design, `IMG-1`); new ports on loopback; pip-audit 2.9.0 clean on the new pipeline lock.
Group 9 · Regulation & compliance     [x] checked — `psycopg-binary` is LGPL-3.0 as `psycopg` is; the audit log's signing key is now present on every stack start, so decisions are recorded rather than refused.
Group 10 · Code optimisation          [x] n/a — no path that grows with use.

Defect kind and siblings checked: a fresh install that a correct user cannot get to pass, or that starts in a state that refuses work. Siblings: every line of `check` that fails (all now ❌, Pass 1 found the 🔴 one); every file giving `ollama pull` several models (four in the manual, one in DESIGN, one docstring, and `agentsmith/models.yaml`, found by the suite in Pass 4); every floating image (pinned or named in `IMG-1`); the owner check against `status`, the installer and the logger (one resolution). What the fix does NOT cover: `NODE-1` and `PIN-1` (A2b); the floating images and Ollama-as-root in `IMG-1`; a key exported in one shell but not another (Compose's precedence; the key step says never replace).
Tests added/updated:       `scripts/test/test_doctor_owner.py`, `scripts/test/test_fresh_install.py` (new); `agentsmith/test/test_machine.py`, `scripts/test/test_verify_system_install_hints.py`, `scripts/test/test_pipeline_runs_on_its_lock.py` (extended).
Reproduced before fixing:  yes — PG-1 in `python:3.11-slim` ("libpq library not found"); the unrunnable `ollama pull a b` ("accepts 1 arg(s), received 2"); the Compose key resolving empty; the digest-only `docker save` loading unnamed; the new tests on `main`'s code (18 failed).
Mutation-checked:          yes, by hand — no `chmod`, always rewriting the key, ignoring a failed key write, an owner check that always passes: each fails a test. `scripts/mutation_check.py`: CI's four shards run it.
Fixtures re-pinned:        `.agent-rfc/fixtures/knowledge_graph.json` via `agentsmith gate kg check`, `main`'s timestamps put back on 801 unchanged nodes (5 changed, 4 added); `.agent-rfc/fixtures/trace_graph.json` via `scripts/trace_graph.py` after staging, and again after this sign-off.
Performance measured:      n/a
Security gates:            pip-audit 2.9.0 on `requirements-pipeline.lock`: no known vulnerabilities; `requirements.lock` unchanged.
Compliance evidence:       n/a
Manual-only levers:        `containers-run-unprivileged` (Ollama, declared); `runnable-docs`, checked by running the pull loop's shape against ollama 0.40.17 and the profiles under Docker 29.
Gates run locally:         in a Python 3.11 venv from `requirements.lock`: `scripts/test` and `agentsmith/test` on the final staged tree: 3595 passed, 23 skipped, 1 failed (12 min 5 s); the one failure was the trace-graph fixture, stale from Passes 4–5 and rebuilt after this sign-off, when `test_trace_graph.py` and `trace_graph.py --check` were run again. The run before Pass 4 failed only the docs test (Pass 4).
                           ruff 0.15.20 repo-wide clean; mypy 1.14.1 clean on its scope; `bash -n` on every changed script; `verify_system.py --check-onprem-deploy` and `--check-kg` passed; `trace_graph.py --check` passed; `scripts/check_release_install.sh` on assets built from the staged tree passed every step; `test_pipeline_runs_on_its_lock.py` in a venv from both locks: 1 passed. Portal unchanged: its suite not run.

Claims, each CHANGELOG bullet and its test: doctor passes a correct install — `test_doctor_owner.py`, `test_each_hint_names_a_distribution_its_lock_pins`, and `check_release_install.sh`'s doctor step; `check` ❌ and the models line — `test_every_line_that_fails_check_says_so`, `test_check_names_a_model_not_pulled`, `test_no_document_gives_ollama_pull_several_models`, `test_the_installer_says_to_pull_the_models_and_ships_the_pipeline_lock`; the audit key — `test_the_stack_refuses_to_start_without_an_audit_key` and the four key tests in `test_machine.py`; the profiles — `test_ollama_and_temporal_are_opt_in_profiles`, `test_every_stack_image_is_pinned_by_digest`; psycopg[binary] — `test_the_pipeline_loads_only_what_its_locks_pin`; Envoy — `test_the_airgapped_bundle_carries_the_envoy_the_overlay_runs`.

Levers reviewed: `runnable-docs`, `screens-tell-the-truth`, `single-source-of-truth`, `one-verdict`, `secrets-have-one-home`, `supply-chain-is-pinned`, `identity-not-label`, `pin-unremovable-duplicates`, `containers-run-unprivileged`, `fix-the-class-not-the-case`, `aggregates-name-their-scope`, `grep-for-siblings`, `prove-it-fails-first`, `run-the-gates-ci-lists`, `docs-match-behaviour`

KG query: kg:92b309f9e682
