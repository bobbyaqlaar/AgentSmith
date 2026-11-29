---
status: active
scope:
  - examples/oil-price-agent/**
  - agentsmith/test/test_reference_example.py
  - scripts/shadow-eval.py
  - scripts/test/test_shadow_eval.py
  - scripts/test/test_documented_env_vars_exist.py
  - docs/UserManual.md
  - docs/PRODUCT_BACKLOG.md
  - CHANGELOG.md
---
# Shadow evals on a staging run of the reference example

Stage 2, step 17 (`docs/PRODUCT_BACKLOG.md` › Stage 2): shadow evals over a run, one case promoted. Finding S2-1
in the same file. Owner's call, 2026-11-27: option C, a labelled workaround for this proof; option A (the
gateway's own spans carry judgeable payloads in production) is the first 4.2.0 item.

## Problem

Shadow evals cannot judge anything the reference example emits (S2-1, checked on live spans 2026-11-23):

- `scripts/shadow-eval.py` keeps a span only when its OWN attributes carry `environment == "production"` and both
  `input.value` and `output.value`. The gateway's `llm.<role>` spans carry tokens, model and cost, no payload, and
  `environment` is on the Resource (`agentsmith/tracing.py` `resource_attributes`), not on the span. It samples
  zero spans.
- In production the redactor (`agentsmith/trace_redactor.py`) cuts each payload to 50 characters and keeps the
  full text only in the encrypted HITL blob, which shadow-eval does not read. A production payload, had there been
  one, would be judged on 50 characters.
- The portal's suggested promotions (`portal/lib/promotions.ts`) list `shadow_eval` failures with their
  `input.value`/`output.value`, so promotion is blocked the same way.

## Approach

- **The example's prediction step records its own span** (`agent_span("prediction", …)` from
  `agentsmith/tracing.py`), always, with the step's tenant and kind. When the deployment opts in
  (`PREDICTION_TRACE_PAYLOADS=1`, default off) AND the environment is not production, the span also carries the
  prompt as `input.value`, the model's answer as `output.value`, and `environment` (the value
  `agentsmith.environment.get_environment()` returns, the same one the Resource carries). `input.value` and
  `output.value` are the names the redactor already scrubs, so a staging run exports them pattern-scrubbed, and no
  new, unscrubbed channel exists. In production the span carries no payload, whatever the setting: a 50-character
  payload would be judged as if it were the answer.
- **Shadow-eval selects by environment**: `--environment` (default `production`, so every existing caller is
  unchanged) names the span `environment` it samples, one of the three canonical values
  `agentsmith/environment.py` resolves to (`production`, `staging`, `development`); anything else is refused
  (argparse exit 2; `ValueError` from `run_shadow_eval`), not read as production. The fetch is `_fetch_spans(since_hours,
  environment)`. The run prints which environment it sampled.
- **Labelled, not hidden**: the manual's Stage 2 section runs the example with `ENVIRONMENT=staging` and
  `PREDICTION_TRACE_PAYLOADS=1`, then `shadow-eval.py --environment staging`, then reads the failure in the portal
  and promotes it with `agentsmith promote`; it says in so many words that shadow evals on production-redacted
  traces are not possible yet (S2-1, option A). The CHANGELOG says the same.
- **Amended (PR #123 review R1, `pr123-review-fixes`):** the label was on the console and in the docs only. The
  `shadow_eval` annotation now records the sampled `environment` in its metadata, the portal's Suggested
  promotions shows it as a badge, and a promoted golden case records its `source`.
- Nothing in `agentsmith/llm_gateway.py` or the redactor changes.

## Pillars

- P1 applies — `.agent-rfc/designs/shadow-evals-on-a-staging-run.md`; the requirement is Stage 2 step 17 and S2-1 in `docs/PRODUCT_BACKLOG.md`.
- P2 applies — reuses `agentsmith.tracing.agent_span`, the redactor's payload names (`TOOL_INPUT_ATTRIBUTE`/`TOOL_OUTPUT_ATTRIBUTE`), `agentsmith.environment.get_environment`, and shadow-eval's judge path (`eval_judge.run_judge`); no new dependency.
- P3 applies — the example gains a `agent.prediction` span around the gateway call (`examples/oil-price-agent/workflows/activities.py`); shadow-eval's annotation path is unchanged (`_annotate_shadow_result`).
- P4 applies — `agentsmith/test/test_reference_example.py`: off by default no payload; opted in on staging the span carries the prompt, the answer and `environment`; on production no payload even opted in. `scripts/test/test_shadow_eval.py`: the default samples production only; `--environment staging` samples staging only; an unknown environment is refused.
- P7 applies — Python; `run_shadow_eval` gains a trailing `environment="production"` keyword, so existing callers are unchanged (`scripts/test/test_shadow_eval.py`).
- P8 applies — the span uses the OpenInference payload names Phoenix already reads (`portal/lib/promotions.ts` reads `input.value`/`output.value`); no wire change.
- P9 applies — Temporal, unchanged: the span is opened inside the activity, never in workflow code (`examples/oil-price-agent/workflows/activities.py`).
- P10 applies — the call still goes through `agentsmith/llm_gateway.py`; routing untouched.
- P11 applies — the payloads are the prompt and the model's answer, untrusted; they go only on the names `agentsmith/trace_redactor.py` scrubs (`_PAYLOAD_ATTRIBUTES`), and the judge reads them as data through `shadow_prompt`.
- P12 applies — no credential; a payload that holds a credential-shaped string is stripped by the staging profile (`agentsmith/trace_redactor.py`).
- P13 applies — no gate weakens: shadow-eval's default stays production (`test_the_default_samples_production_spans_only`), and production payloads stay off (`test_a_production_run_records_no_payload_even_when_asked`).
- P14 n/a — no baseline or golden is re-pinned; promotion writes the tenant's own golden set, by a person.
- P15 applies — an unknown `--environment` is refused (exit 2), not read as production (`test_an_unknown_environment_is_refused`); a span with no payload is skipped, as today.
- P16 applies — turning the setting off removes the payloads; the span stays and the run is unaffected, since tracing fails open (`agentsmith/tracing.py` `agent_span`).

## Deviations

none

## Dependencies

none

## Levers

- `declared-vs-enforced` — the setting is documented off by default, and production refuses it in code, tested.
- `screens-tell-the-truth` — shadow-eval prints the environment it sampled; the manual says production traces cannot be judged yet.
- `guards-must-be-able-to-fail` — the production refusal and the unknown-environment refusal each have a test that fails without them.
- `fix-the-class-not-the-case` — the kind is "an eval reads a payload no emitter writes"; the class fix is option A (S2-1, first 4.2.0 item); this design is the labelled case fix, and says so.
- `docs-match-behaviour` — the manual's Stage 2 commands are the ones the live run used.
