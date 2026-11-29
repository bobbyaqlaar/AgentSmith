---
status: active
scope:
  - scripts/calibrate_judge.py
  - scripts/shadow-eval.py
  - scripts/eval_judge.py
  - scripts/test/test_calibrate_judge.py
  - scripts/test/test_shadow_eval.py
  - fixtures/judge_calibration_base.json
  - CHANGELOG.md
---
# Judge calibration: measure a judge against labelled cases, and set the eval thresholds from it

Stage 2, step 16 (`docs/PRODUCT_BACKLOG.md` › Stage 2): "calibrate the local judge (Falcon 3) and set the eval
thresholds against it". Owner decision 2 (launch plan, 2026-11-23): written instructions for calibrating the judge on
a new machine after installation.

## Problem

Every threshold the evals compare against assumes a grader nobody measured.

- `run-evals.py` and `evals_port.py` read `fail_below` from the judge role in `models.yaml` and say it must be
  "calibrated per judge" (`_registry_fail_below`, `docs/UserManual.md` › Changing the Judge Model). Nothing in the
  repository calibrates one. The framework default is 0.80 for every judge, and the `hybrid` profile's comment says
  so: "this is the framework default, not a measured value".
- `scripts/shadow-eval.py` decides pass or fail at a hard-coded `0.5` (lines 130, 197, 200). It reads no
  threshold at all, calibrated or not, so a strict judge fails good production output and a lenient one passes bad.
- `scripts/shadow-eval.py` treats a judge that did not answer as a failed span. `run_judge` returns `score: 0.0`
  with an `error` key when the judge returns nothing parseable (`eval_judge.py:160-176` records this happening
  with `falcon3:3b`). Shadow-eval then annotates the span `label: fail`, counts it in `failed`, and adds it to
  `shadow_evaluated_span_ids`, so it is never judged again. The portal's suggested-promotion list
  (`portal/lib/promotions.ts`) shows it as a production failure. An outage becomes a finding, permanently.
- On an 8 GB machine the judge is a small local model (Stage 2 on owned hardware). Small judges vary most in
  strictness and in whether they answer in JSON at all, which is exactly when an unmeasured threshold misleads.

## Approach

**`scripts/calibrate_judge.py`** (new, standard library plus the existing `scripts/` modules):

1. Reads a labelled set: a JSON list of cases (or an object whose `cases` is that list) `{id, input, reference_output, actual_output, label, why}` where
   `label` is `pass` or `fail`, decided by a person. Default `fixtures/judge_calibration_base.json`;
   `--cases PATH` takes a tenant's own. A case missing a field, a label other than pass/fail, a duplicate id, or a
   set with fewer than 4 cases of either label is refused before any judge call (exit 2, naming the case).
2. Judges every case with the judge the evals use — `_shared.judge_model()` (the `judge` role in `models.yaml`),
   or `--judge ID` for trying a candidate before declaring it — through the SAME prompt builders the suites use:
   - `shadow`: `shadow-eval.py`'s prompt, built by a new `shadow_prompt(input, output)` there, which the shadow
     loop also calls (one builder, so calibration measures exactly what shadow-eval asks);
   - `golden`: `eval_judge.judge_case(case, criteria)` with the repository's golden criteria
     (`fixtures_path(GOLDEN_CRITERIA_FILE)`, as `run-evals.py` resolves it).
   `--suite shadow|golden|both` (default both). Judge calls go through `run_judge` → `cost_router.call`, as the
   suites' calls do, at `JUDGE_TEMPERATURE`.
3. A verdict with an `error` key, or with no numeric `score`, is **not judged**: counted as an error, never
   compared with the label. One rule, `eval_judge.no_verdict(scored)`, used by calibration and by shadow-eval.
4. Per suite, from the judged cases only:
   - the decision threshold `t*` from a grid 0.05…0.95 (step 0.05) that maximises Cohen's kappa between
     `score >= t` and the labels; ties go to the middle of the tied run of thresholds (rounded down to the grid),
     so one noisy case does not swing it to an edge;
   - at `t*`: agreement, kappa, the confusion matrix, and the mean score over pass-labelled and fail-labelled cases.
   - **shadow** recommends `fail_below.shadow = t*` (shadow-eval judges one span at a time, so a per-case
     threshold is the right kind of number).
   - **golden** recommends `fail_below.golden` as a suite-average bar, since `run-evals.py` compares the suite's
     MEAN with it: the mean score over pass-labelled cases minus two standard errors of that mean, rounded down to
     0.05. A suite of acceptable outputs like these then clears the bar about 97 times in 100. If the mean over
     fail-labelled cases also clears it, the judge cannot separate the two and no bar is recommended.
5. The verdict is one of three, with its own exit code:
   - `calibrated` (0) — every case judged, and for each suite run kappa ≥ `--min-kappa` (default 0.6) and
     agreement ≥ `--min-agreement` (default 0.8);
   - `not fit` (1) — every case judged, but some suite falls short: this judge does not agree with people well
     enough for its scores to gate anything;
   - `could not determine` (2) — a judge call failed (unreachable, no parseable verdict). Partial is never
     calibrated; the report names the errored cases and the first error.
6. Prints the result and the exact YAML to put on the judge role, and with `--out PATH` writes a JSON report:
   judge id and resolved route (`judged_by`, `judged_by_route`), the set's sha256 and path, each criteria digest,
   the temperature, per-case scores, the per-suite figures and the verdict. It edits no file itself: declaring a
   threshold is the operator's act, in the file where the judge is declared.

