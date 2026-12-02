---
status: proposed
scope:
  - contract/trace/**
  - scripts/trace_graph.py
  - scripts/gate_models.py
  - scripts/process_gate.py
  - scripts/send_dev_record.py
  - agentsmith/cli.py
  - portal/lib/trace*.ts
  - portal/app/dev/apps/[app]/trace/**
  - portal/app/ops/apps/[id]/trace/**
  - portal/db/schema.sql
  - workflow-templates/agentsmith-gates.yml
  - .github/workflows/self-test.yml
---
# A traceability graph, from requirement to operation, for AgentSmith and every tenant

A programme-level design, written 2026-11-13 at the owner's request, for the owner to review. The gate reads only
`active` designs, so this document authorises no edit: once approved it becomes `approved`, and each phase below is
built under its own `active` design scoped to what that phase touches, as `portal-control-plane.md` was.

## Phase 0, already on `main`

Release 4.1.0's third review built a report-only phase 0, and the owner kept it (2026-11-14). It is recorded in
`.agent-rfc/designs/pass3-root-causes.md`, and this design builds on it rather than beside it. Its counts here are
read at `main` `d2280a9` with this design added.

- **`scripts/trace_graph.py`** writes `.agent-rfc/fixtures/trace_graph.json`. No gate reads it.
- **The committed graph is a function of the tree alone** (owner, 2026-11-14: keep it committed). A test rebuilds it
  and compares (`trace_graph.py --check`), and `agentsmith gate kg build` rebuilds it with the knowledge graph.
- **Git history goes to a separate output, never to the fixture.** `--history` adds commits, their trailers, and
  the links those give. A commit is identifiers only, with no subject.
- **Four kinds of link, not three:**
  - `observed`: git says so;
  - `declared`: a file says so;
  - `derived`: computed from those two;
  - `inferred`: a reading by the script.
- **What the committed graph holds:**
  - 65 requirements: the backlog's requirements table (10) and the compliance catalogue's `OB-*` obligations (55);
  - files, tests, designs and reviews;
  - 1,202 `imports` edges (derived, read from the knowledge graph);
  - 49 `evidence` edges, requirement → file, folder, test or mechanism (declared);
  - 453 `exercises` edges, test → file (derived through imports).
- **`--history` adds:**
  - `implements`, `reviewed_by` and `changes` (observed);
  - `built`, design → file through the commits that cite the design (derived);
  - `designed_by`, requirement → design through the files both touch (inferred).
- **It reports gaps:**
  - requirements with no test;
  - files with no test or no importer;
  - designs whose `scope:` matches no tracked file (43 at this commit, most naming `runtime/` paths from before
    the package became `agentsmith/`).

Phase 1 below keeps the builder and the committed fixture. It replaces the positional and inferred links with
declared ones, and adds the per-commit document the portal ingests.

## The owner's intent

In the owner's words (2026-11-13): the knowledge graph should not only make the impact of a change easy to see, for
designing, building and testing it, but also give the **traceability matrix from requirements to design to build to
test to operate**, so that people act on it. It is for AgentSmith's own repository and, as a framework, for every
tenant; and the tenant's viewer belongs in the **Ops Portal**, to find defects quickly in production.

## Decisions for the owner

These are the choices this design makes provisionally. Each is marked where it is used.

- **D1. Two graphs, one model.** The knowledge graph that `agentsmith gate kg impact` reads stays as it is: a code
  graph whose hash the commit gate recomputes. Traceability is a separate document built from the same sources, with
  the code graph as one of its layers. The alternative, growing `knowledge_graph.json`, is rejected below.
- **D2. Requirements get ids, and the compliance obligations are already requirements.** A tenant writes
  `.agent-rfc/requirements.yaml`; AgentSmith writes its own the same way. `OB-*` obligations from the catalogue join
  as requirements without being copied.
- **D3. A design names its requirements**, as a `requirements:` field in its front matter, and the gate refuses an
  active design that names none (after a migration period, D7).
- **D4. Every link says how it is known**: observed, declared, derived or inferred, the four kinds phase 0 already
  uses. The matrix shows the difference.
- **D5. The trace is built per commit in CI and sent through the existing Dev ingest.** The portal joins it to runs
  and incidents by commit. Nothing new leaves the tenant's machines.
- **D6. Incidents gain a link to the run or commit they concern** (today they carry neither).
- **D7. Migration.** Existing designs are not rewritten. For one release, a design without `requirements:` is listed
  as a gap, not refused.

## Problem

### What exists, and what it already links

| Link | Where it lives today | Kind |
|---|---|---|
| file → file (imports) | `.agent-rfc/fixtures/knowledge_graph.json`: 474 files, 1,202 `IMPORTS` edges | derived |
| design and review records | the same file: 139 designs, 149 reviews, as nodes with no edges | declared |
| design → files it may touch | each design's `scope:` globs, read by the edit gate, not by the graph | declared |
| commit → design, review | `Design:` and `Review:` trailers, checked by the commit gate and CI; ingested per commit (`dev_commits.design`, `.review`) | observed |
| commit → agent, tokens | `Agent:` and `Agent-Tokens:` trailers | observed |
| design → owner approval | `.agenticframework/approvals.jsonl`, cited by deviations | observed |
| obligation → evidence | `fixtures/compliance/catalogue.json`: `mechanism` (`check:`, `release:<test file>`, `SEC-*`, `declaration:`) | declared |
| run → commit | `agent_runs.app_commit`, reported from `APP_COMMIT`; the portal's run view links run, commit, design and approvals | observed |
| requirement → file, folder, test or mechanism | phase 0: the backlog table's evidence column and the catalogue's `mechanism`, 49 `evidence` edges; the backlog rows have only positional ids (`REQ-B<n>`) | declared |
| requirement → design | phase 0, `--history` only: `designed_by`, through the files both touch; nothing in the repository declares it | inferred |
| test → file | phase 0: 453 `exercises` edges, through imports; no test is observed to run a file | derived |
| test → requirement | none: a test's name and a design's review describe it | none |
| manual section → design | none: the manual's 138 sections have no ids anything cites | none |
| incident → run or commit | none: `incidents` holds title, severity and details | none |

The links that matter most for the matrix are weak or missing. Requirement → design is only inferred, test →
file only derived through imports, and test → requirement, manual → anything and incident → anything do not exist.
Phase 0 joins the links that do exist into one graph, but they still come from five stores and three formats.

### Why `knowledge_graph.json` should not simply grow

- **It is the commit gate's input.** `kg impact` takes the changed files and one hop of dependents, and the sign-off's
  `KG query:` hash is recomputed from that set at every commit. A design's scope often covers a folder
  (`scripts/**` is 175 files), so adding scope edges would pull a design into every change under it, and through it
  most of the repository. Every hash would change, and impact lists would stop meaning anything.
- **A scope is a permission, not a fact.** What a design built is the set of commits that cite it. A matrix that shows
  scope as "implemented by" overstates the trace by an order of magnitude (the viewer derived 6,898 scope links; the
  commits that cite a design touch far fewer files).
- **It is regenerated from file modification times** (`last_modified`), which the second-pass review found makes the
  check rewrite the tracked file. That is tolerable for a cache and wrong for a record people act on.

### What the current data already shows

On 2026-11-13, of 134 designs, 18 covered no source file. Eleven are release designs and two are CI designs whose scope names
`pyproject.toml`, `install-ai-stack.sh` and workflow files, which the code graph does not model. Three
(`governance-contracts`, `governance-providers`, `compliance-readiness`) are umbrella designs whose scope is
themselves; `compliance-readiness` is active and names 23 source files in its text and none in its scope. One
(`version-marker-test`) scopes `runtime/test/test_cli.py`, which no longer exists. None of the 18 cites a step of the
operations manual, and only three mention the manual at all. A traceability graph should surface each of these as a
gap, not hide them. Phase 0 now reports 43 designs whose scope matches no tracked file.

## Approach

### The model (`contract/trace/v1`)

One document per commit, `trace.json`, versioned like the other contracts (`schema_version`, additive changes only
within v1).

**Nodes**, each with a stable id:

| Type | Id | Source |
|---|---|---|
| `requirement` | `REQ-<n>` from `.agent-rfc/requirements.yaml`; `OB-*` from the compliance catalogue | declared by the owner; the catalogue. Phase 0's `REQ-B<n>` are row positions in the backlog table; phase 1 seeds the file from those rows and records each `REQ-B<n>` it replaces, once |
| `design` | its path | `.agent-rfc/designs/*.md` front matter |
| `review` | its path | `.agent-rfc/reviews/*.md`, with its last pass and sign-off |
| `commit` | the SHA | git, with its trailers |
| `file` | its path, every tracked file (not only code) | git; language and symbols from the code graph where it has them |
| `test` | `path::name` (pytest node id; `path > name` for Node's runner) | the test runner's collection |
| `gate` | the gate step, as Self-Test tags it (`# agentsmith:gate`) | the workflow files |
| `manual` | `docs/UserManual.md#<anchor>` | the manual's headings |
| `release` | the tag | git |

**Edges**, each with a `kind` (D4):

| Edge | From → to | Kind | How it is known |
|---|---|---|---|
| `satisfies` | design → requirement | declared | the design's `requirements:` (D3) |
| `refines` | requirement → requirement, design → design | declared | `parent:` in the requirements file; a design's `parent:` for umbrella designs |
| `authorises` | design → file | declared | `scope:` globs, expanded against tracked files |
| `implements` | commit → design | observed | `Design:` trailer the gate accepted |
| `reviewed_by` | commit → review | observed | `Review:` trailer |
| `changes` | commit → file | observed | git |
| `built` | design → file | derived | the files changed by the commits that cite the design (phase 0, `--history`) |
| `imports` | file → file | derived | the code graph |
| `exercises` | test → file | derived | the test imports the file (phase 0) |
| `covers` | test → file | observed | per-test coverage (phase 3); until then, `exercises` only |
| `verifies` | test → requirement | declared | a marker on the test (`@pytest.mark.requirement("REQ-12")`) or the obligation's `release:` mechanism |
| `evidence` | requirement → file, folder, test or mechanism | declared | the backlog table's evidence column; the catalogue's `mechanism` (phase 0) |
| `documents` | design → manual | declared | the design's `manual:` front matter |
| `released_in` | commit → release | observed | git tags |
| `designed_by` | requirement → design | inferred | phase 0's reading, kept until `satisfies` is declared, and drawn as inferred |

Two rules keep it honest. A `declared` edge is never drawn as an `observed` one, nor an `inferred` one as either, and
the viewer can filter by kind.
A link whose target does not exist (a scope with no file, a requirement id nobody defined, a manual anchor that is
gone) is kept and marked `dangling`, because it is a defect.

### Build side

- **`scripts/trace_graph.py`** (phase 0) gains a command, `agentsmith trace build`, in phase 1.
  - **The committed fixture stays as it is.** `.agent-rfc/fixtures/trace_graph.json` remains a function of the tree.
  - **`trace.json` is the `--history` output made into a contract.** It holds the tree's graph plus the commit's
    history links, for that commit. It is written in CI, sent with the commit's Dev record
    (`scripts/send_dev_record.py`) and never committed. The portal holds one per commit, as it already holds the
    gate's verdict.
  - **It is deterministic:** dates come from git, never from file times.
- **Gate checks** (each its own phase design):
  - an active design names at least one requirement that exists (D3, D7);
  - every `scope:` path or glob matches a tracked file (would have caught `version-marker-test`), read with the
    gate's own matcher (`glob_match` in `scripts/process_gate.py`). Phase 0's `fnmatch` reads `[app]` as a
    character class, so it lists this design's own portal globs as unmatched even once those files exist;
  - a `manual:` anchor exists in the manual;
  - a test's `requirement` marker names a requirement that exists.
- **`agentsmith trace gaps`** prints the gap list at a terminal, so a developer sees it before the portal does.

### Operate side (the Ops Portal)

- **Ingest.** The trace arrives with each commit's Dev record (tables beside `dev_commits` and
  `dev_design_snapshots`). Runs already carry `app_commit`; incidents gain an optional `run_id` and `app_commit`
  (D6), set when an incident is opened from a run or a dead letter.
- **Three views**, for both the Dev and Ops workspaces, scoped by the existing permissions:
  - **Matrix**: one row per requirement; columns design, review sign-off, commits, tests, last release, deployed
    commit, runs in the last 30 days, open incidents. Each cell is a state, not a count: met, partial, gap.
  - **Defect trace**, from an incident, failed run or dead letter: run → deployed commit → the designs those commits
    implement → their reviews' sign-off claims and the tests that cover the changed files → the requirements. The
    question it answers: which promise did this break, and who reviewed it.
  - **Graph**: the viewer built for AgentSmith's own graph (2026-11-13), reading `trace.json`, with layers by edge
    kind.
- **Gap states**, each a filter and a count on the matrix:
  - a requirement with no design, or no test that verifies it;
  - an active design with no requirement, or a design with no review sign-off;
  - a commit that changed gated files with no design (already a gate failure; shown for commits made with
    `--no-verify`);
  - a file changed but not in any citing design's scope;
  - a deployed commit not reviewed, or a release with an obligation not evidenced;
  - a dangling link of any kind.

### For tenants

The builder ships with the gate and runs in every tenant's CI through `agentsmith-gates.yml`. The contract is the
same, so a tenant's portal reads its own trace exactly as AgentSmith's reads AgentSmith's. Nothing is sent outside the
tenant's network: the trace goes to the tenant's own portal through its own Dev ingest token (sovereign first).

## Phases

Each phase is its own `active` design; this one stays `proposed` until the owner approves it, then `approved`.

0. **Report only, on `main` for 4.1.0** (above): the builder, the committed fixture, `--history`, the gap lists.
1. **Requirements and links in the repository.** `.agent-rfc/requirements.yaml` (AgentSmith's own, seeded from the
   backlog's requirements table and gap list); `requirements:`, `parent:` and `manual:` in design front matter; the
   four gate checks, reporting only for one release (D7); `agentsmith trace build` and `trace gaps`;
   `contract/trace/v1`. Backfill the active designs (24 at this commit).
2. **The portal.** Ingest, the matrix, the defect trace and the graph view; the incident link (D6).
3. **Tests as observed evidence.** Per-test coverage contexts (coverage.py's `dynamic_context = test_function`) give `covers`;
   requirement markers give `verifies`. TypeScript tests get file-level coverage first: Node's runner reports
   coverage per run, not per test, which is stated in the matrix.
4. **Tenants.** The builder in the tenant templates; the scratch tenants assert a trace is produced and ingested.

Phase 1 alone makes the matrix answerable at a terminal; phases 2 to 4 make it visible and observed.

## What this does not do

- It does not change `knowledge_graph.json` or `kg impact` (D1). Phase 0 already made `gate kg build` rebuild
  `trace_graph.json` too, so a record commit stages it and its `KG query:` hash covers it. Phases 1 to 4 add no
  committed graph.
- It does not infer requirements from prose. A requirement exists when someone gave it an id. Phase 0's `REQ-B<n>`
  are row numbers in a table, read until phase 1 gives the rows ids.
- It does not claim a test proves a requirement because the test exists: `verifies` is declared, and `covers` is
  observed only once phase 3 runs coverage.

## Risks and limits

- **Declared links can be wrong.** A design can name a requirement it does not meet. The matrix shows the kind of each
  link, and the review's sign-off is where a person attests it; this design does not pretend otherwise.
- **Volume.** Scope expansion is large (6,898 links today). The document stores globs and their expansion once; the
  views draw scope only on selection, as the viewer does.
- **Two cadences.** Tenants pin framework releases and move at their own pace, so `trace/v1` must stay readable by a
  newer portal for a written window, as `ops/v1` is.
- **Migration effort.** 139 designs exist; only the active ones (24) are backfilled. Done designs stay visible as nodes
  with a "no requirement recorded" gap, which is true.

## Open questions

1. Where tenant requirements come from first: the portal's intake form (`contract/intake/v1`) or the file in the
   repository? This design takes the file as the source and lets the intake seed it.
2. Whether the matrix's "deployed commit" is the latest `app_commit` reported by runs, or a deploy record from
   `cd-production.yml`. Runs are what exist today; a deploy record would be evidence rather than a claim (the first
   review's note on `APP_COMMIT`).
3. Whether gaps should ever block a release (for example, a requirement with no verifying test), or only be shown. This
   design shows them, and leaves blocking to the compliance profile's existing `production` stage.

## Pillars

- P1 applies — the owner's intent, quoted above, is the requirement; `.agent-rfc/designs/traceability-graph.md` is the programme, its requirements seeded from `docs/PRODUCT_BACKLOG.md`, and each phase gets its own design.
- P2 applies — `scripts/trace_graph.py` exists (phase 0) and grows; `contract/trace/v1` is new; the code graph (`scripts/map_codebase.py`, `.agent-rfc/fixtures/knowledge_graph.json`) is reused as a layer, not changed.
- P3 applies — `contract/trace/v1` links runs (traces) to commits, designs and requirements, extending the run-to-commit join in `portal/lib/devRead.ts`; per-test coverage in phase 3 makes test evidence observed.
- P4 applies — each phase design names its tests; the scratch tenants (`.github/scratch-tenants/build.sh`) assert a trace is produced in phase 4.
- P7 applies — `agentsmith trace build` reads Python and TypeScript tests, with symbols from the code graph (`scripts/map_codebase.py`); TypeScript coverage is per run, not per test, and the matrix says so.
- P8 applies — `scripts/send_dev_record.py` carries the trace with each commit's Dev record to the portal.
- P9 n/a — no multi-agent orchestration changes.
- P10 n/a — no model routing.
- P11 applies — `portal/lib/trace*.ts`, like `portal/lib/devRead.ts` today: commit messages, design titles and test names are repository text shown in the portal, rendered as text, never as markup.
- P12 applies — `scripts/send_dev_record.py` sends the trace with the tenant's existing Dev ingest token; the trace holds paths, ids and SHAs, never file contents or secrets.
- P13 applies — `scripts/process_gate.py` gains the four link checks in phase 1, reporting for one release, then enforcing.
- P14 applies — `scripts/trace_graph.py` takes dates from git, never from file times as `scripts/map_codebase.py` does (`last_modified`), so the document does not drift on a fresh checkout.
- P15 applies — `contract/trace/v1`: every edge carries `observed`, `declared`, `derived` or `inferred`, and a missing target is `dangling`, never dropped.
- P16 applies — `contract/trace/v1` is additive within v1, sent by `scripts/send_dev_record.py`; a portal that cannot read a trace shows the commit without it, and says why.

## Deviations

none

## Dependencies

none in phase 1 (the standard library and git). Phase 3 needs `coverage`, which `mutmut` (pinned in
`requirements-lint.txt`) pulls in today without a pin of its own; that phase's design pins it and lists it.

## Levers

- `single-source-of-truth` — requirements get one home and one id; obligations are reused, not copied.
- `provenance-and-precedence` — every link says how it is known, and observed outranks declared.
- `declared-vs-enforced` — a declared link is shown as declared, and the gate checks that what it names exists.
- `implemented-not-invoked` — the trace is built in CI and ingested, not written and left on disk.
- `aggregates-name-their-scope` — every matrix count says which requirements, commits and tests it covered.
- `two-owners-two-cadences` — `trace/v1` is versioned, with a compatibility window for tenants on older releases.
- `failure-is-not-a-result` — "no test", "not measured" and "dangling" are separate states in the matrix.
