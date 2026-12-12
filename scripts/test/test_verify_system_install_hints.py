"""
scripts/test/test_verify_system_install_hints.py — what `verify_system.py` tells a user to
install when a package is missing.

It printed `pip install {module}`: `pip install langgraph` (no floor, outside the hashed
lock), and `pip install phoenix` and `pip install opentelemetry`, which are not the
distributions' names (.agent-rfc/reviews/release-4-1-0.md, Pass 11). These tests read the
locks themselves: each hint must name a distribution that the lock it points at really pins,
and print the shared install command for that lock (`_shared.lock_install`, tested on its own).

Every package doctor requires is one a lock pins, with no exemption: `phoenix` was required
and nothing installs it, so every correct install failed (DOCTOR-1). Phoenix is a server,
checked on its endpoint.
"""

from __future__ import annotations

import re
import shlex
from pathlib import Path

import _shared
import pytest
import verify_system

ROOT = Path(__file__).resolve().parents[2]


def _pinned(lock: Path) -> set[str]:
    return {
        m.group(1).lower()
        for m in re.finditer(r"^([A-Za-z0-9][A-Za-z0-9._-]*)==", lock.read_text(encoding="utf-8"), re.M)
    }


@pytest.mark.parametrize("module", verify_system.REQUIRED_PACKAGES)
def test_each_hint_names_a_distribution_its_lock_pins(module):
    hint = verify_system.install_hint(module)
    distribution, command = hint.split(": ", 1)
    argv = shlex.split(command)
    lock = Path(argv[argv.index("-r") + 1])
    assert lock.is_absolute() and lock.parent == ROOT and lock.is_file()
    assert command == _shared.lock_install(lock.name)
    assert distribution.lower() in _pinned(lock), (module, distribution, lock.name)


def test_langgraph_points_at_the_pipeline_lock():
    assert verify_system.install_hint("langgraph") == (
        "langgraph: " + _shared.lock_install("requirements-pipeline.lock"))

