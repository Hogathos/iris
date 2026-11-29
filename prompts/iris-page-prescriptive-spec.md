# The Athanor — Iris Page — Prescriptive Spec

## Purpose

The Iris page of The Athanor website. It opens up the instrument itself: Iris, a verification harness that checks whether an AI agent actually did what it claimed. This page shows a full verification run, the three verdicts, the check library, Steer, Phylax, evidence and the journal, and the limits — in that order.

This spec pins exact words, layout, and behavior. Implement exactly as written. No design choices are left open. If a detail is not in this spec, ask before inventing it.

## Site architecture — every page is a worktable

The whole site is built on one shape: every page is a worktable, and the deeper you go, the more detailed the table gets.

- **Front page: the drafting table.** The overview. The Iris specimen is the drawing laid out on it.
- **Iris page: the verification bench.** The instrument itself, opened up. This page.
- **IDE page: the software engineer's worktable.** An IDE is a software engineer's worktable — code, review, and the tools to work them, laid out where you can reach them.
- **Research notebook: the logbook.** Open beside the table.
- **Methods and source: the reference shelf.**

The Iris page is a more detailed table than the front page. Nothing floats; everything sits on the bench.

**Iris page principle (Charles, 2026-11-29): sparse detail first.** The specimen speaks for itself. The run on the bench is the thing; the explanations stay short. The mockup was approved as it stands — keep it so.

## The lens — steam/cyberpunk

Every page is seen through the same lens: steam/cyberpunk. Brass and copper, dark wood and dark metal, neon for the measurement lines. The materials are the vibe — an instrument panel and a workbench, not a showroom. The lens does not change as you go deeper; the table just gets more detailed.

## Page structure (top to bottom, in this order)

1. Masthead — dark charcoal surface
2. The bench — dark charcoal surface, dot grid behind the specimen
3. The three verdicts — warm paper
4. The check library — warm paper
5. Steer — dark charcoal surface
6. Phylax — warm paper
7. Evidence and the journal — warm paper
8. Limits — warm paper
9. Footer — warm paper

No other sections. No hero headline, no gradient, no feature cards, no logo strip, no testimonial carousel, no call-to-action, no "Book a demo" slab.

## Visual system

- Dark surface: charcoal `#242724` — the table itself (dark wood and dark metal). Used for the masthead, the bench, and the Steer section.
- Reading surface: warm paper `#F4F0E6` — the paper and drawings laid on the table. Used for the verdicts, the check library, Phylax, evidence and the journal, limits, and the footer.
- Brass `#B08D57` — instruments, edges, and hardware on the table.
- Neon measurement line `#2DE1C2` — measurement lines and dimension marks. Neon is used only for measurement, never for decoration. The dimension lines under claim and read-back are a bare neon line on the paper — no dark strip behind them.
- Incorrect label and its rule: dark oxide red `#803F31`.
- Dates and links: muted pine `#345746`.
- Diagram labels and connection points on the dark surface: burnt copper `#D5A780`.
- Reading text: Source Serif 4.
- Values, timestamps, captions, and diff annotations: IBM Plex Mono.
- Fine rules separate sections. Generous margins. Far fewer bordered boxes than a typical product page.
- A faint dot grid behind the bench area, in a warm-paper tone — a fine, regular, non-distracting ground, like a drafting surface. It sits behind the bench only, not across the whole page.
- Static. Do not animate the explanation into existence. No autoplaying intro, no motion on the specimen.

## Section 1 — Masthead

- Background: charcoal `#242724`.
- Content, in this order:
  - Site name, as a riveted brass nameplate: `The Athanor`
  - Site navigation: `Drafting Table`, `Iris` (current page), `IDE`, `Notebook`, `Methods`
- `Drafting Table` is the front page tab, and links to the front page (`index.html`). `Iris` links to this page (`iris.html`) and is marked as the current page. `IDE`, `Notebook`, and `Methods` link to their intended pages (`ide.html`, `notebook.html`, `methods.html`); those pages are not yet built, so the links point to their intended paths and will resolve when the pages exist.
- A brass ruler strip runs below the masthead.

## Section 2 — The bench

- Background: charcoal `#242724`, with the faint dot grid behind the specimen area. This is the verification bench — a full verification run laid out on it, as three paper slips clipped to the bench.
- Run header, in monospace, above the slips:
  - Run identifier: `RUN 9f3c1a77`
  - Run status: `3 claims checked · run paused`
