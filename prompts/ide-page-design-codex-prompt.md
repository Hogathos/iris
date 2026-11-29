# The Athanor — IDE Page Design Directions — Codex Prompt

## Challenge the frame

Before you start, if a simpler or sturdier way to do this exists, say so once, up front: "Are you sure you want X? Y is simpler because Z." Then do what is asked. Challenge the frame, not just the details.

## Task

Generate THREE distinct design directions for the IDE page of The Athanor website. This is a design run, not an implementation run. You are exploring how the page could look and read, not building the final page. The final page comes later, from a prescriptive spec, after Charles picks and combines.

Read the source material in full first: `prompts/ide-page-source.md` (saved alongside this prompt). It tells you what the IDE page is, what the page must convey, and the site's visual system. Read the front page (`website/the-athanor/index.html`), the Iris page (`website/the-athanor/iris.html`), the Mars page (`website/the-athanor/mars.html`), and the Asclepius page (`website/the-athanor/asclepius.html`) to see the visual system in use. Match their palette, type, and materials exactly.

## What the three directions are

Three different ways to present the IDE page, each as its own viewable HTML mockup. Each direction should be a complete page in miniature — masthead, the IDE content, footer — not a fragment. The three directions should differ in structure and emphasis, not just in color. For example, one might lead with the run table as the specimen, one might lead with the two surfaces (consumer app vs. dev panel) as a side-by-side comparison, one might lead with the blueprint (seven steps, gates, L5) as the plan laid out on the table. Those are examples, not assignments — find three directions that are genuinely different from each other.

Each direction must:

- Use the site's visual system exactly: charcoal `#242724`, warm paper `#F4F0E6`, oxide red `#803F31`, muted pine `#345746`, burnt copper `#D5A780`, brass `#B08D57`, neon measurement line `#2DE1C2` (measurement lines only). Source Serif 4 for reading text, IBM Plex Mono for values, timestamps, and captions. Brass nameplate, ruler strip, paper slips, bare neon dimension lines (no dark strip behind them), dot grid behind the specimen area only.
- Be a worktable, like every page on the site. The IDE page is the software engineer's worktable — code, review, and the tools to work them, laid out where you can reach them. The front page was the drafting table (the overview). This page is the actual work: the plans laid out, the tools in hand, the checks within reach. Show that in the structure, not in a label.
- Convey what the IDE page is (the worktable where the engineer works — the run table, the journal, the Verify card, the code, and the blueprint), the two surfaces (consumer app vs. dev panel), and the substance of the page (what sits on the worktable, the blueprint on the table).
- Keep the navigation: Drafting Table, Iris, Mars, Asclepius, IDE, Notebook, Methods. The IDE page's own tab and placement are part of the design — put it where it belongs and say why.
- No hero headline, no gradient, no feature cards, no logo strip, no testimonial carousel, no call-to-action, nothing animated.
- No scaffolding labels. The mockups keep the table as structure and materials but do not announce the metaphor in copy — no "ON THE TABLE" labels, no "SCRATCH PAPER" tags, no labels that describe the page's own design.
- No grant material. No BlueDot, Lightcone, Catalyst, or EA content, no funding numbers, no application status. The site is professional-only.

## Output

Write three HTML files, one per direction, in a new directory in this repo workspace:

- `website/the-athanor/ide-directions/direction-1.html`
- `website/the-athanor/ide-directions/direction-2.html`
- `website/the-athanor/ide-directions/direction-3.html`

Each file is a self-contained mockup — it opens in a browser and reads as a page. Name each direction with a short plain name (two or three words) and put that name in the file as a comment at the top, not as visible copy on the page. After the three files, write a short note (in your reply, not in a file) saying, for each direction: its name, what it leads with, and what it is best at showing.

## Rules

Reasoning effort: medium

Read the source material in full before writing anything. The source is the check for content: the page must convey what the IDE page is, the two surfaces, and the substance. If a detail is not in the source, do not invent it — leave it out or mark it as a placeholder in your reply, not in the page.

Write the three mockup files to `website/the-athanor/ide-directions/` in this repo workspace. Do NOT write into the website workspace outside this repo — it is outside this workspace and you cannot reach it. The mockups live here; they get copied to the site workspace later.

Do not touch the live site. Do not deploy anything.

Do not commit or push anything. Leave the files uncommitted.

Do not modify `website/the-athanor/index.html`, `website/the-athanor/iris.html`, `website/the-athanor/mars.html`, or `website/the-athanor/asclepius.html`.

Every link that looks like a link must go to a real destination. The Notebook and Methods pages are not yet built; their links point to their intended paths (`notebook.html`, `methods.html`) and will resolve when those pages exist. Do not remove these links or replace them with inert placeholders. A link that looks clickable but does nothing is a defect.

The IDE content, the two surfaces, and the blueprint are as the source states them.
