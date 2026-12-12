# Review: listeners-on-loopback

## Pass 1 — findings: 3

Read the diff against `docs/review-levers.md` and the design, with every tracked `0.0.0.0` in non-test sources and
every Compose `ports:` entry listed (`git grep`): the three listeners here, plus Envoy's listener inside its own
container (`templates/onprem-deploy/scripts/render-envoy-config.py`), which the Compose publish line governs.

1. `grep-for-siblings` — the compose test found files by `docker-compose*.yml` only; `compose.yaml` and
   `compose.override.yml`, the names Compose reads by default, would have gone unchecked. Fixed: `_is_compose_file`
   takes both families, with tests for names it must and must not take.
2. `guards-must-be-able-to-fail` — the worker test matched the source text (`host = _health_host()` beside
   `TCPSite`), which a reformat breaks and a wrong value passes. Fixed: it runs `_run_health_server` with `TCPSite`
   replaced and asserts the address it was given, unset and set.
3. Under #120's Ruff configuration (`S` rules, which land first) the new test tripped S104 six times on `"0.0.0.0"`
   fed in as a setting. Fixed without a waiver: a documentation address (`192.0.2.10`, RFC 5737) shows a setting is
   honoured; `0.0.0.0` appears only inside the Dockerfile line the test reads.

## Pass 2 — findings: 1

1. `docs-match-behaviour` — the CHANGELOG, the manual and `docs/team-observability.md` said "the stack's `.env`".
   The installed stack runs `docker compose up -d` from `~/.agent-framework/observability`
   (`agentsmith/machine/ops.py`), so Compose reads the `.env` beside that `docker-compose.yml`. Fixed: all three
   say so, and the CHANGELOG names the installed path.

## Pass 3 — findings: 0

Re-read the whole diff in order: Compose files (`docker compose config` renders `host_ip: 127.0.0.1` for 4317 by
default and `0.0.0.0` with `PHOENIX_GRPC_BIND=0.0.0.0`; the auth overlay renders `0.0.0.0` for 6007, as before),
the two servers, the Dockerfile, the docs and the backlog rows. Checked live on this Mac (29 Nov): the portal
container reaches a host listener bound to `127.0.0.1` through `host.docker.internal`. Nothing new.

## Pass 4 — findings: 2

The independent review of PR #123 (`.git/agentsmith/review-pr123.md`, local), read against this design:

1. R4 (minor), `guards-must-be-able-to-fail` — the Compose guard counted any `${…}` as a host, so `${BIND}`,
   `${BIND:-}` and `${BIND-…}` passed though each can publish on every interface.
2. R7 (nit), `screens-tell-the-truth` — "their behaviour is unchanged" held for IPv4 only: `0.0.0.0:` drops the
   `[::]` publishing Docker did with no host.

Both fixed in `.agent-rfc/designs/pr123-review-fixes.md`; this design's Approach is amended for both.

## Pass 5 — findings: 0

Re-read `scripts/test/test_compose_ports_name_a_host.py` and the three `0.0.0.0:` comments after the fixes; every
tracked compose file still passes. Reviewed in full in `.agent-rfc/reviews/pr123-review-fixes.md`.

## Sign-off

Group 1 · DRY & shared code — [x] checked — one resolver per server (`_health_host`, `_bind_host`); one compose rule (`problems`) applied to every tracked compose file.
Group 2 · Quality / safety — [x] checked — the defaults narrow; each old reach returns with one named setting; nothing is removed.
Group 3 · Architecture / hygiene — [x] checked — CHANGELOG (with what a team server will notice), manual, `docs/team-observability.md` and backlog (S2-13, S2-19 fixed) updated.
Group 4 · Process — [x] checked — design first; the new tests shown failing on the old code (all 12 listener tests; all four old compose lines flagged) before the fix was kept.
Group 5 · Intuitive UI — [x] n/a — no screen; both servers print the address they bound.
Group 6 · Signal integrity — [x] checked — an unparseable compose file, one with no `services:`, or none found fails; never a pass over nothing.
Group 7 · Auth & session integrity — [x] n/a — no session or credential; the webhook's signature check is unchanged.
Group 8 · Security engineering — [x] checked — three listeners stop answering other networks by default; the one that must stay open (OTLP on a team server) is documented as unauthenticated, to be opened on a trusted network only.
Group 9 · Regulation & compliance — [x] checked — loopback by default keeps a laptop's trace ingestion inside the machine, which is what a data boundary assumes; no profile behaviour changes.
Group 10 · Code optimisation — [x] n/a — no hot path.

