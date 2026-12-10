# Watcher Codex sandbox widening — verification report

Date: 2026-12-10. Branch: watcher/codex-sandbox-scope. Run by: Muse.

## 1. Committed command (confirmed, no contradiction)

Commit 2909414 is in history. HEAD is 0f6e6b2 (a later status commit).
`build_codex_command` in tools/bridge_watcher.py (lines 309-320) emits:

powershell.exe -NoProfile -NonInteractive -Command "$OutputEncoding = [System.Text.UTF8Encoding]::new($false); Get-Content -LiteralPath '<prompt>' -Raw -Encoding UTF8 -ErrorAction Stop | & codex -a never exec --sandbox workspace-write --add-dir '<home>' --ephemeral -m gpt-6.2-sol -; exit $LASTEXITCODE"

`<home>` is `os.path.expanduser("~")`, fallback `C:\Users\Quant`.
This matches the prompt description. Nothing was reimplemented.

## 2. Codex CLI (real binary, not assumed)

- Version: codex-cli 0.172.0 (`C:\Users\Quant\AppData\Local\Programs\OpenAI\Codex\bin\codex.exe`).
- `-s, --sandbox <SANDBOX_MODE>` — "Select the sandbox policy to use when executing model-generated shell commands" — "[possible values: read-only, workspace-write, danger-full-access]".
- `--add-dir <DIR>` — "Additional directories that should be writable alongside the primary workspace".

## 3. Tests

- Uncommitted diff in tests/test_bridge_watcher.py: one new test, `test_build_codex_command_writes_home_not_system_dirs`. It asserts `--sandbox workspace-write`, `--add-dir 'C:\Users\Quant'`, absence of `danger-full-access`, and absence of `C:\Windows`, `C:\Program Files`, `C:\Program Files (x86)`.
- Full watcher suite: `.venv314\Scripts\python.exe -m pytest tests/test_bridge_watcher.py -q` gives 101 passed, 6 subtests passed, 0 failed.
- Note: CodexCommandTest now holds 5 tests (4 committed plus 1 new). The "4 passed" in the prompt was the committed state.
- Repo-wide suite (context only): 74 failed, 395 passed, 114 errors. The visible failures sit in test_verify_* files, outside the watcher file. The watcher file itself is fully green.

## 4. Probe outcome: not run, not running

- Scratch file `C:\Users\Quant\Documents\iris-sandbox-probe.txt`: absent.
- codex.exe process: none running.
- Newest Codex session log: 2026-11-29. No session ran today.
- Verdict: no evidence the probe ever ran. It is not still running.
- `.iris-sandbox-probe-prompt.md` stays in the repo root for a later run. No probe files were cleaned up.

## 5. Spec update: BLOCKED by hook

- Exact hook message: Denied write to unplanned file 'specs/bridge-watcher/requirements.md' (not listed in approved-plan.txt).
- Exact spec text that was blocked (new bullet for the How it works list):

  - For Codex prompts, it launches Codex with `--sandbox workspace-write` plus `--add-dir` for the user's home folder. Codex can write the repo and the home folder (the whole laptop minus system files). It never uses `danger-full-access`. Tests assert the flag is absent.

- The spec file is unchanged. A human must fix the hook (approved-plan.txt lacks this path) and apply the text.

## 6. .gitignore state: BLOCKED by hook

- Committed .gitignore has 21 lines and ignores none of the four. `git status --short` shows all four as untracked (`?? .claude/`, `?? .envrc`, `?? .gemini`, `?? .mcp.json`). `git check-ignore -v` without a trailing slash exits 1 (not ignored) for each.
- Only `.claude/settings.local.json` is ignored, via the global `C:\Users\Quant/.config/git/ignore` (`**/.claude/settings.local.json`), not via the repo.
- Quirk: `git check-ignore -v <name>/` with a trailing slash falsely reports a match (it even matches a nonexistent dir). Trust the no-slash form plus `git status`.
- The .gitignore edit was also blocked. Exact hook message: Denied write to unplanned file '.gitignore' (not listed in approved-plan.txt).
- Exact text that was blocked (new stanza after `.idea/`):

  # Local agent and env config. Never commit these.
  .claude/
  .envrc
  .gemini
  .mcp.json

- A human must apply this stanza. Do not commit it from this run.

## 7. Files for the human to commit

1. tests/test_bridge_watcher.py (modified, new sandbox test — ready now).
2. prompts/watcher-codex-sandbox-report.md (this report — ready now).
3. specs/bridge-watcher/requirements.md (only after the human applies the blocked text above).
4. .gitignore (only after the human applies the blocked stanza above).

Nothing was committed from this run. The Muse path was not changed. The watcher was not restarted. `prompts/watcher-sandbox-followup-status.md` and `.iris-sandbox-probe-prompt.md` stay as they are for later runs.
