# Bounded refactor plan — Iris (FINAL DRAFT, pending Charles's approval)

Status: FINAL DRAFT for Charles's approval. Plan only. No code has changed. Nothing here is approved until Charles says so.
Date: 2026-12-08. Base: origin/main commit `20d068e`.
Inputs reconciled: draft plan, spec draft, seam map, characterisation list (63 behaviors, 7 uncovered), risks (20 named, each with a falsifying test), Claude's independent assessment (claude.ai, completed 2026-12-08 19:22 EST, full response, nothing changed).

## 1. Goal

One bounded preparatory refactor: pull the UI-independent core out from behind a real seam, and split the dev panel out of the consumer path.

Today the split is a boolean flag inside one file. The consumer app serves the dev panel's own web app, imports its internals, and the Verify library reads the state machine out of the dev panel package. After this refactor, the consumer app runs with no dev panel code loaded at all, and the dev panel changes without touching the consumer path. This prepares the IDE.

## 2. Measure of success (stated before starting)

All must hold, or the refactor failed:

1. The consumer app starts and runs with the dev panel module renamed away. The proxy forwards. Pause and Verify work from the native window.
2. An import audit proves no `appmode` module imports `devpanel`. After `import appmode.shell`, no module named `devpanel` or `devpanel.*` is in `sys.modules`.
3. After `import proxy`, neither FastAPI nor PySide6 is loaded.
4. The consumer app's route table holds no dev path.
5. The full test suite is green, same test count or more. `git diff --stat tests/` shows added files only — no existing test edited — except the one edit decision #1 forces: the menu-test flip in `tests/test_appmode_prescriptive.py` (the Developer page menu item was removed, so its assertion flips to `assertNotIn`). That single edit is expected, not a failure of this check.
6. The fold holds: pause → redirect → Verify → retry keeps the Run REDIRECTED, not FLOWING.
7. The built bundle's archive holds no `devpanel` entries. HELD until the bundler gate allows it (see section 5, step 7). This check stays open.

## 3. What the code looks like today (verified by reading)

The core is already mostly free of UI:

- `proxy.py` (2,551 lines): `ProxyState`, forwarding, allowlist, rate, caps, Steer, Verify, read-back. Imports stdlib plus `api` and `db` only. Nothing in it imports the dev panel or app mode. It is not split open in this job.
- `db.py`: the SQLite journal. Stdlib only.
- `api.py` (623 lines): read-only dashboard API, GET only. Imports `db` only — plus FastAPI at module level. It also carries the pricing logic (`PRICE_PER_REQUEST`, `attempt_cost`, `summarize_costs`, `run_cost_line`) and the `DB_PATH` global.
- `devpanel/states.py` (210 lines): the run state machine. Pure — no imports beyond `__future__`. 7 states, 32 transitions, plus the fold rule. It lives in the dev panel package, but it is core. `verify_library.py` already says so: it calls states "the real machine, referenced, not copied".
- `devpanel/__init__.py` (40 lines): `pause_run` and `verify_run`. Thin wrappers that call `ProxyState` methods. Its docstring says "dev only, never shipped in the consumer app" — but the consumer app imports both functions.
- `verify_library.py` (275 lines): the Verify check catalog. Imports `devpanel.states` only for the `STATES` and `TRANSITIONS` constants, held as live references, not copies.

The entanglement is in two places:

- `devpanel/panel.py` (2,366 lines): one FastAPI server with two faces. Consumer dashboard at `?tier=simple` / `?tier=advanced`, plus the standalone Developer panel. 25 routes. The split is the `CONSUMER_BUILD` flag: when true, Developer routes answer 404 (about 20 gating sites). The consumer shell serves this same app object.
- `appmode/shell.py` (2,038 lines): the consumer window. Imports the dev panel (lines 34–37) and uses it about 60 times: string constants, private helpers (`_short`, `_collect_runs`, `_top_cost`, `_is_sample`, `_version`), the FastAPI `app` object itself, the identity/token setup, and `devpanel_verify`. It also imports `states` and never uses it — a dead import. It imports `seam_verify_run` and never calls it.

Three more facts the plan rests on:

