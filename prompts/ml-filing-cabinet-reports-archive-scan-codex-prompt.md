# ML Filing Cabinet — reports readable from the archive (Codex, standard effort)

You are Codex (GPT-6.2-Sol), working on Charles's own-use ML Filing Cabinet app on his Dell. One shot, standard effort. Report to stdout; the watcher commits only the status file.

## Frame check (once, before you change code)

Are you sure this needs a code change? The simpler alternative is that the catalog already has an archive-scan path for runs that the reports could ride along with. Check that first. If the fix is a one-line path addition, do that — do not rebuild the catalog. The reports work in Downloads today; this change is only about letting them live in the archive instead.

## Where things are

- App: `C:\Users\Quant\Documents\ml-cabinet-app\` — find it first. If it is not there, stop and report that the app was not found; do not build a second copy anywhere else.
- Archive: `C:\Users\Quant\Documents\ml-cabinet\`
- Source folder (app header confirms): `C:\Users\Quant\Downloads`
- Watcher sandbox is widened and live (merged to main): your command runs `--sandbox workspace-write --add-dir '<home>'`, so Documents is writable. If a write is still blocked, report the exact block instead of working around it.

## Background

A previous fix (this session) made the Spec and reports tab scan the configured source for reports: `cabinet.py:26` matches the `v<version>-full-data-<YYYYMMDD>.md` filename pattern, `cabinet.py:318–337` adds matching top-level files from the configured source to the document catalog, `cabinet.py:457` passes the configured source to the catalog on refresh. The spec is matched by its exact name, `neuronic-cultivation-test-spec.md`. Verified then: the five full-data reports (v12–v16) appear with Downloads selected and are absent with Documents selected.

Charles wants the reports to live in the archive, not in Downloads. Downloads is a transient folder; the reports cannot just sit there.

## Task

1. Make the catalog also scan the archive folder for the spec (exact name) and the versioned full-data reports (same filename pattern), plus any other `*.md` research reports the tab is meant to show. The archive scan is IN ADDITION to the source scan, not instead of it: reports still in Downloads must keep working.
2. Pick the archive location the app's existing structure supports — the archive root, or a `reports/` subfolder if the app already has one. Say which you picked in the status file.
3. Verify with a real launch through the normal `app.py` entry point: COPY (do not move) the five full-data docs and the spec into the archive location, rebuild the index, and confirm the tab lists all six with correct previews. Then delete the test copies and report the exact archive path, so Charles can move the real files himself.
4. Report what was wrong, what changed (files + lines), the archive path, and the verification result to stdout and to `prompts/ml-filing-cabinet-reports-archive-scan-status.md` in this branch.

## Do not

- Delete, move, or modify any artifact (JSON, manifest, database, Markdown). Copies for the verification only, deleted after. Read-only except the app's own code and the status file.
- Touch `runs/` or `index.json` except through the app's own code paths.
- Break the Downloads behavior. Reports in Downloads must still appear.
- Commit or push anything. Do not restart the watcher.
- Change the Runs tab behavior, the filing flow, or the tab's design. Minimal fix only.
