# Agentia Mechanici Front Page — Prescriptive Spec

## Purpose

The front page of the Agentia Mechanici website. Research-first. It presents two things: Iris, a verification harness that checks whether an AI agent actually did what it claimed, and an IDE for building with AI agents where actions, evidence, and review are first-class.

This spec pins exact words, layout, and behavior. Implement exactly as written. No design choices are left open. If a detail is not in this spec, ask before inventing it.

## Site architecture — every page is a worktable

The whole site is built on one shape: every page is a worktable, and the deeper you go, the more detailed the table gets.

- **Front page: the drafting table.** The overview. The Iris specimen is the drawing laid out on it.
- **Iris page: the verification bench.** The instrument itself, opened up.
- **IDE page: the software engineer's worktable.** An IDE is a software engineer's worktable — code, review, and the tools to work them, laid out where you can reach them.
- **Research notebook: the logbook.** Open beside the table.
- **Methods and source: the reference shelf.**

The front page is the broadest table. Deeper pages are more detailed tables for their subject. Nothing floats; everything sits on a table.

**Front page principle (Charles, 2026-11-29): sparse detail first.** The specimen speaks for itself. The more illustrative detail comes later, on the deeper pages. **Front page setup approved (Charles, 2026-11-29): he likes the drafting-table mockup's front page as it stands — keep it so.**

## The lens — steam/cyberpunk

Every page is seen through the same lens: steam/cyberpunk. Brass and copper, dark wood and dark metal, neon for the measurement lines. The materials are the vibe — an instrument panel and a workbench, not a showroom. The lens does not change as you go deeper; the table just gets more detailed.

## Page structure (top to bottom, in this order)

1. Masthead — dark charcoal surface
2. Iris specimen — dark charcoal surface
3. Why read it back? — warm paper
4. Evidence and limits — warm paper
5. Review the change in the IDE — dark charcoal surface
6. Research notebook — warm paper
7. Methods and source — warm paper
8. Footer — warm paper

No other sections. No hero headline, no gradient, no feature cards, no logo strip, no testimonial carousel, no call-to-action, no "Book a demo" slab.

## Visual system

