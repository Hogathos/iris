# Methods page — prescriptive spec (The Athanor)

## Page identity

- File: `website/the-athanor/methods.html`
- Title: `Methods · The Athanor`
- The Methods page is the reference shelf — the method behind The Athanor. How a claim is checked, what the verdicts mean, and the rules the work is done by.
- Nav position: Methods sits last. Nav order, all pages: Drafting Table, Iris, Mars, Asclepius, IDE, Notebook, Methods.

## Shared system (same as Iris, Mars, Asclepius, IDE, Notebook)

- Palette: charcoal `#242724`, warm paper `#F4F0E6`, oxide red `#803F31`, muted pine `#345746`, burnt copper `#D5A780`, brass `#B08D57`, neon measurement line `#2DE1C2` (measurement lines only).
- Type: Source Serif 4 for prose and headings; IBM Plex Mono for annotations, labels, and values.
- Materials: brass nameplate ("The Athanor"), brass ruler strip under the masthead, paper slips on a charcoal field, dot grid behind the specimen area only, bare neon dimension lines (no charcoal strip, no label on the line).
- No hero headline, no gradient, no CTA, no animation, no card grid.
- No scaffolding labels. The words "ON THE TABLE", "SCRATCH PAPER — FOR REVIEW", and "Research concept" never appear.
- No real name anywhere on the page. No grant material.
- Footer separators are plain `·` text between links, not `<span>` wrappers.
- Do not use the term "L5" anywhere on this page. The Plan Chest page itself defines the L5 ladder; this page does not mention it.

## Sections, in order

### 1. Masthead

- Brass nameplate: `The Athanor`
- Nav, in order: Drafting Table (`index.html`), Iris (`iris.html`), Mars (`mars.html`), Asclepius (`asclepius.html`), IDE (`ide.html`), Notebook (`notebook.html`), Methods (`#methods`, current page)
- Brass ruler strip under the masthead.

### 2. Intro

- Heading (h1): `Methods`
- Intro paragraph, exact: `The method behind The Athanor. How a claim is checked, what the verdicts mean, and the rules the work is done by.`

### 3. Specimen — the verification loop

A paper slip on the charcoal field, above a dot grid, with a neon dimension line. Heading (h2), exact: `The verification loop`

Lead paragraph, exact: `Iris checks an agent's claim against what actually happened.`

Four numbered steps, in a row on desktop, stacked on phones:

- `01` Claim — `The agent says what it did.`
- `02` Journal — `Before the call, Iris records what the agent is about to do.`
- `03` Read-back — `Iris independently checks the file, database row, or network call that the claim is about.`
- `04` Verdict — `Iris compares the claim with the read-back and returns one verdict.`

Notes under the steps, exact, in order:

- `The earlier journal entry keeps the later claim from shaping the record.`
- `The verdict rests on evidence outside the claim.`
- `Iris uses a deterministic check and gives the verdict in words. It uses no score, percentage, or model judge.`

### 4. Reference — the verdicts and the Verify card

Warm paper background. The verdicts and the Verify card sit in a pair on desktop (verdicts wider, card narrower), stacked on phones.

#### 4a. The verdicts

Heading (h2), exact: `The verdicts`

The three verdicts sit side by side in three columns on desktop (Direction 2's spread), stacked on phones. Each verdict has its meaning and its consequence:

- Correct (pine green edge) — `The claim matches what happened.` Outcome, exact: `The claim passes this check.`
- Incorrect (oxide red edge) — `The claim conflicts with what happened.` Outcome, exact: `Iris pauses the run and blocks promotion.`
- Unverified (brass edge) — `Iris could not complete the check, or the evidence leaves the claim open.` Outcome, exact: `Iris blocks promotion.`

Notes under the verdicts, exact, in order:

- `The code calls the third verdict Unknown. The human word is Unverified.`
- `Remote effects stay Unverified until local proof establishes what happened.`
- `The agent saying so is not enough to show what happened on a remote service.`

#### 4b. The Verify card

Heading (h2), exact: `Verify card`

Label, exact: `Illustrative example`

Lead paragraph, exact: `Each check produces a verdict and a plain-words digest.`

Fields, exact:

- Claim — `Saved review in mode.txt.`
- Read-back — `The saved file contains draft.`
- Verdict — stamp `Incorrect`
- Why — `The saved value differs from the claimed value. Iris pauses the run.`
- Next step — `Check which mode the file should contain before retrying.`

### 5. The working rules

Heading (h2), exact: `The working rules`

A labeled-rows shelf (term on the left, plain-words line on the right), exact:

- Checks, not vibes — `Name the check for each rule. State what makes the check fail.`
- Falsification in review — `Look for a test that can prove the work wrong. Try a boundary case, concurrent calls, a retry, a timeout, invalid input, or a partial failure.`
- The human decides — `The human writes the spec and plan and judges the work. The assistant advises. The human decides whether to merge, send, or publish.`
- Test-first — `Write a failing test for new behavior before writing the implementation. Use that test to check that the behavior meets the requirement.`
- Least invasive first — `Start with the smallest repair that could work. Escalate only if it does not work. Start with a retry or a replan. Move to rollback, then repair of external state, then adaptation. Reserve weight editing for narrow cases with a clear diagnosis.`

### 6. Related pages

Heading (h2), exact: `Related pages`

A labeled-rows shelf, exact:

- Iris (`iris.html`) — `The instrument that checks claims.`
- Mars (`mars.html`) — `The harness that tests Iris with check shapes, verdicts, and evidence packs.`
- Asclepius (`asclepius.html`) — `The order of repair, starting with the smallest change.`
- IDE (`ide.html#blueprint`) — `The working blueprint in use, with five steps, gates, and checks.`
- Notebook (`notebook.html`) — `The research log and its findings.`
- Plan Chest (`plan-chest.html`) — `The blueprint on file, with seven steps, gates, and checks.`

### 7. Footer

- Footer name link: `The Athanor` → `index.html`
- Footer nav, in order: Drafting Table, Iris, Mars, Asclepius, IDE, Notebook, Methods (current page) — same targets as the masthead nav.
- Footer separators are plain `·` text between links.

## Links (all targets)

- `index.html` — Drafting Table
- `iris.html` — Iris
- `mars.html` — Mars
- `asclepius.html` — Asclepius
- `ide.html` — IDE
- `ide.html#blueprint` — IDE blueprint section
- `notebook.html` — Notebook
- `plan-chest.html` — Plan Chest (page not built yet; link target is the intended path)
- `#methods` — this page

## Rules for the implementer

- Copy is exact. Do not reword, shorten, or smooth any prescribed sentence. The deslopified wording above is final.
- The verdicts keep their side-by-side spread on desktop and stack on phones. The loop steps do the same.
- All links are sibling-relative. No `../` links anywhere on this page.
- Do not use the term "L5" anywhere on this page.
- Do not change any other file. Front page, Iris, Mars, Asclepius, IDE, and Notebook pages stay byte-for-byte as they are.
