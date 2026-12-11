# Example lessons

Five example lessons from a real store. Each shows all eleven fields. Read them to see the shape, then write your own in the same shape.

The lessons come from one project — a verification tool for AI agents, run by a small watcher program that launches the agent on a schedule. The shape is the point, not the project. Adapt the names. In the originals, "the human" is the person who decides, "the watcher" is the program that launches the agent, and "Verify" is the tool that checks a claim against independent evidence.

## 1. tail-is-not-truth

Born from a mistake. Has a parent lesson and guards a check.

*Context: the watcher logs what it does, and its status page shows only the last 10 lines of the log.*

| Field | Value |
|---|---|
| `lesson` | tail-is-not-truth |
| `statement` | The log tail is a 10-line window, not the record. "Not in the tail" means "not in the last 10 lines," not "never happened." And a silent log is not a dead process: a quiet watcher poll writes nothing at all, so a frozen log mtime proves nothing about liveness. |
| `fails_when` | An agent concludes a prompt never ran, or a process is dead, from reading the log tail or the log mtime alone. |
| `applies_to` | all |
| `enforced_by` | none |
| `derived_from` | MST.log-tail-misreads |
| `verified_by` | Watcher log-tail misreads, Nov 30, 2026: the Verify library implementation prompt ran 03:18–03:53 EST and was called unpicked because it had scrolled out of the 10-line tail; the watcher was then called wedged because a quiet poll writes nothing. Both misreads retracted the same day. |
| `supersedes` | none |
| `parent` | LES.partial-observation-is-not-state |
| `guards` | CHK.review-pass |
| `status` | current |

## 2. behavior-is-not-schema

Born from a mistake. Guards a check — the verification-evidence check.

*Context: Verify records each attempt in a journal table. The test checked what the engine did, but never checked whether the table had a column for the facts the test asserted.*

| Field | Value |
|---|---|
| `lesson` | behavior-is-not-schema |
| `statement` | Validating behavior is not validating schema. A test that checks what the engine does can still miss that the schema has no place for what the test asserts. Read the real schema (the table, the columns) with the test in mind, not just the code that runs. And a "search anywhere in the row" check is right for a negative assertion (a secret must not appear anywhere) but too weak for a positive one (source and license must be recorded as provenance in a named place, not just appear somewhere in the text). |
| `fails_when` | A test asserts a positive claim by searching anywhere in a row instead of pinning the named place, or validates behavior without checking the schema. |
| `applies_to` | all |
| `enforced_by` | none |
| `derived_from` | MST.provenance-hole |
| `verified_by` | Verify library provenance hole, Nov 28, 2026: the provenance test asserted source and license "somewhere in the row"; the attempts table had no column for them. |
| `supersedes` | none |
| `parent` | LES.partial-observation-is-not-state |
| `guards` | CHK.verify-evidence |
| `status` | current |

## 3. format-before-handoff

Born from a mistake. Shows real enforcement — not `none`.

*Context: the repo has a lint hook that blocks a commit when files are unformatted. The implementer is the agent that writes the code; the human commits it.*

| Field | Value |
|---|---|
| `lesson` | format-before-handoff |
| `statement` | An implementer must format before handing off. Test files that fail the repo's format check block the commit at the lint hook. Run the formatter before the handoff, so the human is not the one who discovers it. |
| `fails_when` | An implementer hands off files that fail the repo's format check. |
| `applies_to` | all |
| `enforced_by` | lint hook (format check, blocks the commit) |
| `derived_from` | MST.test-fix-unformatted |
| `verified_by` | Verify test-fix formatting, Nov 29, 2026: the test-fix run left three test files unformatted; the commit was blocked by the lint hook. |
| `supersedes` | none |
| `parent` | none |
| `guards` | none |
| `status` | current |

## 4. exit-code-is-not-proof

Derived from a lesson, not a mistake. Shows that a lesson can come from another lesson.

*Context: a run's exit code says the run finished. It does not say the file changed. The file is the state — read it back.*

| Field | Value |
|---|---|
| `lesson` | exit-code-is-not-proof |
| `statement` | A run's exit code proves the run finished, not that the intended edit landed. An exit code of 0 is a partial observation, not the state of the file, so verify by reading the file back. |
| `fails_when` | An agent records a fix as applied from a run's exit code alone, without reading the file back to confirm the intended change is there. |
| `applies_to` | all |
| `enforced_by` | none |
| `derived_from` | LES.partial-observation-is-not-state |
| `verified_by` | Watcher status-push fix, Dec 1–2, 2026: the Dec 1 apply-run reported exit 0 and the fix was recorded as applied; on Dec 2, a search of the file found no trace of the fix. The fix was never in the file. It was re-applied Dec 2 and verified by reading the file back. |
| `supersedes` | none |
| `parent` | none |
| `guards` | none |
| `status` | current |

## 5. partial-observation-is-not-state

A parent lesson. Three child lessons each proved one case of it, and the parent names the general rule. Lessons parent lessons only.

| Field | Value |
|---|---|
| `lesson` | partial-observation-is-not-state |
| `statement` | A partial observation is not the whole state. A window, a tail, an error pile, or a schema check is a view of the state, not the state. |
| `fails_when` | An agent treats a window, a tail, an error pile, or a schema check as the whole state and draws a conclusion the full state would not support. |
| `applies_to` | all |
| `enforced_by` | none |
| `derived_from` | LES.tail-is-not-truth, LES.errors-are-not-passes, LES.behavior-is-not-schema |
| `verified_by` | The three child lessons, each established from its own incident (Nov 28–30, 2026). |
| `supersedes` | none |
| `parent` | none |
| `guards` | none |
| `status` | current |
