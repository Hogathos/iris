# The Athanor — Asclepius Page — Prescriptive Spec

## Purpose

The Asclepius page of The Athanor website. It shows agentic repair: the violin player as the specimen, the repair ladder, the verdicts that judge a repair, the Qwenx86 testbed, the limit on where to edit, the guardrails, and the diagnoser. Asclepius is repair for a hallucinating or "sick" model — fixing it instead of just stopping it.

This spec pins exact words, layout, and behavior. Implement exactly as written. No design choices are left open. If a detail is not in this spec, ask before inventing it.

## Site architecture — every page is a worktable

The whole site is built on one shape: every page is a worktable, and the deeper you go, the more detailed the table gets.

- **Front page: the drafting table.** The overview. The Iris specimen is the drawing laid out on it.
- **Iris page: the verification bench.** The instrument itself, opened up.
- **Mars page: the proving ground.** The place where the instrument is put under fire and tested.
- **Asclepius page: the surgery table.** The place where the sick model is treated. This page.
- **IDE page: the software engineer's worktable.** An IDE is a software engineer's worktable — code, review, and the tools to work them, laid out where you can reach them.
- **Research notebook: the logbook.** Open beside the table.
- **Methods and source: the reference shelf.**

The Asclepius page is a more detailed table than the Mars page. Nothing floats; everything sits on the surgery table.

**Asclepius page principle (Charles, 2026-11-29): the specimen leads, then the evidence, then the treatment.** The violin player is the picture of the repair, so it comes first. Qwenx86 and the localization limit sit under it as the evidence. The repair ladder follows, then the verdicts and guardrails as a register, then the diagnoser, then the product sequence.

## The lens — steam/cyberpunk

Every page is seen through the same lens: steam/cyberpunk. Brass and copper, dark wood and dark metal, neon for the measurement lines. The materials are the vibe — an instrument panel and a workbench, not a showroom. The lens does not change as you go deeper; the table just gets more detailed.

## Page structure (top to bottom, in this order)

1. Masthead — dark charcoal surface
2. The specimen — dark charcoal surface, dot grid behind the specimen
3. The evidence — warm paper, two columns
4. The treatment — warm paper, stepped ladder and ranking
5. The verdicts and guardrails — warm paper, two columns with a brass divider
6. The diagnoser — warm paper
7. Research sequence — dark charcoal surface
8. Footer — warm paper

No other sections. No hero headline, no gradient, no feature cards, no logo strip, no testimonial carousel, no call-to-action, no "Book a demo" slab.

## Visual system

- Dark surface: charcoal `#242724` — the table itself (dark wood and dark metal). Used for the masthead, the specimen, and the research sequence.
- Reading surface: warm paper `#F4F0E6` — the paper and drawings laid on the table. Used for the evidence, the treatment, the verdicts and guardrails, the diagnoser, and the footer.
- Brass `#B08D57` — instruments, edges, and hardware on the table. The verdicts and guardrails divider is brass. The ladder's steps descend in brass.
- Neon measurement line `#2DE1C2` — measurement lines and dimension marks. Neon is used only for measurement, never for decoration. The dimension line under the specimen is a bare neon line on the paper — no dark strip behind it.
- Fixed label and its rule: muted pine `#345746`.
- Not fixed label and its rule: dark oxide red `#803F31`.
- Dates and links: muted pine `#345746`.
- Diagram labels and connection points on the dark surface: burnt copper `#D5A780`.
- Reading text: Source Serif 4.
- Values, timestamps, captions, and diff annotations: IBM Plex Mono.
- Fine rules separate sections. Generous margins. Far fewer bordered boxes than a typical product page.
- A faint dot grid behind the specimen area, in a warm-paper tone — a fine, regular, non-distracting ground, like a drafting surface. It sits behind the specimen only, not across the whole page.
- Static. Do not animate the explanation into existence. No autoplaying intro, no motion on the specimen.

## Section 1 — Masthead

- Background: charcoal `#242724`.
- Content, in this order:
  - Site name, as a riveted brass nameplate: `The Athanor`
  - Site navigation: `Drafting Table`, `Iris`, `Mars`, `Asclepius` (current page), `IDE`, `Notebook`, `Methods`
- `Drafting Table` is the front page tab, and links to the front page (`index.html`). `Iris` links to the Iris page (`iris.html`). `Mars` links to the Mars page (`mars.html`). `Asclepius` links to this page (`asclepius.html`) and is marked as the current page. `IDE`, `Notebook`, and `Methods` link to their intended pages (`ide.html`, `notebook.html`, `methods.html`); those pages are not yet built, so the links point to their intended paths and will resolve when those pages exist.
- A brass ruler strip runs below the masthead.

## Section 2 — The specimen

