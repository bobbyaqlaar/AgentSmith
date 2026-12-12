"""
scripts/test/test_doctor_owner.py — `agentsmith doctor` resolves the owner the way the records do.

DOCTOR-2 (A1, 2026-12-12): doctor failed "AGENT_OWNER_ID set" and "AGENT_OWNER_NAME set" on a
correct fresh install. The installer stopped exporting those variables; the owner resolves from
tenant.yaml, then the variable, then `git config` (`agent_logger.resolve_owner`). Doctor now asks
that function, and fails only when it resolves to nothing.
"""

from __future__ import annotations

import subprocess

import pytest
import verify_system


@pytest.fixture
def bare_git(tmp_path, monkeypatch):
    """A repository with no tenant.yaml, no owner variables and no global or system git config."""
    for name in ("AGENT_OWNER_ID", "AGENT_OWNER_NAME"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_an_owner_only_git_knows_passes(bare_git, capsys):
    subprocess.run(["git", "config", "user.email", "dev@example.com"], check=True)
    subprocess.run(["git", "config", "user.name", "Dev Person"], check=True)
    assert verify_system.unresolved_owners() == 0
    out = capsys.readouterr().out
    assert "owner: dev@example.com" in out and "owner name: Dev Person" in out


def test_the_variable_still_overrides(bare_git, monkeypatch, capsys):
    monkeypatch.setenv("AGENT_OWNER_ID", "ci@example.com")
    monkeypatch.setenv("AGENT_OWNER_NAME", "CI")
    assert verify_system.unresolved_owners() == 0
    assert "owner: ci@example.com" in capsys.readouterr().out


def test_an_owner_nothing_names_fails_and_says_how(bare_git, capsys):
    assert verify_system.unresolved_owners() == 2, "doctor's total counts both"
    out = capsys.readouterr().out
    assert "❌  owner unresolved" in out and "git config --global user.email" in out
    assert "❌  owner name unresolved" in out and "git config --global user.name" in out
