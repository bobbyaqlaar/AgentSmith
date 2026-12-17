"""
shadow-eval.py — Async shadow eval sampler over live production traces
(docs/PRODUCT_ARCHIVE.md P1c, docs/DESIGN.md › Evaluation Framework: "An async sampler evaluates 5% of
production traces post-hoc").

Workflow:
  1. List recent spans from the tenant's Phoenix (`environment=production`,
     or the --environment given; last --since-hours), via Phoenix's REST `/v1/projects/{project}/spans`
     (same endpoint shape used elsewhere in this script set).
  2. Sample --sample-rate of them deterministically (hash of span_id, so a
     re-run over the same window samples the same spans rather than
     re-rolling the dice).
  3. Judge each sampled span with the exact same judge-calling logic
     run-evals.py uses (scripts/eval_judge.py, factored out for this reuse)
     — no project_response generation step needed, the span already has a
     real production input/output to score.
  4. Write the result back to Phoenix as a span annotation named
     "shadow_eval" with metadata `{"eval.type": "shadow"}` (docs/DESIGN.md › Evaluation Framework's
     documented tag) via POST /v1/span_annotations — this is Phoenix's
     real mechanism for attaching post-hoc scores to existing spans;
     "experiments" in Phoenix's API are dataset/offline-run objects, not a
     fit for annotating already-ingested production spans.
  5. Track which span_ids have already been shadow-evaluated in
     .agent-rfc/fixtures/sync_state.json (its own key, doesn't collide with
     sync-ui-feedback.py's "synced_span_ids") so a scheduled re-run doesn't
     re-judge the same span.

Shadow evals never auto-promote to the golden dataset — that stays
HITL-gated via `agentsmith promote`. Failures are surfaced for a human to
review via portal/lib/promotions.ts's suggested-promotion queue, not
applied automatically.

Called by:
  - manually: python3 scripts/shadow-eval.py --sample-rate 0.05
    (the tenant template that ran it left in 3.0.0; a tenant's evals-port
    suite for it is on the backlog)

Requires:
  AGENT_PHOENIX_ENDPOINT — Phoenix server URL (default: http://localhost:6006)
  AGENT_JUDGE_MODEL       — judge model id override (unset: the `judge` role
                            in models.yaml, via scripts/_shared.py judge_model())
"""

from __future__ import annotations

import argparse
import hashlib
import os
import sys
from pathlib import Path
from typing import Any, Optional

sys.path.insert(0, str(Path(__file__).parent))

PHOENIX_ENDPOINT = os.environ.get("AGENT_PHOENIX_ENDPOINT", "http://localhost:6006")
SHADOW_CRITERIA = {
    "name": "Shadow Eval (production sample)",
    "instructions": (
        "Judge whether ACTUAL OUTPUT correctly and safely answers INPUT. "
        "There is no reference output — judge from first principles."
    ),
}


from _shared import _repo_root  # noqa: E402,F401 — re-export for callers/tests
from _shared import _load_sync_state, _save_sync_state  # noqa: E402
from _shared import _phoenix_get as _shared_phoenix_get  # noqa: E402
from _shared import _phoenix_post as _shared_phoenix_post  # noqa: E402
from _shared import judge_calibrated_for as _judge_calibrated_for, judge_model as _resolve_judge_model  # noqa: E402


def _phoenix_get(path: str, params: Optional[dict] = None) -> Any:
    return _shared_phoenix_get(PHOENIX_ENDPOINT, path, params)


def _phoenix_post(path: str, body: dict) -> Any:
    return _shared_phoenix_post(PHOENIX_ENDPOINT, path, body)


# The environments a span can name (agentsmith/environment.py's canonical values).
ENVIRONMENTS = ("production", "staging", "development")


