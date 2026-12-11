# Sealforge Slice 1 — setup + failing test first

Implementer: Codex. This prompt covers setup and the failing test ONLY.
Stop after the test is written and shown failing. Charles reviews the
test before any implementation. Do not implement send.py in this run.

## Context

Sealforge is Charles's IDE. Slice 1 is the Bridge Send + Approve canary:
prove the Bridge panel can drive one real Muse Code run through the
watcher seam, with a human Approve gate, before any shell is built.

Spec (approved by Charles, Dec 10, 2026): bridge-send-approve-canary
requirements. Success criteria, in short:

- One Approve button; nothing sends without a human click (the L5 action).
- One Send path: panel writes the approved prompt to the handoff location
  the watcher already polls; watcher launches Muse Code headless.
- Approve gate shows exactly what will be sent; L1-L5 level visible.
- One run-table row and one append-only journal entry per Send.
- No Approve click: no prompt file, no agent launched.
- One Approve click: exactly one prompt file, one journal entry.
- Diff cap ~300 lines for the whole slice. No auto-retry. No ACP spike.
- If the watcher cannot launch Muse Code, the slice fails as a canary:
  file the exact error, do not build a bigger launcher.

## Setup (do this first)

1. Target folder already exists: C:\Users\Quant\Documents\Sealforge\
   (Charles created it Dec 11, 2026; it is empty).
2. COPY (do not move, do not delete anything from the Iris repo) these
   from C:\Users\Quant\Documents\iris into the Sealforge folder,
   preserving relative paths:
   - bridge_app\ (whole folder)
   - tools\one-click-start.ps1
   - tests\test_bridge_app_slice1.py
   - specs\bridge-app-slice1\ (whole folder)
3. Create specs\bridge-send-approve-canary\requirements.md and plan.md
   in Sealforge with the spec and plan text Charles pastes alongside
   this prompt, if provided; otherwise leave a placeholder note and
   report that they are missing. Do not invent spec text.
4. git init in the Sealforge folder.
5. Create approved-plan.txt in the Sealforge root listing exactly:
   - bridge_app/main.py
   - bridge_app/send.py
   - tests/test_bridge_send.py
   plus every file copied in step 2, one path per line, forward slashes.
6. Verify the copied prototype still runs its existing test:
   python -m pytest tests/test_bridge_app_slice1.py
   Report the result. If it fails, stop and report the exact error;
   do not fix unrelated failures in this run.

## Then: design boundary, then failing test

7. Design the send.py boundary first. Write a short interface comment
   at the top of the test file or a design note: what send.py provides,
   what a caller must learn, what complexity it hides. The interface
   must be describable without implementation details.
8. Write tests/test_bridge_send.py. It must test behavior, not
   implementation, and must not need a GUI. Cover at minimum:
   - Send without approval writes no prompt file and appends no
     journal entry.
   - Send with approval writes exactly one prompt file containing
     exactly the approved prompt text, at the watcher-polled location
     (use a temp directory in the test, injected as a parameter).
   - Send with approval appends exactly one journal entry containing
     the prompt text, approval time, and command launched.
   - A second approved Send appends a second journal entry and does
     not overwrite the first prompt file silently (unique prompt id).
9. Run the new test. It must FAIL because send.py does not exist yet
   or does not implement the behavior. Show the failure output.
10. STOP. Report: setup verification result, the interface comment,
    the test file, and the failure output. Charles reviews the test
    before implementation is authorized.

## Rules

- Stage named files only. Never git add -A, never git commit -a.
- Never commit .exe, dist/, build/, *.db, .pytest_cache/, PyInstaller
  .spec files, or secrets. (specs/ markdown folders are fine.)
- Do not modify or delete anything in the Iris repo in this run.
- Do not implement bridge_app/send.py or change bridge_app/main.py
  in this run.
- Finished Sealforge must run windowed with no terminal/console
  pop-ups. Note it; Slice 1 does not package anything yet.
- Report commit hash (if you commit the setup), push result (no remote
  exists yet; say so), and test results.


---

## Appendix A: spec text for specs/bridge-send-approve-canary/requirements.md

# Bridge Send + Approve canary (Slice 1)

## Purpose

Prove the Bridge panel can drive one real Muse Code run through the intended
seam, with a human Approve gate, before any shell is built. This is the
canary the whole shell depends on. If the seam fails, the shell decision is
revisited before anything is built around it.

