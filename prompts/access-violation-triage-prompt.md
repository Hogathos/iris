# Access-violation triage — prompt for Muse

Run as Muse (Muse Code). Reasoning effort: high.

Before you start, if a simpler or sturdier way to pin down this crash exists, say so once, up front — then follow this plan.

## Source of truth

The Obsidian vault / Machine Scroll is the source of truth for Iris design and decisions. Refer to it before deciding anything about scope or direction. The vault is the private repo Hogathos/obsidian-vault; the local clone is C:\Users\Quant\Documents\obsidian-vault-repo. The Machine Scroll database is Iris/iris-implementation-database.md in the vault.

## The problem

The full test suite crashes with a Windows access violation (0xC0000005, exit code -1073741819) on untouched code. The crashed process was never identified and no Event 1000 was logged. The most recent instance: Nov 30 ~06:38 EST, a python.exe Application Error dialog (instruction 0x00007FF8E0186284, null read). Codex reported the suite stopping with the access violation during teardown in tests/test_appmode_connect_ui.py, before any slice changes — pre-existing, not caused by slice 1. Three full-suite crashes on untouched code have been recorded. The status server and the bridge watcher both stayed alive through the crashes.

Goal: pin down WHICH process/test crashes and WHY, so that a green suite means something before Mars tests against it.

## Plan (approved)

1. Set up crash capture on the Dell first, so the next crash leaves evidence: the faulting process, module, and test. Pick the capture method (Windows crash dump / WER, pytest faulthandler, or equivalent) and record what you set up and where the evidence lands. Lesson from the last crash: grab the faulting process's command line BEFORE dismissing any error dialog.
2. Run the full suite in `.venv314` (C:\Users\Quant\Documents\iris\.venv314\Scripts\python.exe -m pytest) and catch which test/module faults. Look at the teardown in tests/test_appmode_connect_ui.py first — that is the prime suspect. If the suite aborts at the fault, re-run the remaining modules separately so you learn whether there is one fault or several. Record every fault.
3. Report fix options. Rank them. Do not implement any fix.

## Rules

- Triage only. No code changes. Do not modify any Iris source, test, or product config file. Setting up crash capture may change diagnostic configuration (env vars, WER settings, a capture script) — that is allowed. Record every setup change.
- Do not commit anything.
- Write this plan text into `approved-plan.txt` at the repo root (replacing the slice-1 plan), exactly as written above under "Plan (approved)".
- Write your findings to `prompts/access-violation-triage-status.md`: what you captured and how, which test/module faulted, the faulting process and module, where the evidence lives, and the ranked fix options.
- Branch: `verify-check-library/review`. Repo: `C:\Users\Quant\Documents\iris`.
- Do not pin a specific commit. Work from the branch as it is.
