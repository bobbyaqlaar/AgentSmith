"""
test_shadow_eval.py — no-network regression coverage for shadow-eval.py's
sampling determinism and the shared eval_judge.py prompt shape (P1c). The
live end-to-end path (real Phoenix spans -> sample -> judge -> annotate)
was verified manually against a running Phoenix instance during
implementation; this is the CI-safe regression layer on top of that.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).parent.parent
sys.path.insert(0, str(SCRIPTS_DIR))


def _load_shadow_eval():
    from _shared import load_script

    return load_script("shadow-eval")


def test_sample_is_deterministic_across_runs():
    se = _load_shadow_eval()
    spans = [{"context": {"span_id": f"span{i:04d}"}} for i in range(500)]
    first = {s["context"]["span_id"] for s in se._sample(spans, 0.05)}
    second = {s["context"]["span_id"] for s in se._sample(spans, 0.05)}
    assert first == second


def test_sample_rate_roughly_matches_requested_fraction():
    se = _load_shadow_eval()
    spans = [{"context": {"span_id": f"span{i:05d}"}} for i in range(5000)]
    sampled = se._sample(spans, 0.05)
    fraction = len(sampled) / len(spans)
    assert 0.03 < fraction < 0.07


def test_sample_disjoint_at_zero_and_full_rate():
    se = _load_shadow_eval()
    spans = [{"context": {"span_id": f"span{i:04d}"}} for i in range(100)]
    assert se._sample(spans, 0.0) == []
    assert len(se._sample(spans, 1.0)) == len(spans)


def test_judge_prompt_includes_no_reference_marker_for_shadow_cases():
    from eval_judge import judge_prompt

    prompt = judge_prompt(
        instructions="Judge correctness.",
        historical_text="(none)",
        input_text="What is 2 + 2?",
        expected_tool="any",
        reference_output="(none — production span, judged from first principles)",
        actual_output="4",
    )
    assert "What is 2 + 2?" in prompt
    assert "4" in prompt
    assert "judged from first principles" in prompt


# ── Thresholds and judge errors (.agent-rfc/designs/judge-calibration.md) ──────


def _run_with(monkeypatch, verdict: dict, declared_shadow_bar, environment: str = "production"):
    """run_shadow_eval over one span with I/O from `environment`, judged by a stub."""
    se = _load_shadow_eval()
    span = {"context": {"span_id": "span-1"},
            "attributes": {"environment": environment, "input.value": "q", "output.value": "a"}}
    annotations: list[tuple[str, dict, float]] = []
    saved: dict = {}
    monkeypatch.setattr(se, "_fetch_spans", lambda since_hours, environment="production": [span])
    monkeypatch.setattr(se, "_sample", lambda spans, rate: spans)
    monkeypatch.setattr(se, "_resolve_judge_model", lambda: "stub-judge")
    monkeypatch.setattr(se, "_load_sync_state", lambda: {})
    monkeypatch.setattr(se, "_save_sync_state", lambda state: saved.update(state))
    environments: list[str] = []

    def annotate(span_id, scored, pass_mark=0.5, environment="production"):
        annotations.append((span_id, scored, pass_mark))
        environments.append(environment)

    monkeypatch.setattr(se, "_annotate_shadow_result", annotate)
    import eval_judge
    monkeypatch.setattr(eval_judge, "run_judge", lambda prompt, model: dict(verdict))
    import _shared
    from _shared import load_script
    # The registry is the stub's, not whatever models.yaml this checkout holds.
    monkeypatch.setattr(_shared, "load_registry", lambda *a, **k: {})
    monkeypatch.setattr(load_script("run-evals"), "_registry_fail_below",
                        lambda suite: declared_shadow_bar if suite == "shadow" else None)
    stats = se.run_shadow_eval(sample_rate=1.0, environment=environment)
    stats["annotated_as"] = environments
    return stats, annotations, saved


def test_a_judge_error_is_not_a_failed_span(monkeypatch):
    stats, annotations, saved = _run_with(
        monkeypatch, {"score": 0.0, "error": "judge 'x' returned no parseable JSON verdict"}, None)
    assert stats["errors"] == 1 and stats["failed"] == 0 and stats["judged"] == 0
    assert annotations == []  # nothing for the portal's promotion queue
    assert "span-1" not in saved.get("shadow_evaluated_span_ids", [])  # judged again next run


def test_the_declared_shadow_threshold_decides_pass_or_fail(monkeypatch):
    stats, annotations, _ = _run_with(monkeypatch, {"score": 0.6}, 0.7)
    assert stats["failed"] == 1  # 0.6 passed at the old fixed 0.5
    assert annotations[0][2] == 0.7


def test_without_a_declared_threshold_the_pass_mark_stays_one_half(monkeypatch):
    stats, annotations, _ = _run_with(monkeypatch, {"score": 0.6}, None)
    assert stats["failed"] == 0 and annotations[0][2] == 0.5


def test_a_verdict_without_a_score_is_not_a_failed_span(monkeypatch):
    stats, annotations, _ = _run_with(monkeypatch, {"quality_notes": "looks fine"}, None)
    assert stats["errors"] == 1 and stats["failed"] == 0 and annotations == []


def test_no_verdict_names_errors_and_missing_scores_only():
    from eval_judge import no_verdict

    assert no_verdict({"score": 0.0}) is None  # a real zero is a verdict
    assert no_verdict({"score": 1}) is None
    assert "boom" in no_verdict({"score": 0.0, "error": "boom"})
    assert no_verdict({"score": "0.9"}) and no_verdict({"score": True}) and no_verdict({})


@pytest.mark.parametrize("score", [float("nan"), float("inf"), float("-inf"), -1, -0.01, 1.01, 8, 10])
def test_a_score_off_the_zero_to_one_scale_is_not_a_verdict(score):
    # PR #123 review R3: a judge answering 8 on a 0-10 scale cleared every threshold,
    # and NaN (which json.loads reads) was annotated `fail` with NaN in the body.
    from eval_judge import no_verdict

    assert no_verdict({"score": score})


@pytest.mark.parametrize("score", [float("nan"), float("inf"), float("-inf")])
def test_a_non_finite_score_is_named_as_such(score):
    # "outside 0-1" would be true of NaN only by accident of comparison; the reason says what it is.
    from eval_judge import no_verdict

    assert "not a finite number" in no_verdict({"score": score})


@pytest.mark.parametrize("score", [0, 0.0, 0.5, 1, 1.0])
def test_a_score_on_the_scale_is_a_verdict(score):
    from eval_judge import no_verdict

    assert no_verdict({"score": score}) is None


def test_an_off_scale_score_is_not_annotated(monkeypatch):
    stats, annotations, _ = _run_with(monkeypatch, {"score": 8}, None)
    assert stats["errors"] == 1 and stats["judged"] == 0 and annotations == []


# ── A bare fail_below is the golden suite's mean, not a pass mark (PR #123 review R2) ──


def _threshold_with(monkeypatch, registry: dict):
    import _shared

    monkeypatch.setattr(_shared, "load_registry", lambda *a, **k: registry)
    return _load_shadow_eval().shadow_threshold()


def test_a_bare_fail_below_is_not_a_shadow_pass_mark(monkeypatch):
    mark, source = _threshold_with(monkeypatch, {"judge": {"fail_below": 0.80}})
    assert mark == 0.5
    assert "bare" in source and "fail_below.shadow" not in source.split("—")[0]


def test_a_declared_shadow_mark_is_read_from_the_mapping(monkeypatch):
    assert _threshold_with(monkeypatch, {"judge": {"fail_below": {"shadow": 0.7, "golden": 0.9}}}) == (
        0.7, "fail_below.shadow on the judge role")


def test_a_mapping_without_shadow_keeps_one_half(monkeypatch):
    assert _threshold_with(monkeypatch, {"judge": {"fail_below": {"golden": 0.9}}})[0] == 0.5


# ── Which environment is sampled (.agent-rfc/designs/shadow-evals-on-a-staging-run.md) ──


def _phoenix_with(monkeypatch, se):
    spans = [
        {"context": {"span_id": "p"}, "attributes": {"environment": "production"}},
        {"context": {"span_id": "s"}, "attributes": {"environment": "staging"}},
        {"context": {"span_id": "none"}, "attributes": {}},
    ]
    monkeypatch.setattr(se, "_phoenix_get", lambda path, params=None: {"data": spans})


def test_the_default_samples_production_spans_only(monkeypatch):
    se = _load_shadow_eval()
    _phoenix_with(monkeypatch, se)
    assert [s["context"]["span_id"] for s in se._fetch_spans(24.0)] == ["p"]


def test_a_named_environment_samples_that_environment_only(monkeypatch):
    se = _load_shadow_eval()
    _phoenix_with(monkeypatch, se)
    assert [s["context"]["span_id"] for s in se._fetch_spans(24.0, "staging")] == ["s"]
    seen: list[str] = []
    monkeypatch.setattr(se, "_fetch_spans", lambda since_hours, environment: seen.append(environment) or [])
    monkeypatch.setattr(se, "_resolve_judge_model", lambda: "stub-judge")
    from _shared import load_script
    monkeypatch.setattr(load_script("run-evals"), "_registry_fail_below", lambda suite: None)
    se.run_shadow_eval(sample_rate=1.0, environment="staging")
    assert seen == ["staging"]


def test_an_unknown_environment_is_refused(monkeypatch):
    # "prod" read as production, or as nothing, would be a run that judged what nobody asked for.
    import subprocess

    se = _load_shadow_eval()
    with pytest.raises(ValueError, match="not one of"):
        se.run_shadow_eval(environment="prod")
    script = Path(__file__).resolve().parents[1] / "shadow-eval.py"
    done = subprocess.run([sys.executable, str(script), "--environment", "prod"], capture_output=True, text=True,
                          check=False)
    assert done.returncode == 2 and "invalid choice" in done.stderr



# ── The verdict carries its environment (PR #123 review R1) ──────────────────


def test_the_annotation_names_the_environment_it_was_sampled_from(monkeypatch):
    se = _load_shadow_eval()
    posted: list[dict] = []
    monkeypatch.setattr(se, "_phoenix_post", lambda path, body: posted.append(body))
    se._annotate_shadow_result("span-1", {"score": 0.1}, 0.5, "staging")
    assert posted[0]["data"][0]["metadata"] == {"eval.type": "shadow", "environment": "staging"}
    assert posted[0]["data"][0]["result"]["label"] == "fail"


def test_the_annotation_defaults_to_production(monkeypatch):
    se = _load_shadow_eval()
    posted: list[dict] = []
    monkeypatch.setattr(se, "_phoenix_post", lambda path, body: posted.append(body))
    se._annotate_shadow_result("span-1", {"score": 0.9})
    assert posted[0]["data"][0]["metadata"]["environment"] == "production"


def test_a_staging_run_annotates_its_verdicts_as_staging(monkeypatch):
    stats, annotations, _ = _run_with(monkeypatch, {"score": 0.1}, None, environment="staging")
    assert len(annotations) == 1
    assert stats["failed"] == 1 and stats["annotated_as"] == ["staging"]


def test_shadow_eval_warns_when_judge_calibration_mismatches(monkeypatch, capsys):
    se = _load_shadow_eval()
    monkeypatch.setattr(se, "_fetch_spans", lambda since_hours, environment: [])
    monkeypatch.setattr(se, "_resolve_judge_model", lambda: "qwen3:4b")
    monkeypatch.setattr(se, "_judge_calibrated_for", lambda: "gemma3:4b")
    from _shared import load_script
    monkeypatch.setattr(load_script("run-evals"), "_registry_fail_below", lambda suite: 0.80)

    se.run_shadow_eval(sample_rate=1.0)
    out = capsys.readouterr().out
    assert "gemma3:4b" in out and "qwen3:4b" in out

    monkeypatch.setattr(se, "_judge_calibrated_for", lambda: "qwen3:4b")
    se.run_shadow_eval(sample_rate=1.0)
    out = capsys.readouterr().out
    assert "⚠️" not in out
