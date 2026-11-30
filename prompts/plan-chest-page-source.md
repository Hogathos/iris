# Plan Chest page — source material (The Athanor)

## What the page is

The Plan Chest is the flat-file cabinet. Every other page shows the work — the instrument, the proving ground, the surgery table, the worktable, the logbook, the reference shelf. The Plan Chest shows the blueprint the work is done by, kept on file: the seven steps, the gates, L5, the checks — as a public curated page. The vault stays private; this page is the public copy of the blueprint.

A plan chest is a flat-file drawer cabinet — the drawers hold the blueprints. The page is the chest: seven drawers, one per step, each drawer holding its check.

## The through-line — a message with no shared language

The page must carry a through-line with two threads, so it does not seem incoherently put on the page or the site altogether.

The first thread is the human–machine gap. A model reading cold has no shared language with the human — like a message that has to land with no shared tongue at all, like a person transported back to 3000 BC meeting an Egyptian who communicates only in hieroglyphs. The blueprint is the answer to that gap: explicit, diagram-anchored, no assumed shared context — a cold model reading it should still get it, and a human reading what the model writes back should still get that. The page communicates what it is doing along that thread: it is the translation between the two tongues, human words on one side and machine checks on the other.

The second thread is the database work. The blueprint on this page is the human form; the Machine Scroll is the same truth in structured records a model can parse — 65 decisions, 70 requirements, 70 checks, each a named check that can fail. One truth, two forms. The page says so plainly, without exposing the vault.

Constraints on the through-line: NO literal Voyager imagery on anything. No picture of Voyager, no Golden Record image, no presentation. The Voyager example is a metaphysical representation of the gap, not a picture. The hieroglyphs are the machine's writing — the structured records — not a decoration.

## The seven steps

1. **Station first.** Read the dharma — the relevant decisions, specs, and checks — before touching the work. Name what you read.
2. **Plan gate.** For 2+ modules: plan first, no code yet — files, order, risks, out of scope. Charles approves the plan. Small tasks skip this step.
3. **Spec.** One spec file per feature, a few hundred words max. What it does, acceptance criteria, non-goals. No implementation detail.
4. **Test first.** Write the failing test, show it, Charles reviews the test, then implement. The test-writer is never the implementer.
5. **Implement.** The model builds it. Describe the outcome, not the task. Ship mode: Charles reviews. Learn mode: Charles explains it back in his own words before it counts as done.
6. **Review pass.** One review naming specific risks (security, edge cases, efficiency). Falsification: ask for a test that proves it wrong. Unplanned-files check: any file not in the approved plan, especially an unplanned split, gets flagged.
7. **Ledger.** File the result: commit hash, push result, test results. Log any live-use miss the same day.

## The gates and L5

Each step has a check that can fail. A step whose check fails stops the chain and sends the work back. The template says what the steps are; the chain says what happens when a step's check fails.

L5 — merge, send, publish — is always the human's word. The machine assists; it does not decide. The human writes the spec and the plan, and the human decides whether the work is good. An arbiter decides; an assistant advises.

The autonomy ladder, in plain words (same box as the IDE page):

- **L1 — Read only.** The machine reads, never changes anything.
- **L2 — Local edits and test runs.** No commit, no push.
- **L3 — Commit and push named files only.** Never everything at once, never secrets or build outputs.
- **L4 — Open a pull request, file a prompt, or update a branch.**
- **L5 — Merge, send, or publish.** Always the human's word. The machine assists.

## How the page relates to the others

- The Methods page states the rules; the Plan Chest shows how they are filed.
- The IDE page shows the blueprint as it is used — the five steps, the gates, the checks. The Plan Chest shows the blueprint itself — the seven steps.
- The Notebook records the research. The Plan Chest is the method the research was done by, kept on file.
- The database (the Machine Scroll) is the same blueprint in structured form. The page points to it without exposing the vault.

## What the page is not

The Plan Chest is not the vault. The vault stays private. This page is the public curated copy of the blueprint.

The Plan Chest is not the Methods page. Methods states the method — the verification loop, the verdicts, the working rules — as it is used. The Plan Chest files the blueprint — the seven steps, the gates, the checks — as it is kept.

The Plan Chest is not a presentation. No Voyager imagery, no literal pictures of the record. The through-line is stated in words.
