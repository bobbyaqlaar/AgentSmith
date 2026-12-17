"""
scripts/test/test_security_port_agentic.py — the OWASP Agentic tags reach what the security port answers
(.agent-rfc/designs/agentic-tags-reach-every-report.md, backlog `AGENTIC-1`).

`fixtures/security/control_registry.json` tags `SEC-PROMPT-001` with `ASI01`. In 4.1.0 the port built each result row,
each tenant control and its own evidence pack without the tag, so `agentsmith security check` answered
`"owasp_agentic": []` on every row and a tenant's agentic page said no control covered any entry.
"""

from __future__ import annotations

import json
from pathlib import Path

import gate_models as gm
from _shared import load_script

PORT = load_script("security_port")


def _registry_control(control_id: str):
    controls, _, unreadable = PORT.registry(Path("/nonexistent-tenant"))
    assert not unreadable
    return next(c for c in controls if c.id == control_id)


def test_a_result_row_keeps_the_agentic_tag_the_registry_declares():
    control = _registry_control("SEC-PROMPT-001")
    assert control.frameworks.owasp_agentic == ["ASI01"], "the fixture this test relies on moved"
    row = PORT._row(control, "pass", "fixture")
    assert row.frameworks.owasp_agentic == ["ASI01"]


def test_a_tenant_control_keeps_its_agentic_tag(tmp_path):
    security = tmp_path / ".agent-rfc" / "security"
    security.mkdir(parents=True)
    (security / "control_registry.json").write_text(json.dumps([{
        "id": "SEC-TENANT-001", "title": "Tenant's own guard", "status": "met", "suite": "tenant_guard",
        "frameworks": {"owasp_agentic": ["ASI06"]},
    }]), encoding="utf-8")
    controls, clashes, unreadable = PORT.registry(tmp_path)
    assert not unreadable and not clashes
    theirs = next(c for c in controls if c.id == "SEC-TENANT-001")
    assert theirs.frameworks.owasp_agentic == ["ASI06"]


def test_the_ports_evidence_pack_names_covering_controls_and_what_did_not_run(tmp_path):
    ran = [_registry_control("SEC-PROMPT-001"), _registry_control("SEC-PII-001")]
    result = gm.SecurityResult(verdict="pass", provider=gm.ProviderName(name="agentsmith", version="test"),
                               controls=[PORT._row(c, "pass", "fixture") for c in ran],
                               counts={"pass": len(ran)})
    PORT.evidence_pack(tmp_path, "pack", result)
    page = (tmp_path / "pack" / "owasp_agentic_top10.md").read_text(encoding="utf-8")
    assert "| ASI01 Agent Goal Hijack | `SEC-PROMPT-001` | met | pass |" in page
    # Tagged by the registry, not in this check: not run, never "not covered".
    assert "| ASI02 Tool Misuse | `SEC-TOOL-001` |" in page and "not run" in page
    uncovered = sorted(line.split()[1] for line in page.splitlines() if "not covered by any control" in line)
    assert uncovered == ["ASI03", "ASI04", "ASI05", "ASI07"]
    # The machine-readable pack carries the tag of each control it examined.
    report = json.loads((tmp_path / "pack" / "security_report.json").read_text(encoding="utf-8"))
    tags = {row["id"]: row["frameworks"]["owasp_agentic"] for row in report["registry"]}
    assert tags["SEC-PROMPT-001"] == ["ASI01"]


def test_security_check_does_not_hang_on_open_pipe_stdin(tmp_path):
    """Scripted invocations that leave stdin as an open pipe (no EOF) must exit cleanly."""
    import os
    import subprocess
    import sys

    repo = Path(__file__).resolve().parents[2]
    env = {**os.environ, "PYTHONPATH": str(repo), "AGENTSMITH_DIR": str(repo)}

    for argv in (
        [sys.executable, "-m", "agentsmith.cli", "security", "check"],
        [sys.executable, str(repo / "scripts" / "security_port.py"), "check"],
    ):
        proc = subprocess.Popen(
            argv,
            cwd=tmp_path,
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            # Keep proc.stdin open (no write, no close) to reproduce an open-pipe caller.
            rc = proc.wait(timeout=8)
            out = proc.stdout.read() if proc.stdout else ""
            err = proc.stderr.read() if proc.stderr else ""
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            raise AssertionError(f"{argv} hung waiting for EOF on an open stdin pipe") from None
        finally:
            for stream in (proc.stdin, proc.stdout, proc.stderr):
                if stream:
                    stream.close()
        assert rc == 0, err
        payload = json.loads(out)
        assert "verdict" in payload and "controls" in payload
