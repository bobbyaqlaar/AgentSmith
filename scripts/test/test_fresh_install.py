"""
scripts/test/test_fresh_install.py — what a fresh install needs, it gets or is told
(.agent-rfc/designs/fresh-install-says-what-it-needs.md, Phase A item A2).

A1 (2026-12-12) installed the published v4.1.0 on an empty HOME. The Quick Start passed and the
next steps did not: the Compose stack started a portal that refused every audit write (S2-10),
the pipeline's lock was not where doctor's hint pointed, and the manual handed `ollama pull`
every model id at once, which cannot run (`ollama pull` takes one model).
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
COMPOSE = REPO / "docker-compose.yml"
# Images in docker-compose.yml not yet pinned by digest (backlog IMG-1). This set only shrinks.
FLOATING = {"postgres:16-alpine"}
DIGEST = re.compile(r"@sha256:[0-9a-f]{64}$")


def _tracked(*suffixes: str) -> list[Path]:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=REPO, capture_output=True, text=True, check=True).stdout
    return [REPO / name for name in out.split("\0") if name.endswith(suffixes)]


def _compose(tmp_path: Path, *args: str, key: str | None) -> subprocess.CompletedProcess:
    """`docker compose` on the stack's file, with no .env and only the key this test gives."""
    env = {k: v for k, v in os.environ.items() if k != "AUDIT_LOG_HMAC_KEY" and not k.startswith("COMPOSE_")}
    if key is not None:
        env["AUDIT_LOG_HMAC_KEY"] = key
    return subprocess.run(["docker", "compose", "-f", str(COMPOSE), "--project-directory", str(tmp_path), *args],
                          cwd=tmp_path, env=env, capture_output=True, text=True, timeout=60, check=False)


needs_docker = pytest.mark.skipif(shutil.which("docker") is None, reason="docker not on PATH: Compose not checked")


@needs_docker
def test_the_stack_refuses_to_start_without_an_audit_key(tmp_path):
    refused = _compose(tmp_path, "config", "-q", key=None)
    assert refused.returncode != 0 and "AUDIT_LOG_HMAC_KEY" in refused.stderr
    assert "agentsmith dashboard start" in refused.stderr, "the refusal names the fix"
    assert _compose(tmp_path, "config", "-q", key="x").returncode == 0


@needs_docker
def test_ollama_and_temporal_are_opt_in_profiles(tmp_path):
    default = _compose(tmp_path, "config", "--services", key="x")
    both = _compose(tmp_path, "--profile", "ollama", "--profile", "temporal", "config", "--services", key="x")
    assert default.returncode == 0 and both.returncode == 0, default.stderr + both.stderr
    assert {"ollama", "temporal"}.isdisjoint(default.stdout.split())
    assert {"ollama", "temporal"} <= set(both.stdout.split())


def test_every_stack_image_is_pinned_by_digest():
    images = {name: spec["image"] for name, spec in yaml.safe_load(COMPOSE.read_text())["services"].items()
              if "image" in spec}
    assert {"ollama", "temporal"} <= images.keys()
    assert sorted(image for image in images.values() if not DIGEST.search(image) and image not in FLOATING) == []
    assert FLOATING <= set(images.values()), "a pinned image leaves FLOATING"


def test_the_airgapped_bundle_carries_the_envoy_the_overlay_runs():
    """Two files name the image; the bundle pulls it at a digest and saves it by the tag the overlay runs."""
    overlay = yaml.safe_load((REPO / "templates/onprem-deploy/docker-compose.envoy.yml").read_text())
    runs = overlay["services"]["proxy"]["image"]
    bundled = re.search(r'envoy\)\s+IMAGES\+=\("([^"]+)"\)',
                        (REPO / "templates/onprem-deploy/scripts/bundle-airgapped.sh").read_text()).group(1)
    assert DIGEST.search(bundled) and bundled.split("@")[0] == runs
    assert not runs.endswith("latest")


def test_no_document_gives_ollama_pull_several_models():
    """`ollama pull` takes one model: "accepts 1 arg(s), received 2" (ollama 0.40.17). Every file a
    user reads or runs; not the history (CHANGELOG, design and review records), which quotes it."""
    found = [f"{path.relative_to(REPO)}:{number}"
             for path in _tracked(".md", ".sh", ".py", ".yml", ".yaml")
             if path.name != "CHANGELOG.md" and ".agent-rfc" not in path.parts
             for number, line in enumerate(path.read_text(errors="ignore").splitlines(), 1)
             if re.search(r"ollama pull \$\(", line)]
    assert found == []


def test_the_installer_says_to_pull_the_models_and_ships_the_pipeline_lock():
    installer = (REPO / "install-ai-stack.sh").read_text()
    assert 'echo "     for m in \\$(agentsmith models --ollama); do ollama pull \\"\\$m\\"; done"' in installer
    assert 'cp "$INSTALLER_DIR/requirements-pipeline.lock" "$FRAMEWORK_DIR/requirements-pipeline.lock"' in installer


def test_release_install_ships_contract_and_checks_gate_conformance():
    """`agentsmith conformance --port gate` must work from a release install without AGENTSMITH_DIR."""
    installer = (REPO / "install-ai-stack.sh").read_text(encoding="utf-8")
    assert 'cp -r "$INSTALLER_DIR/contract/." "$FRAMEWORK_DIR/contract/"' in installer
    build = (REPO / "scripts" / "build_release_assets.sh").read_text(encoding="utf-8")
    assert "contract/gate/v1/cases.json" in build
    check = (REPO / "scripts" / "check_release_install.sh").read_text(encoding="utf-8")
    assert "$HOME/.agent-framework/contract/gate/v1/cases.json" in check
    assert 'agentsmith conformance --port gate --provider "agentsmith gate"' in check
