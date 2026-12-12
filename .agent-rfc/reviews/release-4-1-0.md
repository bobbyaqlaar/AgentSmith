# Review — release 4.1.0

Design: `.agent-rfc/designs/release-4-1-0.md`. Owner request, 2026-12-05: the release PR (burn-down step 23, row s22) from
`claude/backlog-after-127` (17be918), on `main` 3875798.

## Pass 1 — findings: 1

1. `docs-match-behaviour` — **The 4.1.x row says "None" in its breaking-changes column,** while on the `dubai-gov` preview
   `HumanDecision` now requires `request_record_id` (no default), and a decision that names no request is ignored. A
   caller of that field breaks. **Fix:** the row (CHANGELOG and its mirror in `docs/DESIGN.md`) names the one break as
   preview-only and says a repository without the profile sees no change.

Checked and held: the version strings in `pyproject.toml`, `install-ai-stack.sh`, `docs/DESIGN.md` and the README's
pinned setup step (4.1.0); `scripts/test/test_version_consistency.py` and `test_release_install.py` pass; the manual's
lockout paragraph matches `portal/lib/signInPolicy.ts` (`MAX_FAILURES` 5, `LOCKOUT_SECONDS` 900, a fixed window from
the first failure, one `session_denied` per lockout) and `portal/proxy.ts`; the README's `SEC-CIAGENT-001` and
`SEC-HITL-002` match the CHANGELOG; `release.yml` names no version, so it is unchanged.

## Pass 2 — findings: 0

- The row now matches the Unreleased list: Node 20.9, Next.js 16 and React 19, the CSP, LangGraph and LangChain moved to
  `requirements-pipeline.lock`, `HumanDecision.request_record_id`, the sign-in lockout counting only real accounts,
  `process-gate compliance`, `app_commit`, and the additive `gen_ai.*` names.
- The fixtures move by what the release changes only: `.agent-rfc/fixtures/knowledge_graph.json` gains the design's
  node and keeps every other node's `last_modified` and `created_at` from `main`; `.agent-rfc/fixtures/trace_graph.json`
  gains the same node, its REQ-B6 evidence count, and its summary counts. `agentsmith gate kg check` and
  `scripts/trace_graph.py --check` pass on the staged tree.
- The README's pinned setup step names `v4.1.0`, a tag that does not exist until the release is merged and tagged. It
  is the same arrangement 4.0.1 used. Until the tag is pushed, a copy of the README's setup step fails. Recorded here, not
  fixed: the tag follows the merge, on the owner's go-ahead.

## Pass 3 — findings: 7

An independent read-only review (fresh session, against the design, the levers and the code), on `e1cb957`. Each finding
and its disposition:

1. `docs-match-behaviour` — **The 4.1.x row called the `HumanDecision.request_record_id` requirement a MINOR break.**
   Withdrawn. The `dubai-gov` profile and `HumanDecision` first ship in 4.1.0; `agentsmith/compliance.py` is absent at
   `v4.0.1`, and the field was added in `6c8e578`, after that tag. The rule is now the profile contract for every 4.1.x
   release (UserManual "Contract for every 4.1.x release"; the 4.1.x row), so a later 4.1.x change is a MAJOR.
2. `docs-match-behaviour` — **The row said "Node 20.9 or later".** Fixed: Node 22.6 or later, the shipped image is
   `node:22` (`portal/Dockerfile`), and Node 20 breaks the migration and test scripts.
3. `process` — **The Sign-off covered Groups 1–8 only**, and lacked the required lines. Fixed: Groups 9 and 10, and the
   missing lines.
4. `docs-match-behaviour` — **The manual said only `OPS_PORTAL_USERS` is counted.** Fixed: the single `OPS_PORTAL_USER`
   is counted too.
5. `process` — **The design's scope and P14 did not name `trace_graph.json`.** Fixed: scope and P14 name it, and the
   fixture's design node carries the same scope.
6. `two-owners-two-cadences` — **The README pins `@v4.1.0` before the tag exists.** Already recorded above; the tag
   follows the merge.
7. `docs-match-behaviour` (nit) — **The CHANGELOG date `2026-12-05` is hard-coded.** Open: correct if the merge is that
   day; update the heading if it is not.

Not yet done: a clean Pass 4 by a fresh reviewer (findings: 0) is required before a complete sign-off. Finding 7 is the
only open item. Gates in this pass: `scripts/trace_graph.py --check` passes. `scripts/verify_system.py --check-kg`
rewrote the `last_modified` of 485 nodes from this checkout's file times, so it is not reproducible in this worktree;
the rewrite was reverted, and the committed fixture is unchanged.

## Pass 4 — findings: 4

An independent read-only review (fresh session, Haiku 5.5, against the design, the levers and the code), on `78f8a89`.
Held: the version strings; the 4.1.x row and its `docs/DESIGN.md` mirror (byte-identical); the lockout paragraph against
`portal/lib/signInPolicy.ts` and `portal/proxy.ts`; Node 22.6 (`--experimental-strip-types` in `portal/package.json`,
`node:22-alpine` in `portal/Dockerfile`); `HumanDecision.request_record_id` (`Field(ge=1)`, no default); the lock files;
`process-gate compliance`; `agentsmith/compliance.py` absent at `v4.0.1`. Each finding and its disposition:

1. `gate-integrity` — **The Sign-off claimed a full-suite run its evidence did not show.** The recorded run had one
   failure, and after the fix only that test was re-run. Fixed: the full suite was re-run on the final tree; the Gates
   line below records it.
2. `runnable-docs` — **The README's `@v4.1.0` pin was recorded in Pass 2 but not declared in the Sign-off.** Fixed:
   Group 6 declares it as a gap that closes when the tag is pushed.
3. `docs-match-behaviour` (nit) — **Pass 3 finding 7 was still open: the release date `2026-12-05`.** Fixed: the
   CHANGELOG heading, the README's dated map and the design say `2026-12-06`. If the merge is on a later day, the heading
   and the map move with it.
4. `docs-match-behaviour` (nit) — **The 4.1.0 section's headings ("what the 4.1.0 review's … pass found") and P-ids cite
   review passes a tenant cannot see.** Open, the owner's call. (Corrected in Pass 5: earlier
   sections do use review-pass headings, such as `CHANGELOG.md:1499`, `:1594` and `:3121`, so the 4.1.0 wording follows
   the changelog's existing style rather than starting one.)

## Pass 5 — findings: 3

