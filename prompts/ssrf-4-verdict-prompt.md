# Verify: is CodeQL alert #4 a false positive?

## Task (read-only verification, second opinion)

CodeQL alert #4 (Critical, py/full-ssrf, CWE-918) flags `upstream.putrequest(self.command, endpoint, skip_host=True)` in proxy.py. The alert is still Open on main after PR #73 merged (merge 635446a), and the post-merge main CodeQL scan re-confirmed it.

A first read (SAM, in the VM, on main at 635446a) concluded the alert is a FALSE POSITIVE in substance. Your job is to independently verify or refute that verdict. Do not take it on trust. Try to falsify it: find a path where an attacker-controlled host reaches the sink unchecked.

## The verdict to check

1. `_target()` (proxy.py ~1727) splits the request URL into (host, port, endpoint). For an absolute http URL, endpoint is `parsed.path` plus query only — it never carries a host. For origin-form, endpoint is the path and the host comes from the Host header.
2. `is_allowed()` (proxy.py ~356) normalizes the host (0x7f.0.0.1, 2130706433, 0177.0.0.1, ::ffff:127.0.0.1, 127.1, trailing dots, mixed case) and checks it against the allowlist, with optional exact-port matching.
3. The allowlist check runs twice in `_handle` (~1907): once on the requested destination (~1986), and again after a redirect target reassigns dest_host/dest_port (~2001-2003, the faf305f re-check).
4. The sink connects with `http.client.HTTPConnection(dest_host, dest_port)` (~2133) and sends `putrequest(self.command, endpoint)` (~2139). The connection target is the validated host; endpoint is only the path and cannot steer the connection to another host.
5. Therefore CodeQL flags it because it tracks endpoint into putrequest and does not credit the host check (custom is_allowed has no CodeQL model) — the guard is on the host, not on the path value itself.

## What to do

- Read the current code on this branch (it is main at 635446a plus this prompt). Confirm or correct every line number above against the actual file.
- Trace the data flow yourself: what is `endpoint`? Where do dest_host/dest_port come from? Is there ANY path (redirect reassignment, origin-form fallback, Host header, ValueError fallback, CONNECT path) where an unchecked host reaches the sink? Try to construct one.
- Check `_split_authority` and `_normalize_host` for a normalization gap that would let a non-allowlisted host pass `is_allowed`.
- Verdict: CONFIRM (false positive), REFUTE (real hole — show the exact path), or UNCERTAIN (say what is missing). Give file:line evidence for each claim. Say what would change your verdict. If REFUTE, show the exact attack request and the minimal fix.

## Rules

- Read-only on code. Do not modify proxy.py or any other code file. Do not change the alert, the branch, or any GitHub state.
- Write your report to `prompts/ssrf-4-verdict-report.md` (this file only), then commit ONLY that file with message "Verify: SSRF #4 false-positive verdict check". Do not commit anything else. Do not merge, open a PR, or post anything.
- Put the commit hash and push result at the top of the report file.
- If you cannot verify something (missing code, unclear flow), say so plainly instead of guessing.
