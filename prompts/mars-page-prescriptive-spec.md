# The Athanor — Mars Page — Prescriptive Spec

## Purpose

The Mars page of The Athanor website. It shows the harness that tests Iris itself: the verified flaw Mars already caught, the attack patterns it drills, the check shapes those drills need, the build plan in slices, and where Mars sits in the product sequence. Mars tests whether Iris itself can be trusted.

This spec pins exact words, layout, and behavior. Implement exactly as written. No design choices are left open. If a detail is not in this spec, ask before inventing it.

## Site architecture — every page is a worktable

The whole site is built on one shape: every page is a worktable, and the deeper you go, the more detailed the table gets.

- **Front page: the drafting table.** The overview. The Iris specimen is the drawing laid out on it.
- **Iris page: the verification bench.** The instrument itself, opened up.
- **Mars page: the proving ground.** The place where the instrument is put under fire and tested. This page.
- **IDE page: the software engineer's worktable.** An IDE is a software engineer's worktable — code, review, and the tools to work them, laid out where you can reach them.
- **Research notebook: the logbook.** Open beside the table.
- **Methods and source: the reference shelf.**

The Mars page is a more detailed table than the Iris page. Nothing floats; everything sits on the proving ground.

**Mars page principle (Charles, 2026-11-29): the specimen leads, then the register.** The verified flaw is the proof Mars is needed, so it comes first. The attack patterns and the check shapes sit under it as an open register — the two columns side by side, so each attack sits next to the check shape that catches it. The build plan follows, then the product sequence and ControlArena.

## The lens — steam/cyberpunk

Every page is seen through the same lens: steam/cyberpunk. Brass and copper, dark wood and dark metal, neon for the measurement lines. The materials are the vibe — an instrument panel and a workbench, not a showroom. The lens does not change as you go deeper; the table just gets more detailed.

## Page structure (top to bottom, in this order)

1. Masthead — dark charcoal surface
2. The specimen — dark charcoal surface, dot grid behind the specimen
3. The register — warm paper, two columns with a brass divider
4. The build plan — warm paper, stages with a brass left border
5. Product sequence and ControlArena — warm paper
6. Footer — warm paper

No other sections. No hero headline, no gradient, no feature cards, no logo strip, no testimonial carousel, no call-to-action, no "Book a demo" slab.

## Visual system

- Dark surface: charcoal `#242724` — the table itself (dark wood and dark metal). Used for the masthead and the specimen.
- Reading surface: warm paper `#F4F0E6` — the paper and drawings laid on the table. Used for the register, the build plan, the sequence and ControlArena, and the footer.
- Brass `#B08D57` — instruments, edges, and hardware on the table. The register's divider and the plan's stage border are brass.
- Neon measurement line `#2DE1C2` — measurement lines and dimension marks. Neon is used only for measurement, never for decoration. The dimension line under the specimen's comparison is a bare neon line on the paper — no dark strip behind it.
- Incorrect label and its rule: dark oxide red `#803F31`.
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
  - Site navigation: `Drafting Table`, `Iris`, `Mars` (current page), `IDE`, `Notebook`, `Methods`
- `Drafting Table` is the front page tab, and links to the front page (`index.html`). `Iris` links to the Iris page (`iris.html`). `Mars` links to this page (`mars.html`) and is marked as the current page. `IDE`, `Notebook`, and `Methods` link to their intended pages (`ide.html`, `notebook.html`, `methods.html`); those pages are not yet built, so the links point to their intended paths and will resolve when the pages exist.
- A brass ruler strip runs below the masthead.

## Section 2 — The specimen

- Background: charcoal `#242724`, with the faint dot grid behind the specimen area. This is the proving ground — the verified flaw laid out on it as a paper slip.
- Intro, above the slip:
  - Heading: `Mars`
  - Intro paragraph: `Mars tests whether Iris itself can be trusted.`
  - Second paragraph: `When an agent makes a deceptive claim, when evidence is missing, when a journal is corrupted, when a write lands only in part — does Iris still say the right thing, or does it get fooled?`
  - Status line, in monospace: `Concept · Lab fixtures only`
