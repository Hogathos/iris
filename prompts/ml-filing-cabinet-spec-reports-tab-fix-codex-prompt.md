# ML Filing Cabinet — Spec and reports tab fix (Codex, high effort)

You are Codex (GPT-6.2-Sol), working on Charles's own-use ML Filing Cabinet app on his Dell. One shot, high effort. Report to stdout; the watcher commits only the status file.

## Frame check (once, before you change code)

Are you sure the tab needs a code fix? The simpler alternative is that the tab scans the archive folder instead of the source folder, or the report filename glob does not match these files. Check that first. If the fix is a scan-location or glob correction, do that — do not rebuild the tab, do not redesign it.

## Where things are

- App: `C:\Users\Quant\Documents\ml-cabinet-app\` — find it first. If it is not there, stop and report that the app was not found; do not build a second copy anywhere else.
- Archive: `C:\Users\Quant\Documents\ml-cabinet\`
- Source folder (app header confirms): `C:\Users\Quant\Downloads`
- Watcher sandbox is widened and live (merged to main): your command runs `--sandbox workspace-write --add-dir '<home>'`, so Documents is writable. If a write is still blocked, report the exact block instead of working around it.

## The bug (verified by Charles, Dec 10)

- Five Markdown reports sit in Downloads: `v12-full-data-20261210.md`, `v13-full-data-20261210.md`, `v14-full-data-20261210.md`, `v15-full-data-20261210.md`, `v16-full-data-20261210.md`.
- The app was restarted (the index rebuilds on launch).
- "File new downloads" reports "Moved 0 files."
- "Index messages" shows "No index messages."
- The Spec and reports tab still says: "No neuronic-cultivation-test-spec.md or research reports found."

Note: the spec file itself (`neuronic-cultivation-test-spec.md`) is NOT in Downloads — that is a separate filing gap being fixed elsewhere. Do NOT treat the missing spec as the cause: the five full-data docs should appear regardless.

## Task

1. Read the scan/index code behind the Spec and reports tab. Find why Markdown reports in the source folder are not indexed — scan location, filename glob, index rebuild trigger, or tab query.
2. Fix it, minimally. Test-first where the app has tests; otherwise prove it with a smoke pass.
3. Verify with the real files: after the fix and an app restart, the tab must list all five full-data docs. Run the app's normal launch and check the tab yourself.
4. Report what was wrong, what changed (files + lines), and the verification result to stdout and to `prompts/ml-filing-cabinet-spec-reports-tab-fix-status.md` in this branch.

## Do not

- Delete, move, or modify any artifact (JSON, manifest, database, Markdown). Read-only except the app's own code and the status file.
- Touch `runs/` or `index.json` except through the app's own code paths.
- Commit or push anything. Do not restart the watcher.
- Change the Runs tab behavior, the filing flow, or the tab's design. Minimal fix only.