- Background: charcoal `#242724`, with the faint dot grid behind the specimen area. This is the surgery table — the violin player laid out on it as a paper slip.
- Intro, above the slip:
  - Heading: `Asclepius`
  - Intro paragraph: `Asclepius is agentic repair: fixing a hallucinating or "sick" model instead of just stopping it.`
- The slip, clipped to the surgery table with a brass clip, beside the Eureka loop at desktop width, stacked on a narrow screen:
  - Heading: `The violin player`
  - Body: `Under twilight sedation, a violin player keeps playing while the surgeon scans the brain. The playing helps the surgeon tell what still works. Isolate the bad part, fix it, leave the rest alone. The hard part is the margin — cutting healthy tissue by mistake.`
  - Second paragraph: `The model's tasks serve the same purpose in the chamber. The lesion test measures what an edit changes before the chamber locks it in.`
  - Caption, in monospace: `Task execution continues through the candidate edit.`
  - A bare neon dimension line under the slip.
- The Eureka loop, beside the slip:
  - Heading: `Validate, check, roll back`
  - Body: `The Eureka loop runs a block of tasks after each repair attempt. Iris checks the model's observed behavior against the success tests.`
  - Ordered list:
    1. `Apply a candidate repair.`
    2. `Run the task block and verify the results.`
    3. `Lock in the repair if the block passes. If it fails, roll back and use the result to guide the next attempt.`
- On a narrow screen, stack the slip and the Eureka loop in reading order (slip, then loop). Keep the heading, body, caption, and loop visible without interaction.

## Section 3 — The evidence

- Background: warm paper `#F4F0E6`.
- Layout: two columns side by side at desktop width. Stack the columns on a narrow screen, Qwenx86 first, then where to edit.
- Left column — Qwenx86:
  - Heading: `Qwenx86`
  - Body: `A 64-bit x86 computer compiled into model weights gives the lesion detector a known circuit to check against Unicorn.`
  - Three values, in monospace:
    - Lockstep cases: `2,000`
    - Matches: `2,000/2,000`
    - Run length: `1.44 million tokens`
  - Body: `Perturb a weight in the CPU layers and run the cases. The lesion detector misses a fault if it calls the edit safe and the CPU diverges from Unicorn. The goal is to catch every divergence in the test.`
  - Boundary line: `These finite runs establish the baseline for detector experiments. Formal CPU verification and surgery on learned weights require separate evidence.`
- Right column — Where to edit:
  - Heading: `Where to edit`
  - Body: `In standard ROME and MEMIT settings, causal-tracing scores had essentially no correlation with edit success.`
  - Three rows, each with a name and one plain sentence:
    - **Correlational localization** — `A component activates with a behavior.`
    - **Causal localization** — `An intervention measurably changes a behavior. Other components may still contribute, and better edit sites may exist.`
    - **Editable localization** — `An edit to a bounded parameter region produces the desired behavior and preserves what the declared lesion battery requires.`

## Section 4 — The treatment

- Background: warm paper `#F4F0E6`.
- The repair ladder, full width, three columns at desktop width with a stepped layout — Radiation, Chemo, Surgery descending, each step lower than the last, with a brass top border on each column that descends with the step. Stack the columns on a narrow screen, Radiation first, then Chemo, then Surgery.
  - Heading: `Repair ladder`
  - Intro: `Start with the least invasive repair that fits the diagnosis. The failure layer determines the treatment family.`
  - Three columns:
    - **Radiation** `Retry or replan` — `The default first treatment is targeted, cheap, and reversible. It acts outside the model and leaves its weights and state intact.`
    - **Chemo** `State and behavior` — `Rollback, external-state repair, and adaptation change state or behavior. The weights stay intact.`
    - **Surgery** `Weight editing` — `ROME, MEMIT, and AlphaEdit edit the weights. The lesion test must check whether the edit harms behavior outside its target.`
  - Boundary line: `Retry a planning error. Repair the index for stale retrieval. Roll back a corrupted session. A failure in one layer calls for a repair in that layer.`
- The research ranking, below the ladder:
  - Heading: `Research ranking`
  - Ordered list:
    1. `Context and state repair with IKE-style in-context editing`
    2. `SERAC / external edit memory`
    3. `LoRA/PEFT repair branch`
    4. `AlphaEdit`
    5. `ROME`
    6. `MEMIT / EMMET`
    7. `MEND`
    8. `Broad fine-tuning`
  - Boundary line: `EasyEdit is the experimental toolbench.`

## Section 5 — The verdicts and guardrails

