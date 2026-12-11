# How to use this

A file-based lesson store for agents. Context as files, not as a platform.

## What this is

This is a store of lessons — things an agent (or a human) learned the hard way, kept as files so any tool can read them. It is Markdown files in a folder, not a database server, not a cloud service. Any agent can read it. No platform grants access. No permission is needed. That is the point: the context lives in files the user owns.

Feed this file to your agent. The agent reads the store, finds the lessons that bear on its task, and applies them.

## The shape

The store is a folder of Markdown notes. Each note has frontmatter at the top. The frontmatter is the row header — it is what makes the folder queryable like a database.

```yaml
---
title: <note title>
updated: <YYYY-MM-DD>
tags: [<tag>, <tag>]
type: <one of: index, onboarding, schema, guide, decisions, build-order, rules, design, steals, method, learning, mistakes>
---
```

- `title` — the note title.
- `updated` — the last date the note changed. Keep it current.
- `tags` — short, consistent tags for search.
- `type` — the table the note belongs to. One value, from the list. This is the field you filter on.

The notes fall into seven tables. Each table is a kind of record. A fact that fits no table does not belong in the store yet — say Unknown and ask the human.

| Table | What it holds |
|---|---|
| Decisions | What was decided, when, by whom, what it replaced. |
| Specs | One per feature: what it does, acceptance criteria, non-goals. No implementation detail. |
| Checks | Every rule as a check that can fail, with the check named. |
| Tasks | What is in flight, blocked, done. |
| Mistakes | Every live-use miss, logged the same day, with cause and lesson. |
| Lessons | Standing lessons, each a named check. The core of the store. |
| Steals | Ideas taken from others: what to take, and what NOT to take. |

Specs live in the code repo, not here. The store distills a spec and points at it. It does not copy it at length.

## The lesson

A lesson is one claim, plus the evidence for it, plus its state. One lesson, one claim. The fields:

| Field | Meaning |
|---|---|
| `lesson` | The lesson, named in lowercase with hyphens (e.g. `tail-is-not-truth`). The name is the handle — a human or an agent can point at it. |
| `statement` | The lesson in one line. |
| `fails_when` | The exact condition that makes it fail. |
| `applies_to` | Who it binds: `watcher`, `implementer`, `reviewer`, or `all`. |
| `enforced_by` | What runs it: a test, a hook, a prompt line — or `none`. `none` is allowed and must be written down, so the enforcement gap is visible instead of hidden. |
| `derived_from` | Where it came from: a mistake record, another lesson, or a check that revealed the need for it. Never empty. |
| `verified_by` | How it was established: the incident, the date, what was observed. Never empty. |
| `supersedes` | Lessons it replaces, if any. |
| `parent` | The parent lesson, if any. Lessons parent lessons only. |
| `guards` | The checks this lesson guards. |
| `status` | `current`, `superseded`, or `conflict`. |

A lesson you cannot name is a lesson you cannot apply. Read the lessons before a cut.

## The verification rule — the distinctive bit

**A claim stays Unverified until its provenance is confirmed.**

When a claim comes back from retrieval, the agent holds it as Unverified. It does not act on it yet. It checks where the claim came from — the source, the incident, the date — and only then does the claim become trusted. A claim with no provenance is a claim the agent refuses to use.

This is what makes the store different from a pile of notes or a vector search. The store does not just remember. It refuses to let an unverified claim pass as knowledge.

The same rule holds for lessons: a lesson is not filed until its origin and its evidence are written down (`derived_from` and `verified_by` are never empty). A lesson with no evidence is not a lesson. It is a guess.

## Retrieval

Structured queries first, meaning-based search as fallback.

- First, filter by frontmatter: `type`, `tags`, `title`. That is the structured query. It is exact and cheap.
- Second, if the structured query finds nothing, fall back to meaning-based (semantic) search over the text.
- A claim that comes back from either path stays Unverified until its provenance is confirmed. See the verification rule above.

## Rules as checks

Never give an agent a vague instruction. State every rule as a check that can fail, and name the check. If a rule cannot be written as a failing check, it is not a rule yet. It is a wish.

Each step of a workflow has a check that can fail. A step whose check fails stops the chain and sends the work back. Do not push past a failed check.

## Mistakes and standing lessons

Log every live-use miss the same day, with cause and lesson. The mistakes log is the canonical home — one source of truth, so it cannot drift. The standing lessons sit at the top of that log, so the same class of mistake does not repeat.

A mistake becomes a standing lesson only when the human says so. The agent does not promote its own lesson. When the human promotes one, file it as a lesson, with its check named.

## What not to put in it

No health, no money, no addresses, no passwords, no keys, no secrets. This store holds work and learning only. Personal and sensitive facts live elsewhere, not here. Do not add them.

## If the store and the repo disagree

The repo spec wins. Say so, and flag it to the human.

## Do not invent what is not here

If the store does not cover it, say Unknown and ask. Do not guess. Cite the decision: name the date and the note it came from.

## The human decides

A human always makes the decision. The agent is an assistant, not an arbiter. Merge, send, and publish are always the human's word. The agent prepares, checks, and files. It does not decide.

## Start here

Do not read the whole store. Read the slice your task needs, in this order:

1. The onboarding note (this file's front door) — what to read, in what order.
2. The schema — the tables, their fields, one example row each.
3. The mistakes log — the standing lessons at the top.
4. Then the task-specific notes.

The order is what makes the store bearable.

## Glossary

The original store used short codes. You do not need them, but you will see them in older records.

- **LES** — a lesson record (e.g. `LES.tail-is-not-truth`).
- **MST** — a mistake record (e.g. `MST.log-tail-misreads`).
- **CHK** — a check record (e.g. `CHK.review-pass`).
- **Stele** — the mistakes ledger, the canonical mistakes log. Call it the mistakes log.
- **Front door** — the onboarding note. The original called it the dharma-station.