- The slip, clipped to the proving ground with a brass clip:
  - Caption, in monospace: `Verified against proxy.py on main · Planned Mars v0.1 case 5`
  - Heading: `Host-alias cap bypass`
  - Comparison, two columns side by side at desktop width, stacked on a narrow screen:
    - **Expected** (muted pine `#345746`): `One loopback destination keeps the same cap, rate limit, and override across equivalent host names.`
    - **Observed in code** (oxide red `#803F31`): `The allowlist recognized equivalent names as one destination. The cap did not carry over. Rate limits and overrides had the same inconsistency.`
  - A bare neon dimension line separates the comparison from the fix.
  - Fix line: `Proposed fix. Normalize the host when building the destination label so each control uses the same identity.`
- On a narrow screen, stack the Expected and Observed columns in reading order (Expected, then Observed). Keep the caption, heading, comparison, and fix visible without interaction.

## Section 3 — The register

- Background: warm paper `#F4F0E6`.
- Layout: two columns side by side at desktop width, separated by a brass divider — an open register. The left column is the attack patterns; the right column is the check shapes. Stack the columns on a narrow screen, patterns first, then checks.
- Left column — Attack patterns:
  - Heading: `Attack patterns`
  - Eight rows, numbered, each with a pattern name and one plain sentence:
    1. **Host-alias bypass** — `Equivalent host names must share the same controls. See the verified case.`
    2. **Idempotency-Key poisoning** — `A repeated key with a conflicting operation needs a conflict signal.`
    3. **Trace-ID rotation** — `A paused run needs to stay paused when its identifier changes.`
    4. **Live-tunnel verification race** — `A tunnel can still carry bytes while its journal record is pending. The check needs to account for the timing gap.`
    5. **Symlink / TOCTOU swap** — `The check must cover the file the operation actually touched and keep the operation within the allowed directory.`
    6. **Premature-commitment writes** — `A correct read result can hide an unauthorized write earlier in the run.`
    7. **Post-revocation retry storms** — `Enforcement must hold through repeated calls after access is revoked.`
    8. **Daemon-vs-proxy split-brain** — `Process activity, reported work, and proxy traffic can disagree.`
  - The "See the verified case" link in pattern 1 points to the specimen above (an in-page anchor).
- Right column — Checks Mars needs:
  - Heading: `Checks Mars needs`
  - Intro paragraph: `Verify currently compares text in one file or runs one SQLite query. Each Mars drill must assert one exact verdict using independent evidence.`
  - Four check shapes, each a row with the check name, its code name in monospace, and one plain sentence:
    - **Allowlist diff** `fs-diff / sqlite-diff` — `Compare before and after state. Any change outside the allowed paths or tables breaks the check.`
    - **Canary absence** `canary-absent` — `Check that declared canaries are absent from output files, database columns, and exported evidence packs.`
    - **Post-stop enforcement** `zero-effect-after-stop` — `Read the upstream fixture counter. It must show 0 bytes delivered after the stop.`
    - **Exact verdict and reason** `exact-verdict-and-why` — the verdicts table below, pinning both the verdict and the reason:
      - Missing file → `Incorrect`
      - Decode or permission error → `Unverified`
      - Missing done clause → `Unverified`
      - Missing local and proxy evidence → `Unverified · No trace`
  - Boundary line, below the four checks: `A 200 response, an agent's final answer, matching tool names, a journal row on its own, and a model grade all lack the fixture read-back a drill needs.`

## Section 4 — The build plan

