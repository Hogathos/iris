Agent: codex

Prompt: weave-2903-implement-1-codex-prompt.md

Started: 2026-12-11T10:30:21.849Z

Last updated: 2026-12-11T10:46:14.699Z

State: done

    #### Validation
    
    The Phase 1 tests and the added Anthropic `any` and OpenAI Chat cases failed before implementation and passed afterward.
    
    - `go test ./internal/translate/ ./internal/proxy/` passed in an LF copy. The Windows checkout's CRLF fixtures caused golden comparisons to fail.
    - `gofmt -l` reported no changed Go files. `go vet` and the architecture size check passed.
    - `make check` could not start because `make` was unavailable. The broader architecture test suite hit a Go export-data decoder error.
    - This change selects `Smoke (replay-only)` in CI. The regression tests use a fake upstream.
    tokens used
    149,213
    Implemented Weave #2903 Phase 2 in local DCO-signed commit `e4253e12bb05543a3150476062844e41ba4f4913`. The branch has no push or PR. The [status report](/C:/Users/Quant/Documents/iris/prompts/weave-2903-implement-1-status.md) lists all nine changed files and the test results.
    
    - **Confirmed red first.** The Phase 1 named case was missing the single-call flag, system instruction, rewrite signal, and `tool->auto` header. The added Anthropic `any` and OpenAI cases reproduced the missing instruction and signal. The proxy cases returned empty headers where `any->auto` or `tool->auto` was expected.
    - **Verified the fix.** All downgrade regressions passed. The full translate suite passed in the original checkout. The proxy suite failed on CRLF golden fixtures there. Both full suites passed in an LF copy with the same source changes, in 10.254s and 142.680s.
    - **Offline checks.** `gofmt -l`, `go vet`, and the architecture size check passed. PowerShell could not find `make`, so `make check` never started. The broader architecture suite failed because its Go export-data decoder supports version 4 and encountered version 5.
    
    ### PR draft for approval
    
    No PR template was found.
    
    **Title** `fix(router): surface forced tool_choice downgrades`
    
    **Body**
    
    Refs #2903, #2935, and #2936.
    
    #### Changes
    
    When the target model supports only `auto`, Weave preserves the system prompt and appends a tool-call instruction. A named choice uses the tool name sent upstream and disables parallel calls. Anthropic `any` and OpenAI `required` add a generic instruction and preserve the caller's parallel-call setting.
    
    The Anthropic Messages and OpenAI Chat Completions paths share the rewrite. The proxy reads the request transformation and sets `x-router-tool-choice-downgraded` to `tool->auto` or `any->auto`.
    
    #### Placement
    
    - `internal/translate` owns the Anthropic wire rewrite.
    - `internal/providers` defines the transformation and header constants shared by translation and dispatch.
    - `internal/proxy` sets the client response header at the dispatch boundary.
    
    #### Known limitation
    
    When a streaming OpenAI Responses request commits headers in its prelude, the later downgrade still rewrites the upstream request. The client can miss the downgrade header.
    
    #### Validation
    
    The Phase 1 tests and the added Anthropic `any` and OpenAI Chat cases failed before implementation and passed afterward.
    
    - `go test ./internal/translate/ ./internal/proxy/` passed in an LF copy. The Windows checkout's CRLF fixtures caused golden comparisons to fail.
    - `gofmt -l` reported no changed Go files. `go vet` and the architecture size check passed.
    - `make check` could not start because `make` was unavailable. The broader architecture test suite hit a Go export-data decoder error.
    - This change selects `Smoke (replay-only)` in CI. The regression tests use a fake upstream.
