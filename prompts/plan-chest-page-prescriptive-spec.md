# Plan Chest page — prescriptive spec (The Athanor)

## Page identity

- File: `website/the-athanor/plan-chest.html`
- Title: `Plan Chest · The Athanor`
- The Plan Chest page is the flat-file cabinet — the blueprint behind The Athanor. The seven steps, the gates, and the checks — kept on file.
- Nav position: Plan Chest sits last. Nav order, all pages: Drafting Table, Iris, Mars, Asclepius, IDE, Notebook, Methods, Plan Chest.

## Shared system (same as Iris, Mars, Asclepius, IDE, Notebook, Methods)

- Palette: charcoal `#242724`, warm paper `#F4F0E6`, oxide red `#803F31`, muted pine `#345746`, burnt copper `#D5A780`, brass `#B08D57`, neon measurement line `#2DE1C2` (measurement lines only).
- Type: Source Serif 4 for prose and headings; IBM Plex Mono for annotations, labels, and values.
- Materials: brass nameplate ("The Athanor"), brass ruler strip under the masthead, paper slips on a charcoal field, dot grid behind the specimen area only, bare neon dimension lines (no charcoal strip, no label on the line).
- No hero headline, no gradient, no CTA, no animation, no card grid.
- No scaffolding labels. The words "ON THE TABLE", "SCRATCH PAPER — FOR REVIEW", and "Research concept" never appear.
- No real name anywhere on the page. No grant material. No Voyager imagery — no picture of Voyager, no Golden Record image, nothing presented as a presentation.
- Footer separators are plain `·` text between links, not `<span>` wrappers.
- This page DEFINES the L1–L5 ladder. The "Autonomy (L1 to L5)" box below is required here.

## Sections, in order

### 1. Masthead

- Brass nameplate: `The Athanor`
- Nav, in order: Drafting Table (`index.html`), Iris (`iris.html`), Mars (`mars.html`), Asclepius (`asclepius.html`), IDE (`ide.html`), Notebook (`notebook.html`), Methods (`methods.html`), Plan Chest (`plan-chest.html`, current page, `aria-current="page"`)
- Brass ruler strip under the masthead.

### 2. Intro

- Heading (h1): `Plan Chest`
- Intro paragraph, exact: `The blueprint behind The Athanor. The seven steps, the gates, and the checks — kept on file.`

### 3. Specimen — The Drawers

A paper slip on the charcoal field, above a dot grid, with neon dimension lines above and below it. Heading (h2), exact: `The Drawers`

A cabinet of seven drawers, one per step. Each drawer is a `details`/`summary` element: the summary shows the drawer number (`01`–`07`, mono) and the step name; opening it reveals the drawer check. The first drawer (Station first) starts open. The rest start closed. Drawers open and close by click and by keyboard.

Drawer checks, exact:

- `01` Station first — check `station-first`: `fails when you start work without naming the decisions, specs, and checks you read.`
- `02` Plan gate — check `plan-gate`: `fails when you write code for a 2+ module change before the human approves the plan; fails when the plan does not name the files, the order, the risks, and what is out of scope.`
- `03` Spec — check `spec`: `fails when there is no spec file; fails when the spec contains implementation detail; fails when the acceptance criteria are not checks that can fail.`
- `04` Test first — check `test-first`: `fails when you implement before the human reviews the test; fails when the test-writer and the implementer are the same agent.`
- `05` Implement — check `implement`: `fails when the prompt describes the task instead of the outcome; fails when the work counts as done without the human explaining it back (learn mode) or reviewing it (ship mode).`
- `06` Review pass — check `review-pass`: `fails when the review does not name specific risks; fails when no falsifying test is produced; fails when an unplanned file is found and not flagged.`
- `07` Ledger — check `ledger`: `fails when the result is not filed with the commit hash, push result, and test results; fails when a live-use miss is found and not logged the same day.`

Each check is a named condition that can fail — never a question.

### 4. Reference — the seven steps

Warm paper background. The seven steps sit in a numbered chain beside the L1–L5 box on desktop (steps wider, box narrower), stacked on phones.

#### 4a. The seven steps

Heading (h2), exact: `The seven steps`

An ordered list, numbered `01`–`07`, in a chain down the page. Each step has its heading, its plain-words description, and its check (same check text as the drawer for that step):

