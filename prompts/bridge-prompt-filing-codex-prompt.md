# Bridge slice 6: prompt-filing endpoint (POST /prompt)

Reasoning effort: high

Plan (approved by Charles 2026-11-30): add a POST /prompt endpoint to the bridge status server so a prompt can be filed through the bridge. The server writes the prompt file, commits and pushes it, and the watcher picks it up.

## Context

The bridge status server lives at C:\Users\Quant\Documents\iris\status_server.py on the Dell (HOG-MACHINE). It is untracked in the iris repo root; do NOT commit it — the bridge gets its own home later. It already has:
- GET / returning {"status": "ok", "log_tail": [...10 lines...], "seen_count": N}
- POST /watcher/stop (schtasks /End) and POST /watcher/start (schtasks /Run) for the IrisBridgeWatcher scheduled task
- log_message override at class level, silencing request logging

The watcher (tools/bridge_watcher.py, background task IrisBridgeWatcher) polls the repo prompts/ folder on branch verify-check-library/review every 120s. Routing is by filename only:
- a file is only a runnable prompt if its name ends in -prompt.md
- -codex-prompt.md → Codex, plain -prompt.md → Muse
- the filename is never renamed or normalized — the name IS the routing. Preserve it exactly.

Challenge the frame (standing rule): if a simpler or sturdier way to do this exists, say so in your run output, then do the specified approach unless it is broken. Do not block waiting for an answer — this run is headless.

## Task

Add a POST /prompt endpoint to StatusHandler.do_POST in C:\Users\Quant\Documents\iris\status_server.py:

1. Read the request body using the Content-Length header. Parse it with json.loads. The body is {"filename": "...", "content": "..."}.
   - If the JSON is invalid, answer 400 with {"error": "invalid json"}.
2. Validate the filename:
   - It must end with "-prompt.md" (this accepts both -prompt.md (Muse) and -codex-prompt.md (Codex) — both end in -prompt.md).
   - It must be a plain filename with no path separators (/ or \) and no ".." — reject directory traversal.
   - On validation failure, answer 400 with {"error": "bad filename"} (or a more specific message).
3. Write the content to C:\Users\Quant\Documents\iris\prompts\<filename> (UTF-8).
4. In C:\Users\Quant\Documents\iris, run git add, commit, and push on branch verify-check-library/review (commit message: "File prompt <filename> via bridge"). Use subprocess, the same way the existing stop/start endpoints use subprocess for schtasks. If the push fails on auth, report it — do not work around it.
5. Answer 200 with {"filed": "<filename>", "pushed": true} on success. If the git push fails, answer 200 with {"filed": "<filename>", "pushed": false, "error": "<git error>"} — the file is still written.
6. Do NOT change the existing endpoints (GET /, POST /watcher/stop, POST /watcher/start) or the log_message override. Do NOT commit status_server.py.
7. Run ruff format on status_server.py before finishing (the repo rule: an implementer must format before handing off). If ruff is not available, say so in the run output.

## Verification (do this in the run)

1. Syntax-check the file (python -m py_compile) and run ruff format.
2. Stop the currently running status server first — only ONE status server may run at a time (check with Get-Process python) — then start the new code and leave it running. Confirm GET / still returns log_tail and seen_count.
3. POST {"filename": "test.txt", "content": "x"} → expect 400 {"error": "bad filename"}.
4. POST a smoke-test prompt: filename "bridge-filing-smoke-test-codex-prompt.md", content "Reply with the single line: bridge filing smoke test OK. Do nothing else." → expect {"filed": "bridge-filing-smoke-test-codex-prompt.md", "pushed": true}. Confirm the file is on origin (git log origin/verify-check-library/review). NOTE: the watcher WILL pick up this smoke-test prompt and run it — that is intended; it proves the whole chain end to end. Do NOT delete the smoke-test file afterward.
5. Report in the run output: what you changed, the verification results (including the exact responses), and anything that did not verify.
