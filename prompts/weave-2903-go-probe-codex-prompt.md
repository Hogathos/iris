# Weave issue #2903 — Go probe: is Go installed anywhere on the Dell? (Codex, standard effort)

You are Codex (GPT), working on Charles's Dell. One shot, standard effort. Report to stdout; the watcher commits only the status file.

## Frame check (once, before you do anything)

Are you sure this needs more than a few read-only checks? The simpler alternative is: look in the standard places, report what you find, stop. If that is all this is, do that — do not install anything, do not change anything.

## Background

Phase 1 of the Weave #2903 fix stopped at the Go prerequisite: `go version` failed in PowerShell with CommandNotFoundException, so Go 1.26+ could not be verified. No fork branch, test, commit, or push was created. Before Charles is asked to install Go, check whether it is already on the machine but not on PATH.

## Task

In PowerShell, check (read-only) for a Go installation and report exactly what you find:

1. `where.exe go` and `go version` (confirm the original failure).
2. `Test-Path 'C:\Program Files\Go\bin\go.exe'` and, if present, run it with `version`.
3. `Test-Path "$env:LOCALAPPDATA\go\bin\go.exe"`, `Test-Path "$env:USERPROFILE\go\bin\go.exe"`, and any `go` under scoop (`$env:USERPROFILE\scoop\apps\go`) or Chocolatey (`C:\ProgramData\chocolatey\bin\go.exe`, `C:\tools\go`).
4. Search `$env:Path` for any entry containing "go" and list it.
5. If a `go.exe` is found anywhere, report its full path and its `go version` output.

Report the findings to stdout and to `prompts/weave-2903-go-probe-status.md` in this branch, ending with one line: either "Go found at <path>, version <x>" or "Go not found on this machine".

## Do not

- Install Go or any other software.
- Modify PATH, the registry, or any file outside the status file.
- Clone anything, create any branch, write any test, or open a PR.
- Restart the watcher.
