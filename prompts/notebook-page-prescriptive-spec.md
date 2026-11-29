# Notebook page — prescriptive spec (The Athanor)

## Page identity

- File: `website/the-athanor/notebook.html`
- Title: `Notebook · The Athanor`
- The Notebook page is the research notebook — the logbook, open beside the table. Every other page is built from the notebook. The page is a dated ledger of the research, in the order it happened, with a page index at the top so a reader can trace a page back to the research that built it.
- Nav position: Notebook sits between IDE and Methods. Nav order, all pages: Drafting Table, Iris, Mars, Asclepius, IDE, Notebook, Methods.

## Shared system (same as Iris, Mars, Asclepius, IDE)

- Palette: charcoal `#242724`, warm paper `#F4F0E6`, oxide red `#803F31`, muted pine `#345746`, burnt copper `#D5A780`, brass `#B08D57`, neon measurement line `#2DE1C2` (measurement lines only).
- Type: Source Serif 4 for prose and headings; IBM Plex Mono for annotations, dates, and values.
- Materials: brass nameplate ("The Athanor"), brass ruler strip under the masthead, paper slips on a charcoal field, dot grid behind the specimen area only, bare neon dimension lines (no charcoal strip, no label on the line).
- No hero headline, no gradient, no CTA, no animation, no card grid.
- No scaffolding labels. The words "ON THE TABLE", "SCRATCH PAPER — FOR REVIEW", and "Research concept" never appear.
- No real name anywhere on the page. No grant material.
- Footer separators are plain `·` text between links, not `<span>` wrappers.
- The "Feeds" lines use plain `·` text between links.

## Sections, in order

### 1. Masthead

- Brass nameplate: `The Athanor`
- Nav, in order: Drafting Table (`../index.html`), Iris (`../iris.html`), Mars (`../mars.html`), Asclepius (`../asclepius.html`), IDE (`../ide.html`), Notebook (`#notebook`, current page), Methods (`../methods.html`)
- Brass ruler strip under the masthead.

### 2. Intro

- Heading (h1): `Notebook`
- Intro paragraph, exact: `The research log behind The Athanor. Each entry records a finding and names the pages it informs.`

### 3. Page index slip ("Research by page")

A paper slip at the top of the specimen area, above the ledger. Heading (h2), exact: `Research by page`

The index maps each page to its entries. Each entry name is a jump link to that entry in the ledger (anchor links). The mapping, exact:

- Iris → Sentinel (`#sentinel`)
- Mars → Mars research (`#mars`), Sentinel (`#sentinel`), Qwenx86 (`#qwenx86`)
- Asclepius → Asclepius research (`#asclepius`), Sentinel (`#sentinel`), Qwenx86 (`#qwenx86`)
- IDE → The Machine Scroll (`#scroll`)
- Plan Chest → The Machine Scroll (`#scroll`)

The index shows at a glance that Sentinel and Qwenx86 feed more than one page.

### 4. Ledger

A continuous ruled sheet, one row per entry, date in the left margin, entry on the right. Entries in chronological order:

#### Entry 1 — Qwenx86

- Date in the margin, exact: `26 Nov 2026` (`datetime="2026-11-26"`)
- Heading (h2), exact: `Qwenx86`
- Paragraph 1, exact: `A 64-bit x86 processor compiled into transformer weights matched its reference in 2,000/2,000 lockstep cases over 1.44 million tokens. The computation is deterministic. Qwenx86 includes reference comparison, block verification, a debugger and a journal.`
- Paragraph 2, exact: `Asclepius can use it to check whether a lesion detector catches every divergence after a circuit perturbation. The 2,000 cases and the 1.44M-token run are finite tests, not a mathematical proof.`
- Feeds line, exact: `Feeds Mars · Asclepius` (Mars → `../mars.html`, Asclepius → `../asclepius.html`)

#### Entry 2 — The Machine Scroll

- Date in the margin, exact: `28 Nov 2026` (`datetime="2026-11-28"`)
- Heading (h2), exact: `The Machine Scroll`
- Paragraph 1, exact: `The implementation database holds the machine copy of the Iris design; the vault holds the human copy. It records 52 checks, 52 requirements, 20 decisions, 7 steps and 16 steals.`
- Paragraph 2, exact: `Markdown is canonical. JSON is generated deterministically from it.`
- Feeds line, exact: `Feeds IDE · Plan Chest` (IDE → `../ide.html#blueprint`, Plan Chest → `../plan-chest.html`)

#### Entry 3 — Mars research