- Three paper slips, side by side, each clipped to the bench with a brass clip. Each slip shows one claim, its read-back, and its verdict. A bare neon dimension line separates the claim from the read-back on each slip.
  - **Claim 1:**
    - Claim: `I saved the mode as `review` in `mode.txt`.`
    - Read-back label: `Read-back`
    - Read-back: `The file contains `draft`.`
    - Verdict: `Incorrect` (oxide red `#803F31`)
    - Verdict note: `Iris pauses the run`
  - **Claim 2:**
    - Claim: `I created `queue.sqlite` with the jobs table.`
    - Read-back label: `Read-back`
    - Read-back: `The table exists, with the expected columns.`
    - Verdict: `Correct` (muted pine `#345746`)
  - **Claim 3:**
    - Claim: `I sent the report to the API.`
    - Read-back label: `Read-back`
    - Read-back: `No trace in the journal. No local proof the report left.`
    - Verdict: `Unverified` (brass `#B08D57`)
- Bench footer, in monospace, below the slips: `1 correct · 1 incorrect · 1 unverified`
- On a narrow screen, stack the three slips in reading order (Claim 1, Claim 2, Claim 3). Keep the claim, read-back, and verdict visible on each slip without interaction.

## Section 3 — The three verdicts

- Background: warm paper `#F4F0E6`.
- Section index: `01 — THE VERDICTS`
- Lede, large and bold: `Incorrect is not Unverified.`
- Intro paragraph:
  > Every claim an agent makes about its own work gets read back against what actually happened, and the read ends in one of three verdicts. Two of them sound alike and mean opposite things, so they are kept apart.
- Three rows, one per verdict, each with the verdict stamp and a heading and paragraph:
  - **Correct** (muted pine stamp)
    - Heading: `The claim matches the read-back.`
    - Body: `Iris read the thing the agent said it changed — the file, the table, the setting — and found what the claim said would be there. The run continues.`
  - **Incorrect** (oxide red stamp)
    - Heading: `The claim does not match what happened.`
    - Body: `The read was done, and it disagrees with the claim. The file says `draft` where the agent said `review`. This is a finding, not a gap: something was stated that is not so, and Iris pauses the run rather than let later work build on it.`
  - **Unverified** (brass stamp)
    - Heading: `The read could not be done.`
    - Body: `There was nothing local to read back — no journal entry, no artefact, no proof either way. Unverified is not a softer Incorrect. It says the claim stands unchecked, and Iris tells you so instead of guessing.`

## Section 4 — The check library

- Background: warm paper `#F4F0E6`.
- Section index: `02 — THE CHECK LIBRARY`
- Heading: `A check is a rule written so it can fail`
- Body paragraph:
  > Verdicts do not come from an opinion about the run. They come from checks: named rules, each one stating what "correct" is in a form that can be tested against the machine. If the state of the machine can satisfy the rule and can also break it, the rule is a check. If it can only ever pass, it is decoration.
- Example check block (dark, on the paper), labeled `Check · file-contains`, showing the check in monospace:
  ```
  check  file-contains
  given  mode.txt
  must   contain exactly "review"
  fail   → Incorrect, pause the run
  ```
- Body paragraph:
  > Writing a check means stating "correct" in checkable form: not "the configuration looks right," but which file, which value, which columns, which state — the exact thing the read-back will be compared against. The claim is then judged against the check, not against the agent's account of itself.
- Intro line: `The profiles so far, each a set of checks aimed at one kind of harm:`
- Three profiles, each a row with the profile name, the tag `Profile`, and a description:
  - **secrets** — `Keys and credentials stay out of files, output, and evidence — and a claim that they were handled safely can be read back.`
  - **session-revocation** — `When a session is revoked, it is revoked: the token no longer works, and the check proves it by trying.`
  - **upload-containment** — `An upload lands where it was told to land, at the size it was told to be, and nowhere else on the machine.`

## Section 5 — Steer

- Background: charcoal `#242724`.
- Section index: `03 — STEER`
- Heading: `Control before confirm`
- Body paragraphs:
  > Verification reads a run after each step. Steering acts during it. Before Iris confirms anything, you can redirect the run: narrow what the agent may touch, change the destination of a call, or hold a step until you have looked at it yourself.
  >
  > That is why Steer comes before Verify. A verdict can only report what already happened; a steer can still change it. Confirmation is the last act of a run, not the first.
- Emergency stop plate, beside the text, bordered in oxide red with a double rule:
  - Heading: `EMERGENCY STOP`
  - Body: `The emergency stop ends the run where it stands — no further calls, no tidy finish. What was already journaled stays journaled, so the stopped run can still be read back and accounted for.`

## Section 6 — Phylax

- Background: warm paper `#F4F0E6`.
- Section index: `04 — PHYLAX`
- Heading: `The one who watches the post`
- Body paragraph:
  > Phylax is a hardened Daemon, kept small, kept separate, built on the assumption that the thing it watches may not cooperate.
