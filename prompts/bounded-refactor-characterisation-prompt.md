# Bounded refactor — characterisation tests first

Model: Muse Spark 1.3 (Muse Code). Effort: Medium.

## Approved plan

Charles approved the bounded refactor plan on 2026-12-08, including both open choices: remove the Developer page menu item, and restore `set_watching` and `lift_red_button`. The plan is at `specs/bounded-refactor/plan.md`. The requirements are at `specs/bounded-refactor/requirements.md`. The behavior list is at `specs/bounded-refactor/characterisation.md`. Read all three before writing anything.

## Your job — tests ONLY

Write the characterisation tests for the refactor. Do NOT implement the refactor. Do NOT change any source file. Do NOT edit any existing test file.

- Write new test files only, under `tests/`, named `test_refactor_characterisation_*.py`, one file per behavior group A–F from the characterisation list.
- Cover the 63 behaviors in `specs/bounded-refactor/characterisation.md`. The 7 UNCOVERED behaviors need new tests. The rest already have named tests — do not duplicate them; write a test only where the behavior list says UNCOVERED or where the named coverage is partial.
- The shell-starts-without-devpanel test (A11) is expected to FAIL on the old code by design — the split is what fixes it. Record that failure explicitly. Do not "fix" it by changing source.
- Every other characterisation test must PASS on the old code. If one fails, the behavior list or your test is wrong — investigate, do not change source to make it pass.
- Run the full test suite with pytest on this machine and report the counts.

## Base

Base: `origin/main` commit `20d068e`. You are on branch `bounded-refactor-characterisation`, created from it. Work on this branch — do not create a separate worktree; the branch is the isolation.

## Files you may touch

Only these. Nothing else.

- New files: `tests/test_refactor_characterisation_*.py`
- This report: `prompts/bounded-refactor-characterisation-report.md`

Do not modify any source file, any existing test, `approved-plan.txt`, or any other file. Stage named files only if you commit; never `git add -A`, never `git commit -a`, never commit `.exe`, `dist/`, `build/`, `*.db`, `.pytest_cache/`, `*.spec`, or secrets. Report the commit hash, the push result, and the test results.

## Report

Write `prompts/bounded-refactor-characterisation-report.md` with: the test files added, the behavior-by-behavior result (pass / fail / still-uncovered), the A11 expected failure, full suite counts, and anything you could not test. Then STOP. Charles reviews the tests before any implementation. Do not start the refactor moves.
