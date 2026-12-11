# Weave issue #2903 — Phase 1: failing regression test first (Codex, standard effort)

You are Codex (GPT), working on Charles's Dell. One shot, standard effort. Charles said "go do it" and time matters — this issue gets claimed within hours. Report to stdout; the watcher commits only the status file.

## Frame check (once, before you do anything)

Are you sure this needs more than the steps below? The simpler alternative is: check Go, clone the fork, write one failing test, report it, stop. If that is all this phase is, do that — do not implement the fix, do not restructure anything.

## Background

weave-os/router issue #2903: for models flagged `CapAutoToolChoiceOnly`, the router silently rewrites a forced `tool_choice` to `auto`. The fix (a later phase, NOT this one) is: a response header naming the downgrade plus a system-prompt instruction preserving the intent, in `internal/translate`, test-first. This phase writes ONLY the failing regression test.

SAM verified before filing (2026-12-10 ~21:34 EST, GitHub API): #2903 is OPEN, no assignee, no linked PR. Two sub-issues also exist and are open and unclaimed: #2935 (translate: keep forced tool_choice intent) and #2936 (proxy: report a downgraded forced tool_choice in a response header). A Hogathos fork of weave-os/router is being created; it should exist at https://github.com/Hogathos/router by the time you run.

## Prerequisites — check first, stop and report if missing

- Go 1.26+ installed: run `go version`. If Go is not installed or is below 1.26, STOP and report back. Do not guess and do not install it yourself.
- Re-verify #2903 is still open and unclaimed (no linked PR, no assignee) before starting. If it is claimed or closed, STOP and report back. Do not pick a different issue on your own.

## Task (this phase only)

1. Clone the Hogathos fork to its own folder in Documents (e.g. `Documents\weave-router`); if it is already cloned there, reuse it and fetch. Branch from main: `fix/2903-tool-choice-downgrade`.
2. Read `AGENTS.md` and `CLAUDE.md` and `.agents/skills/where-does-this-go/SKILL.md` before writing code. Strict layering: imports flow inward only. New behavior goes in a new focused file, never as a new method/field on `proxy.Service`. Do not grow `proxy.Service`, do not add context keys in `internal/proxy`, do not add model-name string matching outside the catalog, do not add `//nolint`, do not duplicate code. Use the constants in `internal/providers` for provider/model names, never magic strings. Real assertions only — tautological assertions are rejected by this repo.
3. Write the failing regression test FIRST in `internal/translate`, asserting the header (`x-router-tool-choice-downgraded: tool->auto`) and the system-prompt instruction ("Respond only by calling the `ping` tool" — using the actual forced tool name) are present on a forced choice to a `CapAutoToolChoiceOnly` model. Run it and confirm it FAILS — that is the point of this phase.
4. Show the full test text in the status file and stdout. Commit ONLY the test file (named file, never `git add -A`, never `git commit -a`) with DCO sign-off (`git commit -s`) and a Conventional Commits message (e.g. `test(translate): ...`). Push the fork branch. Report the commit hash.
5. STOP. Do not implement the fix. Do not open a PR. Charles reviews the test before implementation.

Report what was done (Go version, issue state, fork branch, test file, failing-test output, commit hash) to stdout and to `prompts/weave-2903-test-first-status.md` in this branch.

## Do not

- Implement the fix in this phase.
- Change, commit, or push any file other than the test file.
- Open a PR.
- Restart the watcher.