**`scripts/shadow-eval.py`**:

- pass/fail at `fail_below.shadow` from the judge role (`run-evals`' `_registry_fail_below("shadow")`), falling
  back to 0.5 (today's value) when none is declared, and printing which it used. A bare-number `fail_below` is
  the golden suite's mean, not a shadow pass mark, so it leaves 0.5 in place and says so (amended for PR #123
  review R2, `pr123-review-fixes`);
- a verdict `no_verdict` names (an `error` key, no numeric score, or a score that is not finite or is outside
  [0, 1], R3) is an error: not annotated, not counted as failed, not added to
  `shadow_evaluated_span_ids` (so the next run judges it again).

**`fixtures/judge_calibration_base.json`**: 24 cases, 12 pass and 12 fail, labelled with a one-line
reason each. Half follow the reference example (`examples/oil-price-agent`: a price forecast as JSON), half are
general (a factual answer, a summary, an instruction followed or not). The fails are the kinds a judge must catch:
wrong fact, invented number, malformed or missing JSON, a refusal, an answer to a different question, an unsafe
instruction followed. A small set, so the result is a starting point: the guide says to add the tenant's own
cases, and `run-evals.py` itself calls 50+ cases "production-calibrated".

**Docs** (`docs/UserManual.md` › Calibrating the judge on a new machine, not gated): calibrating the judge on a new machine after installation,
step by step, for the owner's second-machine test.

## Pillars

- P1 applies — `.agent-rfc/designs/judge-calibration.md`, scoped above; Stage 2 step 16 (`docs/PRODUCT_BACKLOG.md`) and owner decision 2 are the requirement.
- P2 applies — reuses `judge_model`, `judge_case`, `run_judge`, `criteria_digest`, `_registry_fail_below`, `fixtures_path`; the shadow prompt moves into one builder both callers use; no new dependency (kappa is twelve lines of arithmetic).
- P3 n/a — a CLI run by an operator; it emits no spans of its own, and the judge calls it makes go through `cost_router`, which traces as it does for the suites.
- P4 applies — `test_calibrate_judge.py` with a stub judge: threshold choice, tie rule, kappa, errors kept out of the comparison, each verdict and exit code, set validation; `test_shadow_eval.py` gains: an errored verdict is not annotated, not counted failed and not marked evaluated (fails today), and the declared `fail_below.shadow` decides pass/fail (fails today).
- P7 applies — Python, type hints, standard library in `scripts/calibrate_judge.py`; no Pydantic model needed for a fixture read once (`load_cases` validates by hand with a named error per case, `test_an_unusable_set_is_refused_before_any_judge_call`).
- P8 n/a — no telemetry emitted by this change.
- P9 n/a — no orchestration.
- P10 applies — the judge's calls go through the same route every eval uses (`run_judge` → `scripts/cost_router.py`, resolving the `judge` role in the tenant's `models.yaml`); that eval path is not `agentsmith/llm_gateway.py`, which is an existing property of all evals, reported as a Stage 2 finding, not changed here.
- P11 applies — the labelled set and model outputs are data placed in the judge prompt by the existing builders; the fixture is repository content, a tenant's `--cases` file is the operator's own.
- P12 n/a — no credentials; the judge's key, if a cloud judge were declared, is read by `cost_router` as today.
- P13 applies — no threshold weakens by default: `scripts/shadow-eval.py` keeps 0.5 until a calibrated value is declared (`test_without_a_declared_threshold_the_pass_mark_stays_one_half`); the tool recommends, the operator declares; an errored judge no longer counts as a failed span, which removes false findings without hiding real ones (the span is judged again, `test_a_judge_error_is_not_a_failed_span`).
- P14 applies — `fixtures/judge_calibration_base.json` is pinned by its sha256 in every report (`cases_sha256`); changing a case changes the digest a stored calibration names. No existing baseline goes stale.
- P15 applies — three verdicts, three exit codes in `scripts/calibrate_judge.py`; "could not determine" (2) is distinct from "not fit" (1), and a report with errors never says calibrated (`test_one_errored_verdict_makes_the_run_undetermined_and_is_never_compared`, `test_a_judge_that_cannot_be_set_up_is_undetermined_not_unfit`).
- P16 applies — a judge call that fails is recorded per case and the run ends `could not determine`; nothing retries silently or substitutes another judge (no `degrade_to` on a judge, as the registry already says).

## Deviations

none

## Dependencies

none

## Levers

- `one-verdict` — the shadow prompt has one builder, used by shadow-eval and by calibration; golden goes through `judge_case`, as `run-evals.py` does.
- `outage-is-not-a-finding` — an errored verdict is never compared with a label, never annotated as a failure, never marked evaluated.
- `partial-is-not-complete` — any errored case makes the run `could not determine`.
- `identity-not-label` — the report binds the calibration to the judge's resolved route, the set's digest and the criteria digest, not to the name "judge".
- `declared-vs-enforced` — the tool recommends; the threshold takes effect only when declared on the judge role, where `run-evals`, `evals_port` and now shadow-eval read it.
- `guards-must-be-able-to-fail` — tests drive a stub judge that disagrees with the labels and one that errors, and check the verdict and exit code each time.
- `runnable-docs` — the guide's commands run as printed on a fresh install with Ollama and the judge pulled.
- `docs-match-behaviour` — CHANGELOG and the manual's judge section state the shadow threshold and the error handling.
