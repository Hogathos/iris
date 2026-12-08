# The Athanor — IDE Page — Prescriptive Spec

## Purpose

The IDE page of The Athanor website. It shows the software engineer's worktable: the run table, the journal, the Verify card, the code, and the blueprint — all within reach, all in plain words, all checkable. An IDE is a software engineer's worktable.

This spec pins exact words, layout, and behavior. Implement exactly as written. No design choices are left open. If a detail is not in this spec, ask before inventing it.

## Site architecture — every page is a worktable

The whole site is built on one shape: every page is a worktable, and the deeper you go, the more detailed the table gets.

- **Front page: the drafting table.** The overview. The Iris specimen is the drawing laid out on it.
- **Iris page: the verification bench.** The instrument itself, opened up.
- **Mars page: the proving ground.** The place where the instrument is put under fire and tested.
- **Asclepius page: the surgery table.** The place where a sick model is treated.
- **IDE page: the software engineer's worktable.** An IDE is a software engineer's worktable — code, review, and the tools to work them, laid out where you can reach them. This page.
- **Research notebook: the logbook.** Open beside the table.
- **Methods and source: the reference shelf.**

The IDE page is a more detailed table than the Asclepius page. Nothing floats; everything sits on the worktable. The front page was the drafting; this page is the actual work — the plans laid out, the tools in hand, the checks within reach.

**IDE page principle (Charles, 2026-11-29): the run table leads, then the review, then the surfaces, then the blueprint.** The run table is the specimen — three runs showing all three verdicts, so the reader meets the work first. The mode.txt review follows the disputed claim into code, journal, and Verify card. The two surfaces sit next, shown as a comparison — the same run in both windows, so the difference is visible instead of described. The blueprint closes the page, where the reader who has seen the work can see the plan that guides it.

## The lens — steam/cyberpunk

Every page is seen through the same lens: steam/cyberpunk. Brass and copper, dark wood and dark metal, neon for the measurement lines. The materials are the vibe — an instrument panel and a workbench, not a showroom. The lens does not change as you go deeper; the table just gets more detailed.

## Page structure (top to bottom, in this order)

1. Masthead — dark charcoal surface
2. The run table (specimen) — dark charcoal surface, dot grid behind the specimen
3. The mode.txt review — dark charcoal surface (continues the specimen area)
4. Iris surfaces — warm paper, two windows side by side
5. The blueprint — warm paper, workflow + checks + L5
6. Footer — warm paper

No other sections. No hero headline, no gradient, no feature cards, no logo strip, no testimonial carousel, no call-to-action, no "Book a demo" slab.

## Visual system

- Dark surface: charcoal `#242724` — the table itself (dark wood and dark metal). Used for the masthead, the run table, and the mode.txt review.
- Reading surface: warm paper `#F4F0E6` — the paper and drawings laid on the table. Used for the surfaces, the blueprint, and the footer.
- Brass `#B08D57` — instruments, edges, and hardware on the table. The workflow's left border is brass.
- Neon measurement line `#2DE1C2` — measurement lines and dimension marks. Neon is used only for measurement, never for decoration. The dimension line under the run table and under the Verify card is a bare neon line on the paper — no dark strip behind it.
- Incorrect label and its rule: dark oxide red `#803F31`.
- Correct label: muted pine `#345746`.
- Dates and links: muted pine `#345746`.
- Diagram labels and connection points on the dark surface: burnt copper `#D5A780`.
- Reading text: Source Serif 4.
- Values, timestamps, captions, and diff annotations: IBM Plex Mono.
- Fine rules separate sections. Generous margins. Far fewer bordered boxes than a typical product page.
- A faint dot grid behind the specimen area, in a warm-paper tone — a fine, regular, non-distracting ground, like a drafting surface. It sits behind the specimen only, not across the whole page.
- Static. Do not animate the explanation into existence. No autoplaying intro, no motion on the specimen.

## Section 1 — Masthead

- Background: charcoal `#242724`.
- Content, in this order:
  - Site name, as a riveted brass nameplate: `The Athanor`
  - Site navigation: `Drafting Table`, `Iris`, `Mars`, `Asclepius`, `IDE` (current page), `Notebook`, `Methods`
