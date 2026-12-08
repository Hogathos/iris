Model: Muse (headless, via the Watcher — no model flag is passed, so this file is the only place the model is stated)
Reasoning effort: high

This is a follow-up to prompts/verify-library-implementation-prompt.md. Read that file first — it carries the full task, the spec criteria, and the decided engine touchpoints. Then read the implementation database first (the source of truth for decisions, checks, and prior work):

- C:\Users\Quant\Documents\obsidian-vault-repo\Iris\iris-implementation-database.md
- C:\Users\Quant\Documents\obsidian-vault-repo\Iris\machine-scroll-core-concepts.md
- specs/verify-check-library/requirements.md

State: the plan gate is approved. approved-plan.txt exists at the repo root listing exactly these files, one per line: verify_library.py, db.py, proxy.py. The previous session got as far as the plan and the baseline check, then stalled waiting at the gate. Implement now — do not re-plan, do not re-present the plan, do not stop at the gate.

Challenge the frame, once, up front: if a simpler or sturdier shape than the approved plan exists, say so in one line, then follow the approved plan unless it is clearly wrong. The plan was already approved by the human; re-planning is out of scope.

Task (same as the original prompt): implement verify_library.py so the 55 approved tests pass (28 tests/test_verify_check_library.py / 19 tests/test_verify_state_machine_properties.py / 8 tests/test_verify_drill_partial_write.py). Do NOT rewrite the tests. Spec criteria 1–7 in specs/verify-check-library/requirements.md. Decided engine touchpoints: decode error → Unverified (catch UnicodeDecodeError alongside OSError); missing file → Incorrect, leave it; empty-vs-empty → Correct vacuous pass, leave it; check_source/check_license columns + migration; call-row stamp before the read; 7 states / 32 transitions; db.fetch_outcome_counts.

Baseline crash, known and pre-existing: the full suite run on untouched code crashes with exit code -1073741819 (access violation) after a long run of passing tests. It happened twice, on code this change does not touch. Do NOT chase that crash as part of this change. Report criterion: the three new test files must pass; run the rest of the suite, and if the access-violation crash recurs, report it separately as pre-existing breakage — it does not block this implementation.

Run the tests with .venv314/Scripts/python.exe -B -m pytest <the three files> -q -p no:cacheprovider. Run ruff format before handing off.

Review pass: falsification — write a test that proves the implementation wrong (boundary, invalid input, partial failure) rather than one that confirms it. Unplanned-files check: the only new file is verify_library.py; flag any other new file.

Co-Work safeguards: stage named files only, never git add -A, never git commit -a, never commit .exe, dist/, build/, attempts.db, *.db, .pytest_cache/, *.spec, secrets.

Report: files changed, commit hash, push result, test results (the three files, plus the rest-of-suite result including the crash if it recurs), session usage.
