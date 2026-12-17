# Scratch tenants

Seven small repositories whose only purpose is to be onboarded by
AgentSmith, over and over, so that tenant CI runs for real on GitHub. Their app
source lives **here**, in `.github/scratch-tenants/apps/<app>/`; the scratch
repositories are pure build outputs. Every stack has at least one app; a stack
can have several, one per scenario the templates must handle.

| Repo | Stack | App source | What it keeps under test |
|---|---|---|---|
| [agentsmith-scratch-ts-react](https://github.com/bobbyaqlaar/agentsmith-scratch-ts-react) | `ts-react` | `apps/ts-react/` — stock `create-vite` react-ts + Vitest, npm | Jest-free test command, `tsc` fallback, **a `scripts/` of its own** (`release.mjs`) the scaffold leaves alone |
| [agentsmith-scratch-ts-react-pnpm](https://github.com/bobbyaqlaar/agentsmith-scratch-ts-react-pnpm) | `ts-react` | `apps/ts-react-pnpm/` — the same Vite app on **pnpm** (`pnpm-lock.yaml`, `packageManager`), no `package-lock.json` | the template picks the package manager from the lockfile: `pnpm/action-setup`, pnpm cache, `pnpm install --frozen-lockfile`, `pnpm exec tsc` |
| [agentsmith-scratch-go](https://github.com/bobbyaqlaar/agentsmith-scratch-go) | `go` | `apps/go/` — one module, one tested package, **no `.gitignore`** | eval/CD workflows on a repo with no Python manifest; nothing masking stray files |
| [agentsmith-scratch-python](https://github.com/bobbyaqlaar/agentsmith-scratch-python) | `python-fastapi` | `apps/python-fastapi/` — FastAPI `/healthz` + one test, `requirements.txt` | the template's bare `pytest` over the app's own tests, ruff over the app alone, **the security port** with the authored pack |
| [agentsmith-scratch-python-uv](https://github.com/bobbyaqlaar/agentsmith-scratch-python-uv) | `python-fastapi` | `apps/python-uv/` — the same app as a **uv** project (`pyproject.toml` + `uv.lock`, dev dependency group, `[tool.ruff]`), no `requirements.txt` | the template installs the exported lock; ruff reads the project's own `[tool.ruff]` |
| [agentsmith-scratch-adopted](https://github.com/bobbyaqlaar/agentsmith-scratch-adopted) | `python-fastapi` | `adopted/` — a small library with **its own CI**, built by **`tenant adopt`** (`adopt.sh`), not `tenant init` | **the governance contracts at this commit**: the adoption commit passes the tenant's contract-3 commit gate; its "AgentSmith gates" run installs the provider through `setup-agentsmith@<this commit>`, asks the gate's `ci` event and runs the rules check; adopt leaves its own CI alone. Rebuilt from an orphan commit and force-pushed every run |

`agentsmith-scratch-dubai-gov` (private; `python-fastapi`, `apps/python-dubai-gov/`) is the `dubai-gov` compliance profile: its build also proves that the app passes and that it fails once its human gate is removed. Its signatures in `profiles/dubai-gov/` are synthetic.

## Why they exist

Nothing inside this repository can see an onboarding bug. The framework's own
tests run against the framework's own tree, and a real tenant's CI only
exercises that tenant's stack and customisations. The 2026-09-13 audit found,
in the first real CI run of each scratch tenant, a pip cache that failed every
Go/TS eval job before it started, a ts-react template that assumed Jest and a
`tsc` script, 36 framework-internal tests failing in a stock Python tenant, a
hook that skipped a pre-existing `scripts/` without a word, and `.pyc` files
committed into a fresh Go repo. The pnpm and uv apps were added for the next
two: the TS template assumed npm and the Python template installed nothing but
a `requirements.txt`, so a pnpm tenant failed before its first check and a uv
tenant's tests failed at import. None showed up in `pytest`, and none in
Tenant B, whose customised test step hid them.

**Expected state: every tenant's CI fully green.** Every tenant gets the same
filled-in security pack (a labelled fixture, `security-pack/`) precisely so
that the strict harness, which every stack's CI runs, passes — a red run
anywhere means a framework regression, never "the placeholders again".

## Three layers of checking

| Layer | Where | Runs | Proves |
|---|---|---|---|
| **Offline build** | `scripts/test/test_scratch_tenants.py`, in Self-Test | every AgentSmith push, ~2 min | each app builds with `tenant init` into a complete tenant: no scaffold warnings, the app and shared pack verbatim, the stack's workflows pinned to the provider with its actions referenced, never copied, no AgentSmith code anywhere, the right test command in `CLAUDE.md`, no `.pyc`, and its scaffold commit passing the tenant's own gate. Scenario apps are pinned to their base app: they may differ only in their manifest and lockfile (and the pnpm app lacks the npm app's `scripts/` fixture) |
| **Template scripts** | `scripts/test/test_ci_package_managers.py`, in Self-Test | every AgentSmith push, seconds | the CI templates' own `run:` scripts and the `install-python-deps` action, executed with shimmed npm/pnpm/pip/uv, call the package manager the lockfile names — the same one the agent rules name |
| **Real CI** | `.github/workflows/scratch-tenants.yml` | weekly + provisioning pushes, minutes | the built tenant's own CI goes green on GitHub, and its CD fires off it |

The first two catch most breaks before anything is pushed anywhere; the
third catches what only GitHub can show (a template GitHub rejects, a runner
without some tool, a cache key that fails).

## How the workflow works

`.github/workflows/scratch-tenants.yml`, one matrix job per app:

1. Checks out AgentSmith at the triggering commit, and the scratch repo.
2. Runs **`install-ai-stack.sh`** from that checkout — the real installer, so
   `~/.agent-framework` and the `agentsmith` command are what a developer gets.
3. Runs **`.github/scratch-tenants/build.sh <app> tenant <stack> <sha>`**, which:
   - **fails if the scratch repo was edited directly** (its last commit is not
     by `AgentSmith scratch-tenants`) rather than silently discarding the edit;
   - starts a fresh orphan history: copies `apps/<app>/`, the shared
     `security-pack/` and `SCRATCH_TENANT.md` in, and commits them as the app
     before AgentSmith;
   - runs **`agentsmith tenant init`**, its CI taking the provider from this
     commit (`--framework-ref <sha>`);
   - fails on any scaffold warning (a line starting `  !`), if the scaffold
     changed or created `.gitignore`, or if it wrote AgentSmith's code anywhere;
   - commits the scaffold with the command `tenant init` prints, through the
     tenant's own armed gate.
4. Force-pushes `main`: the repository is pure output, rebuilt every run
   (owner-approved, 2026-10-13). The tenant's "AgentSmith gates" run checks the
   scaffold commit as its CI would any other.
5. Waits for the tenant's `CI: …` run on that commit and **fails unless it
   concludes `success`**, listing the failed jobs and steps. The job summary
   links the run.

**Triggers:** Mondays 06:00 UTC; manual (`gh workflow run scratch-tenants.yml`);
and any push to `main` touching `install-ai-stack.sh`,
`workflow-templates/`, `.github/actions/`, non-test `scripts/` or `agentsmith/`,
`fixtures/`, `templates/agent-rules.yaml`, or `.github/scratch-tenants/` (which
includes the apps).

Each tenant's CD then runs off its CI via `workflow_run` — green CI shows
`CD: Production Deploy` succeeding as a no-op (no `DEPLOY_COMMAND`); red CI
shows it skipped. That is the CD gate being exercised too.

## Setup (once)

The job pushes to other repositories, which `GITHUB_TOKEN` cannot do.

1. Create a **fine-grained personal access token**
   (GitHub → Settings → Developer settings → Fine-grained tokens):
   - Resource owner: `bobbyaqlaar`
   - Repository access: **Only select repositories** → every repository in the table at the top, and the private `agentsmith-scratch-dubai-gov` under it. A new app's repository must be added to the token too. Not "Public repositories": every scratch repository but `agentsmith-scratch-dubai-gov` is public, so that token checks them out, and then every push is refused with 403
   - Permissions: **Contents → Read and write**, **Workflows → Read and write**, **Actions → Read-only** (Metadata is added automatically).
     Workflows is needed because each build writes the tenant's `.github/workflows/`; without it GitHub rejects any push that changes a workflow file, and accepts the rest — so a token missing it works until the first template change
   - Expiry: your choice. When it lapses, every job fails at its scratch-repository checkout step with `Bad credentials`. Make a new one and store it (step 2)
2. Store it on AgentSmith:
   ```bash
   gh secret set SCRATCH_TENANTS_TOKEN -R bobbyaqlaar/AgentSmith
   ```
3. Run it once: `gh workflow run scratch-tenants.yml -R bobbyaqlaar/AgentSmith`

Without the secret every run fails at its first step with
`SCRATCH_TENANTS_TOKEN is not set` — deliberately loud rather than skipped.

## When it goes red

Open the job summary's link to the tenant run, then:

| Where it failed | Usually means |
|---|---|
| **Install AgentSmith** | installer regression, or a pinned Python dependency no longer resolves |
| **Build**: `edited directly` | someone committed to the scratch repo. Move the change into `apps/<app>/`; to discard it instead, run once with `SCRATCH_TENANTS_ALLOW_MANUAL_HEAD=1` |
| **Build** with a `  !` line | `tenant init` could not scaffold something — every new tenant is broken the same way. The offline test in Self-Test should have failed too |
| **Build**: `changed .gitignore` or `wrote scripts/` | the scaffold wrote something a tenant owns, or vendored AgentSmith's code — a regression in `tenant init` |
| **Push**: `without \`workflow\` scope` | the token lacks **Workflows: Read and write**. Only pushes that change a workflow file need it, so it surfaces on the first template change |
| **Checkout** of a scratch repository (`Checkout bobbyaqlaar/agentsmith-scratch-…`, or `Checkout the adopted scratch repository`): `Bad credentials` | GitHub does not accept the stored value: the token has expired or been revoked, or the secret holds something that is not a token. Make a new one and store it (Setup, step 2). A new date on the secret does not prove the value works: on 2026-12-01 a replacement was stored and still answered `Bad credentials` |
| **Push**: `Permission to bobbyaqlaar/agentsmith-scratch-… denied` (403) | the token works but does not select that repository. The public scratch repositories check out with any token, so a missing one shows here first (run 37472629081, when `agentsmith-scratch-adopted` was new) — edit the token's Repository access |
| **Checkout bobbyaqlaar/agentsmith-scratch-dubai-gov**: `Not Found` | the token works but does not select that private repository — edit the token's Repository access |
| **Wait for CI**: `cannot read Actions … (HTTP 403)` | the token lacks **Actions: Read-only** — the push worked, the tenant's CI is running, the job just cannot see it |
| **Wait for CI**: no run appeared | the tenant's CI YAML is invalid (GitHub rejected it) or a `ci-*.yml` `name:` changed |
| **Wait for CI**: tenant step **Install project dependencies**, `needs to be updated, but --locked` | `apps/python-uv/uv.lock` no longer matches its `pyproject.toml` — run `uv lock` there and commit both |
| **Wait for CI**: tenant step **Detect package manager** fails | the TS app has no lockfile, or one the template does not support (yarn, bun) |
| **Wait for CI**: a tenant job failed | a template, provider or app regression — reproduce locally, below |

Reproduce locally against your own install — no clone needed:

```bash
./install-ai-stack.sh --force
.github/scratch-tenants/build.sh python-fastapi /tmp/scratch-python python-fastapi "v$(agentsmith version)"
cd /tmp/scratch-python && python3 -m pytest -q
```

To see exactly what a push would change, build over a clone instead:

```bash
git clone https://github.com/bobbyaqlaar/agentsmith-scratch-python.git /tmp/scratch-python
.github/scratch-tenants/build.sh python-fastapi /tmp/scratch-python python-fastapi "v$(agentsmith version)"
cd /tmp/scratch-python && git log --oneline && git show --stat HEAD
```

Don't push from there: the workflow pushes, and a commit not made by it fails
the next build.

## Changing the tenants

- **App code** is edited in `.github/scratch-tenants/apps/<app>/`, reviewed
  and committed with the framework. Pushing it triggers the workflow, which
  rebuilds that tenant. Editing a scratch repo directly fails the next build.
- **A template change that needs an app change** lands as one AgentSmith
  commit; the offline test checks both together before anything is pushed.
- **The security pack** is ONE copy for every tenant,
  `.github/scratch-tenants/security-pack/`, which `build.sh` copies in; apps
  must not carry their own. It holds only the two authored files; `tenant init`
  seeds the other two, and its "never overwrite" rule stays under test because
  the authored ones are copied in first. It is a labelled fixture, not a real
  risk assessment.
- **A scenario app** (`ts-react-pnpm`, `python-uv`) is a deliberate copy of
  its base app with one thing changed, so each scratch repo stays a realistic
  standalone project. A fix to the base's source must land in the copy too —
  `test_scratch_tenants.py` fails on any other difference.
- **A new app** — a new stack in `agentsmith/cli.py`'s `STACKS`, or another
  scenario for an existing one (a yarn TS app, a Poetry Python app) — needs
  `apps/<app>/`, a matrix entry naming its `stack` and repo, an entry in
  `test_scratch_tenants.py`'s `SCENARIOS` saying what makes it that scenario,
  and a new scratch repo **selected on the token**.
  `test_scratch_tenants.py` fails until the directory, matrix entry and
  scenario agree, and until every stack has an app. Create the repo and update
  the token *before* pushing the matrix entry, or that job fails: at Push with
  403 if the repo is public, at checkout with `Not Found` if it is private.
  The repo also needs one commit, because `actions/checkout` cannot check out
  an empty repository. Author it as `AgentSmith scratch-tenants`, or the build
  refuses it as a hand edit; the first build replaces it.
- **A tenant on a compliance profile** has no eval data and no in-border judge,
  so the profile must refuse its suites. `expect_ungraded` in its matrix entry
  names them, and `expect-ungraded.sh` passes only when exactly those were
  refused and nothing failed for another reason. This proves the refusal, not a
  passing eval run.

## Cost

Public repos, except the private `agentsmith-scratch-dubai-gov`; ~600 KB each,
no secrets of their own; the app sources add
~260 KB to AgentSmith (mostly the TS apps' lockfiles, which a frozen install
needs). Per workflow run: one AgentSmith job per tenant (~3–5 min each) plus each
tenant's CI (~1–4 min), weekly plus provisioning-change pushes. The offline test
adds about two minutes to Self-Test, nearly all of it one strict build per
matrix app. Eval jobs skip rather than grade — the scratch repos
hold no API keys — so a green eval there proves the workflow runs, not model
quality.
