# Agentia Mechanici Front Page Implementation — Codex Prompt

## Challenge the frame

Before you start, if a simpler or sturdier way to do this exists, say so once, up front: "Are you sure you want X? Y is simpler because Z." Then do what is asked. Challenge the frame, not just the details.

## Task

Implement the Agentia Mechanici front page from the prescriptive spec in `agentia-mechanici-prescriptive-spec.md` (saved alongside this prompt — read it in full before you start).

This is an **implementation run**. You are building the front page, not designing it. The spec pins exact words, layout, and behavior. Implement exactly as written. No design choices are left open. If a detail is not in the spec, stop and say so — do not invent it.

## What the site is

Agentia Mechanici is a professional website for a software product. Its front page is research-first and presents two things: Iris, a verification harness that checks whether an AI agent actually did what it claimed, and an IDE for building with AI agents. The site is currently placeholder text (lorem ipsum) on Cloudflare Pages. This is the front page only — no other pages.

## Approved details

Two details the spec left open, now decided — use these exactly:

- **Why read it back?** The margin note reads: `Source of evidence: the file on disk.`
- **IDE concept.** Show `draft` → `review` as the agent's intended change, with `draft` displayed separately as the value Iris actually read.

## Rules

- Reasoning effort: high
- Read the prescriptive spec in full before writing any code. The spec is the check: after building, verify the page against it — sections in the specified order, exact copy, exact colors and type, links to the real GitHub files, footer navigation, no hero headline, no gradient, no feature cards, no logo strip, no testimonial carousel, no call-to-action, nothing animated.
- Write the front page files to `website/agentia-mechanici/` in this repo workspace. Do NOT write into the agentia-mechanici website workspace — it is outside this workspace and you cannot reach it. The implementation lives here; it gets copied to the site workspace later.
- Do not touch the live site. Do not deploy anything.
- Do not commit or push anything. Leave the files uncommitted.
- Every link that looks like a link must go to a real destination, as the spec lists. A link that looks clickable but does nothing is a defect.
- The specimen values and times are illustrative, as the spec says. The IDE drawing is labeled `IDE concept`.
