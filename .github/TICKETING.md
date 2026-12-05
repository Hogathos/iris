# Ticketing for Iris

Agents find it, file it, we fix it. A ticket is the queue — open, triaged, ready, in progress, needs review, done — and state that survives sessions.

## How it works

1. **Agent files it.** Use one of the three templates in `.github/ISSUE_TEMPLATE/`. Evidence, not a claim: command + output, file:line, how to reproduce. A falsification test is required on agent-found tickets — a test that would prove the fix wrong.
2. **Human triages it.** Charles (or SAM) labels it ready, needs-input, or wont-fix. An agent does not mark its own ticket ready.
3. **Implementer picks one ready ticket.** One slice at a time, ~1 hour of human-equivalent work. Spec first (`specs/<feature>/requirements.md`), plan approved, `approved-plan.txt` lists every file, test-first, fresh review, teach-back. Reference the issue number in the PR.
4. **Human reviews the diff against the ticket**, not the diffs plausibility. Teach-back, then it closes.

## Filing — labels (agent instruction)

When an agent files an issue, it MUST apply the label `agent-found`.

- If the label already exists in the repo, apply it.
- If the label does not exist yet, say so in the ticket body ("label agent-found did not exist yet") and file the ticket anyway — do not skip filing because the label is missing. A human creates the label at triage and applies it then.
- An agent applies ONLY `agent-found`. It does not apply `ready`, `in-progress`, or `needs-review` — those are set by a human at triage, or by the implementer when work starts.

## Labels

- `agent-found` — filed by an agent, not a human
- `needs-input` — blocked on a human decision or missing information
- `blocked` — blocked on something else
- `ready` — triaged, ready to pick up
- `in-progress` — being worked now
- `needs-review` — diff up, waiting on human review

## Rules

- No code before a frozen spec. No ticket, no work — except a ticket filed by an agent that *is* the finding.
- No agent marks its own ticket ready, and no agent closes a ticket on its own assertion. A green suite without output is not done.
- Never use Linear for Iris. GitHub Issues plus specs/ already does it.
