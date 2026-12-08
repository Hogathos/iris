# The Athanor — Methods Page Design — Codex Prompt

## Challenge the frame

Before you start, if a simpler or sturdier way to do this exists, say so once, up front: "Are you sure you want X? Y is simpler because Z." Then do what is asked. Challenge the frame, not just the details.

## Task

Generate three design directions for the Methods page of The Athanor website, from the source material in `prompts/methods-page-source.md` (saved alongside this prompt — read it in full before you start).

This is a **design run**. You are generating directions, not implementing the page. Each direction is a complete HTML mockup in `website/the-athanor/methods-directions/direction-1.html`, `direction-2.html`, and `direction-3.html`. The three directions should differ in what leads the page — the same content, arranged three different ways, so the choice between them is real.

## Starting point

The front page already exists at `website/the-athanor/index.html` in this repo (committed, v4). The Iris page exists at `website/the-athanor/iris.html` (committed). The Mars page exists at `website/the-athanor/mars.html` (committed). The Asclepius page exists at `website/the-athanor/asclepius.html` (committed). The IDE page exists at `website/the-athanor/ide.html` (committed). The Notebook page exists at `website/the-athanor/notebook.html` (committed). The Methods page is a NEW page in the same site directory; these are mockups only, not the final page.

Match the earlier pages' visual system exactly — the same CSS variables and values (charcoal `#242724`, warm paper `#F4F0E6`, oxide red `#803F31`, muted pine `#345746`, burnt copper `#D5A780`, brass `#B08D57`, neon measurement line `#2DE1C2`), the same type (Source Serif 4 for reading text, IBM Plex Mono for values, timestamps, and captions), the same materials (brass nameplate, ruler strip, paper slips, bare neon dimension lines, dot grid behind the specimen area only). Reuse the earlier pages' patterns where they fit. Do NOT restyle any existing page. Do NOT modify `index.html`, `iris.html`, `mars.html`, `asclepius.html`, `ide.html`, or `notebook.html`.

## What the site is

The Athanor is a professional website for a software product. The front page is the drafting table (research-first overview). The Iris page is the verification bench — it opens up the instrument itself. The Mars page is the proving ground — the harness that tests Iris itself. The Asclepius page is the surgery table — agentic repair for a sick model. The IDE page is the software engineer's worktable — the run table, the journal, the Verify card, the code, and the blueprint, all within reach. The Notebook page is the research logbook — the log behind the pages. The Methods page is the reference shelf — the method the work is done by, laid out as reference. The site is currently placeholder text (lorem ipsum) on Cloudflare Pages. These are mockups only — no other pages.

## The three directions

Give each direction a name and a distinct lead. Three suggestions — use them, or better ones if you have them:

- **Direction 1 — "The Loop."** Leads with the verification loop as the specimen: claim → journal → read-back → verdict, laid out as a four-part sequence on one slip. The verdicts and the working rules follow below.
- **Direction 2 — "The Verdicts."** Leads with the three verdicts as the specimen: Correct, Incorrect, Unverified, each with its plain-words meaning and what it blocks. The loop and the working rules follow below.
- **Direction 3 — "The Shelf."** Leads with the working rules as the specimen: checks-not-vibes, falsification, the human decides, test-first, least invasive first — five rules on a shelf, each labeled. The loop and the verdicts follow below.

Each direction keeps the same intro and the same nav. The intro reads `The method behind The Athanor. How a claim is checked, what the verdicts mean, and the rules the work is done by.` — use it exactly in all three.

## Approved details

Decided details — use these exactly:

- **Site name.** The site is `The Athanor`. The front page tab in the navigation is `Drafting Table`, linking to `index.html`. The navigation reads, in order: `Drafting Table`, `Iris`, `Mars`, `Asclepius`, `IDE`, `Notebook`, `Methods`.
- **The specimen.** Each direction's lead section is the specimen — the part of the method the direction is about, shown on a paper slip with a bare neon dimension line and the dot grid behind it. The specimen is the method itself, not a picture of it.
- **The verdicts.** The three verdicts are Correct, Incorrect, Unverified. The code calls the third Unknown; the human word is Unverified. State that plainly where the verdicts appear — one line, not a footnote.
- **The Verify card.** The card is the verdict plus a plain-words digest. Show one, briefly — the claim, the read-back, the verdict, the why — as the example of what a check produces. Keep it short.
- **The working rules.** Five rules: checks-not-vibes, falsification in review, the human decides, test-first, least invasive first. Each stated plainly, in its own words, not as slogans.
- **No scaffolding labels.** The mockups may carry design labels for review; the final page will not. Do not put `ON THE TABLE`, `SCRATCH PAPER`, or `Research concept` on the page.
- **No grant material.** BlueDot Rapid, Lightcone, Catalyst, and EA Funds are not site content. Do not add any grant detail, funding numbers, or application status.
- **No real name.** Do not use a real name anywhere on the page.

## Rules

- Reasoning effort: medium
- Read the source material in full before designing. The source is the check: after building, verify each direction against it — the method stated plainly, the verdicts exact, the rules in their own words, no hero headline, no gradient, no feature cards, no logo strip, no testimonial carousel, no call-to-action, nothing animated.
- Write the three direction files to `website/the-athanor/methods-directions/direction-1.html`, `direction-2.html`, and `direction-3.html` in this repo workspace. Do NOT write into the agentia-mechanici website workspace — it is outside this workspace and you cannot reach it. The mockups live here; they get copied to the site workspace later.
- Do not touch the live site. Do not deploy anything.
- Do not commit or push anything. Leave the files uncommitted.
- Do not modify `website/the-athanor/index.html`, `website/the-athanor/iris.html`, `website/the-athanor/mars.html`, `website/the-athanor/asclepius.html`, `website/the-athanor/ide.html`, or `website/the-athanor/notebook.html`.
- Every link that looks like a link must go to a real destination. The Plan Chest page is not yet built; its link points to its intended path (`plan-chest.html`) and will resolve when that page exists. Do not remove this link or replace it with an inert placeholder. A link that looks clickable but does nothing is a defect.
