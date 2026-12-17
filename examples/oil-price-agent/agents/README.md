# Oil Price Agent — Domain Agents

## Architecture

```
IngestionAgent  →  PredictionAgent  →  DecisionAgent
      │                  │                  │
   Fetches            Runs ML            Places
   price data         model              order /
   from APIs          forecast           alerts
```

## HITL Triggers

- Price anomaly > 3 standard deviations from the prices before it: pause workflow, alert ops team
- Model confidence < 0.6: pause for human review before order

## Temporal Workflow

See `../workflows/oil_price_workflow.py` and `../workflows/activities.py`.
`OilPricePredictionWorkflow` actually subclasses
`agentsmith/workflows/base_workflow.py`'s `BaseAgentWorkflow` (§25) — not just
"follows the same shape," it inherits the `hitl_approved` signal directly
and demonstrates both of the framework's HITL patterns:
- The price-anomaly/low-confidence gate above waits via the inherited
  `await_hitl_approval(gate_id)`, which consumes the approval so it cannot
  also satisfy a later gate. On a compliance profile (`trigger_workflow.py`
  passes `compliance=True` when the app is on one) it is
  `run_with_hitl_gate(..., compliance=True)` instead: the request is recorded,
  appears in the portal's HITL queue with who asked (`REQUESTED_BY`), and only
  a different, named reviewer's decision answers it. `run_with_hitl_gate` itself is not used here
  because it resumes by executing one named activity, and this pipeline's
  resume step is another framework method (`run_with_recoverable_step`).
  The control flow stays in the workflow; the wait and the consume do not.
- The order-placement step (`decide_action_activity`) is wrapped in
  `run_with_recoverable_step` — a malformed payload (missing/wrong-typed
  `prediction`/`confidence` fields, the same class of error as the
  framework's CRM hallucinated-field-name example) parks the workflow
  alive for a human to correct via the Ops Portal's DLQ view, rather than
  failing the run.

Opt-in self-correction: tenant workflows that call
`run_with_self_correction` must also register
`self_correct_payload_activity` on their Temporal worker alongside their
domain activities. This oil-price example keeps the existing
human-editable `run_with_recoverable_step` path registered locally.

Worker bootstrap: `../worker.py`. Cron schedule: `../.agenticframework/schedules.yaml`.

## Status

Phase 2 — reference Temporal workflow implemented (ingestion/prediction/decision
activities, HITL approve/reject gate + edit-and-resume gate, DLQ timeout).
Domain logic (real price feed, real forecasting model, real order placement)
is left as TODOs for the tenant fork — see inline
`# TODO (tenant implementation)` markers in `../workflows/activities.py`.
