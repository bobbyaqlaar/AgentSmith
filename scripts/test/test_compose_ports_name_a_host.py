"""
scripts/test/test_compose_ports_name_a_host.py — every published Compose port names
the address it listens on.

THE FAILURE THIS EXISTS FOR (S2-19, 2026-11-27): every port in docker-compose.yml said
`127.0.0.1:` except Phoenix's OTLP gRPC port, `${PHOENIX_GRPC_PORT:-4317}:4317`. Docker
reads a mapping with no host as every interface, so on a laptop anyone on the same
network could write spans that shadow evals then judged. Nothing checked it: the one
line that differed read like the others.

The rule is "say where", not "say loopback": a proxy or the auth sidecar listens on
every interface on purpose and writes `0.0.0.0:` (.agent-rfc/designs/listeners-on-loopback.md).
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]

# `${NAME}` or `${NAME:-default}` (or `-`, `:?`, `?` forms): one token, whatever it holds.
_VARIABLE = re.compile(r"\$\{[^}]*\}")
# The one variable form that names a host whatever the environment holds: `:-` with a
# non-blank default. `${B}`, `${B:-}`, `${B-x}` (B set empty) and `${B:?…}` can all leave
# the host empty, and Docker reads an empty host as every interface (PR #123 review R4).
_HOST_VARIABLE = re.compile(r"\$\{[A-Za-z_][A-Za-z0-9_]*:-[^}\s][^}]*\}")


def _compose_files() -> list[Path]:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=REPO, capture_output=True, text=True, check=True).stdout
    names = [n for n in out.split("\0") if n]
    return [REPO / n for n in names if _is_compose_file(n)]


def _is_compose_file(name: str) -> bool:
    """Every name Compose reads by default or by `-f` convention: `compose.yaml`,
    `compose.override.yml`, `docker-compose.yml`, `docker-compose.auth.yml`, …"""
    return re.fullmatch(r"(?:.*/)?(?:docker-)?compose(?:\.[^/]+)?\.ya?ml", name) is not None


def _short_form_names_host(entry: str) -> bool:
    """`host:published:target[/proto]`. A variable counts as one part, so
    `${BIND:-127.0.0.1}:${PORT:-4317}:4317` has three; an IPv6 host is bracketed.
    A host that holds a variable must be exactly `${NAME:-<non-blank default>}`."""
    variables: list[str] = []

    def hold(match: re.Match) -> str:
        variables.append(match.group(0))
        return f"\0{len(variables) - 1}\0"

    spec = _VARIABLE.sub(hold, entry.split("/", 1)[0])
    spec = re.sub(r"\[[^\]]*\]", "H", spec)
    parts = spec.split(":")
    if len(parts) != 3:
        return False
    host = re.sub(r"\0(\d+)\0", lambda m: variables[int(m.group(1))], parts[0])
    if "${" not in host:
        return bool(host.strip())
    return _HOST_VARIABLE.fullmatch(host) is not None


def problems(text: str, name: str) -> list[str]:
    """What is wrong with one compose file's published ports. A file that is not a
    mapping of services is a problem in itself, never "nothing to check"."""
    try:
        doc = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        return [f"{name}: not valid YAML ({exc.__class__.__name__})"]
    if not isinstance(doc, dict) or not isinstance(doc.get("services"), dict):
        return [f"{name}: no `services:` mapping, so its ports cannot be checked"]
    found = []
    for service, spec in doc["services"].items():
        for entry in (spec or {}).get("ports") or []:
            if isinstance(entry, dict):
                if not str(entry.get("host_ip") or "").strip():
                    found.append(f"{name}: {service} publishes {entry.get('published', '?')} with no host_ip")
            elif not _short_form_names_host(str(entry)):
                found.append(f"{name}: {service} publishes {entry!r} with no host address")
    return found


def test_the_repo_has_compose_files():
    # A rename or a moved directory must not turn every check below into a pass over nothing.
    names = {p.relative_to(REPO).as_posix() for p in _compose_files()}
    assert {"docker-compose.yml", "docker-compose.auth.yml"} <= names, names


@pytest.mark.parametrize("path", _compose_files(), ids=lambda p: p.relative_to(REPO).as_posix())
def test_every_published_port_names_its_host(path):
    assert problems(path.read_text(encoding="utf-8"), path.relative_to(REPO).as_posix()) == []


@pytest.mark.parametrize("name", ["compose.yaml", "compose.override.yml", "docker-compose.yml",
                                  "templates/x/docker-compose.envoy.yml", "a/compose.yml"])
def test_every_compose_file_name_is_found(name):
    assert _is_compose_file(name)


@pytest.mark.parametrize("name", ["composer.yml", "docker-compose.yml.bak", "my-compose.yml", "compose/notes.md"])
def test_other_files_are_not_compose_files(name):
    assert not _is_compose_file(name)


def test_the_otlp_grpc_port_is_loopback_by_default():
    doc = yaml.safe_load((REPO / "docker-compose.yml").read_text(encoding="utf-8"))
    ports = [str(p) for p in doc["services"]["phoenix"]["ports"]]
    grpc = [p for p in ports if p.endswith(":4317")]
    assert grpc == ["${PHOENIX_GRPC_BIND:-127.0.0.1}:${PHOENIX_GRPC_PORT:-4317}:4317"]


def test_a_short_port_without_a_host_is_refused():
    # The old docker-compose.yml line, verbatim.
    text = 'services:\n  phoenix:\n    ports:\n      - "${PHOENIX_GRPC_PORT:-4317}:4317"\n'
    assert problems(text, "x.yml") == [
        "x.yml: phoenix publishes '${PHOENIX_GRPC_PORT:-4317}:4317' with no host address"]


@pytest.mark.parametrize("entry", ["4317:4317", "4317", "8080:80/tcp", "${P}:${P}"])
def test_other_short_forms_without_a_host_are_refused(entry):
    assert problems(f'services:\n  s:\n    ports:\n      - "{entry}"\n', "x.yml") != []


@pytest.mark.parametrize("entry", ["127.0.0.1:4317:4317", "0.0.0.0:${P:-80}:80", "${B:-127.0.0.1}:${P:-1}:1",
                                   "[::1]:4317:4317", "127.0.0.1:53:53/udp"])
def test_short_forms_that_name_a_host_pass(entry):
    assert problems(f'services:\n  s:\n    ports:\n      - "{entry}"\n', "x.yml") == []


@pytest.mark.parametrize("entry", ["${BIND}:4317:4317", "${BIND:-}:4317:4317", "${BIND-127.0.0.1}:4317:4317",
                                   "${BIND:?set it}:4317:4317", "${BIND?x}:4317:4317", "${BIND:- }:4317:4317",
                                   "1${BIND}:4317:4317"])
def test_a_variable_host_without_a_default_is_refused(entry):
    # PR #123 review R4: with BIND empty, each of these publishes on every interface.
    assert problems(f'services:\n  s:\n    ports:\n      - "{entry}"\n', "x.yml") != []


def test_a_long_port_without_host_ip_is_refused():
    text = "services:\n  s:\n    ports:\n      - target: 4317\n        published: 4317\n"
    assert problems(text, "x.yml") == ["x.yml: s publishes 4317 with no host_ip"]
    text_ok = text + "        host_ip: 127.0.0.1\n"
    assert problems(text_ok, "x.yml") == []


def test_an_unparseable_compose_file_fails():
    assert problems("services: [\n", "x.yml") == ["x.yml: not valid YAML (ParserError)"]
    assert problems("just: text\n", "x.yml") == ["x.yml: no `services:` mapping, so its ports cannot be checked"]
