# Machine Scroll — Core Concepts

The four ideas the Machine Scroll is built on. Plain words, no fluff.

## 1. The Elder Scroll analogy

In Skyrim, the Elder Scrolls are pieces of a dead god. Open one without the proper ritual with the elder moths and you just see a bunch of lines — all of the information is too complex to bear at once. The Moth Priest Dexion Evicus trained for it and still went blind. The Dragonborn reads the scroll and does not go blind. The Dragonborn is lucky.

The agentic version of the same problem: dump the full context on a model — the whole codebase, every rule, all the history — and it just sees lines. It cannot parse the flood. The failure mode is hallucination, missed constraints, wrong assumptions, preventable mistakes.

Evidence it is real: the curated run beat the full-context dump on a prescriptive task (0 fix batches vs 1). The full-context dump has to be bounded to the spec, rules, and decisions for the task. Compute is not free, and neither is attention.

The field has a name for it now: context engineering. The measurements back the metaphor. Chroma's 2025 study tested 18 frontier models and every one got worse as the context filled (context rot). Similar-but-irrelevant text misleads the model (distractor interference). A critical instruction buried in the middle of a 100-file dump is effectively weaker than the same instruction at the end. The goal is not maximal context but the smallest set of high-signal tokens that makes the next action correct. "Curate, don't dump."

The sharpest statement of the problem: "The agent isn't broken. The system around the agent is broken." If the codebase, the context, and the guardrails are messy, the agent will be messy too. The problem is the system, not the agent.

The Dragonborn (the coordinator) is lucky and can bear it. Luck is not a system. Evicus trained for it and still went blind. The workflow cannot depend on luck.

The Machine Scroll is the scroll made bearable. The model does not read the whole vault. It reads the scroll — the vision, tokenized into structured records — and the scroll points at exactly the dharma it needs for this task.

## 2. The seven steps

Each step has a check that can fail. A step whose check fails stops the chain and sends the work back.

**Step 1 — Station first.** Read the dharma for this task before touching the work. Name what you read.
Check: **station-first**. Fails when you start work without naming the decisions, specs, and checks you read for this task.

**Step 2 — Plan gate.** For a change touching 2+ modules: plan first, no code yet — files, order, risks, out of scope. Charles approves the plan. Small tasks skip the gate.
Check: **plan-gate**. Fails when you write code for a 2+ module change before Charles approves the plan.

**Step 3 — Spec.** One spec file per feature, `specs/<feature>/requirements.md`, a few hundred words max. What it does, acceptance criteria, non-goals. No implementation detail.
Check: **spec**. Fails when there is no spec file for the feature, or when the acceptance criteria are not checks that can fail.

**Step 4 — Test first.** Write the failing test, show it, Charles reviews the test, then implement. One test at a time. The test-writer is never the implementer.
Check: **test-first**. Fails when you implement before Charles reviews the test, or when the test-writer and the implementer are the same agent.

**Step 5 — Implement.** Describe the outcome, not the task. The model builds it. Altitude with teach-back: "make the watcher pass the suite," not "write this function." Then Charles explains it back in his own words before it counts as done.
Check: **implement**. Fails when the prompt describes the task instead of the outcome.

**Step 6 — Review pass.** One review naming specific risks (security, edge cases, efficiency). Not a generic "review this." Falsification: ask for a test that proves the implementation wrong — boundary, concurrency, retry, timeout, invalid input, partial failure, race conditions. Unplanned-files check: did the change create a file that was not in the approved plan, or split existing code into a new file that was not planned?
Check: **review-pass**. Fails when the review does not name specific risks, or when no falsifying test is produced, or when an unplanned file is found and not flagged.

**Step 7 — Ledger.** File the result: commit hash, push result, test results. Log any live-use miss the same day in the mistakes log, with cause and lesson.
Check: **ledger**. Fails when the result is not filed with the hash, push result, and test results, or when a live-use miss is not logged the same day.

## 3. Rules as checks

Never give an agent a vague instruction ("don't handle impossible edge cases", "keep it clean"). State it as a check that can fail, and name the check.

Example: every branch must have a test that reaches it; a guard with no reaching test gets deleted.

If a rule cannot be written as a failing check, it is not a rule yet, it is a wish. Do not follow a wish as if it were a rule.

This is the load-bearing principle. Every rule in the Machine Scroll is a check that can fail, with the check named. The seven steps above are checks. The cost rules are checks. The proxy contract is checks. The naming bans are checks (the banned thing either appears or it does not).

A human must always be the one to make the decision, the machine is an assistant, not an arbiter. L5 (merge, send, publish) is always Charles's word. You do not decide. You prepare, you check, you file. Charles decides.

## 4. The context gap

Human language is lossy for agents. Prose is ambiguous — the same sentence reads two ways, and the agent has to guess which you meant. That is the context gap: the distance between what a human means and what an agent understands from human language.

Structured data narrows the gap. A field named `fails_when` with an explicit value doesn't need interpreting the way a paragraph does. Structured records make boundaries explicit and permit deterministic external validation; whether a model follows them more reliably is empirical. Structured state breaks loudly instead of drifting silently.