- `01` Station first — `Read the dharma — the rules, decisions, and checks on file — before touching the work. Name what you read.`
- `02` Plan gate — `For work that touches two or more modules, write the plan before writing code. List the files, order of work, risks, and what is out of scope. The human approves the plan. Small tasks skip the plan gate.`
- `03` Spec — `Keep one spec file per feature. Use a few hundred words to state what the feature does, its success criteria, and its non-goals. Leave implementation details out.`
- `04` Test first — `Write a test and show that it fails before implementation. Show it to the human for review. A different agent implements the change after the human approves the test.`
- `05` Implement — `Describe the outcome the model should produce. The model builds it. In ship mode, the human reviews the result. In learn mode, the work is complete once the human explains the result in their own words.`
- `06` Review pass — `Review the work once for specific security risks, edge cases, and efficiency. Ask for a test that could prove the change wrong. Flag any file outside the approved plan, especially a new file created by splitting existing code.`
- `07` Ledger — `File the commit hash, push result, and test results. Log any problem that the checks missed in live use on the day it is found.`

The word "dharma" is glossed once, in step 1, as above: "the rules, decisions, and checks on file". Do not add any other gloss or definition of dharma.

#### 4b. Autonomy (L1 to L5)

Heading (h3), exact: `Autonomy (L1 to L5)`

A labeled-rows box, exact:

- L1 — `Read only. The machine reads, never changes anything.`
- L2 — `Local edits and test runs. No commit, no push.`
- L3 — `Commit and push named files only — never everything at once, never secrets or build outputs.`
- L4 — `Open a pull request, file a prompt, or update a branch.`
- L5 — `Merge, send, or publish. Always the human's word. The machine assists.`

### 5. The gates

Heading (h2), exact: `The gates`

Two paragraphs, exact, in order:

- `Each step has a check that can fail. When a check fails, the chain stops and the work goes back to that step.`
- `The human writes the plan and spec and judges the work. At L5, the human alone decides whether to merge, send, or publish. The machine assists.`

### 6. The Two Tongues

Heading (h2), exact: `The Two Tongues`

Two columns on desktop (human words wider, machine checks narrower), stacked on phones.

Human words — heading (h3), exact: `Human words`. Two paragraphs, exact, in order:

- `A model coming to the work cold has to read a message with no shared language. Imagine arriving in 3000 BC and meeting an Egyptian who communicates only in hieroglyphs.`
- `The blueprint lets the model read the work without prior context, and the human can read what the model writes back.`

Machine checks — heading (h3), exact: `Machine checks`. One paragraph, exact:

- `The Machine Scroll — the database where the same blueprint is kept as structured records — keeps the same blueprint in a form a model can read. Each check has a name and a condition that can fail.`

The "Machine Scroll" is glossed once, in that paragraph, as above: "the database where the same blueprint is kept as structured records". Do not add any other gloss or definition of the Machine Scroll.

Record counts under the machine-checks paragraph, exact:

- Decisions — `65`
- Requirements — `70`
- Checks — `70`

### 7. Related pages

Heading (h2), exact: `Related pages`

A labeled-rows shelf, exact:

- Methods (`methods.html`) — `States the rules that the Plan Chest keeps on file.`
- IDE (`ide.html`) — `Shows the blueprint in use at the worktable.`
- Notebook (`notebook.html`) — `Records the research carried out using this method.`

### 8. Footer

- Footer name link: `The Athanor` → `index.html`
- Footer nav, in order: Drafting Table, Iris, Mars, Asclepius, IDE, Notebook, Methods, Plan Chest (current page) — same targets as the masthead nav.
- Footer separators are plain `·` text between links.

## Links (all targets)

- `index.html` — Drafting Table
- `iris.html` — Iris
- `mars.html` — Mars
- `asclepius.html` — Asclepius
- `ide.html` — IDE
- `notebook.html` — Notebook
- `methods.html` — Methods
- `plan-chest.html` — Plan Chest (this page)

## Rules for the implementer

- Copy is exact. Do not reword, shorten, or smooth any prescribed sentence. The deslopified wording above is final.
- The drawers are the specimen: seven `details`/`summary` drawers, first open, the rest closed. The numbered chain is the reference: steps `01`–`07` in order, each with its check beside the L1–L5 box on desktop.
- All links are sibling-relative. No `../` links anywhere on this page.
- Do not use the sentence "The workflow drawing ties each instruction to the check that goes with it" anywhere on this page. There is no workflow drawing on this page.
- Do not change any other file. Front page, Iris, Mars, Asclepius, IDE, Notebook, and Methods pages stay byte-for-byte as they are.
