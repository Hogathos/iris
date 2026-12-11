Agent: codex

Prompt: weave-2903-test-first-5-codex-prompt.md

Started: 2026-12-11T04:12:38.750Z

Last updated: 2026-12-11T04:18:38.821Z

State: running

    reasoning effort: medium
    reasoning summaries: none
    session id: 01a2634d-98f1-70a2-94f2-ddf0ed170ff5
    --------
    user
    # Weave issue #2903 — Phase 1 (retry 4): failing regression test first (Codex, standard effort)
    
    You are Codex (GPT), working on Charles's Dell. One shot, standard effort. Charles said "go do it" and time matters — this issue gets claimed within hours. Report to stdout; the watcher commits only the status file.
    
    ## Frame check (once, before you do anything)
    
    Are you sure this needs more than the steps below? The simpler alternative is: check Go, use the clone that is already there, write one failing test, commit it locally, report it, stop. If that is all this phase is, do that — do not implement the fix, do not restructure anything.
    
    ## Background
    
    weave-os/router issue #2903: for models flagged `CapAutoToolChoiceOnly`, the router silently rewrites a forced `tool_choice` to `auto`. The fix (a later phase, NOT this one) is: a response header naming the downgrade plus a system-prompt instruction preserving the intent, in `internal/translate`, test-first. This phase writes ONLY the failing regression test.
    
    What is already true (do not redo it):
    - Go is installed: `go version go1.27.4 windows/amd64` (verified in the previous run).
    - The Hogathos fork (https://github.com/Hogathos/router) is already cloned by Charles to `C:\Users\Quant\Documents\weave-router`. Use that clone.
    - Issue #2903 was verified open and unclaimed (Backlog, no assignee, no linked branch or PR) — most recently in the previous run, via the issue page.
    - The previous run was blocked by the filesystem sandbox: git in this shell cannot reach GitHub on port 443, and the clone was outside the writable workspace. The watcher has now been restarted with the widened sandbox, so the clone at `C:\Users\Quant\Documents\weave-router` should be writable. If it still is not, STOP and report that — do not route around it.
    
    ## Prerequisites — check first, stop and report if missing
    
    - `go version` must return 1.26+. If Go is not found, STOP and report back.
    - Verify the clone exists at `C:\Users\Quant\Documents\weave-router` and its origin is the Hogathos fork (`git remote -v`, local only). If the clone is not there, STOP and report back. Do not clone it yourself (network to GitHub is blocked from this shell) and do not guess another path.
    - Git ownership: the clone belongs to Quant and this session runs as a different user, so git may refuse it as unsafe. Use a per-command `git -c safe.directory=C:\Users\Quant\Documents\weave-router` prefix on every git command in this run. Do not change any global git config.
    
    ## Task (this phase only)
    
    1. In the existing clone, branch from main locally (no fetch): `fix/2903-tool-choice-downgrade`. If that branch already exists locally, switch to it and report that it existed.
    2. Read `AGENTS.md` and `CLAUDE.md` and `.agents/skills/where-does-this-go/SKILL.md` before writing code. Strict layering: imports flow inward only. New behavior goes in a new focused file, never as a new method/field on `proxy.Service`. Do not grow `proxy.Service`, do not add context keys in `internal/proxy`, do not add model-name string matching outside the catalog, do not add `//nolint`, do not duplicate code. Use the constants in `internal/providers` for provider/model names, never magic strings. Real assertions only — tautological assertions are rejected by this repo.
    3. Write the failing regression test FIRST in `internal/translate`, asserting the header (`x-router-tool-choice-downgraded: tool->auto`) and the system-prompt instruction ("Respond only by calling the `ping` tool" — using the actual forced tool name) are present on a forced choice to a `CapAutoToolChoiceOnly` model. Run it (`go test`, local, no network) and confirm it FAILS — that is the point of this phase.
    4. Show the full test text in the status file and stdout. Commit ONLY the test file locally (named file, never `git add -A`, never `git commit -a`) with DCO sign-off (`git commit -s`) and a Conventional Commits message (e.g. `test(translate): ...`). Report the commit hash.
    5. STOP. Do not push — Charles pushes the fork branch from his own terminal. Do not implement the fix. Do not open a PR. Charles reviews the test before implementation.
    
    Report what was done (Go version, clone/origin check, fork branch, test file, failing-test output, commit hash) to stdout and to `prompts/weave-2903-test-first-5-status.md` in this branch.
    
    ## Do not
    
    - Clone, fetch, or push (the shell cannot reach GitHub; Charles handles the network steps).
    - Implement the fix in this phase.
    - Change, commit, or push any file other than the test file.
    - Open a PR.
    - Restart the watcher.
    
    
    codex
    The local test-only path is enough for this phase. I’ll check Go and the existing fork, then use the test-driven development and verification skills to confirm the regression fails before recording the result.
