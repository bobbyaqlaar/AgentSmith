"""The reference listeners answer this machine only unless told otherwise
(S2-19, S2-13; .agent-rfc/designs/listeners-on-loopback.md). Each address is
resolved by one small function, tested here without opening a socket."""
from __future__ import annotations

import asyncio
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / "examples" / "oil-price-agent"
# Any address shows a setting is honoured; this one is reserved for documentation
# (RFC 5737), so no test reads as a bind to every interface.
SOME_ADDRESS = "192.0.2.10"


def _load(name: str, path: Path):
    for p in (EXAMPLE, EXAMPLE / "workflows", ROOT / "agentsmith", ROOT / "agentsmith" / "workflows"):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def worker():
    return _load("example_worker", EXAMPLE / "worker.py")


@pytest.fixture(scope="module")
def webhook():
    from agentsmith import replay_webhook_server
    return replay_webhook_server


@pytest.mark.parametrize("value", [None, "", "  "])
def test_the_health_server_defaults_to_loopback(worker, monkeypatch, value):
    if value is None:
        monkeypatch.delenv("HEALTH_HOST", raising=False)
    else:
        monkeypatch.setenv("HEALTH_HOST", value)
    assert worker._health_host() == "127.0.0.1"


def test_the_health_server_binds_what_health_host_says(worker, monkeypatch):
    monkeypatch.setenv("HEALTH_HOST", SOME_ADDRESS)
    assert worker._health_host() == SOME_ADDRESS


@pytest.mark.parametrize("setting, expected", [(None, "127.0.0.1"), (SOME_ADDRESS, SOME_ADDRESS)])
def test_the_health_server_binds_the_resolved_host(worker, monkeypatch, setting, expected):
    from aiohttp import web

    bound = {}

    class _Site:
        def __init__(self, runner, host, port):
            bound["address"] = (host, port)

        async def start(self):
            return None

    monkeypatch.setattr(web, "TCPSite", _Site)
    monkeypatch.setenv("PORT", "18081")
    if setting is None:
        monkeypatch.delenv("HEALTH_HOST", raising=False)
    else:
        monkeypatch.setenv("HEALTH_HOST", setting)
    asyncio.run(worker._run_health_server())
    assert bound["address"] == (expected, 18081)


def test_the_example_image_sets_health_host_for_its_probe():
    lines = (EXAMPLE / "Dockerfile").read_text(encoding="utf-8").splitlines()
    assert "ENV HEALTH_HOST=0.0.0.0" in lines


@pytest.mark.parametrize("value", [None, "", "  "])
def test_the_replay_webhook_defaults_to_loopback(webhook, monkeypatch, value):
    if value is None:
        monkeypatch.delenv("REPLAY_WEBHOOK_HOST", raising=False)
    else:
        monkeypatch.setenv("REPLAY_WEBHOOK_HOST", value)
    assert webhook._bind_host() == "127.0.0.1"


def test_the_replay_webhook_binds_what_its_setting_says(webhook, monkeypatch):
    monkeypatch.setenv("REPLAY_WEBHOOK_HOST", SOME_ADDRESS)
    assert webhook._bind_host() == SOME_ADDRESS


def test_the_replay_webhook_binds_the_resolved_host(webhook, monkeypatch):
    bound = {}

    class _Server:
        def __init__(self, address, handler):
            bound["address"] = address

        def serve_forever(self):
            return None

    monkeypatch.setattr(webhook, "ThreadingHTTPServer", _Server)
    monkeypatch.setattr(sys, "argv", ["replay_webhook_server.py", "18090"])
    monkeypatch.delenv("REPLAY_WEBHOOK_HOST", raising=False)
    webhook.main()
    assert bound["address"] == ("127.0.0.1", 18090)