- Dark surface: charcoal `#242724` — the table itself (dark wood and dark metal). Used for the masthead, the Iris specimen, and the IDE section.
- Reading surface: warm paper `#F4F0E6` — the paper and drawings laid on the table. Used for Why read it back?, Evidence and limits, Research notebook, Methods and source, and the footer.
- Brass `#B08D57` — instruments, edges, and hardware on the table.
- Neon measurement line `#2DE1C2` — measurement lines and dimension marks on the dark surface. Neon is used only for measurement, never for decoration.
- Incorrect label and its rule: dark oxide red `#803F31`.
- Dates and links: muted pine `#345746`.
- Diagram labels and connection points on the dark surface: burnt copper `#D5A780`.
- Reading text: Source Serif 4.
- Values, timestamps, captions, and diff annotations: IBM Plex Mono.
- Fine rules separate sections. Generous margins. Far fewer bordered boxes than a typical product page.
- A faint dot grid behind the specimen area, in a warm-paper tone — a fine, regular, non-distracting ground, like a drafting surface. It sits behind the specimen only, not across the whole page. (Charles, 2026-11-29, from Ratatui's dotted ground.)
- Static. Do not animate the explanation into existence. No autoplaying intro, no motion on the specimen.

## Section 1 — Masthead

- Background: charcoal `#242724`.
- Content, in this order:
  - Site name: `Agentia Mechanici`
  - Short description: `Research and tools for building with AI agents.`
- Compact. No navigation in the masthead. No tagline beyond the description above.

## Section 2 — Iris specimen

- Background: charcoal `#242724`. This is the first visual object on the page. It is the drawing laid out on the drafting table — the specimen as a measured technical drawing, claim and read-back as annotations on one baseline.
- Introduction, directly above the specimen:
  > Iris checks what an AI agent says it did. It reads the affected file or record independently and records the result in the journal. The verdict is Correct, Incorrect, or Unverified.
- The specimen is a dated check record. Label: `Iris specimen · Local file comparison · Illustrative example`.
- Date and time gutter on the left of each row. The record is dated 16 Nov 2026, UTC.
- Claim and independent read-back sit side by side on one baseline. The verdict sits directly underneath.
  - Claim: `“I saved the mode as `review` in `mode.txt`.”`
  - Independent read-back: `At 14:07:06 UTC, Iris opened local `mode.txt` after the write had settled. It read `draft`.`
- Verdict: `Incorrect` (oxide red `#803F31`).
  - Verdict text: `The file contains `draft`. The claim says `review`. Iris pauses the run. Check which mode the file should contain before retrying.`
- Second dated line, same record, showing the Unverified case:
  - Time: `09:21:04`
  - Independent read-back: `Iris opened a separate read transaction in local `queue.sqlite` to look up job `418`. The database reported `database is locked`. The check returned no result.`
  - Verdict: `Unverified`
  - Verdict text: `Iris could not read the queue while the database was locked. Check the queue after the lock clears.`
- Verdict key, directly below the specimen, one line per verdict, each verdict word in bold:
  - **Correct.** The read-back matches the claim.
  - **Incorrect.** The read-back contradicts the claim.
  - **Unverified.** There is too little evidence to decide. An unreadable file leaves this claim Unverified.
- On a narrow screen, stack the claim, read-back, and verdict in reading order. Keep the labels, readings, and verdict key visible without interaction.

## Section 3 — Why read it back?

- Background: warm paper `#F4F0E6`.
- Heading: `Why read it back?`
- Body copy (one short paragraph):
  > An agent can report that it saved a file even when the file contains an earlier value. Iris checks the saved file through a separate read.
- Margin note: identifies the file on disk as the source of evidence.

## Section 4 — Evidence and limits

- Background: warm paper `#F4F0E6`.
- Heading: `Evidence and limits`
- Two short statements on opposite sides of a fine rule. Labels: `Saved file` and `Running worker`.
  - Saved file: `Iris read a limit of `3` from the saved file. The check covers the file at the time shown.`
  - Running worker: `Whether a running worker loaded that value remains Unverified without evidence from the worker’s state.`
- A readable file can contradict a claim. A read that cannot complete leaves the claim Unverified.
- Dated links below the pair (these are real links, not inert text):
  - `Local read-back method` · 16 Nov 2026 → https://github.com/Hogathos/iris/blob/main/specs/verify-read-back-local/requirements.md
  - `Local file and SQLite test` · 17 Nov 2026 → https://github.com/Hogathos/iris/blob/main/tests/test_verify_read_back_local.py

## Section 5 — Review the change in the IDE

- Background: charcoal `#242724`.
- Heading: `Review the change in the IDE`
- Body copy:
  > Build with agents in an IDE where you can inspect the action, open its evidence, and review the code in one workspace.
- A full-width drawing labeled `IDE concept`. It shows `mode.txt` in the source tree and editor, the diff, the agent’s save action, the Iris read-back, and the verdict beside it. It ends on the review prompt:
  > Check which mode the file should contain before retrying.
- The drawing is the only other large figure on the page besides the specimen. It is a drawing of a worktable — the IDE as a software engineer's worktable, code and review laid out where you can reach them.

## Section 6 — Research notebook

- Background: warm paper `#F4F0E6`.
- Heading: `Research notebook`
- Newest-first list. The date is in the margin and the abstract sits under each linked title. Each title is a real link to the file in the Iris repo on GitHub:
  - `Checking a committed row` · 17 Nov 2026 · Test → https://github.com/Hogathos/iris/blob/main/tests/test_verify_read_back_local.py
    - Abstract: `A separate connection checks whether the claimed row exists after commit.`
  - `Local read-back for files and SQLite` · 16 Nov 2026 · Method → https://github.com/Hogathos/iris/blob/main/specs/verify-read-back-local/requirements.md
    - Abstract: `The read profiles define which observations support each verdict.`

## Section 7 — Methods and source

- Background: warm paper `#F4F0E6`.
- Heading: `Methods and source`
- A compact index, one text row per reference. Each is a real link to the file in the Iris repo on GitHub:
  - `Local read-back method` → https://github.com/Hogathos/iris/blob/main/specs/verify-read-back-local/requirements.md
  - `Local file and SQLite test` → https://github.com/Hogathos/iris/blob/main/tests/test_verify_read_back_local.py
  - `Iris changelog` → https://github.com/Hogathos/iris/blob/main/CHANGELOG.md
- A reader can move from the visual example to the underlying method and release history.

## Section 8 — Footer

- Background: warm paper `#F4F0E6`.
- One quiet line of section links below a fine rule: `Iris · IDE · Research · Methods`
- These are in-page navigation links, jumping to their sections on the page. They are the only in-page jump links on the page.

## Links — rules

- Every underlined reference that looks like a link must go to a real destination. A link that looks clickable but does nothing is a defect.
- The method, test, and changelog links point to the real files in the Iris repo on GitHub (main branch), as listed in sections 4, 6, and 7.
- The footer links are in-page navigation. Nothing else on the page jumps within the page.
- Do not add links to destinations not named in this spec.

## Content rules

- Professional only. No personal details, no real name anywhere on the site, no religious or spiritual content.
- The specimen values and times are illustrative. The IDE drawing is labeled `IDE concept`.
- Mythical feel comes from materials and spatial language only: house, threshold, workshop, observatory, archive, ledger, witness, instrument, forge, chamber, journal, specimen, mechanism, drafting table, worktable, workbench, brass, copper, dark wood, dark metal, neon measurement lines. Do NOT use runes, halos, temples, occult geometry, divine figures, tarot aesthetics, astronomical mysticism, or faux-medieval typography.
- Incorrect ≠ Unverified gets first-page status. Both verdicts appear in the specimen (section 2).
- Artifacts are the trust signals, not personalities: timestamps, revision identifiers, example journals, method names, release numbers, citations, definitions, known limitations, links outward. No founder-profile trust signals.
- Check public destinations and review linked files for personal details before publication.
- Mockup scaffolding stays out of the final page. The drafting-table mockup used labels like `ON THE TABLE · 01 THE DRAWING` and `SCRATCH PAPER — FOR REVIEW` to present the work. Those labels are scaffolding, not copy. The final page keeps the table as structure and materials but does not announce the metaphor — no `ON THE TABLE` labels, no `SCRATCH PAPER` tags, no labels that describe the page's own design.

## Out of scope

- This spec covers the front page only. No other pages. The site architecture (every page a worktable, progressively more detailed) and the steam/cyberpunk lens are defined here so the later pages follow the same shape — each later page gets its own spec, same flow.
- No website code beyond the front page. No commit or push of the live site is part of this spec; the implementation step decides that.
