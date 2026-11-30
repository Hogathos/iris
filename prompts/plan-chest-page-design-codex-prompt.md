# The Athanor — Plan Chest Page Design — Codex Prompt

## Challenge the frame

Before you start, if a simpler or sturdier way to do this exists, say so once, up front: "Are you sure you want X? Y is simpler because Z." Then do what is asked. Challenge the frame, not just the details.

## Task

Generate three design directions for the Plan Chest page of The Athanor website, from the source material in `prompts/plan-chest-page-source.md` (saved alongside this prompt — read it in full before you start).

This is a **design run**. You are generating directions, not implementing the page. Each direction is a complete HTML mockup in `website/the-athanor/plan-chest-directions/direction-1.html`, `direction-2.html`, and `direction-3.html`. The three directions should differ in what leads the page — the same content, arranged three different ways, so the choice between them is real.

## Starting point

The front page already exists at `website/the-athanor/index.html` in this repo (committed, v4). The Iris page exists at `website/the-athanor/iris.html` (committed). The Mars page exists at `website/the-athanor/mars.html` (committed). The Asclepius page exists at `website/the-athanor/asclepius.html` (committed). The IDE page exists at `website/the-athanor/ide.html` (committed). The Notebook page exists at `website/the-athanor/notebook.html` (committed). The Methods page exists at `website/the-athanor/methods.html` (committed). The Plan Chest page is a NEW page in the same site directory; these are mockups only, not the final page.

Match the earlier pages' visual system exactly — the same CSS variables and values (charcoal `#242724`, warm paper `#F4F0E6`, oxide red `#803F31`, muted pine `#345746`, burnt copper `#D5A780`, brass `#B08D57`, neon measurement line `#2DE1C2`), the same type (Source Serif 4 for reading text, IBM Plex Mono for values, timestamps, and captions), the same materials (brass nameplate, ruler strip, paper slips, bare neon dimension lines, dot grid behind the specimen area only). Reuse the earlier pages' patterns where they fit. Do NOT restyle any existing page. Do NOT modify `index.html`, `iris.html`, `mars.html`, `asclepius.html`, `ide.html`, `notebook.html`, or `methods.html`.

## What the site is

The Athanor is a professional website for a software product. The front page is the drafting table (research-first overview). The Iris page is the verification bench — it opens up the instrument itself. The Mars page is the proving ground — the harness that tests Iris itself. The Asclepius page is the surgery table — agentic repair for a sick model. The IDE page is the software engineer's worktable — the run table, the journal, the Verify card, the code, and the blueprint, all within reach. The Notebook page is the research logbook — the log behind the pages. The Methods page is the reference shelf — the method the work is done by, laid out as reference. The Plan Chest page is the flat-file cabinet — the blueprint the work is done by, kept on file. The site is currently placeholder text (lorem ipsum) on Cloudflare Pages. These are mockups only — no other pages.

## The three directions

Give each direction a name and a distinct lead. Three suggestions — use them, or better ones if you have them:

- **Direction 1 — "The Drawers."** Leads with the chest itself: seven drawers, one per step, each drawer opens to its check. The steps and the gates follow below.
- **Direction 2 — "The Blueprint."** Leads with the blueprint as the specimen: the seven-step chain laid out as a drawing, gates as stamps, the L1–L5 ladder alongside. The through-line and the related pages follow below.
- **Direction 3 — "The Two Tongues."** Leads with the through-line: human words on one side, machine checks on the other, the page as the translation between them. The seven steps and the gates follow below.

Each direction keeps the same intro and the same nav. The intro reads `The blueprint behind The Athanor. The seven steps, the gates, and the checks — kept on file.` — use it exactly in all three.

## Approved details

Decided details — use these exactly:

- **Site name.** The site is `The Athanor`. The front page tab in the navigation is `Drafting Table`, linking to `index.html`. The navigation reads, in order: `Drafting Table`, `Iris`, `Mars`, `Asclepius`, `IDE`, `Notebook`, `Methods`, `Plan Chest`.
- **The specimen.** Each direction's lead section is the specimen — the part of the blueprint the direction is about, shown on a paper slip with a bare neon dimension line and the dot grid behind it. The specimen is the blueprint itself, not a picture of it.
- **The seven steps.** Station first, plan gate, spec, test first, implement, review pass, ledger. Each stated plainly, in its own words, not as slogans. Small tasks skip the plan gate — say so where the gate appears.
- **The gates and L5.** Each step has a check that can fail; a failed check stops the chain and sends the work back. L5 — merge, send, publish — is always the human's word, defined in plain words on the page. Use the L1–L5 box from the IDE page: L1 "Read only. The machine reads, never changes anything." L2 "Local edits and test runs. No commit, no push." L3 "Commit and push named files only — never everything at once, never secrets or build outputs." L4 "Open a pull request, file a prompt, or update a branch." L5 "Merge, send, or publish. Always the human's word. The machine assists."
- **The through-line.** State it in words: the human–machine gap (a message that has to land with no shared language; a person in 3000 BC meeting an Egyptian who communicates only in hieroglyphs) and the database work (the same blueprint in structured records — 65 decisions, 70 requirements, 70 checks). NO literal Voyager imagery anywhere. No picture of Voyager, no Golden Record image, no presentation. The Voyager example is a metaphysical representation of the gap, not a picture.
- **The database.** Mention the Machine Scroll as the same blueprint in structured form (65 decisions, 70 requirements, 70 checks). Do not link to the vault — the vault stays private.
- **No scaffolding labels.** The mockups may carry design labels for review; the final page will not. Do not put `ON THE TABLE`, `SCRATCH PAPER`, or `Research concept` on the page.
- **No grant material.** BlueDot Rapid, Lightcone, Catalyst, and EA Funds are not site content. Do not add any grant detail, funding numbers, or application status.
- **No real name.** Do not use a real name anywhere on the page.

## Rules

- Reasoning effort: medium
- Read the source material in full before designing. The source is the check: after building, verify each direction against it — the seven steps stated plainly, the gates and L5 exact, the through-line in words with no Voyager imagery, no hero headline, no gradient, no feature cards, no logo strip, no testimonial carousel, no call-to-action, nothing animated.
- Write the three direction files to `website/the-athanor/plan-chest-directions/direction-1.html`, `direction-2.html`, and `direction-3.html` in this repo workspace. Do NOT write into the agentia-mechanici website workspace — it is outside this workspace and you cannot reach it. The mockups live here; they get copied to the site workspace later.
- Do not touch the live site. Do not deploy anything.
- Do not commit or push anything. Leave the files uncommitted.
- Do not modify `website/the-athanor/index.html`, `website/the-athanor/iris.html`, `website/the-athanor/mars.html`, `website/the-athanor/asclepius.html`, `website/the-athanor/ide.html`, `website/the-athanor/notebook.html`, or `website/the-athanor/methods.html`.
- Every link that looks like a link must go to a real destination. Related-pages links (Methods, IDE, Notebook) point to their sibling pages. Do not remove links or replace them with inert placeholders. A link that looks clickable but does nothing is a defect.
