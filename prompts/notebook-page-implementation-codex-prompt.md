# The Athanor — Notebook Page Implementation — Codex Prompt

## Challenge the frame

Before you start, if a simpler or sturdier way to do this exists, say so once, up front: "Are you sure you want X? Y is simpler because Z." Then do what is asked. Challenge the frame, not just the details.

## Task

Implement the Notebook page for The Athanor website from the prescriptive spec in `prompts/notebook-page-prescriptive-spec.md` (saved alongside this prompt — read it in full before you start).

This is an **implementation run**. You are building the Notebook page, not designing it. The spec pins exact words, layout, and behavior. Implement exactly as written. No design choices are left open. If a detail is not in the spec, stop and say so — do not invent it.

## Starting point

The front page already exists at `website/the-athanor/index.html` in this repo (committed, v4). The Iris page exists at `website/the-athanor/iris.html` (committed). The Mars page exists at `website/the-athanor/mars.html` (committed). The Asclepius page exists at `website/the-athanor/asclepius.html` (committed, the real Asclepius page — the earlier IDE duplicate was fixed). The IDE page exists at `website/the-athanor/ide.html` (committed). The Notebook page is a NEW page in the same site directory: write it to `website/the-athanor/notebook.html`.

Match the earlier pages' visual system exactly — the same CSS variables and values (charcoal `#242724`, warm paper `#F4F0E6`, oxide red `#803F31`, muted pine `#345746`, burnt copper `#D5A780`, brass `#B08D57`, neon measurement line `#2DE1C2`), the same type (Source Serif 4 for reading text, IBM Plex Mono for values, timestamps, and captions), the same materials (brass nameplate, ruler strip, paper slips, bare neon dimension lines, dot grid behind the specimen area only). Reuse the earlier pages' patterns where the spec allows. Do NOT restyle the front page, the Iris page, the Mars page, the Asclepius page, or the IDE page. Do NOT modify `index.html`, `iris.html`, `mars.html`, `asclepius.html`, or `ide.html`.

## What the site is

The Athanor is a professional website for a software product. The front page is the drafting table (research-first overview). The Iris page is the verification bench — it opens up the instrument itself. The Mars page is the proving ground — the harness that tests Iris itself. The Asclepius page is the surgery table — agentic repair for a sick model. The IDE page is the software engineer's worktable — the run table, the journal, the Verify card, the code, and the blueprint, all within reach. The Notebook page is the research logbook — the log behind the pages, dated entries in the order the research happened, each naming the pages it informs. The site is currently placeholder text (lorem ipsum) on Cloudflare Pages. This is the Notebook page only — no other pages.

## Approved details

Decided details the spec leaves open, now settled — use these exactly:

- **Site name.** The site is `The Athanor`. The front page tab in the navigation is `Drafting Table`, linking to `index.html`. The navigation reads, in order: `Drafting Table`, `Iris`, `Mars`, `Asclepius`, `IDE`, `Notebook`, `Methods`.
- **The combination.** This page fuses all three design directions: Direction 1's chronological ledger (date in the left margin, entries in the order the research happened) as the spine, Direction 2's "Research by page" index as a slip at the top (jump links from each page to its entries), and Direction 3's side-by-side treatment inside the Mars and Asclepius ledger entries (the two stages / two runs side by side on desktop, stacked on phones).
- **The ledger order.** Chronological: Qwenx86 (26 Nov 2026) → The Machine Scroll (28 Nov 2026) → Mars research (29 Nov 2026) → Asclepius research (29 Nov 2026) → Sentinel (29 Nov 2026). Every entry is dated. No empty date margin.
- **The page index.** The "Research by page" slip sits at the top of the specimen area, above the ledger. It maps Iris → Sentinel; Mars → Mars research, Sentinel, Qwenx86; Asclepius → Asclepius research, Sentinel, Qwenx86; IDE → The Machine Scroll; Plan Chest → The Machine Scroll. Each entry name is a jump link to that entry in the ledger.
- **The side-by-side stages and runs.** The Mars entry shows Stage 1 and Stage 2 side by side on desktop, stacked on phones. The Asclepius entry shows Run 1 and Run 2 side by side on desktop, stacked on phones.
- **The Shin credit line.** The Sentinel entry ends with a credit line, immediately after its Feeds line, in the same annotation/mono style: `By Shin — Sentinel · lookatmyquant.com · GitHub` — Sentinel links to `https://lookatmyquant.com/sentinel/`, lookatmyquant.com links to `https://lookatmyquant.com`, GitHub links to `https://github.com/ShinMegamiBoson`. All three links sit together in this one line, at the end of the Sentinel entry. No other entry carries a credit line.
- **The intro.** The intro reads `The research log behind The Athanor. Each entry records a finding and names the pages it informs.` — keep it exactly.
- **Footer separators.** The separators between the footer links are plain `·` text, not wrapped in span elements. The Feeds lines also use plain `·` text between links.
- **No scaffolding labels.** The final page keeps the table as structure and materials but does not announce the metaphor — no `ON THE TABLE` labels, no `SCRATCH PAPER` tags, no labels that describe the page's own design.
- **No grant material.** BlueDot Rapid, Lightcone, Catalyst, and EA Funds are not site content. Do not add any grant detail, funding numbers, or application status.

## Rules

- Reasoning effort: medium
- Read the prescriptive spec in full before writing any code. The spec is the check: after building, verify the page against it — sections in the specified order, exact copy, exact colors and type, links to the intended page files, no hero headline, no gradient, no feature cards, no logo strip, no testimonial carousel, no call-to-action, nothing animated.
- Write the Notebook page file to `website/the-athanor/notebook.html` in this repo workspace. Do NOT write into the agentia-mechanici website workspace — it is outside this workspace and you cannot reach it. The implementation lives here; it gets copied to the site workspace later.
- Do not touch the live site. Do not deploy anything.
- Do not commit or push anything. Leave the files uncommitted.
- Do not modify `website/the-athanor/index.html`, `website/the-athanor/iris.html`, `website/the-athanor/mars.html`, `website/the-athanor/asclepius.html`, or `website/the-athanor/ide.html`.
- Every link that looks like a link must go to a real destination, as the spec lists. The Methods and Plan Chest pages are not yet built; their links point to their intended paths (`methods.html`, `plan-chest.html`) and will resolve when those pages exist. Do not remove these links or replace them with inert placeholders. A link that looks clickable but does nothing is a defect.
- The entries are summaries of real research, as the spec says. The Notebook page is not the full reports — it gives each entry a date, a title, a short summary, and the page it feeds.
