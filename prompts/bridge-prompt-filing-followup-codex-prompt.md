# Bridge slice 6 follow-up: fix the /prompt endpoint and finish the verification

Reasoning effort: high

Plan (approved by Charles 2026-11-30): fix the slice-6 /prompt endpoint so it actually works, restart the server with the fixed code (one instance), and complete the verification the first run did not finish.

## Context

The slice-6 run (bridge-prompt-filing-codex-prompt.md) exited 0, but the deliverable does not work:
- The server currently running is still the OLD slice-5 code. Muse tested POST /prompt through the bridge and got {"error": "unknown path"} — the endpoint does not exist in the running server.
- The smoke-test prompt (bridge-filing-smoke-test-codex-prompt.md) was never filed to GitHub.
- Pyright reports two problems in C:\Users\Quant\Documents\iris\status_server.py: (1) ERROR: "isreserved" is not a known attribute of module "ntpath"; (2) WARNING: Shadows built-in name 'format' — that one is known and benign (the slice-4 log_message override), leave it alone.

The server file lives at C:\Users\Quant\Documents\iris\status_server.py on the Dell (HOG-MACHINE). It is untracked in the iris repo root; do NOT commit it. It binds ("100.81.3.18", 8000). The watcher (tools/bridge_watcher.py, background task IrisBridgeWatcher) polls the repo prompts/ folder on branch verify-check-library/review every 120s. Routing is by filename only: -codex-prompt.md → Codex, plain -prompt.md → Muse. The filename is never renamed — the name IS the routing.

Challenge the frame (standing rule): if a simpler or sturdier way to do this exists, say so in your run output, then do the specified approach unless it is broken. Do not block waiting for an answer — this run is headless.

## Task

1. Find the `isreserved` call in status_server.py and fix it. `ntpath` has no `isreserved` — do not call a stdlib function without checking it exists first (verify in the REPL if unsure). Replace it with a real check: the filename must end with "-prompt.md", be a plain filename with no path separators (/ or \) and no "..". For reserved Windows names (CON, PRN, AUX, NUL, COM1–COM9, LPT1–LPT9), check the base name upper-cased against an explicit set. Keep the rest of the endpoint as specified in slice 6: read the body with Content-Length, json.loads, 400 {"error": "invalid json"} on bad JSON, 400 {"error": "bad filename"} on validation failure, write to C:\Users\Quant\Documents\iris\prompts\<filename> (UTF-8), git add + commit + push on branch verify-check-library/review (commit message "File prompt <filename> via bridge"), answer 200 {"filed": "<filename>", "pushed": true} on success (or "pushed": false with the git error if the push fails — the file is still written).
2. Stop ALL running status_server.py instances. Two were running as of 06:40 EST (PIDs 9888 and 14912, both started 6:26:01 AM) — duplicates; only ONE server may run. Check live with Get-Process / Get-CimInstance (PIDs may have changed) and confirm none remains before starting the new one.
3. Start the fixed server (exactly one instance) and leave it running. Confirm GET / returns log_tail and seen_count.
4. Run the verification from the Dell, against the live server:
   - POST {"filename": "test.txt", "content": "x"} → expect 400 {"error": "bad filename"}.
   - POST the smoke-test prompt: filename "bridge-filing-smoke-test-codex-prompt.md", content "Reply with the single line: bridge filing smoke test OK. Do nothing else." → expect {"filed": "bridge-filing-smoke-test-codex-prompt.md", "pushed": true}. Confirm the file is on origin (git log origin/verify-check-library/review). NOTE: the watcher WILL pick up this smoke-test prompt and run it — that is intended; it proves the whole chain end to end. Do NOT delete the smoke-test file afterward.
   - Do NOT report the endpoint as working unless the smoke-test file is confirmed on origin.
5. Do NOT change the existing endpoints (GET /, POST /watcher/stop, POST /watcher/start) or the log_message override. Do NOT commit status_server.py.
6. Run ruff format on status_server.py before finishing (the repo rule: an implementer must format before handing off). If ruff is not available, say so in the run output.
7. Report in the run output: what was wrong, what you changed, the verification results (including the exact responses), and anything that did not verify.
