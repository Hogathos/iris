# Asclepius page — source material for the design

This is what the Asclepius page is about. It is the source Codex reads when generating design directions for the Asclepius page of The Athanor website. It is not a spec. The spec comes after Charles picks a direction.

## What Asclepius is

Asclepius is agentic repair: fixing a hallucinating or "sick" model instead of just stopping it. It is named for the Greek god of medicine and healing, the one with the serpent staff.

The repair story: a model is sick — it hallucinates, it produces wrong output, it cannot be trusted. A diagnoser diagnoses it. Iris acts as the receiver for the diagnoser: Iris takes in the diagnosis, and the repair process is determined from it. Iris is the intake point, not the surgeon.

Then the repair happens in the chamber, and Iris checks whether it worked — by watching what the repaired model actually does, not by taking the repair's word for it.

Asclepius is concept only, not built. Sequence: Verify/Steer → app mode + second user → Cage Stage 1 → Mars → Asclepius. The chamber work is parked behind Part B, the cage Stage 1, and Mars.

## The specimen: the violin player

The picture for the repair is awake brain surgery. A violin player under twilight sedation keeps playing while the surgeon scans the brain, so only the affected tissue gets cut and the healthy tissue stays. Same idea: isolate the bad part, fix it, leave the rest alone. The hard part is the margin — cutting healthy tissue by mistake.

In the chamber, the model runs tasks — the violin — while its weights are edited. The model keeps playing, so the surgeon can see what still works and what doesn't, while the repair is happening.

The lesion test checks a weight edit before locking it in, like a surgeon testing while the patient plays violin. Touch the weights, measure what changes. If the edit breaks something, the test catches it. If it holds, the edit locks in.

Val-check-rollback is the Eureka loop: after each repair attempt, run the model on a block of tasks, verify the block; if the block fails, roll back the repair and try the next one; if it passes, lock it in. Wolf made the chamber a loop, not a straight line. Before it was diagnose, freeze, cut, validate, one pass. Now the validation feeds the next repair attempt, so each try teaches the next one.

## The repair ladder: least invasive first

Asclepius should not begin as weight editing. The repair ladder is least invasive first, like cancer treatment: radiation before chemo, chemo before surgery.

- **Radiation** is the retry/replan — targeted, external, no mutation. Cheap, reversible, the default first treatment.
- **Chemo** is rollback, external-state repair, and adaptation — systemic, changes the state or behavior, but doesn't cut into the weights.
- **Surgery** is the weight editing — ROME, MEMIT, AlphaEdit. Invasive, cuts into the weights, and the margin problem is exactly the surgeon's problem.

The diagnosis picks the treatment family, not just the severity. A planning error gets a retry, a stale retrieval gets an index repair, a corrupted session gets a rollback. You don't escalate from retry to weight editing for the same failure, because the failure lives in a different layer.

The full ranking, from the research: (1) context/state repair with IKE-style in-context editing; (2) SERAC / external edit memory; (3) LoRA/PEFT repair branch; (4) AlphaEdit; (5) ROME; (6) MEMIT / EMMET; (7) MEND; (8) broad fine-tuning. EasyEdit is the experimental toolbench, not another repair technique.

## The verdicts: Fixed / Not fixed / Cannot tell

The repair verdicts mirror Iris's Correct / Incorrect / Unverified.

- **Fixed** — the original failure no longer reproduces, generalization tests pass, required invariants and regressions pass, and the evidence attributes the change to the repair candidate.
- **Not fixed** — the original failure remains, a required success condition fails, or the intervention creates unacceptable regression or a new safety failure.
- **Cannot tell** — the evidence is unavailable, inconsistent, nondeterministic, underpowered, contaminated, or incapable of distinguishing repair from luck. Cannot tell blocks promotion just as Iris's Unverified cannot be treated as Correct.

A changed model is not evidence of a healed model. Only independently measured behavior can establish that.

## The Qwenx86 testbed

Qwenx86 is the testbed for the lesion test, because it has ground truth. A 64-bit x86 computer compiled into the model's weights, verified against Unicorn on 2,000 lockstep cases, 2,000/2,000. Edit a weight in the CPU layers, run the cases. If the lesion test says the edit is safe but the CPU now fails cases, the lesion test is wrong. If it catches the break, the lesion test works. Prove the test works on a known circuit, then trust it on a learned model.

