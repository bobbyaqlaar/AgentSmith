"""
examples/oil-price-agent/workflows/oil_price_workflow.py — Temporal reference
workflow for the oil price prediction pipeline.

Pipeline: IngestionAgent -> PredictionAgent -> DecisionAgent.

HITL triggers (see examples/oil-price-agent/agents/README.md):
  - Price anomaly > 3 standard deviations: pause workflow, alert ops team
  - Model confidence < 0.6: pause for human review before order

Actually subclasses agentsmith/workflows/base_workflow.py's BaseAgentWorkflow
(it didn't, for a while — this file used to reimplement the same
hitl_approved signal + wait_condition inline, which worked but meant this
"reference example" never actually demonstrated the base class it claimed
to be built on, and never exercised run_with_recoverable_step at all).
Two of the framework's patterns are demonstrated here, deliberately kept
distinct because they answer different questions:
  - An approve/reject gate for "should this prediction be acted on at
    all." `run_with_hitl_gate` is not used because it resumes by executing
    ONE named activity, and this pipeline's resume step is another
    framework method (run_with_recoverable_step, via _decide) rather than
    a single activity. The control flow therefore stays here — but the
    wait and the approval consume come from the base class's
    `await_hitl_approval`, which is the part that used to be copied.

    It was copied, and it carried the defect that copy existed to have:
    reading `self._hitl_approved` instead of consuming it, so one approval
    would satisfy every later gate. This file has one gate, so nothing
    broke here — but it is the reference a tenant pastes into their own
    repo, where a second gate is ordinary.
  - run_with_recoverable_step for "decide_action_activity rejected this
    specific payload" — e.g. a malformed action shape — demonstrating the
    CRM-style edit-and-replay pattern (docs/PRODUCT_ARCHIVE.md's HITL/DLQ
    redesign) on the order-placement step specifically, since that's the
    step a downstream system could plausibly reject on a bad field.

On a compliance profile the approval gate is `run_with_hitl_gate(...,
compliance=True)` instead (the `compliance` input, set by trigger_workflow.py):
a recorded request in the portal's HITL queue, answered only by a named
reviewer who did not ask for it.

This is a reference implementation: copy this directory into your own
tenant repository rather than deploying it from AgentSmith/examples
(§28).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

# agentsmith/ and agentsmith/workflows/ must already be on sys.path before this
# module is imported — done by the importer (worker.py for real deployment;
# test fixtures the same way), deliberately NOT here. This module defines
# the workflow class, which Temporal's sandbox re-imports for determinism
# validation — a sys.path.insert(..., Path(...).resolve()...) at this
# module's top level trips the sandbox's restriction on
# pathlib.Path.resolve() (confirmed by running it, not a guess).
from base_workflow import (
    BaseAgentWorkflow,
    _HAS_TEMPORAL,
    workflow,
)  # type: ignore

HITL_SIGNAL_TIMEOUT = timedelta(hours=24)


@dataclass
class OilPriceWorkflowInput:
    tenant_id: str
    workflow_run_id: str
    price_series: list
    # The requester's sign-in email. On a compliance profile the portal refuses a
    # reviewer deciding a request they made themselves.
    requested_by: str = ""
    # Whether the approval gate runs on the compliance profile: a recorded request
    # in the portal's HITL queue, answered only by a named reviewer. Decided by the
    # caller (trigger_workflow.py reads the profile) and passed in, because workflow
    # code must replay the same way forever — it reads no file and no environment.
    compliance: bool = False


@workflow.defn
class OilPricePredictionWorkflow(BaseAgentWorkflow):
    """
    Scheduled via `.agenticframework/schedules.yaml` (cron: "0 6 * * *", §25).
    Task queue: f"agent-tasks-{tenant_id}" (shared pool, partitioned by tenant.id).
    """

    def __init__(self) -> None:
        super().__init__()

    @workflow.run
    async def run(self, input: OilPriceWorkflowInput) -> dict:
        if not _HAS_TEMPORAL:
            raise RuntimeError(
                "temporalio is not installed. Run: pip install temporalio. "
                "See docs/DESIGN.md › Production Runtime for the production runtime spec."
            )

        ingestion = await workflow.execute_activity(
            "fetch_oil_price_activity",
            {"tenant_id": input.tenant_id, "price_series": input.price_series},
            start_to_close_timeout=timedelta(minutes=5),
        )

        prediction = await workflow.execute_activity(
            "run_prediction_activity",
            {**ingestion, "workflow_run_id": input.workflow_run_id, "requested_by": input.requested_by},
            start_to_close_timeout=timedelta(minutes=10),
        )

        if not prediction.get("needs_hitl"):
            return await self._decide(input.tenant_id, prediction)

        if input.compliance:
            # The gate on the compliance profile: a record is written before the
            # review is asked for, the request reaches the portal's HITL queue, and
            # only a named reviewer's decision about THIS input answers it
            # (`hitl_decide`, signed by the portal, delivered by the app's replay
            # webhook). Approved, it runs decide_action_activity directly; a payload
            # that activity rejects fails the run rather than parking it for an edit.
            result = await self.run_with_hitl_gate(
                None,
                prediction,
                "decide_action_activity",
                prediction,
                "dlq_enqueue_activity",
                gate_result=prediction,
                tenant_id=input.tenant_id,
                gate_id="prediction-approval-gate",
                compliance=True,
            )
            if isinstance(result, dict):
                return result
            return {"status": "rejected" if result.status == "failed" else result.status, **prediction}

        # Approve/reject gate. The WAIT and the CONSUME come from the base
        # class (await_hitl_approval); only the control flow around them is
        # local, which is the part run_with_hitl_gate cannot express for this
        # pipeline — see the module docstring.
        #
        # This used to hand-roll both halves: its own wait_condition on
        # `self._hitl_approved is not None`, and its own read of that field
        # afterwards. Reading rather than consuming is how one approval came to
        # satisfy every later gate in a workflow, and a reference example is the
        # worst place to keep a copy of a control-flow detail — it is what a
        # tenant pastes into their own repo.
        approved = await self.await_hitl_approval(
            "prediction-approval-gate", timeout=HITL_SIGNAL_TIMEOUT
        )
        if approved is None:
            return await workflow.execute_activity(
                "dead_letter_activity",
                {**prediction, "error": "hitl_timeout"},
                start_to_close_timeout=timedelta(minutes=5),
            )

        if not approved:
            return {"status": "rejected", **prediction}

        return await self._decide(input.tenant_id, prediction)

    async def _decide(self, tenant_id: str, prediction: dict) -> dict:
        """Edit-and-resume gate — decide_action_activity validates its
        payload shape (see activities.py) and can be corrected in place
        via the Ops Portal's DLQ view if a downstream order-system schema
        rejects it, rather than dead-lettering the whole prediction."""
        result = await self.run_with_recoverable_step(
            "decide_action_activity",
            prediction,
            tenant_id=tenant_id,
            gate_id="decide-action-gate",
            timeout=HITL_SIGNAL_TIMEOUT,
        )
        return (
            result
            if isinstance(result, dict)
            else {"status": "dead_letter", **prediction}
        )
