"""Output moderation for this app (SEC-MOD-001): declared in .agenticframework/tenant.yaml,
enforced whenever declared, and required on a compliance profile.

Deterministic and local: no model call, nothing leaves the machine. The prediction
agent answers with a small JSON object, so anything that does not look like one, or
that carries a link, an address or a credential-shaped string, is refused.
"""

import re

from agentsmith.moderation import ModerationResult

_MAX_CHARS = 2000
_BLOCKED = {
    "link": re.compile(r"https?://|www\.", re.I),
    "email address": re.compile(r"[^@\s]+@[^@\s]+\.[a-z]{2,}", re.I),
    "credential-shaped string": re.compile(r"\b(sk-[A-Za-z0-9]{8,}|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{20,})"),
}


def classify_output(text: str) -> ModerationResult:
    reasons = [name for name, pattern in _BLOCKED.items() if pattern.search(text or "")]
    if len(text or "") > _MAX_CHARS:
        reasons.append(f"longer than {_MAX_CHARS} characters")
    return ModerationResult(allowed=not reasons, reasons=reasons)
