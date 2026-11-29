# Case Register

The front page opens to a dated account of an Iris check. The reader sees the claim, when Iris checked it, and where the evidence ran out. The same date gutter continues into the research notebook.

## Frontispiece and Iris specimen

Set a compact nameplate above the first entry. The entry is the first visual object and takes up most of the first viewport. Its heading and the short introduction sit above three text rows with a shared date and time gutter. Let the long row for the independent read-back set the vertical rhythm. On narrow screens, put each time inline with its row label. Keep the full entry and the three verdict definitions open on arrival.

**Agentia Mechanici**  
Research on agent actions and the records used to check them.

> Iris checks what an AI agent says it did. It reads the affected file or record independently and journals the verdict.

### A local database check

Illustrative check record · 16 Nov 2026 · UTC

| Time | Check record |
| --- | --- |
| `09:21:03` | **Claim.** “I added job 418 to the local queue.” |
| `09:21:04` | **Independent read-back.** Iris began looking up job `418` through a separate connection to local `queue.sqlite`. |
| `09:21:09` | **Verdict · Unverified.** The lookup ended with `database is locked`. Check the queue after the lock clears. |

Below the entry, set one line per verdict in the same reading column.

- **Correct.** The separate read finds job `418` in the queue.
- **Incorrect.** The read completes and finds no job `418`.
- **Unverified.** The read cannot establish whether job `418` is there.

First viewport sketch:

```text
Agentia Mechanici
Iris checks what an AI agent says it did.

16 NOV 2026  A local database check · Illustrative
──────────────────────────────────────────────────
09:21:03     CLAIM       Added job 418
09:21:04     READ-BACK   Separate lookup in queue.sqlite
09:21:09     UNVERIFIED  Database is locked
──────────────────────────────────────────────────
             Verdict definitions
```

## Rest of the page

| Section heading | Page copy | Layout and purpose |
| --- | --- | --- |
| **What the journal can establish** | “A report that a job was added gives Iris a claim to check. The independent read looks for the committed row in a separate transaction. The journal records when the check ran and its verdict.” | Follow the specimen with one short method note, linked from the read-back row. It explains which source can answer the question. |
| **Evidence and limits** | “A completed lookup can show that a row is missing. A locked database leaves the row’s state Unverified. A remote change also stays Unverified when local evidence only records an attempt.” **Local file and SQLite test** · 17 Nov 2026. **Local read-back method** · 16 Nov 2026. | Show two marginal excerpts. One records a completed empty lookup. The other records an outbound request with no local proof of the remote change. Pair each with its verdict word. Follow with the dated links so readers can compare the test cases with the method’s scope. |
| **The IDE review record** | “In the IDE, review an agent action with its code, its read-back, and the verdict in view.” | A labeled IDE concept drawing occupies one wide row. The source tree and editor show the local queue code. The agent’s add action sits beside the journal entry for the check. The read-back and verdict appear in the review pane with the note “Check the queue after the lock clears.” |
| **Research notebook** | “The missing row case” · 17 Nov 2026 · Test. “A completed lookup for an absent row produces an Incorrect verdict.” “When a local read can settle a claim” · 16 Nov 2026 · Method. “The read profiles define when a read can support a verdict.” | Reuse the opening register’s date gutter and fine row rules for a newest-first index. Keep the artifact type beside each linked title and the abstract on the next line. |
| **Source and revisions** | “Local read-back method” · “Local file and SQLite test” · “Iris changelog” | Use a reference list with the source type in the date gutter’s place. Readers can check the dated method against the test or follow the release record. |
| **Footer** | “Iris · IDE · Research · Methods” | Return to the compact nameplate scale. Keep the links together on the reading axis. |

## Visual direction

Use off-white paper (`#EFECE3`), dark ink (`#26302B`), and muted pine (`#345746`) for dates and links. Use PT Serif for prose and IBM Plex Mono for dates, status labels, and the database message. Give the register a wide outer margin. Use fine horizontal rules and hanging indents to keep the entries ordered. The only connecting mark is a bracket from the timed read to its verdict. It shows which observation supports the verdict. Let the library feel come from indexing, typography, and space. Keep the opening entry static.

## What makes it different

Case Register makes the history of a check visible. Opening on Unverified puts the question of available evidence in the first viewport. The date gutter makes the journal entry, method references, and notebook feel like parts of one research record. Instrument Plate emphasizes parallel readings. Working Bench emphasizes the review that follows the verdict.

## Artifact references for this draft

The check record is illustrative, including its date and times. It presents a claim, a diagnostic, and a verdict as a reading aid. The journal records verification metadata. The IDE drawing is labeled “IDE concept.” The other dates come from the method and the commit that added the test. Check public destinations and review linked files for personal details before publication. [Local read-back method](../../specs/verify-read-back-local/requirements.md) · [Local file and SQLite test](../../tests/test_verify_read_back_local.py) · [Iris changelog](../../CHANGELOG.md)
