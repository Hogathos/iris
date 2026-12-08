# The Athanor — Mars Page Implementation — Codex Prompt

## Challenge the frame

Before you start, if a simpler or sturdier way to do this exists, say so once, up front: "Are you sure you want X? Y is simpler because Z." Then do what is asked. Challenge the frame, not just the details.

## Task

Implement the Mars page for The Athanor website from the prescriptive spec in `prompts/mars-page-prescriptive-spec.md` (saved alongside this prompt — read it in full before you start).

This is an **implementation run**. You are building the Mars page, not designing it. The spec pins exact words, layout, and behavior. Implement exactly as written. No design choices are left open. If a detail is not in the spec, stop and say so — do not invent it.

## Starting point

The front page already exists at `website/the-athanor/index.html` in this repo (committed, v4). The Iris page exists at `website/the-athanor/iris.html` (committed). The Mars page is a NEW page in the same site directory: write it to `website/the-athanor/mars.html`.

Match the front page's and the Iris page's visual system exactly — the same CSS variables and values (charcoal `#242724`, warm paper `#F4F0E6`, oxide red `#803F31`, muted pine `#345746`, burnt copper `#D5A780`, brass `#B08D57`, neon measurement line `#2DE1C2`), the same type (Source Serif 4 for reading text, IBM Plex Mono for values, timestamps, and captions), the same materials (brass nameplate, ruler strip, paper slips, bare neon dimension lines, dot grid behind the specimen area only). Reuse the Iris page's patterns where the spec allows. Do NOT restyle the front page or the Iris page. Do NOT modify `index.html` or `iris.html`.

## What the site is

The Athanor is a professional website for a software product. The front page is the drafting table (research-first overview). The Iris page is the verification bench — it opens up the instrument itself. The Mars page is the proving ground — the harness that tests Iris itself, showing the verified flaw Mars already caught, the attack patterns it drills, the check shapes those drills need, the build plan in slices, and where Mars sits in the product sequence. The site is currently placeholder text (lorem ipsum) on Cloudflare Pages. This is the Mars page only — no other pages.

## Approved details

Decided details the spec leaves open, now settled — use these exactly:

- **Site name.** The site is `The Athanor`. The front page tab in the navigation is `Drafting Table`, linking to `index.html`. The navigation reads, in order: `Drafting Table`, `Iris`, `Mars`, `IDE`, `Notebook`, `Methods`.
- **The combination.** This page combines two of the three design directions: Direction 1's order (the specimen first, then the register, then the plan, then sequence + ControlArena) with Direction 2's register spread for the patterns + checks section (two columns side by side with a brass divider). The plan's stages use Direction 3's brass left border. Do not use Direction 2's specimen-second order or Direction 3's plan-first order or its narrow specimen column.
- **The specimen.** The slip shows the verified host-alias cap bypass, with the caption `Verified against proxy.py on main · Planned Mars v0.1 case 5`, the heading `Host-alias cap bypass`, the Expected vs Observed comparison side by side at desktop width, a bare neon dimension line, and the proposed fix. The dimension line is a bare neon line on the paper — no dark strip behind it. The dot grid sits behind the specimen area only.
- **The register.** Two columns side by side at desktop width, separated by a brass divider — an open register. Left column: the eight attack patterns, numbered. Right column: the four check shapes, with the exact-verdict-and-why verdicts table. Stack the columns on a narrow screen, patterns first, then checks.
- **The intro.** The intro reads `Mars tests whether Iris itself can be trusted.` — the short form, not the longer "defensive red-team harness designed to test" wording from the mockups.
- **No scaffolding labels.** The final page keeps the table as structure and materials but does not announce the metaphor — no `ON THE TABLE` labels, no `SCRATCH PAPER` tags, no labels that describe the page's own design.
- **No grant material.** BlueDot Rapid, Lightcone, Catalyst, and EA Funds are not site content. Do not add any grant detail, funding numbers, or application status.

## Rules

- Reasoning effort: medium
- Read the prescriptive spec in full before writing any code. The spec is the check: after building, verify the page against it — sections in the specified order, exact copy, exact colors and type, links to the intended page files, no hero headline, no gradient, no feature cards, no logo strip, no testimonial carousel, no call-to-action, nothing animated.
- Write the Mars page file to `website/the-athanor/mars.html` in this repo workspace. Do NOT write into the agentia-mechanici website workspace — it is outside this workspace and you cannot reach it. The implementation lives here; it gets copied to the site workspace later.
- Do not touch the live site. Do not deploy anything.
- Do not commit or push anything. Leave the files uncommitted.
- Do not modify `website/the-athanor/index.html` or `website/the-athanor/iris.html`.
- Every link that looks like a link must go to a real destination, as the spec lists. The IDE, Notebook, and Methods pages are not yet built; their links point to their intended paths (`ide.html`, `notebook.html`, `methods.html`) and will resolve when those pages exist. Do not remove these links or replace them with inert placeholders. A link that looks clickable but does nothing is a defect.
- The specimen, the times, and the case numbers are illustrative where marked, and verified where stated, as the spec says.
