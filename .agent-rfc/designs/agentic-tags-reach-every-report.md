---
status: active
scope:
  - scripts/security_port.py
  - scripts/security/report.py
  - scripts/run-security-checks.py
  - scripts/test/test_security_evidence_pack.py
  - scripts/test/test_security_port_agentic.py
  - CHANGELOG.md
---
# The OWASP Agentic tags reach every report, and a smoke pack says what it did not run

## Problem

4.1.0 tagged controls with the OWASP Top 10 for Agentic Applications (`owasp_agentic` in
`fixtures/security/control_registry.json`, `.agent-rfc/designs/owasp-agentic-tags.md`). Two reports lose them, found
re-running the demo script against 4.1.0 on 2026-12-10:

1. **`AGENTIC-1`: the security port drops the tag.** `scripts/security_port.py` builds each result row's `frameworks`
   in `_row` from `owasp`, `nist`, `atlas` and `iso42001` only, and copies a tenant's own controls the same way. So
   every row `agentsmith security check` answers carries `"owasp_agentic": []`: `SEC-PROMPT-001`, tagged `ASI01`,
   reports none. A tenant's CI and the portal read that port, so neither sees an agentic tag. The port's own
   evidence pack drops it a third time, so a tenant's agentic page says no control covers any of the ten entries.
2. **`AGENTIC-2`: a smoke pack calls entries uncovered when it did not run their controls.** `run-security-checks.py
   --mode smoke` narrows the registry to three controls before the pack is written, and the agentic page is built
   from that list. Nine of the ten entries read "not covered by any control"; on the full registry four do. Five
   entries a control covers are reported as covered by none: an absent control read as an absent risk, which
   `write_evidence_pack`'s own docstring warns of.

## Approach

- `scripts/security_port.py`: `_row` passes `owasp_agentic`, a tenant control's tags are copied with it, and the
  port's own `evidence_pack` (what `agentsmith security check --evidence-pack` writes in a tenant) carries it into the
  pack and gives the pack the whole registry, so a check narrowed to some controls lists the rest as "not run".
  `gate_models.ControlFrameworks` and `contract/security/v1/result.schema.json` already carry the field.
- `scripts/security/report.py`: `write_evidence_pack` takes the whole registry (`registry=`, defaulting to the
  controls given). The agentic page is built from it: a control outside the run is listed with its result "not run",
  as `_status_for` already says for a control with no result, and "not covered by any control" is said only where
  no control in the registry carries the tag. The page states the mode, as `security_report.md` does.
- `scripts/run-security-checks.py` keeps the registry before smoke narrows it and passes it.

Not changed: the LLM, NIST, ATLAS and ISO pages list the controls that ran and claim no coverage for the others;
`security_report.md` already states a smoke run's scope.

## Pillars

- P1 applies — `.agent-rfc/designs/agentic-tags-reach-every-report.md` is the plan; `docs/PRODUCT_BACKLOG.md` files `AGENTIC-1` and `AGENTIC-2` (#141).
- P2 applies — the tags already exist in `fixtures/security/control_registry.json`, `gate_models.ControlFrameworks` and the result schema; `_status_for`'s "not run" is reused; no new dependency.
- P3 n/a — the security port and harness open no spans and call no model or tool; nothing here adds one.
- P4 applies — `scripts/test/test_security_port_agentic.py` fails before the fix (the row's tag is empty) and passes after; `scripts/test/test_security_evidence_pack.py` gains a smoke case that fails before (nine "not covered") and passes after (four, the rest "not run"). Each fix is removed by hand to show its test fail.
- P7 applies — `scripts/security/report.py` keeps its dataclasses and type hints; `scripts/security_port.py` builds `gm.ControlFrameworks`, a Pydantic V2 model, as before.
- P8 n/a — the telemetry wire is untouched; the security result contract already has the field.
- P9 n/a — no orchestration.
- P10 n/a — no model call.
- P11 applies — a tenant's control registry is read and validated as before (`gm.TenantControl`); only its existing tags are carried further.
- P12 n/a — no secrets.
- P13 applies — `scripts/security_port.py` reports more, never less: no verdict, threshold or allowlist changes; a smoke pack's verdict and exit are unchanged.
- P14 applies — `.agent-rfc/fixtures/knowledge_graph.json` and `.agent-rfc/fixtures/trace_graph.json` are regenerated for the new test and records.
- P15 applies — `scripts/security/report.py` tells "not run" from "not covered by any control", so a smoke pack no longer reads as a coverage gap.
- P16 applies — `CHANGELOG.md` names the change; the result schema is unchanged, so a consumer that ignored the empty list reads the filled one the same way.

## Deviations

none

## Dependencies

none

## Levers

- `aggregates-name-their-scope` — the agentic page says which mode it ran in, and what was not run.
- `failure-is-not-a-result` — "not run" is not "not covered".
- `grep-for-siblings` — both places the port copies tags are fixed; the other four pages were read and claim no coverage.
- `test-the-contract` — the port's answer is checked for the tag the registry declares.
- `prove-it-fails-first` — each new test fails on `main`.
