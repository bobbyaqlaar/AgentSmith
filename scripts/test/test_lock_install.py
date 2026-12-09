"""
scripts/test/test_lock_install.py — the command a missing-package message prints
(`scripts/_shared.py`'s `lock_install`).

A bare `pip install --require-hashes -r <lock>` installs into whatever `pip` is first on
PATH, not the interpreter whose import failed: `agentsmith doctor` runs under the framework's
venv, whose `pip` is not on PATH, and a venv uv built has none
(.agent-rfc/reviews/release-4-1-0.md, Pass 12). These tests split the printed command the
way a shell would and require it to name this interpreter and the lock, quoted, or the
lock's bare name when this tree does not hold it.
"""

from __future__ import annotations

import importlib.util
import shlex
import sys
from pathlib import Path

import _shared

ROOT = Path(__file__).resolve().parents[2]


def test_through_uv_when_uv_is_on_path(monkeypatch):
    monkeypatch.setattr(_shared.shutil, "which", lambda name: "/somewhere/uv" if name == "uv" else None)
    assert shlex.split(_shared.lock_install("requirements.lock")) == [
        "uv", "pip", "install", "--python", sys.executable,
        "--require-hashes", "-r", str(ROOT / "requirements.lock")]


def test_through_this_interpreters_pip_without_uv(monkeypatch):
    monkeypatch.setattr(_shared.shutil, "which", lambda name: None)
    assert shlex.split(_shared.lock_install("requirements-pipeline.lock")) == [
        sys.executable, "-m", "pip", "install",
        "--require-hashes", "-r", str(ROOT / "requirements-pipeline.lock")]


def test_a_lock_this_tree_does_not_hold_is_named_not_pointed_at(monkeypatch):
    monkeypatch.setattr(_shared.shutil, "which", lambda name: None)
    printed = _shared.lock_install("no-such.lock")
    command, where = printed.split(", ", 1)
    assert shlex.split(command)[-2:] == ["-r", "no-such.lock"]
    assert where == "from the root of an AgentSmith checkout"


def test_paths_with_spaces_survive_the_shell(tmp_path, monkeypatch):
    # This checkout's own paths may have no space, so load a copy of the module from a folder
    # whose name has one, beside a lock, and run it as an interpreter whose path has one.
    root = tmp_path / "a checkout"
    (root / "scripts").mkdir(parents=True)
    (root / "requirements.lock").write_text("", encoding="utf-8")
    (root / "scripts" / "_shared.py").write_text(
        (ROOT / "scripts" / "_shared.py").read_text(encoding="utf-8"), encoding="utf-8")
    spec = importlib.util.spec_from_file_location("_shared_spaced", root / "scripts" / "_shared.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module.sys, "executable", "/opt/my python/bin/python3")
    monkeypatch.setattr(module.shutil, "which", lambda name: None)
    assert shlex.split(module.lock_install("requirements.lock")) == [
        "/opt/my python/bin/python3", "-m", "pip", "install",
        "--require-hashes", "-r", str(root / "requirements.lock")]
