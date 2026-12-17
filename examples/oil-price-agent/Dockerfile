# examples/oil-price-agent/Dockerfile — container image for the oil-price-demo
# worker (Temporal poller + /healthz). Build context must be the AgentSmith
# repo ROOT (not this directory) so it can vendor agentsmith/ alongside the
# tenant app — matches the "agentsmith/ is never copied at dev time, only
# accessed via $AGENTSMITH_DIR" rule in docs/UserManual.md, except here it's
# baked into the image at build time instead, since there's no shared
# checkout inside a container.
#
# Build (from the AgentSmith repo root):
#   docker build -f examples/oil-price-agent/Dockerfile -t oil-price-worker .
#
# CI/CD: .github/actions/build-push-ghcr builds from the repo root
# automatically if a Dockerfile exists there — for a standalone tenant repo
# (oil-price-demo), this Dockerfile is copied to the tenant repo root, and
# agentsmith/ is vendored alongside it (see docs/UserManual.md › Configure Features).

FROM python:3.12-slim

WORKDIR /app

# Only the runtime deps this worker actually needs at runtime — not the full
# framework requirements.txt (dev/CI tooling like pytest, langgraph, etc.
# doesn't belong in a production worker image).
COPY agentsmith/requirements-runtime.txt /app/requirements-runtime.txt
RUN pip install --no-cache-dir -r /app/requirements-runtime.txt

COPY agentsmith/ /app/agentsmith/
COPY examples/oil-price-agent/ /app/tenant/

ENV AGENTSMITH_DIR=/app
ENV PYTHONPATH=/app
WORKDIR /app/tenant

# The health server binds loopback unless told otherwise; a container probe
# arrives on the container's own interface (worker.py `_health_host`).
ENV HEALTH_HOST=0.0.0.0
EXPOSE 8080
CMD ["python3", "worker.py"]
