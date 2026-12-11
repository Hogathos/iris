# Weave issue #2903 Phase 1 — read-only verification report

Model: GPT-6.2 Sol. Effort: medium.

Before starting: are you sure you want this exact approach? If a simpler or sturdier way exists, say so once, up front: "Are you sure you want X? Y is simpler because Z." Then do what is asked.

## Background

Phase 1 is done: local commit `73d2484ce` ("test(router): cover named tool choice downgrades") sits on branch `fix/2903-tool-choice-downgrade` in the clone at `C:\Users\Quant\Documents\weave-router`, on top of `main` (`b3e01d665`). The previous run's status report was truncated, so the failing-test output and sign-off were not captured. This run is read-only: change nothing, commit nothing, push nothing. It exists only to capture the missing record for Charles's review.

## Facts you need

- Clone: `C:\Users\Quant\Documents\weave-router`, origin `https://github.com/Hogathos/router`, branch `fix/2903-tool-choice-downgrade` already checked out.
- Go 1.27.4 is installed. Before any go command, in the same PowerShell session set `$env:GOMODCACHE = "C:\Users\Quant\Documents\go-cache\mod"`, `$env:GOCACHE = "C:\Users\Quant\Documents\go-cache\build"`, and `$env:GOPROXY = "off"`. Do NOT run `go mod download` — this shell has no network and the module cache is already populated.
- For git commands in the clone use `git -c safe.directory=C:\Users\Quant\Documents\weave-router`.
- A stray `prompts/` directory in the clone is not yours: leave it alone.

## Task

1. Report `git show --stat HEAD` for the clone (files changed, insertions).
2. Report the full commit message including any `Signed-off-by` line (`git log -1 --format=%B`).
3. Re-run the two new tests and report the output verbatim:
   - The translate test (in `internal/translate`, the one covering the system-prompt instruction / `disable_parallel_tool_use` / downgrade signal).
   - The proxy test `TestProxyMessages_NamedToolChoiceDowngradeResponseHeader` in `internal/proxy`.
   Run each with `go test -run <TestName> ./internal/translate/` and `./internal/proxy/` respectively, from the clone root, with the cache env vars set. Report the exact command and the full output for each, including the `--- FAIL` lines and assertion messages.
4. Confirm the working tree is otherwise clean (`git status --short`): only the stray `prompts/` should appear.

## Hard limits

- Read-only. No edits, no new files in the clone, no commits, no push, no implementation.
- Do not touch the stray `prompts/` directory.
- If a test unexpectedly PASSES, say so plainly at the top of the report — that changes the review.
- Report to stdout and to `prompts/weave-2903-test-first-9-status.md` in the iris repo. Keep the report compact: stat, commit message, the two test outputs, git status. No test file text this time — Charles will push the branch and the files will be read from GitHub.
