# Weave issue #2903 — Phase 1 (retry 7): failing regression tests first, split by boundary (Codex, standard effort)

You are Codex (GPT), working on Charles's Dell. One shot, standard effort. Charles said "go do it" and time matters — this issue gets claimed within hours. Report to stdout; the watcher commits only the status file.

## Frame check (once, before you do anything)

Are you sure this needs more than the steps below? The simpler alternative is: check Go, use the clone and the module cache that are already there, write two failing tests, commit them locally, report them, stop. If that is all this phase is, do that — do not implement the fix, do not restructure anything.

## Background

weave-os/router issue #2903: for models flagged `CapAutoToolChoiceOnly`, the router silently rewrites a forced `tool_choice` to `auto`. The fix (a later phase, NOT this one) is: a response header naming the downgrade plus a system-prompt instruction preserving the intent, in `internal/translate`, test-first. This phase writes ONLY the failing regression tests.

What is already true (do not redo it):
- Go is installed: `go version go1.27.4 windows/amd64`.
- The Hogathos fork (https://github.com/Hogathos/router) is already cloned by Charles to `C:\Users\Quant\Documents\weave-router`. Use that clone.
- Local branch `fix/2903-tool-choice-downgrade` already exists in the clone and was already checked out (verified in the previous run). Verify with `git branch --show-current`; if you are already on it, proceed without any checkout command. Do not create a second branch.
- Issue #2903 was verified open and unclaimed (Backlog, no assignee, no linked branch or PR).
- The module cache is already populated by Charles at `C:\Users\Quant\Documents\go-cache\mod` (build cache at `C:\Users\Quant\Documents\go-cache\build`). Use it; do not download anything.
- The watcher sandbox now allows writes to the clone (a previous run created the branch). If a write the test work itself needs is denied (writing a test file, committing), STOP and report that — do not route around it. A denied optional or cleanup step is not a stop condition: skip it and continue.

## The split (decided: the header lives at the proxy boundary)

The previous run established that the response header cannot be tested from `internal/translate`: the header goes on the client response at the proxy/serving boundary, and the repo's import ratchet bars translate tests from importing `internal/proxy`. A test reading `PreparedRequest.Headers` would check the upstream request header and miss the client response contract. So this phase writes TWO failing tests, one per side of the boundary:

(a) In `internal/translate`: the system-prompt instruction is appended ("Respond only by calling the `ping` tool" — using the actual forced tool name), `disable_parallel_tool_use` is sent for a named choice, and the downgrade is exposed as a signal the proxy can read (the marker/flag the proxy will use to set the header).
(b) At the proxy/serving boundary (where the response header is set): the client response carries `x-router-tool-choice-downgraded: tool->auto` when the downgrade signal is present.

Both tests must FAIL now — the behavior does not exist yet. Read the translate and proxy code at the downgrade seam first and write each test against the seam that exists; do not invent a seam, and do not import `internal/proxy` from a translate test.

## Prerequisites — check first, stop and report if missing

- `go version` must return 1.26+. If Go is not found, STOP and report back.
- Verify the clone exists at `C:\Users\Quant\Documents\weave-router` and its origin is the Hogathos fork (`git remote -v`, local only). If the clone is not there, STOP and report back. Do not clone it yourself (network to GitHub is blocked from this shell) and do not guess another path.
- Git ownership: the clone belongs to Quant and this session runs as a different user, so git may refuse it as unsafe. Use a per-command `git -c safe.directory=C:\Users\Quant\Documents\weave-router` prefix on every git command in this run. Do not change any global git config.
- Go module cache: before running any go command, set `$env:GOMODCACHE = "C:\Users\Quant\Documents\go-cache\mod"`, `$env:GOCACHE = "C:\Users\Quant\Documents\go-cache\build"`, and `$env:GOPROXY = "off"` in the same PowerShell session. Verify the module cache directory exists first; if it is missing, STOP and report back. The build cache directory may not exist yet — `go mod download` does not create it — so create it with `New-Item -ItemType Directory -Force` if it is missing, then proceed. Do NOT run `go mod download` — this shell has no network and the module cache is already populated.
- A stray `prompts/` directory may exist inside the weave clone (a status-file copy from a previous run). Leave it alone: do not delete it, do not commit it. Commit only the test files.

## Task (this phase only)

1. In the existing clone, confirm you are on local branch `fix/2903-tool-choice-downgrade` (it already exists and was already checked out; report that). Do not fetch. Do not run a checkout command if you are already on it.
2. Read `AGENTS.md` and `CLAUDE.md` and `.agents/skills/where-does-this-go/SKILL.md` before writing code. Strict layering: imports flow inward only. New behavior goes in a new focused file, never as a new method/field on `proxy.Service`. Do not grow `proxy.Service`, do not add context keys in `internal/proxy`, do not add model-name string matching outside the catalog, do not add `//nolint`, do not duplicate code. Use the constants in `internal/providers` for provider/model names, never magic strings. Real assertions only — tautological assertions are rejected by this repo.
3. Write the two failing regression tests FIRST — (a) in `internal/translate`, (b) at the proxy/serving boundary — as described in The split above. Run them (`go test`, local, no network, with the cache env vars set) and confirm they FAIL — that is the point of this phase.
4. Show the full test text in the status file and stdout. Commit ONLY the test files locally (named files, never `git add -A`, never `git commit -a`) with DCO sign-off (`git commit -s`) and a Conventional Commits message (e.g. `test(translate): ...`). Report the commit hash.
5. STOP. Do not push — Charles pushes the fork branch from his own terminal. Do not implement the fix. Do not open a PR. Charles reviews the tests before implementation.

Report what was done (Go version, clone/origin check, fork branch, test files, failing-test output, commit hash) to stdout and to `prompts/weave-2903-test-first-8-status.md` in this branch.

## Do not

- Clone, fetch, or push (the shell cannot reach GitHub; Charles handles the network steps).
- Run `go mod download` or any other network fetch for modules.
- Implement the fix in this phase.
- Change, commit, or push any file other than the test files.
- Open a PR.
- Restart the watcher.
