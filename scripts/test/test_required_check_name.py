"""
scripts/test/test_required_check_name.py — the name branch protection requires is
the name the workflow reports.

`main` requires the check `Process gates (design + review)` (enabled 2026-09-29,
.agent-rfc/designs/branch-protection-enabled.md). GitHub matches a required check
by that exact string against the job's reported name. Renaming the job in
.github/workflows/self-test.yml would not fail anything: the renamed job reports
under its new name, the required check never arrives, and every push sits blocked
on a check that cannot come — or, with the admin exemption, sails past a
protection that is no longer matching anything.

Nothing connected the two, so this pins them: the job's `name:`, and the string
docs/process-gates.md tells a reader is required. Changing either alone fails.

The four curated-mutation shards are required the same way, by name, since the
Python job stopped waiting for them (.agent-rfc/designs/mutation-shards-required.md).
Their `name:` is a template over the matrix, so it is rendered here, not compared.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

REPO = Path(__file__).resolve().parents[2]
WORKFLOW = REPO / ".github" / "workflows" / "self-test.yml"
GATES_DOC = REPO / "docs" / "process-gates.md"

# The string configured on the branch. Changing it here is not enough: it has to
# be changed on GitHub too, which is why the docstring says where it lives.
REQUIRED_CHECK = "Process gates (design + review)"

# Each matrix job reports under its rendered name, and branch protection names
# each one. Adding or removing a shard changes these, and the protection too.
REQUIRED_SHARD_CHECKS = [f"Curated mutations (shard {n}/4)" for n in (1, 2, 3, 4)]


def test_the_gate_job_reports_under_the_required_name():
    workflow = yaml.safe_load(WORKFLOW.read_text())
    job = workflow["jobs"]["process-gates"]
    assert job["name"] == REQUIRED_CHECK, (
        f"branch protection on main requires {REQUIRED_CHECK!r}; this job reports as "
        f"{job['name']!r}, so the required check would never arrive"
    )


def test_the_docs_name_the_same_required_check():
    """A reader who has to re-apply the protection needs the exact string, and a
    near-miss in prose is not detectable by reading."""
    assert REQUIRED_CHECK in GATES_DOC.read_text(), (
        f"docs/process-gates.md does not name the required check exactly as "
        f"{REQUIRED_CHECK!r} — the one place a reader would copy it from"
    )


def test_the_job_name_is_not_generated_from_something_else():
    """Guards the test above: a `name:` built from an expression would make the
    comparison vacuous, since the file would hold the template, not the name."""
    assert not re.search(r"\$\{\{", yaml.safe_load(WORKFLOW.read_text())["jobs"]["process-gates"]["name"]), \
        "the job name is templated, so this file does not determine what GitHub sees"


def test_each_shard_reports_under_a_required_name():
    job = yaml.safe_load(WORKFLOW.read_text())["jobs"]["mutations"]
    template = job["name"]
    assert template.count("${{ matrix.shard }}") == 1, \
        f"the shard job's name {template!r} is not built from the shard number alone"
    assert set(job["strategy"]["matrix"]) == {"shard"}, (
        "an `include:` or `exclude:` changes which shards run, and this render would not see it: an excluded "
        "shard's required check never arrives (PR125-R5)"
    )
    reported = [template.replace("${{ matrix.shard }}", str(n)) for n in job["strategy"]["matrix"]["shard"]]
    assert reported == REQUIRED_SHARD_CHECKS, (
        f"the shards report as {reported}; branch protection on main requires {REQUIRED_SHARD_CHECKS}, "
        "so a required check would never arrive, or a shard would run unrequired"
    )


def test_the_docs_name_every_required_shard():
    text = GATES_DOC.read_text()
    missing = [name for name in REQUIRED_SHARD_CHECKS if f"`{name}`" not in text]
    assert not missing, f"docs/process-gates.md does not name the required checks {missing} exactly"
