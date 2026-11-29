# IDE page — source material (The Athanor)

## What the page is

The IDE page is the software engineer's worktable. An IDE is a software engineer's worktable — code, review, and the tools to work them, laid out where you can reach them. The front page was the drafting table (the overview, the drawing laid out). The Iris page was the verification bench (the instrument, opened up). Mars was the proving ground (the instrument under fire). Asclepius was the surgery table (the sick model, treated). The IDE page is the worktable where the engineer actually works — the code, the runs, the journal, the verification, all within reach.

This is the blueprinting/worktable portion of the site. The drafting is done. Now the reader sees the actual work: the plans laid out, the tools in hand, the checks within reach.

## The two surfaces

Iris has two surfaces, and the IDE page shows both.

**The consumer app (app mode).** The polished surface people see when they use the application. A native window: buttons on top, run table below. No hero headline, no card grid, no call to action. The packaged exe is windowed, no console. Public screenshots, demos, and posts use app mode, never the dev panel. App mode is build-order item 1 — the first thing being built.

**The dev panel.** The developer surface, where the engineer works. The run table, the journal, the Verify card, the details. This is the worktable itself — the place where runs are inspected, claims are checked against read-backs, and verdicts are read in plain words.

The two surfaces share the same engine (the proxy, the journal, the Verify checks). They differ in who they are for and how much they show. The consumer app shows what matters in plain words, no decoration to sift through. The dev panel shows everything, because the engineer needs to see it all.

## What sits on the worktable

**The run table.** Every run the agent makes, listed in order. Each run shows what the agent claimed, what the journal says actually happened, and the verdict: Correct, Incorrect, or Unverified. The run table is the worktable's surface — the engineer reads down it the way a carpenter reads a bench.

**The journal.** The record of what actually happened, written before the call, not after. The journal is the evidence the Verify card reads against. A claim that does not match the journal reads Incorrect. A claim with no journal evidence reads Unverified. The journal is written before the call so the evidence cannot be rewritten to match the claim.

**The Verify card.** The verdict in plain words. The card shows the claim, the read-back, and the verdict — Correct, Incorrect, or Unverified — plus a plain-words digest of why. The digest is the interpretation half, not decoration: a verdict nobody understands is useless, like a proof nobody is convinced by.

**The code.** The agent's work, laid out where the engineer can reach it. The IDE is where code is written, reviewed, and run. Iris watches the agent's work from the IDE — the tool calls, the file writes, the network traffic — and checks the claims against the journal.

## The blueprint on the table

The worktable holds the blueprint: the seven steps, the gates, the L5 rule, the checks. The blueprint is the agentic workflow, laid out as a plan the engineer follows and the agents follow.

- **The seven steps.** Plan, spec, test, implement, review — the fixed skeleton, in order. Each task fills in the steps with its own content.
- **The gates.** Each step has a check that can stop the chain and send the work back. Plan not approved stops the chain. Test not approved stops the chain. A falsifying test in review stops the chain.
- **L5.** Merge, send, and publish are always the human's word. Nothing is fully autonomous. The human decides; the machine assists.
- **The checks.** Every rule is written as a check that can fail, with the check named. A prescriptive prompt is a check (exact words either match or they do not). A proscriptive prompt is a check (the banned thing either appears or it does not).

The full blueprint lives on the plan chest page (the agentic-blueprinting page). The IDE page shows the blueprint as it sits on the worktable — the plan the engineer is working from, not the whole archive.

## Where the IDE sits

In the product sequence: Verify/Steer → App mode + second user → Cage Stage 1 → Mars → Asclepius → Manifold. The IDE is build-order item 2 — the developer surface, after app mode.

In the website sequence: Drafting Table → Iris → Mars → Asclepius → IDE → Notebook → Methods. The IDE page is the worktable, after the surgery table, before the logbook.

## What the page is not

The IDE page is not a feature list. It is not a product tour. It is not a screenshot gallery. It is the worktable, laid out: the run table, the journal, the Verify card, the code, and the blueprint — all within reach, all in plain words, all checkable.

The IDE page is not the plan chest. The plan chest is the full blueprint, the seven steps and the gates and L5 as a public curated page. The IDE page shows the blueprint as it is used, on the table, in the work. The plan chest shows the blueprint as it is kept, in the archive.