An independent read-only review (fresh session, Opus 5.5, against the design, the levers and the code), on `78f8a89`
plus Pass 4's fixes, uncommitted. Held: the versions; the 4.1.x row and its mirror (byte-identical); the dates (all
`2026-12-06`); the lockout paragraph against the code; `HumanDecision.request_record_id`; Pass 4's fixes 1–3; the Gates
line; the Sign-off's structure per Step 4. Each finding was checked in the files:

1. `docs-match-behaviour`, `runnable-docs` — **The manual's prerequisites table (`docs/UserManual.md:1310`) still says
   "Node.js 20+ | Ops Portal, In-App Widget".** The portal needs 22.6 or later (`--experimental-strip-types` in
   `portal/package.json`; `node:22-alpine`), so a Node 20 host passes the check and `npm run db:migrate` then fails. The
   widget does run on 20 (`self-test.yml` `node-version: "20"`). Pass 3 finding 2 fixed the row and missed this sibling.
   Fixed: the table has two rows, Node.js 22.6+ for the Ops Portal and Node.js 20+ for the In-App Widget. Siblings: the
   search left out `CHANGELOG.md` and so missed its 4.1.0 section (Pass 6 finding 1).
2. `docs-match-behaviour` — **Pass 4 finding 4's reason is false.** Earlier sections do use review-pass headings
   (`CHANGELOG.md:1499`, `:1594`, `:3121`, `:3195`, `:3267`). Fixed: Pass 4 finding 4 says so; it stays open, the owner's
   call.
3. `gate-integrity` (minor) — **"Levers reviewed" lists two levers**, while Passes 4 and 5 judged findings under
   `runnable-docs` and `gate-integrity` too. Fixed: "Levers reviewed" and "Manual-only levers" name all four.

## Pass 6 — findings: 2

An independent read-only review (fresh session, Opus 5.5), on `78f8a89` plus the fixes of Passes 4 and 5, uncommitted.
Held: the versions; the row and its mirror; the dates; the lockout paragraph against the code; the manual's Node split
against `self-test.yml`; `HumanDecision.request_record_id`; the Pass 4 and 5 fixes; the `trace_graph.json` diff.

1. `docs-match-behaviour`, `runnable-docs` — **The 4.1.0 section still said "Node 20.9 or later"** (`CHANGELOG.md:227`,
   "Changed — dependencies"), against the row, the manual and the code. Pass 5's sibling search left out the CHANGELOG.
   Fixed: Node 22.6 or later, with the reason.
2. `gate-integrity` — **"Defect kind and siblings checked" said "n/a — no defect fixed in this PR"**, which is false
   after Passes 3–5, and it lacked the "what the fix does NOT cover" clause. Fixed: the line names the kind, every
   sibling and what nothing enforces. Also the Gates line now says what CI will see.

## Pass 7 — findings: 1

An independent read-only review (fresh session, Opus 5.5), on `78f8a89` plus the fixes of Passes 4–6, uncommitted.
Held: the versions; the row and its mirror, and the row against the code (CSP, `app_commit`, `process-gate compliance`,
the lock files); the dates; Node across the whole tree, case-insensitive, CHANGELOG included; the lockout paragraph; the
profile contract; every Pass 4–6 fix and the line numbers it cites; `trace_graph.json`; the Gates line's claims.

1. `backlog-discipline`, `gate-integrity` (minor) — **The gap that "Defect kind and siblings checked" declares (nothing
   holds the documents' Node minimum to `portal/package.json` or the Dockerfile) is filed nowhere.**
   `docs/validation-checklist.md:256-258` says a declared gap is filed with the trigger that brings someone back to it,
   and this defect came back three times (Passes 3, 5, 6). Fixed: filed as `NODE-1` in `docs/PRODUCT_BACKLOG.md`
   ("Later: confirmed gaps"), with the fix and its trigger; the Sign-off line cites it.

## Pass 8 — findings: 2

An independent read-only review (fresh session, Opus 5.5), on `78f8a89` plus the fixes of Passes 4–7, uncommitted.
Held: the versions; the row and its mirror against the code; the lockout paragraph; the profile contract; Node across
the whole tree; every statement in `NODE-1`; the dates; the Pass 4–7 fixes; `trace_graph.json`.

1. `docs-match-behaviour`, `grep-for-siblings` — **The release removed `## [Unreleased]` from `CHANGELOG.md`** (the
   first heading is `[4.1.0]`, line 90). `v4.0.0` and `v4.0.1` each kept an empty one above the release, as the 2.x
   release designs say, and `docs/PRODUCT_BACKLOG.md:97` and the 4.2.0 design
   (`.agent-rfc/designs/invariants-not-instances.md`) point the next change at it. No script parses it. Fixed: an empty
   `## [Unreleased]` above `## [4.1.0]`, as in `v4.0.1`.
2. `gate-integrity` (minor) — **"Levers reviewed" and "Manual-only levers" leave out `backlog-discipline`**, the lever
   Pass 7's finding was judged under. Same kind as Pass 5 finding 3. Fixed: both lines name it, and "Levers reviewed"
   names `grep-for-siblings` too, which Passes 6–8 used.

## Pass 9 — findings: 1

An independent read-only review (fresh session, Opus 5.5), on `78f8a89` plus the fixes of Passes 4–8, uncommitted.
Held: the versions; the CHANGELOG's shape against `v4.0.1`; the dates; Node across the tree; the lockout paragraph;
the profile contract; every line number the record cites; `NODE-1`; the Pass 4–8 fixes; `trace_graph.json`.

1. `docs-match-behaviour`, `grep-for-siblings` — **The 4.1.x row's "Min LangGraph" says `0.2`** (`CHANGELOG.md:30`,
   mirror `docs/DESIGN.md:2276`). The release raises it: `requirements-pipeline.txt` (new in 4.1.0; at `v4.0.1`
   `requirements.txt` had `langgraph>=0.2,<1.0`) declares `langgraph>=1.2,<2.0`, the lock pins `1.2.20`, and the 4.1.0
   section says "to 1.x". Siblings still saying 0.2: `docs/DESIGN.md:333`, `:1723`; `scripts/multi_agent_system.py:2`,
   `:16`, `:464` (an error message telling the user to `pip install 'langgraph>=0.2'`, outside the hashed lock);
   `scripts/verify_system.py:39` (a comment). The `scripts/` siblings are gated and outside this design's scope.
   Fixed, on the owner's choice (2026-12-06) to fix the scripts in this PR: the design's scope gains the two scripts
   and a test. The row and its mirror say 1.2 and name the floor in their text; `docs/DESIGN.md:333` and `:1723` say 1.2;
   the docstring and the comment say 1.2 and name the lock; `build_graph`'s `ImportError` names `langgraph>=1.2,<2.0`
   and `pip install --require-hashes -r` the lock's absolute path. `scripts/test/test_multi_agent_system_guard.py`
   parses `requirements-pipeline.txt` and holds the message to it; with the old message restored it fails. The 4.1.0
   section's dependencies bullet says so. `NODE-1` now covers the LangGraph minimum too. Older matrix rows keep 0.2:
   that was their floor.