The analogy: a Python parser tokenizes source code into tokens the computer can process. The tokenizer turns ambiguous text into discrete, typed tokens (NAME, OP, NUMBER). The parser turns tokens into a tree with explicit structure. The machine doesn't guess — the structure is explicit. The Machine Scroll does the same for a vision: it tokenizes the vision into structured records (decisions, checks, rules, each with named fields) that the agent can process without guessing what a sentence means.

The honest limit: JSON is not machine language in the same sense as bytecode. The agent still reads the JSON as text and still has to interpret the values inside it — and those values are still English prose. The gap narrows. It does not close. The best form is both: the JSON for precision (the checks, the decisions, the structure) and the Markdown for the reasoning and the meta-context. And the human review (L5) and the Verify check still matter. Context engineering raises the odds. It guarantees nothing.

A human civil engineer takes years to build the meta-context of the building — the feel for how the parts fit, what matters, what the building is for. That understanding manifests in humans slowly, through experience. The Machine Scroll feeds that same concept to a robot directly, in a form it can read now, so it does not have to accumulate it slowly. That is why the big picture comes first, and why it is not a summary to skip.

## 5. The current database and its purpose

The current database is the Iris Implementation Database. It is the robot source of truth for Iris — the single place where the vision, the instructions, and the information live in agentic language. Two sources exist and only two: the human explainer (plain words, for a person to read) and this database (agentic language, for an implementer to follow). This is the robot one. Do not create a third source.

It lives in two forms, same truth:
- **The Markdown** (`iris-implementation-database.md`) — human-readable prose, the reasoning and the meta-context.
- **The JSON** (`iris-implementation-database.json`) — structured records the agent can parse (79 decisions, 7 steps, 19 steals, 326 lessons, 16 mistakes, all with named checks and `fails_when` conditions).

It has four parts:
- **Part 1 — the big picture (meta-context).** What Iris is, what it does, what it is for, the finished vision, the civil engineer rule, negative space, uniqueness, and what Iris is not.
- **Part 2 — the instructions.** L5, the seven steps, autonomy L1–L5, prompt kinds, delegation, Co-Work safeguards, challenge the frame, rules as checks, falsification, find the broken step, teach-back, study-buddy, efficiency, where to file.
- **Part 3 — the information.** All the design decisions (dated), the build order, Verify rules (cost rules, proxy contract, check library, live drills), the daemon, Steer, the swarm map, rehabilitation (violin player, dye data, encoder, rewind), the steals, the schema (six tables: Decisions, Specs, Checks, Tasks, Mistakes, Steals), and the mistakes log rule.
- **Part 4 — henceforward.** How new decisions and implementations get added (dated, with checks named), how a lesson graduates to a rule only on Charles's word, no third source, and keeping it current.

Its purpose: so an implementer entering the station knows what Iris is, what it does, what it is for, the instructions, AND the information they need to follow those instructions — not just their slice. A civil engineer knows their cut, and they know the building it goes into. The database is what gives the agent both. It runs through, including all design decisions and implementations henceforward — every new decision and every new implementation goes here, in agentic language, dated, with its check named. That is how the meta-context stays current.

## 6. Vocabulary

Terms the Scroll uses with a fixed meaning. Each entry names the record that defines it. When a new term is coined, it gets an entry here.

- **Horizon.** The background of pre-understanding a reader brings — what they already know, assume, and expect. Understanding happens when horizons meet. (LES.fusion-of-horizons)
- **Fusion of horizons.** Gadamer's term: understanding is the text's horizon and the reader's horizon meeting and becoming a wider one. An agent with no shared context has no horizon to bring, so the artifact must supply its own. (LES.fusion-of-horizons)
- **Horizon failure.** When two parties use the same words but their horizons differ, so the meaning differs, and each side fills the gap with a plausible story. Misunderstanding is a horizon failure, not a logic failure. (LES.misunderstanding-is-a-horizon-failure)
- **Plausibility over accuracy.** Weick's sensemaking: people (and agents) settle for a plausible story they can act on over an accurate one they cannot. An artifact must be clear enough that the plausible reading IS the correct reading. (LES.plausibility-over-accuracy)
- **Horizon is prior.** Shared understanding comes before coordination at scale. You cannot coordinate at scale if the individual pairs do not share understanding. (LES.horizon-is-prior)
- **Weick (Karl Weick).** Organizational theorist. Sensemaking: people make sense of ambiguous situations by selecting cues and building a plausible story they can act on, settling for plausibility over accuracy. Source: Sensemaking in Organizations (1995). His idea in the project: the sensemaking half of the thesis — models fill gaps with plausible stories, the way people do. (LES.plausibility-over-accuracy)
- **Gadamer (Hans-Georg Gadamer).** Philosopher of hermeneutics. Understanding is fusion of horizons: the text's horizon and the reader's horizon meet and become a wider one. Source: Truth and Method (1960). His idea in the project: the interpretation half — shared understanding needs an interpretive layer, not just shared state. (LES.fusion-of-horizons)
- **Wiener (Norbert Wiener).** Founder of cybernetics. Control and communication in machines and living things: feedback loops, constraints, and the human use of human beings. Source: The Human Use of Human Beings (1950; 2nd ed. 1954). His idea in the project: the control and feedback leg — Iris verifies, it does not govern; feedback is verify. (LES.constraints-not-preferences, LES.iris-verifies-it-does-not-govern, LES.feedback-is-verify)
