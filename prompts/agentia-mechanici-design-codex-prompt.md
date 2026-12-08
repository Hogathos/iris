# Agentia Mechanici Website Design Run — Codex Prompt

## Challenge the frame

Before you start, if a simpler or sturdier way to do this exists, say so once, up front: "Are you sure you want X? Y is simpler because Z." Then do what is asked. Challenge the frame, not just the details.

## Task

Generate **3 distinct front-page design directions** for the Agentia Mechanici website, based on the research report in `WebsiteResearchReport.md` (saved alongside this prompt — read it in full before you start).

This is a **design run only**. You are generating designs (scratch paper), not implementing the website. Do not write website code, do not touch the live site, do not commit or push anything.

## What the site is

Agentia Mechanici is a professional website for a software product. Its front page is research-first and presents two things:

- **Iris**, a verification harness that checks whether an AI agent actually did what it claimed. It reads an agent's claim against an independent read-back (a journal of what happened) and returns **Correct**, **Incorrect**, or **Unverified**, in plain words.
- **An IDE** for building with AI agents, where actions, evidence, and review are first-class.

The site is currently placeholder text (lorem ipsum) on Cloudflare Pages. This is a redesign.

## Constraints (from the research — all binding)

- **Professional only.** No personal details, no real name anywhere on the site, no religious or spiritual content.
- **Show the instrument before describing the institution.** The Iris mechanism (Claim → independent read-back → Verdict) is the first visual object on the page, not a slogan.
- **Research document, not a conversion funnel.** Frontispiece → Iris specimen → why verification exists → evidence and limits → IDE → research notebook → provenance → quiet footer. No "Book a demo" slab.
- **Avoid the generic AI-product look.** No huge aspirational hero headline, no purple/blue gradient, no floating dashboard, no four rounded feature cards, no logo strip, no testimonial carousel, no repeated bright CTA. No vague category claims ("Build trustworthy AI agents," "The operating system for agentic intelligence").
- **Mythical feel through materials and spatial language, not fantasy or religion.** Archetypal words are fine: house, threshold, workshop, observatory, archive, ledger, witness, instrument, forge, chamber, journal, field note, apparatus, specimen, mechanism. Visual language: graphite, warm off-white paper, oxidized metal, dark machine-room surfaces, technical ink, fine rules, etched diagrams, engineering labels, stamped dates. Do NOT use runes, halos, temples, occult geometry, divine figures, tarot aesthetics, astronomical mysticism, or faux-medieval typography. The house is felt through information architecture (door, workbench, library, machine room, study), not stated literally in navigation.
- **Iris in 30 seconds.** First explanation: "Iris checks what an AI agent says it did." Show one concrete specimen (claim, read-back, verdict) the visitor can inspect without clicking. Incorrect ≠ Unverified gets first-page status.
- **Artifacts are the trust signals, not personalities.** Timestamps, revision identifiers, example journals, method names, release numbers, citations, definitions, known limitations, links outward. No founder-profile trust signals.
- **Typography like a technical journal or instrument manual.** One strong reading face, one restrained mono face for evidence and traces, real hierarchy, generous margins, far fewer bordered boxes. Rules, indentation, captions, folio-like metadata, typographic contrast.
- **Motion restrained.** Do not animate the essential explanation into existence. No autoplaying cinematic intro.

## What to produce

For each of the 3 directions, write a design file that includes:

1. **A name** for the direction (one or two words).
2. **Layout description** — the front page top to bottom: what is in the first viewport, the order of sections, what each section proves.
3. **Copy** — the actual words for the frontispiece, the Iris specimen (claim, read-back, verdict with a concrete example), and the section headings. Write real copy, not lorem ipsum, not placeholders.
4. **Visual direction** — surfaces, type, color, diagrams, and how the mythical/workshop feel shows up without fantasy or religious imagery.
5. **What makes this direction different** from the other two — one paragraph.

Make the three directions genuinely different from each other (for example: one led by the instrument/specimen, one led by the archive/notebook, one led by the workshop/house atmosphere). Do not produce three near-identical variants.

## Output location

Write the three design files to `designs/agentia-mechanici/` in this repo workspace, named `direction-1-<name>.md`, `direction-2-<name>.md`, `direction-3-<name>.md`. If you generate mockup images, put them in the same folder.

Do NOT write into the agentia-mechanici website workspace — it is outside this workspace and you cannot reach it. The designs live here; implementation is a later step.

## Rules

- Reasoning effort: **medium**.
- Do not commit or push anything. Leave the files uncommitted.
- Do not write website code. Designs only.
- The designs are scratch paper for the final build, not the final design. Generate freely; the deslopify pass and the prescriptive spec come later.