## Success criteria

- One Approve button in the existing Bridge panel. Nothing sends without a
  human click on it; the click is the L5 action.
- One Send path: the panel writes the approved prompt to the handoff
  location the watcher already polls, and the watcher launches Muse Code
  headless. The seam is the watcher path, unless an ACP spike already
  exists at plan-gate time.
- The Approve gate shows exactly what will be sent before the click. The
  prompt text is visible in the panel.
- The current L1–L5 level is visible in the panel.
- One run-table row per Send: prompt id, time sent, approver (Charles),
  status (sent / running / report pulled / failed), and the report path
  when it arrives.
- One journal entry per Send (append-only): prompt text, approval time,
  command launched.
- With no Approve click, no prompt file is written and no agent is
  launched.
- With one Approve click, exactly one prompt file appears at the
  watcher-polled location and one journal entry is appended.
- One real Muse Code run completes headless from that file and its report
  file appears.
- The run table shows the row with sent time and status; Refresh updates it.
- Diff ≤~300 lines; estimated human time ≤90 min. Charles can explain the
  Send path back (teach-back), including what happens if the watcher is
  down: the row stays "sent, no report", nothing auto-retries.

## Non-goals

Pull (Slice 2), chat panel (Slice 3), editor (Slice 4), gates UI beyond the
Approve button (Slice 5), test running (Slice 6), Verify surface (Slice 7),
shell assembly (Slice 8), model picker, agent switch, Co-Work, worktables,
Monitoring Station, Iris hosting, debugger, indexing, inline completion,
installer. No auto-retry. No ACP spike inside this slice.

## Failure handling

If the watcher path cannot launch Muse Code, the slice fails as a canary.
File the failure with the exact error; do not work around it by building a
bigger launcher inside the slice. The decision goes back to Charles.

## Independent check

With the bridge running: attempt Send without Approve and confirm nothing
happens. Then approve one test prompt and confirm one prompt file appears
at the polled location, one journal entry is appended, the run completes,
the report file appears, and the run table row shows sent time and status.
Refresh and repeat the comparison if the underlying data changes.


---

## Appendix B: plan text for specs/bridge-send-approve-canary/plan.md

# Slice 1 implementation plan (Bridge Send + Approve canary)

Name: Sealforge (approved by Charles, Dec 10, 2026). Folder:
`C:\Users\Quant\Documents\sealforge\`.

Spec: `bridge-send-approve-canary/requirements.md` (approved by Charles,
Dec 10, 2026). Implementer: Codex (Charles, Dec 10 — Muse usage is out).

Status: ON HOLD Dec 10, 2026 — Side Quests is fixing the ML archive app.
Resume after that lands. Plan approval: pending explicit confirmation at
resume.

## Files

- `bridge_app/main.py` (modify): Approve button, Send, run-table row.
- `bridge_app/send.py` (new): write the prompt file, append the journal entry.
- `tests/test_bridge_send.py` (new): failing test first.

No other files. The approved plan names the final list.

## Order

1. Write the failing test first. Charles reviews the test.
2. Implement.
3. Review pass: named risks, falsification, unplanned-files check.
4. Teach-back: Charles explains the Send path back.

## Risks

1. The canary run needs one real Muse Code run (spec acceptance 3). Muse
   usage is out until the free limit resets Dec 16, 2026. The code and the
   tests can be written now. The live proof waits until Dec 16. The slice
   stays open until the canary passes.
2. The watcher path on Windows is unproven. If the watcher cannot launch
   the agent, the slice fails as a canary. File the exact error. Do not
   build a bigger launcher inside the slice.
3. Slice cap: diff ≤~300 lines, ≤90 min. Split the run table into 1b if
   the slice grows.

## Out of scope

The spec non-goals: Pull, chat panel, editor, gates UI beyond Approve,
test running, Verify surface, shell assembly, model picker, agent switch,
Co-Work, worktables, Monitoring Station, Iris hosting, debugger,
indexing, inline completion, installer. No auto-retry. No ACP spike.

## Open item

Create the Sealforge folder on the Dell and move `bridge_app`,
`tools/one-click-start.ps1`, `tests/test_bridge_app_slice1.py`, and
`specs/bridge-app-slice1` there from the Iris repo. The spec and this plan
travel with them.
