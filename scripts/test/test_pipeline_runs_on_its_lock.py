"""
scripts/test/test_pipeline_runs_on_its_lock.py — the developer pipeline runs on exactly its lock.

DEP-1 (.agent-rfc/designs/dep-1-orjson.md): the pipeline's lock moved off orjson, which has four advisories and no
fixed release. pip does not uninstall a package nothing requires any more, so an upgraded environment can keep
orjson 3.13.0 beside the new lock. The invariant is not "no orjson" (`scan` audits the lock's versions, and a fixed
orjson may return): it is that every distribution the pipeline loads is one `requirements.lock` or
`requirements-pipeline.lock` pins. Where the installed pipeline is the lock's, this runs it and checks that.
"""

from __future__ import annotations

import importlib.metadata
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PIPELINE_LOCK = ROOT / "requirements-pipeline.lock"
FRAMEWORK_LOCK = ROOT / "requirements.lock"

# What scripts/multi_agent_system.py imports from the pipeline, plus langsmith, which langchain-core pulls in.
PIPELINE_MODULES = (
    "langgraph.graph",
    "langgraph.checkpoint.memory",
    "langgraph.checkpoint.postgres",
    "langchain_core.messages",
    "langchain_anthropic",
    "langchain_openai",
    "langsmith",
)

_RUN = r"""
import importlib.metadata, json, sys
results = {}
for name in MODULES:
    try:
        __import__(name)
        results[name] = "ok"
    except Exception as exc:
        results[name] = f"{type(exc).__name__}: {exc}"
from typing import TypedDict
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
class S(TypedDict):
    n: int
g = StateGraph(S)
g.add_node("a", lambda s: {"n": s["n"] + 1})
g.add_node("b", lambda s: {"n": s["n"] * 10})
g.set_entry_point("a")
g.add_edge("a", "b")
g.add_edge("b", END)
out = g.compile(checkpointer=MemorySaver()).invoke({"n": 1}, {"configurable": {"thread_id": "t"}})
from langsmith._internal import _orjson  # langsmith's serialiser, whatever backs it
results["graph"] = out["n"]
results["langsmith_roundtrip"] = _orjson.loads(_orjson.dumps({"k": "v"}))
owners = importlib.metadata.packages_distributions()
results["distributions"] = sorted({d for m in list(sys.modules) for d in owners.get(m.partition(".")[0], [])})
print(json.dumps(results))
"""


def _norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _pins(lock: Path) -> dict[str, str]:
    found = re.findall(r"^([A-Za-z0-9_.-]+)==(\S+)", lock.read_text(encoding="utf-8"), re.MULTILINE)
    assert found, f"no pins read from {lock.name}"
    return {_norm(name): version for name, version in found}


def _off_lock() -> dict[str, tuple[str, str]]:
    """Installed pipeline distributions whose version is not the lock's: the claim is about the lock."""
    pins = _pins(PIPELINE_LOCK)
    off = {}
    for name in ("langgraph", "langgraph-sdk", "langgraph-checkpoint-postgres", "langchain-core", "langsmith"):
        try:
            installed = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            installed = "absent"
        if installed != pins.get(name):
            off[name] = (installed, pins.get(name, "unpinned"))
    return off


@pytest.mark.skipif(importlib.util.find_spec("langgraph") is None,
                    reason="pipeline not installed: the run on its lock was not checked here")
def test_the_pipeline_loads_only_what_its_locks_pin():
    off = _off_lock()
    if off:
        pytest.skip(f"installed pipeline is not the lock's (installed, locked): {off}; the run was not checked here")
    code = f"MODULES = {PIPELINE_MODULES!r}\n{_RUN}"
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300, check=False)
    assert done.returncode == 0, done.stderr[-2000:]
    results = json.loads(done.stdout.strip().splitlines()[-1])
    assert results.pop("graph") == 20
    assert results.pop("langsmith_roundtrip") == {"k": "v"}
    loaded = results.pop("distributions")
    assert "langgraph" in loaded, f"the run reported no pipeline distribution: {loaded}"
    pinned = _pins(PIPELINE_LOCK) | _pins(FRAMEWORK_LOCK)
    assert sorted(d for d in loaded if _norm(d) not in pinned) == []
    # Every import must succeed on the lock's versions, with one exception the machine owns: psycopg cannot load
    # libpq (scripts/multi_agent_system.py says so too).
    no_libpq = {name: err for name, err in results.items() if "no pq wrapper available" in err}
    assert {name: err for name, err in results.items() if err != "ok" and name not in no_libpq} == {}
    if no_libpq:
        pytest.skip(f"psycopg cannot load libpq here: imports not checked for {sorted(no_libpq)}")