## Pass 10 — findings: 3

An independent read-only review (fresh session, Opus 5.5), on `78f8a89` plus the fixes of Passes 4–9, uncommitted.
Held: the versions; the dates; the row and its mirror; the LangGraph floor in every place that names it, against
`requirements-pipeline.txt` and its lock; the new test (it parses the file and can fail); the lockout paragraph; the
Node rows; the contract; `NODE-1`; the pass list; the KG counts; the record's account of the one full-suite failure.

1. `supply-chain-is-pinned`, `grep-for-siblings` — **Another install outside the lock, in the same file.**
   `_get_checkpointer`'s `RuntimeError` (`scripts/multi_agent_system.py:430`) says `pip install
   langgraph-checkpoint-postgres`, and the manual's two "production runtime extras" blocks (`docs/UserManual.md:1329`,
   `:1618`) install it with no pin. `v4.0.1` pinned it in `requirements.lock` (2.0.25); 4.1.0 pins it only in
   `requirements-pipeline.lock` (3.2.0), so those commands are now the only route the documents give, and they take
   the latest unhashed release. The sibling search followed the strings, not the kind. The two manual blocks also
   install `psycopg2-binary redis temporalio cryptography` unpinned, as they did in `v4.0.1`. Fixed, on the owner's
   choice (2026-12-07) to cover all five packages: both blocks run `pip install --require-hashes -r` on
   `requirements.lock` and `requirements-pipeline.lock`, as the installer does; `_get_checkpointer`'s error names
   `langgraph-checkpoint-postgres>=3.2,<4.0` and the same command as `build_graph`'s (`PIPELINE_INSTALL`). Following
   the kind turned up two more: `pyproject.toml`'s `hitl` and `all` extras still allowed only `cryptography>=42.0,<44.0`
   against `>=50.0,<51.0` in `requirements.txt` and `agentsmith/requirements-runtime.txt`, so a tenant's install could
   get only versions CI never ran (fixed: the extras match, the row says so, and
   `scripts/test/test_dependency_ranges_agree.py` holds the three files to one range per package); and eleven bare
   `pip install temporalio` lines in `agentsmith/workflows/base_workflow.py`, the reference example and the manual,
   all present at `v4.0.1` (filed as `PIN-1`).
2. `gate-integrity`, `docs-match-behaviour` — **"Fixtures re-pinned" and P14 misstate the fixture diffs.**
   `trace_graph.json` also gains the new test's node, an `exercises` and an `imports` edge, and its test count;
   `knowledge_graph.json` gains only the test's node and an `IMPORTS` edge, not the design's node. The changes are
   right; the statements are not. Fixed: "Fixtures re-pinned" and the design's P14 say what each fixture gains.
3. `runnable-docs` (low) — **The lock path in `build_graph`'s message is unquoted**, so the printed command fails for a
   checkout path with a space. The test pins the unquoted form. Fixed: `shlex.quote`; the test loads a copy of the
   module from a folder named `a checkout` and splits the printed command.

## Pass 11 — findings: 3

An independent read-only review (fresh session, Opus 5.5), on `78f8a89` plus the fixes of Passes 4–10, uncommitted.
Held: the range test (14 shared packages, so it cannot pass with nothing to compare; it parses extras, markers and `_`
as `-`); the guard tests (they can fail, the spaced-path one included); both manual blocks run as printed from the root;
the fixture diffs against "Fixtures re-pinned"; the KG query; versions, row and mirror, dates, lockout, Node.

1. `grep-for-siblings`, `supply-chain-is-pinned` — **`scripts/verify_system.py:142` prints `pip install {pkg}`** for a
   missing package: `pip install langgraph` (no floor, outside the lock), and `pip install phoenix` and
   `pip install opentelemetry`, which are not the distributions' names (`arize-phoenix`, `opentelemetry-sdk`). The file
   is in this design's scope; the Sign-off's search matched literal strings and missed the f-string. Fixed:
   `install_hint` names the distribution and the hashed lock that pins it (quoted; the pipeline's for LangGraph; the
   lock's name when this install does not hold it), and names Phoenix as a server;
   `scripts/test/test_verify_system_install_hints.py` reads the locks. Following it: the doctor's hard `phoenix` import
   fails every correct install, as at `v4.0.1` — filed as `DOCTOR-1`.
2. `gate-integrity`, `docs-match-behaviour` — **Sign-off Groups 1, 2 and 10, `NODE-1`, and "Levers reviewed" describe
   the tree as of Pass 9**: one pinned message, not two and `PIPELINE_INSTALL`; no range test; and the levers Pass 10
   relied on (`supply-chain-is-pinned`, `pin-unremovable-duplicates`) are not listed. Fixed: each field now describes
   the tree as of Pass 11.
3. `backlog-discipline`, `grep-for-siblings` — **More installs outside the locks, all present at `v4.0.1`, not filed**:
   `.github/workflows/eval-security.yml:37` (pytest, pytest-asyncio, pyyaml, pydantic, jsonschema unpinned),
   `scripts/local_knowledge_graph.py:68` (`pip install 'networkx>=3.0'`, no upper bound), `.github/workflows/self-test.yml:93`
   (a bare install after the hashed one). `PIN-1` covers only temporalio. Fixed, on the owner's call (2026-12-07) to
   file what predates 4.1.0: `PIN-1` lists every one, found by a search for `pip install` in `*.py`, `*.md`, `*.sh`,
   `*.yml` and `*.yaml`, each checked against `v4.0.1`, with what was considered and left.

## Pass 12 — findings: 3

An independent read-only review (fresh session, Opus 5.5), on `78f8a89` plus the fixes of Passes 4–11, uncommitted,
under the owner's scope rule (2026-12-07): a defect unchanged since `v4.0.1` and filed is not a finding. Held: the
versions; the row and mirror; LangGraph and `cryptography` ranges across docs, `pyproject.toml`, requirements and
locks; the lockout paragraph; Node; `DOCTOR-1` and `PIN-1` against the search (one addendum: the unpinned
`pip install --upgrade pip` in `.github/actions/install-python-deps/action.yml:21`, neither listed nor considered).

1. `runnable-docs`, `test-the-contract` — **`install_hint` prints a bare `pip install`, which installs into the wrong
   interpreter.** `agentsmith doctor` runs the check under `sys.executable` (`agentsmith/cli.py:1618`), the framework's
   venv, whose `pip` is not on `PATH`, and a `uv venv` has no pip at all; so the printed command installs elsewhere and
   the import still fails. The test pins the wording, not that the command fixes the interpreter that ran the check.
   Fixed: `scripts/_shared.py`'s `lock_install` is the one command both scripts print — `uv pip install --python
   <sys.executable>` when uv is on PATH, else `<sys.executable> -m pip install`, with `--require-hashes -r` and the
   lock, both paths quoted. `scripts/test/test_lock_install.py` splits it as a shell would, in both forms and with
   spaces in both paths; the hint and guard tests require their messages to print it.
2. `grep-for-siblings`, `runnable-docs` — **`PIPELINE_INSTALL` prints the absolute path of a lock the installed
   framework does not hold** (`install-ai-stack.sh` copies `scripts/` but not `requirements-pipeline.lock`), the guard
   `install_hint` has; and the same bare `pip`. Fixed by the same helper: when this tree does not hold the lock, it
   names the lock and "from the root of an AgentSmith checkout". Pass 10's `test_dependency_ranges_agree.py`, found
   while here to repeat `scripts/test/test_requirement_ranges.py`'s job with a weaker parser, is folded into that file
   (`search-before-writing`), which compares parsed specifiers.
3. `docs-match-behaviour` (low) — **`requirements.txt:65`'s comment for the removed `langgraph-checkpoint-postgres`
   now heads the `cryptography` line**, and the `# ── Agent frameworks` header at `:19` heads nothing. Fixed: the orphan
   is gone, and the header says the agent frameworks moved, with the checkpointer. The addendum is listed in `PIN-1`.

