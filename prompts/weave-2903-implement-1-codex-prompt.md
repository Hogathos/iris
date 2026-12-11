# Weave issue #2903 Phase 2 — implement the downgrade fix (test-first for added cases)

Model: GPT-6.2 Sol. Effort: high.

Before starting: are you sure you want this exact approach? If a simpler or sturdier way exists, say so once, up front: "Are you sure you want X? Y is simpler because Z." Then do what is asked.

## Background

Phase 1 landed: commit `73d2484ce` on branch `fix/2903-tool-choice-downgrade` in the clone at `C:\Users\Quant\Documents\weave-router` (origin `https://github.com/Hogathos/router`), pushed to the fork. Two failing tests define the fix:

- `internal/translate/tool_choice_downgrade_test.go` — `TestPrepareAnthropic_NamedToolChoiceDowngrade`: forced named choice on a `CapAutoToolChoiceOnly` model downgrades to `auto`, sends `disable_parallel_tool_use`, preserves the original system prompt, appends "Respond only by calling the `ping` tool", and reports the rewrite in `prepared.Stats.Transformations`.
- `internal/proxy/tool_choice_downgrade_test.go` — `TestProxyMessages_NamedToolChoiceDowngradeResponseHeader`: the client response carries `x-router-tool-choice-downgraded: tool->auto`.

Charles reviewed the tests in plain words and approved continuing. This phase implements against them, and covers two sibling cases the Phase 1 tests do not: the `{"type":"any"}` forced form, and OpenAI-format requests that hit the same downgrade on the cross-format path (`internal/translate/emit_anthropic.go` around line 660).

## Facts you need

- Clone: `C:\Users\Quant\Documents\weave-router`, branch `fix/2903-tool-choice-downgrade` already checked out, HEAD is the Phase 1 test commit. Do not fetch; this shell has no network.
- Go 1.27.4 is installed. Before any go command, in the same PowerShell session set `$env:GOMODCACHE = "C:\Users\Quant\Documents\go-cache\mod"`, `$env:GOCACHE = "C:\Users\Quant\Documents\go-cache\build"`, and `$env:GOPROXY = "off"`. Do NOT run `go mod download` — the module cache is already populated.
- For git commands in the clone use `git -c safe.directory=C:\Users\Quant\Documents\weave-router`.
- A stray `prompts/` directory in the clone is not yours: leave it alone, do not commit it.
- Repo rules, review-blocking: read `AGENTS.md`, `CLAUDE.md`, and `.agents/skills/where-does-this-go/SKILL.md` in the clone before writing code, and follow them. In particular: strict layering, imports inward only; new behavior in a new focused file, never a new method/field on `proxy.Service`; do not grow `proxy.Service`; do not add context keys in `internal/proxy`; do not add model-name string matching outside the catalog; no `//nolint`; no duplicated code; no silent fallbacks; do not hand-edit generated code under `internal/sqlc/`; use constants in `internal/providers`, never magic strings. If the change touches a path-gated surface, note that the `Smoke (replay-only)` CI check will run; add a smoke scenario only if the bug class needs a real upstream call (this one should not).
- DCO sign-off on the commit: `git commit -s`. Conventional Commits message. Stage named files only; never `git add -A`, never `git commit -a`. Never commit `.exe`, `dist/`, `build/`, `*.db`, `.pytest_cache/`, `*.spec`, or secrets.

## Task, in order

1. **Confirm red.** Re-run both Phase 1 tests. Report the failing output. If either test unexpectedly passes, STOP and report — do not implement.
2. **Add the `any` cases, test-first.** Extend both test files with the `{"type":"any"}` form: translate side — downgrade to `auto`, original system preserved, an appended instruction that the model must respond by calling a tool (no specific name), rewrite reported; proxy side — response header `x-router-tool-choice-downgraded: any->auto`. Do not require `disable_parallel_tool_use` for `any` (parallel calls are still valid there). Run the new cases and report them failing before implementing.
3. **Check the cross-format path.** Read the OpenAI-format downgrade in `emit_anthropic.go`. If the fix in step 4 lands in shared code and covers it, add a test case proving it. If it is a separate mechanism that would double the change, do not force it: implement the Anthropic path, and state the cross-format gap explicitly in your report and in the PR body draft as a known limitation.
4. **Implement.** System-prompt instruction append (named: actual forced tool name; `any`: generic must-call-a-tool), `disable_parallel_tool_use` for a named choice, and the response header set from the transformation signal at the proxy boundary. Smallest change that makes all tests pass and obeys the repo rules above. Do not do the bigger variants from the issue (retry on another model, error instead of 200).
5. **Verify.** Run `go test ./internal/translate/ ./internal/proxy/` in full and report the result. Then try `make check` from the clone root. If `make check` needs network access this shell does not have, report exactly which step failed for that reason and run the offline subset instead: `gofmt -l` on changed files, `go vet` on the changed packages, and the package tests above.
6. **Commit locally.** Named files only, `git commit -s`, conventional message (e.g. `fix(router): surface forced tool_choice downgrades`). Report the commit hash. Do NOT push — Charles pushes from his terminal. Do NOT open the PR.
7. **Draft the PR text.** In your report, draft the exact PR title and body for Charles's approval. Reference #2903, #2935, and #2936. State what changed, which forced forms and request formats are covered, any known limitation from step 3, and how it was tested. Fill the repo's PR template shape if one exists in the clone (`.github/pull_request_template.md` or similar); if none exists, say so.

## Hard limits

- No push, no PR, no contact with the Weave maintainers. The PR title/body come back to Charles for exact-text approval first.
- If a write the work itself needs is denied, STOP and report. A denied optional step is not a stop condition.
- Report to stdout and to `prompts/weave-2903-implement-1-status.md` in the iris repo: red confirmation, new-case failures, cross-format finding, files changed, full package test results, `make check` result or offline subset, commit hash, and the PR title/body draft.
