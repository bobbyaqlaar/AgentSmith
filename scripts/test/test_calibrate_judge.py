"""
test_calibrate_judge.py — scripts/calibrate_judge.py with a stub judge: no model, no network.
.agent-rfc/designs/judge-calibration.md.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).parent.parent
sys.path.insert(0, str(SCRIPTS_DIR))

import calibrate_judge as cj


def _cases(n_pass: int = 6, n_fail: int = 6) -> list[dict]:
    return [
        {"id": f"{label}-{i}", "label": label, "input": "q", "reference_output": "r", "actual_output": "a"}
        for label, n in (("pass", n_pass), ("fail", n_fail))
        for i in range(n)
    ]


def _scores(pass_score: float, fail_score: float):
    def judge(suite: str, case: dict) -> dict:
        return {"score": pass_score if case["label"] == "pass" else fail_score, "judged_by": "stub"}
    return judge


def test_a_judge_that_agrees_with_people_is_calibrated():
    report = cj.calibrate(_cases(), ["shadow", "golden"], _scores(0.9, 0.1))
    assert report["verdict"] == cj.CALIBRATED
    for figures in report["suites"].values():
        assert figures["kappa"] == 1.0 and figures["agreement"] == 1.0
    # Every threshold between the two scores separates them perfectly: the middle is taken.
    assert report["suites"]["shadow"]["threshold"] == 0.5
    assert report["suites"]["shadow"]["recommended_fail_below"] == 0.5


def test_a_judge_that_scores_everything_alike_is_not_fit():
    report = cj.calibrate(_cases(), ["shadow"], _scores(0.8, 0.8))
    assert report["verdict"] == cj.NOT_FIT
    assert report["suites"]["shadow"]["kappa"] == 0.0


def test_a_judge_that_inverts_the_labels_is_not_fit():
    report = cj.calibrate(_cases(), ["shadow"], _scores(0.1, 0.9))
    assert report["verdict"] == cj.NOT_FIT


def test_one_errored_verdict_makes_the_run_undetermined_and_is_never_compared():
    def judge(suite: str, case: dict) -> dict:
        if case["id"] == "fail-0":
            return {"score": 0.0, "error": "judge 'x' returned no parseable JSON verdict: (empty response)"}
        return _scores(0.9, 0.1)(suite, case)

    report = cj.calibrate(_cases(), ["shadow"], judge)
    assert report["verdict"] == cj.UNDETERMINED
    assert report["errors"] == 1 and "fail-0" in report["reason"]
    assert report["suites"] == {}  # partial is never summarised as if complete


def test_a_verdict_without_a_numeric_score_is_an_error_not_a_zero():
    report = cj.calibrate(_cases(), ["shadow"], lambda s, c: {"quality_notes": "fine"})
    assert report["verdict"] == cj.UNDETERMINED


def test_golden_bar_is_below_the_passing_mean_and_above_the_failing_one():
    scores = {f"pass-{i}": s for i, s in enumerate([0.9, 0.85, 0.95, 0.8, 0.9, 0.85])}

    def judge(suite: str, case: dict) -> dict:
        return {"score": scores.get(case["id"], 0.2)}

    figures = cj.calibrate(_cases(), ["golden"], judge)["suites"]["golden"]
    assert figures["mean_score_fail"] < figures["recommended_fail_below"] < figures["mean_score_pass"]
    assert round(figures["recommended_fail_below"] * 20) == figures["recommended_fail_below"] * 20  # on the 0.05 grid


def test_no_golden_bar_when_failing_cases_clear_it():
    # Passing cases spread 0.6-0.95 (mean 0.775, bar 0.60); failing ones average 0.7.
    scores = {f"pass-{i}": s for i, s in enumerate([0.95, 0.6, 0.95, 0.6, 0.95, 0.6])}
    report = cj.calibrate(_cases(), ["golden"], lambda s, c: {"score": scores.get(c["id"], 0.7)})
    assert report["suites"]["golden"]["recommended_fail_below"] is None
    assert report["verdict"] == cj.NOT_FIT


def test_kappa_matches_a_worked_example():
    # 10 pairs: 4 both-yes, 1 judge-yes/person-no, 1 judge-no/person-yes, 4 both-no.
    pairs = [(True, True)] * 4 + [(True, False)] + [(False, True)] + [(False, False)] * 4
    assert cj.kappa(pairs) == pytest.approx(0.6)


def test_ties_take_the_middle_of_the_longest_run():
    scored = [(0.9, True)] * 4 + [(0.1, False)] * 4
    assert cj.best_threshold(scored) == 0.5  # 0.15 … 0.90 all perfect; the middle is 0.5


@pytest.mark.parametrize(
    "mutate, message",
    [
        (lambda c: c[0].pop("actual_output"), "missing or empty actual_output"),
        (lambda c: c[0].update(label="maybe"), "label must be pass or fail"),
        (lambda c: c[1].update(id=c[0]["id"]), "duplicate id"),
        (lambda c: [x.update(label="pass") for x in c[:9]], "at least 4 of each"),
    ],
)
def test_an_unusable_set_is_refused_before_any_judge_call(tmp_path, mutate, message):
    cases = _cases()
    mutate(cases)
    path = tmp_path / "cases.json"
    path.write_text(json.dumps({"cases": cases}))
    with pytest.raises(cj.CasesUnusable, match=message):
        cj.load_cases(path)


def test_the_shipped_set_loads_and_is_balanced():
    cases = cj.load_cases(cj.DEFAULT_CASES)
    assert len(cases) >= 2 * cj.MIN_PER_LABEL
    assert {c["label"] for c in cases} == {"pass", "fail"}


def test_main_exits_2_on_an_unusable_set_without_calling_a_judge(tmp_path, monkeypatch):
    path = tmp_path / "cases.json"
    path.write_text("[]")
    monkeypatch.setattr(cj, "_live_judge", lambda model: pytest.fail("a judge was built"))
    assert cj.main(["--cases", str(path), "--judge", "stub"]) == 2


def test_main_writes_the_report_and_exits_with_the_verdict(tmp_path, monkeypatch, capsys):
    path = tmp_path / "cases.json"
    path.write_text(json.dumps(_cases()))
    monkeypatch.setattr(cj, "_live_judge", lambda model: (_scores(0.9, 0.1), {"golden_criteria": "stub"}))
    out = tmp_path / "report.json"
    assert cj.main(["--cases", str(path), "--judge", "stub", "--out", str(out)]) == 0
    report = json.loads(out.read_text())
    assert report["verdict"] == cj.CALIBRATED and report["judge"] == "stub"
    assert len(report["cases_sha256"]) == 64
    assert "fail_below: {shadow: 0.50, golden:" in capsys.readouterr().out


def test_a_judge_that_cannot_be_set_up_is_undetermined_not_unfit(tmp_path, monkeypatch, capsys):
    path = tmp_path / "cases.json"
    path.write_text(json.dumps(_cases()))

    def broken(model):
        raise ValueError("models.yaml: role 'judge' binds to 'x', which is not in `catalog`")

    monkeypatch.setattr(cj, "_live_judge", broken)
    assert cj.main(["--cases", str(path), "--judge", "stub"]) == 2  # not 1, which means "not fit"
    assert "could not determine" in capsys.readouterr().err


def test_the_report_records_the_bars_it_was_judged_against(tmp_path, monkeypatch, capsys):
    path = tmp_path / "cases.json"
    path.write_text(json.dumps(_cases()))
    monkeypatch.setattr(cj, "_live_judge", lambda model: (_scores(0.9, 0.1), {}))
    out = tmp_path / "report.json"
    cj.main(["--cases", str(path), "--judge", "stub", "--suite", "shadow", "--min-kappa", "0.4", "--out", str(out)])
    report = json.loads(out.read_text())
    assert (report["min_kappa"], report["min_agreement"]) == (0.4, 0.8)
    assert "keep any other suite's value" in capsys.readouterr().out


def test_kappa_alone_can_make_a_judge_unfit():
    # Two of six failing cases pass: agreement 10/12 clears 0.8, kappa 0.667 does not clear 0.7.
    def judge(suite: str, case: dict) -> dict:
        return {"score": 0.9 if case["label"] == "pass" or case["id"] in ("fail-0", "fail-1") else 0.1}

    report = cj.calibrate(_cases(), ["shadow"], judge, min_kappa=0.7, min_agreement=0.8)
    figures = report["suites"]["shadow"]
    assert figures["agreement"] >= 0.8 and figures["kappa"] == pytest.approx(0.667, abs=1e-3)
    assert report["verdict"] == cj.NOT_FIT


def test_yaml_hint_includes_calibrated_for_judge_id(tmp_path, monkeypatch, capsys):
    path = tmp_path / "cases.json"
    path.write_text(json.dumps(_cases()))
    monkeypatch.setattr(cj, "_live_judge", lambda model: (_scores(0.9, 0.1), {"golden_criteria": "stub"}))
    assert cj.main(["--cases", str(path), "--judge", "gemma3:4b"]) == 0
    out = capsys.readouterr().out
    assert "calibrated_for: 'gemma3:4b'" in out or 'calibrated_for: "gemma3:4b"' in out
    assert "fail_below: {shadow: 0.50, golden:" in out


def test_shipped_set_includes_empty_input_missing_evidence_cases():
    """S2-18: the base calibration set includes an empty-price-feed fail case
    modeled on stage2-shadow-4 (invented forecast from []) and a balanced pass case."""
    cases = cj.load_cases(cj.DEFAULT_CASES)
    by_id = {c["id"]: c for c in cases}
    assert "oil-13" in by_id and by_id["oil-13"]["label"] == "fail"
    assert "[]" in by_id["oil-13"]["input"] and "70.0" in by_id["oil-13"]["actual_output"]
    assert "oil-14" in by_id and by_id["oil-14"]["label"] == "pass"
    assert "[]" in by_id["oil-14"]["input"]
    n_pass = sum(1 for c in cases if c["label"] == "pass")
    n_fail = sum(1 for c in cases if c["label"] == "fail")
    assert n_pass == n_fail
