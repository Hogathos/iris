# Research-First Website Design for Agentia Mechanici

Agentia Mechanici should not look like an “AI startup landing page.” Its strongest positioning is closer to a **research instrument maker with a working laboratory**: the visitor encounters a precise claim, sees the mechanism immediately, and is then invited deeper into evidence, implementation, and the IDE. That direction fits the technical audience and avoids the generic pattern of oversized slogan → glowing product mockup → feature cards → conversion buttons.

iturn717425image1

The visual reference above is useful because Ink & Switch makes research feel *inhabited*: work is presented as notes, experiments, prototypes, and artifacts rather than a polished wall of marketing. Its homepage describes itself directly as an independent research lab and moves quickly into research areas and featured work, making the work itself the source of credibility. citeturn704631search3turn704631search4

## Core direction

The central design principle should be:

**Show the instrument before describing the institution.**

Within the first viewport, a technically literate visitor should be able to answer four questions without scrolling very far: *What is Iris? What information goes into it? What comes out? Why is the second source independent?* Only after that should the page widen into Agentia Mechanici’s larger thesis and the IDE.

This follows a basic web-reading reality: people tend to scan new pages rather than read them linearly, so the information-bearing nouns and relationships need to be visible immediately. Nielsen Norman Group’s long-running research recommends meaningful subheads, concise paragraphs, and conclusion-first writing; its more recent homepage guidance likewise warns that complexity, unnecessary animation, and delayed taglines make comprehension harder. citeturn888451search1turn888451search2

For Agentia Mechanici, that means the homepage should behave almost like a good research abstract: **problem → mechanism → evidence → scope → artifacts**, not a sales funnel.

## Strongest reference sites

