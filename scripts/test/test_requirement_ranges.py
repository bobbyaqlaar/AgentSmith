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

import json
import re
import subprocess
from pathlib import Path

import yaml
from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name

REPO = Path(__file__).resolve().parents[2]
OTEL = ("opentelemetry-sdk", "opentelemetry-exporter-otlp-proto-http")

# Pre-existing PIN-1 installs outside the hashed locks (backlog PIN-1, excluding
# the eleven `temporalio` sites now fixed). This set only shrinks.
_UNPINNED_PIP_BASELINE = {
    ".github/actions/install-python-deps/action.yml:python -m pip install --upgrade pip",
    ".github/workflows/eval-security.yml:pip install pytest pytest-asyncio pyyaml pydantic jsonschema",
    ".github/workflows/self-test.yml:pip install pytest pytest-asyncio pydantic pyyaml httpx tenacity",
    ".github/workflows/self-test.yml:pip install pytest pyyaml",
    "scripts/local_knowledge_graph.py:pip install 'networkx>=3.0'",
    "workflow-templates/agentsmith-sync.yml:pip install -r .agentsmith-framework/scripts/requirements-gate.txt pyyaml",
    "workflow-templates/ci-python-fastapi.yml:pip install pytest pytest-asyncio pytest-cov httpx",
}
_PIP_SKIP_DIRS = {".agent-rfc", "fixtures"}
_PIP_SKIP_FILES = {"CHANGELOG.md", "PRODUCT_ARCHIVE.md", "PRODUCT_BACKLOG.md", "REVIEW_LOG.md"}
_PIP_CMD = re.compile(r"(?:python\s+-m\s+)?pip3?\s+install\b([^\n\"`#;()]*)")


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


def test_documented_node_and_langgraph_minimums_match_what_ships() -> None:
    """NODE-1: portal/package.json engines.node and requirements-pipeline.txt are the sources."""
    pkg = json.loads((REPO / "portal" / "package.json").read_text(encoding="utf-8"))
    node_engine = pkg.get("engines", {}).get("node", "")
    m = re.fullmatch(r">=(\d+)\.(\d+)(?:\.\d+)?", node_engine)
    assert m, f"portal/package.json must declare engines.node as '>=MAJOR.MINOR[.PATCH]', got {node_engine!r}"
    node_major, node_minor = m.group(1), f"{m.group(1)}.{m.group(2)}"

    lg_spec = _file_ranges("requirements-pipeline.txt")["langgraph"]
    floors = [s.version for s in lg_spec if s.operator in (">=", "==")]
    assert len(floors) == 1, f"expected one langgraph floor in requirements-pipeline.txt, got {lg_spec}"
    lg_floor = floors[0]

    dockerfile = (REPO / "portal" / "Dockerfile").read_text(encoding="utf-8")
    stages = re.findall(r"^FROM\s+node:(\d+)-alpine\b", dockerfile, re.MULTILINE)
    assert stages and all(s == node_major for s in stages), (
        f"portal/Dockerfile node stages {stages} disagree with engines.node {node_engine}"
    )

    ci = yaml.safe_load((REPO / ".github" / "workflows" / "self-test.yml").read_text(encoding="utf-8"))
    portal_nodes = [
        str(step["with"]["node-version"])
        for step in ci["jobs"]["portal"]["steps"]
        if str(step.get("uses", "")).startswith("actions/setup-node")
    ]
    assert portal_nodes == [node_major], (
        f"self-test.yml portal node-version {portal_nodes} disagrees with engines.node {node_engine}"
    )

    manual = (REPO / "docs" / "UserManual.md").read_text(encoding="utf-8")
    assert f"| Node.js {node_minor}+ | Ops Portal" in manual, (
        f"docs/UserManual.md Ops Portal row disagrees with engines.node {node_engine}"
    )

    for rel in ("CHANGELOG.md", "docs/DESIGN.md"):
        row = re.search(
            r"^\| Framework version \|[^\n]+\n\|[-| ]+\n(\|[^\n]+)$",
            (REPO / rel).read_text(encoding="utf-8"),
            re.MULTILINE,
        )
        assert row, f"{rel} is missing the current Compatibility Matrix row"
        cols = [c.strip() for c in row.group(1).strip("|").split("|")]
        assert cols[2] == lg_floor, f"{rel} Min LangGraph is {cols[2]!r}, requirements-pipeline.txt has {lg_floor!r}"
        assert f"Node {node_minor}" in cols[4], f"{rel} current matrix row disagrees with engines.node {node_engine}"


