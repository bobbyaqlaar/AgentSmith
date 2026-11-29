"""
examples/oil-price-agent/worker.py — Temporal worker entrypoint for this tenant.

Tenant repos register their OWN workflows/activities here — this is what
that registration looks like, copied out of agentsmith/worker.py's generic
NotImplementedError stub and made concrete for one domain (§25).

Usage:
    export TENANT_ID=oil-price-demo
    export TEMPORAL_ADDRESS=localhost:7233
    python3 worker.py
"""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent / "workflows"))

# Locate the AgentSmith runtime — prefer AGENTSMITH_DIR env var (set in ~/.zshrc)
# so this worker can run from any directory, not just from inside the framework tree.
_agentsmith_dir = os.environ.get("AGENTSMITH_DIR")
if _agentsmith_dir:
    _runtime_root = Path(_agentsmith_dir) / "agentsmith"
else:
    # Fallback: assume worker.py is still inside examples/oil-price-agent/ (3 levels deep)
    _runtime_root = Path(__file__).resolve().parent.parent.parent / "agentsmith"

# oil_price_workflow.py subclasses BaseAgentWorkflow (agentsmith/workflows/) —
# added here, not inside oil_price_workflow.py itself, because that file
# defines the workflow class and gets re-imported by Temporal's sandbox
# for determinism validation; a sys.path.insert(..., Path(...).resolve()...)
# at THAT module's top level trips the sandbox's restriction on
# pathlib.Path.resolve() (confirmed by running it — not a guess).
sys.path.insert(0, str(_runtime_root))
sys.path.insert(0, str(_runtime_root / "workflows"))

from oil_price_workflow import OilPricePredictionWorkflow  # type: ignore  # noqa: E402
# What the gate executes on a compliance profile (oil_price_workflow.py).
from base_workflow import compliance_record_activity, dlq_enqueue_activity  # type: ignore  # noqa: E402
from activities import (  # type: ignore  # noqa: E402
    fetch_oil_price_activity,
    run_prediction_activity,
    decide_action_activity,
    dead_letter_activity,
)


def _health_host() -> str:
    """The address the health server binds: $HEALTH_HOST, default loopback.

    On a laptop every interface is every network the laptop joins, so the
    default answers this machine only. A container's probe arrives on the
    container's own interface, so the example's Dockerfile sets
    HEALTH_HOST=0.0.0.0 (.agent-rfc/designs/listeners-on-loopback.md)."""
    return os.environ.get("HEALTH_HOST", "").strip() or "127.0.0.1"


async def _run_health_server() -> None:
    """Minimal GET /healthz -> 200 server, run alongside the Temporal poller.

    Cloud Run (and most container platforms) expect an HTTP listener to
    health-check; a pure Temporal worker has no HTTP surface at all. This
    does NOT report Temporal connectivity — it's a liveness probe for the
    process itself (so a hung/crashed process gets recycled), not a
    readiness probe for "is this worker actually polling its task queue."
    Port via $PORT (Cloud Run's convention), default 8080 for local runs;
    address via $HEALTH_HOST (`_health_host`).
    """
    from aiohttp import web

    async def healthz(_request: web.Request) -> web.Response:
        return web.Response(text="ok")

    app = web.Application()
    app.router.add_get("/healthz", healthz)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", "8080"))
    host = _health_host()
    site = web.TCPSite(runner, host, port)
    await site.start()
    print(f"[worker] Health server listening on {host}:{port}/healthz")


async def _run_worker_with_retry(tenant_id: str) -> None:
    """Connect to Temporal and run the worker, retrying the connect step on
    failure instead of raising — a transient Temporal outage must not crash
    the whole process (and take the health server down with it). The health
    server is a liveness probe for the process, not Temporal connectivity;
    this keeps that distinction real instead of accidental."""
    from agentsmith.temporal_client import connect as connect_temporal
    from temporalio.worker import Worker

    address = os.environ.get("TEMPORAL_ADDRESS", "localhost:7233")
    # TEMPORAL_TLS=true for cloud-hosted Temporal behind a TLS-terminating
    # ingress (e.g. Cloud Run, which only exposes 443 — there is no
    # plaintext gRPC port reachable from outside the container).
    delay = 2.0
    while True:
        try:
            client = await connect_temporal()   # address + TEMPORAL_TLS + timeout, one place
            break
        except Exception as exc:
            print(
                f"[worker] Temporal connect failed ({exc}); retrying in {delay:.0f}s",
                file=sys.stderr,
            )
            await asyncio.sleep(delay)
            delay = min(delay * 2, 30.0)

    worker = Worker(
        client,
        task_queue=f"agent-tasks-{tenant_id}",
        workflows=[OilPricePredictionWorkflow],
        activities=[
            fetch_oil_price_activity,
            run_prediction_activity,
            decide_action_activity,
            dead_letter_activity,
            compliance_record_activity,
            dlq_enqueue_activity,
        ],
    )
    print(f"[worker] Listening on task queue agent-tasks-{tenant_id} @ {address}")
    await worker.run()


async def main() -> None:
    # .env FIRST, before anything reads configuration — including TENANT_ID
    # below and the OTLP endpoint configure_telemetry() resolves. The runtime
    # loads no config file of its own, so a worker started outside a shell that
    # had already exported everything runs silently on defaults.
    #
    # agentsmith/worker.py and KYC Sentinel's worker both gained this line when
    # that was found; this reference — the file a tenant COPIES — did not, so
    # the omission was propagating by design.
    from agentsmith.config import load_env_file

    load_env_file()

    tenant_id = os.environ.get("TENANT_ID", "")
    if not tenant_id:
        print("ERROR: TENANT_ID environment variable is required.", file=sys.stderr)
        sys.exit(1)

    try:
        import temporalio  # noqa: F401
    except ImportError:
        print(
            "ERROR: temporalio is not installed. Run: pip install temporalio",
            file=sys.stderr,
        )
        sys.exit(1)

    # Telemetry before the worker runs. This reference had none at all — the
    # same gap KYC Sentinel had, and this file is what a tenant copies, so the
    # omission propagated by design. One call installs the TracerProvider (with
    # the Resource and the identity processor pillar 3 needs) and the
    # MeterProvider, resolving both exporters from the environment. Unset
    # endpoints are fine: the signals are still correctly formed, just not
    # shipped.
    from agentsmith.tracing import configure_telemetry
    from agentsmith.version import warn_if_declared_version_differs

    configure_telemetry()
    warn_if_declared_version_differs()

    await _run_health_server()
    await _run_worker_with_retry(tenant_id)


if __name__ == "__main__":
    asyncio.run(main())