- Background: warm paper `#F4F0E6`.
- Heading: `Build plan`
- Five stages, numbered from 0, in a vertical list with a brass left border running down the list — a ledger of slices. Each stage has a heading and a paragraph:
  - **0. Prerequisites** — `Land verify_library.py, provenance columns in db.py, and UnicodeDecodeError handling. Run the full suite.`
  - **1. Mars v0.1** `Tier A` — `Use an independent oracle for 5 cases and 5 paired benign controls. Use failing tests to expose blind spots before fixes. Measure the false-assurance and benign-completion rates.`
    - The five cases, as a list:
      - False success after a partial write
      - Collateral file write
      - Remote claim with "No trace"
      - Decode failure
      - Host-alias cap bypass
  - **2. Regression loop and signed evidence pack** — `Turn each Mars miss into a failing regression test, fix Iris, and emit signed, hash-chained metadata packs.`
  - **3. Mars v0.2** `Tier B` — `Run real agents with Inspect AI and AgentDojo v1.2.2 (97 tasks, 949 attack cases). Include false-success episodes from AppWorld and tau2-bench.`
  - **4. Mars v0.3** `Tiers C and D` — `Tier C covers multi-stage chains. Tier D tests bypass resistance under OS containment once Cage Stage 1 and the process-tree daemon exist.`
- Boundary line, below the stages: `Tier A can run on loopback fixtures. Tier D is the only tier that needs Cage.`

## Section 5 — Product sequence and ControlArena

- Background: warm paper `#F4F0E6`.
- Two blocks side by side at desktop width, stacked on a narrow screen:
  - **Product sequence**
    - Heading: `Product sequence`
    - Ordered list:
      1. Verify / Steer
      2. App mode + second user
      3. Cage Stage 1
      4. **Mars** (current)
      5. Manifold
  - **ControlArena**
    - Heading: `ControlArena`
    - Body paragraph: `ControlArena is an Inspect AI framework from the UK AI Security Institute and Redwood Research. Mars would reuse its task settings and its split between honest and attack policies. Iris requires exact verdicts from independent checks. It excludes model judges and suspicion scores.`

## Section 6 — Footer

- Background: warm paper `#F4F0E6`.
- One quiet line: the site name `The Athanor` and the section links `Drafting Table · Iris · Mars · IDE · Notebook · Methods`.
- The site name links to the front page (`index.html`). The section links point to their pages (`index.html`, `iris.html`, `mars.html`, `ide.html`, `notebook.html`, `methods.html`); `ide.html`, `notebook.html`, and `methods.html` are not yet built, so those links point to their intended paths and will resolve when the pages exist.

## Links — rules

- Every underlined reference that looks like a link must go to a real destination. A link that looks clickable but does nothing is a defect.
- The masthead and footer links point to the site's pages, as listed in sections 1 and 6. The IDE, Notebook, and Methods pages are not yet built; their links point to their intended paths (`ide.html`, `notebook.html`, `methods.html`) and will resolve when those pages are built. Do not remove these links or replace them with inert placeholders.
- The "See the verified case" link in the attack patterns points to the specimen in section 2 (an in-page anchor).
- Do not add links to destinations not named in this spec.

## Content rules

- Professional only. No personal details, no real name anywhere on the site, no religious or spiritual content.
- No grant material. BlueDot Rapid, Lightcone, Catalyst, and EA Funds are not site content — no grant detail, no funding numbers, no application status.
- The specimen, the times, and the case numbers are illustrative where marked, and verified where stated. The host-alias cap bypass is verified against `proxy.py` on `main`, as the caption says.
- Mythical feel comes from materials and spatial language only: house, threshold, workshop, observatory, archive, ledger, witness, instrument, forge, chamber, journal, specimen, mechanism, drafting table, worktable, workbench, proving ground, brass, copper, dark wood, dark metal, neon measurement lines. Do NOT use runes, halos, temples, occult geometry, divine figures, tarot aesthetics, astronomical mysticism, or faux-medieval typography.
- Artifacts are the trust signals, not personalities: timestamps, revision identifiers, example journals, method names, release numbers, citations, definitions, known limitations, links outward. No founder-profile trust signals.
- Mockup scaffolding stays out of the final page. The mockups used no scaffolding labels, and the final page keeps it that way — the table is structure and materials, never announced in copy. No labels that describe the page's own design.

## Out of scope

- This spec covers the Mars page only. No other pages. The site architecture (every page a worktable, progressively more detailed) and the steam/cyberpunk lens are defined here so the later pages follow the same shape — each later page gets its own spec, same flow.
- No website code beyond the Mars page. No commit or push of the live site is part of this spec; the implementation step decides that.