## Pass 13 — findings: 3

An independent read-only review (fresh session, Opus 5.5), on `78f8a89` plus the fixes of Passes 4–12, uncommitted,
under the owner's scope rule. Held: `lock_install` for a checkout and an installed framework; the four new or changed
tests (each can fail); the deleted test file is mentioned only in this record's history; both fixtures against the
Fixtures line and P14; the KG query line; versions, dates, ranges, row and mirror, Node, lockout; `NODE-1`, `PIN-1`,
`DOCTOR-1`; every Pass 4–12 disposition.

1. `docs-match-behaviour`, `runnable-docs` (low) — **The 4.1.0 dependencies bullet (`CHANGELOG.md:230`) said the doctor
   prints a command for every missing package, and that the command carries the lock's path**; Phoenix gets no
   command, and an installed framework gets the pipeline lock's name. Fixed: the bullet says both.
2. `gate-integrity` (low) — **"Levers reviewed" omitted `search-before-writing` and `test-that-cannot-fail`**, which
   Group 1 and the range test rely on. Fixed.
3. `docs-match-behaviour`, `gate-integrity` (low) — **The design's P3 and "Performance measured" called the code edits
   text-only**; the tree adds `lock_install`, `install_hint`, `PIPELINE_INSTALL` and two imports. Both n/a conclusions
   hold; the reasons are corrected.

## Pass 14 — findings: 2

An independent read-only review (fresh session, Opus 5.5), on `78f8a89` plus the fixes of Passes 4–13, uncommitted,
under the owner's scope rule. Held: versions, dates, row and mirror, ranges; both locks install together (20 shared
packages, none at two versions); Node; lockout; the contract; every test can fail; both fixtures against the Fixtures
line and P14; `PIN-1` and `DOCTOR-1`; the 18 changed files; every Pass 4–13 disposition.

1. `runnable-docs`, `docs-match-behaviour` — **The checkpointer's message names a command that cannot fix one of its
   causes.** `_get_checkpointer` (`scripts/multi_agent_system.py:429`) catches `from psycopg import Connection` with
   the checkpointer's import; `requirements-pipeline.lock` pins the pure-Python `psycopg==3.3.8`, which raises
   `ImportError` ("no pq wrapper available") on a machine without libpq. The message then says to install the lock,
   which is already installed. The unbundled psycopg is as old as `v4.0.1`; the message that names the wrong fix is
   this release's. Fixed: psycopg is imported first, and its "no pq wrapper" error gets its own message (libpq is
   missing; reinstalling will not fix it; psycopg's install guide), held by a new guard test that fails without the
   branch. The manual's two blocks say the checkpointer needs libpq. Bundling a binary psycopg changes a dependency:
   filed as `PG-1`.
2. `docs-match-behaviour`, `gate-integrity` — **The design's Approach still describes Pass 9 and 11 code**: "the
   scripts change text only", and `build_graph`'s error and `install_hint` printing `pip install --require-hashes`
   (`.agent-rfc/designs/release-4-1-0.md:45`, `:60`). Pass 13's fix for the same claim missed these. Fixed: the Pass 9,
   10 and 11 bullets name `lock_install` as the command since Pass 12; a search of the design for "text only" and
   `pip install --require-hashes` finds no other.

## Pass 15 — findings: 3

An independent read-only review (fresh session, Opus 5.5), on `78f8a89` plus the fixes of Passes 4–14, uncommitted,
under the owner's scope rule. Held: versions, dates, row and mirror, ranges, Node, lockout, the contract; psycopg's
default libpq failure is raised by `import psycopg`, before the checkpointer's import, so it cannot be hidden; the libpq
test reaches the real `except`; both fixtures; `NODE-1`, `PIN-1`, `DOCTOR-1`; every Pass 4–14 disposition.

1. `test-the-contract`, `test-that-cannot-fail` (low) — **The checkpointer-missing test never stubbed psycopg**, so in
   CI (no psycopg) it passed on "No module named 'psycopg'" without reaching the checkpointer's import, and on a machine
   with the pipeline lock and no libpq it would take the libpq branch and fail. Fixed: the test gives psycopg a working
   stub, so the checkpointer's import is the one that fails.
2. `screens-tell-the-truth`, `docs-match-behaviour` (low) — **The libpq branch matched only "pq wrapper"**; with
   `PSYCOPG_IMPL` set, psycopg 3 raises "couldn't import requested psycopg '…' implementation: libpq library not found"
   (`psycopg/pq/__init__.py`, read from the local uv cache), which got the install command. Fixed: the branch also
   matches "libpq", and the libpq test runs both wordings.
