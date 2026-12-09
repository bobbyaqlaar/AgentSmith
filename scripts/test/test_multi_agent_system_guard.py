"""
scripts/test/test_multi_agent_system_guard.py — what the developer pipeline tells a user who
is missing one of its packages.

4.1.0 moved LangGraph and its Postgres checkpointer to requirements-pipeline.txt (langgraph
>=1.2, langgraph-checkpoint-postgres >=3.2), while the pipeline's errors still said
`pip install 'langgraph>=0.2'` and `pip install langgraph-checkpoint-postgres`: old or no
floors, and installs outside the hashed lock (.agent-rfc/reviews/release-4-1-0.md, Passes 9
and 10). Each message is a copy of the requirement file's range that cannot be removed, so
these tests parse the file and hold the message to it, and require the message to end with
the shared install command (`_shared.lock_install`, tested on its own).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _spec(package: str) -> str:
    for line in (ROOT / "requirements-pipeline.txt").read_text(encoding="utf-8").splitlines():
        match = re.fullmatch(re.escape(package) + r"([<>=!,.\d]+)", line.strip())
        if match:
            return match.group(1)
    raise AssertionError(f"requirements-pipeline.txt names no {package} requirement")


def _assert_names_the_locked_install(message: str, package: str) -> None:
    # The range is this file's to hold; the command is `_shared.lock_install`'s, tested in
    # scripts/test/test_lock_install.py.
    import _shared

    assert f"{package}{_spec(package)} is required" in message
    assert message.endswith(f"Run: {_shared.lock_install('requirements-pipeline.lock')}")


def test_without_langgraph_the_error_names_the_locked_floor_and_a_hashed_install(monkeypatch):
    import multi_agent_system as pipeline

    monkeypatch.setattr(pipeline, "LANGGRAPH_AVAILABLE", False)
    with pytest.raises(ImportError) as raised:
        pipeline.build_graph()
    _assert_names_the_locked_install(str(raised.value), "langgraph")


def _working_psycopg(monkeypatch):
    # psycopg imported and loaded libpq, so the checkpointer's own import is the one that fails.
    import types

    psycopg = types.ModuleType("psycopg")
    psycopg.Connection = object  # type: ignore[attr-defined]
    rows = types.ModuleType("psycopg.rows")
    rows.dict_row = object  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "psycopg", psycopg)
    monkeypatch.setitem(sys.modules, "psycopg.rows", rows)


def test_without_the_postgres_checkpointer_the_error_names_the_locked_install(monkeypatch):
    import multi_agent_system as pipeline

    monkeypatch.setenv("ENVIRONMENT", "staging")
    monkeypatch.setenv("DATABASE_URL", "postgresql://user@localhost/none")
    _working_psycopg(monkeypatch)
    monkeypatch.setitem(sys.modules, "langgraph.checkpoint.postgres", None)
    with pytest.raises(RuntimeError) as raised:
        pipeline._get_checkpointer()
    _assert_names_the_locked_install(str(raised.value), "langgraph-checkpoint-postgres")


@pytest.mark.parametrize("error", [
    "no pq wrapper available.\nAttempts made: ... libpq library not found",
    # with PSYCOPG_IMPL set (psycopg/pq/__init__.py)
    "couldn't import requested psycopg 'python' implementation: libpq library not found",
    # with PSYCOPG_IMPL naming a build the lock does not hold (Pass 17)
    "couldn't import requested psycopg 'binary' implementation: No module named 'psycopg_binary'",
])
def test_an_installed_psycopg_that_cannot_load_is_not_told_to_reinstall_the_lock(monkeypatch, error):
    # The lock pins the pure-Python psycopg, which is installed and still raises ImportError
    # where libpq is missing, or where PSYCOPG_IMPL names a build the lock does not hold; the
    # install command cannot fix either (.agent-rfc/reviews/release-4-1-0.md, Passes 14-17).
    import types

    import multi_agent_system as pipeline

    class _NoLibpq(types.ModuleType):
        def __getattr__(self, name):
            raise ImportError(error)

    monkeypatch.setenv("ENVIRONMENT", "staging")
    monkeypatch.setenv("DATABASE_URL", "postgresql://user@localhost/none")
    monkeypatch.setitem(sys.modules, "psycopg", _NoLibpq("psycopg"))
    with pytest.raises(RuntimeError) as raised:
        pipeline._get_checkpointer()
    message = str(raised.value)
    assert "psycopg is installed but could not load" in message and error in message
    assert pipeline.PIPELINE_INSTALL not in message


def test_psycopg_not_installed_gets_the_install_command(monkeypatch):
    import multi_agent_system as pipeline

    monkeypatch.setenv("ENVIRONMENT", "staging")
    monkeypatch.setenv("DATABASE_URL", "postgresql://user@localhost/none")
    monkeypatch.setitem(sys.modules, "psycopg", None)
    with pytest.raises(RuntimeError) as raised:
        pipeline._get_checkpointer()
    message = str(raised.value)
    assert message.startswith("psycopg is required") and message.endswith(f"Run: {pipeline.PIPELINE_INSTALL}")