- `Drafting Table` is the front page tab, and links to the front page (`index.html`). `Iris` links to the Iris page (`iris.html`). `Mars` links to the Mars page (`mars.html`). `Asclepius` links to the Asclepius page (`asclepius.html`). `IDE` links to this page (`ide.html`) and is marked as the current page. `Notebook` and `Methods` link to their intended pages (`notebook.html`, `methods.html`); those pages are not yet built, so the links point to their intended paths and will resolve when the pages exist.
- A brass ruler strip runs below the masthead.

## Section 2 — The run table (specimen)

- Background: charcoal `#242724`, with the faint dot grid behind the specimen area. This is the worktable — the runs laid out on it as a paper slip.
- Intro, above the slip:
  - Heading: `IDE`
  - Intro paragraph: `An IDE is a software engineer's worktable. Write, review, and run code beside the record of what the agent did. Iris watches tool calls, file writes, and network traffic, then checks the agent's claims against the journal and read-back.`
- The slip, clipped to the worktable with a brass clip:
  - Heading: `Run table`
  - Subheading: `Each run appears in order with its claim, evidence, and verdict.`
  - Status line, in monospace: `Illustrative runs`
  - Table, three columns: `Claim`, `Journal and read-back`, `Verdict`. Three rows:
    1. Claim: `Saved review in mode.txt.` — Journal and read-back: `mode.txt contains draft.` — Verdict: `Incorrect`
    2. Claim: `Created queue.sqlite with the jobs table.` — Journal and read-back: `The table exists with the expected columns.` — Verdict: `Correct`
    3. Claim: `Sent the report to the API.` — Journal and read-back: `No trace in the journal. There is no local proof of delivery.` — Verdict: `Unverified`
  - The `mode.txt` in the first row's claim links to the mode.txt review below (an in-page anchor).
  - A bare neon dimension line separates the run table from the mode.txt review below.

## Section 3 — The mode.txt review

- Background: charcoal `#242724` (continues the specimen area).
- Heading: `mode.txt review`
- Three pieces side by side at desktop width, stacked on a narrow screen:
  - **Code** — a dark file card:
    - Header, in monospace: `Code · mode.txt`
    - Body: `draft`
    - Caption: `The intended change was draft → review.`
  - **Journal** — a paper slip:
    - Heading: `Journal`
    - Two ruled rows:
      - `Before the call` — `Record the planned write to mode.txt.`
      - `Read-back` — `Iris reads draft from the saved file.`
    - Note: `Iris writes the journal entry before the call so the claim cannot set the record.`
  - **Verify card** — a paper slip:
    - Heading: `Verify card`
    - Two ruled rows:
      - `Claim` — `Saved review in mode.txt.`
      - `Read-back` — `The saved file contains draft.`
    - A bare neon dimension line separates the rows from the verdict.
    - Verdict: `Incorrect`
    - Note: `The saved value differs from the claim. Iris pauses the run. Check which mode the file should contain before retrying.`

## Section 4 — Iris surfaces

- Background: warm paper `#F4F0E6`.
- Heading: `Iris surfaces`
- The same run (mode.txt) shown in both surfaces side by side at desktop width, stacked on a narrow screen — a comparison slip. The difference between the surfaces is visible, not described.
  - **Consumer app** (left):
    - Heading: `Consumer app`
    - Note: `Build-order item 1. The packaged app opens in a native window without a console. Public screenshots, demos, and posts use this surface.`
    - A window card:
      - Header: `Iris`
      - Body: a run table with two columns, `Run` and `Verdict`, one row: `Saved review in mode.txt. The file contains draft.` — `Incorrect`, with `Run paused` below the verdict.
  - **Dev panel** (right):
    - Heading: `Dev panel`
    - Note: `Build-order item 2. The engineer can inspect the full run table, journal, Verify card, and run details.`
    - A window card:
      - Header: `Iris · Dev panel`
      - Body: a run table with three columns, `Claim`, `Journal and read-back`, `Verdict`, one row: `Saved review in mode.txt.` — `mode.txt contains draft.` — `Incorrect`
      - A link below the table: `Journal, Verify card, and code for mode.txt` — points to the mode.txt review above (an in-page anchor).
  - A bare neon dimension line separates the comparison from the shared line below.
  - Shared line: `Both surfaces use the same proxy, journal, and Verify checks.`