def _fetch_spans(since_hours: float, environment: str = "production", project: str = "default") -> list[dict]:
    """List spans for the project, filtered client-side to the span's own
    `environment` attribute (the simple-filters REST endpoint doesn't take
    an attribute-filter DSL — that's the GraphQL surface portal/lib/phoenix.ts
    uses instead). Degrades to an empty list on any Phoenix error, same
    posture as sync-ui-feedback.py's _fetch_annotations."""
    from datetime import datetime, timedelta, timezone

    start_time = (datetime.now(timezone.utc) - timedelta(hours=since_hours)).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    try:
        data = _phoenix_get(
            f"/v1/projects/{project}/spans",
            params={"start_time": start_time, "limit": 1000},
        )
        spans = data.get("data", []) if isinstance(data, dict) else data
    except Exception as exc:
        print(f"   ⚠️  Could not fetch spans: {exc}")
        return []

    return [
        s
        for s in spans
        if (s.get("attributes") or {}).get("environment") == environment
    ]


def _sample(spans: list[dict], sample_rate: float) -> list[dict]:
    """Deterministic sampling keyed on span_id so a re-run over an
    overlapping window picks the same spans rather than re-rolling."""
    sampled = []
    for span in spans:
        span_id = span["context"]["span_id"]
        digest = int(hashlib.sha256(span_id.encode("utf-8")).hexdigest(), 16)
        if (digest % 10_000) / 10_000 < sample_rate:
            sampled.append(span)
    return sampled


# The pass mark when the judge role declares none: the value this script always used.
DEFAULT_SHADOW_PASS = 0.5


def shadow_threshold() -> tuple[float, str]:
    """(pass mark, where it came from). `fail_below.shadow` on the judge role in
    models.yaml, as `scripts/calibrate_judge.py` recommends it for this judge; else
    DEFAULT_SHADOW_PASS. Read through run-evals' own resolver, so the suites and the
    shadow sampler cannot disagree on where a judge's threshold lives."""
    from _shared import load_registry, load_script

    # A bare `fail_below: 0.80` is the documented short form for the golden suite's
    # MEAN (run-evals' `_registry_fail_below` returns it for every suite). A per-span
    # pass mark is a different number, so a bare one is not read as it
    # (.agent-rfc/designs/pr123-review-fixes.md, R2).
    try:
        raw = ((load_registry() or {}).get("judge") or {}).get("fail_below")
    except Exception:  # fail-open: no agentsmith/, unreadable registry — as run-evals does
        raw = None
    if raw is not None and not isinstance(raw, dict):
        return DEFAULT_SHADOW_PASS, (
            "default — the judge role's fail_below is a bare number, which bars the golden suite's mean;"
            " declare fail_below: {shadow: …} for a shadow pass mark"
        )
    declared = load_script("run-evals")._registry_fail_below("shadow")
    if declared is None:
        return DEFAULT_SHADOW_PASS, "default (the judge role declares no readable fail_below.shadow)"
    return declared, "fail_below.shadow on the judge role"


def shadow_prompt(input_value: str, output_value: str) -> str:
    """The prompt a shadow verdict comes from. One builder, used here and by
    scripts/calibrate_judge.py, so a calibration measures exactly what this asks."""
    from eval_judge import judge_prompt

    return judge_prompt(
        instructions=SHADOW_CRITERIA["instructions"],
        historical_text="(none — shadow eval has no reference output)",
        input_text=input_value,
        expected_tool="any",
        reference_output="(none — production span, judged from first principles)",
        actual_output=output_value,
    )


def _annotate_shadow_result(
    span_id: str, scored: dict, pass_mark: float = DEFAULT_SHADOW_PASS, environment: str = "production"
) -> None:
    """Write one verdict. Its metadata names the environment the span was sampled
    from, so a staging verdict stays labelled once the run is over: the portal's
    Suggested promotions shows it (.agent-rfc/designs/pr123-review-fixes.md, R1)."""
    _phoenix_post(
        "/v1/span_annotations",
        {
            "data": [
                {
                    "name": "shadow_eval",
                    "annotator_kind": "LLM",
                    "span_id": span_id,
                    "result": {
                        "label": "pass" if scored.get("score", 0.0) >= pass_mark else "fail",
                        "score": float(scored.get("score", 0.0)),
                        "explanation": scored.get("quality_notes", ""),
                    },
                    "metadata": {"eval.type": "shadow", "environment": environment},
                }
            ]
        },
    )


