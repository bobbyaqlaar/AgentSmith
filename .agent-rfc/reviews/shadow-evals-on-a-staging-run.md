# Review — shadow evals on a staging run (`.agent-rfc/designs/shadow-evals-on-a-staging-run.md`)

## Pass 1 — findings: 1

Read against `docs/review-levers.md`, all groups, over the example's activity, `scripts/shadow-eval.py`, both test
files, the manual's Stage 2 step 7, the backlog and the CHANGELOG.

1. `screens-tell-the-truth` — `shadow-eval.py --help` still described itself as a "sampler over production
   traces" after `--environment` made it sample any one environment. Fixed: "over one environment's traces
   (production unless --environment says otherwise)"; the run's own banner already names the environment sampled.

Checked and clean:
- `grep-for-siblings`: nothing else reads a span's own `environment` attribute (`git grep` over `scripts/`,
  `agentsmith/`, `portal/lib/`); the portal's promotion list does not filter on it, so it lists a staging failure.
- `declared-vs-enforced`: the setting is off unless set, and production refuses it in code
  (`prediction_payloads_traced`), not only in the manual.
- `fix-the-class-not-the-case`: the class is "an eval reads a payload no emitter writes"; the class fix is S2-1's
  option A, recorded as the first 4.2.0 item; this design and the CHANGELOG call themselves the labelled case fix.
- Temporal determinism: the span opens inside the activity, never in workflow code.

## Pass 2 — findings: 0

