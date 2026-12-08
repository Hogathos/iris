# Agentia Mechanici Front Page Implementation — Codex Prompt (v3, shifted spec)

## Challenge the frame

Before you start, if a simpler or sturdier way to do this exists, say so once, up front: "Are you sure you want X? Y is simpler because Z." Then do what is asked. Challenge the frame, not just the details.

## Task

Implement the Agentia Mechanici front page from the prescriptive spec in `agentia-mechanici-prescriptive-spec.md` (saved alongside this prompt — read it in full before you start). The spec has shifted since the last implementation: the site is now built on the worktable shape with a steam/cyberpunk lens (brass, copper, dark wood and dark metal, neon for the measurement lines only).

This is an **implementation run**. You are building the front page, not designing it. The spec pins exact words, layout, and behavior. Implement exactly as written. No design choices are left open. If a detail is not in the spec, stop and say so — do not invent it.

## Starting point

A baseline implementation of the old spec already exists at `website/agentia-mechanici/index.html` in this repo (committed — the old version is in git history). Start from it: keep its exact copy, section order, and links, and restyle and reframe it into the shifted spec. Overwrite `index.html` with the new version.

## What the site is

Agentia Mechanici is a professional website for a software product. Its front page is research-first and presents two things: Iris, a verification harness that checks whether an AI agent actually did what it claimed, and an IDE for building with AI agents. The site is currently placeholder text (lorem ipsum) on Cloudflare Pages. This is the front page only — no other pages.

## Approved details

Decided details the spec leaves open, now settled — use these exactly:

- **Why read it back?** The margin note reads: `Source of evidence: the file on disk.`
- **IDE concept.** Show `draft` → `review` as the agent's intended change, with `draft` displayed separately as the value Iris actually read.
- **Approved look and feel (from the drafting-table mockup, front page setup approved as it stands).** The masthead is a riveted brass instrument plate. The Iris specimen is a paper drawing clipped to the charcoal table with a brass scale ruler, claim vs read-back measured by neon dimension lines, oxide-red Incorrect and brass Unverified stamps, the verdict key set as the drawing's title block. Why read it back? and Evidence and limits are separate papers held by brass paperweights. The IDE is a plan-view drawing of a worktable (legs, tabletop, copper diagram labels, one neon measurement across it). The research notebook is a ring-bound logbook. Methods and source stands as cards on a brass-planked reference shelf. The footer is a paper tag above the brass table edge.
- **No scaffolding labels.** The mockup used labels like `ON THE TABLE · 01 THE DRAWING` and `SCRATCH PAPER — FOR REVIEW` to present the work. Those are scaffolding, not copy. The final page keeps the table as structure and materials but does not announce the metaphor — no `ON THE TABLE` labels, no `SCRATCH PAPER` tags, no labels that describe the page's own design.

## Rules

- Reasoning effort: high
- Read the prescriptive spec in full before writing any code. The spec is the check: after building, verify the page against it — sections in the specified order, exact copy, exact colors and type, links to the real GitHub files, footer navigation, no hero headline, no gradient, no feature cards, no logo strip, no testimonial carousel, no call-to-action, nothing animated.
- Write the front page files to `website/agentia-mechanici/` in this repo workspace. Do NOT write into the agentia-mechanici website workspace — it is outside this workspace and you cannot reach it. The implementation lives here; it gets copied to the site workspace later.
- Do not touch the live site. Do not deploy anything.
- Do not commit or push anything. Leave the files uncommitted.
- Every link that looks like a link must go to a real destination, as the spec lists. A link that looks clickable but does nothing is a defect.
- The specimen values and times are illustrative, as the spec says. The IDE drawing is labeled `IDE concept`.