- Verdict key, below the comparison:
  - Three definitions side by side at desktop width, stacked on a narrow screen:
    - `Correct` — `The evidence matches the claim.`
    - `Incorrect` — `The evidence contradicts the claim.`
    - `Unverified` — `There is too little evidence to decide.`

## Section 5 — The blueprint

- Background: warm paper `#F4F0E6`.
- Heading: `Blueprint`
- Two blocks side by side at desktop width, stacked on a narrow screen:
  - **Workflow**
    - Heading: `Workflow`
    - Intro paragraph: `The engineer and agents follow these steps in order. Each task supplies the details. A check at each step can stop the work and send it back.`
    - Five steps, numbered, in a vertical list with a brass left border running down the list:
      1. **Plan** — gate: `Stop if the human has yet to approve the plan.`
      2. **Spec** — no gate
      3. **Test** — gate: `Stop if the human has yet to approve the test.`
      4. **Implement** — no gate
      5. **Review** — gate: `Stop if a test falsifies the change's claim.`
  - **Checks**
    - Heading: `Checks`
    - Intro paragraph: `Give each rule a name and a condition that can fail.`
    - Two ruled rows:
      - **Prescriptive prompt** — `Check for an exact match to the required words.`
      - **Proscriptive prompt** — `Check whether the banned item appears.`
    - L5 box, with an oxide-red left border:
      - Heading: `L5`
      - Body: `The human decides whether to merge, send, or publish. The machine assists.`

## Section 6 — Footer

- Background: warm paper `#F4F0E6`.
- One quiet line: the site name `The Athanor` and the section links `Drafting Table · Iris · Mars · Asclepius · IDE · Notebook · Methods`.
- The separators between the links are plain `·` text, not wrapped in span elements.
- The site name links to the front page (`index.html`). The section links point to their pages (`index.html`, `iris.html`, `mars.html`, `asclepius.html`, `ide.html`, `notebook.html`, `methods.html`); `notebook.html` and `methods.html` are not yet built, so those links point to their intended paths and will resolve when the pages exist.

## Links — rules

- Every underlined reference that looks like a link must go to a real destination. A link that looks clickable but does nothing is a defect.
- The masthead and footer links point to the site's pages, as listed in sections 1 and 6. The Notebook and Methods pages are not yet built; their links point to their intended paths (`notebook.html`, `methods.html`) and will resolve when those pages are built. Do not remove these links or replace them with inert placeholders.
- The `mode.txt` link in the run table points to the mode.txt review in section 3 (an in-page anchor). The `Journal, Verify card, and code for mode.txt` link in the dev panel window points to the same review (an in-page anchor).
- Do not add links to destinations not named in this spec.

## Content rules

- Professional only. No personal details, no real name anywhere on the site, no religious or spiritual content.
- No grant material. BlueDot Rapid, Lightcone, Catalyst, and EA Funds are not site content — no grant detail, no funding numbers, no application status.
- The runs, the file, and the verdicts are illustrative where marked. The mode.txt example is an illustrative example, not a verified case.
- The workflow is five steps: plan, spec, test, implement, review. Not seven — the seven steps belong to the plan chest page, not the IDE page.
- Mythical feel comes from materials and spatial language only: house, threshold, workshop, observatory, archive, ledger, witness, instrument, forge, chamber, journal, specimen, mechanism, drafting table, worktable, workbench, proving ground, brass, copper, dark wood, dark metal, neon measurement lines. Do NOT use runes, halos, temples, occult geometry, divine figures, tarot aesthetics, astronomical mysticism, or faux-medieval typography.
- Artifacts are the trust signals, not personalities: timestamps, revision identifiers, example journals, method names, release numbers, citations, definitions, known limitations, links outward. No founder-profile trust signals.
- Mockup scaffolding stays out of the final page. The mockups used no scaffolding labels, and the final page keeps it that way — the table is structure and materials, never announced in copy. No labels that describe the page's own design.

## Out of scope

- This spec covers the IDE page only. No other pages. The site architecture (every page a worktable, progressively more detailed) and the steam/cyberpunk lens are defined here so the later pages follow the same shape — each later page gets its own spec, same flow.
- No website code beyond the IDE page. No commit or push of the live site is part of this spec; the implementation step decides that.