- The consumer window serves the dev panel's web app: `shell.py:404` runs uvicorn on `panel_module.app`, and `:632–633` loads it in the QWebView. The consumer dashboard is panel HTML.
- `iris.spec` lists `devpanel`, `devpanel.panel`, `devpanel.map`, and `devpanel.states` as hidden imports. The consumer `.exe` ships the whole dev panel today.
- The UI calls two `ProxyState` methods that do not exist: `set_watching` and `lift_red_button` (see section 8). This is Charles's decision #2 — it is named here, not buried.

## 4. Disagreements resolved

Each disagreement below names the winner and why. Everything else in this plan follows from these calls.

1. **Split direction — Claude wins.** The draft moved dev routes out to a new dev module and left the consumer face in `panel.py`. Claude moves the consumer routes to `appmode/dashboard.py` and leaves dev routes in `devpanel/panel.py`, added on top via APIRouter in dev mode only. Claude wins for two reasons. First, the consumer surface is the smaller move (9 routes) against the dev surface (about 15 routes plus tools). Second, the draft's direction cannot satisfy its own acceptance criterion: the consumer face would still live in `devpanel/panel.py`, so the consumer app would still import a `devpanel` module. Claude's direction makes "consumer never imports dev" structurally true, and it kills the `CONSUMER_BUILD` flag entirely — which closes the shutdown-window hole (section 7), because the consumer app never registers dev routes at all.
2. **Re-export shims vs re-pointing imports — Claude wins.** The draft re-pointed imports. Claude keeps re-export shims at the old paths (`devpanel/states.py` re-exports from the core, `devpanel/__init__.py` re-exports the seams, `api.py` re-exports the pricing names). Shims win because AGENTS forbids editing tests during implementation, and tests reach through modules (`panel_module.api_module.DB_PATH`, the panel's private helpers). Re-pointing would break about 20 test files. Shims keep the suite green with test files byte-identical. Removing the shims is a separate test-only follow-up after this lands, with tests re-pointed in their own commit.
3. **Pricing/meter move — included (Claude's addition).** Move the pricing half of `api.py` (`PRICE_PER_REQUEST`, `attempt_cost`, `summarize_costs`, `run_cost_line`) into a core meter module (proposed `meter.py`, stdlib only). `api.py` re-exports the names. `proxy.py` imports the meter module, not `api`. This is included because the risks review found the same thing independently: `proxy.py` imports `api`, and `api.py` imports FastAPI at module level, so the core already depends on a web framework. The move is small (four names), bounded, and it enables success check 3. Must not change: the price table, None meaning Unverified, or rounding to cents.
4. **Gate order — corrected to red gate first.** True order on both paths: red gate (emergency stop), allowlist, redirect re-target, cap, rate, pause, override-pause, forward. The draft omitted the red gate. Both Claude and the characterisation list agree on this order. Plain HTTP re-checks the allowlist after a redirect; CONNECT does not, and trusts the check at redirect time. Pin that asymmetry. Do not harmonize it — changing it is its own decision.
5. **Missing methods — named, left to Charles (section 8, decision 2).** The seam map found the UI calls `set_watching` and `lift_red_button`, which do not exist on `ProxyState`. Both existed at `e55cd4a` and vanished in `061358c`, the commit that rewrote `proxy.py`, while the call sites survived. The suite stays green only because test doubles define these methods. The red-button lift has no working path at all: `db.clear_red_button` has no product-code caller. This plan names it and does not silently fix it. The recommendation is to restore both methods (see section 8). Restoring is a small, named addition to the core, not hidden scope.
6. **`iris.spec` packaging change — included, verification held.** Swap the `devpanel*` hidden imports for the new modules, and add `devpanel` to excludes. The spec edit is part of this refactor. The verification — building the `.exe` and asserting no `devpanel` entries in the bundle — is HELD if it overlaps bundler step 8, which is gated on Experiment 3 count plus Experiment 5 spike runtime. Success check 7 stays open until the bundler gate allows it. Say so in the implementation report; do not call the check done early.

Settled in this plan (not open choices): the consumer dashboard HTML lives in `appmode/dashboard.py` after the move; `api.app` is kept as the read surface, unchanged; `demo.py` does not move (it is db-only already) — the shell's native button keeps calling it directly and the panel's run-demo route stays dev-only with its lazy import as-is; the two Verify entry points stay separate (see section 7); the two startup sequences stay duplicated, one per mode, with the flag step deleted along with the flag — unifying them is out of scope; the panel's own DB connections (`panel.py:346,356`) stay as-is (why they exist is not established from the code).

## 5. Files, in order

Do them in this order. Each step keeps the suite green before the next starts.

1. **Characterisation tests first.** New files only, no edits to existing tests. Write the 7 uncovered behaviors from section 6 first, plus the gate-order pin (red gate first) and the shutdown-window test. All pass on the old code except A11, which fails by design until the split lands. Show the tests to Charles for review before any move.
2. **Run states into core.** `devpanel/states.py` moves to the repo root as a core module (proposed name `run_states.py`, matching the flat layout of `proxy.py`, `db.py`, `api.py`). Move it verbatim — no behavior change. `devpanel/states.py` becomes a re-export shim. Must not change: any transition, the redirect rule in `run_state`, or any reason string the fold matches on.
3. **Pricing into a core meter module.** Proposed `meter.py`. Move `PRICE_PER_REQUEST`, `attempt_cost`, `summarize_costs`, `run_cost_line` out of `api.py`. `api.py` re-exports the names. `proxy.py` imports the meter module, not `api`. Must not change: the price table, None meaning Unverified, or rounding to cents.
4. **Human seams into core.** `pause_run` and `verify_run` (from `devpanel/__init__.py`) and `devpanel_verify` (from `panel.py:394`) move to a small core seam module (proposed `human_seams.py`). Thin wrappers only — they call `ProxyState` methods and add nothing. `devpanel/__init__.py` becomes a re-export shim. The shell's Verify leg calls the core seam (`seam_verify_run`), not `panel_module.devpanel_verify`. Must not change: refusal on empty words, and the "human pause" reason.
5. **Split the panel (Claude's direction).** Consumer routes, helpers, strings, and identity checks move to `appmode/dashboard.py`. Dev routes stay in `devpanel/panel.py` and get added on top of the consumer routes via APIRouter, in dev mode only. The consumer app stays a module-level app object, not a factory — the shell and 28 test sites set `app.state.proxy_state` on the same object. Must not change: route paths, HTML text, the Host and token checks, or `_tier_gone` on consumer routes while the move happens.
6. **Re-point the shell.** `appmode/shell.py` takes its strings, helpers, and app object from the consumer module and the core seam instead of the dev panel. Delete the dead `states` import. The Developer page menu item is Charles's decision #1 (section 8).
7. **`iris.spec`.** Swap the `devpanel*` hidden imports for the new modules, and add `devpanel` to excludes. Verification held per section 4, point 6.
8. **Delete the flag machinery, except where a test pins it.** Once the module boundary exists, remove `CONSUMER_BUILD`, `set_consumer_build`, `_dev_only`, and `_tier_gone` from the consumer path. The boundary replaces the boolean. Two mechanisms for one split is what is being removed. NOTE (review fix, Dec 9): the flag machinery is intentionally RETAINED in dev-only `devpanel/panel.py` — the pinning test at `tests/test_appmode_prescriptive.py:572-591` pins the old consumer-build rendering there, and deleting the flag would break that test. The consumer path (`appmode/`) is flag-free, which is the plan's intent; the dev panel keeps the flag as a dev-only remnant, to be removed with that test in a follow-up.
9. **Check the stragglers.** `devpanel/map.py`: no change expected (stdlib only, pure journal read). `db.py`: no changes expected — say so in the implementation report if that holds. `proxy.py`: changes ARE expected, per step 3 (the meter import) and decision 2 (restoring `set_watching` and `lift_red_button`); the earlier "no changes expected" for `proxy.py` was wrong and is corrected here. `verify_library.py`: the one import re-point from step 2, nothing else. `api.py`: the pricing move from step 3, nothing else.
10. **Run the suite, then the audits.** Full suite green, then the import audit (no `appmode` module imports `devpanel`; no `devpanel` in `sys.modules` after importing the shell), then the route-table audit (no dev path in the consumer app), then the consumer app starts with the dev panel module renamed away.

Base the work on `origin/main` (`20d068e`), in a per-run worktree through the groundwork harness (see section 10). The unmerged `verify-pytest-rerun-restore` branch is left alone and rebases after this lands — it touches none of these files except `proxy.py`, which this refactor does not touch.

## 6. Characterisation tests (write first, pass on old code)

63 behaviors are listed in `refactor-characterisation-20261208.md`, across six groups: A (consumer path, no dev panel), B (dev panel only), C (Verify read-back), D (fold states), E (gates, cap, rate, pause, override), F (journal, trace, relay). Every behavior maps to named existing tests, except these 7, which need new tests written first:

- **A1, A2 — absence proofs.** The proxy, `api`, and `db` work with `devpanel` blocked from import. They import nothing from it today, but no test proves it.
- **A11 — the shell starts with `devpanel` absent.** This is the only new test that fails on the old code, by design: the shell cannot start without the dev panel today (module-top import plus tooltip constants read at import time). The split is what fixes it. That failure is expected.
- **A12 — the Verify check library works with `devpanel.states` absent.** Today the library imports `devpanel.states` at top. The state-machine move fixes it.
- **D4 (part) — a redirect with a reason outside "human redirect" and "Steer redirect" is refused.** The non-allowlisted refusal is covered; the bad-reason refusal is not.
- **D8 (part) — `status_word` and `claims_rollup` appear in no test file.** The Status cell words and the claims rollup need new tests.
- **E4 — the HTTP post-redirect allowlist re-check, and the CONNECT asymmetry.** No test covers the HTTP re-check, and no test covers the fact that CONNECT does not re-check and trusts the check at redirect time. Both need new tests. The Mars Stage 2 host-alias bug lives next to this behavior and stays out of scope.

Also new: the gate-order pin (one request per gate, red gate first, each with its exact outcome, reason, and HTTP code; a request that trips two gates logs the earlier one), and the shutdown-window test (dev routes absent from the consumer route table, including during shutdown).

## 7. Risks (named, each with a falsifying test)

Full detail with falsifying tests is in `refactor-risks-20261208.md`. Each risk below states its falsifying test in one line. Watch S1 first.

- **S1 — the gate order changes when the handler moves.** Falsifying test: CONNECT to a non-allowlisted host that is also over rate and paused must answer 403 with exactly one blocked row and no rate_limited row; a CONNECT paused after the tunnel registers must close and journal paused, never allowed.
- **S2 — the host-alias asymmetry changes shape.** Falsifying test: a cap on `127.0.0.1:9001` must still not fire for `0x7f.0.0.1:9001`, and `is_allowed` must still accept `0x7f.0.0.1`. Pin the behavior. Do not fix the bug here.
- **S3 — the panel identity check weakens.** Falsifying test: a POST with no token is refused; a POST with a foreign Host is refused; a POST with the old launch token after restart is refused.
- **S4 — dev routes leak into the consumer build.** Falsifying test: in the consumer build, every dev route answers 404 with "Not found in this build", and the run list shows no tools link and no save-journal link.
- **Shutdown-window hole — closed by the split direction, not by the flag.** Today `CONSUMER_BUILD` defaults to False, which means dev on, and `stop()` clears the identity and turns the flag off before uvicorn exits — with no identity installed, the Host and token checks both return True, so dev routes answer with no token check during shutdown. It is local only and pre-existing. A split that keeps the flag keeps the hole. This plan's split direction closes it: the consumer app never registers dev routes, so there is no window at all. Falsifying test: the consumer route table holds no dev path, including during shutdown.
- **S5 — the pytest re-run root widens.** Falsifying test: a claim naming a root outside the workdir still executes there exactly as before; a claim carrying `command`, `argv`, or `env` is Unverified and pytest never runs. Charles said to leave the root unpinned.
- **S6 — the bundle still ships the panel, or the app fails to start.** Falsifying test: build the `.exe` from the refactored tree, assert no `devpanel` module is importable in the consumer process, and assert the app starts and shows the run table. Held until the bundler gate allows it.
- **B1 — the fold loses REDIRECTED on resume.** Falsifying test: fold redirected (human reason), paused, verified clean, retry allowed — the state is REDIRECTED, never FLOWING. A redirect row with no human reason does not count as redirected.
- **B2 — Verify journal order breaks.** Falsifying test: Verify a traceless run twice — Unverified with reason "No trace" both times; the first Verify rows must not count as a trace. A read that raises halfway still leaves a stamped call row.
- **B3 — Incorrect stops pausing the run.** Falsifying test: Verify a claim Incorrect on a FLOWING run — the journal shows PAUSED right after the verdict row, and no further traffic for that trace is forwarded.
- **B4 — the state machine gains or loses a transition.** Falsifying test: property test over every state and event pair — library `step` equals the machine `TRANSITIONS.get` for all 7 states and all events; the table still holds exactly 32 transitions. The library holds live references, never a copy.
- **B5 — the consumer shell loses panel strings.** Falsifying test: start the consumer app before and after the refactor — every user-visible string the shell renders is byte-identical.
- **B6 — panel actions bypass the seam.** Falsifying test: drive redirect, set cap, set override, and red button once each against a live `ProxyState` — each journal row and effect matches the pre-refactor behavior.
- **B7 — the dead import hides a load-order dependency.** Falsifying test: start the consumer process — `devpanel.states` is absent from `sys.modules`; after the move, the shell imports the core copy, never `devpanel`.
- **B8 — FastAPI stays in the core.** Falsifying test: import the new core package with FastAPI uninstalled — it imports cleanly. (This is success check 3.)
- **B9 — outcome accounting stops reconciling.** Falsifying test: a fixed script of allowed, blocked, rate-limited, and paused requests reconciles exactly; each Verify leaves exactly two rows, call row first, verdict row second.
- **DB_PATH copied by value.** `api.DB_PATH` is a module global written by two startup paths. A new module that does `from api import DB_PATH` never sees the shell's runtime assignment, and the dashboard then reads the wrong journal silently. Rule: reference `api.DB_PATH` at use time, never import it by value. Falsifying test: the shell sets `DB_PATH` at runtime, and the dashboard reads the same value.
- **App object identity.** The shell and 28 test sites set `panel_module.app.state.proxy_state`. If the consumer app becomes a factory, state can land on a different object: buttons return False and the dashboard looks empty. Rule: the consumer app stays a module-level object, not a factory. Falsifying test: after start, the state object the shell set is the same object the routes read.
- **Two Verifies must not merge.** The Verify button is a typed human stamp (`verify_run`, outcome "", reason "verify ok: ..."), which never yields Correct. Read-back is `verify_read_back` (outcome "verified", with a status). They stay separate. Falsifying test: a typed Verify alone gives VERIFY_OK, and `verdict_for` stays Unverified.
- **Fold reason-string drift.** The fold parses reason text: "verify ok", "tunnel cut by", "cap block", "retry allowed after verify", and "cap lifted" for old journals. Journals persist across versions. Turning these into constants that change even one character breaks folds of existing `attempts.db` files. Falsifying test: fold an old journal holding "cap lifted" rows — it still maps to resume.
- **Steer has two sources of truth.** Live routing reads `_paused` and `_redirects`. The display reads the journal fold. Falsifying test: pause → redirect → Verify → retry — both sources agree REDIRECTED, and traffic goes to the new destination.
- **Meter drift.** A copied price table splits cap math (`capped_total`, `unpriceable_blocked`) from the dashboard's Money spent. The meter move is a move, not a copy; `api.py` re-exports. Falsifying test: run `capped_total` and the $0 rules on a fixed journal before and after — blocked, rate-limited, paused, redirected, stopped, verified, and warned rows still cost $0.00, and a nonzero recorded cost still wins.
- **Frozen-only failures.** A missed hidden import fails only in the `.exe`. CI on source will not catch it. Mitigation is the held bundle check (success check 7), not skipping it.
- **Scope creep — C1 to C5.** The host-alias bug is not fixed on the side (S2 pin test catches it). The panel split does not become a panel rewrite (React is banned; panel routes, words, and gating stay byte-identical except for the seam moves; the review unplanned-files check catches drift). The core does not grow into Meter (C3 pin test). The pytest re-run root is not pinned (S5 pin test; Charles said "Leave it"). Tests are not edited to match the refactor (test files stay byte-identical; the characterisation tests written against the old code pass unchanged on the new code).

Watch S1 first. A reordered gate or a dropped re-check fails silently. Bytes already forwarded cannot be taken back. The states move is the closest second: it is the first file the refactor will move, and its REDIRECTED branch is one line.

## 8. Decisions for Charles

Two open choices. Everything else in this plan is decided, with the reasoning stated above.

1. **The Developer page menu item — recommend removing it.** The shell's Advanced menu has a "Developer page" item that opens the panel port in a browser. After the split, the consumer build has no dev panel to open. Removing it is a visible consumer behavior change, so it is yours to call. Recommendation: remove it — keeping it leaves dead UI that opens nothing. If you keep it, the plan needs a line saying what it opens.
2. **The missing methods `set_watching` and `lift_red_button` — recommend restoring them.** The UI calls both; neither exists on `ProxyState` (vanished in `061358c`; test doubles hide it). The red-button lift has no working path at all. Two options. (a) Restore both methods on the core: `set_watching` restores the Watching toggle, and `lift_red_button` wires to `db.clear_red_button`, restoring "Let agents work again". Cost: a small, named addition to the core — two methods, no behavior change to anything else. (b) Delete the dead call sites: remove the Watching toggle and the lift path from the UI. Cost: a behavior removal — if the `061358c` removal was deliberate, this is the honest completion of it; if it was fallout from the rewrite, this deletes working UI by accident. Recommendation: restore. The cap-lift part of `061358c` reads deliberate; the Watching and lift removals read like fallout from the same rewrite, and the UI and the test doubles both still assume the methods exist. Whichever you pick, the characterisation tests pin it: restore means tests prove both methods exist and behave; delete means tests prove the call sites are gone.

## 9. Out of scope

Explicitly not part of this refactor:

- **The Mars Stage 2 host-alias bug.** Verified, unfixed. `is_allowed` normalizes host spellings (`proxy.py:375`), but cap, rate-limit, and override lookups key on the raw destination label — so a cap can be dodged. Do not touch it. Do not list it in the changelog. The S2 pin test proves the refactor did not change it.
- **The `verify-pytest-rerun-restore` branch.** Unmerged (4 files, `proxy.py` +86/−3 vs main). Coordination point only: the refactor bases on main and does not touch its files; the branch rebases after.
- **The LangGraph/Graphify engine.** Unapproved, not started. Nothing in this refactor depends on it or prepares for it specifically.
- **Bundler step 8.** Gated on Experiment 3 count plus Experiment 5 spike runtime. Not buildable now. The bundle verification (success check 7) waits on it.
- **The experiment program (A–F).** Runs cancelled Dec 8 (the $30 minimum prepayment). The frozen thresholds and the Experiment A harness stay as built artifacts, parked. Validation now happens by working with the tools, not by lab runs.

## 10. Dogfooding note

This refactor is the first real workout for the groundwork devtool layer. Execution goes through that harness, so the tools get tested in use:

- Work in a per-run worktree (`swe-worktree.py`, leases with heartbeat expiry).
- File the work as a ticket (`swe-ticket.py`: submitter is not the acceptor; evidence source is not the submitter).
- Hand off with the grounded handoff contract (`swe-handoff.py`: receiver synthesis, not copy-paste).
- Route actions through the permission broker and gateway (`swe-permission-broker.py`, `swe-broker-gateway.py`); human-gated approvals signed (HMAC).
- Characterisation tests first, shown to Charles for review, then the moves. Then the review pass (section 11).

If the harness gets in the way, that is a finding about the harness, not a reason to bypass it. Report it.

## 11. Review-pass checks the plan anticipates

After implementation, one review pass, with these checks:

- **Falsification.** Do not ask whether the refactor is correct. Ask for a test that proves it wrong: consumer app with the dev panel renamed away; a dev route requested in the consumer build; a retry after Verify on a redirected Run; an invalid state or event; a partial failure (panel starts, proxy does not); a CONNECT to a non-allowlisted host that is also over rate and paused.
- **Unplanned files.** Check whether the change created any file not in the approved plan, and whether it split existing code into a new file that was not planned.
- **Locality.** State the claim explicitly — "moving the state machine must not touch `proxy.py`", "splitting the panel must not touch `verify_library.py`" — and show the test or diff that proves the change stayed local.
- **Scope.** The change must be small enough to review in one pass. If it grows past this plan, split it or re-plan — do not review it as-is.

## 12. Spec

Short spec draft: `~/workspace/user/files/bounded-refactor-spec-draft-20261208.md`. Filed into the repo as `specs/bounded-refactor/requirements.md` after Charles approves this plan. The spec is the contract; this plan is the order of work.
