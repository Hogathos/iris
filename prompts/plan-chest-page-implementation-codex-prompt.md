# The Athanor — Plan Chest Page Implementation — Codex Prompt

## Challenge the frame

Before you start, if a simpler or sturdier way to do this exists, say so once, up front: "Are you sure you want X? Y is simpler because Z." Then do what is asked. Challenge the frame, not just the details.

## Task

Implement the Plan Chest page for The Athanor website from the prescriptive spec in `prompts/plan-chest-page-prescriptive-spec.md` (saved alongside this prompt — read it in full before you start).

This is an **implementation run**. You are building the Plan Chest page, not designing it. The spec pins exact words, layout, and behavior. Implement exactly as written. No design choices are left open. If a detail is not in the spec, stop and say so — do not invent it.

## Starting point

The front page already exists at `website/the-athanor/index.html` in this repo (committed, v4). The Iris page exists at `website/the-athanor/iris.html` (committed). The Mars page exists at `website/the-athanor/mars.html` (committed). The Asclepius page exists at `website/the-athanor/asclepius.html` (committed, the real Asclepius page — the earlier IDE duplicate was fixed). The IDE page exists at `website/the-athanor/ide.html` (committed). The Notebook page exists at `website/the-athanor/notebook.html` (committed). The Methods page exists at `website/the-athanor/methods.html` (committed). The Plan Chest page is a NEW page in the same site directory: write it to `website/the-athanor/plan-chest.html`.

Match the earlier pages' visual system exactly — the same CSS variables and values (charcoal `#242724`, warm paper `#F4F0E6`, oxide red `#803F31`, muted pine `#345746`, burnt copper `#D5A780`, brass `#B08D57`, neon measurement line `#2DE1C2`), the same type (Source Serif 4 for reading text, IBM Plex Mono for values, timestamps, and captions), the same materials (brass nameplate, ruler strip, paper slips, bare neon dimension lines, dot grid behind the specimen area only). Reuse the earlier pages' patterns where the spec allows. Do NOT restyle the front page, the Iris page, the Mars page, the Asclepius page, the IDE page, the Notebook page, or the Methods page. Do NOT modify `index.html`, `iris.html`, `mars.html`, `asclepius.html`, `ide.html`, `notebook.html`, or `methods.html`.

## What the site is

The Athanor is a professional website for a software product. The front page is the drafting table (research-first overview). The Iris page is the verification bench — it opens up the instrument itself. The Mars page is the proving ground — the harness that tests Iris itself. The Asclepius page is the surgery table — agentic repair for a sick model. The IDE page is the software engineer's worktable — the run table, the journal, the Verify card, the code, and the blueprint, all within reach. The Notebook page is the research logbook — the log behind the pages, dated entries in the order the research happened, each naming the pages it informs. The Methods page is the reference shelf — the method behind the whole site: how a claim is checked, what the verdicts mean, and the rules the work is done by. The Plan Chest page is the flat-file cabinet — the blueprint behind the whole site: the seven steps, the gates, and the checks, kept on file. The site is currently placeholder text (lorem ipsum) on Cloudflare Pages. This is the Plan Chest page only — no other pages.

## Approved details

Decided details the spec leaves open, now settled — use these exactly:

- **Site name.** The site is `The Athanor`. The front page tab in the navigation is `Drafting Table`, linking to `index.html`. The navigation reads, in order: `Drafting Table`, `Iris`, `Mars`, `Asclepius`, `IDE`, `Notebook`, `Methods`, `Plan Chest`.
- **The combination.** This page fuses all three design directions: Direction 1's drawers lead as the specimen (a cabinet of seven drawers, first open, each holding its check), Direction 2's numbered chain with check stamps for the seven steps in the reference section, beside the L1–L5 autonomy ladder, and Direction 3's Two Tongues section as the through-line (human words on one side, machine checks on the other, with the record counts).
- **The drawers.** Seven `details`/`summary` drawers, one per step, numbered `01`–`07`. The first drawer (Station first) starts open; the rest start closed. Each drawer holds its named check with its fail condition. Drawers open and close by click and by keyboard.
- **The checks.** Every check is a named condition that can fail, never a question. The check names are `station-first`, `plan-gate`, `spec`, `test-first`, `implement`, `review-pass`, `ledger`. The exact fail text is in the spec — use it word for word, in the drawers and again in the numbered chain.
- **The numbered chain.** Steps `01`–`07` in order down the page, each with its heading, its plain-words description, and its check, beside the "Autonomy (L1 to L5)" box on desktop, stacked on phones.
- **The glosses.** The word "dharma" is glossed once, in step 1: "the rules, decisions, and checks on file". "The Machine Scroll" is glossed once, in the machine-checks paragraph: "the database where the same blueprint is kept as structured records". No other gloss of either term anywhere on the page.
- **No workflow drawing.** Do not use the sentence "The workflow drawing ties each instruction to the check that goes with it" anywhere on this page. There is no workflow drawing on this page.
- **The record counts.** Decisions `65`, Requirements `70`, Checks `70` — in the machine-checks column of The Two Tongues.
- **The intro.** The intro reads `The blueprint behind The Athanor. The seven steps, the gates, and the checks — kept on file.` — keep it exactly.
- **Footer separators.** The separators between the footer links are plain `·` text, not wrapped in span elements.
- **No scaffolding labels.** The final page keeps the table as structure and materials but does not announce the metaphor — no `ON THE TABLE` labels, no `SCRATCH PAPER` tags, no labels that describe the page's own design.
- **No grant material.** BlueDot Rapid, Lightcone, Catalyst, and EA Funds are not site content. Do not add any grant detail, funding numbers, or application status.
- **No Voyager imagery.** No picture of Voyager, no Golden Record image, nothing presented as a presentation.

## Rules

- Reasoning effort: medium
- Read the prescriptive spec in full before writing any code. The spec is the check: after building, verify the page against it — sections in the specified order, exact copy, exact colors and type, links to the intended page files, no hero headline, no gradient, no feature cards, no logo strip, no testimonial carousel, no call-to-action, nothing animated.
- Write the Plan Chest page file to `website/the-athanor/plan-chest.html` in this repo workspace. Do NOT write into the agentia-mechanici website workspace — it is outside this workspace and you cannot reach it. The implementation lives here; it gets copied to the site workspace later.
- Do not touch the live site. Do not deploy anything.
- Do not commit or push anything. Leave the files uncommitted.
- Do not modify `website/the-athanor/index.html`, `website/the-athanor/iris.html`, `website/the-athanor/mars.html`, `website/the-athanor/asclepius.html`, `website/the-athanor/ide.html`, `website/the-athanor/notebook.html`, or `website/the-athanor/methods.html`.
- Every link that looks like a link must go to a real destination, as the spec lists. All eight pages exist or are being built in this directory; every link target is its intended path. Do not remove any link or replace it with an inert placeholder. A link that looks clickable but does nothing is a defect.
- All links are sibling-relative. No `../` links anywhere on this page.
