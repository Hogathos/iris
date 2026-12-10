# Watcher: widen the Codex sandbox to the whole laptop, minus system files

Model: Muse Code (this is a Muse prompt, not a Codex prompt).
Small repo change, one module plus its tests. Test-first: update the
tests for the changed function first, watch them fail, implement,
watch them pass, run the full watcher test suite green.

Before you write code, check once: if a simpler or sturdier way to do
this exists, say so in your report, then do what this prompt says. Do
not nag it again.

## Why

Charles decided (Dec 10, his words): implementers may work across
his whole laptop except system files — "I don't need this many locks
on my personal machine compared to other people." The repo-only
sandbox was a lock he does not want on his personal machine.

## Current behavior (verify this in the repo before changing it)

`tools/bridge_watcher.py`, function `build_codex_command`, builds a
PowerShell command that pipes the prompt file into:

    codex -a never exec --sandbox workspace-write --ephemeral -m gpt-6.2-sol -

The watcher runs that command with cwd set to the Iris repo
directory, so `--sandbox workspace-write` confines Codex's writes to
the repo. That is the lock this prompt removes.

## Target behavior

A Codex run launched by the watcher can read and write anywhere on
the laptop EXCEPT system files. System files means, at least:
`C:\Windows` and everything under it, `C:\Program Files`,
`C:\Program Files (x86)`, and anything under them. The working area
is the user's own files, principally `C:\Users\Quant` (Documents,
Downloads, Desktop, repos).

## How — check the real CLI first, do not assume flag names

Codex's sandbox modes are set in code, not in the prompt, so this
change is in `build_codex_command`. Before you pick a mechanism,
check what the Codex CLI on this machine actually supports:

- Run `codex --help` and `codex exec --help` on the Dell and read
  the sandbox options. Check the installed Codex version.
- Check whether Codex supports additional writable roots (for
  example a `--add-dir` flag or a `writable_roots` setting in the
  Codex config). If it does, use that: the user's home tree as
  writable, system directories excluded.

Pick the mechanism that implements "whole laptop minus system files"
most faithfully. If no supported mechanism draws that line — for
example if the only wider option is `--sandbox danger-full-access`,
which removes the sandbox entirely INCLUDING system files — then
implement the closest faithful option and say so plainly in your
report: name the exact flag, name what it does and does not enforce,
and do not pretend a prompt instruction ("don't touch system files")
is enforcement. The report must state the enforcement gap, if any,
in plain words.

Do NOT change the Muse path (`build_command`). Muse Code runs in the
IDE under the user's own permissions already.

## Files

- `tools/bridge_watcher.py` — `build_codex_command` only (plus any
  helper it genuinely needs).
- The watcher test file in the repo (it already covers
  `build_codex_command`) — add or update tests for the new command:
  the sandbox flag/roots, the model flag unchanged, the prompt still
  piped from the file, `-a never` and `--ephemeral` unchanged.
- `specs/bridge-watcher/requirements.md` — record the new sandbox
  rule and how it is verified.
- Touch NO other repo file. No unplanned files. Do not commit
  anything yourself; do not touch git. The watcher pushes this
  branch after you finish.

## Verification (report the results)

1. The watcher test suite, full run, all green. Name the count.
2. The exact new command `build_codex_command` produces, printed
   in full.
3. The Codex version on the Dell and the `--help` output that
   supports the mechanism you chose (quote the relevant lines).
4. If the mechanism allows it, a live check: run the built command
   with a trivial prompt that writes a scratch file OUTSIDE the repo
   (for example under Documents), confirm the file appears, delete
   it afterwards. If the sandbox still blocks that, the change did
   not work — say so, do not report success.

## Deployment — read this, it matters

The watcher process running right now loaded its copy of
`bridge_watcher.py` when it started. Editing the repo file does NOT
change the running watcher. The new sandbox takes effect when the
watcher restarts (the watcher turns on with the IDE). Do NOT restart
the watcher yourself mid-run. State this in your report, in plain
words, with the exact step Charles takes (restart the IDE / watcher)
for the change to go live.

## Report

Write everything in your report file
(`prompts/watcher-codex-sandbox-report.md`): the mechanism chosen,
the exact new command, test results with counts, the Codex version
and supporting `--help` lines, the live-check result, the
enforcement gap if any, and the deployment step. If anything does
not work, say what and why.
