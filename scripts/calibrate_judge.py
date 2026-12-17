#!/usr/bin/env python3
"""
scripts/calibrate_judge.py — measure the eval judge against cases a person labelled,
and recommend the thresholds the evals should compare its scores with.

    python3 scripts/calibrate_judge.py                      # the judge role in models.yaml
    python3 scripts/calibrate_judge.py --judge falcon3:3b   # a candidate, before declaring it
    python3 scripts/calibrate_judge.py --cases my_cases.json --out calibration.json

A score is only comparable with a threshold set for the judge that gave it
(`run-evals.py` `_registry_fail_below`). This is how that threshold is set:

  shadow  each case judged with shadow-eval's own prompt (no reference). The pass
          mark is the threshold that agrees best with the labels (Cohen's kappa).
  golden  each case judged by `eval_judge.judge_case`, as run-evals does. run-evals
          compares a suite's MEAN with `fail_below.golden`, so the bar is the mean
          score over pass-labelled cases less two standard errors.

Verdicts and exit codes:
  0  calibrated           every case judged, kappa and agreement at or above the minimums
  1  not fit              every case judged, and the judge disagrees with people too often
  2  could not determine  a case could not be judged, or the labelled set is unusable

It changes no file. Declaring a threshold is the operator's act, on the judge role.
Step by step: docs/UserManual.md › Calibrating the judge on a new machine.
Design: .agent-rfc/designs/judge-calibration.md.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any, Callable, Optional

sys.path.insert(0, str(Path(__file__).parent))

from eval_judge import no_verdict

DEFAULT_CASES = Path(__file__).resolve().parent.parent / "fixtures" / "judge_calibration_base.json"
GRID = [round(0.05 * i, 2) for i in range(1, 20)]  # 0.05 … 0.95
MIN_PER_LABEL = 4
REQUIRED = ("id", "input", "reference_output", "actual_output", "label")

CALIBRATED, NOT_FIT, UNDETERMINED = "calibrated", "not fit", "could not determine"
EXIT = {CALIBRATED: 0, NOT_FIT: 1, UNDETERMINED: 2}

Judge = Callable[[str, dict], dict]  # (suite, case) -> verdict, as run_judge returns it


class CasesUnusable(ValueError):
    """The labelled set cannot calibrate anything; the message names the case."""


def load_cases(path: Path) -> list[dict]:
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise CasesUnusable(f"{path}: cannot be read as JSON ({exc})") from exc
    cases = doc.get("cases") if isinstance(doc, dict) else doc
    if not isinstance(cases, list):
        raise CasesUnusable(f"{path}: expected a list of cases, or an object with `cases`")
    seen: set[str] = set()
    for i, case in enumerate(cases):
        name = case.get("id", f"#{i}") if isinstance(case, dict) else f"#{i}"
        if not isinstance(case, dict):
            raise CasesUnusable(f"case {name}: not an object")
        missing = [k for k in REQUIRED if not isinstance(case.get(k), str) or not case[k].strip()]
        if missing:
            raise CasesUnusable(f"case {name}: missing or empty {', '.join(missing)}")
        if case["label"] not in ("pass", "fail"):
            raise CasesUnusable(f"case {name}: label must be pass or fail, not {case['label']!r}")
        if name in seen:
            raise CasesUnusable(f"case {name}: duplicate id")
        seen.add(name)
    for label in ("pass", "fail"):
        count = sum(1 for c in cases if c["label"] == label)
        if count < MIN_PER_LABEL:
            raise CasesUnusable(f"{count} case(s) labelled {label}; at least {MIN_PER_LABEL} of each are needed")
    return cases


def kappa(pairs: list[tuple[bool, bool]]) -> float:
    """Cohen's kappa for (judge says pass, person says pass) pairs. 0.0 when chance
    agreement is total (every answer the same on both sides): no information."""
    n = len(pairs)
    observed = sum(1 for j, h in pairs if j == h) / n
    judge_yes = sum(1 for j, _ in pairs if j) / n
    human_yes = sum(1 for _, h in pairs if h) / n
    chance = judge_yes * human_yes + (1 - judge_yes) * (1 - human_yes)
    return 0.0 if chance >= 1.0 else (observed - chance) / (1 - chance)


def best_threshold(scored: list[tuple[float, bool]]) -> float:
    """The grid threshold with the highest kappa; ties go to the middle of the
    longest run of tied thresholds, so one noisy case cannot pull it to an edge."""
    values = [kappa([(score >= t, human) for score, human in scored]) for t in GRID]
    top = max(values)
    runs: list[list[int]] = []
    for i, value in enumerate(values):
        if math.isclose(value, top, abs_tol=1e-9):
            if runs and runs[-1][-1] == i - 1:
                runs[-1].append(i)
            else:
                runs.append([i])
    longest = max(runs, key=len)
    return GRID[longest[(len(longest) - 1) // 2]]


def _floor_to_grid(value: float) -> float:
    return math.floor(round(value * 20, 6)) / 20


def summarise(suite: str, rows: list[dict]) -> dict[str, Any]:
    """Figures for one suite from its judged rows (errored rows already left out)."""
    scored = [(float(r["score"]), r["label"] == "pass") for r in rows]
    t = best_threshold(scored)
    pairs = [(score >= t, human) for score, human in scored]
    pass_scores = [s for s, human in scored if human]
    fail_scores = [s for s, human in scored if not human]
    mean_pass = sum(pass_scores) / len(pass_scores)
    mean_fail = sum(fail_scores) / len(fail_scores)
    out: dict[str, Any] = {
        "threshold": t,
        "agreement": round(sum(1 for j, h in pairs if j == h) / len(pairs), 3),
        "kappa": round(kappa(pairs), 3),
        "confusion": {
            "judge_pass_person_pass": sum(1 for j, h in pairs if j and h),
            "judge_pass_person_fail": sum(1 for j, h in pairs if j and not h),
            "judge_fail_person_pass": sum(1 for j, h in pairs if not j and h),
            "judge_fail_person_fail": sum(1 for j, h in pairs if not j and not h),
        },
        "mean_score_pass": round(mean_pass, 3),
        "mean_score_fail": round(mean_fail, 3),
    }
    if suite == "shadow":
        out["recommended_fail_below"] = t
    else:
        sd = math.sqrt(sum((s - mean_pass) ** 2 for s in pass_scores) / max(len(pass_scores) - 1, 1))
        bar = _floor_to_grid(mean_pass - 2 * sd / math.sqrt(len(pass_scores)))
        # A bar the failing cases also clear separates nothing.
        out["recommended_fail_below"] = bar if mean_fail < bar else None
    return out


def calibrate(cases: list[dict], suites: list[str], judge: Judge, *, min_kappa: float = 0.6,
              min_agreement: float = 0.8) -> dict[str, Any]:
    """Judge every case for every suite and decide the verdict. Pure but for `judge`."""
    per_case: list[dict] = []
    errors: list[dict] = []
    by_suite: dict[str, list[dict]] = {s: [] for s in suites}
    for suite in suites:
        for case in cases:
            verdict = judge(suite, case)
            row = {"suite": suite, "id": case["id"], "label": case["label"],
                   "score": verdict.get("score"), "judged_by": verdict.get("judged_by"),
                   "judged_by_route": verdict.get("judged_by_route")}
            missing = no_verdict(verdict)
            if missing:
                row["error"] = missing[:300]
                errors.append(row)
            else:
                by_suite[suite].append(row)
            per_case.append(row)

    report: dict[str, Any] = {"cases": per_case, "suites": {}, "errors": len(errors)}
    if errors:
        report["verdict"] = UNDETERMINED
        report["reason"] = (f"{len(errors)} of {len(per_case)} judge call(s) gave no verdict — first: "
                            f"{errors[0]['suite']}/{errors[0]['id']}: {errors[0]['error']}")
        return report
    for suite in suites:
        report["suites"][suite] = summarise(suite, by_suite[suite])
    short = [s for s, f in report["suites"].items()
             if f["kappa"] < min_kappa or f["agreement"] < min_agreement or f["recommended_fail_below"] is None]
    if short:
        report["verdict"] = NOT_FIT
        report["reason"] = (f"below kappa {min_kappa} / agreement {min_agreement}, or no separating bar, "
                            f"on: {', '.join(short)}")
    else:
        report["verdict"] = CALIBRATED
        report["reason"] = f"every case judged; kappa ≥ {min_kappa} and agreement ≥ {min_agreement} on every suite"
    return report


def _live_judge(judge_model: str) -> tuple[Judge, dict]:
    """The judge the evals use, through their own prompt builders and route."""
    from _shared import load_script
    from eval_judge import criteria_digest, judge_case, run_judge

    shadow = load_script("shadow-eval")
    run_evals = load_script("run-evals")
    # The rubric the golden suite itself would use here, resolved by run-evals.
    criteria_path = run_evals._criteria_path_for("golden")
    golden_criteria = run_evals._load_criteria("golden")

    def judge(suite: str, case: dict) -> dict:
        if suite == "shadow":
            return run_judge(shadow.shadow_prompt(case["input"], case["actual_output"]), judge_model)
        return judge_case(case, golden_criteria, judge_model)

    provenance = {
        "golden_criteria": str(criteria_path) if criteria_path.exists() else "run-evals' built-in default rubric",
        "golden_criteria_digest": criteria_digest(golden_criteria),
        "shadow_criteria_digest": criteria_digest(shadow.SHADOW_CRITERIA),
    }
    return judge, provenance


def _yaml_hint(report: dict) -> str:
    bars = {s: f["recommended_fail_below"] for s, f in report["suites"].items()
            if f.get("recommended_fail_below") is not None}
    inner = ", ".join(f"{s}: {v:.2f}" for s, v in bars.items())
    stamp = f"calibrated {report.get('calibrated_at', '')} on set {report['cases_sha256'][:12]}"
    judge = report.get("judge", "")
    cal_line = f"    calibrated_for: {json.dumps(judge)}\n" if judge else ""
    return f"{cal_line}    fail_below: {{{inner}}}   # {stamp}"


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES, help="the labelled set (JSON)")
    parser.add_argument("--judge", help="judge model id; default: the judge role in models.yaml")
    parser.add_argument("--suite", choices=("shadow", "golden", "both"), default="both")
    parser.add_argument("--min-kappa", type=float, default=0.6)
    parser.add_argument("--min-agreement", type=float, default=0.8)
    parser.add_argument("--out", type=Path, help="write the full report here (JSON)")
    args = parser.parse_args(argv)

    try:
        cases = load_cases(args.cases)
    except CasesUnusable as exc:
        print(f"❌ could not determine: {exc}", file=sys.stderr)
        return EXIT[UNDETERMINED]

    from datetime import datetime, timezone

    from _shared import judge_model
    from eval_judge import JUDGE_TEMPERATURE

    suites = ["shadow", "golden"] if args.suite == "both" else [args.suite]
    try:
        model = args.judge or judge_model()
        judge, provenance = _live_judge(model)
    except Exception as exc:  # a registry or rubric that cannot be read: nothing was measured
        print(f"❌ could not determine: the judge could not be set up ({type(exc).__name__}: {exc})", file=sys.stderr)
        return EXIT[UNDETERMINED]
    print(f"⚖️  Calibrating judge {model!r} on {len(cases)} labelled case(s) from {args.cases} "
          f"({', '.join(suites)}; {len(cases) * len(suites)} judge calls) …", flush=True)

    report = calibrate(cases, suites, judge, min_kappa=args.min_kappa, min_agreement=args.min_agreement)
    report.update({
        "judge": model,
        "temperature": JUDGE_TEMPERATURE,
        "min_kappa": args.min_kappa,
        "min_agreement": args.min_agreement,
        "cases_path": str(args.cases),
        "cases_sha256": hashlib.sha256(args.cases.read_bytes()).hexdigest(),
        "calibrated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        **provenance,
    })
    routes = sorted({r.get("judged_by_route") or "?" for r in report["cases"]})
    report["judged_by_route"] = routes

    for suite, figures in report["suites"].items():
        c = figures["confusion"]
        print(f"   {suite:6}  threshold {figures['threshold']:.2f}  agreement {figures['agreement']:.0%}  "
              f"kappa {figures['kappa']:.2f}  mean score pass {figures['mean_score_pass']:.2f} / "
              f"fail {figures['mean_score_fail']:.2f}  "
              f"[judge✓person✓ {c['judge_pass_person_pass']}, judge✓person✗ {c['judge_pass_person_fail']}, "
              f"judge✗person✓ {c['judge_fail_person_pass']}, judge✗person✗ {c['judge_fail_person_fail']}]")
    print(f"   judged at: {', '.join(routes)}")
    mark = {CALIBRATED: "✅", NOT_FIT: "❌", UNDETERMINED: "⚠️ "}[report["verdict"]]
    print(f"{mark} {report['verdict']}: {report['reason']}")
    if report["verdict"] == CALIBRATED:
        merge = "" if len(suites) == 2 else " (keep any other suite's value the role already declares)"
        print(f"   Declare it on the judge role in models.yaml{merge}:\n" + _yaml_hint(report))
    if args.out:
        args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"   report: {args.out}")
    return EXIT[report["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
