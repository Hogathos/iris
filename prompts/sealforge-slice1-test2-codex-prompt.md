# Sealforge Slice 1 — continuation: baseline check + failing test

Continuation of `sealforge-slice1-setup-test-codex-prompt.md`. Setup is done:
prototype copied to `C:\Users\Quant\Documents\Sealforge`, spec and plan saved
under `specs\bridge-send-approve-canary\`, Git initialized, `approved-plan.txt`
written. The previous run stopped at the baseline check because bare `python`
resolved to the system Python 3.13, which has no pytest.

Work in `C:\Users\Quant\Documents\Sealforge`. Do not modify or delete anything
in the Iris repo.

## Interpreter — read this first

Use this exact interpreter for every Python command in this run:

    C:\Users\Quant\Documents\iris\.venv314\Scripts\python.exe

Never bare `python`. This run is unattended; there is no terminal to adjust.

## Step 0 — probe (stop if this fails)

    C:\Users\Quant\Documents\iris\.venv314\Scripts\python.exe -m pytest --version

If pytest is missing or the interpreter does not exist, stop and report the
exact error. Do not install anything. Do not fall back to another interpreter.

## Step 1 — baseline

    C:\Users\Quant\Documents\iris\.venv314\Scripts\python.exe -m pytest tests/test_bridge_app_slice1.py

The copied prototype test must pass. If it fails, stop and report the exact
failure. Do not fix prototype code in this run.

## Step 2 — design the send.py boundary

Read `specs/bridge-send-approve-canary/requirements.md` and `plan.md` in the
Sealforge folder. Design the `bridge_app/send.py` boundary: what a caller must
learn, what complexity it hides. Write the interface comment at the top of
`bridge_app/send.py`. Interface comment only — no implementation. A stub that
raises NotImplementedError is acceptable if the test needs an import target.

## Step 3 — failing test

Write `tests/test_bridge_send.py` covering exactly these behaviors:

1. No approval: no prompt file is written, no journal entry is appended.
2. With approval: exactly one prompt file is written with the exact approved
   text, into an injected temporary directory (never a real watcher path in
   tests), and exactly one journal entry is appended recording the prompt,
   the approval time, and the command.
3. A second approved send appends a second journal entry with a unique prompt
   id and does not overwrite the first prompt file.

Run the new test with the venv interpreter. It must fail because send.py is not
implemented — not because of import errors, missing fixtures, or syntax
errors. Show the failure output in your report.

## Stop

Stop after Step 3. No send.py implementation. No main.py changes. Charles
reviews the test before implementation is authorized.

Stage named files only if you commit. Never commit .exe, dist/, build/,
*.db, .pytest_cache/, PyInstaller .spec files, or secrets. The finished
Sealforge app must open windowed with no console pop-ups; packaging is
outside Slice 1.

Report: probe result, baseline result, the interface comment, the test file,
and the exact failing output.