Defect kind and siblings checked: "a listener published or bound without saying where". Siblings: every compose `ports:` entry in the repo (four fixed, the rest already named `127.0.0.1`), every `0.0.0.0` literal in tracked non-test Python, TypeScript, JavaScript and shell (two fixed, Envoy's in-container listener left). NOT covered: a tenant's own image of the example worker must set `HEALTH_HOST` for its probe; the manual's Cloud Run row says so.
Tests added: `scripts/test/test_compose_ports_name_a_host.py` (28 cases); `agentsmith/test/test_listeners_on_loopback.py` (12 cases).
Reproduced before fixing: yes — the old compose lines through `problems()`: four flagged; the listener tests on the old `worker.py`, `replay_webhook_server.py` and `Dockerfile`: all 12 fail.
Mutation-checked: yes, by hand; ten mutants (the three-part rule, `host_ip`, the `services:` check, the file-name rule, both defaults, both binds, the Compose default, the Dockerfile line), all killed.
Fixtures re-pinned: n/a. `.agent-rfc/fixtures/knowledge_graph.json` and `trace_graph.json` regenerated for the new files.
Performance measured: n/a.
Security gates: `ruff check .` clean on `main`'s configuration and on #120's (`S` rules) for the four changed Python files.
Compliance evidence: n/a.
Manual-only levers: `runnable-docs` — `docker compose config` run on the base file, the auth overlay and `PHOENIX_GRPC_BIND=0.0.0.0`; the loopback reach checked live from the portal container.
Gates run: `ruff check .` (0.15.20) clean; `pytest scripts/test/test_compose_ports_name_a_host.py agentsmith/test/test_listeners_on_loopback.py agentsmith/test/test_replay_webhook_signature.py agentsmith/test/test_reference_example.py scripts/test/test_ops_contract.py scripts/test/test_documented_env_vars_exist.py` pass; the full suite runs on the branch head before push.

Levers reviewed: `declared-vs-enforced`, `guards-must-be-able-to-fail`, `ambiguous-signals`, `grep-for-siblings`, `docs-match-behaviour`, `runnable-docs`, `prove-it-fails-first`, `fix-the-class-not-the-case`.

KG query: kg:92b309f9e682

## Pass 6 — findings: 0

`docs/team-observability.md` › Configure each developer, as merged with the Ruff `S` change (#120, rebuilt on `main` at
`a528bcd`; `.agent-rfc/reviews/ruff-s-rules.md` Passes 20–22). That change's https-only text now comes first, and this
design's gRPC paragraph ran on from it, so a reader could take port 4317 as a plaintext way around the https rule. The
paragraph is now its own and says that AgentSmith's own exporter has no gRPC path (no gRPC code in `agentsmith/`), and
that port 4317 carries other OTLP senders' spans in clear. The loopback default and `PHOENIX_GRPC_BIND` are unchanged.


## Pass 7 — findings: 0

A check of this design against `.agent-rfc/designs/fresh-install-says-what-it-needs.md`, which adds two opt-in
services to `docker-compose.yml` and moves the Envoy overlay's image. Every new published port names loopback:
`127.0.0.1:${OLLAMA_PORT:-11434}:11434`, `127.0.0.1:${TEMPORAL_PORT:-7233}:7233` and
`127.0.0.1:${TEMPORAL_UI_PORT:-8233}:8233`; `test_compose_ports_name_a_host.py` reads them and passes. Inside their
containers both listen on every interface (`OLLAMA_HOST=0.0.0.0` from the image, Temporal's `--ip 0.0.0.0`), which a
published port needs; the host side is loopback. Proven on alternate ports under a scratch project: each answered on
`127.0.0.1`. In `templates/onprem-deploy/docker-compose.envoy.yml` only the image line changes; its listeners do not. The `KG query:` line names this change's scope, as the commit gate requires; it was `kg:40593bc79a03`.