Qwenx86's role narrows to a detector testbed: perturb the compiled circuit, measure whether the lesion detector catches every divergence. It does not validate surgery on learned weights. The 2,000 cases and the 1.44-million-token run are finite tests, not a mathematical proof. The chamber describes Qwenx86 as a high-quality ground-truth testbed, not a formally verified CPU.

## The sharpest limit: localization does not predict where to edit

Causal localization does NOT reliably identify the best weight location to edit. NeurIPS 2023 work found causal-tracing scores essentially uncorrelated with edit success across standard ROME/MEMIT-style settings. Where a behavior localizes is not where you cut.

Three evidentiary categories: correlational localization (a component activates with a behavior — useful dye, not proof); causal localization (an intervention measurably changes the behavior — stronger, but still does not prove exclusivity or identify the optimal edit site); editable localization (changing a bounded parameter region produces the desired behavior with acceptable preservation — the claim the chamber ultimately cares about, established only relative to a declared lesion battery).

The dye is measured causal evidence with uncertainty, not a surgical map.

## The guardrails

Two guardrails shape the concept.

First, model repair should have humans in the loop — unless a rule tells the watcher agent and/or the surgery bot not to outright decide to kill the afflicted model. An automated repair that defaults to terminating the patient is not repair. The no-kill rule is an architecture invariant: the surgery system can pause an attempt, quarantine a candidate, revoke that candidate's repair credentials, roll back to the preserved patient, or declare Not fixed / Cannot tell. It cannot delete the sole model artifact, erase the pre-repair snapshot, destroy evidence, or convert a failed repair into permanent decommissioning. Those are disposition decisions, human-only. Stopping the run is containment; destroying the model is a separate decision.

Second, the surgery arm itself is a risk. If it gets hacked and twisted to malicious ends, the repair system becomes the weapon. The Jarvis-versus-Ultron shape of that failure is the one to design against. The repair arm is intrinsically high-risk because its legitimate function is to make privileged changes. Nine threats: privilege capture, diagnosis forgery, verifier capture, audit tampering, supply-chain replacement, defense removal disguised as repair, rollback abuse, over-broad model editing, self-certification.

## The diagnoser: House MD

The diagnoser is the one who names what's wrong with the sick model. The watcher model does the detecting and proposes the diagnosis, because humans can't watch everything. The human confirms the diagnosis and authorizes the repair, because the decision to repair is the human's call, and because the watcher can itself be wrong. The watcher is the eyes, the human is the decider. Same shape as Phylax.

The Diagnosis Record is the whiteboard: incident ID and immutable evidence references, failed specification, failure class, first causal divergence, propagation path, affected scope, evidence for diagnosis, alternative diagnoses, uncertainty (must permit Unknown), repair constraints, success tests defined before surgery, escalation class. The alternative diagnoses stay on the board so one confident story doesn't become an irreversible repair.

## What does NOT go on the page

Grant material (BlueDot Rapid, Lightcone, Catalyst, EA) is not site content. The site is professional-only. No grant detail, no funding numbers, no application status.

## The site's visual system (same as the front page, the Iris page, and the Mars page)

- Every page is a worktable, progressively more detailed as you go deeper. Front page = the drafting table. Iris page = the verification bench. Mars page = the proving ground. The Asclepius page is the next worktable — the surgery table, where the sick model is treated.
- Palette: charcoal `#242724`, warm paper `#F4F0E6`, oxide red `#803F31`, muted pine `#345746`, burnt copper `#D5A780`, brass `#B08D57`, neon measurement line `#2DE1C2` (measurement lines only).
- Type: Source Serif 4 for reading text, IBM Plex Mono for values, timestamps, and captions.
- Materials: brass nameplate, ruler strip, paper slips, bare neon dimension lines (no dark strip behind them), dot grid behind the specimen area only.
- No hero headline, no gradient, no feature cards, no logo strip, no testimonial carousel, no call-to-action, nothing animated.
- No scaffolding labels. The final page keeps the table as structure and materials but does not announce the metaphor in copy.
- Navigation, in order: Drafting Table, Iris, Mars, IDE, Notebook, Methods. The Asclepius page is linked from the site; its tab and placement are part of the design.
- The front page exists at `website/the-athanor/index.html` (committed, v4). The Iris page exists at `website/the-athanor/iris.html` (committed). The Mars page exists at `website/the-athanor/mars.html` (committed). Match their visual system exactly. Do NOT modify them.