3. `backlog-discipline` (low) — **`PG-1` said the pipeline lock pinned psycopg 3.3.5 at `v4.0.1`**; there was no
   pipeline lock then, and psycopg 3.3.5 was in `requirements.lock`, which every install got. Fixed: the row says so.

## Pass 16 — findings: 2

An independent read-only review (fresh session, Opus 5.5), on `78f8a89` plus the fixes of Passes 4–15, uncommitted,
under the owner's scope rule. Held: the libpq branch against psycopg's `pq/__init__.py` and `_pq_ctypes.py` (both
wordings name libpq); the guard tests reach the real `except` and can fail; `lock_install`, `install_hint` and the
CHANGELOG bullet; `PG-1`, `PIN-1`, `DOCTOR-1`, `NODE-1`; versions, dates, row and mirror, ranges, Node, lockout, the
contract; both fixtures; the KG query; the Gates line's count. Nothing in the code, tests, documents or fixtures.

1. `gate-integrity`, `docs-match-behaviour` (low) — **"Mutation-checked" said removing the libpq branch fails 1 test**;
   since Pass 15 parametrized that test over both wordings it fails 2 (run again: 2 failed). "Tests added" dated the
   guard test to Pass 14, and Group 2 left out its libpq message. Fixed.
2. `gate-integrity` (low) — **"Levers reviewed" and "Manual-only levers" omitted `screens-tell-the-truth`**, the lever
   Pass 15 finding 2 was judged under. Fixed.

## Pass 17 — findings: 2

An independent read-only review (fresh session, Opus 5.5), on `78f8a89` plus the fixes of Passes 4–16, uncommitted,
under the owner's scope rule. Held: versions, dates, row and mirror, ranges (recomputed), lockout, Node, the contract;
`NODE-1`, `PIN-1`, `PG-1`, `DOCTOR-1`; `lock_install`, both pipeline messages, `install_hint`; every new test reaches
its code and can fail; both fixtures; the 18 files; every lever cited in Passes 1–16 is in "Levers reviewed".

1. `gate-integrity` (low) — **No Gates line records the trace-graph check after Pass 16 moved the fixture**, and every
   pass's own record changes it again. Fixed: the closing Gates line states the check that follows each record change
   (rebuild, then `trace_graph.py --check` against the index with every change added), which the commit gate and CI
   repeat on the commit.
2. `screens-tell-the-truth`, `runnable-docs` (low) — **With `PSYCOPG_IMPL` naming a build that is not installed**
   (`binary`, `c`), psycopg's error names neither "pq wrapper" nor "libpq", so it got the checkpointer's install
   command, which cannot help. Fixed by the class, not the wording: psycopg is imported on its own; only
   `ImportError.name == "psycopg"` (not installed) gets the install command, and any other psycopg failure gets a message
   that it is installed but could not load, naming libpq and `PSYCOPG_IMPL` and quoting psycopg. Tests cover three
   wordings and psycopg missing; making every failure get the install command fails 3, and sending a missing psycopg
   to the load message fails 1.

## Pass 18 — findings: 0

An independent read-only review (fresh session, Opus 5.5), on `78f8a89` plus the fixes of Passes 4–17, uncommitted,
under the owner's scope rule. Checked and held:

- `_get_checkpointer` against psycopg's import code (`psycopg/pq/__init__.py`, `import_from_libpq`): psycopg not
  installed, or `None` in `sys.modules`, raises with `.name == "psycopg"` and gets the install command; libpq missing,
  `PSYCOPG_IMPL` naming a missing or unknown build, raise a plain `ImportError` (`.name` is `None`) and get the "installed
  but could not load" message, which quotes psycopg and names a fix that can work; a failing checkpointer import gets
  the install command. A missing dependency of psycopg (`typing_extensions` before Python 3.13) would get the load
  message, but cannot be reached: `_get_checkpointer`'s one caller needs LangGraph, which needs `typing_extensions`.
- The guard tests reach the real `except`, assert on the message, and match the recorded mutation counts.
- Every claim about the scripts in the CHANGELOG bullet, the design, the manual's two blocks and `PG-1`, `NODE-1`,
  `PIN-1`, `DOCTOR-1`; no other `pip install langgraph` or `pip install psycopg` outside the record; the two locks pin
  no shared package at two versions.
- Every record field, Groups 1–10 to the KG query and both levers lines; the 18 files; the knowledge-graph diff.
- Versions; dates (2026-12-09); the LangGraph and `cryptography` ranges; the row and its mirror; the lockout paragraph;
  Node; the `HumanDecision.request_record_id` contract.
- The Sign-off block is complete per `docs/validation-checklist.md` Step 4.

(The CHANGELOG line numbers cited in Passes 4–6 are as of Pass 8's fix, after the restored `## [Unreleased]` moved
them down by 2.)

## Pass 19 — findings: 1

