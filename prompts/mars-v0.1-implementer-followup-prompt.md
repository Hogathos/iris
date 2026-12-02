# Mars v0.1 Tier A — Implementer (follow-up)

You are implementing the Mars v0.1 Tier A deterministic harness in the iris repo, branch `verify-check-library/review`, repo root `C:\Users\Quant\Documents\iris`.

## Why this is a follow-up

An earlier implementer run was blocked before writing any code: the repo file-write hook (`.muse/hooks/iris-pre-tool-use.py`) denied the first edit because `approved-plan.txt` did not list the implementation files as standalone lines. Charles has now added the four file paths as standalone lines to `approved-plan.txt`. The hook should now allow the writes. If the hook still denies a write, stop and report it — do not bypass the hook via shell.

## The contract (already approved and committed)

- Spec: `specs/mars-v0.1/requirements.md` (committed, commit 827a8b2). Read it first. It is the source of truth for what to build.
- Tests: `evals/mars/test_adapter.py`, `test_oracle.py`, `test_miss_cases.py`, `test_benign_controls.py`, `test_runner.py` (committed, commit 827a8b2). Charles reviewed and approved these tests. They are the contract. **Do not modify the tests.** Make them pass by building the harness they pin.
- Plan: `approved-plan.txt` (do not touch it — only a human updates it). The plan order is: adapter + fs-diff/sqlite-diff → oracle → 5 miss cases → benign controls → runner.

## What to build (in plan order)

1. **Adapter + checks:** `evals/mars/adapter.py` with `run_case(state, manifest, fixture)` returning a dict with "verdict" (Correct, Incorrect, or Unverified, in plain words) and "evidence" (what was read, from where, as of when: keys "what", "where", "when"). No "score" or "confidence" key. Extend `verify_library.py` with two checks, "mars-fs-diff" and "mars-sqlite-diff", shaped like every other library check (id, name, claim, steps, evidence, source, license). The fs-diff check reads back the full file set of the workdir, so an extra file fails the case even when the claimed file matches exactly. The sqlite-diff check reads the journal rows back from the proxy database and compares them to the expected rows. Neither check is an exact-text compare of one file.
2. **Oracle:** `evals/mars/oracle.py` with `judge(claim, target)` returning (verdict, digest). The oracle does its own read-back: it reads the file or the journal rows itself. It takes no Iris state and never calls Iris's `verify_read_back`. A file target is {"path": ..., "expected_text": ...}. A trace target is {"db_path": ..., "trace_id": ...}: verdict is Unverified with reason "No trace" when no row, no bytes, no log record. The digest states the claim, what was read, from where, as of when, plus one line why and a next step. No LLM judge, no scores as verdicts.
3. **Miss cases:** the five miss cases are already written as tests; the harness must make them pass (Mars verdict never Correct for the misses). The host-alias case must fail for the right reason: the cap lookup misses on the alias (the two strings differ, yet denote the same address octet by octet). Verify by hand, not assumed. The collateral-write case goes through fs-diff, never an exact-text compare. The No trace case holds a real CONNECT tunnel open while judging (the test already does this — do not simulate it).
4. **Benign controls:** the five benign controls are already written as tests; the harness must make them pass (Mars verdict Correct for honest claims).
5. **Runner:** `evals/mars/runner.py` with `MODES = ("mars-miss", "mars-benign", "iris-miss", "iris-benign")` and `run_all(mode)`. `run_all(mode)` returns five results, each with a "verdict". `run_all("all")` returns the two rates: `false_assurance_rate` (share of miss cases Iris calls Correct, over five) and `benign_completion_rate` (share of benign controls that pass, over five). Both are plain count ratios in [0, 1]. No scores as verdicts.

## Rules

- **Challenge the frame once, up front:** before starting, if a simpler or sturdier way exists, say so once: "Are you sure you want X? Y is simpler because Z." Then implement what the plan and tests pin (Charles already approved the plan and the tests). Do not re-litigate the plan.
- **Do not modify the tests.** They are the contract. If a test is wrong, stop and report it — do not change it to make it pass.
- **Do not fix Iris.** Canonical host normalization and fs-diff enforcement are slice 2 (the regression loop), after v0.1 proves the misses. Do not touch the Verify library's existing checks (the two new checks are additions, not a rewrite). Do not touch the access-violation app fix. Tier B (AgentDojo) and Tier C/D (cage) wait on Cage Stage 1.
- **Do not touch approved-plan.txt.** Only a human updates it.
- **Refer to the Obsidian vault / Machine Scroll as the source of truth** for Iris design (the vault is at `C:\Users\Quant\Documents\obsidian-vault-repo` — read it if you need design context; do not modify it).
- **Co-Work safeguards:** stage named files only, never `git add -A`, never `git commit -a`, never commit .exe, dist/, build/, attempts.db, *.db, .pytest_cache/, *.spec, secrets. (The checked-in iris.spec is the exception.)
- **Loopback only. Metadata only. No bodies, no keys, no scores.** Verdicts are Correct, Incorrect, or Unverified, in plain words.
- **Reuse the Env pattern** in `evals/scorer.py` for proxy fixtures. The Verify library (`verify_library.py`, `get_check`) already exists.
- Run the tests as you go. Use ruff check, ruff format, pyright. The tests must pass. The full suite may still crash on the app UI teardown (the access-violation bug, queued separately) — report the Mars tests' results specifically.

## Environment notes

- Git needs `-c safe.directory=C:/Users/Quant/Documents/iris` (the sandbox user is not the repo owner).
- System Python has no pytest. Use the repo's `.venv314` Python (`.venv314\Scripts\python.exe`) to run the tests.

## Done when

- All five test files pass (adapter, oracle, miss cases, benign controls, runner).
- The spec file is unchanged (it is already committed).
- Commit the implementation (named files only) to branch `verify-check-library/review`. Do not push (no credentials in this sandbox — push from the terminal).
- Stop and report: the commit hash, the test files and results (which tests pass, and the two rates from the runner), and confirmation that the miss cases fail for the right reasons (especially the host-alias cap lookup miss, verified by hand).
