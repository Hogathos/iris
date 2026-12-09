# Bounded refactor — requirements (FINAL DRAFT, pending Charles's approval)

## What it does

Extract the UI-independent core of Iris behind a real seam, and split the dev panel out of the consumer path. After the refactor, the consumer app runs with no dev panel code loaded, and the dev panel changes without touching the consumer path. This is preparatory work for the IDE: the core must be usable by the IDE without dragging the dev panel along.

## Acceptance criteria

1. The consumer app starts and runs with the dev panel module absent. The proxy forwards. Pause and Verify work from the native window.
2. No `appmode` module imports `devpanel`. Proven by an import audit, not by inspection alone. After `import appmode.shell`, no module named `devpanel` or `devpanel.*` is in `sys.modules`.
3. After `import proxy`, neither FastAPI nor PySide6 is loaded.
4. The run state machine, the human Pause/Verify seams, and the pricing live in the core, not in the dev panel package. Old import paths stay working as re-export shims.
5. The consumer routes live in `appmode/dashboard.py`. The dev routes stay in `devpanel/panel.py`, added on top via APIRouter in dev mode only. Developer routes are absent from the consumer build — never registered, not merely hidden behind a flag.
6. The fold holds: pause → redirect → Verify → retry keeps the Run REDIRECTED, not FLOWING.
7. Verify read-back behaves exactly as before: the call row is journaled before the verdict row; the No-trace check runs before the call row; an Incorrect verdict pauses the run; a typed Verify alone never yields Correct; Verify never stamps a retry by itself.
8. Gate order is red gate first, then allowlist, redirect re-target, cap, rate, pause, override-pause, forward. Host-alias behavior is pinned exactly as it is today — no silent fix.
9. The consumer app's route table holds no dev path. The built bundle's archive holds no `devpanel` entries — verification of the bundle is held until the bundler gate allows it, and this criterion stays open until then.
10. The full test suite is green, same test count or more. `git diff --stat tests/` shows added files only — no existing test edited.
11. Characterisation tests for the behaviors above pass on the old code before the change, and after it. The one exception is the shell-starts-without-devpanel test, which fails on the old code by design and passes once the split lands.

## Non-goals

- No behavior change to proxy forwarding, Steer, Meter, or Verify verdicts. No new gates, outcomes, or verdicts.
- No fix to the Mars Stage 2 host-alias bug. It stays verified and unfixed, and stays out of the changelog.
- No change to the unmerged `verify-pytest-rerun-restore` branch. It rebases after.
- No LangGraph/Graphify engine work. No bundler step 8. No experiment runs.
- No merging the two Verifies (typed human stamp vs read-back). No harmonizing the CONNECT/HTTP redirect re-check asymmetry. No changing fold reason strings. No pinning the pytest re-run root.
- No panel rewrite. No new UI. No change to what the consumer window shows, except the Developer page menu item, which is Charles's decision in the plan.

## Implementation note

Implemented 2026-12-09 on branch `bounded-refactor-characterisation`
per `specs/bounded-refactor/plan.md`, with both approved decisions:
the Developer page menu item is removed, and `set_watching` plus
`lift_red_button` are restored on the core. The acceptance criteria
above are unchanged. Success check 7 (no `devpanel` entries in the
built bundle) stays open: the bundle build waits on the bundler
gate, so it could not be verified on this machine.

