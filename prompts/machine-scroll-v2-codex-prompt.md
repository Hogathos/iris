# Machine Scroll v2 — Implement steals #1-4 (Markdown canonical)

## Challenge the frame

Before you start, if a simpler or sturdier way exists, say so once, up front: "Are you sure you want X? Y is simpler because Z." Then do what the plan says. Say it once, do not nag it again.

## Outcome

The Machine Scroll v2 files are updated per the spec below, and the validation script passes with zero failures. The Markdown is the canonical editable representation; the JSON is a deterministic projection of it. Every normative entity has a stable ID. Every check separates validation, enforcement, and authority. Step 1 has an explicit context manifest.

## Files (Charles saves these to the Dell alongside this prompt)

- `iris-implementation-database.md` (v1, the canonical Markdown — edit this first)
- `iris-implementation-database.json` (v1, the JSON — regenerate from the Markdown)
- `machine-scroll-v2-spec.md` (the spec — the acceptance criteria below come from it)
- `machine-scroll-v2-validate.py` (the validation script — it must pass with zero failures)
- `deep-research-report.md` (the Deep Research report — the source for steals #1-4, read the "Ranked steals" table and the per-area sections)

Save the data files to `C:\Users\Quant\Documents\machine-scroll-v2\` on the Dell. Save this prompt to the Iris repo `prompts/` folder as `machine-scroll-v2-codex-prompt.md`.

## Spec (acceptance criteria)

- Every normative entity (decision, step, check, steal) has a stable ID (CHK.*, REQ.*, DEC.*, STEP.*, STL.*) in both MD and JSON. IDs are never recycled; a retired ID stays as superseded.
- Every check carries `validation` (schema), `enforcement` (ci / deterministic_gate / instruction / human), and `authority` (human / system) fields, distinct from each other.
- Every check carries `derived_from`, `verified_by`, and `supersedes` fields where they apply.
- Step 1 (Station first) has a `task_context` manifest: `always` records plus task-specific refs, each with a stated reason for admission.
- The `representation-parity` check exists and passes: every stable record ID in the MD appears in the JSON with the same normative fields.
- The `schema-valid-not-verified` check exists: a schema-valid response is never treated as evidence its semantic claim is true.
- The `context-selection` check exists: every task context item has a stated relevance, no required global principle is omitted, no superseded decision is selected as current.
- The `trace-completeness` check exists: every normative requirement has a stable ID, a source/parent or explicit self-derived rationale, and a verification link.
- The unsupported claim "models treat JSON as data to leave alone, Markdown as prose to polish" is removed from both files. The parser analogy is sharpened to the report's wording: structured records make boundaries explicit and permit deterministic external validation; whether a model follows them more reliably is empirical.
- The validation script passes: JSON parses, every check ID in the JSON appears in the MD, every required field is present on every check.

## Non-goals

- Steal #5 (the MD-only / JSON-only / combined eval trial) — separate experiment, after this lands. Do not build it.
- No changes to the Iris repo code. No changes to the vault. No new third source.
- Do not decide where the Machine Scroll lives long-term. That is Charles's call.

## Order of work

1. Read the spec, the Deep Research report (ranked steals table first), and both v1 files.
2. Edit the Markdown first (it is canonical). Add stable IDs next to every check name, decision, step, and steal. Add the new checks (representation-parity, schema-valid-not-verified, context-selection, trace-completeness). Add the `task_context` manifest to Step 1. Add a short section stating Markdown is canonical and JSON is a deterministic projection. Remove the unsupported claim. Sharpen the parser analogy language. Update `updated` to 2026-11-29.
3. Regenerate the JSON from the Markdown so the two match. Every check ID in the JSON must appear in the MD. Every check must carry `validation`, `enforcement`, `authority`, `derived_from`, `verified_by`, `supersedes`. Every decision gets a DEC.* id, every step a STEP.* id, every steal an STL.* id. Set `meta.version` to "2.0" and add `meta.canonical` = "markdown". Update `meta.updated` to 2026-11-29.
4. Run `machine-scroll-v2-validate.py`. Fix every failure. Do not declare done until it prints ALL CHECKS PASSED.

## ID scheme

- Checks: `CHK.<check-name>` (e.g., CHK.station-first, CHK.review-pass, CHK.cost-rules).
- Decisions: `DEC.<slug>` (e.g., DEC.one-product, DEC.claim-vs-evidence, DEC.naming-paused).
- Steps: `STEP.01` through `STEP.07`.
- Steals: `STL.<slug>` (e.g., STL.coderabbit, STL.yeemio, STL.uber-context-graph).

## Enforcement values (steal #1)

Assign each check an `enforcement` that reflects how it is actually enforced, not how you wish it were:
- `instruction` — the rule steers behavior through text only (most checks).
- `deterministic_gate` — a CI check, pre-commit hook, or command policy blocks the violation (e.g., co-work-safeguards has a pre-commit/command policy; cost-rules and proxy-contract can be CI).
- `human_review` — a human checks it (e.g., L5, review-pass, teach-back).
- `environment_boundary` — the environment makes the violation impossible (use only where this is literally true; null where it does not apply).

`validation` is "schema" for all checks (the record is well-formed). `authority` is "human" where a human makes the consequential decision (L5, graduation, new-decision), "system" where a deterministic mechanism decides.

## Rules as checks

Every rule is a check that can fail, with the check named. If a rule cannot be written as a failing check, it is not a rule yet, it is a wish. Do not follow a wish as if it were a rule.

## Filing

- Write the v2 files to `C:\Users\Quant\Documents\machine-scroll-v2\` on the Dell (same folder as the inputs, overwriting the v1 files there). Do NOT write them into the Iris repo.
- Report back: what changed, the validation script output, and anything you could not resolve. Do not commit or push anything. Charles reviews the diff before anything moves.