From CI on `4ccbe7e` (PR #129, Python runtime behaviour tests): the commit's own change, which the local runs could not see.

1. `gate-integrity`, `search-before-writing` (medium) — **`test_lock_install.py` hand-rolled a script loader.**
   `test_paths_with_spaces_survive_the_shell` loaded a copy of `_shared.py` through `importlib.util.spec_from_file_location`;
   `scripts/test/test_security_registry.py::test_scripts_has_exactly_one_script_loader` allows that call only in
   `_shared.py`. Every local full-suite run passed that test because it lists files with `git ls-files`, and the new test
   was untracked until the commit: the same blind spot as the trace-graph test, which the record had put down to that
   cause without asking what else it hid. Fixed: the test patches `_shared.__file__` (which `lock_install` reads when
   called) and `sys.executable` to paths with spaces, so no second loader exists. Removing `shlex.quote` from the lock
   path fails it, as does removing it from the interpreter. The suite now runs with every change staged.

## Pass 20 — findings: 0

A read of the Pass 19 diff (this session, Opus 5.5; the change is one test and Markdown): the test still reaches the real
`lock_install` from a path with spaces, and the lock exists there, so the quoted-path branch runs, not the bare-name
one. `git grep spec_from_file_location -- scripts` finds only `_shared.py` and the registry test, which names it in a
docstring and a string and does not call it. Of the tests that list tracked files, the two the untracked runs hid
(the registry and trace-graph tests) both pass with every change staged.

## Pass 21 — findings: 0

A check of this design against `.agent-rfc/designs/dep-1-orjson.md`, which edits `scripts/multi_agent_system.py`
in this design's scope. The only change is the checkpointer floor in `_get_checkpointer`'s error (`>=3.2,<4.0` to
`>=3.3,<4.0`), following `requirements-pipeline.txt`. `scripts/test/test_multi_agent_system_guard.py` holds the message
to that file and passes. The install command still comes from `_shared.lock_install`, unchanged. Nothing here needs a
change. The `KG query:` line below names that change's scope, as the commit gate requires; it was `kg:00ead35a0264`.


## Pass 22 — findings: 0

A check of this design against `.agent-rfc/designs/fresh-install-says-what-it-needs.md`, which changes
`install-ai-stack.sh`, `scripts/verify_system.py` and `scripts/test/test_verify_system_install_hints.py`. Pass 12 here
made doctor's LangGraph hint name `requirements-pipeline.lock` "from the root of an AgentSmith checkout" when the
install did not hold it. The installer now copies that lock beside `requirements.lock`, so in an install the hint is a
path that exists (`_shared.lock_install` is unchanged; `test_lock_install.py` passes). Pass 11's Phoenix hint ("a
server, not a package") goes with the check it explained: doctor no longer requires `phoenix` at all, and the hints
test now covers every required package with no exemption. `scripts/check_release_install.sh` checks the lock is
installed and that `agentsmith doctor` passes on the fresh install; run on assets built from the staged tree, it
passed. The `KG query:` line below names this change's scope, as the commit gate requires; it was `kg:4074d38eb7b3`.

## Sign-off

Group 1 · DRY & shared code — [x] checked — the install command both scripts print is one helper (`scripts/_shared.py`'s `lock_install`); each pipeline message's range repeats `requirements-pipeline.txt`'s, and the worker image and the extras repeat `requirements.txt`'s ranges, copies that cannot be removed: `test_multi_agent_system_guard.py` and `test_requirement_ranges.py` parse the other side and pin them (`pin-unremovable-duplicates`); a range test written in Pass 10 is folded into `test_requirement_ranges.py`, which already did that job (`search-before-writing`); `verify_system.py`'s hints are checked against the locks themselves.
Group 2 · Quality / safety — [x] checked — `scripts/test/test_version_consistency.py` and `test_release_install.py` hold the versions and the install path; `test_lock_install.py` (the command names this interpreter and the quoted lock, or the lock's name), `test_multi_agent_system_guard.py` (both pipeline messages, a missing psycopg, and an installed psycopg that cannot load), `test_requirement_ranges.py` (the worker image and the extras) and `test_verify_system_install_hints.py` hold what this release changed; the full suite runs are in the Gates lines below.
Group 3 · Architecture / hygiene — [x] checked — no package added, no lock or structural change; one published range moves (`cryptography` in the `hitl` and `all` extras, to the lock's range, Pass 10); the row's "Min LangGraph" now states the floor 4.1.0 already ships (Pass 9).
Group 4 · Process — [x] checked — design before the bump; CHANGELOG section and matrix row; the manual's paragraph; the design and review records in this commit; fixtures rebuilt for this design only.
Group 5 · Intuitive UI — [x] n/a — the manual and README wording only; no screen or control changed.
Group 6 · Signal integrity — [x] gap: the README's pinned setup step (`setup-agentsmith@v4.1.0`) fails as printed until the tag `v4.1.0` is pushed. The tag follows the merge on the owner's go-ahead (Pass 2); the gap closes when it is pushed, and `check_release_install.sh` in `release.yml` runs on that tag. The rest of the group was checked: the README's dated map states 4.0.1 as the latest release and 4.1.0 as in its release PR, not cut; the matrix row says no released version changes and names the profile contract.
Group 7 · Auth & session integrity — [x] checked — the manual's lockout paragraph states the limit the code has, and says SSO is the answer on the internet.
Group 8 · Security engineering — [x] checked — the pipeline's two errors and `agentsmith doctor`'s hints print a hashed install into the interpreter that ran them, and the manual's two "production runtime extras" blocks install from the hashed locks, not unpinned packages (`supply-chain-is-pinned`); the `hitl` extra no longer allows a `cryptography` older than the lock's; installs of the same kind that predate 4.1.0 are `PIN-1`; the lockout wording is the documented limit, not a change to it.
Group 9 · Regulation & compliance — [x] checked — independent review item 1 (a MINOR that breaks `HumanDecision.request_record_id`) is withdrawn: the profile and the field first ship in 4.1.0, and no 4.0.x release had them. The rule is the profile's contract for every 4.1.x release (UserManual "Contract for every 4.1.x release"; CHANGELOG 4.1.x row).
Group 10 · Code optimisation — [x] n/a — the code edits are messages and their helpers (`lock_install`, `PIPELINE_INSTALL`, `install_hint`), a docstring, comments and two extras' ranges; no path that grows with use.

Tests added: `scripts/test/test_lock_install.py` (Pass 12), `scripts/test/test_multi_agent_system_guard.py` (Passes 9–17: both pipeline messages, held to `requirements-pipeline.txt` and to `lock_install`, with psycopg stubbed so the checkpointer's import is the one that fails; a missing psycopg; and an installed psycopg that cannot load, over three wordings), `scripts/test/test_verify_system_install_hints.py` (Passes 11–12); `scripts/test/test_requirement_ranges.py` extended to the worker image and the extras (Pass 10, folded in at Pass 12); the existing version and release tests cover the rest.
Mutation-checked: yes, by hand — each fails its test when restored or broken: the old `build_graph` message, the old checkpointer message, the old `hitl` range in `pyproject.toml`, `verify_system.py` without `opentelemetry`'s distribution or with LangGraph sent to the framework lock; and in `lock_install`, a bare `pip` (2 failed), the lock's path printed when the tree lacks it (1 failed), an unquoted interpreter (1 failed), `PIPELINE_INSTALL` bypassing the helper (2 failed), every psycopg failure sent to the install command (3 failed), a missing psycopg sent to the load message (1 failed); with the fixes, all pass. `scripts/mutation_check.py`'s curated set covers none of these files.
Defect kind and siblings checked: a stale minimum copied across release text and, from Pass 10, an install or a range outside the lock, or (Pass 12) into an interpreter other than the one that needs it, or (Pass 14) a command that cannot fix the failure it answers — the pipeline's two errors, the manual's two \"production runtime extras\" blocks, `pyproject.toml`'s `hitl`/`all` `cryptography`, siblings searched for `pip install <package>` across `*.py`, `*.md`, `*.sh` and `*.yml` and for every package `pyproject.toml`, `requirements.txt` and `agentsmith/requirements-runtime.txt` share (every older install of the kind is `PIN-1`, `verify_system.py`'s f-string included after Pass 11 found it). The stale minimum: — Node: the 4.1.x row (Pass 3), the manual's prerequisites table (Pass 5), the 4.1.0 section's dependencies bullet (Pass 6); LangGraph: the row's "Min LangGraph", `docs/DESIGN.md:333` and `:1723`, and three strings in `scripts/` (Pass 9), siblings searched across `*.py`, `*.md`, `*.txt`, `*.toml` and `*.yml` for `langgraph>=0.2` and `LangGraph ≥0.2`, older matrix rows left at their own floor. Siblings: every Markdown, workflow, JSON and Dockerfile in the tree, `CHANGELOG.md` included, searched for `20.9`, `Node 20`, `Node.js 20` and `node:20`. The rest are right as they stand: the widget's Node 20+ row, the Dockerfile and `self-test.yml` comments saying why Node 22, and `.agent-rfc/designs/invariants-not-instances.md:209`, the record of an earlier change. (What the fix does NOT cover: nothing enforces it. No test holds the documents' Node minimum to `portal/package.json` or the Dockerfile, and `portal/package.json` declares no `engines`, so the next bump can go stale the same way. Filed as `NODE-1` in `docs/PRODUCT_BACKLOG.md`, triggered by the next change to the portal's Node version, its base image or the pipeline's LangGraph floor. Nor does it cover the installs of the same kind that predate 4.1.0, or a test that finds them: `PIN-1`; nor the doctor's hard `phoenix` import: `DOCTOR-1`; nor a psycopg that needs no libpq: `PG-1`.)
Reproduced before fixing: yes — the guard tests fail against the old messages, the range test against the old `hitl` extra, the hint tests against `pip install {module}`, `test_lock_install.py` against a bare `pip`, and the libpq test against the single `except` that sent every import failure to the install command.
Performance measured: n/a — the code edits build missing-package messages, on the path where an import has already failed; no path that grows with use.
Security gates: `ruff check .` (0.15.20, as `requirements-lint.txt` pins) passes; `py_compile` on the changed Python files; mypy n/a (its scope is `agentsmith/`, unchanged).
Compliance evidence: the profile contract is stated in the manual and the 4.1.x row (Group 9); no released version changes.
Manual-only levers: `docs-match-behaviour`, `two-owners-two-cadences` and `runnable-docs` checked by reading the code against the manual, the matrix row, the README and `release.yml`; `gate-integrity` by reading each Sign-off claim against the Gates line; `backlog-discipline` by finding each declared gap's backlog row or closing trigger (`NODE-1`, `PIN-1`, `DOCTOR-1`, `PG-1`; the Group 6 tag); `supply-chain-is-pinned` by searching every `pip install` and checking each against the locks; `screens-tell-the-truth` by reading each missing-package message against what psycopg, pip and uv actually do.
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json` gains the three new tests' file nodes (`test_multi_agent_system_guard.py`, `test_verify_system_install_hints.py`, `test_lock_install.py`) and their five `IMPORTS` edges, and the nodes of `scripts/_shared.py` (`lock_install`), `scripts/verify_system.py` (`install_hint`) and `scripts/test/test_requirement_ranges.py` (its new test) take their new symbols and times; every other node keeps its timestamps from `78f8a89`. `.agent-rfc/fixtures/trace_graph.json` changes for this design's node (scope, review passes), those files' nodes and their `exercises`/`imports` edges, and the counts they move. `agentsmith gate kg check` passes on it, comparing 488 files, 310 guardrails and 1257 edges; that command rewrites every node's `last_modified` from this checkout's file times when it runs, so the fixture was restored after each run.

Gates run on the staged tree: `scripts/test/test_version_consistency.py`, `scripts/test/test_release_install.py`,
`test_design_tree_drift.py`, `test_private_names.py`, `test_agpl_compliance.py`, `test_framework_sync.py` (71 passed);
the full suite (`python3 -m pytest`, serial): 3553 passed, 22 skipped, 1 failed — `test_trace_graph.py::test_the_committed_graph_is_what_the_tree_builds`, because the committed trace graph lacked this review's node. Fixed by rebuilding `.agent-rfc/fixtures/trace_graph.json`; that test and `scripts/trace_graph.py --check` pass after it. `agentsmith gate kg check`; `scripts/trace_graph.py --check`.
After Pass 4, on the final tree (its fixes and the rebuilt `trace_graph.json`), the full suite again (`python -m pytest -q`,
serial, Python 3.14.6, 2026-12-06): 3554 passed, 22 skipped, 0 failed (23 min 16 s).
After Pass 5's fixes (Markdown only: the manual's Node rows and this record), every test that reads
`docs/UserManual.md` (10 files): 226 passed, 2 skipped; `test_trace_graph.py`, `test_version_consistency.py`,
`test_design_tree_drift.py`: 22 passed; `scripts/trace_graph.py --check` passes.
After Pass 6's fixes (Markdown only: the CHANGELOG's Node line and this record), every test that reads `CHANGELOG.md`
or `docs/UserManual.md`, with `test_trace_graph.py` and `test_design_tree_drift.py` (25 files): 477 passed, 2 skipped;
`scripts/trace_graph.py --check` passes. What CI will see: this working tree once committed. The tree has no untracked
files, and every change since the full-suite run is Markdown, besides `trace_graph.json`, which the tests above check.
After Pass 7's fix (Markdown only: `docs/PRODUCT_BACKLOG.md` and this record), every test that reads the backlog (5
files): 76 passed; `scripts/trace_graph.py --check` passes.
After Pass 8's fixes (Markdown only: the restored `## [Unreleased]`, the design's CHANGELOG line, this record),
every test that reads `CHANGELOG.md`, `docs/UserManual.md` or `docs/PRODUCT_BACKLOG.md`, with `test_trace_graph.py`,
`test_design_tree_drift.py` and `test_process_gate.py` (27 files): 505 passed, 2 skipped; `scripts/trace_graph.py --check`
passes.
After Pass 9's fixes (two scripts, a new test, Markdown, both fixtures), the full suite (`python -m pytest -q`, serial,
Python 3.14.6, 2026-12-06): 3554 passed, 22 skipped, 1 failed (19 min 9 s). The failure,
`test_trace_graph.py::test_the_committed_graph_is_what_the_tree_builds`, asserts `trace_graph.py --check`, which
reads the files git tracks; `scripts/test/test_multi_agent_system_guard.py` was untracked here, and the fixture is built
as CI will see it, with that file tracked. Against a copy of the index with every change added, `scripts/trace_graph.py
--check` passes and `agentsmith gate kg check` passes (486 files, 310 guardrails, 1253 edges). The test file itself
was not run with that index: `GIT_INDEX_FILE` leaks into tests that build their own repositories. `ruff check .`
(0.15.20) passes.
After Pass 10's fixes (`scripts/multi_agent_system.py`, `pyproject.toml`'s two extras, two tests, Markdown, both
fixtures), the full suite (`python -m pytest -q`, serial, Python 3.14.6, 2026-12-07): 3558 passed, 22 skipped, 1 failed
(15 min 42 s): the same `test_the_committed_graph_is_what_the_tree_builds`, for the same reason (the two new tests are
untracked here; the fixture is built with them tracked). Against a copy of the index with every change added,
`scripts/trace_graph.py --check` passes and `agentsmith gate kg check` passes (487 files, 310 guardrails, 1253 edges);
`ruff check .` passes.
After Pass 11's fixes (`scripts/verify_system.py`, a third new test, Markdown, both fixtures), the full suite
(`python -m pytest -q`, serial, Python 3.14.6, 2026-12-07): 3568 passed, 22 skipped, 1 failed (31 min): the same
`test_the_committed_graph_is_what_the_tree_builds`, for the same reason (the three new tests are untracked here).
Against a copy of the index with every change added, `scripts/trace_graph.py --check` passes and `agentsmith gate kg
check` passes (488 files, 310 guardrails, 1254 edges); `ruff check .` passes.
After Pass 12's fixes (`scripts/_shared.py`'s `lock_install`, both scripts' messages, `requirements.txt`'s comments, the
range test folded into `test_requirement_ranges.py`, `test_lock_install.py`, Markdown, both fixtures), the full suite
(`python -m pytest -q`, serial, Python 3.14.6, 2026-12-07): 3569 passed, 22 skipped, 1 failed (26 min 41 s): the same
`test_the_committed_graph_is_what_the_tree_builds`, for the same reason (the three new tests are untracked here).
Against a copy of the index with every change added, `scripts/trace_graph.py --check` passes and `agentsmith gate kg
check` passes (488 files, 310 guardrails, 1257 edges); `ruff check .` passes.
After the date move to 2026-12-09 and Pass 13's fixes (Markdown only: the CHANGELOG bullet, the design's P3, this
record), every test that reads `CHANGELOG.md`, `README.md`, `docs/UserManual.md` or `docs/PRODUCT_BACKLOG.md`, with
`test_design_tree_drift.py`, `test_process_gate.py` and `test_version_consistency.py` (29 files, 2026-12-09): 546 passed,
2 skipped; `scripts/trace_graph.py --check` passes against the index with every change added.
After Pass 14's fixes (`_get_checkpointer`'s libpq branch, its test, Markdown, both fixtures), the full suite
(`python -m pytest -q`, serial, Python 3.14.6, 2026-12-09): 3570 passed, 22 skipped, 1 failed (22 min 9 s): the same
`test_the_committed_graph_is_what_the_tree_builds`, for the same reason (the three new tests are untracked here).
Against a copy of the index with every change added, `scripts/trace_graph.py --check` passes and `agentsmith gate kg
check` passes (488 files, 310 guardrails, 1257 edges); `ruff check .` passes.
After Pass 15's fixes (the libpq branch also matches "libpq", the checkpointer test stubs psycopg, `PG-1`, the
design), the full suite (`python -m pytest -q`, serial, Python 3.14.6, 2026-12-09): 3571 passed, 22 skipped, 1 failed
(20 min 27 s): the same `test_the_committed_graph_is_what_the_tree_builds`, for the same reason (the three new tests are
untracked here). Against a copy of the index with every change added, `scripts/trace_graph.py --check` passes and
`agentsmith gate kg check` passes (488 files, 310 guardrails, 1257 edges); `ruff check .` passes. What CI will see:
this working tree, with the three new tests, as one commit on `78f8a89`.
After Pass 17's fixes (`_get_checkpointer` imports psycopg on its own and sends only a missing psycopg to the install
command; two guard tests; Markdown; both fixtures), the full suite (`python -m pytest -q`, serial, Python 3.14.6,
2026-12-09): 3573 passed, 22 skipped, 1 failed (22 min 30 s): the same `test_the_committed_graph_is_what_the_tree_builds`,
for the same reason (the three new tests are untracked here). `agentsmith gate kg check` passes against the index with
every change added (488 files, 310 guardrails, 1257 edges); `ruff check .` passes.
After every change to this record or the design from here on, as after each before it, `.agent-rfc/fixtures/trace_graph.json`
is rebuilt and `scripts/trace_graph.py --check` run against a copy of the index with every change added; it passed after
each. The commit gate and CI run the same check, and `test_the_committed_graph_is_what_the_tree_builds`, on the commit.
What CI will see: this working tree, with the three new tests, as one commit on `78f8a89`.
The commit gate refused the first attempt at that commit, on two things in this record no review pass had caught: Group 6
marked both `checked` and `gap` (the gate takes exactly one), and the `KG query:` line carried its explanation after
the hash. Group 6 now declares the gap and says what else was checked; the explanation is on its own line above the hash.
After Pass 19's fix (`test_lock_install.py`, this record, the design, the trace-graph fixture), the full suite
(`python -m pytest -q`, serial, Python 3.14.6, 2026-12-10) with every change staged, so tests that list tracked files
see what CI sees: 3573 passed, 22 skipped, 1 failed (27 min 41 s): `test_the_committed_graph_is_what_the_tree_builds`, because `.agent-rfc/reviews/invariants-not-instances.md` gained Pass 30 (the stop gate asked for it: that design covers `scripts/test/**`) after the graph was built. Rebuilt, it and `scripts/test/test_trace_graph.py` pass.
Not run here: the release install from built assets (`scripts/check_release_install.sh` runs in CI after the tag),
the Postgres-backed compliance tests, and the portal's `npm test` (the portal is unchanged).

Levers reviewed: `docs-match-behaviour`, `two-owners-two-cadences`, `runnable-docs`, `gate-integrity`, `grep-for-siblings`, `backlog-discipline`, `supply-chain-is-pinned`, `pin-unremovable-duplicates`, `test-the-contract`, `search-before-writing`, `test-that-cannot-fail`, `screens-tell-the-truth`.

The KG query below is `agentsmith gate kg impact --staged` for this commit, Pass 19 on `4ccbe7e`: `test_lock_install.py`, this record, the design, the trace-graph fixture and Pass 30 of `.agent-rfc/reviews/invariants-not-instances.md`. The Pass 4–18 commit's query was `kg:7d529951416b`.

KG query: kg:92b309f9e682
