# The Athanor — IDE Page Implementation — Codex Prompt

## Challenge the frame

Before you start, if a simpler or sturdier way to do this exists, say so once, up front: "Are you sure you want X? Y is simpler because Z." Then do what is asked. Challenge the frame, not just the details.

## Task

Implement the IDE page for The Athanor website from the prescriptive spec in `prompts/ide-page-prescriptive-spec.md` (saved alongside this prompt — read it in full before you start).

This is an **implementation run**. You are building the IDE page, not designing it. The spec pins exact words, layout, and behavior. Implement exactly as written. No design choices are left open. If a detail is not in the spec, stop and say so — do not invent it.

## Starting point

The front page already exists at `website/the-athanor/index.html` in this repo (committed, v4). The Iris page exists at `website/the-athanor/iris.html` (committed). The Mars page exists at `website/the-athanor/mars.html` (committed). The Asclepius page exists at `website/the-athanor/asclepius.html` (uncommitted, pending Charles's commit). The IDE page is a NEW page in the same site directory: write it to `website/the-athanor/ide.html`.

Match the front page's, the Iris page's, the Mars page's, and the Asclepius page's visual system exactly — the same CSS variables and values (charcoal `#242724`, warm paper `#F4F0E6`, oxide red `#803F31`, muted pine `#345746`, burnt copper `#D5A780`, brass `#B08D57`, neon measurement line `#2DE1C2`), the same type (Source Serif 4 for reading text, IBM Plex Mono for values, timestamps, and captions), the same materials (brass nameplate, ruler strip, paper slips, bare neon dimension lines, dot grid behind the specimen area only). Reuse the earlier pages' patterns where the spec allows. Do NOT restyle the front page, the Iris page, the Mars page, or the Asclepius page. Do NOT modify `index.html`, `iris.html`, `mars.html`, or `asclepius.html`.

## What the site is

The Athanor is a professional website for a software product. The front page is the drafting table (research-first overview). The Iris page is the verification bench — it opens up the instrument itself. The Mars page is the proving ground — the harness that tests Iris itself. The Asclepius page is the surgery table — agentic repair for a sick model. The IDE page is the software engineer's worktable — the run table, the journal, the Verify card, the code, and the blueprint, all within reach. The site is currently placeholder text (lorem ipsum) on Cloudflare Pages. This is the IDE page only — no other pages.

## Approved details

Decided details the spec leaves open, now settled — use these exactly:

- **Site name.** The site is `The Athanor`. The front page tab in the navigation is `Drafting Table`, linking to `index.html`. The navigation reads, in order: `Drafting Table`, `Iris`, `Mars`, `Asclepius`, `IDE`, `Notebook`, `Methods`.
- **The combination.** This page combines two of the three design directions: Direction 1's order (the run table specimen first, then the mode.txt review, then the surfaces, then the blueprint) with Direction 2's two-surfaces comparison for the surfaces section (the same mode.txt run shown in both windows side by side). Do not use Direction 3's blueprint-first order.
- **The specimen.** The slip shows the run table with three illustrative runs — Incorrect, Correct, Unverified — with the `mode.txt` in the first row's claim linking to the mode.txt review below. The dimension line under the run table is a bare neon line — no dark strip behind it. The dot grid sits behind the specimen area only.
- **The mode.txt review.** Three pieces side by side at desktop width: the code card (dark, `draft`, intended change `draft → review`), the journal slip (Before the call, Read-back), and the Verify card slip (Claim, Read-back, bare neon dimension line, verdict `Incorrect`, the plain-words note). Stack on a narrow screen.
- **The surfaces.** The same mode.txt run shown in both windows side by side at desktop width — consumer app on the left (native window, one run, `Incorrect`, `Run paused`), dev panel on the right (full run table, link to the mode.txt review). A bare neon dimension line separates the comparison from the shared line. The verdict key sits below.
- **The blueprint.** Five workflow steps (plan, spec, test, implement, review) with gates, in a vertical list with a brass left border. The checks as two ruled rows (prescriptive, proscriptive). The L5 box with an oxide-red left border. Five steps, not seven — the seven steps belong to the plan chest page.
- **The intro.** The intro reads `An IDE is a software engineer's worktable. Write, review, and run code beside the record of what the agent did. Iris watches tool calls, file writes, and network traffic, then checks the agent's claims against the journal and read-back.` — the worktable framing first, then the mechanism.
- **Footer separators.** The separators between the footer links are plain `·` text, not wrapped in span elements. Match the fixed Asclepius footer, not the span-wrapped separators in the design mockups.
- **No scaffolding labels.** The final page keeps the table as structure and materials but does not announce the metaphor — no `ON THE TABLE` labels, no `SCRATCH PAPER` tags, no labels that describe the page's own design.
- **No grant material.** BlueDot Rapid, Lightcone, Catalyst, and EA Funds are not site content. Do not add any grant detail, funding numbers, or application status.

## Rules

- Reasoning effort: medium
- Read the prescriptive spec in full before writing any code. The spec is the check: after building, verify the page against it — sections in the specified order, exact copy, exact colors and type, links to the intended page files, no hero headline, no gradient, no feature cards, no logo strip, no testimonial carousel, no call-to-action, nothing animated.
- Write the IDE page file to `website/the-athanor/ide.html` in this repo workspace. Do NOT write into the agentia-mechanici website workspace — it is outside this workspace and you cannot reach it. The implementation lives here; it gets copied to the site workspace later.
- Do not touch the live site. Do not deploy anything.
- Do not commit or push anything. Leave the files uncommitted.
- Do not modify `website/the-athanor/index.html`, `website/the-athanor/iris.html`, `website/the-athanor/mars.html`, or `website/the-athanor/asclepius.html`.
- Every link that looks like a link must go to a real destination, as the spec lists. The Notebook and Methods pages are not yet built; their links point to their intended paths (`notebook.html`, `methods.html`) and will resolve when those pages exist. Do not remove these links or replace them with inert placeholders. A link that looks clickable but does nothing is a defect.
- The runs, the file, and the verdicts are illustrative where marked, as the spec says. The mode.txt example is an illustrative example, not a verified case.
