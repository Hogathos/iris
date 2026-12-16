# Iris — Agent Observability Proxy

Local proxy that watches agent traffic and logs what happened, metadata only.

- Traces requests across agent legs with one `X-Trace-Id`.
- Blocks non-allowlisted destinations (403, never forwarded).
- Rate-limits hot destinations (429, recovers after the window).

**Never logs request/response bodies, API keys, or header values.** No TLS interception, no MITM.

What is built, and what is planned, in one short doc: [FEATURES.md](FEATURES.md). Read that first, no code reading needed.

Status: 583 tests collected. Steer Tier 1 and Tier 2 built, spend caps built, Verify local file and SQLite built, dev panel built (dev only).

## App Mode

App Mode is built and on main. Iris starts the proxy and API and shows the dashboard in its own window. On Windows, run `pip install -r requirements.txt pyinstaller` and `pyinstaller iris.spec` from the repo root. Double-click `dist\Iris\Iris.exe` to launch Iris. See the [packaging smoke run](smoke_packaging.md) for installer steps.

## Try it

No account, nothing to configure. From a fresh clone:

```powershell
pip install -r requirements.txt
python -m appmode
```

On the first screen, click **Run the demo**. The dashboard opens and the demo Run appears: three claims checked for real against a notebook on this computer, showing Correct, Unverified, and Incorrect. If the demo cannot run for any reason, the app says so on its status bar instead of doing nothing.

## Let an agent install it

Paste this to your coding agent:

> Install Iris from https://github.com/Hogathos/iris. Read AGENTS.md first and follow it.
> Build from source; there is no packaged release yet. Run the test suite and show me the
> result before running anything else. Stop and ask me before: changing any file outside
> the clone, opening network listeners beyond loopback, or storing any credential.
> Do not disable, skip, or weaken any check to make the install pass. If a check fails,
> report the failure exactly as printed and stop.

## Quick start

```powershell
python server.py --port 18080        # terminal 1: local test server
python proxy.py --port 8888          # terminal 2: proxy on 127.0.0.1:8888
python client.py                     # terminal 3: demo traffic via proxy
python report.py --db attempts.db    # headline metrics
```

## Tests

```powershell
python -m unittest discover -s tests -v   # 583 tests
```

## Docs

- [Architecture](docs/architecture.md): M1–M4, trace propagation, schema.
- [Running the demos](docs/running.md): two-agent, M4, visualizer commands.
- [Trace diagram](trace-diagram.md): latest demo output (headline + Mermaid).

## Handoff

How to run it:

```powershell
python proxy.py --port 8888 --db attempts.db --allowlist 127.0.0.1,localhost,::1 --rate-limit 100 --rate-window 10 --relay-timeout 30
```

Defaults: port 8888, db attempts.db, allowlist `127.0.0.1,localhost,::1`, rate limit 100 per 10 s, relay timeout 30.0 s (see `proxy.py` argument defaults). Point a tool at it with `HTTP_PROXY=http://127.0.0.1:8888`.

How to read a trace: `python report.py --db attempts.db` (see `report.py`): one SQLite row per attempt, metadata only — trace_id, destination, method, status, latency, bytes in/out, outcome, attempt number. Never prompts, bodies, keys, or Authorization headers.

What it can't see: TLS is opaque — a CONNECT tunnel logs destination / timing / size only, no decrypted payload, no per-request detail inside a tunnel.

Evidence: suite 583 tests collected; Locust 37.1 req/s with 0 failures in 1427; dogfood Day 1 3/3; Day 2 12 attempts / 5 success; kill-switch passed fail-closed; eval report + golden dataset v2 in `evals`, commits 7e39e2c and e4fca47. Second live workflow, Nov 16: GET to A then POST to B, both legs Correct, exfil refused 403, cost $0.00.

