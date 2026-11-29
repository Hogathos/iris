# Methods page — source material (The Athanor)

## What the page is

The Methods page is the reference shelf. Every other page shows the work — the instrument, the proving ground, the surgery table, the worktable, the logbook. The Methods page shows the method the work is done by, laid out as reference: the rules, the verdicts, the checks, in one place, so a reader can see how a claim is checked and what each word on the site means.

The page is not a story. It is a shelf: each method sits on it, labeled, with its rule stated plainly. A reader who wants the reasoning behind a page pulls the method off the shelf and reads it.

## The verification method

Iris checks an agent's claim against what actually happened. The check has four parts:

1. **The claim.** The agent says what it did, in words.
2. **The journal.** A record of what the agent actually did, written before the call — not after, not from memory.
3. **The read-back.** An independent check of the state the claim is about — the file, the database row, the network call. The read-back does not trust the claim; it looks.
4. **The verdict.** The claim is compared against the read-back. The verdict is one of three words.

The journal is written before the call so the record cannot be shaped to fit the claim. The read-back is independent so the check cannot be gamed by the thing it checks. The verdict is a word, not a number — no scores, no percentages, no judge.

## The verdicts

- **Correct.** The claim matches what happened.
- **Incorrect.** The claim does not match what happened. The agent said it did X and did not do X.
- **Unverified.** The check could not be done, or the evidence does not settle it. The claim is not confirmed and not refuted — it is unknown. (The code calls this third verdict Unknown; the human word for it is Unverified.)

An Unverified verdict blocks promotion the same way a failed check does. A claim that cannot be checked does not pass by default.

Remote effects stay Unknown unless local proof establishes them. If the agent claims something happened on a remote service, and the only evidence is the agent's word, the verdict is Unverified — the proxy cannot see the remote side.

## The Verify card

The verdict is not the whole answer. Each check ends with a Verify card: the verdict, and a plain-words digest of what was checked and what it found. The digest is the interpretation half, not decoration — a verdict nobody understands is useless, the way a proof nobody is convinced by is useless. The card says what the claim was, what the read-back showed, and why the verdict is what it is, in words a reader can follow without knowing the internals.

## The working rules

The method is also a set of working rules — how the work is done, not just how the checking is done:

- **Checks, not vibes.** Every rule is written as a check that can fail, with the check named. A vague instruction is not a rule. If the rule cannot fail, it is not a rule yet.
- **Falsification in review.** A review does not ask whether the work is correct. It asks for a test that proves it wrong — boundary, concurrency, retry, timeout, invalid input, partial failure. A review that only confirms what is already believed adds nothing.
- **The human decides.** Merge, send, publish — always the human's word. The machine assists; it does not decide. The human writes the spec and the plan, and the human decides whether the work is good. An arbiter decides; an assistant advises.
- **Test-first.** New behavior gets a failing test first, written before the implementation. The test states what the behavior must do; the implementation is judged against it.
- **Least invasive first.** When something is wrong, start with the smallest repair that could work and escalate only if it does not. Retry or replan, then rollback, then external-state repair, then adaptation — weight editing only for narrow, well-characterized cases.

## How the page relates to the others

- The Iris page shows the instrument. The Methods page shows the method the instrument follows.
- The Mars page shows the harness that tests Iris. The Methods page states the rules the harness enforces — the check shapes, the verdicts, the evidence packs.
- The IDE page shows the blueprint as it is used — the five steps, the gates, the checks. The Methods page states the working rules behind that blueprint.
- The Notebook records the research. The Methods page states the method the research was done by.
- The Plan Chest will show the blueprint itself — the seven steps, the gates, L5, the checks — as a public curated page. The Methods page is the reference for the method; the Plan Chest is the blueprint kept on file. The Methods page states the rules; the Plan Chest shows how they are filed.

## What the page is not

The Methods page is not the plan chest. The plan chest is the blueprint — the seven steps, the gates, the checks, the L5 ladder — as it is kept. The Methods page is the method — the verification loop, the verdicts, the working rules — as it is used.

The Methods page is not the notebook. The notebook records what the research found. The Methods page states how the checking is done.

The Methods page is not the Iris page. The Iris page shows the instrument and its parts. The Methods page states the method the instrument follows, in words that stand on their own.
