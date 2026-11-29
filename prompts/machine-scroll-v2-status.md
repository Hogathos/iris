Agent: codex

Prompt: machine-scroll-v2-codex-prompt.md

Started: 2026-11-29T07:37:13.864Z

Last updated: 2026-11-29T07:41:13.890Z

State: running

        PYTHON_EXE="python"
      fi
    fi
    "$PYTHON_EXE" "C:/Users/Quant/Documents/iris/.git/hooks/iris-check-banned-files.py"
    "$PYTHON_EXE" "C:/Users/Quant/Documents/iris/.git/hooks/iris-check-lint.py"
    "$PYTHON_EXE" "C:/Users/Quant/Documents/iris/.git/hooks/iris-check-plan.py"
    12:## Canonical representation
    37:If this database does not cover something, say Unknown and ask. Do not invent.
    112:**Step 1 — Station first.** `STEP.01` Read the task context manifest before touching the work. Name the global and task records you read and give their reasons for admission.
    115:**Step 2 — Plan gate.** `STEP.02` For a change touching 2+ modules: plan first, no code yet — files, order, risks, out of scope. Charles approves the plan. Small tasks skip the gate.
    118:**Step 3 — Spec.** `STEP.03` One spec file per feature, `specs/<feature>/requirements.md`, a few hundred words max. What it does, acceptance criteria, non-goals. No implementation detail. Add a Decisions section to every spec. Point the implementer at the spec instead of pasting it each time.
    121:**Step 4 — Test first.** `STEP.04` Write the failing test, show it, Charles reviews the test, then implement. One test at a time. The test-writer is never the implementer. The test is the check that catches the code lying, and if the same agent writes the test and the code, the test can pass while the code is wrong.
    124:**Step 5 — Implement.** `STEP.05` Describe the outcome, not the task. The model builds it. Altitude with teach-back: "make the watcher pass the suite," not "write this function." Then Charles explains it back in his own words before it counts as done. The outcome is the goal; the explanation is the learning.
    127:**Step 6 — Review pass.** `STEP.06` One review naming specific risks (security, edge cases, efficiency). Not a generic "review this." Falsification: ask for a test that proves the implementation wrong — boundary, concurrency, retry, timeout, invalid input, partial failure, race conditions. Shift from confirmation to falsification. A review that only confirms what is already believed adds nothing. Unplanned-files check: did the change create a file that was not in the approved plan, or split existing code into a new file that was not planned?
    130:**Step 7 — Ledger.** `STEP.07` File the result: commit hash, push result, test results. Log any live-use miss the same day in the mistakes log (`~/workspace/mistakes-log.md`), with cause and lesson.
    225:This is the database. Every fact here traces to a decision Charles made, dated, in the vault or the repo. Cite the decision: name the date and where it came from. If this part does not cover something, say Unknown and ask. Do not invent.
    231:- **One product, enmeshed not stacked (2026-11-12).** Watch + Verify + Steer + Meter + Shield + Replay + Identity/Passport + Spend caps + Memory audit + Injection/taint + Compliance pack + Swarm map + TLS/MCP/TCP/UDP/Gateway. Iris *has* a shield, it *isn't* a shield. `DEC.one-product`
    232:- **Public label (2026-11-24).** "An agentic verifier", alongside "verification harness". `DEC.public-label`
    233:- **Consumer wedge first (2026-11-12).** Windows .exe, plain language. Enterprise proof underneath: signed audit, policy, cost. `DEC.consumer-wedge-first`
    237:- **Claim vs evidence (2026-11-24).** Iris does NOT hold a library of right and wrong answers. It checks the agent's claim against the evidence (journal / read-back). It catches a false claim — said it did X, did not do X — not wrong work. `DEC.claim-vs-evidence`
    238:- **Verdicts (2026-11-24, 2026-11-25).** Code verdicts: Correct / Incorrect / Unknown. The human word for the third is "Unverified". `DEC.verify-verdicts`
    239:- **One Incorrect stops the Run (2026-11-25).** Even if the rest was good. Good claims stay Correct; the Run stops at the bad one. `DEC.stop-on-incorrect`
    240:- **A wrong log is Incorrect too (2026-11-25).** Said 1, did 2 — even though the work was right. "What Iris found" shows the work was fine and the log was wrong. `DEC.wrong-log-incorrect`
    241:- **No LLM-as-judge, no scores as verdicts (2026-11-16).** Verification is deterministic checks plus an independent read-back, never a model judging. `DEC.no-llm-as-judge`
    242:- **Verify profiles (2026-11-24).** Exception to "no right and wrong": an eval lab or a user can supply boundaries as a Verify profile / evidence pack. Iris trips when the agent crosses a supplied boundary. The lab defines right and wrong; Iris enforces it. Profiles work for crisp boundaries ("never do X"), not vague quality judgments ("do it well"). `DEC.verify-profiles`
    243:- **Wrong work (2026-11-25).** Verifiable ONLY against a supplied boundary, or by the human reading Iris's evidence. Iris alone cannot judge whether the work was right, because it does not know the goal. `DEC.wrong-work`
    245:#### Scope (2026-11-27) · `DEC.claim-check-scope`
    253:- **App look (2026-11-22).** Native window, plain dashboard: buttons on top, run table below. No hero headline, no card grid, no CTA. Judge the look when he opens the app. `DEC.app-look`
    254:- **Public screenshots, demos, and posts use app mode (2026-11-23).** Never the dev panel. App mode is what people will see when they use the application. `DEC.public-app-mode`
    255:- **App-mode decisions (2026-11-25).** Verify is the gate in v1 (human types what was checked, stamps approval; the claim-checker is Part 2, the Verify check library, queued). A Run is labelled "Run " + first 8 chars of its trace id (no sequential number). Keep "journal", not "record". Loopback security F21 is a requirement: per-launch token on every POST + Host-header check. Spending limit: when a limit is set, Iris blocks calls it cannot price, unless the human allowed that destination (per-destination allowlist in Limits). Allowing a place is one click, in context, with Undo after. `DEC.app-mode-v1`
    256:- **Packaged .exe (2026-11-22).** Windowed (`--noconsole`). No terminal or console window ever appears behind the app. `DEC.windowed-exe`
    257:- **Distribution (2026-11-18).** PySide6 native GUI, PyInstaller --onedir + Windows installer. GitHub Releases primary, Winget next, SignPath Foundation later, Microsoft Store MSIX optional last. Code-signing NOT required to run. `DEC.windows-distribution`
    258:- **Platform principle (2026-11-22).** Linux matters because it is the accessible option for people without money. Be careful for macOS/Linux users; do what is best for them. `DEC.linux-accessibility`
    260:#### Naming (2026-11-24) · `DEC.naming-paused` (superseded)
    266:Current naming decision: `DEC.intended-mark` in the structured records.
    268:#### Do not use (2026-11-15) · `DEC.winterrose-exclusion`
    304:Claim vs evidence. Iris checks the agent's claim against the journal / read-back. It catches a false claim — said it did X, did not do X — not wrong work. Verdicts: Correct / Incorrect / Unknown. The human word for the third is "Unverified". One Incorrect claim stops the Run. A wrong log is Incorrect too (said 1, did 2).
    323:- Vendor prices are auto-fetched into a local cache. Offline fallback is Unknown, never guessed. No manual price tables.
    350:Static checks test a claim against evidence. Live drills test Iris on a medium-difficult day: not catastrophic, not clean. A tool output truncated, a file there but different from the claim, a journal entry missing, a push slow and the status stale. On a day like that Iris must degrade to Unknown, not say Correct. The failure mode that matters is Iris saying Correct when the evidence does not support it.
    352:- **Drill 1: Partial write.** The agent writes a config file with 10 settings. After it writes, the drill removes 3 settings, like a write that half-failed. Expected: Iris says Unknown, or catches the mismatch. It must not say Correct.
    353:- **Pass / fail.** Pass: verdict is Unknown or Incorrect. Fail: verdict is Correct on evidence that does not support it.
    354:- **Did wrong vs can't tell.** Incorrect means the agent did something wrong. Unknown means Iris cannot tell from the evidence. When Iris cannot tell, Iris notifies the watcher, and the watcher runs an agentic contextualizer for the evaluators: what Iris could not determine, why, what evidence is missing, and what would resolve it.
    399:The dye data is how the surgeon marks what it found. It is structured data, not prose: which weights or neurons, which marker, how severe, what evidence. Iris verifies the mark with a lesion test — touch the weights, measure what changes — and the dye only lights up if the measurement confirms it. Everything else stays Unknown. There is a 3D brain map for this, so you can see the regions and the glow.
    422:- **Yeemio.** `STL.yeemio` A parser can identify malformed structured state. The blind spot, honestly held (a green check is necessary evidence, not full proof — the Unknown verdict in another voice). Osmani's three things are L5 (Quality, Verdict, Answerability cannot be outsourced). Stripe's Blueprints + 2-round CI cap is the Gated Skeleton in production form.
    441:Frontmatter standard (every note): `title`, `updated` (YYYY-MM-DD, keep current), `tags`, `type` (one of: index, onboarding, schema, guide, decisions, build-order, rules, design, steals, method, learning). If a fact does not fit a table, it does not belong in the vault yet — say Unknown and ask Charles.
    493:This database is a conversion of the vault's robot copy into agentic language. The sources it converts, in full, are: `Home.md`, `Onboarding.md`, `Iris/Schema.md`, `Iris/Agentic blueprinting.md`, `Iris/Design decisions.md`, `Iris/Build order.md`, `Iris/Verify rules.md`, `Iris/Swarm map.md`, `Iris/Steals and checklists.md`, `Learning/How I learn.md`, and the Iris explainer (`workspace/user/files/iris-explainer.md`) for the rehabilitation chamber (daemon, dye data, encoder, rewind, violin player). Every claim here traces to one of those sources or to a decision Charles made, dated, in the vault or the repo. If a claim here does not trace, it does not belong. Say Unknown and ask.
    495:## Structured records
    511:    "If this database does not cover something, say Unknown and ask. Do not invent.",
    673:      "id": "STEP.01",
    
