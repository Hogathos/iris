# The Athanor — Asclepius Page Implementation — Codex Prompt

## Challenge the frame

Before you start, if a simpler or sturdier way to do this exists, say so once, up front: "Are you sure you want X? Y is simpler because Z." Then do what is asked. Challenge the frame, not just the details.

## Task

Implement the Asclepius page for The Athanor website from the prescriptive spec in `prompts/asclepius-page-prescriptive-spec.md` (saved alongside this prompt — read it in full before you start).

This is an **implementation run**. You are building the Asclepius page, not designing it. The spec pins exact words, layout, and behavior. Implement exactly as written. No design choices are left open. If a detail is not in the spec, stop and say so — do not invent it.

## Starting point

The front page already exists at `website/the-athanor/index.html` in this repo (committed, v4). The Iris page exists at `website/the-athanor/iris.html` (committed). The Mars page exists at `website/the-athanor/mars.html` (committed). The Asclepius page is a NEW page in the same site directory: write it to `website/the-athanor/asclepius.html`.

Match the front page's, the Iris page's, and the Mars page's visual system exactly — the same CSS variables and values (charcoal `#242724`, warm paper `#F4F0E6`, oxide red `#803F31`, muted pine `#345746`, burnt copper `#D5A780`, brass `#B08D57`, neon measurement line `#2DE1C2`), the same type (Source Serif 4 for reading text, IBM Plex Mono for values, timestamps, and captions), the same materials (brass nameplate, ruler strip, paper slips, bare neon dimension lines, dot grid behind the specimen area only). Reuse the Mars page's patterns where the spec allows. Do NOT restyle the front page, the Iris page, or the Mars page. Do NOT modify `index.html`, `iris.html`, or `mars.html`.

## What the site is

The Athanor is a professional website for a software product. The front page is the drafting table (research-first overview). The Iris page is the verification bench — it opens up the instrument itself. The Mars page is the proving ground — the harness that tests Iris itself. The Asclepius page is the surgery table — agentic repair, fixing a hallucinating or "sick" model instead of just stopping it, showing the violin player as the specimen, the repair ladder, the verdicts that judge a repair, the Qwenx86 testbed, the limit on where to edit, the guardrails, and the diagnoser. The site is currently placeholder text (lorem ipsum) on Cloudflare Pages. This is the Asclepius page only — no other pages.

## Approved details

Decided details the spec leaves open, now settled — use these exactly:

- **Site name.** The site is `The Athanor`. The front page tab in the navigation is `Drafting Table`, linking to `index.html`. The navigation reads, in order: `Drafting Table`, `Iris`, `Mars`, `Asclepius`, `IDE`, `Notebook`, `Methods`.
- **The combination.** This page fuses all three design directions: Direction 1's order (the specimen first, then the evidence, then the treatment, then the verdicts and guardrails, then the diagnoser, then the research sequence) with Direction 2's stepped ladder for the repair ladder section (Radiation, Chemo, Surgery descending, each step lower than the last) and Direction 3's register spread for the verdicts and guardrails section (two columns side by side with a brass divider). Do not use Direction 2's ladder-first order or Direction 3's verdicts-first order or its narrow specimen column.
- **The specimen.** The slip shows the violin player, with the heading `The violin player`, the body about twilight sedation and the margin, the caption `Task execution continues through the candidate edit.`, and a bare neon dimension line under the slip. The Eureka loop sits beside the slip at desktop width. The dimension line is a bare neon line on the paper — no dark strip behind it. The dot grid sits behind the specimen area only.
- **The intro.** The intro reads `Asclepius is agentic repair: fixing a hallucinating or "sick" model instead of just stopping it.` — the source wording, not the directions' flat "Asclepius is a concept for agentic repair" rewrite.
- **No scaffolding labels.** The final page keeps the table as structure and materials but does not announce the metaphor — no `ON THE TABLE` labels, no `SCRATCH PAPER` tags, no `Research concept` status label, no labels that describe the page's own design.
- **No grant material.** BlueDot Rapid, Lightcone, Catalyst, and EA Funds are not site content. Do not add any grant detail, funding numbers, or application status.

## Rules

- Reasoning effort: medium
- Read the prescriptive spec in full before writing any code. The spec is the check: after building, verify the page against it — sections in the specified order, exact copy, exact colors and type, links to the intended page files, no hero headline, no gradient, no feature cards, no logo strip, no testimonial carousel, no call-to-action, nothing animated.
- Write the Asclepius page file to `website/the-athanor/asclepius.html` in this repo workspace. Do NOT write into the agentia-mechanici website workspace — it is outside this workspace and you cannot reach it. The implementation lives here; it gets copied to the site workspace later.
- Do not touch the live site. Do not deploy anything.
- Do not commit or push anything. Leave the files uncommitted.
- Do not modify `website/the-athanor/index.html`, `website/the-athanor/iris.html`, or `website/the-athanor/mars.html`.
- Every link that looks like a link must go to a real destination, as the spec lists. The IDE, Notebook, and Methods pages are not yet built; their links point to their intended paths (`ide.html`, `notebook.html`, `methods.html`) and will resolve when those pages exist. Do not remove these links or replace them with inert placeholders. A link that looks clickable but does nothing is a defect.
- The specimen, the times, and the case numbers are illustrative where marked, and verified where stated, as the spec says.