Re-read the design against the code (each Approach item, each pillar's named test), and the manual's step 7
commands against what the live run used: the registration call (re-run without an `Origin` header, `{"ok":true}`),
the trigger, and the shadow-eval command. `ruff check .` clean; tests below pass. Nothing new.

## Pass 3 — findings: 0

Rebuilt on `main` `d2280a9` (29 Nov). The scope gains one file, the generated `.agent-rfc/fixtures/trace_graph.json`
(`main` added it; rebuilt here, `agentsmith gate kg check` clean). None of this change's files changed on `main`;
`scripts/eval_judge.py`'s `no_verdict` docstring was narrowed in the rebuilt `judge-calibration` commit, with no
change to code. The tests below pass on the merged tree. Nothing new.

## Pass 4 — findings: 2

The independent review of PR #123 (`.git/agentsmith/review-pr123.md`, local), read against this design:

1. R1 (major), `screens-tell-the-truth` — "Labelled, not hidden" held only on the console and in the docs: the
   `shadow_eval` annotation carried no environment, the portal's Suggested promotions showed none, and a promoted
   case recorded no source. Fixed in `.agent-rfc/designs/pr123-review-fixes.md` (annotation metadata, portal badge,
   `--source`); this design's Approach is amended to say so.
2. R6 (nit) — `--since-hours` help said "production spans". Fixed there, with `--sample-rate`'s.

## Pass 5 — findings: 0

Re-read this design's files after those fixes (`scripts/shadow-eval.py`, `scripts/test/test_shadow_eval.py`); every
earlier test in the file passes. Reviewed in full in `.agent-rfc/reviews/pr123-review-fixes.md`.

## Pass 6 — findings: 0

The Ruff `S` rules (`.agent-rfc/designs/ruff-s-rules.md`, #120, rebuilt on `main` at `a528bcd` on 2026-12-01) lint
this design's code for the first time. They raise one finding: the fail-open handler in `_record_payloads`
(`examples/oil-price-agent/workflows/activities.py`), S110. Failing open is what this design chose (Group 2: tracing
fails open), so the handler gains `# noqa: S110 -- fail-open: tracing must never break the step`, a comment only. The
example's behaviour does not change. Reviewed in `.agent-rfc/reviews/ruff-s-rules.md`.

## Sign-off

Group 1 · DRY & shared code — [x] checked — the span is the framework's `agent_span`; the payload names are `agentsmith.tracing`'s constants, so the redactor's existing rules apply; shadow-eval's judge path is unchanged.
Group 2 · Quality / safety — [x] checked — payloads are opt-in and never recorded in production; an unknown environment is refused, not read as production; tracing fails open.
Group 3 · Architecture / hygiene — [x] checked — no change to the gateway, the redactor or the portal; CHANGELOG, manual (Stage 2 step 7) and backlog (S2-1 status, S2-17..S2-19) updated.
Group 4 · Process — [x] checked — design first; owner chose option C (2026-11-27); every new guard shown failing when removed (below).
Group 5 · Intuitive UI — [x] checked — the CLI banner and `--help` name the environment; the portal's list reads "No shadow-eval failures among the 4 span(s) read", which is true.
Group 6 · Signal integrity — [x] checked — the judge's false pass on the empty-feed run is reported as a finding (S2-18), not hidden; an empty promotion list is not presented as proof of health in the manual.
Group 7 · Auth & session integrity — [x] n/a — no session or credential; promotion stays a person's `agentsmith promote`.
Group 8 · Security engineering — [x] checked — payloads are untrusted text on the redactor-scrubbed names; found Phoenix's OTLP gRPC port published on every interface (an unauthenticated write path into what shadow evals judge), filed as S2-19, not changed here.
Group 9 · Regulation & compliance — [x] checked — on the dubai-gov profile production records no payload; the staging run's payloads are pattern-scrubbed before export and stay in the local Phoenix.
Group 10 · Code optimisation — [x] n/a — one span per prediction; no hot path.

Defect kind and siblings checked: "an eval reads a payload no emitter writes". Siblings: shadow-eval (this change, by environment) and the portal's promotion list (reads the same names; no change needed). NOT covered: the gateway's own `llm.<role>` spans and production traces (S2-1, option A).
Tests added: `agentsmith/test/test_reference_example.py` +3 (no payload by default; staging opted in carries prompt, answer and `environment`; production records none even when asked); `scripts/test/test_shadow_eval.py` +3 (default production only; a named environment only; an unknown one refused, by the function and by argparse exit 2).
Reproduced before fixing: yes — on 2026-11-23 shadow-eval sampled zero spans from the example's runs (S2-1).
Mutation-checked: yes, by hand; four mutants (production guard removed, opt-in ignored, environment refusal removed, filter ignoring its argument), all killed.
Fixtures re-pinned: n/a.
Performance measured: n/a — judging four spans with `gemma3:4b` took about 90 s on the M3 with 8 GB.
Security gates: not run separately; ruff (with the repo's `S` rules as configured) clean.
Compliance evidence: the live run's egress watch (09:13–09:25 GST, 2026-11-27): no worker, webhook, Ollama or Temporal socket had a non-loopback peer; the portal and database containers reached only private addresses.
Manual-only levers: `runnable-docs` — step 7 run live on the Stage 2 Mac: four staging runs (`stage2-shadow-1..4`), `shadow-eval.py --environment staging` judged them (1.00, 0.95, 1.00, 1.00), the portal read the four spans and suggested nothing; screenshots `docs/assets/stage2/04-…`, `05-…`.
Gates run: `ruff check .` (0.15.20) clean; `pytest agentsmith/test/test_reference_example.py scripts/test/test_shadow_eval.py scripts/test/test_documented_env_vars_exist.py scripts/test/test_design_tree_drift.py scripts/test/test_design_and_validation_docs.py agentsmith/test/test_tool_payloads.py agentsmith/test/test_trace_redactor.py scripts/test/test_promotion_loop.py` — 121 passed; the full suite not run on this change.

Levers reviewed: `screens-tell-the-truth`, `grep-for-siblings`, `declared-vs-enforced`, `fix-the-class-not-the-case`, `guards-must-be-able-to-fail`, `docs-match-behaviour`, `runnable-docs`, `outage-is-not-a-finding`, `prove-it-fails-first`.

KG query: kg:818d2a6f9303
