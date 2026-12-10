# Iris README — status and App Mode fix (Codex, standard effort)

You are Codex (GPT-6.2-Sol), working on Charles's Iris repo on his Dell. One shot, standard effort. Report to stdout; the watcher commits only the status file.

## Frame check (once, before you change anything)

Are you sure the README needs more than a status update? The simpler alternative is that only the status line is stale and App Mode needs one short paragraph. Check that first. If a status-line fix plus an App Mode section covers it, do that — do not restructure the README.

## Where things are

- Repo: `Hogathos/iris`. The README is `README.md` on main. Find it first.
- Watcher sandbox is widened and live (merged to main): your command runs `--sandbox workspace-write --add-dir '<home>'`. If a write is still blocked, report the exact block instead of working around it.

## The problem (verified Dec 10)

- `README.md` on main says: "Status: main 62edc7a, CI run 60 green, 182 tests." That is stale. Main has moved on (head f3bb9a4, "Watcher: add sandbox verification test and report"). The README never mentions App Mode.
- A Mozilla Fellowship reviewer opening the repo would see a README that contradicts the application, which says App Mode is on main with all tests passing.
- Do NOT use the number 244 anywhere in this fix. The 244-test cultivation harness is a different suite in a different directory and has nothing to do with this README. The README's 182 is this repo's own test count.
- FEATURES.md says the cage is planned, not built — that part is accurate; do not present the cage as built anywhere.

## Task

1. Read `README.md`, `FEATURES.md`, and the app-mode run/build docs in the repo. Determine this repo's current test count by collecting or running the repo's own test suite (or reading the latest CI run) — do not guess, and do not import a number from any other project.
2. Update the README status line to the true current state: current main commit, current test count, CI state as the repo shows it. If you cannot verify the latest CI run, drop the CI reference rather than stating a stale one.
3. Add a short App Mode section: App Mode is built and on main; how to run it (read the actual run instructions / build docs in the repo — verify against the repo, do not invent a command). If the repo has no run instructions, say so in the status file instead of inventing them.
4. Check FEATURES.md's App Mode statement. A reviewer claimed it says App Mode is "planned, not built." Verify against the file. If that statement is wrong, correct it; if it is accurate or absent, leave FEATURES.md alone.
5. Report what was wrong, what changed (files + lines), and the verification result to stdout and to `prompts/ml-readme-app-mode-fix-status.md` in this branch.

## Do not

- Change any code, tests, or harness files. Docs only.
- Present the cage as built. It is planned only.
- Commit or push anything. Do not restart the watcher.
- Restructure the README or rewrite its voice. Status line + App Mode section only.
