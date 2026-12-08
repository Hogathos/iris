# Working Bench

The first screen is a matte work surface with one Iris check laid out on it. Further down, the same example appears in an IDE review. Changes in surface and width mark the move from the check to the workspace and finally to the research record.

## Frontispiece and Iris specimen

Put the site name and short description at the top on a dark surface. Set the introduction just below the name. The first visual object is a horizontal diagram across the width of the page. A line from the agent’s claim and a second line from the file read meet at the comparison that produces the verdict. Set the next step under the verdict so the reader can follow the result into review. On a narrow screen, stack the two inputs before the verdict and use a short line to show where they meet. Keep the labels, readings, and verdict key visible without interaction.

**Agentia Mechanici**  
Tools and research for building and reviewing work with AI agents.

> Iris checks what an AI agent says it did. It reads the affected file or record independently and journals the verdict.

**Iris specimen · Saved file check · Illustrative example**

**Claim**  
“I set the retry limit to 3 in `worker.conf`.”

**Independent read-back**  
At `11:42:08 UTC`, Iris opened local `worker.conf` after the write had settled. It read `retry_limit = 3`.

**Verdict · Correct**  
The saved value matches the claim. Review the change before accepting it.

Keep the verdict key next to the diagram. Each label is paired with a result from this check.

- **Correct.** The saved limit matches the claim.
- **Incorrect.** The file shows a different limit.
- **Unverified.** The available evidence cannot establish the saved limit.

First viewport sketch:

```text
Agentia Mechanici
Iris checks what an AI agent says it did.

CLAIM       “I set the retry limit to 3.” ──────┐
                                               ├── CORRECT
READ-BACK   worker.conf · retry_limit = 3 ──────┘   Review the change

Correct / Incorrect / Unverified
```

## Rest of the page

| Section heading | Page copy | Layout and purpose |
| --- | --- | --- |
| **Why check the saved state?** | “An agent’s report gives Iris something to check. Reading the file on disk shows which value was saved. The review then asks whether that value belongs in the code.” | Use one narrow strip below the diagram. It connects verification of the outcome to review of the change. |
| **Evidence and limits** | “Iris read a limit of `3` from the saved file. The check covers the file at the time shown. Whether a running worker loaded that value remains Unverified without evidence from the worker’s state.” **Local read-back method** · 16 Nov 2026. **Local file and SQLite test** · 17 Nov 2026. | Switch to paper and set two short statements on opposite sides of a fine rule. Label them “Saved file” and “Running worker.” Set the dated references under “Saved file” to show which side the supporting artifacts cover. |
| **Review the change in the IDE** | “Build with agents in an IDE where you can inspect the action, open its evidence, and review the code in one workspace.” | Return to the dark surface for a full-width drawing labeled “IDE concept.” Select `worker.conf` in the source tree and give its editor diff most of the width. Show `2` changing to `3`, with the agent’s save action, journal entry, and verdict beside it. End with the review prompt “Check how the worker loads this setting.” |
| **Research notebook** | “Reading back a saved file” · 17 Nov 2026 · Test. “The test writes a local file, syncs it, and checks whether a separate read matches the claim.” “Checking the file after the write” · 16 Nov 2026 · Method. “The local file check opens the file after the writer has closed and synced it.” | Return to paper and a narrower measure. Put the date and artifact type on the same line as each linked title, with the abstract under it. |
| **Methods and revisions** | “Local read-back method” · “Local file and SQLite test” · “Iris changelog” | One text row per reference. A reader can move from the visual example to the underlying method and release history. |
| **Footer** | “Iris · IDE · Research · Methods” | A small line of links on paper, aligned with the notebook. |

## Visual direction

Use charcoal (`#242724`) for the opening and the IDE surface, cream (`#F3EEE2`) for the reading sections, and burnt copper (`#D5A780` on charcoal) for diagram labels and connection points. Set headlines and body text in Atkinson Hyperlegible Next and use IBM Plex Mono for values, times, and diff annotations. Make the opening diagram flush with the page and use one continuous rule to anchor it. Give each input its own line to the comparison so the source of the read-back stays clear. The change from a dark work surface to paper gives the page its sense of place. Keep the route from claim to verdict static.

## What makes it different

Working Bench uses a matching read-back to set up the IDE review. The reader follows the same file from claim to verdict to diff, then sees a concrete question that still needs review. The page gets its workshop character from the change in surface and reading width. Instrument Plate centers the mismatch itself. Case Register makes the history of the evidence visible.

## Artifact references for this draft

The specimen values and time are illustrative. The drawing is an IDE concept. The artifact dates come from the method and the commit that added the test. Check public destinations and review linked files for personal details before publication. [Local read-back method](../../specs/verify-read-back-local/requirements.md) · [Local file and SQLite test](../../tests/test_verify_read_back_local.py) · [Iris changelog](../../CHANGELOG.md)
