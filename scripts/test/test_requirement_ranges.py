"""The OpenTelemetry ranges are written three times, and must read the same.

requirements.txt is the source. scripts/requirements-gate.txt repeats it for a
tenant's CI setup (its header says the ranges match), and agentsmith/otlp.py
repeats the exporter's range in the install hint it logs when the exporter is
missing. A Dependabot bump edits the requirement files only, so the hint is the
copy that drifts first (.agent-rfc/designs/dependabot-patch-minor-4-1-0.md).
"""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

# A requirement line: a name, then the specifier up to a comment or the end.
_LINE = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)\s*([<>=!~][^#\s]*)", re.MULTILINE)


def _ranges(path: Path) -> dict[str, str]:
    return {name.lower(): spec for name, spec in _LINE.findall(path.read_text(encoding="utf-8"))}


def test_gate_requirements_repeat_the_root_ranges() -> None:
    root = _ranges(REPO / "requirements.txt")
    gate = _ranges(REPO / "scripts" / "requirements-gate.txt")
    shared = sorted(set(root) & set(gate))
    assert "opentelemetry-sdk" in shared and "opentelemetry-exporter-otlp-proto-http" in shared
    drift = {name: (root[name], gate[name]) for name in shared if root[name] != gate[name]}
    assert not drift, f"scripts/requirements-gate.txt differs from requirements.txt: {drift}"


def test_otlp_install_hint_names_the_root_range() -> None:
    root = _ranges(REPO / "requirements.txt")
    hints = re.findall(r"'(opentelemetry-exporter-otlp-proto-http)([<>=][^']*)'",
                       (REPO / "agentsmith" / "otlp.py").read_text(encoding="utf-8"))
    assert hints, "agentsmith/otlp.py no longer gives the exporter's install command"
    for name, spec in hints:
        assert spec == root[name], f"agentsmith/otlp.py hints {name}{spec}; requirements.txt has {root[name]}"
