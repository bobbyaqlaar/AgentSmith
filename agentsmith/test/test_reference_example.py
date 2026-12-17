"""
agentsmith/test/test_reference_example.py — examples/oil-price-agent, the app a tenant copies,
without a model, a database or a Temporal server (.agent-rfc/designs/reference-example-on-owned-hardware.md).
"""

from __future__ import annotations

import ast
import asyncio
import importlib.util
import json
import sys
from pathlib import Path

import pytest

from agentsmith import compliance, llm_gateway

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / "examples" / "oil-price-agent"


def _load(name: str, path: Path):
    for p in (ROOT, EXAMPLE, EXAMPLE / "workflows"):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def activities():
    return _load("example_activities", EXAMPLE / "workflows" / "activities.py")


# ── The anomaly gate (S2-5) ──────────────────────────────────────────────────


def test_the_documented_outlier_trips_the_anomaly_gate(activities):
    # Measured over the whole series it was 1.79σ, and no 5-point series could ever pass 3σ.
    assert activities.is_price_anomaly([70, 71, 69, 72, 95])


@pytest.mark.parametrize("series", [[70, 71, 69, 72, 70.5], [80, 82, 84, 86, 87], [70, 95], [], [70]])
def test_an_ordinary_or_too_short_series_is_not_an_anomaly(activities, series):
    assert not activities.is_price_anomaly(series)


def test_a_move_off_a_flat_series_asks_a_human(activities):
    assert activities.is_price_anomaly([75, 75, 75, 76])
    assert not activities.is_price_anomaly([75, 75, 75, 75])


# ── Reading the model's answer (S2-6) ────────────────────────────────────────


@pytest.mark.parametrize(
    "text, expected",
    [
        ('{"prediction": 71.5, "confidence": 0.85}', (71.5, 0.85)),
        ('```json\n{"prediction": 71.5, "confidence": 0.85}\n```', (71.5, 0.85)),
        ('Here you go: {"prediction": 70, "confidence": 0.7}. Hope it helps.', (70.0, 0.7)),
        ("I cannot predict markets.", (95.0, 0.0)),
        ('{"forecast": "up"}', (95.0, 0.0)),
        ('{"prediction": "high", "confidence": 0.9}', (95.0, 0.0)),
    ],
)
def test_the_answer_is_read_from_its_json_object_or_asks_a_human(activities, text, expected):
    assert activities.parse_prediction(text, 95.0) == expected


def test_the_prediction_activity_states_its_data_class_and_carries_the_requester(activities, monkeypatch):
    calls: list[dict] = []
    answer = '```json\n{"prediction": 71.0, "confidence": 0.8}\n```'

    class _Gateway:
        def __init__(self, tenant_id):
            self.tenant_id = tenant_id

        async def complete(self, **kwargs):
            calls.append(kwargs)
            return llm_gateway.CompletionResult(
                text=answer, model_used="llama3.2:3b", input_tokens=1, output_tokens=1, cost_usd=0.0
            )

    monkeypatch.setattr(llm_gateway, "LLMGateway", _Gateway)
    monkeypatch.delenv("PREDICTION_DATA_CLASS", raising=False)
    payload = {"tenant_id": "t", "price_series": [70, 71, 69, 72, 95], "workflow_run_id": "wf-1",
               "requested_by": "requester@example.test"}
    out = asyncio.run(activities.run_prediction_activity(payload))
    assert calls[0]["data_class"] == "internal"
    assert out["requested_by"] == "requester@example.test"
    assert (out["prediction"], out["confidence"], out["is_anomaly"], out["needs_hitl"]) == (71.0, 0.8, True, True)
    assert out["marking_headers"]["X-AI-Generated"] == "true"
    header_mark = json.loads(out["marking_headers"]["X-AI-Provenance"])
    assert header_mark == out["provenance"]
    assert compliance.verify_marking(answer, header_mark)

    decided = asyncio.run(activities.decide_action_activity(out))
    assert decided["status"] == "success"
    assert decided["provenance"] == out["provenance"]
    assert decided["marking_headers"] == out["marking_headers"]

    monkeypatch.setenv("PREDICTION_DATA_CLASS", "confidential")
    asyncio.run(activities.run_prediction_activity({**payload, "workflow_run_id": "wf-2"}))
    assert calls[1]["data_class"] == "confidential"


