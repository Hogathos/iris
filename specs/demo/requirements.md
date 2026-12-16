# Demo: requirements

## What the demo does

A person who has never seen Iris runs the app, presses **Run the demo**,
and lands on the dashboard watching one real Run: three claims checked
through the same Verify read-back a manual Verify uses, with verdicts
Correct, Unverified, and Incorrect, in that order. The demo writes real
notes to a notebook file on this computer and reads them back. Nothing
is staged: change the notebook and the verdicts change with it. The
third claim is Incorrect, so Iris stops the Run. The demo costs
$0.00 and nothing leaves this computer.

Every **Run the demo** button Iris shows must work: the first-run
screen button, the Iris menu item, the web dashboard's empty-state
button, and the dev panel's button. A button that renders must have a
live path behind it.

## Acceptance criteria

1. On a fresh journal (no database file yet, no notebook yet), pressing
   Run the demo creates what it needs, shows the dashboard, and within
   seconds the Run appears with all three verdicts.
2. If any step cannot run, the demo says so in plain words where the
   person is looking (the app's status bar, or the panel page) and
   logs why. No silent failure: a press that does nothing is a bug.
3. Pressing Run the demo while a demo is already running starts no
   second demo on the same notebook, and says why.
4. What the panel says Iris found matches what Iris actually read.
   When a read cannot be done, the found text says so; it never claims
   a note is there on an Unverified verdict.
5. Demo verdicts and manual Verify verdicts agree on identical inputs:
   both go through the one Verify read-back, with no demo-only verdict
   shortcut and no hard-coded verdicts.
6. The README's Try-it path reaches the button: clone, install,
   `python -m appmode`, press Run the demo.

## Non-goals

No new Verify capability. No change to verdict semantics. No website
changes. No changes to the dev panel beyond its demo button telling
the truth. No packaging or distribution changes.

## Decisions

- 2026-12-16: The consumer dashboard gets the demo route itself
  (token and Host checks kept), rather than removing its empty-state
  button. The prescriptive spec already allows Run the demo in the
  web view ("not a safety control"); the rendered button was dead
  because the route lived only in the dev panel. Rejected: pointing
  the empty state at the native menu — a dead-looking button replaced
  by instructions is worse than a working button.
- 2026-12-16: One demo at a time, enforced in the demo module itself,
  so every caller (native worker, consumer panel, dev panel) inherits
  the refusal instead of each inventing its own.
