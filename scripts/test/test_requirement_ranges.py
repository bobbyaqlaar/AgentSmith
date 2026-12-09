"""The OpenTelemetry ranges are written three times, and must read the same.

requirements.txt is the source. scripts/requirements-gate.txt repeats it for a
tenant's CI setup (its header says the ranges match), and agentsmith/otlp.py
repeats the exporter's range in the install hint it logs when the exporter is
missing. A Dependabot bump edits the requirement files only, so the hint is the
copy that drifts first (.agent-rfc/designs/dependabot-patch-minor-4-1-0.md).

Each line is parsed as a PEP 508 requirement and compared as a SpecifierSet, so
spacing and order do not matter: `name >= 1.45.2, <2.0` and `name<2.0,>=1.45.2`
are the same range, and `name >= 1.20, <2.0` is a different one (PR #127 review).
"""

from __future__ import annotations

import re
from pathlib import Path

from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name

REPO = Path(__file__).resolve().parents[2]
OTEL = ("opentelemetry-sdk", "opentelemetry-exporter-otlp-proto-http")


def _ranges(text: str) -> dict[str, SpecifierSet]:
    """Each requirement's range by canonical name; a name given twice is an error."""
    ranges: dict[str, SpecifierSet] = {}
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or line.startswith("-"):
            continue
        req = Requirement(line)
        name = canonicalize_name(req.name)
        assert name not in ranges, f"{name} is listed twice"
        ranges[name] = req.specifier
    return ranges


def _file_ranges(*parts: str) -> dict[str, SpecifierSet]:
    return _ranges(REPO.joinpath(*parts).read_text(encoding="utf-8"))


def test_ranges_compare_by_meaning_not_spelling() -> None:
    spaced = _ranges("opentelemetry-sdk >= 1.45.2, <2.0\n")
    assert spaced == _ranges("OpenTelemetry_SDK<2.0,>=1.45.2  # same range\n")
    assert spaced != _ranges("opentelemetry-sdk >= 1.20, <2.0\n")


def test_gate_requirements_repeat_the_root_ranges() -> None:
    root = _file_ranges("requirements.txt")
    gate = _file_ranges("scripts", "requirements-gate.txt")
    shared = sorted(set(root) & set(gate))
    assert set(OTEL) <= set(shared)
    drift = {name: (str(root[name]), str(gate[name])) for name in shared if root[name] != gate[name]}
    assert not drift, f"scripts/requirements-gate.txt differs from requirements.txt: {drift}"


def test_otlp_install_hint_names_the_root_range() -> None:
    root = _file_ranges("requirements.txt")
    hints = re.findall(r"'(opentelemetry-exporter-otlp-proto-http[<>=! ][^']*)'",
                       (REPO / "agentsmith" / "otlp.py").read_text(encoding="utf-8"))
    assert hints, "agentsmith/otlp.py no longer gives the exporter's install command"
    for hint in hints:
        req = Requirement(hint)
        name = canonicalize_name(req.name)
        assert req.specifier == root[name], f"agentsmith/otlp.py hints {hint}; requirements.txt has {root[name]}"


def test_the_worker_image_and_the_published_extras_repeat_the_root_ranges() -> None:
    # agentsmith/requirements-runtime.txt builds the worker image, and pyproject.toml's
    # dependencies and extras are what `pip install agentsmith-runtime[extra]` gives a tenant.
    # 4.1.0 raised `cryptography` to >=50 in the first two and left the `hitl` and `all`
    # extras at <44, so a tenant could only get versions CI never ran
    # (.agent-rfc/reviews/release-4-1-0.md, Pass 10).
    import tomllib

    root = _file_ranges("requirements.txt")
    copies = {"agentsmith/requirements-runtime.txt": _file_ranges("agentsmith", "requirements-runtime.txt")}
    project = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    copies["pyproject.toml dependencies"] = _ranges("\n".join(project.get("dependencies", [])))
    for extra, lines in project.get("optional-dependencies", {}).items():
        copies[f"pyproject.toml [{extra}]"] = _ranges("\n".join(lines))
    compared = [(where, name) for where, ranges in copies.items() for name in ranges if name in root]
    assert ("pyproject.toml [hitl]", "cryptography") in compared, "the comparison no longer reaches the extras"
    drift = {(where, name): (str(copies[where][name]), str(root[name])) for where, name in compared
             if copies[where][name] != root[name]}
    assert not drift, f"differs from requirements.txt: {drift}"