def test_the_example_uses_package_imports_not_bare_runtime_modules():
    bare_runtime = {
        "base_workflow",
        "compliance",
        "config",
        "dead_letter",
        "environment",
        "idempotency",
        "llm_gateway",
        "moderation",
        "temporal_client",
        "tracing",
    }
    offenders: list[str] = []
    for path in sorted(EXAMPLE.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module in bare_runtime:
                offenders.append(f"{path.relative_to(ROOT)}:{node.lineno} from {node.module}")
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name in bare_runtime:
                        offenders.append(f"{path.relative_to(ROOT)}:{node.lineno} import {alias.name}")
    assert offenders == []


# ── The prediction span shadow evals judge (.agent-rfc/designs/shadow-evals-on-a-staging-run.md) ──

_ANSWER = '{"prediction": 71.0, "confidence": 0.8}'


def _predict(activities, monkeypatch, spans, environment: str, traced: str | None):
    class _Gateway:
        def __init__(self, tenant_id):
            self.tenant_id = tenant_id

        async def complete(self, **kwargs):
            return llm_gateway.CompletionResult(
                text=_ANSWER, model_used="llama3.2:3b", input_tokens=1, output_tokens=1, cost_usd=0.0
            )

    monkeypatch.setattr(llm_gateway, "LLMGateway", _Gateway)
    monkeypatch.setenv("ENVIRONMENT", environment)
    if traced is None:
        monkeypatch.delenv("PREDICTION_TRACE_PAYLOADS", raising=False)
    else:
        monkeypatch.setenv("PREDICTION_TRACE_PAYLOADS", traced)
    asyncio.run(activities.run_prediction_activity(
        {"tenant_id": "t", "price_series": [70, 71, 69, 72, 95], "workflow_run_id": f"wf-{environment}-{traced}"}))
    found = [s for s in spans.get_finished_spans() if s.name == "agent.prediction"]
    assert len(found) == 1
    return dict(found[0].attributes)


def test_the_prediction_span_carries_no_payload_by_default(activities, monkeypatch, spans):
    attrs = _predict(activities, monkeypatch, spans, "staging", None)
    assert attrs["tenant.id"] == "t"
    # S2-22: `environment` may be stamped on every span when AgentIdentityProcessor
    # is active; the example's own PREDICTION_TRACE_PAYLOADS opt-in stays off by default.
    assert not {"input.value", "output.value"} & set(attrs)


def test_opted_in_on_staging_the_span_carries_what_shadow_evals_judge(activities, monkeypatch, spans):
    attrs = _predict(activities, monkeypatch, spans, "staging", "1")
    assert attrs["environment"] == "staging"
    assert "[70, 71, 69, 72, 95]" in attrs["input.value"]
    assert attrs["output.value"] == _ANSWER


def test_a_production_run_records_no_payload_even_when_asked(activities, monkeypatch, spans):
    # The example's own opt-in never duplicates payloads in production (gateway
    # spans carry redacted production payloads directly from 4.1.1, S2-1);
    # `environment` may be stamped by AgentIdentityProcessor (S2-22).
    attrs = _predict(activities, monkeypatch, spans, "production", "1")
    assert not {"input.value", "output.value"} & set(attrs)


# ── The approval gate (S2-7) ─────────────────────────────────────────────────


@pytest.fixture()
def workflow_module(monkeypatch):
    module = _load("example_oil_price_workflow", EXAMPLE / "workflows" / "oil_price_workflow.py")
    executed: list[str] = []

    class _Workflow:
        async def execute_activity(self, name, payload, **_kwargs):
            executed.append(name)
            if name == "fetch_oil_price_activity":
                return {"tenant_id": payload["tenant_id"], "price_series": payload["price_series"]}
            if name == "run_prediction_activity":
                return {"tenant_id": payload["tenant_id"], "prediction": 71.0, "confidence": 0.8,
                        "is_anomaly": True, "needs_hitl": True, "requested_by": payload["requested_by"]}
            return {"ran": name}

    monkeypatch.setattr(module, "workflow", _Workflow())
    monkeypatch.setattr(module, "_HAS_TEMPORAL", True)
    module.executed = executed
    return module


def _input(module, **overrides):
    fields = {"tenant_id": "t", "workflow_run_id": "wf-1", "price_series": [70, 71, 69, 72, 95]}
    return module.OilPriceWorkflowInput(**{**fields, **overrides})


def test_on_a_profile_the_gate_is_a_recorded_request_for_a_named_reviewer(workflow_module, monkeypatch):
    wf = workflow_module.OilPricePredictionWorkflow()
    gates: list[tuple[tuple, dict]] = []

    async def gate(*args, **kwargs):
        gates.append((args, kwargs))
        return {"status": "success"}

    monkeypatch.setattr(wf, "run_with_hitl_gate", gate)
    monkeypatch.setattr(wf, "await_hitl_approval", lambda *a, **k: pytest.fail("the unaddressed signal was awaited"))
    result = asyncio.run(wf.run(_input(workflow_module, requested_by="requester@example.test", compliance=True)))

    assert result == {"status": "success"}
    (args, kwargs), = gates
    assert kwargs["compliance"] is True and kwargs["tenant_id"] == "t"
    assert kwargs["gate_result"]["requested_by"] == "requester@example.test"
    assert args[2] == "decide_action_activity" and args[4] == "dlq_enqueue_activity"


def test_off_a_profile_the_gate_is_the_signal_it_always_was(workflow_module, monkeypatch):
    wf = workflow_module.OilPricePredictionWorkflow()

    async def approve(gate_id, timeout=None):
        return True

    decided: list[dict] = []

    async def decide(tenant_id, prediction):
        decided.append(prediction)
        return {"status": "success"}

    monkeypatch.setattr(wf, "await_hitl_approval", approve)
    monkeypatch.setattr(wf, "_decide", decide)
    monkeypatch.setattr(wf, "run_with_hitl_gate", lambda *a, **k: pytest.fail("a compliance gate was opened"))
    assert asyncio.run(wf.run(_input(workflow_module))) == {"status": "success"}
    assert len(decided) == 1


def test_the_worker_registers_what_the_profile_gate_executes():
    tree = ast.parse((EXAMPLE / "worker.py").read_text())
    registered = {
        elt.id
        for node in ast.walk(tree)
        if isinstance(node, ast.keyword) and node.arg == "activities" and isinstance(node.value, ast.List)
        for elt in node.value.elts
        if isinstance(elt, ast.Name)
    }
    assert {"compliance_record_activity", "dlq_enqueue_activity", "run_prediction_activity"} <= registered


# ── The tenant's declarations (S2-8, moderation, models) ─────────────────────


def test_the_example_declares_a_current_framework_and_its_moderator():
    import yaml

    tenant = yaml.safe_load((EXAMPLE / ".agenticframework" / "tenant.yaml").read_text())
    assert str(tenant["framework"]["version"]).split(".")[0] == "4"
    module_name, _, attr = tenant["moderation"]["hook"].partition(":")
    moderation = _load("example_moderation", EXAMPLE / Path(*module_name.split(".")).with_suffix(".py"))
    classify = getattr(moderation, attr)
    assert classify('{"prediction": 71.0, "confidence": 0.8}').allowed
    refused = classify("See https://example.com for the forecast")
    assert not refused.allowed and refused.reasons == ["link"]


def test_every_role_in_the_example_registry_is_local():
    import yaml

    models = yaml.safe_load((EXAMPLE / "models.yaml").read_text())["models"]
    assert {"validator", "judge"} <= set(models)
    for role, cfg in models.items():
        assert cfg["provider"] == "ollama", role
        assert cfg["cost_per_input_token"] == 0 == cfg["cost_per_output_token"], role
        assert cfg["degrade_to"] in (None, *models), role
    assert models["judge"]["degrade_to"] is None
    assert models["judge"]["id"] not in {cfg["id"] for role, cfg in models.items() if role != "judge"}