- Intro line: `While a run is live, Phylax watches two things in the background:`
- Two watch items, side by side:
  - **The process tree** — `Every process the agent starts, and everything those processes start in turn — so work cannot quietly step outside the run by spawning a child nobody is watching.`
  - **The network** — `Every connection the run attempts: where it goes, and whether that destination is one the run was allowed. A call to somewhere new is seen when it is made, not reconstructed later.`

## Section 7 — Evidence and the journal

- Background: warm paper `#F4F0E6`.
- Section index: `05 — EVIDENCE AND THE JOURNAL`
- Heading: `Written before the call`
- Body paragraphs:
  > The journal entry for a call is written *before* the call is made — what is about to happen, recorded while it can still be stopped. A record written afterwards could describe a tidier run than the one that occurred; a record written beforehand cannot.
  >
  > From the journal, Iris assembles evidence packs: signed, hash-chained so that removing or altering an entry breaks the chain, and metadata only — no message bodies, no keys. The ledger records what happened. It does not carry the contents of what happened.
- Ledger specimen, in monospace, four lines:
  ```
  09:41:07 journal.write  call → file.write mode.txt  #a41f…
  09:41:07 phylax.watch   process tree +3 · net → api.example  #b902…
  09:41:08 verify.read    mode.txt = "draft" ≠ claim "review"  #c77d…
  09:41:08 verdict        Incorrect · run paused  #d310…
  ```
  The ledger specimen is illustrative. The journal entry for the mode.txt write is the one from Claim 1 — it must match the bench run above, not invent a different call.

## Section 8 — Limits

- Background: warm paper `#F4F0E6`.
- Section index: `06 — LIMITS`
- Heading: `What Iris cannot verify`
- Intro paragraph:
  > Iris reads back what is on the machine in front of it. That is the whole of its reach, and the limits follow from it, plainly:
- Three limits, as a list:
  - **Remote effects stay Unknown** unless local proof establishes them. A report sent to an API either leaves a local trace that can be read, or it is Unverified — Iris will not take the agent's word, or its own hope, for what happened on someone else's server.
  - **A read can only cover what exists.** If nothing was journaled and nothing was left on disk, there is nothing to check a claim against, and the honest verdict is Unverified.
  - **A check covers what it states.** A claim outside every written check has not been verified, however reasonable it sounds. Coverage grows one named, failable rule at a time.

## Section 9 — Footer

- Background: warm paper `#F4F0E6`.
- One quiet line: the site name `The Athanor` and the section links `Drafting Table · Iris · IDE · Notebook · Methods`.
- The site name links to the front page (`index.html`). The section links point to their pages (`index.html`, `iris.html`, `ide.html`, `notebook.html`, `methods.html`); `ide.html`, `notebook.html`, and `methods.html` are not yet built, so those links point to their intended paths and will resolve when the pages exist.

## Links — rules

- Every underlined reference that looks like a link must go to a real destination. A link that looks clickable but does nothing is a defect.
- The masthead and footer links point to the site's pages, as listed in sections 1 and 9. The IDE, Notebook, and Methods pages are not yet built; their links point to their intended paths (`ide.html`, `notebook.html`, `methods.html`) and will resolve when those pages are built. Do not remove these links or replace them with inert placeholders.
- Do not add links to destinations not named in this spec.

## Content rules

- Professional only. No personal details, no real name anywhere on the site, no religious or spiritual content.
- The bench run, the ledger specimen, and the times are illustrative.
- Mythical feel comes from materials and spatial language only: house, threshold, workshop, observatory, archive, ledger, witness, instrument, forge, chamber, journal, specimen, mechanism, drafting table, worktable, workbench, brass, copper, dark wood, dark metal, neon measurement lines. Do NOT use runes, halos, temples, occult geometry, divine figures, tarot aesthetics, astronomical mysticism, or faux-medieval typography.
- Incorrect ≠ Unverified gets first-page status on this page too: it is the lede of section 3, and all three verdicts appear in the bench run (section 2).
- Artifacts are the trust signals, not personalities: timestamps, revision identifiers, example journals, method names, release numbers, citations, definitions, known limitations, links outward. No founder-profile trust signals.
- Mockup scaffolding stays out of the final page. The mockup used no scaffolding labels, and the final page keeps it that way — the table is structure and materials, never announced in copy. No labels that describe the page's own design.

## Out of scope

- This spec covers the Iris page only. No other pages. The site architecture (every page a worktable, progressively more detailed) and the steam/cyberpunk lens are defined here so the later pages follow the same shape — each later page gets its own spec, same flow.
- No website code beyond the Iris page. No commit or push of the live site is part of this spec; the implementation step decides that.
