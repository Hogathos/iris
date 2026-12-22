# Demo: requirements

## What the demo does

A person who has never seen Iris runs the app, presses **Run the demo**,
and lands on the dashboard watching one real Run: three claims checked
through the same Verify read-back a manual read-back uses, with verdicts
Correct, Unverified, and Incorrect, in that order. The demo writes real
notes to a notebook file on this computer and reads them back. Nothing
is staged: change the notebook and the verdicts change with it. Any
Incorrect claim stops the Run immediately. The demo costs $0.00 and
nothing leaves this computer.

Every **Run the demo** button in the consumer app must work: the
first-run screen button, the Iris menu item, and the web dashboard's
empty-state button. A button that renders must have a live path behind
it.

## Acceptance criteria

1. **Fresh journal and missing parent folder.** On a fresh journal (no
   database file yet, no notebook yet, or a missing parent folder),
   pressing Run the demo creates what it needs, shows the dashboard,
   and within seconds the Run appears with all three verdicts.
2. **Live-display truthfulness.** The live Iris window tracks the Run
   as it happens: each claim appears as it lands, and a stopped,
   finished, or failed Run displays as stopped or finished with its
   verdicts without requiring a reload. Verification of live display
   observes the live window during the run, not only the journal or a
   reloaded page.
3. **Pre-flight refusals and post-preflight failure surfacing.** Bad
   first-run states (read-only notebook, read-only or query-only
   journal, closed database, directory at the notebook path, or a file
   occupying the parent folder path) produce an explicit plain-words
   refusal naming the real cause, with zero claims written and the lock
   released. Any failure after pre-flight transitions the Run to
   Stopped (never left Running), surfaces a visible plain-words failure
   notice on both the detail view and the status bar, and marks partial
   claims explicitly (for example, "Only 2 of 3 claims were checked.").
   Retrying after a crash keeps the crashed Run Stopped and follows the
   new Run live.
4. **Atomic single-flight and cross-process notebook locking.** Pressing
   Run the demo while a demo is already running — within one process
   (including synchronized pre-flight crossings) or across separate
   Iris processes sharing a notebook folder — admits at most one Run
   and refuses others in plain words without overwriting the notebook.
5. **Truthful verdict-matched explanations and immediate stop.** Every
   displayed explanation agrees with the actual read-back verdict and
   evidence: it never claims a note is there on Unverified, never says
   "Iris could not tell" on Correct or Incorrect, and never contradicts
   the actual count (for example, "It holds 3 notes, not 3."). Any
   Incorrect claim stops the Run immediately.
6. **Engine read-back parity and manual Verify separation.** Demo
   verdicts go through the same deterministic Verify read-back as
   manual read-back, with no demo-only verdict shortcut and no
   hard-coded verdicts. The native Verify button stamps human approval
   through a separate gate; it is disabled and refused on a Stopped
   Run, and when it stamps a paused or redirected Run its display
   clearly denotes human approval and never presents as the engine's
   Correct verdict.
7. **README Try-it path reaches the button.** Clone, install,
   `python -m appmode`, press Run the demo.

## Non-goals

No new Verify capability. No change to verdict semantics. No website
changes. No changes to the dev panel. No packaging or distribution
changes.

## Decisions

- 2026-12-16: The consumer dashboard gets the demo route itself
  (token and Host checks kept), rather than removing its empty-state
  button. The prescriptive spec already allows Run the demo in the
  web view ("not a safety control"); the rendered button was dead
  because the route lived only in the dev panel. Rejected: pointing
  the empty state at the native menu — a dead-looking button replaced
  by instructions is worse than a working button.
- 2026-12-16: One demo at a time, enforced in the demo module itself,
  so callers inherit the refusal instead of each inventing its own.
  (Note 2026-12-21: the 2026-12-16 commit also edited the dev panel;
  that edit was reverted under Conflict A below.)
- 2026-12-21 (Conflict A): Reverted `devpanel/panel.py` to `fd8dc3e`
  and removed the dev-panel carve-out from this spec. The original
  scope bound excludes dev panel changes; no dev panel change is made
  in this revision.
- 2026-12-21 (Conflict B): Any Incorrect claim stops the Run
  immediately, matching the Verify rules, rather than continuing
  through remaining demo claims after a pause.
- 2026-12-21 (Conflict C): Missing parent-folder startup is fixed in
  `appmode/shell.py` only. The duplicate `"Iris could not start:"`
  prefix in `appmode/__main__.py` is deferred outside this revision
  because `appmode/__main__.py` is not in `approved-plan.txt`.
- 2026-12-21 (Live display updates): The consumer window follows the
  active Run and updates its displayed claims, summaries, and terminal
  state live without requiring a manual reload, while preserving the
  existing consumer surface without adding a new route. Rejected:
  requiring a manual reload or adding a new consumer endpoint.