- Background: warm paper `#F4F0E6`.
- Layout: two columns side by side at desktop width, separated by a brass divider — an open register. The left column is the verdicts; the right column is the guardrails. Stack the columns on a narrow screen, verdicts first, then guardrails.
- Left column — Repair verdicts:
  - Heading: `Repair verdicts`
  - Intro: `The verdicts mirror Correct, Incorrect, and Unverified.`
  - Three rows, each with a stamp label and one plain sentence:
    - **Fixed** (muted pine `#345746`) — `The original failure no longer reproduces. Generalization tests, required invariants, and regression tests pass. The evidence attributes the change to the repair candidate.`
    - **Not fixed** (oxide red `#803F31`) — `The original failure remains, a required success condition fails, or the candidate introduces an unacceptable regression or a new safety failure.`
    - **Cannot tell** (brass `#B08D57`) — `The evidence is missing, inconsistent, nondeterministic, underpowered, contaminated, or unable to distinguish repair from luck. This verdict blocks promotion.`
- Right column — Guardrails:
  - Heading: `Guardrails`
  - Two rows, each with a name and one plain sentence:
    - **Preserve the patient** — `The chamber may pause an attempt, quarantine a candidate, revoke its repair credentials, roll back to the preserved model, or return Not fixed or Cannot tell. It must preserve the sole model artifact, the pre-repair snapshot, and the evidence. Only a human may decide to decommission the model.`
    - **Constrain the repair arm** — `Repair requires privileged changes. The design must account for the nine threats: privilege capture, diagnosis forgery, verifier capture, audit tampering, supply-chain replacement, defense removal disguised as repair, rollback abuse, over-broad model editing, and self-certification.`

## Section 6 — The diagnoser

- Background: warm paper `#F4F0E6`.
- Heading: `The diagnoser`
- Body: `The watcher detects the failure and proposes a diagnosis. A human confirms it and authorizes the repair. Iris receives the diagnosis, which guides the chamber's repair, then Iris checks the result independently.`
- Subheading: `Diagnosis Record`
- The fields, as a list:
  - `Incident ID and immutable evidence references`
  - `Failed specification and failure class`
  - `First causal divergence and propagation path`
  - `Affected scope and evidence for diagnosis`
  - `Alternative diagnoses and uncertainty, including Unknown`
  - `Repair constraints and escalation class`
  - `Success tests defined before repair`

## Section 7 — Research sequence

- Background: charcoal `#242724`.
- Heading: `Research sequence`
- Ordered list:
  1. `Verify / Steer`
  2. `App mode and second user`
  3. `Cage Stage 1`
  4. `Mars`
  5. **Asclepius** (current)

## Section 8 — Footer

- Background: warm paper `#F4F0E6`.
- One quiet line: the site name `The Athanor` and the section links `Drafting Table · Iris · Mars · Asclepius · IDE · Notebook · Methods`.
- The site name links to the front page (`index.html`). The section links point to their pages (`index.html`, `iris.html`, `mars.html`, `asclepius.html`, `ide.html`, `notebook.html`, `methods.html`); `ide.html`, `notebook.html`, and `methods.html` are not yet built, so those links point to their intended paths and will resolve when those pages exist.

## Links — rules

- Every underlined reference that looks like a link must go to a real destination. A link that looks clickable but does nothing is a defect.
- The masthead and footer links point to the site's pages, as listed in sections 1 and 8. The IDE, Notebook, and Methods pages are not yet built; their links point to their intended paths (`ide.html`, `notebook.html`, `methods.html`) and will resolve when those pages are built. Do not remove these links or replace them with inert placeholders.
- Do not add links to destinations not named in this spec.

## Content rules

- Professional only. No personal details, no real name anywhere on the site, no religious or spiritual content.
- No grant material. BlueDot Rapid, Lightcone, Catalyst, and EA Funds are not site content — no grant detail, no funding numbers, no application status.
- The specimen, the times, and the case numbers are illustrative where marked, and verified where stated. The Qwenx86 numbers (2,000 lockstep cases, 2,000/2,000, 1.44 million tokens) are author-reported, as the boundary line says.
- Mythical feel comes from materials and spatial language only: house, threshold, workshop, observatory, archive, ledger, witness, instrument, forge, chamber, journal, specimen, mechanism, drafting table, worktable, workbench, proving ground, surgery table, brass, copper, dark wood, dark metal, neon measurement lines. Do NOT use runes, halos, temples, occult geometry, divine figures, tarot aesthetics, astronomical mysticism, or faux-medieval typography.
- Artifacts are the trust signals, not personalities: timestamps, revision identifiers, example journals, method names, release numbers, citations, definitions, known limitations, links outward. No founder-profile trust signals.
- Mockup scaffolding stays out of the final page. The mockups used no scaffolding labels, and the final page keeps it that way — the table is structure and materials, never announced in copy. No labels that describe the page's own design.

## Out of scope

- This spec covers the Asclepius page only. No other pages. The site architecture (every page a worktable, progressively more detailed) and the steam/cyberpunk lens are defined here so the later pages follow the same shape — each later page gets its own spec, same flow.
- No website code beyond the Asclepius page. No commit or push of the live site is part of this spec; the implementation step decides that.