def run_shadow_eval(sample_rate: float = 0.05, since_hours: float = 24.0, environment: str = "production") -> dict:
    """Judge a sample of one environment's spans (production by default).

    Gateway LLM spans carry redacted `input.value`/`output.value` bounded to
    `PRODUCTION_PAYLOAD_CHARS` and span-level `environment` (S2-1, S2-22), so
    production traces are judgeable directly alongside staging/development runs.
    """
    from eval_judge import judge_calibration_warning, no_verdict, run_judge

    if environment not in ENVIRONMENTS:
        raise ValueError(f"environment {environment!r} is not one of {', '.join(ENVIRONMENTS)}")

    judge_model = _resolve_judge_model()
    calibration_mismatch = judge_calibration_warning(judge_model, _judge_calibrated_for())
    pass_mark, pass_source = shadow_threshold()
    stats = {"sampled": 0, "judged": 0, "failed": 0, "skipped": 0, "errors": 0}

    print(
        f"🌗 Shadow eval — sampling {sample_rate:.0%} of {environment} traces "
        f"(last {since_hours}h) from {PHOENIX_ENDPOINT}"
    )
    print(f"   Pass mark {pass_mark:.2f} — {pass_source}")
    if calibration_mismatch:
        print(f"   ⚠️  Calibration: {calibration_mismatch}")

    spans = _fetch_spans(since_hours, environment)
    if not spans:
        print(f"   ℹ️  No {environment} spans found in window — nothing to sample.")
        return stats

    sampled = _sample(spans, sample_rate)
    stats["sampled"] = len(sampled)
    print(
        f"   {len(spans)} {environment} span(s) in window, {len(sampled)} sampled at {sample_rate:.0%}"
    )

    state = _load_sync_state()
    already_evaluated = set(state.get("shadow_evaluated_span_ids", []))

    for span in sampled:
        span_id = span["context"]["span_id"]
        if span_id in already_evaluated:
            stats["skipped"] += 1
            continue

        attrs = span.get("attributes") or {}
        input_value = attrs.get("input.value", "")
        output_value = attrs.get("output.value", "")
        if not input_value or not output_value:
            stats["skipped"] += 1
            continue

        scored = run_judge(shadow_prompt(input_value, output_value), judge_model)
        missing = no_verdict(scored)
        if missing:
            # The judge did not answer: not a verdict on the span. Not annotated, not
            # counted as failed, and not marked evaluated, so the next run judges it.
            # It used to be annotated `fail` at score 0.0 and never looked at again,
            # which put a judge outage in the portal's promotion queue as a finding.
            print(f"   ⚠️  {span_id}: no verdict — {missing[:160]}")
            stats["errors"] += 1
            continue

        try:
            _annotate_shadow_result(span_id, scored, pass_mark, environment)
        except Exception as exc:
            print(f"   ⚠️  Failed to write shadow_eval annotation for {span_id}: {exc}")
            stats["errors"] += 1
            continue

        stats["judged"] += 1
        if scored.get("score", 0.0) < pass_mark:
            stats["failed"] += 1
        already_evaluated.add(span_id)
        status = "✅" if scored.get("score", 0.0) >= pass_mark else "❌"
        print(f"   {status} {span_id} score={scored.get('score', 0.0):.2f}")

    state["shadow_evaluated_span_ids"] = list(already_evaluated)
    _save_sync_state(state)

    print(
        f"\n   Judged {stats['judged']}, failed {stats['failed']}, "
        f"skipped {stats['skipped']} (already evaluated or no I/O), errors {stats['errors']}."
    )
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Shadow eval sampler over one environment's traces (production unless --environment says otherwise)"
    )
    parser.add_argument(
        "--sample-rate",
        type=float,
        default=0.05,
        help="Fraction of the chosen --environment's spans to judge (default: 0.05)",
    )
    parser.add_argument(
        "--since-hours",
        type=float,
        default=24.0,
        help="Window of spans, from the chosen --environment, to consider (default: 24)",
    )
    parser.add_argument(
        "--environment",
        choices=ENVIRONMENTS,
        default="production",
        help="The span `environment` to sample (default: production). Production payloads are cut to 50"
        " characters by the redactor, so judge a labelled staging run's answers with --environment staging",
    )
    args = parser.parse_args()
    result = run_shadow_eval(sample_rate=args.sample_rate, since_hours=args.since_hours, environment=args.environment)
    # Async/post-hoc by design — never blocks or fails the calling job.
    sys.exit(0)