| Rank | Reference | What it does especially well | What Agentia Mechanici should take |
|---|---|---|---|
| **1** | **Ink & Switch** — [inkandswitch.com](https://www.inkandswitch.com/) | The homepage states a research vision, then immediately exposes research areas, essays, lab notebooks, and projects. The site treats prototypes and writing as first-class evidence rather than burying them behind “Resources.” Its project archive also shows the history of experiments, including work that evolved into production software. citeturn704631search3turn704631search4 | **Research as the navigation system.** Let papers, experiments, examples, changelogs, and implementation notes constitute the identity of the site. A visitor should feel that Agentia Mechanici is a place where work is being done, not a brochure describing work elsewhere. |
| **2** | **Oxide Computer Company** — [oxide.computer](https://oxide.computer/) | Oxide makes an unusually complex systems product legible through one concrete proposition—on-prem infrastructure that behaves like public cloud—then supports it with diagrams, console imagery, specifications, security architecture, and operational claims. Its product materials expose the machine rather than merely promising outcomes. citeturn704631search0turn704631search1turn704631search2 | **Industrial specificity.** Use diagrams, logs, states, schemas, sample verdicts, version numbers, and real interfaces. Let the visual identity feel engineered rather than decorated. |
| **3** | **Zed** — [zed.dev](https://zed.dev/) | Zed’s current homepage describes the editor succinctly—speed, collaboration, humans and AI—while keeping the product itself central. Its documentation then gives a clean taxonomy for agents, model access, tools, and workflows instead of treating “AI” as one undifferentiated feature. citeturn704631search7turn704631search9 | **IDE as an environment, not a feature list.** Show the actual workspace, agent threads, evidence, diffs, tools, and review surfaces. Keep the language about building software, not about “unlocking AI productivity.” |
| **4** | **Inspect AI** — [inspect.aisi.org.uk](https://inspect.aisi.org.uk/) | Inspect explains an evaluation system by decomposing it into a few concrete parts—dataset, solver, scorer—and follows that mental model with executable examples. It also makes open source, tooling, supported agents, sandboxes, and actual evaluation catalogs visible. citeturn945530search4turn945530search5 | **Give Iris a three-part mental model.** “Claim → independent read-back → verdict” should be as memorable as Inspect’s basic evaluation anatomy. Put the mechanism before edge cases. |
| **5** | **METR** — [metr.org](https://metr.org/) | METR’s homepage places current research, assessments, evaluation infrastructure, dates, and partnerships close to the surface. Its resource pages link reports directly to evaluation infrastructure and methodology rather than asking the reader to accept institutional authority alone. citeturn945530search0turn945530search2turn945530search3 | **Evidence density.** Use dated research notes, benchmarks, reproducible examples, methodology pages, and clearly labeled limitations. This is especially useful for funders and researchers. |
| **6** | **Temporal** — [temporal.io/product](https://temporal.io/product) | Temporal has to explain a non-obvious infrastructure concept—durable execution. It does so with a concrete developer mental model, code, workflow diagrams, and inspect/replay behavior rather than only business benefits. citeturn945530search7 | **Explain abstractions through state transitions.** Iris should be shown operating on a real run, and the IDE should be shown as a sequence of agent activity, recorded evidence, review, and verification. |
| **7** | **Tailscale** — [tailscale.com](https://tailscale.com/) | Tailscale combines a technically serious product with an unusually human voice. Its current homepage opens with “Maybe don’t put it on the public internet,” then explains the networking model in straightforward terms; its documentation gives the more formal description and security model. citeturn691815search2turn704631search5turn704631search6 | **Personality without theatricality.** A restrained conversational sentence can make technical material hospitable. Humor or warmth should appear in phrasing, not mascots or gimmicks. |
| **8** | **Fly.io** — [fly.io](https://fly.io/) | Fly.io retains a distinct developer voice while discussing hardware-isolated VMs, sandboxes, storage, deployment, and agents. Its site uses colloquial language around very concrete primitives rather than replacing technical information with lifestyle copy. citeturn691815search0turn691815search1 | **Warmth from confidence.** Technical sites can feel inviting when the writer sounds like a knowledgeable host rather than a procurement department. Use this sparingly. |

Two additional references are useful in narrower ways. **Anthropic Research** is worth studying for editorial art direction: its research index mixes technical subject matter with collages, archival/scientific imagery, diagrams, and strong category/date metadata, creating visual richness without making every article look like software UI. citeturn691815search3 **Google Research** is useful for the opposite reason: its homepage clearly distinguishes research areas, publications, projects, datasets, tools, and programs, demonstrating how a large technical corpus can remain navigable by artifact type. citeturn691815search4turn691815search5

The strongest composite reference is therefore **Ink & Switch’s research culture + Oxide’s engineered seriousness + Inspect’s explanatory clarity + Zed’s product craft + Tailscale’s human voice**.

## Recommended front-page structure

The homepage should be a continuous argument rather than a set of interchangeable marketing modules.

**Frontispiece / threshold.** Start with the name **Agentia Mechanici**, a short descriptor such as *Research and tools for accountable agentic software*, and immediately beneath it one sentence about the work: **“Iris verifies what an agent says it did against an independent record of what happened.”** Place the Iris mechanism beside or below that sentence. Avoid an enormous 80-pixel slogan. The visitor should feel as though they have arrived at the title page of a serious technical work, not a billboard.

**The Iris demonstration.** This should occupy the visual center of the first screen. Show a real-looking three-stage specimen:

`Agent claim → independent read-back → Correct / Incorrect / Unverified`

The visitor should be able to inspect one concrete example without clicking anything. This section has one job: **prove that Iris is understandable and mechanically definite**.

**Why verification exists.** In a compact paragraph or two, explain the failure mode: an agent can report an outcome, but its report is not itself evidence that the outcome occurred. Iris compares that claim with a separately observed journal. Do not lead with abstract phrases such as “AI trust infrastructure” or “agent governance.” Give the causal problem first. Progressive disclosure is appropriate here: a short explanation on the homepage can link to the full methodology, data model, threat assumptions, and failure cases. That separation follows well-established usability guidance for complex systems: foreground the few essential concepts and make deeper detail available on demand. citeturn888451search4

**Evidence and limits.** Show two or three compact, dated artifacts: a benchmark result, a worked trace, a methodology note, or a reproducible test. Include what Iris *cannot* establish. For example, if a journal lacks enough information, the visible outcome is **Unverified**, rather than a probabilistic-looking confidence score. This section must prove **epistemic discipline**: the system distinguishes “false” from “not enough evidence.”

**The IDE.** Only after Iris is clear should the second product appear. Introduce the IDE as the environment in which agents are built, observed, and reviewed. Show an authentic workspace rather than feature tiles: source tree, editor, agent activity, journal/read-back, and Iris verdict in one coherent screenshot or schematic. The section’s job is to prove that Agentia Mechanici is not only an evaluator sitting outside development; it is also exploring how verification fits into the act of building.

**Research notebook.** Present recent work chronologically: title, date, two-line abstract, artifact type, and links such as *note*, *experiment*, *code*, *results*. Ink & Switch and METR both demonstrate the credibility value of putting current work and research artifacts directly on the public surface. citeturn704631search3turn945530search0

**System / provenance.** Near the bottom, give the technical reader a compact map of available material: documentation, source repository if public, methodology, changelog/releases, evaluation corpus, security model, and contact address or institutional inbox. This replaces founder-profile-style trust signals, which would conflict with the requirement to keep personal identity off the site.

**Quiet footer.** Navigation should feel archival rather than commercial: *Iris · IDE · Research · Methods · Documentation · Source · Contact*. No “Book a demo” slab needs to close the page.

This architecture also serves credibility research well. Stanford’s web-credibility work found that verifiable information, professional visual design, usefulness, current content, external references, and error-free presentation materially influence perceived credibility. citeturn888451search0 Because this site intentionally excludes personal biographies and real names, **verifiability should come from artifacts instead of personalities**: versioned work, methods, public evidence, reproducible examples, and explicit limitations.

## Making Iris understandable in under thirty seconds

The first explanation should not begin with “verification harness.” That phrase is useful for experts *after* the mental model has formed.

A much clearer first-screen formulation is:

> **Iris checks what an AI agent says it did.**  
> It compares the agent’s claim with an independent journal of what actually happened, then returns **Correct**, **Incorrect**, or **Unverified**.

Directly below it, show the mechanism visually:

**CLAIM**  
“Deployed revision `9f7c` to production.”

↓ compared with

**READ-BACK**  
`14:07 build succeeded`  
`14:08 deploy target: staging`  
`14:08 revision: 9f7c`

↓

**IRIS — INCORRECT**  
*The revision was deployed, but not to the environment claimed.*

That single specimen explains substantially more than a paragraph of category language. A visitor sees the input, the independent evidence, the comparison, and the semantic meaning of the result.

The three verdicts should always be written as ordinary words, not represented mainly by icons or numeric confidence:

| Verdict | Meaning |
|---|---|
| **Correct** | The read-back contains sufficient evidence that the claim matches what occurred. |
| **Incorrect** | The read-back contains evidence that conflicts with the claim. |
| **Unverified** | The available read-back is insufficient to establish either of the above. |

The crucial distinction is **Incorrect ≠ Unverified**. That is one of Iris’s most legible intellectual ideas, so it deserves first-page status.

A second example can demonstrate **Unverified**: the agent says it changed a remote configuration, while the journal records only that a command was issued—not that the remote state actually changed. That immediately teaches the visitor that Iris is not simply checking whether an agent *attempted* an action.

The wording should repeatedly use the same nouns—**claim, read-back, journal, verdict**—rather than introducing synonyms on every section. Inspect’s documentation is effective in part because it gives users a small stable vocabulary for a complex evaluation system. citeturn945530search4

## Credibility and patterns to avoid

The principal danger is not that the redesign will look insufficiently futuristic. It is that it will become visually indistinguishable from hundreds of AI infrastructure startups.

Avoid the standard composition of **huge aspirational hero headline + purple/blue gradient + floating dashboard + four rounded feature cards + logo strip + testimonial carousel + repeated bright CTA**. That architecture implies that the primary task is conversion. Agentia Mechanici’s first task is *comprehension and examination*.

Also avoid vague category claims such as “Build trustworthy AI agents,” “The operating system for agentic intelligence,” “AI reliability, reimagined,” or “Infrastructure for the autonomous future.” None explains the mechanism. Nielsen Norman Group’s research has repeatedly found that users scan and that exaggerated “marketese” damages credibility; clear, information-bearing language performs better. citeturn888451search1

Motion should be especially restrained. Do not animate the essential explanation into existence, require scrolling to complete a sentence, or use an autoplaying cinematic intro. Current NN/g homepage guidance explicitly warns that animation can delay comprehension and that primary taglines should be visible immediately. citeturn888451search2

Likewise, do not manufacture credibility through decorative “scientific” tropes: fake terminal noise, pseudo-mathematical notation, invented benchmark numbers, meaningless oscilloscope lines, or diagrams whose only purpose is atmosphere. A diagram should explain a real dependency, state transition, or evidence path.

What makes the site feel serious is **specificity with visible seams**: timestamps, revision identifiers, example journals, method names, release numbers, citations, definitions, known limitations, and links outward. Stanford’s credibility guidelines specifically emphasize making claims verifiable, linking supporting material, keeping content current, and avoiding errors and excessive promotional language. citeturn888451search0 NN/g similarly identifies design quality, up-front disclosure, current comprehensive content, and connection to the rest of the web as durable credibility factors. citeturn888451search5

Typography should therefore resemble an excellent technical journal or instrument manual more than a SaaS template: one strong reading face, one restrained mono face for evidence and traces, real hierarchy, generous margins, and far fewer bordered boxes. Use rules, indentation, captions, folio-like metadata, and typographic contrast to create structure.

## A warm, archetypal machine language without religious content

The desire for something mythic can be preserved without literal gods, doctrine, spiritual vocabulary, ritual symbols, or religious imagery. The useful part of “mythic” here is not theology; it is **archetypal spatial language**: entering a workshop, consulting an instrument, examining a record, opening an archive, crossing a threshold, seeing machinery whose purpose is understandable.

A good conceptual vocabulary is therefore:

**house, threshold, workshop, observatory, archive, ledger, witness, instrument, forge, chamber, journal, field note, apparatus, specimen, mechanism.**

Those words carry age, craft, and human presence without turning the site into fantasy fiction. “Welcome to the workshop” is warmer than “Empowering the next generation of agentic development,” yet still professional if used once and not turned into a conceit.

Visually, the feeling can come from **materials rather than mythology**. Think graphite, warm off-white paper, oxidized metal, dark machine-room surfaces, technical ink, fine rules, etched diagrams, engineering labels, stamped dates, and small areas of signal color. Avoid runes, halos, temples, occult geometry, divine figures, tarot aesthetics, astronomical mysticism, or faux-medieval typography. The goal is “old instrument maker meets contemporary computing,” not “fantasy laboratory.”

Ink & Switch is the strongest precedent for warmth through research culture: its public material exposes notebooks, prototypes, sketches, and incomplete investigations, making the reader feel admitted into an active workshop. citeturn704631search3turn704631search4 Oxide achieves a related effect from the opposite direction: physical hardware, CLI fragments, rack diagrams, and exact specifications make the site feel like a place with actual machinery in it. citeturn704631search0turn704631search2

Tailscale demonstrates that hospitality can also be verbal. Its current homepage uses an informal opening line while immediately following it with a precise explanation of the product and concrete networking use cases. citeturn691815search2 Fly.io similarly uses colloquial developer language while still naming the underlying primitives—VMs, sandboxes, NVMe storage, APIs, and deployment behavior. citeturn691815search0 The lesson is that warmth works best when **personality sits beside precision**, not in place of it.

Anthropic’s current research presentation offers another useful visual precedent: technical research is accompanied by collage, archival-looking scientific imagery, diagrams, physical objects, and editorial illustration rather than a uniform stream of glossy 3-D AI abstractions. citeturn691815search3 Agentia Mechanici could adapt that principle more austerely: occasional drawings of mechanisms, journals, optical instruments, machine components, or abstract evidence paths can create an archetypal atmosphere without introducing religious content.

The “house” metaphor should mostly be felt through information architecture. The frontispiece is the **door**; the Iris demonstration is the **workbench**; methods and evidence are the **library**; the IDE is the **machine room**; research notes are the **study**. Those names do not need to appear literally in navigation. The visitor experiences the sequence through pacing, typography, and increasingly deep access to the work.

## Top design decisions for the redesign

| Priority | Decision | Why it matters |
|---|---|---|
| **1** | **Make the Iris mechanism the first visual object: Claim → Read-back → Verdict.** | The site’s strongest differentiator is a comprehensible technical mechanism. Showing it immediately prevents Iris from being mistaken for generic “agent observability,” monitoring, or evaluation software. |
| **2** | **Build the page as a research document, not a conversion funnel.** | Use frontispiece, specimen, method, evidence, IDE, notebook, and provenance. Links can be understated text links. The work itself should generate interest. This matches the strongest patterns in Ink & Switch, METR, and Inspect. citeturn704631search3turn945530search0turn945530search4 |
| **3** | **Use artifacts as trust signals instead of personalities.** | Because the site must contain no personal details or real names, credibility should come from reproducible examples, methodology, dates, releases, source, benchmarks, limitations, and documentation. That is also strongly consistent with established web-credibility research emphasizing verifiability and current, useful information. citeturn888451search0turn888451search5 |
| **4** | **Create a restrained “machine workshop / research archive” visual system.** | Warm paper or graphite surfaces, precise mono annotations, engineering diagrams, evidence traces, archival metadata, and occasional editorial illustration can make the site memorable without gradients, neon blobs, fantasy imagery, or religious symbolism. Oxide, Ink & Switch, and Anthropic Research offer different parts of this vocabulary. citeturn704631search0turn704631search3turn691815search3 |
| **5** | **Treat the IDE and Iris as one research program with two distinct roles.** | Iris answers **“Did the agent’s claim survive independent verification?”** The IDE answers **“What should an environment for building with agents look like when actions, evidence, and review are first-class?”** Present Iris first because its mental model is sharper; then reveal the IDE as the broader environment in which that philosophy becomes operational. |

The resulting site should feel less like a startup announcing a future and more like entering a well-kept technical house where a machine is already running on the bench, its journal is open beside it, and the visitor is invited to inspect exactly how it works.