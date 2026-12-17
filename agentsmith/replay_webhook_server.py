"""
agentsmith/replay_webhook_server.py — reference HTTP receiver for the Ops
Portal's "Replay with edits" DLQ action.

Why this exists: the Ops Portal (Next.js) has no Temporal client and
never will — agentsmith/dead_letter.py's replay_handler is deliberately
engine-agnostic, and the portal is meant to stay backend/orchestrator-
agnostic too (a tenant could run Celery, not Temporal). So when a human
edits a failing payload in the portal's DLQ view and clicks Replay, the
portal can't signal a live workflow directly — it POSTs the edit to
THIS tenant-run receiver instead, which DOES have a Temporal client
(it runs alongside the worker) and calls DeadLetterQueue.replay() for real.

This also keeps HITL routing tenant-specific by construction: each tenant
configures their OWN replay_webhook_url (synced from
.agenticframework/tenant.yaml, see docs/UserManual.md), so a human-in-the-loop
fix for tenant A's DLQ entry is delivered to tenant A's own
receiver/team — never a shared, cross-tenant endpoint.

This is a PATTERN, not a hardened production server — it's deliberately
built on the stdlib (http.server) so it has no new dependency beyond
what's already in requirements.txt, the same "reference, not
prescription" posture as base_workflow.py and worker.py. Tenants are
expected to copy/adapt this into their actual web framework (FastAPI,
Flask, etc.) — see worker.py's TENANT_WORKER_MODULE for the equivalent
pattern on the worker side.

Required env vars:
  DATABASE_URL              — same Postgres the worker's DeadLetterQueue uses
  REPLAY_WEBHOOK_SECRET      — the replay key the portal issued this app
                               (Administration › Apps › Replay signing key,
                               contract/ops/v1); never written in tenant.yaml
  TEMPORAL_ADDRESS           — e.g. "localhost:7233" (default if unset)

Optional:
  REPLAY_WEBHOOK_HOST        — the address to bind (default 127.0.0.1, this
                               machine only; a container sets 0.0.0.0). The
                               portal in Docker Desktop reaches a loopback
                               listener through host.docker.internal.

Run: python3 replay_webhook_server.py [port, default 8090]
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import time
import json
import logging
import math
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# The framework ROOT (not agentsmith/ itself), so the imports inside _replay
# resolve as proper `agentsmith.X` package members. At module scope, ONCE: this
# ran inside the request handler, so every replay prepended another copy and
# sys.path grew for the life of the process.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agentsmith.dead_letter import AlreadyResolvedError

logger = logging.getLogger(__name__)

from agentsmith.environment import warn_once  # noqa: E402

# A replay body is a task id and an edited payload — kilobytes. The handler
# used to trust Content-Length and read exactly that many bytes, so any caller
# able to reach the port could declare a gigabyte and have it allocated. This
# receiver is a reference, and a reference that models an unbounded read is the
# version a tenant copies into production.
MAX_BODY_BYTES = 1 * 1024 * 1024


# How far a request's timestamp may be from ours. Covers ordinary clock skew
# and a slow link; short enough that a captured request stops being useful
# quickly. Stripe uses five minutes for the same trade.
SIGNATURE_TOLERANCE_SECONDS = 300


def _verify_signature(secret: str, body: bytes, signature_header: str) -> bool:
    """The legacy signature: HMAC over the body alone.

    Valid forever, which is the problem. dead_letter.py's atomic claim stops a
    captured request from replaying an entry that is already `replayed`, but
    _release_claim deliberately returns an entry to `pending` when the handler
    fails — so after a replay that could not reach Temporal, a captured request
    is live again. Security should not rest on a status column designed to
    revert.
    """
    if not signature_header.startswith("sha256="):
        return False
    expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    provided = signature_header[len("sha256=") :]
    return hmac.compare_digest(expected, provided)


def _verify_timestamped(
    secret: str, body: bytes, timestamp_header: str, signature_header: str, *, now: float
) -> tuple[bool, str]:
    """The v2 signature: HMAC over `timestamp.body`, inside a tolerance window.

    Returns (ok, reason) so the caller can say WHICH check failed — a stale
    request and a forged one need different answers from an operator's point of
    view, and collapsing them into "invalid signature" is how a clock-skew
    outage gets diagnosed as an attack.

    The timestamp is part of the signed material, not a separate header the
    sender could pin while replaying the body.
    """
    try:
        sent_at = float(timestamp_header)
    except (TypeError, ValueError):
        return False, "malformed timestamp"

    # NaN parses, and EVERY comparison against NaN is False — so `drift >
    # tolerance` would be False and a NaN timestamp would sail through the
    # window check untested. Infinity is caught by the comparison; NaN is the
    # one that needs saying. Found by a test written for malformed input, not
    # by reading the code.
    if not math.isfinite(sent_at):
        return False, "malformed timestamp"

    drift = abs(now - sent_at)
    if drift > SIGNATURE_TOLERANCE_SECONDS:
        return False, (
            f"timestamp is {drift:.0f}s from now, outside the "
            f"{SIGNATURE_TOLERANCE_SECONDS}s tolerance"
        )

    if not signature_header.startswith("sha256="):
        return False, "signature is not sha256="

    signed = timestamp_header.encode() + b"." + body
    expected = hmac.new(secret.encode(), signed, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature_header[len("sha256=") :]):
        return False, "signature does not match"
    return True, ""


class ReplayWebhookHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:  # http.server's required method name
        if self.path != "/replay":
            self._json(404, {"error": "not found"})
            return

        secret = os.environ.get("REPLAY_WEBHOOK_SECRET", "")
        if not secret:
            logger.error("REPLAY_WEBHOOK_SECRET not set — refusing all requests")
            self._json(503, {"error": "REPLAY_WEBHOOK_SECRET is not configured"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            # A non-numeric Content-Length used to raise out of do_POST, which
            # http.server answers with a traceback and a dropped connection
            # rather than a status a caller can act on.
            self._json(400, {"error": "invalid Content-Length"})
            return
        if length < 0 or length > MAX_BODY_BYTES:
            self._json(413, {"error": f"body must be 0..{MAX_BODY_BYTES} bytes"})
            return
        body = self.rfile.read(length)

        # Two accepted shapes, so the portal and this receiver can be upgraded
        # in either order — they are operated by different people on different
        # cadences (review-levers: two-owners-two-cadences).
        #
        #   timestamp present -> v2 is REQUIRED. A sender that knows about
        #                        timestamps must not be able to have one
        #                        stripped to fall back to the weaker check.
        #   timestamp absent  -> legacy, accepted and reported once.
        timestamp = self.headers.get("X-Replay-Timestamp", "")
        if timestamp:
            signature = self.headers.get("X-Replay-Signature-V2", "")
            ok, reason = _verify_timestamped(
                secret, body, timestamp, signature, now=time.time()
            )
            if not ok:
                logger.warning("Rejected replay request: %s", reason)
                self._json(401, {"error": f"invalid signature: {reason}"})
                return
        else:
            if not _verify_signature(secret, body, self.headers.get("X-Replay-Signature", "")):
                self._json(401, {"error": "invalid signature"})
                return
            warn_once(
                "replay-webhook-legacy-signature",
                "Replay webhook accepted a request signed WITHOUT a timestamp. "
                "That signature never expires, so a captured request stays "
                "replayable. Upgrade the sender (Ops Portal) to send "
                "X-Replay-Timestamp and X-Replay-Signature-V2.",
            )

        try:
            parsed = json.loads(body)
        except json.JSONDecodeError as exc:
            self._json(400, {"error": f"bad request: {exc}"})
            return
        if isinstance(parsed, dict) and ("decision" in parsed or "stop" in parsed):
            self._compliance(parsed)
            return

        try:
            data = parsed
            task_id = data["taskId"]
            payload = data["payload"]
        except (json.JSONDecodeError, KeyError) as exc:
            self._json(400, {"error": f"bad request: {exc}"})
            return

        try:
            self._replay(task_id, payload)
        except KeyError:
            # No such entry. Distinct from the case below, which is why
            # dead_letter.py raises two different exceptions for them.
            self._json(404, {"error": f"no DLQ entry with task_id {task_id}"})
            return
        except AlreadyResolvedError as exc:
            # 409, not 500: nothing failed. The entry was already replayed or
            # discarded, and the operator needs to know that rather than see
            # "replay failed" for a replay that already happened.
            logger.info("Replay refused for task_id=%s: %s", task_id, exc)
            self._json(409, {"error": str(exc)})
            return
        except Exception as exc:
            logger.exception("Replay failed for task_id=%s", task_id)
            self._json(500, {"error": str(exc)})
            return

        self._json(200, {"ok": True})

    def _json(self, status: int, body: dict) -> None:
        """One place that writes a response, so every path sets a content type.

        Every branch above hand-rolled send_response/end_headers/write, and the
        error paths wrote a JSON body without ever declaring one — the portal
        parses these with `resp.json()`.
        """
        encoded = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def _compliance(self, data: dict) -> None:
        """A named human decision, or the stop control, signed by the portal."""
        from agentsmith import compliance

        try:
            if "stop" in data:
                stop = data["stop"]
                if stop["action"] == "stop":
                    compliance.set_stop(data["tenant_id"], stop["scope"], stop["reason"], stop["actor"])
                else:
                    compliance.clear_stop(data["tenant_id"], stop["scope"], stop["actor"])
                self._json(200, {"ok": True})
                return
            decision = compliance.HumanDecision.model_validate(data["decision"])
        except (KeyError, TypeError, ValueError) as exc:
            self._json(400, {"error": f"bad request: {type(exc).__name__}"})
            return
        except compliance.ComplianceRefused as exc:
            self._json(503, {"error": str(exc)})
            return

        if os.environ.get("HITL_DECISION_BACKEND") == "store":
            # An application with no Temporal workflow reads it through the sidecar.
            try:
                compliance.record(data["tenant_id"], "hitl_decision", decision.model_dump())
            except compliance.ComplianceRefused as exc:
                self._json(503, {"error": str(exc)})
                return
            self._json(200, {"ok": True})
            return

        async def _signal() -> None:
            from agentsmith.temporal_client import connect

            client = await connect()
            await client.get_workflow_handle(decision.workflow_id).signal("hitl_decide", decision.model_dump())

        try:
            asyncio.run(_signal())
        except Exception as exc:  # the portal rolls the decision back on anything but a 200
            logger.exception("hitl_decide could not reach the workflow")
            self._json(502, {"error": f"could not reach the workflow ({type(exc).__name__})"})
            return
        self._json(200, {"ok": True})

    def _replay(self, task_id: str, payload: dict) -> None:
        from agentsmith.dead_letter import DeadLetterQueue
        from agentsmith.temporal_replay import make_temporal_replay_handler

        async def _connect():
            # agentsmith/temporal_client.connect owns the address default, the
            # TEMPORAL_TLS parsing and this bounded timeout. The timeout
            # reasoning originated here — an unreachable server otherwise hangs
            # for the OS TCP timeout, often 2+ minutes, and reads as "the
            # portal is stuck" rather than "Temporal is down" — and the other
            # six call sites never inherited it.
            from agentsmith.temporal_client import connect

            return await connect()

        client = asyncio.run(_connect())
        dlq = DeadLetterQueue(replay_handler=make_temporal_replay_handler(client))
        dlq.replay(task_id, override_payload=payload)

    def log_message(self, format: str, *args) -> None:
        logger.info("%s - %s", self.address_string(), format % args)


def _bind_host() -> str:
    """$REPLAY_WEBHOOK_HOST, default loopback (.agent-rfc/designs/listeners-on-loopback.md)."""
    return os.environ.get("REPLAY_WEBHOOK_HOST", "").strip() or "127.0.0.1"


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8090
    host = _bind_host()
    server = ThreadingHTTPServer((host, port), ReplayWebhookHandler)
    logger.info("replay_webhook_server listening on %s:%d (POST /replay)", host, port)
    server.serve_forever()


if __name__ == "__main__":
    main()
