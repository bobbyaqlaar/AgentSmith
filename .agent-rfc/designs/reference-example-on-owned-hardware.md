---
status: active
scope:
  - examples/oil-price-agent/**
  - agentsmith/test/test_reference_example.py
  - scripts/test/test_documented_env_vars_exist.py
  - CHANGELOG.md
---
# The reference example runs on owned hardware, and reaches the portal's HITL queue

Stage 2 (`docs/PRODUCT_BACKLOG.md` › Stage 2, steps 16–17; owner decision 21: Wednesday's proof uses
`examples/oil-price-agent`). Findings S2-5 to S2-8 in the same file.

## Problem

Running the example on a Mac with local models only (2026-11-23) found four defects. A tenant copies this
directory, so each one propagates.

- **S2-5 — the anomaly gate can never fire.** `run_prediction_activity` computes the mean and σ over the whole
  series INCLUDING the latest price, then asks whether the latest is beyond 3σ. With n points the largest
  possible z-score is (n−1)/√n: 1.79 for the default five points, so `[70, 71, 69, 72, 95]` — documented as "the
  deliberate HITL-triggering outlier" — is not an anomaly. It needs 11 or more points to ever fire.
- **S2-6 — fenced JSON reads as zero confidence.** `json.loads(result.text)` fails on a ```` ```json ```` block,
  which small local models write; the fallback sets confidence 0.0, so the HITL gate trips for the wrong reason.
  On a 5-point series that is the ONLY reason it ever trips, which hid S2-5.
- **S2-7 — the gate cannot reach the portal.** The example waits on the unaddressed `hitl_approved` signal
  (`await_hitl_approval`). The portal's HITL queue shows only gates opened with `run_with_hitl_gate(...,
  compliance=True)`, which record the request, carry `requested_by` (a sign-in email, so nobody approves their own
  request) and accept only a named reviewer's decision (`hitl_decide`). The worker registers neither
  `compliance_record_activity` nor `dlq_enqueue_activity`, which that path executes.
- **S2-8 — a false version warning.** `tenant.yaml` declares `framework.version: "1.0.0"`; every start warns of
  a MAJOR boundary against 4.x.

And the walkthrough (`docs/UserManual.md` › Run the reference example app end to end) copies
`agentsmith/models.yaml`, whose `local` profile names four models a fresh machine has not pulled.

## Approach

**Activities** (`workflows/activities.py`):
- the anomaly test compares the latest price with the TRAILING series (all points before it): mean and σ of
  `series[:-1]`, needing at least two of them; `[70, 71, 69, 72, 95]` is then 21.9σ out and trips the gate, as
  its documentation always said. A perfectly flat trailing series has no spread, so any move off it asks a human
  (the old code could never flag one);
- the model's answer is parsed by `_parse_prediction(text)`: the outermost `{…}` in the text, so a fenced block
  parses; anything else is `(latest, 0.0)` as today;
- the gateway call passes `data_class` (from `PREDICTION_DATA_CLASS`, default `internal`, since a price series is
  not personal data), which the compliance profile requires on every call; a deployment that wants the boundary
  check and the model-call record sets a classified value;
- the result carries `requested_by` through from the workflow input.

**Workflow** (`workflows/oil_price_workflow.py`): the input gains `requested_by: str = ""` and
`compliance: bool = False` (defaults keep every existing caller working). With `compliance`, the gate is
`run_with_hitl_gate(None, prediction, "decide_action_activity", prediction, "dlq_enqueue_activity",
gate_result=prediction, tenant_id=…, gate_id="prediction-approval-gate", compliance=True)`; without it, the
existing `await_hitl_approval` path and `_decide` are unchanged, so `resolve_hitl.py` keeps working. The flag is
an input, not read inside the workflow, because workflow code must replay the same way forever (the reason
`run_with_hitl_gate` takes `compliance` as an argument).

**Worker** registers `compliance_record_activity` and `dlq_enqueue_activity` beside the domain activities.

**Trigger** (`trigger_workflow.py`): `WORKFLOW_ID` and `REQUESTED_BY` from the environment (defaults as today),
and `compliance = agentsmith.compliance.profile_active()`, decided once, outside the workflow.

**Tenant files**: `tenant.yaml` declares `framework.version: "4.1.0"` and the moderation hook
(`moderation.hook: agents.moderation:classify_output`) — `agents/moderation.py`, a deterministic local check
(no link, no e-mail address, no credential-shaped string, bounded length), which a compliance profile requires;
`models.yaml` binds every role to a local Ollama model (validator/fast `phi4-mini`, architect/developer
`qwen3:4b`, judge `gemma3:4b` with the `fail_below` its calibration recommended, no degrade step off the
machine), copied by the walkthrough instead of the framework registry. The judge was `falcon3:3b` until
calibration on the Stage 2 Mac (2026-11-26): it gave no verdict to 19 of 48 calls, so it cannot be one there
(S2-15).

**Stage 2 step 1** (`docs/UserManual.md`): Ollama's server is started directly with `OLLAMA_NO_CLOUD=1`, since the
Ollama app overrides it (S2-16); `scripts/test/test_documented_env_vars_exist.py` allowlists the name, which Ollama
reads and AgentSmith does not.

## Pillars

- P1 applies — `.agent-rfc/designs/reference-example-on-owned-hardware.md`; Stage 2 steps 16–17 and findings S2-5..S2-8 in `docs/PRODUCT_BACKLOG.md` are the requirement.
- P2 applies — uses `run_with_hitl_gate`, `compliance_record_activity`, `dlq_enqueue_activity`, `profile_active`, the declared-moderation loader; no new dependency; the example stays a copyable reference.
- P3 applies — no new execution path emits spans of its own; the gateway call keeps its span, and with a classified `PREDICTION_DATA_CLASS` the profile records the model call with its host.
- P4 applies — `agentsmith/test/test_reference_example.py`: the default series trips the anomaly gate and a steady one does not (the first fails today); fenced, plain and unusable answers parse as designed (fenced fails today); the activity passes `data_class` and `requested_by`; the workflow opens a compliance gate with `requested_by` when asked, and keeps the old path otherwise; the worker registers both activities; the moderation hook refuses a link and passes a forecast.
- P7 applies — Python, async activities in `examples/oil-price-agent/workflows/activities.py`; `OilPriceWorkflowInput` stays a dataclass with defaults, so existing callers keep working (`test_off_a_profile_the_gate_is_the_signal_it_always_was`).
- P8 n/a — no telemetry change.
- P9 applies — Temporal, as before (`examples/oil-price-agent/worker.py`); the compliance flag is workflow input set by `trigger_workflow.py`, so replay is deterministic (`test_on_a_profile_the_gate_is_a_recorded_request_for_a_named_reviewer`).
- P10 applies — the call goes through `agentsmith/llm_gateway.py`; the example's `models.yaml` binds every role to the tenant's local Ollama.
- P11 applies — the model's answer is untrusted: parsed for one JSON object, numbers coerced with `float`, anything else is zero confidence (which asks a human).
- P12 n/a — no credential; `models.yaml` carries none, Ollama needs none.
- P13 applies — no gate weakens: the anomaly test becomes able to fire (`test_the_documented_outlier_trips_the_anomaly_gate`); zero-confidence still asks a human (`test_the_answer_is_read_from_its_json_object_or_asks_a_human`); the compliance path is stricter than the old signal.
- P14 n/a — no baseline or golden pins the example's output.
- P15 applies — an unparseable answer stays confidence 0.0 in `parse_prediction`, which means "ask a human", not "no anomaly" (`test_the_answer_is_read_from_its_json_object_or_asks_a_human`).
- P16 applies — on a HITL timeout the compliance path dead-letters through `dlq_enqueue_activity` (registered now); the old path keeps `dead_letter_activity`.

## Deviations

none

## Dependencies

none

## Levers

- `implemented-not-invoked` — the worker registers the activities the compliance path executes; a test reads the registration.
- `guards-must-be-able-to-fail` — the anomaly guard is shown to fire on the documented outlier and not on a steady series.
- `outage-is-not-a-finding` — an unparseable model answer is not read as "no anomaly"; it asks a human.
- `docs-match-behaviour` — the walkthrough copies the example's `models.yaml`, and the README's claim about the outlier becomes true.
- `fix-the-class-not-the-case` — the kind is "a statistic computed over the point it judges"; the example has one such test; `agentsmith/` has no other z-score.
