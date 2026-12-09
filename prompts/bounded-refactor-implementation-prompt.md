# Bounded refactor — implementation

Model: Muse Spark 1.3 (Muse Code). Effort: High.

## Approved plan and tests

Charles approved the refactor plan on 2026-12-08, including both open choices — remove the Developer page menu item, and restore `set_watching` and `lift_red_button` — and approved the characterisation tests on 2026-12-08. The plan is at `specs/bounded-refactor/plan.md`. The requirements are at `specs/bounded-refactor/requirements.md`. The behavior list is at `specs/bounded-refactor/characterisation.md`. The test report is at `prompts/bounded-refactor-characterisation-report.md`. Read all four before writing anything. Record the model and effort you actually ran with in your report.

## Your job — implement the plan

Follow `specs/bounded-refactor/plan.md` in order, step by step. Do not reorder the moves. Do not change the plan's scope. The characterisation tests (`tests/test_refactor_characterisation_*.py`) already exist on this branch — do not rewrite them; run them after each move.

Key checks:
- After the split, A11 must PASS: importing `appmode.shell` loads no `devpanel` module.
- After importing `proxy`, neither FastAPI nor PySide6 is loaded.
- The consumer app's route table holds no dev path.
- The fold holds: pause → redirect → Verify → retry keeps REDIRECTED.
- Gate order is red gate first, then allowlist, redirect re-target, cap, rate, pause, override-pause, forward. Host-alias behavior stays exactly as it is — no silent fix.
- The two Verifies stay separate (typed human stamp never yields Correct; read-back is the only path to Correct). Do not merge them.
- Fold reason strings do not change by even one character.
- Do not split `proxy.py`. Do not change proxy forwarding, Steer, Meter, or Verify verdicts. No new gates, outcomes, or verdicts.
- Do not fix the Mars Stage 2 host-alias bug. Do not touch the unmerged `verify-pytest-rerun-restore` branch. No bundler step 8. No LangGraph/Graphify engine work. No experiment runs.
- C4 and part of C5 stay uncovered by design (their coverage lives on the unmerged pytest-rerun branch and arrives when it rebases). Do not invent coverage for them.
- The `iris.spec` packaging change is HELD if it overlaps bundler step 8 — the plan says so; if held, say so in the report and leave that success check open.
- Re-export shims stay at the old import paths (the plan's direction). Do not edit any existing test file.

## Base

Base: branch `bounded-refactor-characterisation` at `edb8d8d` (main `20d068e` + plan/spec/characterisation tests). Work on this branch — do not create a separate worktree; the branch is the isolation.

Note: the groundwork harness scripts (`swe-worktree.py`, `swe-ticket.py`, etc.) live in SAM's workspace, not in this repo. Follow the plan's intent with repo-native equivalents: this branch is the worktree, this prompt is the ticket, the Co-Work safeguards below are the permission boundary. Report any place where the literal harness script would have changed the outcome.

## Files you may touch

Only these. Nothing else.

- New core modules per the plan (proposed names — if a name must change, say so in the report): `run_states.py`, `meter.py`, `human_seams.py`, `appmode/dashboard.py`
- Re-export shims: `devpanel/states.py`, `devpanel/__init__.py`, `api.py`
- One import line: `verify_library.py`
- Split: `devpanel/panel.py`
- Re-point, remove the Developer page menu item, delete the dead `states` import: `appmode/shell.py`
- Restore the two missing methods on the core: `set_watching` (Watching toggle) and `lift_red_button` (wired to `db.clear_red_button`)
- Packaging (held if it overlaps bundler step 8): `iris.spec`
- Docs, updated in the same change per the plan (do not change the acceptance criteria): `docs/architecture.md`, `specs/bounded-refactor/requirements.md`
- This report: `prompts/bounded-refactor-implementation-report.md`

Do not modify any other source file, any existing test, `approved-plan.txt`, or any other file. Stage named files only if you commit; never `git add -A`, never `git commit -a`, never commit `.exe`, `dist/`, `build/`, `*.db`, `.pytest_cache/`, `*.spec`, or secrets.

## Before you finish

- Run `ruff format` on every file you created or changed, then re-stage anything formatting touched, then run `ruff format --check` on the staged content. The commit hook blocks unformatted staged files — do not leave that for the reviewer. Format before staging, or re-add after formatting.
- Run the characterisation tests and the full test suite with pytest on this machine and report the counts. A11 must pass. The full suite must be green apart from the pre-existing environmental failures the characterisation report already documents (sandbox denies `listen()`); if any NEW failure appears, it is yours to fix or to report as a blocker.
- Record the model and effort you actually ran with.

## Report

Write `prompts/bounded-refactor-implementation-report.md` with: the files changed (and any name that differed from the plan), the characterisation + full-suite results, A11 passing, any deviation from the plan with its reason, anything held (`iris.spec` / bundler step 8), anything you could not verify, and the model + effort you ran with. Then STOP. Do not commit. Do not push. Charles reviews the implementation before anything is committed.
