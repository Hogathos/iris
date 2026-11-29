# The Athanor — Iris Page Implementation — Codex Prompt

## Challenge the frame

Before you start, if a simpler or sturdier way to do this exists, say so once, up front: "Are you sure you want X? Y is simpler because Z." Then do what is asked. Challenge the frame, not just the details.

## Task

Implement the Iris page for The Athanor website from the prescriptive spec in `prompts/iris-page-prescriptive-spec.md` (saved alongside this prompt — read it in full before you start).

This is an **implementation run**. You are building the Iris page, not designing it. The spec pins exact words, layout, and behavior. Implement exactly as written. No design choices are left open. If a detail is not in the spec, stop and say so — do not invent it.

## Starting point

The front page already exists at `website/agentia-mechanici/index.html` in this repo (committed, v4). The Iris page is a NEW page in the same site directory: write it to `website/agentia-mechanici/iris.html`.

Match the front page's visual system exactly — the same CSS variables and values (charcoal `#242724`, warm paper `#F4F0E6`, oxide red `#803F31`, muted pine `#345746`, burnt copper `#D5A780`, brass `#B08D57`, neon measurement line `#2DE1C2`), the same type (Source Serif 4 for reading text, IBM Plex Mono for values, timestamps, and captions), the same materials (brass nameplate, ruler strip, paper slips clipped to the bench, bare neon dimension lines). Reuse the front page's patterns where the spec allows. Do NOT restyle the front page. Do NOT modify `index.html`.

## What the site is

The Athanor is a professional website for a software product. The front page is the drafting table (research-first overview). The Iris page is the verification bench — it opens up the instrument itself: Iris, a verification harness that checks whether an AI agent actually did what it claimed. This page shows a full verification run, the three verdicts, the check library, Steer, Phylax, evidence and the journal, and the limits. The site is currently placeholder text (lorem ipsum) on Cloudflare Pages. This is the Iris page only — no other pages.

## Approved details

Decided details the spec leaves open, now settled — use these exactly:

- **Site name.** The site is `The Athanor`. The front page tab in the navigation is `Drafting Table`, linking to `index.html`. The navigation reads, in order: `Drafting Table`, `Iris`, `IDE`, `Notebook`, `Methods`.
- **The bench.** Three paper slips clipped to the bench, each with its claim, a bare neon dimension line, its read-back, and its verdict stamp. Claim 1 is Incorrect (oxide red, "Iris pauses the run"), Claim 2 is Correct (muted pine), Claim 3 is Unverified (brass). The dimension lines are a bare neon line on the paper — no dark strip behind them. The dot grid sits behind the bench area only.
- **The emergency stop.** The stop plate heading reads `EMERGENCY STOP` (not just `STOP`). The body text already calls it the emergency stop, so the heading matches.
- **Phylax.** The heading reads `The one who watches the post`. The body reads: "Phylax is a hardened Daemon, kept small, kept separate, built on the assumption that the thing it watches may not cooperate." Do not re-add the longer explanation of what Phylax means.
- **The ledger specimen.** The journal entry for the mode.txt write is the one from Claim 1 — it must match the bench run above, not invent a different call. Do not list an api.report.send entry in the ledger; Claim 3's read-back is "no trace in the journal," so the ledger must not show a report being sent.
- **No scaffolding labels.** The final page keeps the table as structure and materials but does not announce the metaphor — no `ON THE TABLE` labels, no `SCRATCH PAPER` tags, no labels that describe the page's own design.

## Rules

- Reasoning effort: high
- Read the prescriptive spec in full before writing any code. The spec is the check: after building, verify the page against it — sections in the specified order, exact copy, exact colors and type, links to the intended page files, no hero headline, no gradient, no feature cards, no logo strip, no testimonial carousel, no call-to-action, nothing animated.
- Write the Iris page file to `website/agentia-mechanici/iris.html` in this repo workspace. Do NOT write into the agentia-mechanici website workspace — it is outside this workspace and you cannot reach it. The implementation lives here; it gets copied to the site workspace later.
- Do not touch the live site. Do not deploy anything.
- Do not commit or push anything. Leave the files uncommitted.
- Do not modify `website/agentia-mechanici/index.html`.
- Every link that looks like a link must go to a real destination, as the spec lists. The IDE, Notebook, and Methods pages are not yet built; their links point to their intended paths (`ide.html`, `notebook.html`, `methods.html`) and will resolve when those pages exist. Do not remove these links or replace them with inert placeholders. A link that looks clickable but does nothing is a defect.
- The bench run, the ledger specimen, and the times are illustrative, as the spec says.
