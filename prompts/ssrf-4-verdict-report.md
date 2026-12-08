# SSRF alert #4 verdict check: CONFIRM (false positive)

Commit: 025ceeef43da596825e320a05bd198d21df77b35 (report body)
Push: 355aa00..025ceee to origin/ssrf-4-verdict-check, exit 0 (per-command openssl backend; wincredman persist warnings only)
Branch: ssrf-4-verdict-check (base: main at 635446a; bridge commit a06e08a)
Date: 2026-12-08. Read-only check. No code file was changed.

NOTE ON THE HEADER: the hash above names the report-body commit. This header
was filled after that push, then amended (same message) and force-pushed
with lease. The amended hash is current HEAD and differs from the hash
above only by this header.

## Verdict

CONFIRM. Alert #4 (py/full-ssrf at 'proxy.py:2139') is a false positive
in substance. The guard is on the connection target ('dest_host',
'dest_port'). The flagged value ('endpoint') is only the request path.
It cannot steer the connection to another host.

## Line check against the claim

All five claim lines match the current file.

1. '_target' ('proxy.py:1727'). Absolute http URL: host is
   'parsed.hostname', port is 'parsed.port or 80', endpoint is
   'parsed.path' plus query only ('proxy.py:1733-1744'). Origin form:
   host comes from the Host header, endpoint is 'self.path'
   ('proxy.py:1745-1751'). https URLs return None and get 501, never
   forwarded ('proxy.py:1735-1736', 'proxy.py:1938-1946').
2. 'is_allowed' ('proxy.py:356'). Both sides pass '_normalize_host'
   ('proxy.py:366-368'). Exact-port entries match one port only
   ('proxy.py:370'). A bad allowlist entry gets a port that matches
   nothing, so a typo fails closed ('proxy.py:291-301').
3. The check runs twice in '_handle' ('proxy.py:1907'): on the requested
   destination ('proxy.py:1986'), and again after a redirect target
   reassigns host and port ('proxy.py:1989-2003', re-check at
   'proxy.py:2001-2003').
4. The sink connects with 'http.client.HTTPConnection(dest_host,
   dest_port)' ('proxy.py:2133'), connects first ('proxy.py:2136'), then
   sends 'putrequest(self.command, endpoint, skip_host=True)'
   ('proxy.py:2139'). The connection target is fixed before 'endpoint'
   is used. 'endpoint' only forms bytes on that open socket.
5. CodeQL tracks 'endpoint' into 'putrequest' and does not credit the
   custom 'is_allowed' gate. The gate guards the host, not the path
   value. That is why the alert fires on safe code.

## Data flow

'dest_host' and 'dest_port' in '_handle' have two sources only
('proxy.py:1948'): '_target()' output, or the redirect target
('proxy.py:1999'). Both pass 'is_allowed' before the sink. No later
line reassigns them from headers, path, or query. The forwarded 'Host'
header is a plain string ('proxy.py:2121'), not the connect target.

Bad ports raise 'ValueError' and get 400 with a journal row, never a
forward ('proxy.py:1740-1743', 'proxy.py:1933-1937',
'proxy.py:1875-1876'). An unparseable CONNECT authority gets 403
('proxy.py:1454-1458', 'proxy.py:1500-1507').

## Falsification attempts (all failed, as expected for a true negative)

- Userinfo tricks: 'http://127.0.0.1@evil.com/' parses host 'evil.com'
  (blocked); 'http://evil.com@127.0.0.1/' parses host '127.0.0.1'
  (correct: the socket goes to 127.0.0.1). Ran live, confirmed.
- Loopback spellings ('0x7f.0.0.1', '2130706433', '0177.0.0.1',
  '::ffff:127.0.0.1', '127.1', trailing dot, mixed case) all normalize
  to the allowlisted form and are allowed; 'evil.com',
  '169.254.169.254', '10.0.0.1', percent-encoded hosts stay distinct
  and are refused. Ran live through 'is_allowed', confirmed.
- Absolute-URI endpoint over the sink: with the exact call order
  (connect, then 'putrequest' with
  'http://evil.example:9999/steal?q=1'), the recorded
  'create_connection' target stayed '(127.0.0.1, 9001)' while the
  request line carried the hostile URI. The hostile URI changed only
  bytes on the validated connection. Ran live with a stub socket,
  confirmed.
- Redirect reassignment: re-checked at 'proxy.py:2001-2003'. A redirect
  to a non-allowlisted name cannot reach the sink.
- Origin-form fallback: the Host header host is checked at
  'proxy.py:1986' like any other host.

## Residual notes (not the flagged sink, not attacker-reachable)

- The CONNECT redirect path ('proxy.py:1508-1519') has no use-time
  re-check; it trusts the store-time gate in 'redirect_run'
  ('proxy.py:536'). 'redirect_run' is a plain local method, never an
  HTTP route, so proxied traffic cannot set a redirect target. The
  exposure is a stale redirect after an allowlist shrink, not remote
  SSRF. A use-time re-check matching '_handle' would still be good
  hygiene.
- The CONNECT mid-flight route check compares with '.lower()', not
  '_normalize_host' ('proxy.py:1656'). Both sides derive from already
  gated values, so this is consistency debt, not a hole.

## What would change the verdict

- A line after 'proxy.py:2003' assigning 'dest_host' or 'dest_port'
  from headers, path, or query.
- A '_normalize_host' input X where 'is_allowed(X)' passes but the OS
  connects somewhere the allowlist did not name. No such input was
  found; the probe list above is the falsification set to extend.
- 'putrequest' opening a new connection from its URL argument. It does
  not: 'http.client' sends on the existing socket from 'connect()'.

## Oracle

Independent check, not the test suite: the stub-socket probe replays
the exact sink call order with a hostile absolute-URI endpoint and
shows the transport target is fixed before 'endpoint' is used. Steps
and output are quoted in the falsification section above. Probe files
lived outside the repo and were not committed.


