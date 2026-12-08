# The Athanor — Methods Page Implementation — Codex Prompt

## Challenge the frame

Before you start, if a simpler or sturdier way to do this exists, say so once, up front: "Are you sure you want X? Y is simpler because Z." Then do what is asked. Challenge the frame, not just the details.

## Task

Implement the Methods page for The Athanor website from the prescriptive spec in `prompts/methods-page-prescriptive-spec.md` (saved alongside this prompt — read it in full before you start).

This is an **implementation run**. You are building the Methods page, not designing it. The spec pins exact words, layout, and behavior. Implement exactly as written. No design choices are left open. If a detail is not in the spec, stop and say so — do not invent it.

## Starting point

The front page already exists at `website/the-athanor/index.html` in this repo (committed, v4). The Iris page exists at `website/the-athanor/iris.html` (committed). The Mars page exists at `website/the-athanor/mars.html` (committed). The Asclepius page exists at `website/the-athanor/asclepius.html` (committed, the real Asclepius page — the earlier IDE duplicate was fixed). The IDE page exists at `website/the-athanor/ide.html` (committed). The Notebook page exists at `website/the-athanor/notebook.html` (committed). The Methods page is a NEW page in the same site directory: write it to `website/the-athanor/methods.html`.

Match the earlier pages' visual system exactly — the same CSS variables and values (charcoal `#242724`, warm paper `#F4F0E6`, oxide red `#803F31`, muted pine `#345746`, burnt copper `#D5A780`, brass `#B08D57`, neon measurement line `#2DE1C2`), the same type (Source Serif 4 for reading text, IBM Plex Mono for values, timestamps, and captions), the same materials (brass nameplate, ruler strip, paper slips, bare neon dimension lines, dot grid behind the specimen area only). Reuse the earlier pages' patterns where the spec allows. Do NOT restyle the front page, the Iris page, the Mars page, the Asclepius page, the IDE page, or the Notebook page. Do NOT modify `index.html`, `iris.html`, `mars.html`, `asclepius.html`, `ide.html`, or `notebook.html`.

## What the site is

The Athanor is a professional website for a software product. The front page is the drafting table (research-first overview). The Iris page is the verification bench — it opens up the instrument itself. The Mars page is the proving ground — the harness that tests Iris itself. The Asclepius page is the surgery table — agentic repair for a sick model. The IDE page is the software engineer's worktable — the run table, the journal, the Verify card, the code, and the blueprint, all within reach. The Notebook page is the research logbook — the log behind the pages, dated entries in the order the research happened, each naming the pages it informs. The Methods page is the reference shelf — the method behind the whole site: how a claim is checked, what the verdicts mean, and the rules the work is done by. The site is currently placeholder text (lorem ipsum) on Cloudflare Pages. This is the Methods page only — no other pages.

## Approved details

Decided details the spec leaves open, now settled — use these exactly:

- **Site name.** The site is `The Athanor`. The front page tab in the navigation is `Drafting Table`, linking to `index.html`. The navigation reads, in order: `Drafting Table`, `Iris`, `Mars`, `Asclepius`, `IDE`, `Notebook`, `Methods`.
- **The combination.** This page fuses all three design directions: Direction 1's order as the spine (the verification loop as the specimen slip, then the verdicts + Verify card, then the working rules shelf, then related pages), Direction 2's verdicts spread (the three verdicts side by side in columns on desktop, each with its consequence), and Direction 3's labeled-rows shelf for the working rules. The loop is the specimen because the method is the loop; the rules are the reference shelf.
- **The loop specimen.** The four steps sit in a row on desktop, stacked on phones: 01 Claim, 02 Journal, 03 Read-back, 04 Verdict, with the three notes under them. The fixed wording is final: "Before the call, Iris records what the agent is about to do." / "Iris independently checks the file, database row, or network call that the claim is about." / "The verdict rests on evidence outside the claim."
- **The verdicts spread.** Correct (pine), Incorrect (oxide), Unverified (brass) sit side by side in three columns on desktop, stacked on phones, each with its outcome line. The notes under them use the fixed wording: "The agent saying so is not enough to show what happened on a remote service."
- **The Verify card.** Labelled "Illustrative example". The stamp reads "Incorrect". The card fields are Claim, Read-back, Verdict, Why, Next step, exactly as the spec lists.
- **The Plan Chest line.** The related-pages entry reads "The blueprint on file, with seven steps, gates, and checks." — no "L5 ladder" mention. Do not use the term "L5" anywhere on this page.
- **The intro.** The intro reads `The method behind The Athanor. How a claim is checked, what the verdicts mean, and the rules the work is done by.` — keep it exactly.
- **Footer separators.** The separators between the footer links are plain `·` text, not wrapped in span elements.
- **No scaffolding labels.** The final page keeps the table as structure and materials but does not announce the metaphor — no `ON THE TABLE` labels, no `SCRATCH PAPER` tags, no labels that describe the page's own design.
- **No grant material.** BlueDot Rapid, Lightcone, Catalyst, and EA Funds are not site content. Do not add any grant detail, funding numbers, or application status.

## Rules

- Reasoning effort: medium
- Read the prescriptive spec in full before writing any code. The spec is the check: after building, verify the page against it — sections in the specified order, exact copy, exact colors and type, links to the intended page files, no hero headline, no gradient, no feature cards, no logo strip, no testimonial carousel, no call-to-action, nothing animated.
- Write the Methods page file to `website/the-athanor/methods.html` in this repo workspace. Do NOT write into the agentia-mechanici website workspace — it is outside this workspace and you cannot reach it. The implementation lives here; it gets copied to the site workspace later.
- Do not touch the live site. Do not deploy anything.
- Do not commit or push anything. Leave the files uncommitted.
- Do not modify `website/the-athanor/index.html`, `website/the-athanor/iris.html`, `website/the-athanor/mars.html`, `website/the-athanor/asclepius.html`, `website/the-athanor/ide.html`, or `website/the-athanor/notebook.html`.
- Every link that looks like a link must go to a real destination, as the spec lists. The Plan Chest page is not yet built; its link points to its intended path (`plan-chest.html`) and will resolve when that page exists. Do not remove this link or replace it with an inert placeholder. A link that looks clickable but does nothing is a defect.
- All links are sibling-relative. No `../` links anywhere on this page.
