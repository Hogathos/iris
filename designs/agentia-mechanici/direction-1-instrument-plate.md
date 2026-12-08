# Instrument Plate

The front page reads like a technical manual opened to its main figure. Align the claim and the read-back so the reader can spot the mismatch before reading the verdict.

## Frontispiece and Iris specimen

Set the site name in a compact masthead. Put the specimen immediately below it as the first visual object. At desktop width, place a short introduction in the left margin and give the rest of the width to the plate. Within the plate, align the two values on one baseline, then place the verdict directly underneath. On a narrow screen, stack the introduction and the three stages in reading order. Keep the entire comparison visible without interaction.

**Agentia Mechanici**  
Research and tools for building with AI agents.

> Iris checks what an AI agent says it did. It reads the affected file or record independently and journals the verdict.

**Iris specimen · Local file comparison · Illustrative example**

| Claim | Independent read-back |
| --- | --- |
| “I saved the mode as `review` in `mode.txt`.” | At 14:07:06 UTC, Iris opened local `mode.txt` after the write had settled. It read `draft`. |

**Verdict · Incorrect**  
The file contains `draft`. The claim says `review`. Iris pauses the run. A run cannot retry until a human checks it again.

Keep this key directly below the verdict as three short lines, with each verdict word in bold.

- **Correct.** The read-back matches the claim.
- **Incorrect.** The read-back contradicts the claim.
- **Unverified.** The read-back cannot establish what the file contains. For example, access to the file is denied.

First viewport sketch:

```text
Agentia Mechanici
─────────────────────────────────────────────────────
Iris checks what an      Local file comparison
AI agent says it did.    Claim            Read-back
                         review           draft
                         ────────────────────────────
                         Incorrect · The values differ
                         Correct / Incorrect / Unverified
```

## Rest of the page

| Section heading | Page copy | Layout and purpose |
| --- | --- | --- |
| **Why read it back?** | “An agent can report that it saved a file even when the file contains an earlier value. Iris checks the saved file through a separate read.” | A short paragraph in the reading column. A margin note identifies the file on disk as the source of evidence. |
| **Evidence and limits** | “A readable file can contradict a claim. A read that cannot complete leaves the claim Unverified.” **Local read-back method** · 16 Nov 2026. **Local file and SQLite test** · 17 Nov 2026. | Print a paired worked example. In the first, the file opens and contains `draft`. In the second, access is denied. Put the dated method and test links below the pair. The method defines the verdicts. The test gives readers a way to reproduce a local check. |
| **The IDE review workspace** | “Build with agents in an IDE that puts actions, evidence, and review next to the code.” | One labeled IDE concept drawing. Place `mode.txt` in the source tree and editor. Align the agent’s save action, the independent read-back, and the review decision on the right. Carry the same values through the drawing. |
| **Research notebook** | “Checking a committed row” · 17 Nov 2026 · Test. “A separate connection checks whether the claimed row exists after commit.” “Local read-back for files and SQLite” · 16 Nov 2026 · Method. “The read profiles define which observations support each verdict.” | A newest-first list with the date in the margin and the abstract under each linked title. |
| **Methods and source** | “Local read-back method” · “Local file and SQLite test” · “Iris changelog” | A compact index that lets readers move from the example to its basis in the project. |
| **Footer** | “Iris · IDE · Research · Methods” | One quiet line of section links below a fine rule. |

## Visual direction

Use warm paper (`#F4F0E6`), graphite ink (`#252823`), and dark oxide red (`#803F31`) for the Incorrect label and its rule. Set the reading text in Source Serif 4 and the values, timestamps, and captions in IBM Plex Mono. Give the plate a horizontal rule above and below, with one vertical division between the two readings. Use the etched line between comparison and verdict to show where the inputs meet. The paper, margins, and ruling evoke a manual on an instrument bench. Keep the plate static. The IDE schematic is the only other large figure.

## What makes it different

Instrument Plate treats verification as a side-by-side comparison. The eye can move straight from `review` to `draft`, then down to the decision. Case Register uses the journal’s sequence to explain the result. Working Bench follows the result into review. Here, the strongest sustained visual is a single measured difference, with the rest of the page arranged as notes to the figure.

## Artifact references for this draft

The specimen values and time are illustrative. The IDE drawing is labeled “IDE concept.” The artifact dates come from the method and the commit that added the test. Check public destinations and review linked files for personal details before publication. [Local read-back method](../../specs/verify-read-back-local/requirements.md) · [Local file and SQLite test](../../tests/test_verify_read_back_local.py) · [Iris changelog](../../CHANGELOG.md)
