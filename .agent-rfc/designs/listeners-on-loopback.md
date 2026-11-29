---
status: active
scope:
  - docker-compose.yml
  - docker-compose.auth.yml
  - templates/onprem-deploy/docker-compose.yml
  - templates/onprem-deploy/docker-compose.envoy.yml
  - templates/onprem-deploy/docker-compose.traefik.yml
  - examples/oil-price-agent/worker.py
  - examples/oil-price-agent/Dockerfile
  - agentsmith/replay_webhook_server.py
  - agentsmith/test/test_listeners_on_loopback.py
  - scripts/test/test_compose_ports_name_a_host.py
  - docs/team-observability.md
  - docs/UserManual.md
  - docs/PRODUCT_BACKLOG.md
  - CHANGELOG.md
---
# Listeners on loopback unless a deployment says otherwise

Stage 2 findings S2-19 and S2-13 (`docs/PRODUCT_BACKLOG.md` › Stage 2). Owner's call, 2026-11-29: build the
loopback-by-default fix.

## Problem

Three listeners in the single-machine stack answer on every interface, so on a laptop they answer every network
the laptop joins:

- `docker-compose.yml` publishes Phoenix's OTLP gRPC port as `${PHOENIX_GRPC_PORT:-4317}:4317`, with no host
  address, so Docker binds `0.0.0.0`. Anyone on the network can write spans; shadow evals then judge them and the
  portal suggests them for promotion. Every other port in the file names `127.0.0.1`.
- The reference example's health server (`examples/oil-price-agent/worker.py` `_run_health_server`) binds
  `0.0.0.0:$PORT`.
- The reference replay webhook (`agentsmith/replay_webhook_server.py` `main`) binds `0.0.0.0:8090`. Requests
  are signed, but an open port is still a surface and its docstring calls it a pattern, not a hardened server.

Nothing checks the first kind: a port published without a host address passes every test today.

## Approach

- **Compose names the host of every published port.** Phoenix's OTLP gRPC port becomes
  `"${PHOENIX_GRPC_BIND:-127.0.0.1}:${PHOENIX_GRPC_PORT:-4317}:4317"`. A team server whose agents push from other
  machines sets `PHOENIX_GRPC_BIND=0.0.0.0`, and `docs/team-observability.md` says so, and says the port has no
  authentication. The ports that are meant to listen everywhere (the auth sidecar's `6007`, the on-prem proxies'
  listen port) say `0.0.0.0:` outright, so their behaviour is unchanged for IPv4 clients and the choice is written
  down. `0.0.0.0:` is IPv4 only: with no host, Docker also published on `[::]` where IPv6 is on, so an IPv6 client
  needs a `[::]:` line as well (amended for PR #123 review R7, `pr123-review-fixes`). A variable host counts only
  as `${NAME:-<non-blank default>}` (R4).
- **A test refuses a published port with no host.** `scripts/test/test_compose_ports_name_a_host.py` reads every
  tracked Compose file (`compose.yaml`, `compose.override.yml`, `docker-compose*.yml`, via `git ls-files`) and fails on a `ports:` entry whose host part is missing: the
  short form must have three parts (`host:published:target`) after `${VAR:-default}` substitution is taken as
  one token, and the long form must carry `host_ip`. It also fails on a file it cannot parse, and when it finds no
  compose file at all.
- **The example's health server binds `HEALTH_HOST`**, default `127.0.0.1`. Its `Dockerfile` sets
  `ENV HEALTH_HOST=0.0.0.0`, because a container probe arrives on the container's own interface. The start line
  prints the address it bound.
- **The replay webhook binds `REPLAY_WEBHOOK_HOST`**, default `127.0.0.1`. Checked on this Mac (29 Nov): the
  portal container reaches a host listener bound to `127.0.0.1` through `host.docker.internal` (Docker Desktop
  proxies it), so the manual's single-machine route keeps working. In a container it is set to `0.0.0.0`. The
  `nosec B104` marker goes, since the default no longer binds every interface.
- Both servers resolve the address in one small function each (`_health_host()`, `_bind_host()`), tested without
  opening a socket.

## Pillars

- P1 applies — `.agent-rfc/designs/listeners-on-loopback.md`; the requirement is S2-19 and S2-13 in `docs/PRODUCT_BACKLOG.md`.
- P2 applies — no new module or dependency; the compose test uses PyYAML, already in `requirements.lock`, and `git ls-files`.
- P3 n/a — no LLM call or eval changes; the trace pipeline's endpoint stays, only the address it is published on changes.
- P4 applies — `scripts/test/test_compose_ports_name_a_host.py` (every tracked compose file, found under each name Compose reads; a short and a long form without a host are refused; an unparseable file fails; no compose files fails); `agentsmith/test/test_listeners_on_loopback.py` (each default is `127.0.0.1`; each setting is honoured; the example's `Dockerfile` sets `HEALTH_HOST=0.0.0.0`).
- P7 applies — Python and Compose; both servers keep their command lines (`replay_webhook_server.py [port]`, `PORT`), so existing callers are unchanged (`agentsmith/test/test_listeners_on_loopback.py`).
- P8 applies — OTLP gRPC on 4317 is unchanged for anything on the same machine; a remote exporter needs `PHOENIX_GRPC_BIND`, documented in `docs/team-observability.md`.
- P9 n/a — no workflow or agent orchestration changes; the worker's Temporal poller is untouched.
- P10 n/a — no routing.
- P11 applies — the change narrows who can write untrusted spans into Phoenix (anyone on the network, before); what shadow evals read is still treated as data (`scripts/shadow-eval.py` `shadow_prompt`).
- P12 n/a — no credential is added, read or moved.
- P13 applies — the new compose test is a guard that can fail: `test_a_short_port_without_a_host_is_refused` and `test_a_long_port_without_host_ip_is_refused` feed it a file that the old `docker-compose.yml` line would have passed.
- P14 n/a — no fixture or baseline is re-pinned.
- P15 applies — an unparseable compose file, or none found, fails the test rather than passing as "nothing to check" (`test_an_unparseable_compose_file_fails`, `test_the_repo_has_compose_files`).
- P16 applies — each listener's old reach comes back with one setting (`PHOENIX_GRPC_BIND`, `HEALTH_HOST`, `REPLAY_WEBHOOK_HOST` = `0.0.0.0`); reverting is that setting or this commit.

## Deviations

none

## Dependencies

none

## Levers

- `declared-vs-enforced` — "every port names its host" is enforced by a test over every tracked compose file, not written as a convention.
- `guards-must-be-able-to-fail` — the compose test has cases that fail on the old line.
- `ambiguous-signals` — no file found, or one that cannot be read, is a failure, never a pass.
- `grep-for-siblings` — every `0.0.0.0` bind in tracked Python and every compose `ports:` entry was listed; the three above are the listeners a person runs on a laptop.
- `docs-match-behaviour` — `docs/team-observability.md` no longer says 4317 is directly exposed by default; the manual names the three settings.