def _is_pinned_pip_install(args: str) -> bool:
    """True when every package in a pip install is pinned (lock, -r/-e, git URL, bounded range, or exact pin)."""
    tokens = args.strip().split()
    if not tokens:
        return True  # prose mention like "`pip install` reads PyPI"
    if any(t in ("--require-hashes", "-e", "--editable", "--no-deps") for t in tokens) or "@" in tokens:
        return True
    pkgs: list[str] = []
    skip_next = False
    for tok in tokens:
        if skip_next:
            skip_next = False
            continue
        if tok in ("-r", "--requirement", "--python"):
            skip_next = True
            continue
        if tok.startswith(("-", "$")):
            continue
        pkgs.append(tok.strip("'\""))
    if not pkgs:
        return True
    return all(
        ("==" in p)
        or (">=" in p and "<" in p)
        or p.startswith(("git+", "http://", "https://", "agentsmith-runtime["))
        or p == "agentsmith-runtime"
        for p in pkgs
    )


def test_is_pinned_pip_install_rejects_unpinned_packages() -> None:
    assert not _is_pinned_pip_install(" temporalio")
    assert not _is_pinned_pip_install(" 'networkx>=3.0'")
    assert not _is_pinned_pip_install(" agentsmith-runtime temporalio")
    assert not _is_pinned_pip_install(" -r requirements-gate.txt pyyaml")
    assert _is_pinned_pip_install(" --require-hashes -r requirements.lock")
    assert _is_pinned_pip_install(" 'agentsmith-runtime[temporal]'")
    assert _is_pinned_pip_install(" 'sentence-transformers>=3.0,<4.0'")


def test_no_new_unpinned_pip_install_and_zero_bare_temporalio() -> None:
    """PIN-1: no bare `pip install temporalio`, and no unpinned `pip install` outside the shrinking baseline."""
    out = subprocess.run(["git", "ls-files", "-z"], cwd=REPO, capture_output=True, text=True, check=True).stdout
    found: set[str] = set()
    bare_temporalio: list[str] = []
    for name in out.split("\0"):
        if not name.endswith((".py", ".md", ".sh", ".yml", ".yaml")):
            continue
        p = Path(name)
        if p.name in _PIP_SKIP_FILES or p.name.startswith("test_") or (_PIP_SKIP_DIRS & set(p.parts)):
            continue
        for lineno, line in enumerate((REPO / p).read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            if line.lstrip().startswith("#"):
                continue
            for m in _PIP_CMD.finditer(line):
                cmd = " ".join(m.group(0).split())
                if re.search(r"\btemporalio\b", m.group(1)) and not _is_pinned_pip_install(m.group(1)):
                    bare_temporalio.append(f"{name}:{lineno}: {cmd}")
                if not _is_pinned_pip_install(m.group(1)):
                    # Normalise to the file + leading unpinned tokens so line-number shifts don't churn the baseline.
                    key = f"{name}:{' '.join(cmd.split()[:8])}"
                    found.add(key)
    assert bare_temporalio == [], f"bare `pip install temporalio` found: {bare_temporalio}"
    unexpected = sorted(found - _UNPINNED_PIP_BASELINE)
    assert not unexpected, f"unpinned `pip install` outside PIN-1 baseline: {unexpected}"
    stale = sorted(_UNPINNED_PIP_BASELINE - found)
    assert not stale, f"fixed PIN-1 item(s) still in _UNPINNED_PIP_BASELINE — remove them: {stale}"