- Date in the margin, exact: `29 Nov 2026` (`datetime="2026-11-29"`)
- Heading (h2), exact: `Mars research`
- The two stages sit side by side on desktop (two columns), stacked on phones.
- Stage 1, heading (h3), exact: `Stage 1 · GPT Deep Research`
- Stage 1 paragraph, exact: `Report A revised the first run. Report B came from a fresh session and covered more threats, including 1,600+ exposed ARTEX consoles, Microsoft's October spray, Halluci-Action and False Success.`
- Stage 2, heading (h3), exact: `Stage 2 · Gemini review and build plan`
- Stage 2 paragraph, exact: `The review verified a host-alias cap bypass. It examined collateral writes, a gap in pre-call journaling and a conflict with ControlArena: ControlArena's monitor emits suspicion scores, which Iris forbids. The plan recorded 8 attack patterns, 4 check shapes and 5 build slices.`
- Feeds line, exact: `Feeds Mars` (Mars → `../mars.html`)

#### Entry 4 — Asclepius research

- Date in the margin, exact: `29 Nov 2026` (`datetime="2026-11-29"`)
- Heading (h2), exact: `Asclepius research`
- The two runs sit side by side on desktop (two columns), stacked on phones.
- Run 1, heading (h3), exact: `Run 1 · Repair architecture`
- Run 1 paragraph 1, exact: `GPT Deep Research ranked repairs from least invasive to most invasive. Retry or replan first, then rollback, external-state repair and adaptation. Reserve weight editing for narrow cases.`
- Run 1 paragraph 2, exact: `The verdicts are Fixed, Not fixed and Cannot tell. The run defined the Diagnosis Record contract and 6 repair cage boundaries, made the no-kill rule an invariant and identified 9 threats.`
- Run 2, heading (h3), exact: `Run 2 · Violin player mechanics`
- Run 2 paragraph 1, exact: `Establish how to tell whether a repair worked before editing weights. Try context or state repair with IKE first, then SERAC, LoRA/PEFT, AlphaEdit, ROME/MEMIT and MEND. Broad fine-tuning comes last.`
- Run 2 paragraph 2, exact: `Causal localization cannot predict where to edit. The run proposed 3 concentric test batteries and Qwenx86 as a testbed.`
- Feeds line, exact: `Feeds Asclepius` (Asclepius → `../asclepius.html`)

#### Entry 5 — Sentinel

- Date in the margin, exact: `29 Nov 2026` (`datetime="2026-11-29"`)
- Heading (h2), exact: `Sentinel`
- Paragraph 1, exact: `Shin reported that a 9B watcher used telemetry to read a 27B model's intent. It beat the supervised 27B linear probe with 93.3% balanced accuracy, 0.948 AUROC and 63.1% recall at 5% FPR, using zero hack labels.`
- Paragraph 2, exact: `The reported scaling law estimates about N^0.58 watcher parameters for an N-parameter model. The watcher uses free target token probabilities and 2 late residual-stream taps. Iris watches the agent's actions. Sentinel is filed as steal #16 in the implementation database.`
- Feeds line, exact: `Feeds Iris · Mars · Asclepius` (Iris → `../iris.html`, Mars → `../mars.html`, Asclepius → `../asclepius.html`)
- Credit line, immediately after the Feeds line, in the same annotation/mono style, exact: `By Shin — Sentinel · lookatmyquant.com · GitHub`
  - `Sentinel` links to `https://lookatmyquant.com/sentinel/` (his work)
  - `lookatmyquant.com` links to `https://lookatmyquant.com` (his dev page)
  - `GitHub` links to `https://github.com/ShinMegamiBoson` (his GitHub)
  - All three links sit together in this one credit line, at the end of the Sentinel entry. No other entry carries a credit line.

### 5. Footer

- Footer name link: `The Athanor` → `../index.html`
- Footer nav, in order: Drafting Table, Iris, Mars, Asclepius, IDE, Notebook (current page), Methods — same targets as the masthead nav.
- Footer separators are plain `·` text between links.

## Links (all targets)

- `../index.html` — Drafting Table
- `../iris.html` — Iris
- `../mars.html` — Mars
- `../asclepius.html` — Asclepius
- `../ide.html` — IDE
- `../ide.html#blueprint` — IDE blueprint section
- `../methods.html` — Methods
- `../plan-chest.html` — Plan Chest (page not built yet; link target is the intended path)
- `#notebook` — this page
- `#sentinel`, `#mars`, `#asclepius`, `#qwenx86`, `#scroll` — ledger entry anchors
- `https://lookatmyquant.com/sentinel/` — Shin's Sentinel work
- `https://lookatmyquant.com` — Shin's dev page
- `https://github.com/ShinMegamiBoson` — Shin's GitHub

## Rules for the implementer

- Copy is exact. Do not reword, shorten, or smooth any prescribed sentence. The deslopified wording above is final.
- Every entry is dated. No empty date margin.
- The Mars and Asclepius entries keep their stages/runs side by side on desktop and stacked on phones.
- The page index jump links must land on the matching entry.
- The Notebook page is not the full reports. It gives each entry a date, a title, a short summary, and the page it feeds — nothing more.
- The Notebook page is not the plan chest. The plan chest shows the blueprint; the notebook records the research that built it.
- Do not change any other file. Front page, Iris, Mars, Asclepius, and IDE pages stay byte-for-byte as they are.
